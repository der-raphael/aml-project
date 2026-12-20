"""Freeze, collect, and evaluate WP1.2.3 B4 detector predictions."""
import argparse
import csv
import hashlib
import json
import math
import shutil
import time
from collections import Counter
from pathlib import Path
from statistics import mean, median

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed/detector_validation"
FROZEN = DATA / "frozen"
PREDICTIONS = DATA / "predictions.json"
TABLES = ROOT / "reports/tables/wp1_2_3"
FIGURES = ROOT / "reports/figures/wp1_2_3"
THRESHOLDS = (0.01, 0.05, 0.10, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60, 0.75, 0.90)
NMS = (None, 0.30, 0.50, 0.70)
SIZES = (0, 5, 10, 16, 20, 24, 32, 48)
GT_FILES = ("annotations.json", "sample_manifest.csv")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hashes(folder):
    return {name: digest(folder / name) for name in GT_FILES}


def read_json(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), f"Duplicate JSON keys in {path}")
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def save_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def verify_frozen():
    frozen = hashes(FROZEN)
    expected = dict(line.split()[::-1] for line in (FROZEN / "SHA256SUMS.txt").read_text().splitlines())
    require(frozen == hashes(DATA) == expected, "Ground-truth checksums differ")
    return frozen


def valid_box(box, width, height):
    return (len(box) == 4 and all(math.isfinite(edge) for edge in box)
            and 0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height)


def category(box):
    return "uncertain" if box["uncertain"] else box["facing"]


def load_ground_truth(folder):
    rows = read_csv(folder / "sample_manifest.csv")
    annotations = read_json(folder / "annotations.json")
    entries = annotations["images"]
    require(annotations["schema_version"] == 1, "Unsupported annotation schema")
    require(len(rows) == len(entries) == 100 and {r["image_id"] for r in rows} == entries.keys(),
            "Expected 100 unique manifest IDs and matching annotation entries")
    for key in ("contributor_id", "sequence_id"):
        values = {row[key].strip() for row in rows}
        require(len(values) == 100 and not {v for v in values if v.lower() in ("", "nan", "none")},
                f"Expected 100 nonmissing unique {key}s")
    countries = Counter(row["country_code"] for row in rows)
    require(countries == {"DE": 34, "GB": 33, "IT": 33}, f"Unexpected countries: {countries}")
    exports = {path.relative_to(DATA).as_posix() for path in (DATA / "images").glob("*.jpg")}
    require(exports == {row["image_path"] for row in rows}, "Export and manifest paths differ")
    counts = Counter()
    for row in rows:
        image_id = row["image_id"]
        entry = entries[image_id]
        status = "reviewed_with_signs" if entry["boxes"] else "reviewed_no_signs"
        require(entry["status"] == status, f"Invalid or incomplete review: {image_id}")
        counts[status] += 1
        with Image.open(DATA / row["image_path"]) as image:
            image.load()
            require(image.size == (int(row["width"]), int(row["height"])), f"Invalid image size: {image_id}")
            for box in entry["boxes"]:
                require(all(type(v) is int for v in box["xyxy"]) and valid_box(box["xyxy"], *image.size)
                        and type(box["uncertain"]) is bool and box["facing"] in ("front", "rear", "uncertain")
                        and (box["facing"] != "uncertain" or box["uncertain"]), f"Invalid annotation: {image_id}")
                counts[category(box)] += 1
    return rows, entries, counts


def freeze():
    before = hashes(DATA)
    rows, entries, counts = load_ground_truth(DATA)
    backup = DATA / "backups/pre_extension_45"
    for filename, folder in (("SHA256SUMS.txt", backup), ("original_images_SHA256SUMS.txt", DATA)):
        lines = (backup / filename).read_text().splitlines()
        if folder == DATA:
            require([line.split()[1] for line in lines] == [r["image_path"] for r in rows[:45]],
                    "Original image list differs")
        for line in lines:
            expected, name = line.split()
            require(digest(folder / name) == expected, f"Backup checksum differs: {name}")
    old = read_json(backup / "annotations.json")["images"]
    require(len(old) == 45 and all(entries.get(k) == v for k, v in old.items()), "Original annotations differ")
    require((DATA / GT_FILES[1]).read_bytes().startswith((backup / GT_FILES[1]).read_bytes()),
            "Original manifest is not an exact prefix")
    require(hashes(DATA) == before, "Live files changed during verification")
    FROZEN.mkdir(exist_ok=True)
    for name in GT_FILES:
        if not (FROZEN / name).exists():
            shutil.copyfile(DATA / name, FROZEN / name)
    require(hashes(FROZEN) == before, "Existing frozen files differ")
    checksum_path = FROZEN / "SHA256SUMS.txt"
    if not checksum_path.exists():
        checksum_path.write_text("".join(f"{sha}  {name}\n" for name, sha in before.items()), encoding="utf-8")
    verify_frozen()
    print(json.dumps(dict(images=len(rows), countries=Counter(r["country_code"] for r in rows),
                          counts=counts, boxes=sum(counts[k] for k in ("front", "rear", "uncertain")),
                          original_entries_preserved=len(old), sha256=before), indent=2))


def dimensions(box):
    width, height = box[2]-box[0], box[3]-box[1]
    return dict(width=width, height=height, area=width*height, shorter_side=min(width, height))


def to_native(coords, width, height, rw, rh):
    return [min(bound, max(0, edge * bound / resized))
            for edge, bound, resized in zip(coords, (width, height)*2, (rw, rh)*2)]


def collect():
    import torch

    import test_traffic_sign_detector as smoke

    frozen = verify_frozen()
    rows, _, _ = load_ground_truth(FROZEN)
    require(not PREDICTIONS.exists(), "Predictions already exist; reuse them via evaluate")
    require(torch.cuda.is_available(), "CUDA is required for B4 inference")
    require(smoke.sha256(smoke.WEIGHT) == smoke.WEIGHT_SHA, "Checkpoint checksum differs")
    names = smoke.class_names()
    device = torch.device("cuda:0")
    torch.cuda.init()
    torch.cuda.reset_peak_memory_stats(device)
    started = time.perf_counter()
    model = torch.jit.load(str(smoke.WEIGHT), map_location=device).eval()
    dtype = next(model.parameters()).dtype
    torch.cuda.synchronize(device)
    load_seconds = time.perf_counter() - started
    images = []
    with torch.inference_mode():
        for row in rows:
            pipeline_start = time.perf_counter()
            with Image.open(DATA / row["image_path"]) as source:
                image = source.convert("RGB")
            width, height = image.size
            tensor, rw, rh = smoke.preprocess(image)
            tensor = tensor.to(device=device, dtype=dtype)
            torch.cuda.synchronize(device)
            forward_start = time.perf_counter()
            raw = model(tensor)[0]
            torch.cuda.synchronize(device)
            forward_seconds = time.perf_counter() - forward_start
            require(raw.ndim == 3 and raw.shape[0] == 1 and raw.shape[2] == 5 + len(names),
                    f"Unexpected tensor shape {raw.shape}")
            limits = {}
            boxes = []
            discarded = 0
            for x1, y1, x2, y2, score, label in smoke.postprocess(raw[0], limits=limits).tolist():
                preprocessed = [x1, y1, x2, y2]
                xyxy = to_native(preprocessed, width, height, rw, rh)
                if not valid_box(xyxy, width, height):
                    discarded += 1
                    continue
                boxes.append(dict(xyxy=xyxy, input_xyxy=preprocessed, confidence=score,
                                  class_id=int(label), class_name=names[int(label)], **dimensions(xyxy)))
            images.append(dict(image_id=row["image_id"], width=width, height=height, resized_wh=[rw, rh],
                               forward_seconds=forward_seconds, pipeline_seconds=time.perf_counter()-pipeline_start,
                               clipping_discarded=discarded, limits=limits, boxes=boxes))
            if len(images) % 10 == 0:
                print(f"Processed {len(images)}/100", flush=True)
    require(verify_frozen() == frozen, "Ground truth changed during inference")
    save_json(PREDICTIONS, dict(
        ground_truth_sha256=frozen, checkpoint_sha256=smoke.WEIGHT_SHA, config_revision=smoke.CONFIG_REV,
        config_sha256=smoke.CONFIG_SHA, gpu=torch.cuda.get_device_name(device), device=str(device),
        torch_version=torch.__version__, cuda_version=torch.version.cuda, dtype=str(dtype),
        load_seconds=load_seconds, runtime_seconds=time.perf_counter()-started,
        peak_gpu_allocated_bytes=torch.cuda.max_memory_allocated(device),
        peak_gpu_reserved_bytes=torch.cuda.max_memory_reserved(device),
        settings=dict(size=smoke.SIZE, batch=1, resize="downscale only; bilinear",
                      padding="right/bottom 0.56", confidence=smoke.CONFIDENCE, class_aware_iou=smoke.IOU,
                      multi_label=True, merge=True, candidate_limit=30000, max_det=500), images=images))



def iou(a, b):
    overlap = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    return overlap / (dimensions(a)["area"] + dimensions(b)["area"] - overlap)


def select(predictions, confidence, nms):
    kept, suppressed = [], {}
    for idx in sorted(range(len(predictions)), key=lambda idx: (-predictions[idx]["confidence"], idx)):
        if predictions[idx]["confidence"] < confidence:
            continue
        suppressor = next((k for k in kept if nms is not None
                           and iou(predictions[k]["xyxy"], predictions[idx]["xyxy"]) > nms), None)
        if suppressor is None:
            kept.append(idx)
        else:
            suppressed[idx] = suppressor
    return kept, suppressed


def match(entry, predictions, indices, overlap, target):
    boxes = entry["boxes"]
    eligible = [i for i, g in enumerate(boxes)
                if category(g) == "front" or (target == "confirmed" and category(g) == "rear")]
    excluded = set(range(len(boxes))) - set(eligible)
    missed = set(eligible)
    matches, duplicates, ignored, false_positives = {}, [], [], []
    for idx in indices:
        scores = [iou(predictions[idx]["xyxy"], g["xyxy"]) for g in boxes]
        candidates = [i for i in eligible if i in missed and scores[i] >= overlap]
        if candidates:
            gt = max(candidates, key=scores.__getitem__)
            matches[idx] = (gt, scores[gt])
            missed.remove(gt)
        elif any(scores[i] >= overlap for i in eligible):
            duplicates.append(idx)
            false_positives.append(idx)
        elif any(scores[i] >= overlap for i in excluded):
            ignored.append(idx)
        else:
            false_positives.append(idx)
    require(len(matches)+len(missed) == len(eligible), "Ground-truth accounting failed")
    require(len(matches)+len(ignored)+len(false_positives) == len(indices), "Prediction accounting failed")
    return dict(matches=matches, missed=sorted(missed), duplicates=duplicates, ignored=ignored,
                fp=false_positives, excluded=sorted(excluded), eligible=eligible)


def ratio(num, denom):
    return num / denom if denom else None


def metrics(records):
    tp = sum(len(r["matches"]) for r in records)
    fp = sum(len(r["fp"]) for r in records)
    fn = sum(len(r["missed"]) for r in records)
    ignored = sum(len(r["ignored"]) for r in records)
    overlaps = [score for r in records for _, score in r["matches"].values()]
    negative = [r for r in records if r["entry"]["status"] == "reviewed_no_signs"]
    neg_fp = sum(len(r["fp"]) for r in negative)
    neg_with_fp = sum(bool(r["fp"]) for r in negative)
    rear = sum(category(g) == "rear" for r in records for g in r["entry"]["boxes"])
    rear_tp = sum(category(r["entry"]["boxes"][idx]) == "rear"
                  for r in records for idx, _ in r["matches"].values())
    require(tp+fp+ignored == sum(len(r["kept"]) for r in records), "Aggregate prediction accounting failed")
    require(tp+fn == sum(len(r["eligible"]) for r in records), "Aggregate ground-truth accounting failed")
    return dict(reviewed_images=len(records), eligible=tp+fn, retained=tp+fp+ignored, tp=tp, fp=fp, fn=fn,
                ignored=ignored, duplicates=sum(len(r["duplicates"]) for r in records),
                precision=ratio(tp, tp+fp), recall=ratio(tp, tp+fn), f1=ratio(2*tp, 2*tp+fp+fn),
                mean_iou=mean(overlaps) if overlaps else None, median_iou=median(overlaps) if overlaps else None,
                negative_images=len(negative), negative_fp=neg_fp, negative_with_fp=neg_with_fp,
                fp_per_negative=ratio(neg_fp, len(negative)), negative_fp_image_rate=ratio(neg_with_fp, len(negative)),
                confirmed_rear=rear, rear_tp=rear_tp)


def evaluate_setting(dataset, score, nms=None, overlap=0.50, target="front"):
    results = []
    for record in dataset:
        kept, suppressed = select(record["predictions"], score, nms)
        result = match(record["entry"], record["predictions"], kept, overlap, target)
        results.append(dict(**record, kept=kept, suppressed=suppressed, **result))
    return results


def adjacent_losses(baseline, suppressed_records):
    cases = []
    for before, after in zip(baseline, suppressed_records):
        for removed, suppressor in after["suppressed"].items():
            if removed not in before["matches"]:
                continue
            lost = before["matches"][removed][0]
            if lost in after["missed"]:
                kept = before["matches"].get(suppressor, (None, None))[0]
                cases.append(dict(image_id=before["image_id"], removed_prediction=removed,
                                  suppressor_prediction=suppressor, lost_gt=lost, other_gt=kept))
    return cases


def crop_metrics(records, minimum):
    gt_counts, pred_counts, hit_counts, filtered_hits = [], [], [], []
    for r in records:
        boxes = r["entry"]["boxes"]
        eligible = {idx for idx in r["eligible"] if dimensions(boxes[idx]["xyxy"])["shorter_side"] >= minimum}
        crops = {idx for idx in r["kept"] if r["predictions"][idx]["shorter_side"] >= minimum}
        hits = {idx for idx, (gt, _) in r["matches"].items() if gt in eligible}
        gt_counts.append(len(eligible))
        pred_counts.append(len(crops))
        hit_counts.append(len(hits))
        filtered_hits.append(len(hits & crops))
    return dict(minimum=minimum, eligible_gt=sum(gt_counts), images_with_eligible_gt=sum(map(bool, gt_counts)),
                retained_crops=sum(pred_counts), images_with_retained_crops=sum(map(bool, pred_counts)),
                matched_eligible=sum(hit_counts), images_with_matched_eligible=sum(map(bool, hit_counts)),
                conditional_recall=ratio(sum(hit_counts), sum(gt_counts)),
                matched_after_crop_filter=sum(filtered_hits), images_with_matched_crop=sum(map(bool, filtered_hits)))


def write_table(name, rows):
    with (TABLES / f"{name}.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_predictions(rows, entries, frozen):
    report = read_json(PREDICTIONS)
    require(report["ground_truth_sha256"] == frozen, "Predictions were collected for different ground truth")
    require([p["image_id"] for p in report["images"]] == [row["image_id"] for row in rows],
            "Prediction IDs differ from manifest")
    dataset = []
    for row, image in zip(rows, report["images"]):
        width, height = image["width"], image["height"]
        require((width, height) == (int(row["width"]), int(row["height"])), "Prediction/image dimensions differ")
        size = report["settings"]["size"]
        scale = min(1.0, size/max(width, height))
        rw, rh = image["resized_wh"]
        require((rw, rh) == (round(width*scale), round(height*scale)), "Invalid resized dimensions")
        for p in image["boxes"]:
            require(valid_box(p["xyxy"], width, height) and 0.01 <= p["confidence"] <= 1
                    and type(p["class_id"]) is int and p["class_id"] >= 0, "Invalid prediction")
            require(all(math.isfinite(edge) for edge in p["input_xyxy"])
                    and p["xyxy"] == to_native(p["input_xyxy"], width, height, rw, rh), "Transform mismatch")
            require(all(p[k] == v for k,v in dimensions(p["xyxy"]).items()), "Invalid box dimensions")
        dataset.append(dict(**row, entry=entries[row["image_id"]], predictions=image["boxes"]))
    return dataset


def evaluate(*, visuals=False):
    frozen = verify_frozen()
    rows, entries, _ = load_ground_truth(FROZEN)
    dataset = load_predictions(rows, entries, frozen)
    TABLES.mkdir(parents=True, exist_ok=True)
    summary = []
    for target in ("front", "confirmed"):
        for overlap in (0.30, 0.50, 0.75):
            result = metrics(evaluate_setting(dataset, 0.25, overlap=overlap, target=target))
            summary.append(dict(target=target, iou=overlap, confidence=0.25, **result,
                                rear_recall=ratio(result["rear_tp"], result["confirmed_rear"])
                                if target == "confirmed" else None))
    write_table("detector_evaluation_summary", summary)
    thresholds, suppression, losses = [], [], []
    for confidence in THRESHOLDS:
        baseline = evaluate_setting(dataset, confidence)
        baseline_metrics = metrics(baseline)
        thresholds.append(dict(confidence=confidence, **baseline_metrics))
        for nms in NMS:
            records = evaluate_setting(dataset, confidence, nms)
            cases = adjacent_losses(baseline, records)
            losses.extend(dict(confidence=confidence, nms=nms, **case) for case in cases)
            result = metrics(records)
            deltas = {f"delta_{k}": result[k]-baseline_metrics[k]
                      if result[k] is not None and baseline_metrics[k] is not None else None
                      for k in ("precision", "recall", "f1")}
            suppression.append(dict(confidence=confidence, nms=nms or "none",
                                    suppressed=sum(len(r["suppressed"]) for r in records),
                                    adjacent_loss_candidates=len(cases), **result, **deltas))
    write_table("confidence_threshold_results", thresholds)
    write_table("duplicate_suppression_results", suppression)
    save_json(DATA / "adjacent_loss_candidates.json", losses)

    configurations = [("reference", 0.25, None), ("candidate", 0.25, 0.50),
                      ("precision", 0.75, 0.30), ("recall", 0.05, 0.50)]
    crops = []
    for label, confidence, nms in configurations:
        records = evaluate_setting(dataset, confidence, nms)
        crops.extend(dict(setting=label, confidence=confidence, nms=nms or "none", **crop_metrics(records, size))
                     for size in SIZES)
    write_table("crop_size_results", crops)
    countries = []
    for country in ("DE", "GB", "IT"):
        group = [r for r in dataset if r["country_code"] == country]
        category_counts = Counter(category(g) for r in group for g in r["entry"]["boxes"])
        country_results = evaluate_setting(group, 0.25, 0.50)
        countries.append(dict(country=country, confidence=0.25, nms=0.50,
                              all_annotations=sum(category_counts.values()),
                              confirmed_signs=category_counts["front"]+category_counts["rear"],
                              front=category_counts["front"], rear=category_counts["rear"],
                              uncertain=category_counts["uncertain"], **metrics(country_results),
                              **crop_metrics(country_results, 16)))
    write_table("country_detector_results", countries)
    save_json(DATA / "annotation_box_dimensions.json", {
        r["image_id"]: [dict(**g, **dimensions(g["xyxy"])) for g in r["entry"]["boxes"]] for r in dataset
    })
    if visuals:
        from traffic_sign_evaluation_figures import generate_figures

        generate_figures(dataset, thresholds, suppression, crops, losses)
    require(verify_frozen() == frozen, "Ground truth changed during evaluation")
    print(f"Evaluated {len(dataset)} images from saved predictions")



def self_test():
    a, b, c = [0, 0, 10, 10], [10, 0, 20, 10], [30, 0, 38, 10]
    front = dict(xyxy=a, facing="front", uncertain=False)
    rear = dict(xyxy=b, facing="rear", uncertain=False)
    uncertain = dict(xyxy=c, facing="front", uncertain=True)
    preds = [dict(xyxy=box, confidence=score, **dimensions(box))
             for box, score in ((a, 0.9), (a, 0.8), (b, 0.7), (c, 0.2))]
    entry = dict(boxes=[front, rear, uncertain], status="reviewed_with_signs")
    negative = dict(boxes=[], status="reviewed_no_signs")
    assert iou(a, a) == 1 and iou(a, b) == 0
    assert match(entry, preds, [0], 0.5, "front")["matches"] == {0: (0, 1)}
    assert match(entry, preds, [2], 0.5, "front")["ignored"] == [2]
    assert match(entry, preds, [3], 0.5, "front")["ignored"] == [3]
    assert match(entry, preds, [2, 0], 0.5, "confirmed")["matches"] == {2: (1, 1), 0: (0, 1)}
    assert match(entry, preds, [], 0.5, "front")["missed"] == [0]
    assert match(negative, preds, [], 0.5, "front")["eligible"] == []
    assert match(negative, preds, [1], 0.5, "front")["fp"] == [1]
    overlapping = dict(boxes=[dict(rear, xyxy=a), front], status="reviewed_with_signs")
    result = match(overlapping, preds, [0, 1, 3], 0.5, "front")
    assert result["matches"] == {0: (1, 1)} and result["duplicates"] == [1]
    assert result["fp"] == [1, 3] and result["ignored"] == []
    assert select(preds, 0.7, None) == ([0, 1, 2], {})
    assert select(preds, 0.7, 0.5) == ([0, 2], {1: 0})
    dataset = [dict(entry=entry, predictions=preds), dict(entry=negative, predictions=preds)]
    records = evaluate_setting(dataset, 0.2)
    assert metrics(records)["negative_fp"] == 4
    assert crop_metrics(records, 9)["retained_crops"] == 6
    assert crop_metrics(records, 10)["matched_after_crop_filter"] == 1
    assert crop_metrics(records, 11)["conditional_recall"] is None
    assert metrics(evaluate_setting([], 0.25))["precision"] is None
    print("Synthetic evaluation checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "collect", "evaluate", "self-test"))
    parser.add_argument("--visuals", action="store_true", help="Generate plots, overlays and contact sheets during evaluation")
    args = parser.parse_args()
    if args.action == "evaluate":
        evaluate(visuals=args.visuals)
    else:
        {"freeze": freeze, "collect": collect, "self-test": self_test}[args.action]()
