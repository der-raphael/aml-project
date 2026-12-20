"""Summarize saved B5 predictions and build local, ungraded review materials."""
import math
import random
import time
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw

import evaluate_traffic_sign_detector as b4

CONFIGS = {"precision": (0.75, 0.30), "balanced": (0.25, 0.50), "recall": (0.05, 0.50)}
FLOORS = (16, 20)
REVIEW_SEED = 20261223
MASK_SEED = 20261224


def size_pass(box: dict, floor: int) -> bool:
    # B4 thresholds operate on continuous native edges, before rasterization.
    return min(box["width"], box["height"]) >= floor


def pixel_box(box: dict) -> tuple[int, int, int, int]:
    left, top, right, bottom = box["xyxy"]
    return math.floor(left), math.floor(top), math.ceil(right), math.ceil(bottom)


def summarize(by_country: dict, availability: dict) -> tuple[list, list, list]:
    yields, distributions, scaling = [], [], []
    for country, records in by_country.items():
        metadata = availability[country]
        for config, (confidence, nms) in CONFIGS.items():
            started = time.perf_counter()
            selected = [(row, prediction["boxes"], b4.select(prediction["boxes"], confidence, nms)[0])
                        for row, prediction in records]
            nms_seconds = time.perf_counter() - started
            for floor in FLOORS:
                started = time.perf_counter()
                contributors = Counter()
                sequences = set()
                crops = []
                for row, boxes, kept in selected:
                    image_crops = [boxes[index] for index in kept if size_pass(boxes[index], floor)]
                    if image_crops:
                        contributors[row["contributor_id"]] += 1
                        sequences.add(row["sequence_id"])
                        crops.extend(image_crops)
                count = contributors.total()
                key = dict(country=country, configuration=config, minimum_pixels=floor)
                retention = count / len(records)
                stats = {}
                for dimension in ("width", "height", "shorter_side"):
                    values = [box[dimension] for box in crops]
                    for stat in (min, median, max):
                        stats[f"{dimension}_{stat.__name__}_px"] = round(stat(values), 3) if values else ""
                yields.append(dict(
                    **key, confidence=confidence, nms_iou=nms, processed_images=len(records),
                    retained_crops=len(crops), retained_images=count, retained_percent=100 * retention,
                    distinct_contributors=len(contributors), distinct_sequences=len(sequences),
                    largest_contributor_percent=100 * max(contributors.values(), default=0) / count if count else "",
                    top5_contributor_percent=100 * sum(n for _, n in contributors.most_common(5)) / count if count else "",
                    **stats, forward_seconds=sum(p["forward_seconds"] for _, p in records),
                    pipeline_seconds=sum(p["pipeline_seconds"] for _, p in records),
                    shared_config_nms_seconds=nms_seconds,
                    floor_summary_seconds=time.perf_counter() - started))
                for row, _, _ in selected:
                    contributor = row["contributor_id"]
                    distributions.append(dict(**key, contributor_id=contributor, source_images=1,
                                              retained_images=contributors[contributor],
                                              retained_image_share=contributors[contributor] / count if count else ""))
                for target in (300, 600, 1000):
                    needed = (target * len(records) + count - 1) // count if count else None
                    scaling.append(dict(
                        **key, target_predicted_positive_images=target, pilot_image_yield=retention,
                        estimated_source_images=needed, archive_00_images=metadata["archive_00_images"],
                        training_images=metadata["training_images"],
                        archive_00_contributors=metadata["archive_00_unique_contributors"],
                        training_contributors=metadata["training_unique_contributors"],
                        estimate_within_archive_count=needed <= int(metadata["archive_00_images"])
                        if needed is not None else ""))
    return yields, distributions, scaling


def review_materials(output: Path, by_country: dict, write_csv) -> None:
    rng = random.Random(REVIEW_SEED)
    groups = defaultdict(list)
    for country, records in by_country.items():
        for row, prediction in records:
            boxes = prediction["boxes"]
            for index in b4.select(boxes, *CONFIGS["precision"])[0]:
                box = boxes[index]
                if size_pass(box, 16):
                    band = "20_plus" if size_pass(box, 20) else "16_to_under_20"
                    groups[country, band].append((row, index, box))
    for group in groups.values():
        rng.shuffle(group)
    chosen = []
    while len(chosen) < 60 and any(groups.values()):
        for key, group in sorted(groups.items()):
            if group and len(chosen) < 60:
                chosen.append((*group.pop(), key[1]))
    crops = output / "crops"
    sheets = output / "contact_sheets"
    crops.mkdir(exist_ok=True)
    sheets.mkdir(exist_ok=True)
    review = []
    for start in range(0, len(chosen), 12):
        batch = chosen[start:start + 12]
        page = sheets / f"crops_{start // 12 + 1:02}.png"
        native_width = max(pixel_box(box)[2] - pixel_box(box)[0] for _, _, box, _ in batch)
        native_height = max(pixel_box(box)[3] - pixel_box(box)[1] for _, _, box, _ in batch)
        tile_width = max(340, native_width + 190)
        tile_height = max(250, native_height + 66)
        sheet = Image.new("RGB", (tile_width * 3, tile_height * math.ceil(len(batch) / 3)), "#f0f3f5")
        draw = ImageDraw.Draw(sheet)
        for offset, (row, index, box, band) in enumerate(batch):
            country = row["country_code"]
            image_id = row["image_id"]
            crop_id = f"{country}_{image_id}_{index}"
            path = crops / f"{crop_id}.png"
            with Image.open(output / row["image_path"]) as source:
                crop = source.convert("RGB").crop(pixel_box(box))
            crop.save(path)
            enlarged = crop.resize(tuple(round(edge * 160 / max(crop.size)) or 1 for edge in crop.size),
                                   Image.Resampling.NEAREST)
            x, y = offset % 3 * tile_width + 10, offset // 3 * tile_height + 8
            draw.text((x, y), crop_id, fill="black")
            draw.text((x, y + 18), f"{crop.width} x {crop.height} px | conf {box['confidence']:.3f}",
                      fill="black")
            draw.text((x, y + 36), "Native 1:1", fill="black")
            draw.text((x + native_width + 10, y + 36), "Magnified (nearest)", fill="black")
            sheet.paste(crop, (x, y + 54))
            sheet.paste(enlarged, (x + native_width + 10, y + 54))
            review.append(dict(crop_id=crop_id, image_id=image_id, country=country,
                               confidence=round(box["confidence"], 6), predicted_size_band=band,
                               predicted_width_px=round(box["width"], 3),
                               predicted_height_px=round(box["height"], 3),
                               crop_width_px=crop.width, crop_height_px=crop.height,
                               crop_path=path.relative_to(output).as_posix(),
                               contact_sheet=page.relative_to(output).as_posix(),
                               quality="", notes=""))
        sheet.save(page)
    review_path = output / "crop_quality_review.csv"
    # Never erase owner-entered reviews during a repeat analysis.
    if review and not review_path.exists():
        write_csv(review_path, review)


def masking_examples(output: Path, by_country: dict, write_csv) -> None:
    folder = output / "masking"
    folder.mkdir(exist_ok=True)
    rng = random.Random(MASK_SEED)
    examples = []
    for country, records in by_country.items():
        candidates = []
        for row, prediction in records:
            boxes = prediction["boxes"]
            kept = [boxes[i] for i in b4.select(boxes, *CONFIGS["recall"])[0]]
            if kept:
                candidates.append((row, kept))
        for row, boxes in rng.sample(candidates, min(2, len(candidates))):
            with Image.open(output / row["image_path"]) as source:
                original = source.convert("RGB")
            masked = original.copy()
            mask = Image.new("1", original.size)
            for box in boxes:
                x1, y1, x2, y2 = pixel_box(box)
                mask.paste(1, (x1, y1, x2, y2))
            masked.paste((0, 0, 0), (0, 0, *masked.size), mask)
            stem = f"{country}_{row['image_id']}"
            masked.save(folder / f"{stem}_masked.png")
            pair = Image.new("RGB", (original.width * 2, original.height + 24), "white")
            pair.paste(original, (0, 24))
            pair.paste(masked, (original.width, 24))
            labels = ImageDraw.Draw(pair)
            labels.text((10, 5), f"{stem} - original", fill="black")
            labels.text((original.width + 10, 5), "Recall candidate - no crop-size floor", fill="black")
            pair.save(folder / f"{stem}_comparison.png")
            examples.append(dict(country=country, image_id=row["image_id"], boxes=len(boxes),
                                 below_16_boxes=sum(not size_pass(box, 16) for box in boxes),
                                 masked_pixels=mask.convert("L").histogram()[255], total_pixels=original.width * original.height,
                                 original_path=row["image_path"],
                                 masked_path=f"masking/{stem}_masked.png",
                                 comparison_path=f"masking/{stem}_comparison.png"))
    if examples:
        write_csv(folder / "examples.csv", examples)


def analyze(output: Path, rows: list[dict], write_csv) -> None:
    saved = b4.read_json(output / "predictions.json")
    b4.require(saved["manifest_sha256"] == b4.digest(output / "sample_manifest.csv"),
               "Saved predictions do not match manifest")
    by_country = defaultdict(list)
    for row, prediction in zip(rows, saved["images"], strict=True):
        width, height = int(row["width"]), int(row["height"])
        b4.require((row["image_id"], width, height) ==
                   (prediction["image_id"], prediction["width"], prediction["height"]),
                   "Prediction row differs from manifest")
        for box in prediction["boxes"]:
            b4.require(b4.valid_box(box["xyxy"], width, height)
                       and saved["settings"]["confidence"] <= box["confidence"] <= 1
                       and all(box[k] == value for k, value in b4.dimensions(box["xyxy"]).items()),
                       f"Invalid saved box for {row['image_id']}")
        by_country[row["country_code"]].append((row, prediction))
    # B2 already computed availability using the complete training CSV and archive join.
    availability = {r["country"]: r for r in b4.read_csv(b4.TABLES / "country_candidates.csv")}
    yields, distributions, scaling = summarize(by_country, availability)
    tables = output / "tables"
    tables.mkdir(exist_ok=True)
    write_csv(tables / "crop_yield.csv", yields)
    write_csv(tables / "contributor_distribution.csv", distributions)
    write_csv(tables / "scaling_requirements.csv", scaling)
    review_materials(output, by_country, write_csv)
    masking_examples(output, by_country, write_csv)
    print(f"Analyzed {len(rows)} images from saved predictions: {output}")
