"""Offline, disk-backed EDA of OSV-5M train metadata and local archive 00."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import re
import sqlite3
import threading
import time
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import psutil
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/osv5m"
OUT = ROOT / "data/processed/osv5m"
TABLES = ROOT / "reports/tables/wp1_2_2"
FIGURES = ROOT / "reports/figures/wp1_2_2"
SEED = 12022
MISSING = {"", "nan", "null", "none"}


def present(value: str) -> str | None:
    return None if value.strip().lower() in MISSING else value


def valid_coordinates(lat: str, lon: str) -> bool:
    try:
        a, b = float(lat), float(lon)
        return math.isfinite(a) and math.isfinite(b) and -90 <= a <= 90 and -180 <= b <= 180
    except ValueError:
        return False


def write_table(path: Path, header: list[str], rows: list | tuple) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def bar_plot(rows: list[tuple], title: str, ylabel: str, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.bar([str(x[0]) for x in rows], [x[1] for x in rows])
    ax.set(title=title, ylabel=ylabel, xlabel="Country code (source metadata)")
    ax.tick_params(axis="x", rotation=60)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def sample_rows(rows: list[dict], count: int) -> list[dict]:
    """Country round-robin; prefer globally least-sampled available contributors."""
    rng = random.Random(SEED)
    by_country: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        # A missing creator is one shared unknown group, never one contributor per image.
        by_country[present(row["country"]) or "[missing]"][present(row["creator_id"]) or "[missing]"].append(row)
    queues = {}
    for country, contributors in sorted(by_country.items()):
        keys = sorted(contributors)
        rng.shuffle(keys)
        for key in keys:
            rng.shuffle(contributors[key])
        queues[country] = (contributors, keys)
    chosen = []
    creator_counts: Counter = Counter()
    countries = sorted(queues)
    while len(chosen) < count:
        progress = False
        for country in countries:
            contributors, keys = queues[country]
            available = [key for key in keys if contributors[key]]
            if available:
                # Shuffled key order deterministically breaks equal-count ties.
                key = min(available, key=lambda value: creator_counts[value])
                chosen.append(contributors[key].pop())
                creator_counts[key] += 1
                progress = True
            if len(chosen) == count:
                break
        if not progress:
            break
    return chosen


def main() -> None:
    start = time.monotonic()
    for folder in (OUT, TABLES, FIGURES):
        folder.mkdir(parents=True, exist_ok=True)
    process = psutil.Process()
    memory = {"peak_rss_bytes": process.memory_info().rss}
    stop = threading.Event()
    def monitor() -> None:
        while not stop.wait(0.5):
            memory["peak_rss_bytes"] = max(memory["peak_rss_bytes"], process.memory_info().rss)
    threading.Thread(target=monitor, daemon=True).start()

    db_path = OUT / "eda_work.sqlite3"
    # A previous interrupted work database must not be silently mixed with this run.
    if db_path.exists():
        raise RuntimeError(f"Remove or move existing scratch database after inspection: {db_path}")
    db = sqlite3.connect(db_path)
    db.execute("PRAGMA journal_mode=OFF")
    db.execute("PRAGMA synchronous=OFF")
    db.execute("PRAGMA temp_store=FILE")
    db.execute("PRAGMA cache_size=-100000")
    db.execute("CREATE TABLE records (id TEXT, country TEXT, creator TEXT, username TEXT, sequence TEXT, fingerprint BLOB, archive INTEGER)")
    with zipfile.ZipFile(RAW / "images/train/00.zip") as z:
        members = [x.filename for x in z.infolist() if not x.is_dir() and Path(x.filename).suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    member_by_id = {Path(x).stem: x for x in members}
    if len(member_by_id) != len(members):
        raise ValueError("Duplicate archive filename stems")
    missing: Counter = Counter()
    archive_missing: Counter = Counter()
    formatting: Counter = Counter()
    coordinates = Counter()
    country_counts: Counter = Counter()
    archive_countries: Counter = Counter()
    archive_rows = []
    count = 0
    with (RAW / "train.csv").open(encoding="utf-8-sig", newline="") as source, (OUT / "archive_00_metadata.csv").open("w", encoding="utf-8", newline="") as dest:
        reader = csv.DictReader(source, strict=True)
        fields = reader.fieldnames
        if not fields:
            raise ValueError("CSV has no header")
        writer = csv.DictWriter(dest, fieldnames=["zip_member_path", *fields])
        writer.writeheader()
        batch = []
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Malformed row {count + 1}")
            count += 1
            for key, value in row.items():
                if present(value) is None:
                    missing[key] += 1
            creator = present(row["creator_id"])
            if creator is None:
                formatting["missing"] += 1
            elif re.fullmatch(r"\d+\.0", creator):
                formatting["digits_dot_zero"] += 1
            elif re.fullmatch(r"\d+", creator):
                formatting["digits_only"] += 1
            else:
                formatting["other"] += 1
            coordinates["valid" if valid_coordinates(row["latitude"], row["longitude"]) else "invalid_or_missing"] += 1
            country = present(row["country"])
            country_counts[country or "[missing]"] += 1
            image_id = present(row["id"])
            member = member_by_id.get(image_id)
            if member:
                archive_countries[country or "[missing]"] += 1
                for key, value in row.items():
                    if present(value) is None:
                        archive_missing[key] += 1
                out_row = {"zip_member_path": member, **row}
                writer.writerow(out_row)
                archive_rows.append(out_row)
            # Hash the complete ordered row to identify exact vs conflicting duplicate records.
            fingerprint = hashlib.sha256(json.dumps([row[k] for k in fields], ensure_ascii=False, separators=(",", ":")).encode()).digest()
            batch.append((image_id, country, creator, present(row["creator_username"]), present(row["sequence"]), fingerprint, int(bool(member))))
            if len(batch) == 20000:
                db.executemany("INSERT INTO records VALUES (?,?,?,?,?,?,?)", batch)
                batch.clear()
                if count % 500000 == 0:
                    print(f"Read {count:,} CSV rows", flush=True)
        db.executemany("INSERT INTO records VALUES (?,?,?,?,?,?,?)", batch)
    db.commit()
    print("Aggregating exact ID, contributor and sequence groups...", flush=True)
    db.execute("CREATE INDEX idx_id ON records(id)")
    db.execute("CREATE TABLE contributors AS SELECT country, creator, count(*) AS n FROM records WHERE creator IS NOT NULL GROUP BY country, creator")
    db.execute("CREATE TABLE sequences AS SELECT country, sequence, count(*) AS n FROM records WHERE sequence IS NOT NULL GROUP BY country, sequence")
    db.execute("CREATE TABLE archive_contributors AS SELECT country, creator, count(*) AS n FROM records WHERE archive=1 AND creator IS NOT NULL GROUP BY country, creator")
    db.execute("CREATE TABLE archive_sequences AS SELECT country, sequence, count(*) AS n FROM records WHERE archive=1 AND sequence IS NOT NULL GROUP BY country, sequence")
    db.commit()
    one = lambda sql: db.execute(sql).fetchone()[0]
    duplicates = db.execute("SELECT count(*), coalesce(sum(n-1),0), coalesce(sum(conflict),0) FROM (SELECT count(*) n, count(DISTINCT fingerprint)>1 conflict FROM records WHERE id IS NOT NULL GROUP BY id HAVING count(*)>1)").fetchone()
    global_contributors = db.execute("SELECT creator, sum(n) FROM contributors GROUP BY creator").fetchall()
    global_sequences = db.execute("SELECT sequence, sum(n) FROM sequences GROUP BY sequence").fetchall()
    cross_country = one("SELECT count(*) FROM (SELECT creator FROM contributors WHERE country IS NOT NULL GROUP BY creator HAVING count(DISTINCT country)>1)")
    id_to_name = one("SELECT count(*) FROM (SELECT creator FROM records WHERE creator IS NOT NULL AND username IS NOT NULL GROUP BY creator HAVING count(DISTINCT username)>1)")
    name_to_id = one("SELECT count(*) FROM (SELECT username FROM records WHERE creator IS NOT NULL AND username IS NOT NULL GROUP BY username HAVING count(DISTINCT creator)>1)")
    pairs = one("SELECT count(*) FROM (SELECT DISTINCT creator, username FROM records WHERE creator IS NOT NULL AND username IS NOT NULL)")
    countries = {}
    for country, n in country_counts.items():
        key = None if country == "[missing]" else country
        groups = [x[0] for x in db.execute("SELECT n FROM contributors WHERE country IS ? ORDER BY n DESC", (key,))]
        agroups = [x[0] for x in db.execute("SELECT n FROM archive_contributors WHERE country IS ? ORDER BY n DESC", (key,))]
        seq_n = db.execute("SELECT count(*) FROM sequences WHERE country IS ?", (key,)).fetchone()[0]
        aseq = db.execute("SELECT count(*) FROM archive_sequences WHERE country IS ?", (key,)).fetchone()[0]
        a = archive_countries[country]
        countries[country] = {"images": n, "contributors": len(groups), "sequences": seq_n,
                              "largest_share": groups[0] / n if groups else 0,
                              "top5_share": sum(groups[:5]) / n,
                              "largest_group": groups[0] if groups else 0,
                              "archive_images": a, "archive_contributors": len(agroups), "archive_sequences": aseq,
                              "archive_largest_share": agroups[0] / a if agroups and a else 0,
                              "archive_top5_share": sum(agroups[:5]) / a if a else 0}
    country_headers = ["country", *next(iter(countries.values())).keys()]
    country_rows = [[country, *values.values()] for country, values in sorted(countries.items(), key=lambda x: -x[1]["images"])]
    write_table(TABLES / "country_summary.csv", country_headers, country_rows)
    write_table(TABLES / "missing_values.csv", ["field", "training_missing", "archive_missing"], [(f, missing[f], archive_missing[f]) for f in fields])
    for name, items in (("images_per_contributor", global_contributors), ("images_per_sequence", global_sequences)):
        frequency = Counter(n for _, n in items)
        write_table(TABLES / f"{name}_frequency.csv", ["images_in_group", "number_of_groups"], sorted(frequency.items()))
    # Country group-size table permits assessing candidate split capacities, not just averages.
    with (OUT / "country_contributor_group_sizes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle); writer.writerow(["country", "creator_id", "images"])
        writer.writerows(db.execute("SELECT country, creator, n FROM contributors ORDER BY country, n DESC, creator"))
    sampled = sample_rows(archive_rows, 200)
    sample_data = []
    # Independent seeded ordering avoids showing only alphabetically early countries.
    contact_order = random.Random(SEED + 1).sample(range(len(sampled)), min(60, len(sampled)))
    contact_positions = set(contact_order)
    thumbs = {}
    with zipfile.ZipFile(RAW / "images/train/00.zip") as z:
        for sample_index, row in enumerate(sampled):
            record = {k: row[k] for k in ("id", "country", "creator_id", "sequence", "zip_member_path")}
            record.update(decoded=False, width=None, height=None, aspect_ratio=None, file_size_bytes=z.getinfo(row["zip_member_path"]).file_size, failure_reason="")
            try:
                with z.open(row["zip_member_path"]) as stream, Image.open(stream) as image:
                    image.load()
                    record.update(decoded=True, width=image.width, height=image.height, aspect_ratio=image.width / image.height)
                    if sample_index in contact_positions:
                        thumbs[sample_index] = (row, ImageOps.contain(image.convert("RGB"), (240, 150)).copy())
            except Exception as error:
                record["failure_reason"] = type(error).__name__
            sample_data.append(record)
    sample_fields = list(sample_data[0]) if sample_data else []
    with (OUT / "image_quality_sample.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=sample_fields); writer.writeheader(); writer.writerows(sample_data)
    for sheet_no in range(3):
        sheet = Image.new("RGB", (5 * 250, 4 * 180), "white")
        draw = ImageDraw.Draw(sheet)
        for i, index in enumerate(contact_order[sheet_no * 20:(sheet_no + 1) * 20]):
            if index not in thumbs:
                continue
            row, thumb = thumbs[index]
            x, y = (i % 5) * 250, (i // 5) * 180
            sheet.paste(thumb, (x, y))
            draw.text((x + 2, y + 153), f'{row["id"]} | {row["country"]}', fill="black")
        sheet.save(FIGURES / f"contact_sheet_{sheet_no + 1}.jpg", quality=90)
    ranked = sorted(countries.items(), key=lambda x: -x[1]["images"])
    bar_plot([(c, v["images"]) for c, v in ranked[:20]], "Top 20 countries by training images", "Images", FIGURES / "top20_countries_images.png")
    bar_plot([(c, v["contributors"]) for c, v in sorted(countries.items(), key=lambda x: -x[1]["contributors"])[:20]], "Top 20 countries by unique contributor IDs", "Unique contributor IDs", FIGURES / "top20_countries_contributors.png")
    fig, ax = plt.subplots(figsize=(12, 6)); x = list(range(min(20, len(ranked))))
    ax.bar([i - .2 for i in x], [v["largest_share"] * 100 for _, v in ranked[:20]], .4, label="Largest")
    ax.bar([i + .2 for i in x], [v["top5_share"] * 100 for _, v in ranked[:20]], .4, label="Largest five")
    ax.set_xticks(x, [c for c, _ in ranked[:20]], rotation=60); ax.set(ylabel="Share of all country images (%)", title="Contributor concentration in 20 largest countries"); ax.legend(); fig.tight_layout(); fig.savefig(FIGURES / "contributor_concentration.png", dpi=150); plt.close(fig)
    for name, items, label in (("contributor", global_contributors, "contributor"), ("sequence", global_sequences, "sequence")):
        vals = [n for _, n in items]
        fig, ax = plt.subplots(figsize=(8, 5)); ax.hist(vals, bins=[10 ** (i / 5) for i in range(36)]); ax.set_xscale("log"); ax.set_yscale("log"); ax.set(xlabel=f"Images per {label} (log scale)", ylabel="Number of groups (log scale)", title=f"Training images per {label}"); fig.tight_layout(); fig.savefig(FIGURES / f"images_per_{name}.png", dpi=150); plt.close(fig)
    archive_ranked = sorted(archive_countries.items(), key=lambda x: -x[1])
    # Label the leading countries individually; aggregate the long tail for readability.
    archive_display = archive_ranked[:20]
    if len(archive_ranked) > 20:
        archive_display.append(("Other", sum(n for _, n in archive_ranked[20:])))
    bar_plot(archive_display, "Archive 00 geography: top 20 countries and remainder", "Images", FIGURES / "archive_00_countries.png")
    decoded = [r for r in sample_data if r["decoded"]]
    fig, ax = plt.subplots(figsize=(8, 6)); sizes = Counter((r["width"], r["height"]) for r in decoded)
    ax.scatter([p[0] for p in sizes], [p[1] for p in sizes], s=[20 + 8 * n for n in sizes.values()], alpha=.6)
    ax.set(xlabel="Width (pixels)", ylabel="Height (pixels)", title="Sampled image resolutions (marker size ∝ count)"); fig.tight_layout(); fig.savefig(FIGURES / "sample_resolution.png", dpi=150); plt.close(fig)
    summary = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "seed": SEED, "records": count,
               "unique_nonmissing_image_ids": one("SELECT count(DISTINCT id) FROM records"),
               "duplicate_id_values": duplicates[0], "duplicate_extra_rows": duplicates[1], "duplicate_ids_with_conflicting_rows": duplicates[2],
               "unique_contributors": len(global_contributors), "unique_sequences": len(global_sequences),
               "contributors_multiple_countries": cross_country, "creator_ids_with_multiple_usernames": id_to_name,
               "usernames_with_multiple_creator_ids": name_to_id, "distinct_nonmissing_creator_username_pairs": pairs,
               "creator_id_row_format_counts": dict(formatting), "coordinates": dict(coordinates),
               "archive_members": len(members), "archive_matching_metadata_rows": len(archive_rows),
               "archive_unmatched_members": len(member_by_id.keys() - {r['id'] for r in archive_rows}),
               "full_country_count_nonmissing": sum(1 for c in country_counts if c != "[missing]"),
               "archive_country_count_nonmissing": sum(1 for c in archive_countries if c != "[missing]"),
               "sample_size": len(sample_data), "sample_decoded": len(decoded), "contact_sheet_images": len(thumbs),
               "elapsed_seconds": round(time.monotonic() - start, 3), **memory}
    (TABLES / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    db.close()
    db_path.unlink()
    stop.set()
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
