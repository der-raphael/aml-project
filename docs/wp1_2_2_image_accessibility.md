# WP1.2.2 – Individual OSV-5M image accessibility

## Result and scope

On 2026-12-19, **no images were retrieved**. Eight stored image URLs returned HTTP 403. Hugging Face served partial ZIP data, but none of the eight IDs was found in the ten complete central directories inspected under the budget; member extraction was therefore not tested. No Mapillary token was available in the process environment and no API request was made. **No retrieval method is recommended yet.** The block is an unverified route to the selected images, not proof that they are absent or inaccessible everywhere.

The investigation used 46,845,814 response-body bytes of the 50,000,000-byte limit in 26.609 seconds, with a 15-second network timeout. These are bytes read by the application, not HTTP/TLS headers, redirects, network buffering or total wire traffic. No whole archive was downloaded. The result is a small, geographically restricted convenience sample, not a population-wide availability estimate.

## Selection and reproduction

The input is the accepted local 1,000-row metadata sample, not a new metadata retrieval. For each country in alphabetical order, select the first row in file order, then the first subsequent row with both a different contributor ID string and sequence string; if none exists, choose the first with a different sequence, otherwise the second row. The implementation compares strings as supplied; for these selected records all relevant values are nonempty. The NZ pair shares a contributor because the sample has no qualifying different contributor for that first row; all pairs have different sequences. The source's contributor IDs have a `.0` suffix, which is preserved and cannot reverse any upstream precision loss. No random seed is needed.

| Country | Image IDs | Contributors different? | Sequences different? |
|---|---|---|---|
| AR | 927811164642694; 475778560339338 | Yes | Yes |
| CL | 493556911783661; 1355299014853558 | Yes | Yes |
| FK | 489881412438220; 176930987666707 | Yes | Yes |
| NZ | 3859149887465501; 574181207305439 | No | Yes |

Run from the project root using the existing Python 3.12 environment and Pillow:

```powershell
.venv/Scripts/python.exe src/data_preparation/check_osv5m_image_access.py
```

Each run has a fresh 50 MB response-body budget and 30-minute deadline and overwrites the manifest and contact sheet; availability and signed URLs can change. Do not rerun as part of this investigation without accounting for the new transfer. The [manifest](../data/raw/osv5m/image_access_pilot/manifest.json) retains individual IDs, country, contributor and sequence strings, per-image attempts, status, content type, bytes, timings, decode outcomes and correspondence caveats; archive probes are recorded separately. It omits signed URLs and credentials. The [contact sheet](../data/raw/osv5m/image_access_pilot/contact_sheet.jpg) is an empty-result placeholder because no images were obtained. Both are local Git-ignored outputs.

## Method A: stored URLs

Every selected row was requested once using its stored `thumb_original_url`. All eight responses were HTTP **403**, `text/plain`, 21 body bytes each; durations were 0.078–0.125 seconds, totaling 168 response-body bytes. No image was decoded; dimensions are unavailable. The URL was associated with its selected CSV row, but no returned image exists to establish content identity. The precise source of the 403 and whether the URLs have expired are not established. Do not infer that a 403 can or should be bypassed.

## Method B: official Hugging Face ZIPs

The [official image archives](https://huggingface.co/datasets/osv5m/osv5m/tree/main/images/train) were requested at the metadata sample's pinned revision `cff33609b56b54d8743b7ee7a416eb8433e9a681`. For archives 00–09, suffix and central-directory byte ranges returned **206** with `application/zip`; ten central directories were read and parsed, with no selected filename stems found. A suffix range for archive 10 also returned 206, but its central directory was not requested because it exceeded the remaining budget. The body bytes for these probes total **46,845,646**, excluding the stored URL attempts. A complete archive is approximately 2.5 GB; only bounded ranges were read. The [official loader](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py) joins image filename stems to metadata IDs, but no matching member was encountered here, so neither the member extraction code nor a decoded image or visual identity was verified in this run. Other archives remain unexamined.

Range access to these ZIP central directories is **verified**; reliable and efficient retrieval of individual requested images is **not**. With no ID-to-archive index, scanning all 98 archives at approximately the observed 4.68 MB per archive suggests roughly **458 MB** of index-and-tail response bodies before image payloads, assuming comparable sizes and no reuse or failures. This is an extrapolation, not a measurement, and is shared indexing cost rather than a per-image cost. Once a trustworthy index exists, member transfer might be smaller, but its actual cost, correctness and speed remain unmeasured. The script supports ordinary stored/deflated ZIP members and not ZIP64 indexes; it does not establish support for all archive layouts.

## Method C: Mapillary API

The [official Mapillary API documentation](https://www.mapillary.com/developer/api-documentation/) was previously found difficult to inspect in this environment. The existing local probe expects a token for image metadata and a fresh image URL; this is a proposed route, not verified here. `MAPILLARY_ACCESS_TOKEN` was absent from the process environment. No authenticated API call, image request, ID match, resolution, rate limit, current access requirement or API success rate was established. No credential was stored or printed. Further investigation requires appropriately authorized credentials and confirmation of current API terms and ID mapping.

## Comparison and conclusion

| Method | Verified success | Resolution | Transfer / authentication | Reproducibility and scaling |
|---|---|---|---|---|
| Stored URL | 0/8 decoded | Unknown | 168 body bytes; eight 403 responses; authentication cause unknown | Same CSV URLs can be retried, but their continued validity is unverified. No basis to scale to 3,600. |
| HF ZIP ranges | 0/8 retrieved; 10/98 indexes searched | Unknown | 46,845,646 body bytes; no credential used for observed public range requests | Pinned revision and deterministic index scan; finding and extracting members remains unverified. A reusable ID-to-archive index could amortize lookup but needs additional evidence. |
| Mapillary API | Not attempted | Unknown | No token available; current authentication requirement not independently verified | Fresh URL and ID mapping, terms, throughput and 3,600-image feasibility remain unverified. |

The [paper](https://arxiv.org/html/2404.18873) describes Mapillary provenance and higher-resolution access, while the [dataset card](https://huggingface.co/datasets/osv5m/osv5m/blob/main/README.md) and paper differ in stated CC BY-SA versions. Neither statement verifies these specific files or resolves applicable per-image attribution and licensing. Resolve current terms and image-creator attribution before broader use. This investigation did not train models, detect signs or establish usable traffic-sign crop sizes.
