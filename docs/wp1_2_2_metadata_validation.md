# WP1.2.2 – OSV-5M training metadata accessibility

## Objective and result

**Successful technical sample, not a geographically representative sample.** On 2026-12-19, an automated, bounded request obtained the first 1,000 complete records from the official training CSV. This does not establish that the dataset as a whole has the properties measured below. No images, ZIP archives or full dataset were downloaded, and the Mapillary API was not used.

## Source, method and reproducibility

The [official repository listing](https://huggingface.co/datasets/osv5m/osv5m/tree/main) identifies `train.csv` as approximately 2.92 GB. The [official loader](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py) describes its metadata fields. The request used the [CSV at pinned repository revision `cff33609b56b54d8743b7ee7a416eb8433e9a681`](https://huggingface.co/datasets/osv5m/osv5m/resolve/cff33609b56b54d8743b7ee7a416eb8433e9a681/train.csv).

Run from the repository root with the project's Python 3.12 environment:

```powershell
.venv/Scripts/python.exe src/data_preparation/inspect_osv5m_metadata.py
```

The standard-library script requests `bytes=0-1999999` with identity encoding, follows the HTTPS redirect, and accepts a response only if its status is 206 and `Content-Range` starts at zero and represents less than the entire file. It limits reads to the advertised range and at most **2,000,000 bytes**, well below the 10 MB limit; it stops without saving if partial retrieval is unsupported or insufficient. The observed response was `206`, `Content-Range: bytes 0-1999999/2915296639`. **Actual response-body bytes read: 2,000,000**. HTTP/TLS headers, redirects and transport overhead are not measured; the body-byte limit is not a measurement of total wire traffic. The response prefix SHA-256 was `0d5cbcf8da877088a1412b911ea574326374b51778cdb881265bbfcd66f2d54c`.

The CSV parser keeps all fields as strings and accepts only records with the header's field count; the first 1,000 complete records are saved to `data/raw/osv5m/train_metadata_sample.csv`. The summary is saved to `data/raw/osv5m/metadata_summary.json`. Both are Git-ignored. Image IDs, creator IDs and sequence IDs are never converted to floating point. Creator IDs are already encoded with `.0` in the source sample; preserving those characters cannot undo any precision loss that might have occurred upstream. No random seed is used: selection is deterministic by file order, not random. Pinned source, range, response hash, timestamp and selection rule are recorded in the summary. Subsequent runs overwrite these two generated files and may fail if the service changes.

## Validation results

The required fields for this check are `id`, `latitude`, `longitude`, `country`, `creator_id` and `sequence`. Missing means empty or case-insensitive `nan`, `null` or `none`; unique counts exclude missing values. Coordinates are invalid if missing, nonnumeric, nonfinite, or outside latitude [-90, 90] and longitude [-180, 180]. Duplicate counts exclude missing IDs. Validation establishes syntactic plausibility, not geographic correctness or identifier identity.

| Measure | Result |
|---|---:|
| Successfully parsed complete records | 1,000 |
| Missing `id` / `latitude` / `longitude` / `country` / `creator_id` / `sequence` | 0 / 0 / 0 / 0 / 0 / 0 |
| Duplicate image ID values / extra duplicate rows | 0 / 0 |
| Unique contributor ID strings | 41 |
| Unique sequence strings | 328 |
| Invalid coordinates, including missing | 0 |
| Nonmissing `thumb_original_url` | 1,000 |

Available columns: `id`, `latitude`, `longitude`, `thumb_original_url`, `country`, `sequence`, `captured_at`, `lon_bin`, `lat_bin`, `cell`, `region`, `sub-region`, `city`, `land_cover`, `road_index`, `drive_side`, `climate`, `soil`, `dist_sea`, `quadtree_10_5000`, `quadtree_10_25000`, `quadtree_10_1000`, `quadtree_10_50000`, `quadtree_10_12500`, `quadtree_10_500`, `quadtree_10_2500`, `unique_region`, `unique_sub-region`, `unique_city`, `unique_country`, `creator_username`, `creator_id`.

| Country code as supplied | Records |
|---|---:|
| AR | 441 |
| CL | 415 |
| FK | 49 |
| NZ | 95 |

The five evenly spaced records displayed by the script are rows 1, 250, 500, 750 and 1,000, with an explicit allowlist of ID, location, country, creator and sequence fields. They are illustrative, not statistically representative. URLs and other potentially credential-bearing fields are not printed. The full local CSV retains the original fields, including URLs; nonempty URLs have not been opened, checked for validity, or established to provide usable images.

## Limitations and checks

The prefix covers only four country codes and is visibly geographically restricted; no global distribution, completeness or contributor-disjointness can be inferred. Identifiers were not cross-checked against Mapillary. A valid coordinate range does not verify the location or country label. A nonmissing URL says nothing about authorization, lifetime or availability. CSV rows can be geographically ordered and repeated sequences occur: 328 unique sequences among 1,000 rows. Creator IDs can reflect formatting or upstream precision issues. This is not a proposed experiment split.

The implementation was run once against the pinned source; the returned partial response, byte count, parsed-row count and output summary were observed. Output paths were checked against Git ignore rules. Future use should reassess applicable dataset/image attribution and licensing, as described in WP1.2.1, and independently assess contributor and sequence leakage before experimental splitting.
