"""Sugarcane on the feeder table: how much of what the camera sees is not cane, and stones or metal among it.

A segmentation model names a class for every pixel of the zone. Over the last few seconds the share of roots and soil
(impurities) and of leaves and tops (parts that give no sugar) is taken of the material, which is the zone less the
bare table. The camera sees the top layer only, so these are shares of the visible surface, not of the weight, and a
stone under the cane is not seen.

Alerts are raised by the rule engine like any other. Each zone gives it three tracks that are there for as long as the
zone is watched: one carries the two shares, one says whether a stone is in view and one whether metal is.
"""

import ast
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from app.detectors import _model_canvas, onnx_session, providers_for
from app.rule_engine import CANE_CLASSES as CLASSES
from app.rule_engine import CANE_FOREIGN, CANE_RATES
from app.scenes import scripted_cane

INDEX = {name: index for index, name in enumerate(CLASSES)}
# Pixels of the crop that lie outside the zone.
OUTSIDE = 255
GROUPS = {"impurity": ("root", "soil"), "nonsugar": ("leaf", "top")}
CANE_CONDITIONS = set(CANE_RATES) | {"CANE_FOREIGN_OBJECT"}

WINDOW_S = 5.0
# Shares of a shorter stretch than this jump about, so none are given yet.
MIN_WINDOW_S = 2.0
# With less of the zone covered than this the table counts as empty: a share of a few scraps means nothing.
MIN_MATERIAL = 0.20


@dataclass
class ClassMap:
    """A class per pixel of the zone's bounding box, which starts at left, top of the frame. OUTSIDE is not the zone."""

    labels: np.ndarray
    left: int
    top: int
    # How sure the model is of each class it found, from 0 to 1.
    confidence: dict[str, float] = field(default_factory=dict)


def zone_crop(frame: np.ndarray, zone: dict) -> tuple[np.ndarray, np.ndarray, int, int] | None:
    """(the zone's bounding box, its pixels inside the zone, left, top), or None for a paused zone.

    The training script cuts its frames with this, so the model sees at work what it saw in training.
    """
    points = zone.get("polygon") or []
    if len(points) < 3:
        return None
    height, width = frame.shape[:2]
    corners = np.array([[x * width, y * height] for x, y in points])
    left, top = np.maximum(np.floor(corners.min(axis=0)), 0).astype(int)
    right, bottom = np.minimum(np.ceil(corners.max(axis=0)), (width, height)).astype(int)
    if right - left < 8 or bottom - top < 8:
        return None
    inside = np.zeros((bottom - top, right - left), np.uint8)
    cv2.fillPoly(inside, [np.round(corners - (left, top)).astype(np.int32)], 1)
    return frame[top:bottom, left:right], inside.astype(bool), int(left), int(top)


class CaneSegmenter:
    """cane.onnx: LR-ASPP MobileNetV3-Large, trained on the site's own footage by tools/cane_segmenter.

    Input 1x3xHxW RGB, letterboxed, ImageNet mean and std; the size is read from the file. Output one logit per class
    and pixel. The class names come from the file's metadata and may be in any order.
    """

    name, version, ready = "cane-segmenter", "lraspp-mobilenetv3", True
    MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    def __init__(self, path: str, providers: list[str], threads: int = 2):
        self.session = onnx_session(path, providers, threads)
        self.input_name = self.session.get_inputs()[0].name
        shape = self.session.get_inputs()[0].shape
        self.input_h = int(shape[2]) if isinstance(shape[2], int) else 384
        self.input_w = int(shape[3]) if isinstance(shape[3], int) else 640
        names = ast.literal_eval(self.session.get_modelmeta().custom_metadata_map.get("names", "{}"))
        if set(names.values()) != set(CLASSES):
            raise ValueError(f"cane.onnx must name the classes {', '.join(CLASSES)}")
        self.order = np.array([INDEX[names[index]] for index in range(len(names))], np.uint8)

    def segment(self, frame: np.ndarray, zone: dict, now: float, hold_inside: bool) -> ClassMap | None:
        del now, hold_inside
        cut = zone_crop(frame, zone)
        if cut is None:
            return None
        crop, inside, left, top = cut
        tensor, (gain, _, pad_x, pad_y) = self.tensor(crop, self.input_w, self.input_h)
        logits = np.asarray(self.session.run(None, {self.input_name: tensor})[0])[0]
        pad_x, pad_y = int(pad_x), int(pad_y)
        logits = logits[:, pad_y : pad_y + max(1, round(crop.shape[0] * gain)), pad_x : pad_x + max(1, round(crop.shape[1] * gain))]
        small = self.order[np.argmax(logits, axis=0)]
        labels = cv2.resize(small, (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_NEAREST)
        labels[~inside] = OUTSIDE
        return ClassMap(labels, left, top, self._confidence(logits, small))

    @classmethod
    def tensor(cls, crop: np.ndarray, width: int, height: int):
        canvas, transform = _model_canvas(crop, width, height, True)
        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        return ((rgb - cls.MEAN) / cls.STD).transpose(2, 0, 1)[None], transform

    @staticmethod
    def _confidence(logits: np.ndarray, small: np.ndarray) -> dict[str, float]:
        """The mean chance of each class where it won, from every second pixel each way: enough for a mean."""
        logits, small = logits[:, ::2, ::2], small[::2, ::2]
        shifted = np.exp(logits - logits.max(axis=0))
        best = 1.0 / shifted.sum(axis=0)
        return {CLASSES[index]: float(best[small == index].mean()) for index in np.unique(small)}


class DemoCaneSegmenter:
    """Scripted: clean cane, then a stone and a piece of metal, then a lot of leaves and soil. It paints what it
    reports on the frame, so there is something to look at."""

    name, version, ready = "cane-segmenter", "v0-demo", True
    # BGR, in the order of CLASSES.
    PAINT = np.array([(70, 66, 62), (96, 168, 158), (120, 190, 206), (70, 140, 70), (60, 84, 112), (52, 78, 132), (168, 168, 164), (196, 178, 150)], np.uint8)

    def segment(self, frame: np.ndarray, zone: dict, now: float, hold_inside: bool) -> ClassMap | None:
        cut = zone_crop(frame, zone)
        if cut is None:
            return None
        crop, inside, left, top = cut
        small = np.full((108, 192), INDEX["cane"], np.uint8)
        for name, (x, y, w, h) in scripted_cane(now, hold_inside):
            x1, x2 = int((x - w / 2) * 192), int((x + w / 2) * 192)
            y1, y2 = int((y - h / 2) * 108), int((y + h / 2) * 108)
            small[max(0, y1) : max(0, y2), max(0, x1) : max(0, x2)] = INDEX[name]
        labels = cv2.resize(small, (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_NEAREST)
        crop[inside] = self.PAINT[labels[inside]]
        labels[~inside] = OUTSIDE
        return ClassMap(labels, left, top, {name: 0.9 for name in CLASSES})


class NoCaneSegmenter:
    """REAL mode without cane.onnx: nothing is measured. Dry leaves, cane and soil are too close in colour to tell
    apart without a trained model, so there is no fallback."""

    name, version, ready = "cane-segmenter", "unloaded", False

    def segment(self, frame: np.ndarray, zone: dict, now: float, hold_inside: bool) -> ClassMap | None:
        del frame, zone, now, hold_inside
        return None


def build_cane_segmenter(mode: str, model_path: str, device: str, threads: int = 2):
    if mode.upper() == "DEMO":
        return DemoCaneSegmenter()
    path = Path(model_path) / "cane.onnx"
    return CaneSegmenter(str(path), providers_for(device), threads) if path.exists() else NoCaneSegmenter()


@dataclass
class CaneState:
    """One zone as it stands. rates and shares are None until the window is long enough, and on an empty table."""

    zone_id: str
    class_map: ClassMap
    material: float
    rates: dict[str, float] | None
    # Share of the material per class, for the camera page.
    shares: dict[str, float] | None
    # The biggest stone and the biggest piece of metal in this frame: kind to box in frame pixels.
    objects: dict[str, list[float]]


@dataclass
class CaneMonitor:
    """Pixel counts of the last seconds at each feeder table."""

    min_object_px: int = 150
    windows: dict[str, deque] = field(default_factory=dict)

    def observe(self, zone_id: str, class_map: ClassMap, now: float) -> CaneState:
        counts = np.bincount(class_map.labels.ravel(), minlength=OUTSIDE + 1)[: len(CLASSES)]
        window = self.windows.setdefault(zone_id, deque())
        window.append((now, counts))
        while now - window[0][0] > WINDOW_S:
            window.popleft()
        total = sum(entry[1] for entry in window)
        zone_px = max(1, int(total.sum()))
        material_px = zone_px - int(total[INDEX["belt"]])
        material = material_px / zone_px
        rates = shares = None
        if now - window[0][0] >= MIN_WINDOW_S - 1e-6 and material >= MIN_MATERIAL:
            shares = {name: float(total[INDEX[name]]) / material_px for name in CLASSES if name != "belt"}
            rates = {group: sum(shares[name] for name in names) for group, names in GROUPS.items()}
        return CaneState(zone_id, class_map, material, rates, shares, self._objects(class_map))

    def _objects(self, class_map: ClassMap) -> dict[str, list[float]]:
        """Specks below the minimum are noise of the model, not objects."""
        found = {}
        for kind in CANE_FOREIGN:
            mask = (class_map.labels == INDEX[kind]).astype(np.uint8)
            if not mask.any():
                continue
            _, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
            x, y, w, h, area = max(stats[1:], key=lambda row: row[cv2.CC_STAT_AREA])
            if area >= self.min_object_px:
                found[kind] = [float(class_map.left + x), float(class_map.top + y), float(class_map.left + x + w), float(class_map.top + y + h)]
        return found

    def forget(self, zone_ids: set[str]) -> None:
        """Drops the windows of zones no longer watched; with an empty set, all of them, when the scene breaks."""
        for zone_id in set(self.windows) - zone_ids:
            self.windows.pop(zone_id)


def cane_tracks(state: CaneState, width: int, height: int) -> list[dict]:
    """The zone's three tracks for the rule engine. They are never drawn or sent to the dashboard as people are."""
    class_map = state.class_map
    rows, columns = class_map.labels.shape
    table = [class_map.left, class_map.top, class_map.left + columns, class_map.top + rows]
    seen = [class_map.confidence[name] for name in CLASSES if name != "belt" and name in class_map.confidence]
    tracks = [("", table, state.rates or {}, sum(seen) / len(seen) if seen else 0.0)]
    for kind in CANE_FOREIGN:
        box = state.objects.get(kind)
        tracks.append((f"-{kind}", box or table, {kind: 1.0 if box else 0.0}, class_map.confidence.get(kind, 0.0)))
    return [
        {
            "track_id": f"line-{state.zone_id}{suffix}",
            "class_name": "cane",
            "zone_id": state.zone_id,
            "measures": measures,
            "confidence": confidence,
            "bbox_norm": (box[0] / width, box[1] / height, box[2] / width, box[3] / height),
            "ppe": {},
            "ppe_scores": {},
        }
        for suffix, box, measures, confidence in tracks
    ]
