"""Print a licence plate number on the blank plate of a vehicle in a generated clip.

Video generators write plates that are misspelt and change from frame to frame, so the demo clips are made with a blank
white plate and the number is printed on it here. The plate's four corners are given at one or more times and followed
from there. The number is multiplied into the picture, so shadows, dirt and grain on the plate stay.

Run with the worker image, which has OpenCV, Pillow, ffmpeg and the font (Git Bash, from the repository root):

    MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/repo" -w /repo sc-ai-ai-worker \
        python tools/demo_video/overlay_plate.py sample-data/videos/gate-1.mp4 sample-data/videos/gate-1-plate.mp4 \
        --plate 51C-123.45 --lines 2 --corners sample-data/videos/gate-1.json --check sample-data/videos/gate-1-check.png

The corners file, in pixels of the clip, clockwise from the plate's top left as it is read:

    {"marks": [{"t": 5.0, "corners": [[905, 742], [1087, 744], [1086, 835], [904, 833]]}], "from": 1.5, "to": 8.8}

from and to are when the plate is in the picture, and may be left out. One mark while the vehicle stands still is the
place to start. If the tool says it lost the plate, or the check picture shows the number sliding, add a mark near there.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import matplotlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans-Bold.ttf"
# Vietnamese plates are 520 x 110 mm on one line and 330 x 165 mm on two. Drawn at 2 pixels a millimetre.
SIZES = {1: (1040, 220), 2: (660, 330)}
# Black paint still reflects a little.
INK = 0.07
# Following: the plate with this much of the vehicle round it, flattened to this width. A blank plate alone has little
# to hold on to.
MARGIN = 0.5
FLAT_W = 320
# Narrower than this in the picture the number is not readable and the corners cannot be followed.
MIN_PLATE_PX = 14
LK = {"winSize": (21, 21), "maxLevel": 3, "criteria": (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01)}


def draw_number(plate: str, lines: int, hide: tuple[float, float] | None) -> np.ndarray:
    """What to multiply the picture by: 1 where it stays, INK under the characters."""
    width, height = SIZES[lines]
    image = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(image)
    if lines == 1:
        rows = [(plate, (44, 38, width - 44, height - 38))]
    else:
        top, _, bottom = plate.partition("-")
        rows = [(top, (70, 32, width - 70, 154)), (bottom, (48, 178, width - 48, 300))]
    for text, box in rows:
        _fit(draw, text, box)
    number = INK + (1 - INK) * np.asarray(image, np.float32) / 255
    if hide:
        number[:, round(hide[0] * width) : round(hide[1] * width)] = 1
    return number


def _fit(draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int, int, int]) -> None:
    """The largest size at which the text fits the box, centred in it."""
    x1, y1, x2, y2 = box
    for size in range(2 * (y2 - y1), 5, -1):
        font = ImageFont.truetype(str(FONT), size)
        left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
        if right - left <= x2 - x1 and bottom - top <= y2 - y1:
            break
    draw.text(((x1 + x2 - left - right) / 2, (y1 + y2 - top - bottom) / 2), text, font=font, fill=0)


def print_number(frame: np.ndarray, number: np.ndarray, corners: np.ndarray) -> None:
    """Multiplies the number into the frame, in place."""
    height, width = frame.shape[:2]
    left, top = np.maximum(np.floor(corners.min(axis=0)).astype(int) - 2, 0)
    right, bottom = np.minimum(np.ceil(corners.max(axis=0)).astype(int) + 3, (width, height))
    if right <= left or bottom <= top:
        return
    # Shrunk to about its size in the picture first: a warp alone skips pixels and breaks up the strokes.
    scale = min(1.0, 2 * _plate_width(corners) / number.shape[1])
    if scale < 1:
        number = cv2.resize(number, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    # Warped at twice the size and halved, for smooth edges.
    h, w = number.shape
    target = ((corners - (left, top)) * 2).astype(np.float32)
    matrix = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), target)
    printed = cv2.warpPerspective(number, matrix, ((right - left) * 2, (bottom - top) * 2), flags=cv2.INTER_LINEAR, borderValue=1.0)
    printed = cv2.resize(printed, (right - left, bottom - top), interpolation=cv2.INTER_AREA)
    area = frame[top:bottom, left:right]
    area[:] = np.clip(area * printed[..., None] + 0.5, 0, 255).astype(np.uint8)


def _plate_width(corners: np.ndarray) -> float:
    return float(np.linalg.norm(corners[1] - corners[0]) + np.linalg.norm(corners[2] - corners[3])) / 2


class Follower:
    """Follows the plate from one mark, frame by frame.

    Each step is found from the last frame by optical flow, then put right against the mark's own frame with both
    flattened to the same view. The second part keeps small errors from adding up over the clip.
    """

    def __init__(self, gray: np.ndarray, corners: np.ndarray, lines: int):
        w, h = SIZES[lines]
        self.plate = np.float32([[0, 0], [1, 0], [1, h / w], [0, h / w]]) * FLAT_W / (1 + 2 * MARGIN) + MARGIN * FLAT_W / (1 + 2 * MARGIN)
        self.size = (FLAT_W, round(float(self.plate[2][1]) + MARGIN * FLAT_W / (1 + 2 * MARGIN)))
        self.mark = self._flat(gray, corners)
        self.points = cv2.goodFeaturesToTrack(self.mark, 200, 0.01, 5)
        self.gray, self.corners = gray, corners

    def _flat(self, gray: np.ndarray, corners: np.ndarray) -> np.ndarray:
        return cv2.warpPerspective(gray, cv2.getPerspectiveTransform(np.float32(corners), self.plate), self.size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def step(self, gray: np.ndarray) -> np.ndarray | None:
        """The corners in the next frame, or None if the plate is lost."""
        moved = self._flow(gray)
        guess = self.corners if moved is None else moved
        right = self._against_mark(gray, guess)
        found = right if right is not None else moved
        if found is None or not self._plausible(found, gray.shape):
            return None
        self.gray, self.corners = gray, found
        return found

    def _flow(self, gray: np.ndarray) -> np.ndarray | None:
        mask = np.zeros(gray.shape, np.uint8)
        centre = self.corners.mean(axis=0)
        cv2.fillConvexPoly(mask, np.round(centre + (self.corners - centre) * (1 + 2 * MARGIN)).astype(np.int32), 255)
        points = cv2.goodFeaturesToTrack(self.gray, 200, 0.01, 3, mask=mask)
        matrix = _homography(self.gray, gray, points)
        return None if matrix is None else cv2.perspectiveTransform(np.float32(self.corners)[None], matrix)[0]

    def _against_mark(self, gray: np.ndarray, guess: np.ndarray) -> np.ndarray | None:
        matrix = _homography(self.mark, self._flat(gray, guess), self.points)
        if matrix is None:
            return None
        seen = cv2.perspectiveTransform(self.plate[None], matrix)[0]
        # A large correction means the flat views did not match, not that the plate was that far off.
        if np.abs(seen - self.plate).max() > 0.12 * FLAT_W:
            return None
        back = cv2.getPerspectiveTransform(self.plate, np.float32(guess))
        return cv2.perspectiveTransform(seen[None], back)[0]

    def _plausible(self, found: np.ndarray, shape: tuple[int, int]) -> bool:
        if not np.isfinite(found).all() or not cv2.isContourConvex(np.float32(found)) or _plate_width(found) < MIN_PLATE_PX:
            return False
        change = cv2.contourArea(np.float32(found)) / max(1e-6, cv2.contourArea(np.float32(self.corners)))
        x, y = found.mean(axis=0)
        return 0.7 < change < 1.4 and 0 <= x < shape[1] and 0 <= y < shape[0]


def _homography(before: np.ndarray, after: np.ndarray, points: np.ndarray | None) -> np.ndarray | None:
    """How the picture moved, from points followed there and back, or None if too few agree."""
    if points is None or len(points) < 8:
        return None
    there, ok, _ = cv2.calcOpticalFlowPyrLK(before, after, points, None, **LK)
    back, ok_back, _ = cv2.calcOpticalFlowPyrLK(after, before, there, None, **LK)
    kept = (ok.ravel() == 1) & (ok_back.ravel() == 1) & (np.abs(points - back).reshape(-1, 2).max(axis=1) < 0.5)
    if kept.sum() < 8:
        return None
    matrix, inliers = cv2.findHomography(points[kept], there[kept], cv2.RANSAC, 1.0)
    if matrix is None or inliers.sum() < max(8, 0.4 * kept.sum()):
        return None
    return matrix


def follow(frames: list[np.ndarray], marks: dict[int, np.ndarray], first: int, last: int, lines: int) -> dict[int, np.ndarray]:
    """Corners by frame number. Between two marks, what was followed from each is blended."""
    numbers = sorted(marks)
    track: dict[int, np.ndarray] = {}

    def run(start: int, stop: int) -> dict[int, np.ndarray]:
        follower, step, found = Follower(frames[start], marks[start], lines), 1 if stop > start else -1, {}
        for number in range(start + step, stop + step, step):
            corners = follower.step(frames[number])
            if corners is None:
                break
            found[number] = corners
        return found

    track.update(run(numbers[0], first) if first < numbers[0] else {})
    track.update(run(numbers[-1], last) if last > numbers[-1] else {})
    for start, stop in zip(numbers, numbers[1:]):
        ahead, behind = run(start, stop), run(stop, start)
        for number in range(start + 1, stop):
            part = (number - start) / (stop - start)
            sides = [(side[number], weight) for side, weight in ((ahead, 1 - part), (behind, part)) if number in side]
            if sides:
                track[number] = sum(corners * weight for corners, weight in sides) / sum(weight for _, weight in sides)
    track.update(marks)
    return track


def steady(track: dict[int, np.ndarray]) -> dict[int, np.ndarray]:
    """Each frame averaged with its neighbours, which takes the last shiver out of a vehicle standing still."""
    weights = {-2: 1, -1: 4, 0: 6, 1: 4, 2: 1}
    smooth = {}
    for number in track:
        # The same number on both sides, or the ends of a movement would be pulled inwards.
        reach = 2 if {number - 2, number - 1, number + 1, number + 2} <= track.keys() else 1 if {number - 1, number + 1} <= track.keys() else 0
        used = [offset for offset in weights if abs(offset) <= reach]
        smooth[number] = sum(track[number + offset] * weights[offset] for offset in used) / sum(weights[offset] for offset in used)
    return smooth


def read_gray(path: str) -> tuple[list[np.ndarray], float]:
    capture = cv2.VideoCapture(path)
    frames, fps = [], capture.get(cv2.CAP_PROP_FPS)
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    capture.release()
    if not frames or not fps:
        sys.exit(f"Cannot read {path}")
    return frames, fps


def write_video(source: str, target: str, fps: float, number: np.ndarray, track: dict[int, np.ndarray]) -> list[tuple[int, np.ndarray]]:
    """Writes the clip with the number on it. Returns a dozen views of the plate for the check picture."""
    capture = cv2.VideoCapture(source)
    wanted = set(np.linspace(min(track), max(track), 12).round().astype(int))
    views, encoder, index = [], None, 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if index in track:
            print_number(frame, number, track[index])
        if index in wanted:
            views.append((index, _view(frame, track.get(index))))
        if encoder is None:
            size = f"{frame.shape[1]}x{frame.shape[0]}"
            command = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", size, "-r", f"{fps:.6f}", "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p", target]
            encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
        encoder.stdin.write(frame.tobytes())
        index += 1
    capture.release()
    encoder.stdin.close()
    if encoder.wait():
        sys.exit("ffmpeg could not write the clip")
    return views


def _view(frame: np.ndarray, corners: np.ndarray | None) -> np.ndarray:
    """The plate and what is round it, 480 x 270."""
    if corners is None:
        return np.zeros((270, 480, 3), np.uint8)
    x, y = corners.mean(axis=0)
    half = max(24.0, _plate_width(corners))
    matrix = np.float32([[240 / half, 0, 240 - x * 240 / half], [0, 240 / half, 135 - y * 240 / half]])
    return cv2.warpAffine(frame, matrix, (480, 270), flags=cv2.INTER_CUBIC)


def write_check(path: str, views: list[tuple[int, np.ndarray]], fps: float) -> None:
    tiles = []
    for index, view in views:
        cv2.putText(view, f"{index / fps:.2f} s", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2, cv2.LINE_AA)
        tiles.append(view)
    while len(tiles) % 4:
        tiles.append(np.zeros((270, 480, 3), np.uint8))
    cv2.imwrite(path, np.vstack([np.hstack(tiles[start : start + 4]) for start in range(0, len(tiles), 4)]))


def read_marks(path: str, fps: float, count: int) -> tuple[dict[int, np.ndarray], int, int]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    marks = {}
    for mark in data["marks"]:
        corners = np.array(mark["corners"], np.float64)
        number = round(mark["t"] * fps)
        if corners.shape != (4, 2) or not 0 <= number < count:
            sys.exit(f"The mark at {mark['t']} s needs four corners and a time within the clip")
        # Clockwise from the top left, or the number comes out mirrored.
        if cv2.contourArea(np.float32(corners), oriented=True) <= 0 or not cv2.isContourConvex(np.float32(corners)):
            sys.exit(f"The corners at {mark['t']} s must go clockwise from the top left")
        marks[number] = corners
    if not marks:
        sys.exit("The corners file has no marks")
    first = max(0, round(data.get("from", 0) * fps))
    last = min(count - 1, round(data.get("to", count / fps) * fps))
    if min(marks) < first or max(marks) > last:
        sys.exit("A mark lies outside from and to")
    return marks, first, last


def hidden(text: str) -> tuple[float, float]:
    start, _, end = text.partition("-")
    try:
        span = float(start), float(end)
    except ValueError:
        raise argparse.ArgumentTypeError("give two shares of the width, such as 0.5-1.0")
    if not 0 <= span[0] < span[1] <= 1:
        raise argparse.ArgumentTypeError("give two shares of the width from 0 to 1, the smaller first")
    return span


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source")
    parser.add_argument("target")
    parser.add_argument("--plate", required=True, help="as painted, such as 51C-123.45")
    parser.add_argument("--lines", type=int, choices=(1, 2), default=2, help="two lines break at the dash")
    parser.add_argument("--corners", required=True, help="JSON file with the plate's corners")
    parser.add_argument("--hide", type=hidden, help="part of the width left unprinted, such as 0.5-1.0 for a right half under mud")
    parser.add_argument("--check", help="PNG with a dozen views of the plate, to look over")
    args = parser.parse_args()
    if Path(args.source).resolve() == Path(args.target).resolve():
        sys.exit("The target must be another file than the source")
    if args.lines == 2 and "-" not in args.plate:
        sys.exit("A plate on two lines needs a dash, where it breaks")

    frames, fps = read_gray(args.source)
    marks, first, last = read_marks(args.corners, fps, len(frames))
    track = steady(follow(frames, marks, first, last, args.lines))
    views = write_video(args.source, args.target, fps, draw_number(args.plate, args.lines, args.hide), track)
    if args.check:
        write_check(args.check, views, fps)

    print(f"{args.plate} on {len(track)} frames, {min(track) / fps:.2f} to {max(track) / fps:.2f} s, plate {min(map(_plate_width, track.values())):.0f} to {max(map(_plate_width, track.values())):.0f} px wide")
    missing = [number for number in range(first, last + 1) if number not in track]
    if missing:
        breaks = [missing[0]] + [number for before, number in zip(missing, missing[1:]) if number != before + 1]
        print("No number from " + ", ".join(f"{number / fps:.2f} s" for number in breaks) + ". If the plate is in the picture there, add a mark; if not, set from and to.")


if __name__ == "__main__":
    main()
