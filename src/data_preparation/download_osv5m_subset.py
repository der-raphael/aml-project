"""Download and validate two pinned OSV-5M files without extracting the ZIP."""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import subprocess
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "data/raw/osv5m"
REV = "cff33609b56b54d8743b7ee7a416eb8433e9a681"
REPO = "https://huggingface.co/datasets/osv5m/osv5m"
FILES = ("train.csv", "images/train/00.zip")
REPORT = DEST / "local_acquisition_manifest.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def metadata(folder: str) -> dict:
    url = f"https://huggingface.co/api/datasets/osv5m/osv5m/tree/{REV}{folder}?recursive=false"
    with urllib.request.urlopen(url, timeout=30) as response:
        return {entry["path"]: entry for entry in json.load(response)}


def main() -> None:
    began = time.monotonic()
    DEST.mkdir(parents=True, exist_ok=True)
    info = metadata("") | metadata("/images/train")
    selected = {name: info[name] for name in FILES}
    for name, entry in selected.items():
        if entry["lfs"]["size"] != entry["size"]:
            raise ValueError(f"Inconsistent repository sizes: {name}")
    disk_before = shutil.disk_usage(DEST)
    # Reserve both files again for temporary copies, plus 10 GB for later extraction.
    reserve = 2 * sum(entry["size"] for entry in selected.values()) + 10_000_000_000
    if disk_before.free < reserve:
        raise RuntimeError(f"Insufficient free space: need conservative {reserve} bytes")
    result = {"revision": REV, "timestamp_utc": datetime.now(timezone.utc).isoformat(),
              "free_before_bytes": disk_before.free, "conservative_required_bytes": reserve,
              "files": {}, "validation": {}}
    for name, entry in selected.items():
        path = DEST / name
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".part")
        expected_hash = entry["lfs"]["oid"]
        expected_size = entry["size"]
        start = time.monotonic()
        reused = path.exists()
        if not reused:
            command = ["curl", "--location", "--fail", "--retry", "5", "--retry-delay", "2",
                       "--connect-timeout", "30", "--speed-limit", "1024", "--speed-time", "120",
                       "--continue-at", "-", "--progress-bar", "--output", str(partial),
                       f"{REPO}/resolve/{REV}/{name}"]
            subprocess.run(command, check=True)
            candidate = partial
        else:
            candidate = path
        duration = time.monotonic() - start
        actual_size = candidate.stat().st_size
        actual_hash = sha256(candidate)
        result["files"][name] = {"expected_size": expected_size, "actual_size": actual_size,
                                  "published_lfs_sha256": expected_hash, "local_sha256": actual_hash,
                                  "download_seconds": round(duration, 3), "reused": reused}
        if actual_size != expected_size or actual_hash != expected_hash:
            raise ValueError(f"Size or SHA-256 mismatch for {name}; original file retained")
        if not reused:
            partial.replace(path)
        REPORT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    archive_path = DEST / FILES[1]
    with zipfile.ZipFile(archive_path) as archive:
        members = archive.infolist()
        images = [item for item in members if not item.is_dir() and Path(item.filename).suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
        stems = {Path(item.filename).stem for item in images}
        print(f"Checking CRCs of {len(members)} ZIP entries...", flush=True)
        bad = archive.testzip()
        if bad:
            raise ValueError(f"ZIP CRC failed: {bad}")
        decoded = []
        for index in sorted({i * (len(images) - 1) // 4 for i in range(5)}):
            item = images[index]
            with archive.open(item) as source, Image.open(source) as image:
                image.load()
                decoded.append({"name": item.filename, "width": image.width, "height": image.height, "format": image.format})
        validation = {"zip_crc": "passed", "members": len(members), "image_members": len(images),
                      "unique_image_stems": len(stems), "compressed_member_bytes": sum(m.compress_size for m in members),
                      "uncompressed_member_bytes": sum(m.file_size for m in members),
                      "first_member_names": [m.filename for m in members[:10]], "decoded_samples": decoded}
    print("Streaming full CSV and matching ZIP image IDs...", flush=True)
    matched = set()
    csv_rows = 0
    with (DEST / FILES[0]).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if not reader.fieldnames or "id" not in reader.fieldnames:
            raise ValueError("CSV has no ID column")
        for row in reader:
            csv_rows += 1
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed CSV record {csv_rows}")
            if row["id"] in stems:
                matched.add(row["id"])
    validation.update(csv_records=csv_rows, matched_unique_image_stems=len(matched),
                      unmatched_image_stems=len(stems - matched),
                      decoded_samples_matching_csv=sum(Path(x["name"]).stem in matched for x in decoded))
    result["validation"] = validation
    result["free_after_bytes"] = shutil.disk_usage(DEST).free
    result["total_elapsed_seconds"] = round(time.monotonic() - began, 3)
    REPORT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
