"""Train the feeder-table segmenter on the labelled clips and export models/cane.onnx.

LR-ASPP on MobileNetV3-Large (torchvision, BSD-3), started from torchvision's weights for COCO. It names one of the
worker's eight classes (app.rule_engine.CANE_CLASSES) for every pixel of the feeder table. Frames are cut and scaled by
the worker's own code, so a change there changes training too.

The labels are outlines in labels/, see cane_labels.py; look them over first. Stones, metal, roots and tops cover few
pixels and are the same few pieces all clip long, so they are also cut out and laid, turned and resized, on other frames.

A class with no outline in any clip is never learned and never reported. The clips so far have no loose soil.

The scores printed at the end are on the clips the model was trained on. They say how well it fits this demo footage and
nothing about another table. Give --test a label file of a clip that is not trained on to find that out.

Run outside the worker image, from the repo root:

    pip install torch==2.4.1 torchvision==0.19.1 --index-url https://download.pytorch.org/whl/cpu
    pip install onnx==1.16.2 onnxruntime==1.20.1 opencv-python-headless==4.10.0.84 shapely==2.1.2 "numpy<2"
    python tools/cane_segmenter/train_cane.py --train tools/cane_segmenter/labels/*.json --out models/cane.onnx
"""

import argparse
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import onnx
import torch
from torch import nn
from torchvision.models.segmentation import LRASPP_MobileNet_V3_Large_Weights, lraspp_mobilenet_v3_large

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cane_labels import INDEX, SIZE, Labels  # noqa: E402

from app.cane import OUTSIDE, CaneSegmenter, zone_crop  # noqa: E402
from app.rule_engine import CANE_CLASSES  # noqa: E402

WIDTH, HEIGHT = 640, 384
# Every 4th frame of a 24 fps clip: neighbouring frames are near copies.
EVERY = 4
PASTED = ("top", "root", "stone", "metal")


class Sample:
    def __init__(self, clip: Labels, number: int):
        self.frame, self.labels, self.zone = clip.frames[number], clip.classes(number), clip.zone


def cut_outs(samples: list[Sample]) -> dict[str, list[tuple[np.ndarray, np.ndarray]]]:
    """Single pieces with their masks, by class. Ones cut off by the edge of the frame are left out."""
    pieces: dict[str, list] = {name: [] for name in PASTED}
    for sample in samples:
        for name in PASTED:
            mask = (sample.labels == INDEX[name]).astype(np.uint8)
            count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
            for index in range(1, count):
                x, y, w, h, area = stats[index]
                if area >= 700 and x > 2 and y > 2 and x + w < SIZE[0] - 2 and y + h < SIZE[1] - 2:
                    pieces[name].append((sample.frame[y : y + h, x : x + w].copy(), (labels[y : y + h, x : x + w] == index).astype(np.uint8)))
    return pieces


def paste(frame: np.ndarray, labels: np.ndarray, pieces: dict[str, list]) -> None:
    for _ in range(random.choice((0, 1, 2, 3, 4))):
        name = random.choice([name for name in PASTED if pieces[name]])
        image, mask = random.choice(pieces[name])
        h, w = mask.shape
        scale, angle = random.uniform(0.6, 1.3), random.uniform(-180, 180)
        side = int(np.hypot(w, h) * scale) + 4
        matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, scale)
        matrix[:, 2] += side / 2 - w / 2, side / 2 - h / 2
        image = cv2.warpAffine(image, matrix, (side, side), borderMode=cv2.BORDER_REPLICATE)
        mask = cv2.warpAffine(mask * 255, matrix, (side, side))
        image = np.clip(image * random.uniform(0.8, 1.2), 0, 255)
        x, y = random.randint(0, SIZE[0] - side), random.randint(0, SIZE[1] - side)
        soft = cv2.GaussianBlur(mask, (3, 3), 0)[..., None] / 255.0
        area = frame[y : y + side, x : x + side]
        area[:] = (soft * image + (1 - soft) * area).astype(np.uint8)
        labels[y : y + side, x : x + side][mask > 127] = INDEX[name]


def shake(frame: np.ndarray, labels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Flipped, turned a little, nearer or farther, lighter or darker, sometimes blurred as a moving layer is."""
    matrix = cv2.getRotationMatrix2D((SIZE[0] / 2, SIZE[1] / 2), random.uniform(-6, 6), random.uniform(0.9, 1.35))
    matrix[:, 2] += random.uniform(-90, 90), random.uniform(-60, 60)
    frame = cv2.warpAffine(frame, matrix, SIZE, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    labels = cv2.warpAffine(labels, matrix, SIZE, flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_REFLECT_101)
    for axis in (0, 1):
        if random.random() < 0.5:
            frame, labels = cv2.flip(frame, axis), cv2.flip(labels, axis)
    if random.random() < 0.3:
        length = random.choice((3, 5, 7, 9))
        frame = cv2.blur(frame, (1, length))
    gain = random.uniform(0.8, 1.2) * np.array([random.uniform(0.95, 1.05) for _ in range(3)])
    frame = np.clip(255 * (np.clip(frame * gain, 0, 255) / 255) ** random.uniform(0.85, 1.2), 0, 255).astype(np.uint8)
    return frame, labels


def tensors(frame: np.ndarray, labels: np.ndarray, zone: dict) -> tuple[np.ndarray, np.ndarray]:
    """What the worker gives the model, and the class of each of its pixels; OUTSIDE is not scored."""
    crop, inside, left, top = zone_crop(frame, zone)
    tensor, (gain, _, pad_x, pad_y) = CaneSegmenter.tensor(crop, WIDTH, HEIGHT)
    wanted = labels[top : top + crop.shape[0], left : left + crop.shape[1]].copy()
    wanted[~inside] = OUTSIDE
    target = np.full((HEIGHT, WIDTH), OUTSIDE, np.uint8)
    h, w = max(1, round(crop.shape[0] * gain)), max(1, round(crop.shape[1] * gain))
    pad_x, pad_y = int(pad_x), int(pad_y)
    target[pad_y : pad_y + h, pad_x : pad_x + w] = cv2.resize(wanted, (w, h), interpolation=cv2.INTER_NEAREST)
    return tensor[0], target


class Clips(torch.utils.data.Dataset):
    def __init__(self, samples: list[Sample], pieces: dict[str, list], repeat: int):
        self.samples, self.pieces, self.repeat = samples, pieces, repeat

    def __len__(self) -> int:
        return len(self.samples) * self.repeat

    def __getitem__(self, index: int):
        sample = self.samples[index % len(self.samples)]
        frame, labels = sample.frame.copy(), sample.labels.copy()
        if random.random() < 0.5:
            paste(frame, labels, self.pieces)
        # One in five as the worker will see it.
        if random.random() < 0.8:
            frame, labels = shake(frame, labels)
        tensor, target = tensors(frame, labels, sample.zone)
        return torch.from_numpy(tensor), torch.from_numpy(target.astype(np.int64))


def seed_worker(_: int) -> None:
    random.seed(torch.initial_seed() % 2**32)


def class_weights(samples: list[Sample]) -> torch.Tensor:
    """Rare classes count for more, but by the square root: full weight makes the model see stones everywhere."""
    counts = np.zeros(len(CANE_CLASSES))
    for sample in samples:
        counts += np.bincount(sample.labels.ravel(), minlength=len(CANE_CLASSES))
    shares = counts / counts.sum()
    weights = np.where(shares > 0, np.clip(np.sqrt(shares.max() / np.maximum(shares, 1e-9)), 1, 6), 0)
    print("share of pixels:", ", ".join(f"{name} {100 * share:.2f}%" for name, share in zip(CANE_CLASSES, shares)))
    return torch.tensor(weights, dtype=torch.float32)


class Logits(nn.Module):
    """The model without half of what the class weights added to the rare classes.

    With all of it left in, leaves and tops covered 1.6 times the area they should. With all of it taken off, thin leaves
    were lost. Half gave the best overlap for leaves, and no class did worse than with it left in.
    """

    def __init__(self, model: nn.Module, weights: torch.Tensor):
        super().__init__()
        self.model = model
        self.register_buffer("extra", 0.5 * torch.log(torch.where(weights > 0, weights, 1.0)).view(1, -1, 1, 1))

    def forward(self, image):
        return self.model(image)["out"] - self.extra


def train(samples: list[Sample], epochs: int, batch: int, workers: int) -> Logits:
    model = lraspp_mobilenet_v3_large(weights=LRASPP_MobileNet_V3_Large_Weights.COCO_WITH_VOC_LABELS_V1)
    head = model.classifier
    head.low_classifier = nn.Conv2d(head.low_classifier.in_channels, len(CANE_CLASSES), 1)
    head.high_classifier = nn.Conv2d(head.high_classifier.in_channels, len(CANE_CLASSES), 1)
    data = Clips(samples, cut_outs(samples), 1)
    print("pieces to paste:", {name: len(found) for name, found in data.pieces.items()})
    loader = torch.utils.data.DataLoader(data, batch_size=batch, shuffle=True, drop_last=True, num_workers=workers, worker_init_fn=seed_worker, persistent_workers=workers > 0)
    optimizer = torch.optim.AdamW([{"params": model.backbone.parameters(), "lr": 4e-4}, {"params": head.parameters(), "lr": 2e-3}], weight_decay=1e-4)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, max_lr=[4e-4, 2e-3], total_steps=epochs * len(loader), pct_start=0.15)
    weights = class_weights(samples)
    loss_of = nn.CrossEntropyLoss(weight=weights, ignore_index=OUTSIDE)
    for epoch in range(epochs):
        model.train()
        started, total = time.time(), 0.0
        for image, target in loader:
            loss = loss_of(model(image)["out"], target)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            schedule.step()
            total += loss.item()
        print(f"epoch {epoch + 1}/{epochs} loss {total / len(loader):.4f} {time.time() - started:.0f} s", flush=True)
    return Logits(model, weights).eval()


def export(model: Logits, path: Path) -> None:
    torch.onnx.export(model, torch.zeros(1, 3, HEIGHT, WIDTH), str(path), input_names=["image"], output_names=["logits"], opset_version=17)
    written = onnx.load(str(path))
    entry = written.metadata_props.add()
    entry.key, entry.value = "names", str(dict(enumerate(CANE_CLASSES)))
    onnx.save(written, str(path))


def score(path: Path, clips: list[Labels], title: str) -> None:
    """Through the worker's own CaneSegmenter: overlap by class, and the two shares against the labels'."""
    segmenter = CaneSegmenter(str(path), ["CPUExecutionProvider"])
    both, either = np.zeros(len(CANE_CLASSES)), np.zeros(len(CANE_CLASSES))
    print(title)
    for clip in clips:
        rates = []
        # Between the frames trained on.
        for number in [number + EVERY // 2 for number in clip.numbers(EVERY) if number + EVERY // 2 in set(clip.numbers(1))]:
            frame = clip.frames[number]
            class_map = segmenter.segment(frame, clip.zone, 0.0, False)
            rows, columns = class_map.labels.shape
            wanted = clip.classes(number)[class_map.top : class_map.top + rows, class_map.left : class_map.left + columns]
            inside = class_map.labels != OUTSIDE
            for index in range(len(CANE_CLASSES)):
                seen, meant = (class_map.labels == index) & inside, (wanted == index) & inside
                both[index] += (seen & meant).sum()
                either[index] += (seen | meant).sum()
            rates.append([share for labels in (class_map.labels[inside], wanted[inside]) for share in shares(labels)])
        mean = 100 * np.mean(rates, axis=0)
        print(f"  {clip.name}: roots and soil {mean[0]:.1f}% (labels {mean[2]:.1f}%), leaves and tops {mean[1]:.1f}% (labels {mean[3]:.1f}%)")
    print("  IoU:", ", ".join(f"{name} {both[index] / either[index]:.2f}" if either[index] else f"{name} none" for index, name in enumerate(CANE_CLASSES)))


def shares(labels: np.ndarray) -> tuple[float, float]:
    counts = np.bincount(labels, minlength=len(CANE_CLASSES))
    material = max(1, counts.sum() - counts[INDEX["belt"]])
    return (counts[INDEX["root"]] + counts[INDEX["soil"]]) / material, (counts[INDEX["leaf"]] + counts[INDEX["top"]]) / material


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--train", nargs="+", type=Path, required=True)
    parser.add_argument("--test", nargs="*", type=Path, default=[])
    parser.add_argument("--videos", type=Path, default=Path("sample-data/videos"))
    parser.add_argument("--out", type=Path, default=Path("models/cane.onnx"))
    parser.add_argument("--epochs", type=int, default=60)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    # The loader forks, and a child that inherits OpenCV threads crashes.
    cv2.setNumThreads(0)
    random.seed(0)
    torch.manual_seed(0)
    clips = [Labels(path, args.videos) for path in args.train]
    samples = [Sample(clip, number) for clip in clips for number in clip.numbers(EVERY)]
    print(len(samples), "frames from", ", ".join(clip.name for clip in clips))
    export(train(samples, args.epochs, args.batch, args.workers), args.out)
    print("wrote", args.out)
    score(args.out, clips, "On the clips trained on, frames in between:")
    if args.test:
        score(args.out, [Labels(path, args.videos) for path in args.test], "On clips not trained on:")


if __name__ == "__main__":
    main()
