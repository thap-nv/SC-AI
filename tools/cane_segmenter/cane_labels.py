"""Class maps for the feeder-table clips, from the outlines in labels/.

A label file covers one clip. Each object in it has a class and is outlined at one or more times, as a polygon or, for a
long thin leaf, as a line with a width. All figures are pixels of the clip at 1280x720. Between two marks an object
moves in a straight line. One marked only once is followed by its own texture or, with "with", moves as another object
does: a leaf has too little texture of its own, and the trash slides over the cane under it. "use" lists the spans, in seconds, in which everything that is not cane is outlined;
frames outside them, such as a blurred object coming into view, are not trained on.

Cane and the bare table are not outlined: what is grey or near black is table, everything else is cane. That holds for
these clips, and for nothing else. The model is what learns to tell them apart.

Look the labels over before training. This writes one sheet a clip with the classes painted in:

    python tools/cane_segmenter/cane_labels.py tools/cane_segmenter/labels/*.json --videos sample-data/videos --out sheets/
"""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps" / "ai-worker"))
from app.drawing import CANE_COLORS  # noqa: E402
from app.rule_engine import CANE_CLASSES  # noqa: E402

SIZE = (1280, 720)
INDEX = {name: index for index, name in enumerate(CANE_CLASSES)}
# Painted in this order, so a stone lying on a leaf is a stone.
ORDER = ("leaf", "top", "root", "soil", "stone", "metal")
LK = {"winSize": (25, 25), "maxLevel": 3, "criteria": (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01)}


def read_clip(path: Path) -> tuple[list[np.ndarray], float]:
    capture = cv2.VideoCapture(str(path))
    frames, fps = [], capture.get(cv2.CAP_PROP_FPS)
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame if frame.shape[1::-1] == SIZE else cv2.resize(frame, SIZE, interpolation=cv2.INTER_AREA))
    capture.release()
    if not frames:
        sys.exit(f"Cannot read {path}")
    return frames, fps


def table_mask(frame: np.ndarray) -> np.ndarray:
    """The bare table: grey steel, plates worn bright and the dark chains. Specks between stalks are left to the cane."""
    blurred = cv2.GaussianBlur(frame, (5, 5), 0)
    lab = cv2.cvtColor(blurred, cv2.COLOR_BGR2LAB).astype(np.int16)
    light, red, yellow = lab[..., 0], lab[..., 1] - 128, lab[..., 2] - 128
    grey = (yellow < 8) & (np.abs(red) < 4)
    dark = light < 62
    mask = ((grey | dark).astype(np.uint8)) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    big = np.zeros(count, bool)
    big[1:] = stats[1:, cv2.CC_STAT_AREA] >= 150
    return big[labels]


def outline(mark: dict) -> np.ndarray:
    """The mark as a filled mask of the whole frame."""
    mask = np.zeros(SIZE[::-1], np.uint8)
    if "polygon" in mark:
        cv2.fillPoly(mask, [np.round(mark["polygon"]).astype(np.int32)], 255)
    else:
        cv2.polylines(mask, [np.round(mark["line"]).astype(np.int32)], False, 255, int(mark["width"]), cv2.LINE_8)
    return mask


def follow(gray: list[np.ndarray], mask: np.ndarray, start: int, stop: int) -> dict[int, np.ndarray]:
    """How the object moved from the frame it was marked in to each frame up to stop, as 2x3 matrices."""
    step = 1 if stop >= start else -1
    total = np.eye(3)
    moves = {start: total[:2].copy()}
    near = cv2.dilate(mask, np.ones((5, 5), np.uint8))
    for number in range(start, stop, step):
        region = cv2.warpAffine(near, total[:2], SIZE, flags=cv2.INTER_NEAREST)
        points = cv2.goodFeaturesToTrack(gray[number], 300, 0.005, 4, mask=region)
        if points is None or len(points) < 8:
            break
        there, ok, _ = cv2.calcOpticalFlowPyrLK(gray[number], gray[number + step], points, None, **LK)
        back, ok_back, _ = cv2.calcOpticalFlowPyrLK(gray[number + step], gray[number], there, None, **LK)
        kept = (ok.ravel() == 1) & (ok_back.ravel() == 1) & (np.abs(points - back).reshape(-1, 2).max(axis=1) < 0.7)
        if kept.sum() < 8:
            break
        # A shift only: turning and scaling, worked out again for every frame, add up to nonsense on a thin leaf.
        shift = np.median((there - points).reshape(-1, 2)[kept], axis=0)
        total = np.array([[1, 0, shift[0]], [0, 1, shift[1]], [0, 0, 1]]) @ total
        moves[number + step] = total[:2].copy()
    return moves


def centre(mark: dict) -> np.ndarray:
    points = np.array(mark.get("polygon") or mark["line"], float)
    return (points.min(axis=0) + points.max(axis=0)) / 2


def between(marks: list[tuple[int, dict]], number: int, low: int, high: int) -> dict[int, np.ndarray]:
    """The moves of the mark at number for the frames it answers for, on a straight line to its neighbours."""
    at = [frame for frame, _ in marks]
    xs, ys = np.array([centre(mark) for _, mark in marks]).T
    own = [np.interp(number, at, xs), np.interp(number, at, ys)]
    return {frame: np.array([[1, 0, np.interp(frame, at, xs) - own[0]], [0, 1, np.interp(frame, at, ys) - own[1]]]) for frame in range(low, high + 1)}


class Labels:
    def __init__(self, path: Path, videos: Path):
        self.data = json.loads(path.read_text(encoding="utf-8"))
        self.name = path.stem
        self.frames, self.fps = read_clip(videos / self.data["video"])
        self.zone = {"polygon": self.data["zone"]}
        gray = [cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) for frame in self.frames]
        self.objects = []
        led, last = {}, len(self.frames) - 1
        for item in self.data["objects"]:
            first, final = min(last, round(item["from"] * self.fps)), min(last, round(item["to"] * self.fps))
            marks = [(min(last, round(mark["t"] * self.fps)), mark) for mark in item["marks"]]
            placed = []
            for index, (number, mark) in enumerate(marks):
                mask = outline(mark)
                # Each mark answers for the frames nearer to it than to the next.
                low = first if index == 0 else (marks[index - 1][0] + number) // 2 + 1
                high = final if index == len(marks) - 1 else (number + marks[index + 1][0]) // 2
                # The object it moves with comes first in the file and is marked once, at the same time.
                if "with" in item:
                    moves = led[item["with"]]
                elif len(marks) > 1:
                    moves = between(marks, number, low, high)
                else:
                    moves = {**follow(gray, mask, number, low), **follow(gray, mask, number, high)}
                led[item["name"]] = moves
                placed.append((low, high, mask, moves))
            self.objects.append((item["class"], bool(item.get("green")), placed))

    def numbers(self, every: int) -> list[int]:
        """The frames to train on."""
        spans = [(round(start * self.fps), round(end * self.fps)) for start, end in self.data["use"]]
        return [number for number in range(0, len(self.frames), every) if any(start <= number <= end for start, end in spans)]

    def classes(self, number: int) -> np.ndarray:
        """A class id for every pixel of the frame."""
        frame = self.frames[number]
        labels = np.where(table_mask(frame), INDEX["belt"], INDEX["cane"]).astype(np.uint8)
        for wanted in ORDER:
            for name, green, placed in self.objects:
                if name != wanted:
                    continue
                for low, high, mask, moves in placed:
                    if low <= number <= high and number in moves:
                        inside = cv2.warpAffine(mask, moves[number], SIZE, flags=cv2.INTER_NEAREST) > 0
                        labels[inside & green_mask(frame) if green else inside] = INDEX[name]
        return labels


def green_mask(frame: np.ndarray) -> np.ndarray:
    """Fresh leaves are a colder green than the cane seen between them."""
    lab = cv2.cvtColor(cv2.GaussianBlur(frame, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.int16)
    green = ((lab[..., 1] - 128 < -5) & (lab[..., 2] - 128 < 27)).astype(np.uint8)
    return cv2.morphologyEx(green, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0


def paint(frame: np.ndarray, labels: np.ndarray, table: bool = True) -> np.ndarray:
    """The frame with its classes in the worker's colours. The table is blue-black, the cane as filmed."""
    palette = np.zeros((256, 3), np.float32)
    for name, color in CANE_COLORS.items():
        palette[INDEX[name]] = color
    palette[INDEX["belt"]] = (90, 40, 0)
    painted = labels != INDEX["cane"]
    if not table:
        painted &= labels != INDEX["belt"]
    out = frame.copy()
    out[painted] = (0.45 * frame[painted] + 0.55 * palette[labels[painted]]).astype(np.uint8)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("labels", nargs="+", type=Path)
    parser.add_argument("--videos", type=Path, default=Path("sample-data/videos"))
    parser.add_argument("--out", type=Path, default=Path("."))
    parser.add_argument("--count", type=int, default=12)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for path in args.labels:
        clip = Labels(path, args.videos)
        numbers = clip.numbers(1)
        tiles = []
        for number in np.array(numbers)[np.linspace(0, len(numbers) - 1, args.count).round().astype(int)]:
            tile = cv2.resize(paint(clip.frames[number], clip.classes(number)), (960, 540), interpolation=cv2.INTER_AREA)
            cv2.putText(tile, f"{number / clip.fps:.2f} s", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2, cv2.LINE_AA)
            tiles.append(tile)
        while len(tiles) % 3:
            tiles.append(np.zeros_like(tiles[0]))
        cv2.imwrite(str(args.out / f"{clip.name}.jpg"), np.vstack([np.hstack(tiles[start : start + 3]) for start in range(0, len(tiles), 3)]))
        print(clip.name, len(numbers), "labelled frames")


if __name__ == "__main__":
    main()
