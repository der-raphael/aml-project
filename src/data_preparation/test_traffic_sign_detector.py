"""Prepare ten local images, or run the pinned MTSD smoke test with --infer."""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import importlib.util
import json
import shutil
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import torch
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/osv5m"
PROCESSED = ROOT / "data/processed/osv5m"
PILOT = PROCESSED / "traffic_sign_detector_smoke_test"
WEIGHT = ROOT / "models/detector_pilot/yolov4_MTSD.pt"
WEIGHT_SHA = "88da256b623a2859e8b7ce7d44f3a87cf764e3fd666235bcdc3891394d59425b"
CONFIG_REV = "21a6c91aefdf070bf465a49f6b04fc02ae76f88b"
CONFIG_SHA = "dac6d58001e85163fe1938366fe179508131ff7bf1bacd427a6e1952ec1f74a2"
SIZE = 960
CONFIDENCE = 0.01
IOU = 0.45
REQUESTED = ["914759479345402", "251767643396409", "378358676831964", "1291608787907758", "259149815957124"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    PILOT.mkdir(parents=True, exist_ok=True)
    with (PROCESSED / "image_quality_sample.csv").open(encoding="utf-8", newline="") as handle:
        sample = list(csv.DictReader(handle))
    selected = list(REQUESTED)
    for row in sample:
        if row["id"] not in selected:
            selected.append(row["id"])
        if len(selected) == 10:
            break
    with (PROCESSED / "archive_00_metadata.csv").open(encoding="utf-8", newline="") as handle:
        metadata = {row["id"]: row for row in csv.DictReader(handle) if row["id"] in selected}
    if len(metadata) != 10:
        raise ValueError(f"Expected 10 metadata records; found {len(metadata)}")
    originals = PILOT / "originals"
    originals.mkdir(exist_ok=True)
    images = []
    with zipfile.ZipFile(RAW / "images/train/00.zip") as archive:
        for image_id in selected:
            row = metadata[image_id]
            output = originals / f"{image_id}.jpg"
            with archive.open(row["zip_member_path"]) as source, output.open("wb") as target:
                shutil.copyfileobj(source, target)
            with Image.open(output) as image:
                image.load()
                images.append({"id": image_id, "country": row["country"], "zip_member_path": row["zip_member_path"],
                               "width": image.width, "height": image.height, "format": image.format,
                               "file_bytes": output.stat().st_size, "sha256": sha256(output)})
    manifest = {"timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "selection": "Five requested IDs then first five distinct IDs in existing image-quality sample file order",
                "images": images,
                "first_candidate": {"name": "SegTrackDetect MTSD YOLOv4", "checkpoint_size": WEIGHT.stat().st_size if WEIGHT.exists() else None,
                                    "checkpoint_sha256": sha256(WEIGHT) if WEIGHT.exists() else None,
                                    "torch_jit_load_available": hasattr(torch.jit, "load"),
                                    "inference_attempted": False,
                                    "blocker": "Documented torch.jit.load API unavailable" if not hasattr(torch.jit, "load") else "Preflight only: inference implementation not yet validated"},
                "fallback": {"name": "Ultralytics YOLO-World", "clip_installed": importlib.util.find_spec("clip") is not None,
                             "inference_attempted": False,
                             "blocker": "CLIP missing; automatic dependency installation prohibited"},
                "torch_version": torch.__version__, "cuda_available": torch.cuda.is_available(),
                "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
                "predictions": None}
    (PILOT / "preflight_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


def class_names() -> list[str]:
    # Read the pinned upstream configuration as data; never import or execute it.
    path = PILOT / "upstream_yolo_config.py.txt"
    if sha256(path) != CONFIG_SHA:
        raise ValueError("Class configuration does not match the reviewed upstream revision")
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            if any(isinstance(target, ast.Name) and target.id == "MTSD" for target in node.targets):
                return ast.literal_eval(next(k.value for k in node.value.keywords if k.arg == "classes"))
    raise ValueError("MTSD class definitions not found")


def preprocess(image: Image.Image) -> tuple[torch.Tensor, int, int]:
    from torchvision.transforms.functional import to_tensor
    import torch.nn.functional as F

    width, height = image.size
    scale = min(1.0, SIZE / max(width, height))
    resized_w, resized_h = round(width * scale), round(height * scale)
    pixels = to_tensor(image.convert("RGB")).unsqueeze(0)
    if scale < 1:
        pixels = F.interpolate(pixels, size=(resized_h, resized_w), mode="bilinear", align_corners=False)
        pixels = (pixels * 255).to(torch.uint8).float() / 255
    return F.pad(pixels, (0, SIZE - resized_w, 0, SIZE - resized_h), value=0.56), resized_w, resized_h


def postprocess(raw: torch.Tensor, *, limits: dict | None = None) -> torch.Tensor:
    from torchvision.ops import box_iou, nms

    # Source: SegTrackDetect detector/configs/yolo.py, with finite-box filtering.
    raw = raw.float()
    raw = raw[(raw[:, 4] > CONFIDENCE) & raw.isfinite().all(dim=1)]
    scores = raw[:, 4:5] * raw[:, 5:]
    anchors, labels = torch.where(scores > CONFIDENCE)
    scores = scores[anchors, labels]
    top = scores.argsort(descending=True)[:30000]
    centers = raw[anchors[top], :4]
    labels, scores = labels[top], scores[top]
    boxes = torch.cat((centers[:, :2] - centers[:, 2:] / 2, centers[:, :2] + centers[:, 2:] / 2), 1)
    offset_boxes = boxes + labels[:, None] * 4096
    nms_indices = nms(offset_boxes, scores, IOU)
    if limits is not None:
        limits.update(candidate_labels=len(anchors), nms_survivors=len(nms_indices),
                      candidate_truncated=max(0, len(anchors) - 30000),
                      detection_truncated=max(0, len(nms_indices) - 500))
    keep = nms_indices[:500]
    if 1 < len(boxes) < 3000:
        overlap = box_iou(offset_boxes[keep], offset_boxes) > IOU
        weights = overlap * scores[None]
        boxes[keep] = (weights @ boxes) / weights.sum(1, keepdim=True)
        keep = keep[overlap.sum(1) > 1]
    return torch.cat((boxes[keep], scores[keep, None], labels[keep, None]), 1).cpu()


def infer() -> None:
    if not callable(getattr(torch.jit, "load", None)):
        raise RuntimeError("Run --infer in the pinned detector environment")
    if sha256(WEIGHT) != WEIGHT_SHA:
        raise ValueError("Checkpoint does not match the reviewed release copy")
    names = class_names()
    manifest = json.loads((PILOT / "preflight_manifest.json").read_text(encoding="utf-8"))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    gpu = device.type == "cuda"
    if gpu:
        torch.cuda.reset_peak_memory_stats(device)
    # Use the public loader for the reviewed upstream artifact, not torch.load
    # with disabled restrictions or a private re-export of the missing API.
    start = time.perf_counter()
    model = torch.jit.load(str(WEIGHT), map_location=device).eval()
    dtype = next(model.parameters()).dtype
    if gpu:
        torch.cuda.synchronize(device)
    load_seconds = time.perf_counter() - start
    output = PILOT / "mtsd"
    annotated = output / "annotated"
    annotated.mkdir(parents=True, exist_ok=True)
    sheet = Image.new("RGB", (1320, 1000), "white")
    sheet_draw = ImageDraw.Draw(sheet)
    results = []
    with torch.inference_mode():
        for index, row in enumerate(manifest["images"]):
            path = PILOT / "originals" / f'{row["id"]}.jpg'
            if sha256(path) != row["sha256"]:
                raise ValueError(f"Original differs from manifest: {path.name}")
            with Image.open(path) as source:
                image = source.convert("RGB")
            pipeline_start = time.perf_counter()
            tensor, rw, rh = preprocess(image)
            tensor = tensor.to(device=device, dtype=dtype)
            if gpu:
                torch.cuda.synchronize(device)
            start = time.perf_counter()
            raw = model(tensor)[0]
            if gpu:
                torch.cuda.synchronize(device)
            seconds = time.perf_counter() - start
            if raw.ndim != 3 or raw.shape[0] != 1 or raw.shape[2] != 5 + len(names):
                raise ValueError(f"Unexpected detector tensor {raw.shape}")
            draw = ImageDraw.Draw(image)
            boxes = []
            width, height = image.size
            for x1, y1, x2, y2, score, label in postprocess(raw[0]).tolist():
                x1, x2 = [min(width, max(0, x * width / rw)) for x in (x1, x2)]
                y1, y2 = [min(height, max(0, y * height / rh)) for y in (y1, y2)]
                if x2 <= x1 or y2 <= y1:
                    continue
                label = int(label)
                boxes.append(dict(xyxy=[x1, y1, x2, y2], confidence=score, class_id=label,
                                  class_name=names[label], width=x2-x1, height=y2-y1))
                draw.rectangle((x1, y1, x2, y2), outline="yellow", width=2)
            pipeline_seconds = time.perf_counter() - pipeline_start
            image.save(annotated / f'{row["id"]}.png')
            thumb = ImageOps.contain(image, (430, 222))
            sx, sy = index % 3 * 440, index // 3 * 250
            sheet.paste(thumb, (sx, sy))
            sheet_draw.text((sx + 3, sy + 225), f'{row["id"]} | {row["country"]} | {len(boxes)} boxes', fill="black")
            results.append({**row, "resized_wh": [rw, rh], "forward_seconds": seconds,
                            "pipeline_seconds": pipeline_seconds, "boxes": boxes})
            print(f'{row["id"]}: {len(boxes)} boxes, {seconds:.3f}s', flush=True)
    sheet.save(output / "contact_sheet.jpg", quality=92)
    report = dict(model="SegTrackDetect MTSD YOLOv4", weight_sha256=WEIGHT_SHA,
                  config_revision=CONFIG_REV, torch_version=torch.__version__, device=str(device),
                  gpu_name=torch.cuda.get_device_name(device) if gpu else None, dtype=str(dtype),
                  load_seconds=load_seconds, peak_gpu_allocated_bytes=torch.cuda.max_memory_allocated(device) if gpu else None,
                  peak_gpu_reserved_bytes=torch.cuda.max_memory_reserved(device) if gpu else None,
                  settings=dict(size=SIZE, batch=1, resize="downscale only; bilinear", padding="right/bottom 0.56",
                                confidence=CONFIDENCE, iou=IOU, multi_label=True, merge=True, max_det=500),
                  images=results)
    (output / "predictions.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--infer", action="store_true", help="Run the pinned MTSD checkpoint on prepared inputs")
    if parser.parse_args().infer:
        infer()
    else:
        main()
