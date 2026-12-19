"""Bounded Mapillary API probe for three OSV-5M image IDs.

Run with MAPILLARY_ACCESS_TOKEN set. Never writes images or API responses to disk.
"""

from __future__ import annotations

import os
import json
from collections import Counter
from typing import Any
from urllib.parse import urlparse

import requests


IMAGE_IDS = ("3859149887465501", "574181207305439", "333574322129026")
API_ROOT = "https://graph.mapillary.com"
TIMEOUT = (5, 15)  # connect, read seconds
MAX_JSON_BYTES = 256_000
IMAGE_FIELDS = "id,thumb_1024_url,thumb_2048_url,thumb_original_url,width,height,creator,sequence"
DETECTION_FIELDS = "id,value,geometry"


def get_json(
    session: requests.Session, url: str, fields: str
) -> tuple[int | None, dict[str, Any] | None, str | None]:
    """Fetch one small JSON response without printing URLs or credentials."""
    try:
        with session.get(
            url, params={"fields": fields}, timeout=TIMEOUT, stream=True
        ) as response:
            status = response.status_code
            data = bytearray()
            for chunk in response.iter_content(chunk_size=8192):
                data.extend(chunk)
                if len(data) > MAX_JSON_BYTES:
                    return status, None, "response exceeds 256 KB limit"
            try:
                payload = json.loads(data)
            except ValueError:
                return status, None, "response is not valid JSON"
            if not isinstance(payload, dict):
                return status, None, "JSON response is not an object"
            if status >= 400:
                error = payload.get("error")
                code = error.get("code") if isinstance(error, dict) else None
                return status, None, f"API error code={code!r} (message withheld)"
            return status, payload, None
    except requests.RequestException as exc:
        return None, None, f"request failed: {type(exc).__name__} (details withheld)"


def check_image_url(url: str) -> str:
    """Check a fresh HTTPS URL without sending the Mapillary API token or image body."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return "not checked: missing or non-HTTPS URL"
    try:
        # A separate request deliberately has no API Authorization header.
        with requests.head(url, timeout=TIMEOUT, allow_redirects=True) as response:
            return f"HEAD HTTP {response.status_code}; content-type={response.headers.get('Content-Type', 'missing')}"
    except requests.RequestException as exc:
        return f"HEAD failed: {type(exc).__name__} (details withheld)"


def geometry_summary(geometry: Any) -> str:
    if geometry is None:
        return "missing"
    if isinstance(geometry, dict):
        keys = ",".join(sorted(geometry))
        return f"object keys={keys} type={geometry.get('type', 'missing')}"
    if isinstance(geometry, str):
        return f"string length={len(geometry)} (encoding and coordinates unverified)"
    return f"{type(geometry).__name__} (format unverified)"


def main() -> int:
    token = os.environ.get("MAPILLARY_ACCESS_TOKEN", "").strip()
    if not token:
        print("MAPILLARY_ACCESS_TOKEN is unset; no network requests made.")
        return 2

    with requests.Session() as session:
        session.headers.update({"Authorization": f"OAuth {token}"})
        for image_id in IMAGE_IDS:
            print(f"\nImage {image_id}")
            status, metadata, error = get_json(session, f"{API_ROOT}/{image_id}", IMAGE_FIELDS)
            print(f"  metadata HTTP {status if status is not None else 'no response'}")
            if error:
                print(f"  metadata error: {error}")
            if metadata is not None:
                fields = IMAGE_FIELDS.split(",")
                missing = [field for field in fields if not metadata.get(field)]
                print(f"  missing/empty metadata fields: {', '.join(missing) or 'none'}")
                print(f"  returned ID matches: {str(metadata.get('id')) == image_id}")
                print(f"  dimensions: {metadata.get('width', 'missing')} x {metadata.get('height', 'missing')}")
                image_field = next(
                    (field for field in ("thumb_2048_url", "thumb_1024_url", "thumb_original_url")
                     if isinstance(metadata.get(field), str) and metadata[field]),
                    None,
                )
                if image_field:
                    print(f"  image URL field: {image_field}; {check_image_url(metadata[image_field])}")
                else:
                    print("  image URL: unavailable; accessibility not checked")

            det_status, detections, det_error = get_json(
                session, f"{API_ROOT}/{image_id}/detections", DETECTION_FIELDS
            )
            print(f"  detections HTTP {det_status if det_status is not None else 'no response'}")
            if det_error:
                print(f"  detections error: {det_error}")
            if detections is not None:
                items = detections.get("data")
                if not isinstance(items, list):
                    print("  detections: missing/non-list data field")
                    continue
                values = Counter(
                    str(item.get("value", "missing"))
                    for item in items if isinstance(item, dict)
                )
                print(f"  distinct detection values: {len(values)}")
                print(f"  detection values (top 30): {dict(values.most_common(30))}")
                signs = [
                    item for item in items
                    if isinstance(item, dict)
                    and any(word in str(item.get("value", "")).lower() for word in ("traffic-sign", "traffic_sign"))
                ]
                print(f"  returned detections: {len(items)}; literal traffic-sign-name matches: {len(signs)}")
                print(f"  pagination present: {bool(detections.get('paging'))}; only first page checked")
                print(f"  sign classes: {dict(Counter(str(item.get('value', 'missing')) for item in signs).most_common(10))}")
                print(f"  sign geometry formats: {dict(Counter(geometry_summary(item.get('geometry')) for item in signs))}")
                if not signs and items:
                    print(f"  first detection fields: {','.join(sorted(items[0])) if isinstance(items[0], dict) else 'non-object'}")
                    if isinstance(items[0], dict):
                        print(f"  first detection geometry format: {geometry_summary(items[0].get('geometry'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
