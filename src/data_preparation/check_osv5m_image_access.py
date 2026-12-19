"""Bounded OSV-5M image access pilot; run from the project root.

Uses only the existing CSV. All network response bodies share one 50 MB limit.
No URLs, tokens, or response bodies from failed requests are recorded.
"""
from __future__ import annotations

import csv
import io
import json
import struct
import time
import urllib.error
import urllib.request
import zlib
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data/raw/osv5m/image_access_pilot"
SAMPLE = ROOT / "data/raw/osv5m/train_metadata_sample.csv"
REVISION = "cff33609b56b54d8743b7ee7a416eb8433e9a681"
LIMIT = 50_000_000
DEADLINE = 30 * 60
TIMEOUT = 15
started = time.monotonic()
used = 0
requests_log: list[dict] = []


def get(url: str, byte_range: str | None = None) -> tuple[bytes, dict]:
    global used
    entry = {"status": None, "content_type": None, "bytes": 0, "duration_seconds": None,
             "content_range": None, "error": None}
    began = time.monotonic()
    data = bytearray()
    try:
        if time.monotonic() - started >= DEADLINE or used >= LIMIT:
            raise RuntimeError("Investigation time or byte budget exhausted")
        headers = {"Accept-Encoding": "identity", "User-Agent": "osv5m-access-pilot/1.0"}
        if byte_range:
            headers["Range"] = f"bytes={byte_range}"
        request = urllib.request.Request(url, headers=headers)
        try:
            response = urllib.request.urlopen(request, timeout=TIMEOUT)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            entry["status"] = response.status
            entry["content_type"] = response.headers.get("Content-Type")
            entry["content_range"] = response.headers.get("Content-Range")
            # Never stream an entire archive if the server ignores Range.
            if byte_range and response.status != 206:
                entry["error"] = "Range request not honored"
            else:
                while used < LIMIT and time.monotonic() - started < DEADLINE:
                    chunk = response.read(min(65536, LIMIT - used))
                    if not chunk:
                        break
                    data.extend(chunk)
                    used += len(chunk)
                if used >= LIMIT or time.monotonic() - started >= DEADLINE:
                    entry["error"] = "Budget or deadline reached; response may be incomplete"
    except Exception as error:
        # Exception messages may contain signed URLs or credentials.
        entry["error"] = type(error).__name__
    entry["bytes"] = len(data)
    entry["duration_seconds"] = round(time.monotonic() - began, 3)
    requests_log.append(entry)
    return bytes(data), entry


def select() -> list[dict[str, str]]:
    with SAMPLE.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    selected = []
    for country in sorted({row["country"] for row in rows if row["country"]}):
        candidates = [row for row in rows if row["country"] == country]
        first = candidates[0]
        second = next((r for r in candidates[1:] if r["creator_id"] != first["creator_id"] and r["sequence"] != first["sequence"]), None)
        second = second or next((r for r in candidates[1:] if r["sequence"] != first["sequence"]), candidates[1])
        selected.extend([first, second])
    return selected


def save_image(data: bytes, row: dict, attempt: dict, evidence: str) -> bool:
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            attempt.update(decoded=True, width=image.width, height=image.height, format=image.format,
                           correspondence=evidence, failure_reason=None)
            image.convert("RGB").save(OUTPUT / f'{row["id"]}.jpg', quality=95)
        return True
    except Exception as error:
        attempt.update(decoded=False, width=None, height=None, correspondence=evidence,
                       failure_reason=f"Image decode failed: {type(error).__name__}")
        return False


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rows = select()
    attempts: list[dict] = []
    successful: set[str] = set()
    for row in rows:
        data, info = get(row["thumb_original_url"])
        attempt = {"id": row["id"], "country": row["country"], "method": "stored_url", **info,
                   "decoded": False, "width": None, "height": None,
                   "correspondence": "URL taken directly from this CSV row; content identity not independently verified",
                   "failure_reason": info["error"] or (f'HTTP {info["status"]}' if info["status"] != 200 else None)}
        if info["status"] == 200 and not info["error"] and save_image(data, row, attempt, attempt["correspondence"]):
            successful.add(row["id"])
        attempts.append(attempt)

    # Inspect central directories in archive order; no complete ZIP is downloaded.
    archives = []
    for number in range(98):
        if len(successful) == len(rows) or used >= LIMIT or time.monotonic() - started >= DEADLINE:
            break
        url = f"https://huggingface.co/datasets/osv5m/osv5m/resolve/{REVISION}/images/train/{number:02}.zip"
        tail, info = get(url, "-65557")
        archive = {"archive": f"{number:02}.zip", "tail_request": info, "index_request": None, "result": None}
        archives.append(archive)
        if info["status"] != 206 or info["error"]:
            archive["result"] = "Tail range unavailable"
            break
        pos = tail.rfind(b"PK\x05\x06")
        if pos < 0 or len(tail) < pos + 22:
            archive["result"] = "ZIP end-of-central-directory not found"
            break
        _, disk, cd_disk, count_disk, count, size, offset, comment = struct.unpack_from("<4s4H2LH", tail, pos)
        if disk or cd_disk or count == 65535 or offset == 0xffffffff or size == 0xffffffff:
            archive["result"] = "Multi-disk or ZIP64 index unsupported"
            break
        if size > LIMIT - used:
            archive["result"] = "Central directory exceeds remaining budget"
            break
        central, ci = get(url, f"{offset}-{offset + size - 1}")
        archive["index_request"] = ci
        if ci["status"] != 206 or ci["error"] or len(central) != size:
            archive["result"] = "Central directory retrieval failed"
            break
        cursor = 0
        found = 0
        while cursor + 46 <= len(central) and central[cursor:cursor + 4] == b"PK\x01\x02":
            fields = struct.unpack_from("<4s6H3L5H2L", central, cursor)
            method, compressed, uncompressed = fields[4], fields[8], fields[9]
            name_len, extra_len, comment_len, local_offset = fields[10], fields[11], fields[12], fields[16]
            name = central[cursor + 46:cursor + 46 + name_len].decode("utf-8", errors="replace")
            cursor += 46 + name_len + extra_len + comment_len
            match = next((r for r in rows if r["id"] not in successful and Path(name).stem == r["id"]), None)
            if not match:
                continue
            found += 1
            # Local header plus filename/extra and payload; request header first.
            hdr, hi = get(url, f"{local_offset}-{local_offset + 29}")
            attempt = {"id": match["id"], "country": match["country"], "method": "hf_zip_member",
                       **hi, "decoded": False, "width": None, "height": None,
                       "correspondence": f"Archive {number:02}.zip member filename stem equals metadata ID",
                       "failure_reason": None}
            if len(hdr) == 30 and hdr[:4] == b"PK\x03\x04" and method in (0, 8):
                nlen, xlen = struct.unpack_from("<HH", hdr, 26)
                start = local_offset + 30 + nlen + xlen
                payload, pi = get(url, f"{start}-{start + compressed - 1}")
                attempt.update(pi)
                attempt["bytes"] += hi["bytes"]
                attempt["duration_seconds"] = round(hi["duration_seconds"] + pi["duration_seconds"], 3)
                try:
                    if pi["status"] != 206 or pi["error"] or len(payload) != compressed:
                        raise ValueError("incomplete range")
                    image_bytes = zlib.decompress(payload, -15) if method == 8 else payload
                    if len(image_bytes) != uncompressed:
                        raise ValueError("size mismatch")
                    if save_image(image_bytes, match, attempt, attempt["correspondence"]):
                        successful.add(match["id"])
                except Exception as error:
                    attempt["failure_reason"] = f"Member extraction failed: {type(error).__name__}"
            else:
                attempt["failure_reason"] = "Invalid local header or unsupported compression"
            attempts.append(attempt)
        archive["result"] = f"Index parsed; {found} matching members"
    images = []
    for row in rows:
        path = OUTPUT / f'{row["id"]}.jpg'
        if row["id"] in successful:
            with Image.open(path) as image:
                thumb = ImageOps.contain(image.convert("RGB"), (360, 240))
                images.append((row, thumb.copy(), image.size))
    if images:
        sheet = Image.new("RGB", (740, ((len(images) + 1) // 2) * 280), "white")
        draw = ImageDraw.Draw(sheet)
        for i, (row, thumb, (w, h)) in enumerate(images):
            x, y = (i % 2) * 370, (i // 2) * 280
            sheet.paste(thumb, (x, y))
            draw.text((x + 3, y + 243), f'{row["id"]} | {row["country"]} | {w}x{h}', fill="black")
        sheet.save(OUTPUT / "contact_sheet.jpg", quality=90)
    else:
        sheet = Image.new("RGB", (740, 100), "white")
        ImageDraw.Draw(sheet).text((15, 35), "No images were successfully retrieved in this run.", fill="black")
        sheet.save(OUTPUT / "contact_sheet.jpg", quality=90)
    manifest = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "limit_bytes": LIMIT,
                "total_response_body_bytes": used, "elapsed_seconds": round(time.monotonic() - started, 3),
                "selection_rule": "Sorted country; first row; then first row with different creator and sequence, else first different sequence, else second row",
                "selection": [{k: r[k] for k in ("id", "country", "creator_id", "sequence")} for r in rows],
                "attempts": attempts, "archive_scans": archives,
                "mapillary": "Not attempted: no credentials supplied; current API authentication not verified",
                "successful_ids": sorted(successful)}
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"selected": len(rows), "successes": len(successful), "bytes": used,
                      "archives_scanned": len(archives), "elapsed_seconds": manifest["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
