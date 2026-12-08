"""Vehicles at the gate, read once per visit.

A visit starts when a plate or a vehicle shows up in a gate zone and ends once neither has been seen there for the
gap. The plate is read a few times a second and settles when three of the last five valid reads agree, at a good
confidence on average. The backend holds the list of registered vehicles and answers what the plate means; a visit
whose plate has not settled in the rule's minimum duration is sent without one, for the guard. If it settles after
that, the same visit is sent again with the plate.
"""

import re
import uuid
from collections import Counter, deque
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from app.detectors import _model_canvas, onnx_session, providers_for
from app.scenes import scripted_truck
from app.zone_engine import bbox_center_in_polygon

GATE_CONDITION = "PLATE_NOT_ALLOWED"
VISIT_GAP_S = 1.5
READ_WINDOW = 5
READS_NEEDED = 3
MIN_CONFIDENCE = 0.85
# A plate this many characters off the settled one is the same plate misread. Further off it is the next vehicle,
# which on a joined clip can follow without a gap.
SAME_PLATE_DISTANCE = 2
# A visit the backend could not be told about is tried again this often, and given up after this long.
RETRY_EVERY_S = 1.0
KEEP_UNSENT_S = 300.0

# From here to plate_distance this is the same as in apps/backend/app/gate.py. tests/plate_examples.json is the same
# file on both sides and holds both to it.
TO_DIGIT = {"O": "0", "D": "0", "Q": "0", "I": "1", "Z": "2", "S": "5", "G": "6", "B": "8"}
# No Vietnamese series letter looks like a 1.
TO_LETTER = {"0": "D", "2": "Z", "5": "S", "6": "G", "8": "B"}
PLATE_FORMATS = (re.compile(r"[0-9]{2}[A-Z]{1,2}[0-9]{4,5}"), re.compile(r"[0-9]{2}[A-Z][0-9]{5,6}"))


def normalize_plate(text: str) -> str:
    """Upper case without dots, dashes and spaces, and look-alikes put right by their place in the plate.

    A plate starts with two digits and a letter and ends with four digits. One that starts with two letters is a
    military or foreign plate and is left as it is, or BB-82-345 would turn into 88B2345 of somebody else.
    """
    plate = re.sub(r"[\s.\-]", "", text or "").upper().replace("Đ", "D")
    if len(plate) < 7 or plate[:2].isalpha():
        return plate
    head = "".join(TO_DIGIT.get(char, char) for char in plate[:2])
    tail = "".join(TO_DIGIT.get(char, char) for char in plate[-4:])
    return head + TO_LETTER.get(plate[2], plate[2]) + plate[3:-4] + tail


def valid_plate(plate: str) -> bool:
    return any(pattern.fullmatch(plate) for pattern in PLATE_FORMATS)


def plate_distance(a: str, b: str) -> int:
    """Characters to change, add or drop to turn one plate into the other."""
    row = list(range(len(b) + 1))
    for i, char in enumerate(a, start=1):
        previous, row[0] = row[0], i
        for j, other in enumerate(b, start=1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (char != other))
    return row[-1]


def show_plate(plate: str) -> str:
    """51C12345 as it is painted, 51C-123.45."""
    match = re.fullmatch(r"([0-9]{2}[A-Z]{1,2}|[0-9]{2}[A-Z][0-9])([0-9]{4,5})", plate)
    if match is None:
        return plate
    series, number = match.groups()
    return f"{series}-{number[:3]}.{number[3:]}" if len(number) == 5 else f"{series}-{number}"


@dataclass
class PlateRead:
    """One read of one plate, as the model gave it. box is in frame pixels."""

    text: str
    confidence: float
    box: list[float]


class PlateDetector:
    """plate.onnx: a YOLOv9-t plate detector with the overlaps already removed. Its rows, one per plate, are batch,
    x1, y1, x2, y2, class, score in model pixels, which decode_boxes does not read."""

    def __init__(self, path: str, providers: list[str], threads: int = 2, threshold: float = 0.4):
        self.session = onnx_session(path, providers, threads)
        self.input_name = self.session.get_inputs()[0].name
        shape = self.session.get_inputs()[0].shape
        self.input_h = int(shape[2]) if isinstance(shape[2], int) else 512
        self.input_w = int(shape[3]) if isinstance(shape[3], int) else 512
        self.threshold = threshold

    def detect(self, image: np.ndarray) -> list[tuple[float, list[float]]]:
        canvas, transform = _model_canvas(image, self.input_w, self.input_h, True)
        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        output = self.session.run(None, {self.input_name: np.transpose(rgb, (2, 0, 1))[None]})[0]
        return decode_plates(output, image.shape[1], image.shape[0], *transform, threshold=self.threshold)


def decode_plates(output, width: int, height: int, gain_x: float, gain_y: float, pad_x: float, pad_y: float, threshold: float) -> list[tuple[float, list[float]]]:
    """(score, [x1, y1, x2, y2]) in image pixels, kept within the image."""
    found = []
    for _, x1, y1, x2, y2, _, score in np.asarray(output, dtype=np.float32).reshape(-1, 7):
        if score < threshold:
            continue
        box = [(x1 - pad_x) / gain_x, (y1 - pad_y) / gain_y, (x2 - pad_x) / gain_x, (y2 - pad_y) / gain_y]
        box = [float(np.clip(value, 0, limit)) for value, limit in zip(box, (width, height, width, height))]
        if box[2] - box[0] >= 8 and box[3] - box[1] >= 4:
            found.append((float(score), box))
    return found


class PlateReader:
    """plate_ocr.onnx: cct_s_v2_global from fast-plate-ocr. The crop goes in as uint8 RGB, 64x128, stretched."""

    ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_"
    FILLER = "_"
    PLACES = 10
    WIDTH, HEIGHT = 128, 64

    def __init__(self, path: str, providers: list[str], threads: int = 2):
        self.session = onnx_session(path, providers, threads)
        self.input_name = self.session.get_inputs()[0].name

    def read(self, crop: np.ndarray) -> tuple[str, float]:
        """The text and the mean chance of its characters. Places left empty do not count, or a short wrong read
        would look surer than it is."""
        rgb = cv2.cvtColor(cv2.resize(crop, (self.WIDTH, self.HEIGHT)), cv2.COLOR_BGR2RGB)
        chances = np.asarray(self.session.run(["plate"], {self.input_name: rgb[None]})[0]).reshape(self.PLACES, len(self.ALPHABET))
        best = [(self.ALPHABET[int(np.argmax(place))], float(np.max(place))) for place in chances]
        kept = [(char, chance) for char, chance in best if char != self.FILLER]
        if not kept:
            return "", 0.0
        return "".join(char for char, _ in kept), sum(chance for _, chance in kept) / len(kept)


class OnnxGateReader:
    """The plate in each gate zone: found in the area round the zone, so it is big enough, then read."""

    name, version, ready = "plate-reader", "yolov9t+cct-s-v2", True
    MARGIN = 0.05

    def __init__(self, detector: PlateDetector, reader: PlateReader):
        self.detector = detector
        self.reader = reader

    def read(self, frame, zones: list[dict], now: float, hold_inside: bool) -> dict[str, PlateRead]:
        del now, hold_inside
        height, width = frame.shape[:2]
        found = {}
        for zone in zones:
            points = zone.get("polygon") or []
            if len(points) < 3:
                continue
            xs, ys = [point[0] for point in points], [point[1] for point in points]
            left, right = int(max(0.0, min(xs) - self.MARGIN) * width), int(min(1.0, max(xs) + self.MARGIN) * width)
            top, bottom = int(max(0.0, min(ys) - self.MARGIN) * height), int(min(1.0, max(ys) + self.MARGIN) * height)
            boxes = [[x1 + left, y1 + top, x2 + left, y2 + top] for _, (x1, y1, x2, y2) in self.detector.detect(frame[top:bottom, left:right])]
            inside = [box for box in boxes if bbox_center_in_polygon(points, (box[0] / width, box[1] / height, box[2] / width, box[3] / height))]
            if not inside:
                continue
            # The vehicle in front: the next one in the queue has the smaller plate.
            box = max(inside, key=lambda item: (item[2] - item[0]) * (item[3] - item[1]))
            text, confidence = self.reader.read(frame[int(box[1]) : int(np.ceil(box[3])), int(box[0]) : int(np.ceil(box[2]))])
            found[zone["id"]] = PlateRead(text, confidence, box)
        return found


class DemoGateReader:
    """Reads what the scripted trucks have on their plates. The pixels are not read."""

    name, version, ready = "plate-reader", "v0-demo", True

    def read(self, frame, zones: list[dict], now: float, hold_inside: bool) -> dict[str, PlateRead]:
        height, width = frame.shape[:2]
        found = {}
        for zone in zones:
            truck = scripted_truck(zone, now, hold_inside)
            if truck is None or not truck["standing"]:
                continue
            x1, y1, x2, y2 = truck["plate_box"]
            found[zone["id"]] = PlateRead(truck["plate"], truck["confidence"], [x1 * width, y1 * height, x2 * width, y2 * height])
        return found


class NoGateReader:
    """REAL mode without the plate models: every vehicle in the lane waits for the guard, who types its plate."""

    name, version, ready = "plate-reader", "unloaded", False

    def read(self, frame, zones: list[dict], now: float, hold_inside: bool) -> dict[str, PlateRead]:
        del frame, zones, now, hold_inside
        return {}


def build_gate_reader(mode: str, model_path: str, device: str, threads: int = 2):
    if mode.upper() == "DEMO":
        return DemoGateReader()
    detector, reader = Path(model_path) / "plate.onnx", Path(model_path) / "plate_ocr.onnx"
    if not detector.exists() or not reader.exists():
        return NoGateReader()
    providers = providers_for(device)
    return OnnxGateReader(PlateDetector(str(detector), providers, threads), PlateReader(str(reader), providers, threads))


@dataclass
class Visit:
    id: str
    zone_id: str
    started_at: float
    last_seen_at: float
    # Valid reads only, as (plate, confidence, text as read).
    reads: deque = field(default_factory=lambda: deque(maxlen=READ_WINDOW))
    # The settled plate, empty until then, and the text it was read from.
    plate: str = ""
    plate_read: str = ""
    confidence: float = 0.0
    vehicle_type: str = ""
    vehicle_box: list[float] | None = None
    # The plate's box at the last read, for the overlay.
    plate_box: list[float] | None = None
    plate_at: float = float("-inf")
    # The biggest the plate has been, and the frame it was in, for the pictures.
    best_area: float = 0.0
    best_box: list[float] | None = None
    frame: object = None
    # What the backend was last told, None before the first time, and the event it answered with.
    sent: str | None = None
    tried_at: float = float("-inf")
    event: dict | None = None
    # A plate nobody could read on a video playing over, not reported again.
    quiet: bool = False

    @property
    def seen_s(self) -> float:
        return self.last_seen_at - self.started_at

    def due(self, min_duration_s: float) -> bool:
        """Whether the backend has to hear about it: a settled plate at once, an unclear one after the minimum."""
        if self.plate:
            return self.sent != self.plate
        return self.sent is None and not self.quiet and self.seen_s >= min_duration_s


@dataclass
class GateTracker:
    """The visit under way at each gate zone, at most one a zone. Feed it every frame's vehicles and every read."""

    visits: dict[str, Visit] = field(default_factory=dict)
    # Visits that ended before the backend heard about them.
    unsent: list[Visit] = field(default_factory=list)

    def see_vehicle(self, zone_id: str, box: list[float], vehicle_type: str, now: float, frame=None) -> None:
        visit = self._visit(zone_id, now)
        visit.last_seen_at = now
        visit.vehicle_type = vehicle_type or visit.vehicle_type
        if visit.best_box is None:
            visit.vehicle_box, visit.frame = box, frame

    def see_plate(self, zone_id: str, read: PlateRead, now: float, frame=None) -> None:
        visit = self._visit(zone_id, now)
        plate = normalize_plate(read.text)
        if valid_plate(plate):
            visit.reads.append((plate, read.confidence, read.text))
        settled = self._settled(visit)
        if settled and visit.plate and plate_distance(settled[0], visit.plate) > SAME_PLATE_DISTANCE:
            # Another vehicle followed without a gap. The reads that gave it away are its own.
            reads = [entry for entry in visit.reads if entry[0] == settled[0]]
            self._end(zone_id)
            visit = self._visit(zone_id, now)
            visit.reads.extend(reads)
        if settled and not visit.plate:
            visit.plate, visit.confidence, visit.plate_read = settled
        elif not visit.plate:
            visit.plate_read, visit.confidence = read.text, read.confidence
        visit.last_seen_at = visit.plate_at = now
        visit.plate_box = read.box
        area = (read.box[2] - read.box[0]) * (read.box[3] - read.box[1])
        if area >= visit.best_area:
            visit.best_area, visit.best_box, visit.frame = area, read.box, frame

    @staticmethod
    def _settled(visit: Visit) -> tuple[str, float, str] | None:
        """(plate, mean confidence of the reads that agree, the surest of them as read)."""
        if not visit.reads:
            return None
        plate, count = Counter(entry[0] for entry in visit.reads).most_common(1)[0]
        agreeing = [entry for entry in visit.reads if entry[0] == plate]
        confidence = sum(entry[1] for entry in agreeing) / count
        if count < READS_NEEDED or confidence < MIN_CONFIDENCE:
            return None
        return plate, confidence, max(agreeing, key=lambda entry: entry[1])[2]

    def _visit(self, zone_id: str, now: float) -> Visit:
        visit = self.visits.get(zone_id)
        if visit is None:
            visit = self.visits[zone_id] = Visit(id=uuid.uuid4().hex, zone_id=zone_id, started_at=now, last_seen_at=now)
        return visit

    def _end(self, zone_id: str) -> None:
        # to_send drops the ones already sent and those too short to report.
        self.unsent.append(self.visits.pop(zone_id))

    def end_gone(self, now: float) -> None:
        """Ends each visit with neither plate nor vehicle for the gap."""
        for zone_id, visit in list(self.visits.items()):
            if now - visit.last_seen_at > VISIT_GAP_S:
                self._end(zone_id)

    def finish_all(self) -> None:
        """Ends every visit now: an uploaded video starting over is a cut to a new scene."""
        for zone_id in list(self.visits):
            self._end(zone_id)

    def forget(self, zone_ids: set[str]) -> None:
        """Drops visits at zones no longer watched, such as when the rule is turned off."""
        for zone_id in set(self.visits) - zone_ids:
            self.visits.pop(zone_id)
        self.unsent = [visit for visit in self.unsent if visit.zone_id in zone_ids]

    def to_send(self, now: float, min_duration_s: dict[str, float]) -> list[Visit]:
        """Visits the backend has to hear about now. One that failed waits a moment before it is tried again."""
        due = lambda visit: visit.due(min_duration_s.get(visit.zone_id, 0.0))  # noqa: E731
        self.unsent = [visit for visit in self.unsent if due(visit) and now - visit.last_seen_at <= KEEP_UNSENT_S]
        waiting = self.unsent + [visit for visit in self.visits.values() if due(visit)]
        return [visit for visit in waiting if now - visit.tried_at >= RETRY_EVERY_S]
