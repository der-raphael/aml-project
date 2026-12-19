# WP1.2 — OSV-5M dataset structure and accessibility assessment

Status: desk research, bounded HTTP checks, and user-supplied Mapillary probe output (19 December 2026). A 16 KiB HTTP range was requested from the official train CSV; no full metadata file, image, or archive was downloaded. **Confirmed** means stated in a linked official source or observed in the bounded check; user-supplied run results are identified separately. **Inference** and **open question** are not empirical findings.

## 1. Structure and geographic labels

**Confirmed.** OpenStreetView-5M (OSV-5M) is a street-level geolocation dataset of over 5.1 million geo-referenced images across 225 countries and territories, according to its [project page](https://osv5m.github.io/). The [Hugging Face repository](https://huggingface.co/datasets/osv5m/osv5m/tree/main) contains `train.csv`, `test.csv`, an `images/` directory, a dataset card, and `osv5m.py`. The [loader script](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py) refers to 98 train ZIPs and five test ZIPs. Its default feature schema exposes an image, latitude, longitude, country, region, sub-region, and city. Its `full=True` schema additionally lists longitude/latitude bins, a cell, several quadtree labels, unique administrative labels, and geographic/environmental covariates (`land_cover`, `road_index`, `drive_side`, `climate`, `soil`, `dist_sea`). These are geographic labels or contextual features, not traffic sign labels.

**Caution.** The [dataset viewer](https://huggingface.co/datasets/osv5m/osv5m) currently says it cannot load the dataset because dataset scripts are no longer supported there. The card's `load_dataset(..., full=False)` example and script therefore do **not** establish a currently working loading procedure. The CSV schema and actual rows still require a limited practical check.

## 2. Contributor, sequence, and image identifiers

**Confirmed from the [script](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py).** The CSV columns referenced by the loader include `id` (image ID), `sequence`, `creator_username`, `creator_id`, `captured_at`, and `thumb_original_url`. The loader treats `id` as a string, indexes CSV rows by it, and matches it against each image filename stem. The default (`full=False`) feature set drops the contributor and sequence fields; `full=True` retains them, although `id` is used as the internal lookup key and is not included in the declared output features. A direct CSV workflow would preserve these identifiers explicitly.

**Open question.** Check actual null rates, identifier formatting, and whether contributor/sequence identifiers are stable and usable for all pilot images. Do not assume every row has complete metadata.

**Bounded check (19 December 2026).** `GET https://huggingface.co/datasets/osv5m/osv5m/resolve/main/train.csv` with `Range: bytes=0-16383` returned HTTP 206. The client read 3,358 bytes and parsed five complete rows. `id`, `creator_id`, `creator_username`, `sequence`, and `thumb_original_url` were nonblank in **5/5 rows each**. This confirms these fields are populated for the first five train rows only, not the dataset at large. Their contributor IDs repeat, so five sequential rows are not a representative sample of contributor diversity. The `creator_id` strings in these rows end in `.0`; preserve the raw value and check identifier normalization before joining or grouping.

## 3. Individual-image access options

**Confirmed.** The [dataset card](https://huggingface.co/datasets/osv5m/osv5m) documents full-repository snapshots and downloads of individual **ZIP archives**, not an official one-image download recipe. ZIPs are multi-gigabyte; the [repository tree](https://huggingface.co/datasets/osv5m/osv5m/tree/main) lists the large CSV files as well. The loader's image paths come from these archives, with filename stems joined to CSV IDs.

**Bounded access checks (19 December 2026).** For the first three train IDs (`3859149887465501`, `574181207305439`, `333574322129026`), `HEAD` requests to `images/train/<id>.jpg` returned **404/404/404** and requests to their CSV `thumb_original_url` values returned **403/403/403**. No image bytes were transferred. These responses do not prove all IDs or thumbnails are inaccessible; they do show that the two naive routes did **not** retrieve these selected images. The CSV thumbnail URLs appear time-limited (inference from their query parameters and 403 responses). The [repository listing](https://huggingface.co/datasets/osv5m/osv5m/tree/main/images/train) publishes ZIPs, not an ordinary searchable directory of individual JPEGs.

**Now checked with a user-supplied run.** The token-backed [Mapillary image metadata API](https://github.com/mapillary/api-demo/blob/main/README.md) returned fresh `thumb_2048_url` values for all three selected IDs; `HEAD` returned HTTP 200 and `image/jpeg` for each. This verifies individual **URL accessibility**, not a completed image download or byte equality with OSV-5M archive images. Avoid `snapshot_download`, `load_dataset`, or archive downloads during the small accessibility check because they may trigger large transfers.

## 4. Traffic sign annotations and bounding boxes

**Confirmed limitation.** No traffic sign class, detection annotation, segmentation, or bounding-box field appears in the [OSV-5M loader schema](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py), and the [repository root](https://huggingface.co/datasets/osv5m/osv5m/tree/main) shows only the image collection and geographic CSVs. OSV-5M should therefore **not** be treated as a ready-made traffic-sign detection dataset. Absence from the published schema does not prove there is no separate annotation source.

**Separate possibility, not OSV-5M ground truth.** Mapillary's [official API demo](https://github.com/mapillary/api-demo/blob/main/README.md) describes image detections and traffic-sign map-feature tiles. Their availability for OSV-5M IDs, classes, geometry/box conversion, API permissions, quality, and licensing for this project need verification. Automated Mapillary detections must not be presented as manually verified bounding-box ground truth.

**Candidate sources.** Mapillary's [image detections endpoint](https://github.com/mapillary/api-demo/blob/main/README.md) is the most direct candidate for boxes on the **same OSV-5M images** if its labels and geometry prove usable. Mapillary distinguishes [image-level detections from geographically located map features](https://help.mapillary.com/hc/en-us/articles/360003021152-Types-of-map-data); the latter are not image-space boxes. For **separate detector training**, the [Mapillary Traffic Sign Dataset paper](https://www.ecva.net/papers/eccv_2020/papers_ECCV/papers/123680069.pdf) reports 52K images with 257K fully annotated traffic-sign bounding boxes and class labels. Its [dataset access page](https://www.mapillary.com/dataset/trafficsign) requires login in the public web view checked here, and dataset licensing/access and any image overlap with OSV-5M are unverified. MTSD boxes cannot be presumed to label OSV-5M images. A small manually annotated OSV-5M pilot is a fallback for evaluating signs on the target imagery, subject to an annotation protocol.

## 5. Licensing and attribution

**Confirmed.** The [OSV-5M repository](https://huggingface.co/datasets/osv5m/osv5m) declares **CC BY-SA 4.0** and gives a paper citation. [Mapillary's license guidance](https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data) says its images are shared under CC BY-SA and gives an attribution example linking the image and contributor. The [Mapillary API demo](https://github.com/mapillary/api-demo/blob/main/README.md) additionally says self-served downloaded images should visibly link to Mapillary and extracted Mapillary data should attribute Mapillary.

**Practical implication, pending review for any public release.** Preserve image ID, contributor username/ID, source link, license, and transformation provenance for any sampled image or crop; cite the OSV-5M paper and identify Mapillary imagery. Check exact CC BY-SA obligations for derived crops, figures, redistribution, and any API-derived detections before publication. This is a compliance question, not a claim that all proposed uses are already cleared.

## 6. Potential leakage and shortcuts

**Confirmed baseline design.** The [project page](https://osv5m.github.io/) states a 1 km train/test spatial separation and one image per capture sequence. It does **not** state that the official split is contributor-disjoint.

**Risks and proposed checks (inferences, not observed leakage).** Same-contributor images may share camera, vehicle, image processing, routes, or country preferences, enabling acquisition-related shortcuts even without spatial overlap. Compare official and contributor-disjoint evaluations, and inspect contributor and sequence intersections before any split. Keep all images from each sequence together in any newly constructed split; check near-duplicate imagery, overlapping locations, capture-time patterns, and geographically adjacent images. Avoid deriving train/test crops or masks from the same source image into different splits. Audit whether masking only at test time creates a distribution shift and whether masks reveal sign position or editing artifacts. Record the masking policy for both training and testing. Define a minimum sign-crop size before experiments so tiny or unreadable crops do not silently alter the comparison.

## 7. Open questions for a bounded pilot

1. Can 100–200 **individual** images be retrieved reproducibly without multi-gigabyte CSV or ZIP downloads? Which endpoint, authentication, rate limit, byte size, and image resolution apply?
2. Are `id`, `sequence`, `creator_id`, `creator_username`, and `thumb_original_url` populated and consistent for the selected rows? What small metadata access path is feasible?
3. Do official train and test splits overlap in contributors? Are there shared or missing sequence IDs? Verify rather than infer from the project's stated spatial/sequence curation.
4. How frequent, legible, and geographically informative are traffic signs in a pilot sample, and what minimum crop dimensions are defensible before testing?
5. Are Mapillary sign detections available for these image IDs, and do they provide usable image-space geometry or only map-level features? What quality checks or manual annotation would be needed?
6. What attribution and redistribution rules apply to the intended internal dataset, derived crops, masked images, published figures, and any Mapillary API-derived labels?

No dataset feasibility, retrieval reliability, annotation coverage, or model performance claim is made here; those require a permitted pilot and recorded measurements.

## 8. Prepared Mapillary API access check

**Authentication procedure (official sources).** The [Mapillary Python SDK client documentation](https://mapillary.github.io/mapillary-python-sdk/docs/mapillary.models/mapillary.models.client/) states that Graph API requests require a client or user access token and supports the `Authorization: OAuth <token>` header. The [SDK interface documentation](https://mapillary.github.io/mapillary-python-sdk/docs/mapillary/mapillary.interface/) directs users to create a token at the [Mapillary developer dashboard](https://www.mapillary.com/dashboard/developers). Sign in, register an application if prompted, and obtain its client access token for read-only access. The [official API demo](https://github.com/mapillary/api-demo/blob/main/README.md) also points users to the Developer Portal. The exact dashboard screens require login and were not inspected here.

**Prepared script.** [`../src/data_preparation/check_mapillary_access.py`](../src/data_preparation/check_mapillary_access.py) reads `MAPILLARY_ACCESS_TOKEN` from the process environment. In PowerShell, one way to enter it without putting the value in command history is:

```powershell
$secureToken = Read-Host 'Mapillary client token' -AsSecureString
$env:MAPILLARY_ACCESS_TOKEN = [System.Net.NetworkCredential]::new('', $secureToken).Password
& .\.venv\Scripts\python.exe .\src\data_preparation\check_mapillary_access.py
```

Keep the token out of source, logs, notebooks, and Git. The script uses the three OSV-5M IDs above and makes at most three API metadata requests, three image-URL `HEAD` requests (only when URLs are returned), and three first-page detection requests. It uses connect/read timeouts of 5/15 seconds, reads at most 256 KB per JSON response, does not fetch image bodies or follow detection pagination, and suppresses raw URLs, tokens, and API error messages in its output. It reports status codes, missing metadata fields, ID agreement, dimensions, image URL accessibility, sign-class candidates, and detection geometry **format**. A 200 response to `HEAD` supports URL accessibility, but an unsupported `HEAD` method or a 403 does not by itself settle whether an image can be obtained with `GET`. Geometry is inspected, not yet converted into boxes; a returned geometry string may need decoding and validation against image dimensions.

**Verified local result (19 December 2026).** `MAPILLARY_ACCESS_TOKEN` was **unset** in the agent's execution environment. Python 3.12.10 successfully parsed the script; running it printed `MAPILLARY_ACCESS_TOKEN is unset; no network requests made.` A subsequent token-backed run was performed by the user; its supplied output is recorded below. The token was not shared.

## 9. User-supplied Mapillary probe output and sign labels

**Observed from the user's script output (not independently re-run here).** All three image metadata requests returned HTTP 200, no requested fields were reported missing, and each returned ID matched the OSV-5M ID. All reported dimensions were 1920 × 1080. Each `thumb_2048_url` passed `HEAD` with HTTP 200 and `image/jpeg`. The image-detections endpoint returned HTTP 200 for all three IDs, with no pagination reported:

| OSV-5M image ID | Metadata | Image URL `HEAD` | Detections request | Detections returned |
| --- | --- | --- | --- | ---: |
| `3859149887465501` | 200 | 200 | 200 | 0 |
| `574181207305439` | 200 | 200 | 200 | 0 |
| `333574322129026` | 200 | 200 | 200 | 210 |

The third image's first detection had `geometry`, `id`, and `value` fields. The user reports that the 17 distinct detection labels in this sample include no traffic-sign label. The actual label/count breakdown has not been supplied in the accessible chat or workspace record and therefore is not reproduced or invented here. **Sign-annotation availability beyond these three selected images remains unresolved.**

**Probe interpretation.** The original probe counted all 210 detections but filtered them for its sign-only summary. It reported zero literal `traffic-sign`/`traffic_sign` matches; that filter alone could miss sign-related values such as `regulatory--no-parking--g2` in the [official Mapillary SDK example](https://mapillary.github.io/mapillary-python-sdk/docs/mapillary/mapillary.interface/). The updated probe prints a bounded label-frequency summary. The user's conclusion of no sign labels in these samples is distinguished from the earlier filter output; the actual 17 labels and counts remain to be recorded.

**Separate traffic-sign surface.** Mapillary's [map-feature documentation](https://help.mapillary.com/hc/en-us/articles/115002332165-Map-features) identifies traffic signs as a category of **map features**, derived from detections in multiple images. The [official SDK documentation](https://mapillary.github.io/mapillary-python-sdk/docs/mapillary/mapillary.interface/) describes a map-feature entity with `object_type` of `traffic_sign` or `point`, plus `object_value`, geographic point geometry, and associated image IDs. The [SDK entity endpoint reference](https://mapillary.github.io/mapillary-python-sdk/docs/mapillary.config.api/mapillary.config.api.entities/) documents `GET /{image_id}/detections` for image detections and `GET /{map_feature_id}/detections` for detections associated with a map feature. Neither is a dedicated per-image sign-only endpoint. The [Mapillary traffic-sign map layer](https://github.com/mapillary/api-demo/blob/main/README.md) is a separate geographic vector-tile layer (`mly_map_feature_traffic_sign`), not a direct source of pixel bounding boxes. Whether the selected images have usable traffic-sign boxes from image-level detections remains unresolved. The [SDK geometry documentation](https://mapillary.github.io/mapillary-python-sdk/docs/mapillary.utils/mapillary.utils.format/) describes base64-encoded pixel geometry and a decoder, but this third image's actual geometry type and conversion to boxes still need verification.
