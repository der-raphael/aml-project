"""Export an independent, contributor-aware OSV-5M validation sample."""

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image

from annotate_detector_validation import validate

ROOT = Path(__file__).resolve().parents[2]
OSV = ROOT / "data/processed/osv5m"
OUTPUT = ROOT / "data/processed/detector_validation"
COUNTRIES = ("DE", "GB", "IT")
PER_COUNTRY = 15
SEED = 20261220
EXTENSION_SEED = 20261221
EXTENSION_COUNTS = {"DE": 19, "GB": 18, "IT": 18}
BACKUP = OUTPUT / "backups/pre_extension_45"
MISSING = {"", "nan", "null", "none"}


def smoke_ids() -> set[str]:
    smoke = json.loads(
        (OSV / "traffic_sign_detector_smoke_test/preflight_manifest.json").read_text(
            encoding="utf-8"
        )
    )
    excluded = {str(image["id"]) for image in smoke["images"]}
    if not excluded:
        raise ValueError("The smoke-test input manifest has no image IDs.")
    return excluded


def select_rows(
    *,
    seed: int = SEED,
    counts: dict[str, int] | None = None,
    existing: tuple[dict[str, str], ...] = (),
) -> list[dict[str, str]]:
    counts = counts if counts is not None else dict.fromkeys(COUNTRIES, PER_COUNTRY)
    contributors = {row["contributor_id"] for row in existing}
    sequences = {row["sequence_id"] for row in existing}
    image_ids = {row["image_id"] for row in existing}
    excluded = smoke_ids() | image_ids
    pools = {country: defaultdict(list) for country in COUNTRIES}
    with (OSV / "archive_00_metadata.csv").open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if (
                row["country"] in pools
                and row["id"] not in excluded
                and row["creator_id"].strip().lower() not in MISSING
                and row["sequence"].strip().lower() not in MISSING
            ):
                pools[row["country"]][row["creator_id"]].append(row)

    rng = random.Random(seed)
    selected = []
    for round_index in range(max(counts.values())):
        for country in COUNTRIES:
            if round_index >= counts[country]:
                continue
            eligible = {}
            for contributor, rows in sorted(pools[country].items()):
                if contributor in contributors:
                    continue
                available = [
                    row for row in rows
                    if row["sequence"] not in sequences and row["id"] not in image_ids
                ]
                if available:
                    eligible[contributor] = sorted(available, key=lambda row: row["id"])
            if not eligible:
                raise ValueError(f"No unused contributor and sequence available for {country}.")
            contributor = rng.choice(list(eligible))
            row = rng.choice(eligible[contributor])
            contributors.add(contributor)
            sequences.add(row["sequence"])
            image_ids.add(row["id"])
            selected.append(row)
    return selected


def export_rows(
    rows: list[dict[str, str]], staged: Path, seed: int
) -> list[dict[str, str | int]]:
    archive = ROOT / "data/raw/osv5m/images/train/00.zip"
    (staged / "images").mkdir(parents=True)
    manifest = []
    with ZipFile(archive) as source:
        for row in rows:
            image_id = row["id"]
            if not image_id.isascii() or not image_id.isdecimal():
                raise ValueError(f"Invalid image ID: {image_id!r}")
            data = source.read(row["zip_member_path"])
            with Image.open(BytesIO(data)) as image:
                image.load()
                if image.format != "JPEG" or image.getexif().get(274, 1) != 1:
                    raise ValueError(f"Expected an upright JPEG: {image_id}")
                width, height = image.size
            path = Path("images") / f"{image_id}.jpg"
            (staged / path).write_bytes(data)
            manifest.append(dict(
                image_id=image_id, country_code=row["country"],
                contributor_id=row["creator_id"], sequence_id=row["sequence"],
                archive_member_path=row["zip_member_path"], image_path=path.as_posix(),
                width=width, height=height, sampling_seed=seed,
            ))
    return manifest


def check_sample(rows: tuple | list, counts: dict[str, int]) -> None:
    if Counter(row["country_code"] for row in rows) != counts:
        raise ValueError("Unexpected country counts.")
    for field in ("image_id", "contributor_id", "sequence_id"):
        ids = {row[field] for row in rows}
        if len(ids) != len(rows) or any(value.strip().lower() in MISSING for value in ids):
            raise ValueError(f"Repeated or missing {field}.")
    if smoke_ids().intersection(row["image_id"] for row in rows):
        raise ValueError("Sample overlaps the smoke test.")


def extension() -> None:
    """Append a single verified round from the checksummed pre-extension backup."""
    manifest_name, annotations_name = "sample_manifest.csv", "annotations.json"
    names = (manifest_name, annotations_name)
    snapshots = {name: (BACKUP / name).read_bytes() for name in names}
    checksums = {}
    for line in (BACKUP / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ", 1)
        checksums[name] = digest
    for name, content in snapshots.items():
        if sha256(content).hexdigest() != checksums[name] or (OUTPUT / name).read_bytes() != content:
            raise ValueError(f"Original file does not match the recorded backup: {name}")

    with (BACKUP / manifest_name).open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        existing = tuple(reader)
        fields = reader.fieldnames
    check_sample(existing, dict.fromkeys(COUNTRIES, PER_COUNTRY))
    annotations = json.loads(snapshots[annotations_name])
    original_entries = annotations["images"]
    if annotations["schema_version"] != 1 or original_entries.keys() != {
        row["image_id"] for row in existing
    }:
        raise ValueError("Original annotations do not match the manifest.")
    for row in existing:
        entry = original_entries[row["image_id"]]
        validate(entry, int(row["width"]), int(row["height"]))
        if entry["status"] == "unreviewed":
            raise ValueError(f"Original image is not reviewed: {row['image_id']}")

    selected = select_rows(seed=EXTENSION_SEED, counts=EXTENSION_COUNTS, existing=existing)
    with TemporaryDirectory(dir=OUTPUT) as temp:
        staged = Path(temp)
        additional = export_rows(selected, staged, EXTENSION_SEED)
        check_sample([*existing, *additional], {
            country: PER_COUNTRY + EXTENSION_COUNTS[country] for country in COUNTRIES
        })
        manifest_path = staged / manifest_name
        manifest_path.write_bytes(snapshots[manifest_name])
        with manifest_path.open("a", encoding="utf-8", newline="") as file:
            csv.DictWriter(file, fieldnames=fields).writerows(additional)
        new_entries = {
            row["image_id"]: {"status": "unreviewed", "boxes": []} for row in additional
        }
        annotations["images"] = {**original_entries, **new_entries}
        (staged / annotations_name).write_text(
            json.dumps(annotations, indent=2) + "\n", encoding="utf-8"
        )
        for name, content in snapshots.items():
            if (OUTPUT / name).read_bytes() != content:
                raise ValueError(f"Dataset changed during staging: {name}")

        published = []
        replaced = []
        try:
            for path in (staged / "images").iterdir():
                target = OUTPUT / "images" / path.name
                target.hardlink_to(path)  # Atomic and refuses to replace an existing image.
                published.append(target)
            for name in names:
                (staged / name).replace(OUTPUT / name)
                replaced.append(name)
        except OSError:
            for name in reversed(replaced):
                (staged / name).write_bytes(snapshots[name])
                (staged / name).replace(OUTPUT / name)
            for path in published:
                path.unlink()
            raise
    print(f"Appended {len(additional)} unreviewed images to the 45 reviewed originals.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extend-to-100", action="store_true", help=(
        "Append to the checksummed 45-image dataset. Stop the annotator before running."
    ))
    if parser.parse_args().extend_to_100:
        extension()
        return
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite an existing validation dataset: {OUTPUT}")
    selected = select_rows()
    with TemporaryDirectory(dir=OUTPUT.parent) as temp:
        staged = Path(temp) / OUTPUT.name
        manifest = export_rows(selected, staged, SEED)
        annotations = {
            row["image_id"]: {"status": "unreviewed", "boxes": []} for row in manifest
        }

        with (staged / "sample_manifest.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(manifest[0]))
            writer.writeheader()
            writer.writerows(manifest)
        (staged / "annotations.json").write_text(
            json.dumps({"schema_version": 1, "images": annotations}, indent=2) + "\n",
            encoding="utf-8",
        )
        staged.rename(OUTPUT)
    print(f"Prepared {len(manifest)} unreviewed images in {OUTPUT.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
