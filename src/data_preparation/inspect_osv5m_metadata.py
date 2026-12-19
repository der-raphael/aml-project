"""Retrieve and inspect a bounded prefix of the official OSV-5M train CSV."""

import csv
import hashlib
import io
import json
import math
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

REVISION = "cff33609b56b54d8743b7ee7a416eb8433e9a681"
URL = f"https://huggingface.co/datasets/osv5m/osv5m/resolve/{REVISION}/train.csv"
MAX_BYTES = 2_000_000  # Decimal bytes, below the 10 MB task ceiling.
TARGET = 1000
OUTPUT = Path("data/raw/osv5m")
REQUIRED = ("id", "latitude", "longitude", "country", "creator_id", "sequence")


def main() -> None:
    request = Request(URL, headers={"Range": f"bytes=0-{MAX_BYTES - 1}", "Accept-Encoding": "identity"})
    with urlopen(request, timeout=60) as response:
        content_range = response.headers.get("Content-Range", "")
        match = re.fullmatch(r"bytes 0-(\d+)/(\d+)", content_range)
        if response.status != 206 or not match:
            raise RuntimeError(f"Bounded response not supported: status={response.status}, Content-Range={content_range!r}")
        length = int(match.group(1)) + 1
        if length > MAX_BYTES or length >= int(match.group(2)):
            raise RuntimeError("Invalid partial response length; no response body read")
        if response.headers.get("Content-Encoding", "identity").lower() != "identity":
            raise RuntimeError("Unexpected content encoding")
        # Never ask the HTTP response for more than the remaining budget.
        chunks = []
        remaining = length
        while remaining:
            chunk = response.read(min(65536, remaining))
            if not chunk:
                raise RuntimeError("Partial response ended prematurely")
            chunks.append(chunk)
            remaining -= len(chunk)
    payload = b"".join(chunks)
    # The prefix may end inside a quoted field; strict CSV parsing rejects that
    # trailing fragment. We need only the first TARGET complete records.
    reader = csv.reader(io.StringIO(payload.decode("utf-8-sig"), newline=""), strict=True)
    columns = next(reader)
    if len(set(columns)) != len(columns) or any(c not in columns for c in REQUIRED):
        raise RuntimeError("Unexpected CSV schema")
    rows = []
    for row in reader:
        if len(row) != len(columns):
            raise RuntimeError(f"Malformed row {len(rows) + 1}")
        rows.append(dict(zip(columns, row)))
        if len(rows) == TARGET:
            break
    if len(rows) != TARGET:
        raise RuntimeError(f"Only {len(rows)} complete records within byte budget")

    def missing(value: str) -> bool:
        return value.strip().lower() in ("", "nan", "null", "none")

    def invalid_coordinate(row: dict[str, str]) -> bool:
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
            return not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180)
        except ValueError:
            return True

    ids = Counter(row["id"] for row in rows if not missing(row["id"]))
    url_columns = [column for column in columns if "url" in column.lower()]
    indices = [0, 249, 499, 749, 999]
    # Allowlist display fields so URLs or unexpected credential-bearing fields are never printed.
    display_fields = ("id", "latitude", "longitude", "country", "creator_id", "sequence")
    report = {
        "retrieved_utc": datetime.now(timezone.utc).isoformat(), "source": URL,
        "revision": REVISION, "request_range": f"bytes=0-{MAX_BYTES - 1}",
        "status": 206, "content_range": content_range, "body_bytes_read": len(payload),
        "prefix_sha256": hashlib.sha256(payload).hexdigest(), "records": len(rows),
        "columns": columns, "required_fields": REQUIRED,
        "missing_required": {field: sum(missing(row[field]) for row in rows) for field in REQUIRED},
        "duplicate_id_extra_rows": sum(count - 1 for count in ids.values()),
        "duplicate_id_values": sum(count > 1 for count in ids.values()),
        "countries": dict(sorted(Counter(row["country"] if not missing(row["country"]) else "<missing>" for row in rows).items())),
        "unique_contributors": len({row["creator_id"] for row in rows if not missing(row["creator_id"])}),
        "unique_sequences": len({row["sequence"] for row in rows if not missing(row["sequence"])}),
        "invalid_coordinates_including_missing": sum(invalid_coordinate(row) for row in rows),
        "url_fields_nonmissing": {field: sum(not missing(row[field]) for row in rows) for field in url_columns},
        "displayed_row_numbers_1_based": [i + 1 for i in indices],
        "example_records": [{field: rows[i][field] for field in display_fields} for i in indices],
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "train_metadata_sample.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    (OUTPUT / "metadata_summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Metadata retrieval failed: {type(error).__name__}: {error}", file=sys.stderr)
        sys.exit(1)
