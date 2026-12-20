"""Run the independent B5 OSV-5M archive 00 suitability pilot offline."""
import argparse
import csv
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

import evaluate_traffic_sign_detector as b4
import prepare_detector_validation_sample as sampling

ROOT = sampling.ROOT
OUTPUT = ROOT / "data/processed/osv5m/detector_suitability"
MANIFEST = "sample_manifest.csv"
SEED = 20261222
COUNTS = dict.fromkeys(sampling.COUNTRIES, 100)


def write_csv(path: Path, rows: list[dict]) -> None:
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def select_sample() -> list[dict]:
    b4.verify_frozen()
    prior = b4.read_csv(b4.FROZEN / MANIFEST)
    smoke_ids = sampling.smoke_ids()
    smoke = [row for row in b4.read_csv(sampling.OSV / "archive_00_metadata.csv")
             if row["id"] in smoke_ids]
    b4.require({row["id"] for row in smoke} == smoke_ids, "Smoke metadata incomplete")
    prior.extend(dict(image_id=row["id"], contributor_id=row["creator_id"],
                      sequence_id=row["sequence"]) for row in smoke)
    return sampling.select_rows(seed=SEED, counts=COUNTS, existing=tuple(prior))


def prepare(output: Path) -> None:
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "pilot"
        rows = sampling.export_rows(select_sample(), stage, SEED)
        sampling.check_sample(rows, COUNTS)
        write_csv(stage / MANIFEST, rows)
        stage.rename(output)


def collect(output: Path, rows: list[dict]) -> None:
    import torch

    import test_traffic_sign_detector as detector

    b4.require(torch.cuda.is_available(), "CUDA is required for B5 inference")
    b4.require(detector.sha256(detector.WEIGHT) == detector.WEIGHT_SHA,
               "Checkpoint checksum differs")
    names = detector.class_names()
    device = torch.device("cuda:0")
    torch.cuda.init()
    torch.cuda.reset_peak_memory_stats(device)
    started = time.perf_counter()
    model = torch.jit.load(str(detector.WEIGHT), map_location=device).eval()
    dtype = next(model.parameters()).dtype
    torch.cuda.synchronize(device)
    load_seconds = time.perf_counter() - started
    images = []
    with torch.inference_mode():
        for row in rows:
            pipeline_start = time.perf_counter()
            with Image.open(output / row["image_path"]) as source:
                image = source.convert("RGB")
            width, height = image.size
            b4.require(image.size == (int(row["width"]), int(row["height"])),
                       f"Image dimensions differ: {row['image_id']}")
            tensor, rw, rh = detector.preprocess(image)
            tensor = tensor.to(device=device, dtype=dtype)
            torch.cuda.synchronize(device)
            forward_start = time.perf_counter()
            raw = model(tensor)[0]
            torch.cuda.synchronize(device)
            forward_seconds = time.perf_counter() - forward_start
            b4.require(raw.ndim == 3 and raw.shape[0] == 1 and raw.shape[2] == 5 + len(names),
                       f"Unexpected tensor shape {raw.shape}")
            limits = {}
            boxes = []
            discarded = 0
            for x1, y1, x2, y2, score, label in detector.postprocess(raw[0], limits=limits).tolist():
                input_box = [x1, y1, x2, y2]
                box = b4.to_native(input_box, width, height, rw, rh)
                if not b4.valid_box(box, width, height):
                    discarded += 1
                    continue
                boxes.append(dict(xyxy=box, input_xyxy=input_box, confidence=score,
                                  class_id=int(label), class_name=names[int(label)],
                                  **b4.dimensions(box)))
            images.append(dict(image_id=row["image_id"], width=width, height=height,
                               resized_wh=[rw, rh], forward_seconds=forward_seconds,
                               pipeline_seconds=time.perf_counter() - pipeline_start,
                               clipping_discarded=discarded, limits=limits, boxes=boxes))
            if len(images) % 25 == 0:
                print(f"Processed {len(images)}/{len(rows)}", flush=True)
    b4.save_json(output / "predictions.json", dict(
        manifest_sha256=b4.digest(output / MANIFEST), checkpoint_sha256=detector.WEIGHT_SHA,
        config_revision=detector.CONFIG_REV, config_sha256=detector.CONFIG_SHA,
        gpu=torch.cuda.get_device_name(device), device=str(device),
        torch_version=torch.__version__, cuda_version=torch.version.cuda, dtype=str(dtype),
        load_seconds=load_seconds, runtime_seconds=time.perf_counter() - started,
        peak_gpu_allocated_bytes=torch.cuda.max_memory_allocated(device),
        peak_gpu_reserved_bytes=torch.cuda.max_memory_reserved(device),
        settings=dict(size=detector.SIZE, batch=1, resize="downscale only; bilinear",
                      padding="right/bottom 0.56", confidence=detector.CONFIDENCE,
                      class_aware_iou=detector.IOU, multi_label=True, merge=True,
                      candidate_limit=30000, max_det=500), images=images))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("collect", "analyze"))
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    output = args.output.resolve()
    if args.stage == "collect":
        if not output.exists():
            prepare(output)
        b4.require(not (output / "predictions.json").exists(), "Reuse predictions via analyze")
    rows = b4.read_csv(output / MANIFEST)
    sampling.check_sample(rows, COUNTS)
    if args.stage == "collect":
        expected = select_sample()
        for row, selected in zip(rows, expected, strict=True):
            for manifest_key, metadata_key in (("image_id", "id"), ("country_code", "country"),
                                               ("contributor_id", "creator_id"), ("sequence_id", "sequence"),
                                               ("archive_member_path", "zip_member_path")):
                b4.require(row[manifest_key] == selected[metadata_key], "Manifest differs from seeded draw")
        collect(output, rows)
    else:
        from traffic_sign_suitability_analysis import analyze

        analyze(output, rows, write_csv)


if __name__ == "__main__":
    main()
