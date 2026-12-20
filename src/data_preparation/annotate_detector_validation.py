"""Serve the local manual annotator and persist one image's annotations at a time."""

import argparse
import csv
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import NamedTemporaryFile

DEFAULT_DATA = Path(__file__).resolve().parents[2] / "data/processed/detector_validation"
PAGE = Path(__file__).with_name("detector_validation_annotator.html")
STATUSES = {"unreviewed", "reviewed_with_signs", "reviewed_no_signs"}
FACINGS = {"front", "rear", "uncertain"}


def validate(entry: dict, width: int, height: int) -> None:
    if not isinstance(entry, dict) or set(entry) != {"status", "boxes"}:
        raise ValueError("Expected a status and boxes.")
    status, boxes = entry["status"], entry["boxes"]
    if not isinstance(status, str) or status not in STATUSES or not isinstance(boxes, list):
        raise ValueError("Invalid annotation status or box list.")
    if (status == "reviewed_with_signs" and not boxes) or (
        status == "reviewed_no_signs" and boxes
    ):
        raise ValueError("Review status does not match the box list.")
    for box in boxes:
        if not isinstance(box, dict) or set(box) != {"xyxy", "facing", "uncertain"}:
            raise ValueError("Each box requires coordinates, facing and uncertainty.")
        if (
            not isinstance(box["facing"], str) or box["facing"] not in FACINGS
            or type(box["uncertain"]) is not bool
            or (box["facing"] == "uncertain" and not box["uncertain"])
        ):
            raise ValueError("Invalid facing or uncertainty.")
        coords = box["xyxy"]
        if not isinstance(coords, list) or len(coords) != 4 or any(
            type(value) is not int for value in coords
        ):
            raise ValueError("Box coordinates must be four integer pixel edges.")
        left, top, right, bottom = coords
        if not (0 <= left < right <= width and 0 <= top < bottom <= height):
            raise ValueError("Box is empty or outside the image.")


def serve(data: Path, port: int) -> None:
    with (data / "sample_manifest.csv").open(encoding="utf-8", newline="") as file:
        manifest = {
            row["image_id"]: {
                "id": row["image_id"], "country": row["country_code"],
                "width": int(row["width"]), "height": int(row["height"]),
            }
            for row in csv.DictReader(file)
        }
    annotation_path = data / "annotations.json"
    annotations = json.loads(annotation_path.read_text(encoding="utf-8"))
    if annotations["schema_version"] != 1 or annotations["images"].keys() != manifest.keys():
        raise ValueError("Annotation file does not match the sample manifest.")
    for image_id, image in manifest.items():
        validate(annotations["images"][image_id], image["width"], image["height"])

    class Handler(BaseHTTPRequestHandler):
        def send_bytes(self, content: bytes, content_type: str, download: bool = False) -> None:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            if download:
                self.send_header("Content-Disposition", 'attachment; filename="annotations.json"')
            self.end_headers()
            self.wfile.write(content)

        def send_json(self, value: dict, download: bool = False) -> None:
            self.send_bytes((json.dumps(value, indent=2) + "\n").encode(), "application/json", download)

        def do_GET(self) -> None:
            image_id = self.path.removeprefix("/image/")
            if self.path == "/":
                self.send_bytes(PAGE.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/sample":
                self.send_json({"manifest": list(manifest.values()), "annotations": annotations})
            elif self.path == "/export":
                self.send_json(annotations, download=True)
            elif self.path.startswith("/image/") and image_id in manifest:
                path = data / "images" / f"{image_id}.jpg"
                if path.is_file():
                    self.send_bytes(path.read_bytes(), "image/jpeg")
                else:
                    self.send_error(404)
            else:
                self.send_error(404)

        def do_POST(self) -> None:
            image_id = self.path.removeprefix("/annotation/")
            if not self.path.startswith("/annotation/") or image_id not in manifest:
                self.send_error(404)
                return
            try:
                if self.headers.get("Content-Type") != "application/json":
                    raise ValueError("Expected application/json.")
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1_000_000:
                    raise ValueError("Invalid annotation payload size.")
                entry = json.loads(self.rfile.read(size))
                image = manifest[image_id]
                validate(entry, image["width"], image["height"])
            except ValueError as error:
                self.send_error(400, str(error))
                return

            updated = {**annotations, "images": {**annotations["images"], image_id: entry}}
            temp_path = None
            try:
                with NamedTemporaryFile(
                    mode="w", encoding="utf-8", dir=data, suffix=".tmp", delete=False
                ) as temp:
                    temp_path = Path(temp.name)
                    json.dump(updated, temp, indent=2)
                    temp.write("\n")
                temp_path.replace(annotation_path)
            except OSError:
                self.send_error(500, "Could not write annotations.")
                return
            finally:
                if temp_path is not None:
                    temp_path.unlink(missing_ok=True)
            annotations.update(updated)
            self.send_json(entry)

    with HTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Open http://127.0.0.1:{server.server_port}/ in your browser. Ctrl+C stops the server.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    serve(args.data_dir, args.port)
