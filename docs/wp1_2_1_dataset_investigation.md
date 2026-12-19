# WP1.2.1 – OSV-5M documentation investigation

**Date:** 2026-12-19. **Scope:** primary documentation only; no dataset or images downloaded, Mapillary API calls, tokens, training, or practical verification. Existing project findings were not used as evidence. “Confirmed” means a source states or implements the claim, not that the release was independently audited. “Inferred” is an interpretation, and “unknown” includes things the reviewed documentation does not establish.

## Sources and limitations

- [P: Official paper, HTML, §§3, C and D](https://arxiv.org/html/2404.18873) and [CVPR publication and abstract](https://openaccess.thecvf.com/content/CVPR2024/html/Astruc_OpenStreetView-5M_The_Many_Roads_to_Global_Visual_Geolocation_CVPR_2024_paper.html).
- [W: Official project website](https://osv5m.github.io/), Dataset and Acknowledgments sections. The older address linked by the dataset card, https://imagine.enpc.fr/~ioannis.siglidis/osv5m/, returned no readable content in this investigation; the alternative official site was accessible.
- [G: Official GitHub repository](https://github.com/gastruc/osv5m), [README](https://github.com/gastruc/osv5m/blob/main/README.md), and [dataset instructions](https://github.com/gastruc/osv5m/blob/main/DATASET.md).
- [H: Official Hugging Face dataset card](https://huggingface.co/datasets/osv5m/osv5m/blob/main/README.md), [loader source](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py), [repository file listing](https://huggingface.co/datasets/osv5m/osv5m/tree/main), and [image archive listing](https://huggingface.co/api/datasets/osv5m/osv5m/tree/main/images?recursive=true).
- [M: Mapillary API documentation](https://www.mapillary.com/developer/api-documentation/) returned a JavaScript-heavy page without reliably readable detailed reference content in the available browser environment. Therefore no Mapillary API fields, annotation access, current terms or authentication requirements are asserted from it. The integrated browser failed to open pages; accessible primary HTML/text was read directly. No prior project document is a source here.

## 1. Purpose, size and coverage

- **Confirmed:** P §3 reports **4,894,685 train and 210,122 test images**, 5,104,807 in total, from 225 countries and territories and about 70,000 cities. The goal is global visual geolocation with a benchmark testing learned geographic features rather than simple place memorization. P reports images of height 512 pixels and mean width 792 ± 127 pixels. [P](https://arxiv.org/html/2404.18873#S3); [CVPR abstract](https://openaccess.thecvf.com/content/CVPR2024/html/Astruc_OpenStreetView-5M_The_Many_Roads_to_Global_Visual_Geolocation_CVPR_2024_paper.html).
- **Confirmed:** W says selection covers urban to rural areas and is curated toward global population density, especially the test set. P's limitations acknowledge a Western bias in the training data, despite test balancing. Coverage does not mean balanced representation. [W](https://osv5m.github.io/); [P, limitations](https://arxiv.org/html/2404.18873).

## 2. Storage, organization and distribution

- **Confirmed:** H lists `train.csv`, `test.csv`, and `images/train` and `images/test`. The published loader specifies 98 numbered train ZIPs (`00`–`97`) and five test ZIPs (`00`–`04`); it extracts them, looks up each image filename stem in the corresponding CSV `id`, and supplies the image and matching metadata. This is a loader behavior, not independent verification of every archive member. [H loader](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py); [H listing](https://huggingface.co/datasets/osv5m/osv5m/tree/main).
- **Confirmed:** The listing describes `train.csv` as 2,915,296,639 bytes and `test.csv` as 116,469,997 bytes; `images/train/00.zip` is 2,521,780,707 bytes. These are repository-reported sizes, not downloads performed here. Even a single archive can be substantial. [H listing](https://huggingface.co/api/datasets/osv5m/osv5m/tree/main?recursive=false); [archive listing](https://huggingface.co/api/datasets/osv5m/osv5m/tree/main/images?recursive=true).
- **Unknown:** exact archive internals, image integrity, missing files, current loader compatibility and total transfer/extracted size require a later bounded check; none was downloaded.

## 3. Metadata and geographic labels

**Confirmed field names and loader types:** the following are declared by [H's loader](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py). The names provide descriptive interpretations below; where no detailed data dictionary was found, units, encoding, provenance, completeness and exact semantics remain **unknown**, not established by the names alone.

| Fields | Meaning / qualification |
|---|---|
| `id`, `image` | CSV `id` is the join key to the filename stem; `image` is the loaded image. `id` is used as an index and is not included in the declared output features. |
| `latitude`, `longitude` | Geographic coordinates, declared float32. P uses latitude and longitude for location. |
| `country`, `region`, `sub-region`, `city` | Administrative/nearest-city labels. P describes country, region, area and nearest city, and says roughly one-third have no area; do not assume every administrative value exists or is a perfect boundary label. |
| `unique_country`, `unique_region`, `unique_sub-region`, `unique_city` | Additional unique geographic-label fields; exact construction is not documented in the loader. |
| `sequence`, `captured_at`, `creator_username`, `creator_id` | Sequence, capture-time and creator-related fields, read as strings; availability, identifier stability and exact semantics need verification. |
| `thumb_original_url` | URL-named field; validity, image resolution, lifetime and access permissions are unknown. The loader's example comment shows an empty value, not evidence that all values are empty. |
| `lon_bin`, `lat_bin`, `cell` | Spatial-bin/cell-named fields; precise definition is unknown. |
| `land_cover`, `climate`, `soil` | Environmental labels. P supplement describes 11 land-cover classes, 31 climate classes and 15 soil types derived from external maps; numerical code mappings are not established here. |
| `drive_side`, `dist_sea`, `road_index` | Driving-side, sea-distance and road-index fields by name; coding, distance units and road-index definition are not confirmed here. |
| `quadtree_10_500`, `quadtree_10_1000`, `quadtree_10_2500`, `quadtree_10_5000`, `quadtree_10_12500`, `quadtree_10_25000`, `quadtree_10_50000` | Integer quadtree-label fields. P describes a depth-10, maximum-leaf-size-1000 partition, but the exact mapping and all other suffix semantics require checking. |

**Confirmed:** H's default `full=False` loader output exposes only image, coordinates, country, region, sub-region and city; `full=True` declares the additional fields above. The loader casts CSV IDs to strings but the emitted example does not include `id`. Thus the full schema should not be assumed present in default outputs. [H loader](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py); [H card](https://huggingface.co/datasets/osv5m/osv5m/blob/main/README.md). [P §3 and supplementary environmental metadata](https://arxiv.org/html/2404.18873) explain the label categories, but do not validate their values for a future sample.

## 4. Existing splits and leakage implications

- **Confirmed:** P §3 states no training image lies within 1 km of a test image and no capture sequence occurs in both. W also says one image per capture sequence is retained. The published release exposes train and test, not a separately documented validation split. [P §3](https://arxiv.org/html/2404.18873#S3); [W](https://osv5m.github.io/); [H loader](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py).
- **Confirmed:** P's user-separation limitation says the authors **could not separate images uploaded by the same user on different days**, because required metadata was unavailable during construction. Sequence and spatial separation do not establish contributor disjointness; same vehicle or camera may appear in different sequences. [P, limitations](https://arxiv.org/html/2404.18873).
- **Inferred:** Contributor-disjoint evaluation and geographic/sequence grouping should be assessed independently before interpreting performance as genuine geography rather than acquisition artifacts. This is a proposed verification, not a change to the current methodology.

## 5. Traffic signs, boxes and masks

- **Confirmed:** H's declared full schema contains geographic and environmental metadata, but no traffic-sign class, bounding-box or segmentation-mask field. P identifies geolocation as the benchmark and discusses separate Mapillary datasets for traffic-sign detection and semantic segmentation; it does not establish that their annotations accompany OSV-5M. [H loader](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py); [P §2](https://arxiv.org/html/2404.18873#S2).
- **Unknown:** Whether any usable sign annotations, boxes or masks can be joined from another source for specific OSV images, their coverage, matching rules and licenses. Absence from the loader schema is not proof no annotation exists anywhere. Sign frequency, crop size and detectability at 512-pixel height also require practical inspection. P explicitly notes this resolution can obscure distant street-sign text. [P limitations](https://arxiv.org/html/2404.18873).

## 6–8. Mapillary, image IDs, contributor and sequence IDs

- **Confirmed:** P datasheet says all images come from Mapillary, downloaded via its API, and additional metadata was gathered from public sources. W acknowledges Mapillary's assistance. OSV-5M is a curated geolocation dataset, not the entirety of Mapillary. [P datasheet](https://arxiv.org/html/2404.18873); [W](https://osv5m.github.io/).
- **Confirmed:** `sequence`, `creator_username` and `creator_id` are declared in H's full loader; P says usernames are included for image attribution. P's historical inability to enforce user separation is not evidence that the present creator fields are complete or reliable. [H loader](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py); [P datasheet and limitations](https://arxiv.org/html/2404.18873).
- **Inferred, not confirmed:** OSV `id` may be a Mapillary image ID, since images originate from Mapillary and loader joins filenames to CSV IDs. Neither fact proves identity or a universal one-to-one mapping. **Unknown:** whether every OSV ID is directly usable as a current Mapillary image ID, as well as deleted images, collisions, missing creator/sequence IDs and their joinability. Do not rely on an ID match until verified. [P](https://arxiv.org/html/2404.18873); [H loader](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py).

## 9. License, attribution and access

- **Confirmed, with discrepancy:** H's card declares `cc-by-sa-4.0`; P's datasheet instead references Mapillary **CC BY-SA 2.0** and says attribute the image authors and cite the paper when using the proposed split. These statements do not resolve which version applies to each image or use. [H card](https://huggingface.co/datasets/osv5m/osv5m/blob/main/README.md); [P datasheet](https://arxiv.org/html/2404.18873); [CC BY-SA 4.0 terms](https://creativecommons.org/licenses/by-sa/4.0/); [CC BY-SA 2.0 terms](https://creativecommons.org/licenses/by-sa/2.0/).
- **Confirmed:** P calls the dataset open access and states usernames are included as attribution metadata. CC BY-SA includes attribution and share-alike conditions; consult the applicable license text for exact requirements, including changes and links. Paper citation is distinct from image-creator attribution. [P](https://arxiv.org/html/2404.18873); [license 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **Unknown:** current upstream Mapillary terms, exact per-image attribution and redistribution requirements, API access conditions, and resolution of the 2.0/4.0 discrepancy. M's detailed documentation was not readable in this environment. No claim is made that an API token is unnecessary or that all downstream uses are permitted.

## 10. Documented partial access

- **Confirmed:** G and H explicitly document selecting **the test set only** by downloading five numbered test ZIPs with `hf_hub_download`; they also describe full snapshot download and `load_dataset(..., full=False)`. The latter flag refers to metadata breadth, **not** a documented small image subset; the loader's split setup requests all 98 train and five test archives. Neither command was run. [G dataset instructions](https://github.com/gastruc/osv5m/blob/main/DATASET.md); [H loader](https://huggingface.co/datasets/osv5m/osv5m/blob/main/osv5m.py).
- **Confirmed:** P's resolution limitation states that higher-resolution versions can be accessed on Mapillary through the metadata, but does not in that statement provide a verified, current per-image retrieval procedure. [P limitations](https://arxiv.org/html/2404.18873).
- **Inferred:** Since the test example selects files individually, selecting one ZIP is conceptually possible using the same file-oriented approach, but it does not establish an efficient way to locate an arbitrary desired ID within a ZIP without first inspecting an index or archive. **Unknown:** a documented, currently working selective single-image or 100–200-image route from the official release, its transfer cost, and current Mapillary availability. No streaming, byte-range, thumbnail URL or API route is claimed verified.

## Summary and proposed next checks

**Confirmed:** OSV-5M is a 5.1M-image Mapillary-derived global geolocation benchmark with published train/test splits, 1 km and sequence separation, geographic labels and creator/sequence fields in the full loader. Contributor disjointness is explicitly not guaranteed. The released loader declares no sign annotations. Test archives can be selected without downloading the full release.

**Unresolved:** image-ID equivalence with Mapillary; creator and sequence completeness; usable sign labels and masks; efficient small-subset retrieval; exact metadata encodings; current Mapillary conditions; and the 2.0 versus 4.0 license discrepancy. No practical feasibility claim follows from documentation alone.

**Proposed future verification (not performed):** (1) resolve licensing and attribution with current official terms or maintainers; (2) examine release metadata schema, ID uniqueness, missing values and contributor/sequence overlap using a bounded, authorized approach; (3) verify a few ID matches and image availability only if later authorized, without assuming API access; (4) establish a reproducible 100–200-image pilot and transfer budget before downloading; (5) inspect image quality, geographic labels, sign presence and usable crop dimensions, and define a minimum crop size before experiments; (6) assess spatial, sequence and contributor-disjoint splitting, and how train/test masking and the mask itself could introduce shortcuts. These steps do not authorize a download, API call, training or methodological change.
