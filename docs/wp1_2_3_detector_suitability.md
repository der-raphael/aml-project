# WP1.2.3 B5 — Traffic sign detector suitability

## Final B5 decision

Use MTSD YOLOv4 as a **high-confidence proposal generator** for native-resolution OSV-5M crops, with confidence 0.75, class-agnostic NMS IoU 0.30 and a provisional 16 px floor on both axes. The completed review supports proceeding to bounded automated selection, not large-scale dataset construction. The floor is not a quality guarantee, and detector output alone cannot certify sign-free masked images.

At 16 px, [B4](wp1_2_3_detector_evaluation.md) reported 20/31/35 retained crops, 19/22/23 correct size-eligible matches and 0/8/11 false positives for precision/balanced/recall, respectively. Each also included one correct match to a manual box below the floor. These exploratory results motivate the choice but are not independent generalization evidence. B5 separates automated proposal yield from manually confirmed suitable yield; it does not estimate detector precision, recall or F1 against comprehensive scene annotations.

## Independent pilot and GPU run

The [pilot manifest](../data/processed/osv5m/detector_suitability/sample_manifest.csv) contains 100 images each from DE, GB and IT, selected from the existing archive 00 metadata join. The [runner](../src/data_preparation/run_detector_suitability.py) reuses B3's Python 3.12 contributor-first draw: in fixed DE → GB → IT rounds, draw uniformly among sorted eligible contributors, then among their eligible rows sorted by image ID. Seed: **20261222**. Unlike B3's 45-image draw plus 55-image extension, B5 uses one 100-round draw and reserves image, contributor and sequence IDs from all 100 frozen B4 rows and all ten smoke inputs (smoke group IDs joined by image ID). Missing group IDs are excluded as in B3. No constraints were relaxed: 300 distinct image, contributor and sequence IDs, zero repetitions and zero prior overlaps on any of those identifiers. This is independence by released IDs, not proof of distinct real-world contributors, scenes or detector training provenance. Sampling was metadata-only, not uniform over images, and did not use visible signs or predictions.

All 300 selected JPEGs decoded upright and were copied byte-for-byte, with native widths 320–1,138 px; 298 heights are 512 px and the other two are 240 and 682 px. Inference reused the reviewed checkpoint, class mapping, preprocessing and postprocessing from B4: batch one, float32, 960 px right/bottom-padded canvas and downscale only (seven inputs downscaled internally), initial confidence 0.01 and class-aware merge-NMS IoU 0.45. Boxes were restored to native coordinates. One RTX 3060 pass using PyTorch 2.3.0+cu121 saved [705 boxes in 131 images](../data/processed/osv5m/detector_suitability/predictions.json); zero clipping discards or candidate/detection limit truncations. The upstream meshgrid warning was nonfatal. Model load took 0.568 s and the measured run 31.533 s including load and the image pipeline, excluding CUDA initialization, export, checkpoint fingerprinting and JSON output. Peak PyTorch allocation/reservation: 602/742 MiB. Forward/pipeline sums (s): DE 5.868/8.678, GB 14.247/15.739, IT 5.081/6.547. The pipeline includes JPEG decode through box preparation. Country timing differences are descriptive, not isolated throughput comparisons.

## Crop yield and contributor distribution

All six settings reuse those saved predictions. B4's class-agnostic NMS runs after each confidence filter; the floor is applied afterward to **both continuous native box dimensions**. Integer crops round outward so that they cover the predicted rectangle. This can produce a 20 px raster crop from a box in the under-20 predicted band.

| Configuration (confidence / NMS IoU) | Floor per side | DE crops / images (%) | GB crops / images (%) | IT crops / images (%) |
|---|---:|---:|---:|---:|
| Precision (0.75 / 0.30) | 16 | 25 / 15 (15%) | 19 / 10 (10%) | 20 / 13 (13%) |
| Precision (0.75 / 0.30) | 20 | 19 / 12 (12%) | 15 / 10 (10%) | 16 / 12 (12%) |
| Balanced (0.25 / 0.50) | 16 | 28 / 16 (16%) | 20 / 10 (10%) | 25 / 15 (15%) |
| Balanced (0.25 / 0.50) | 20 | 21 / 14 (14%) | 16 / 10 (10%) | 19 / 13 (13%) |
| Recall (0.05 / 0.50) | 16 | 30 / 16 (16%) | 25 / 14 (14%) | 34 / 19 (19%) |
| Recall (0.05 / 0.50) | 20 | 22 / 14 (14%) | 19 / 12 (12%) | 26 / 16 (16%) |

Each cell uses 100 source images. At the preferred setting, raising the floor drops 14 predicted crops and four positive images (38 → 34). GB retains the fewest positive images at every setting; switching to recall adds more 16 px positive images in IT (+6 vs precision) than DE (+1), but cannot establish better usable yield. These differences mix sign prevalence, acquisition, scene composition and detector behavior; the pilot does not identify their causes.

Because the draw enforces one image per contributor and sequence, remaining distinct contributor and sequence counts **both equal** retained image counts. Concentration uses retained images, not crops: at precision/16, largest-contributor shares are DE 6.7%, GB 10.0%, IT 7.7%, and top-five shares are 33.3%, 50.0%, 38.5%. These are consequences of small retained denominators, not evidence that a scaled dataset will be balanced or a new test of the country screening criteria. Median precision/16 widths × heights (separate axis medians) are DE 34.2 × 27.1, GB 31.6 × 28.2, IT 33.7 × 26.6 px. The [yield CSV](../data/processed/osv5m/detector_suitability/tables/crop_yield.csv) includes per-setting min/median/max dimensions, contributor concentration, shared forward/pipeline and per-configuration NMS/per-floor summary timing. Do not sum shared timing across filters; postfilter timing excludes table and visual writes. The [contributor CSV](../data/processed/osv5m/detector_suitability/tables/contributor_distribution.csv) records retained and non-retained pilot groups.

## Owner crop quality review protocol

All 64 precision/16 crops were eligible for selection. The review pack contains 60 native PNG crops and five lossless contact sheets (12 per page). Seed **20261223** shuffles each country × continuous size band (short side 16–<20 or ≥20 px), then draws round-robin across nonempty groups. Review counts (small/larger): DE 6/16, GB 4/15, IT 4/15. The native and nearest-neighbor views show, respectively, the actual pixels and an enlarged view without invented detail. The pack was initially ungraded; the completed judgments are summarized below.

1. Open the [contact sheets](../data/processed/osv5m/detector_suitability/contact_sheets/) and [review CSV](../data/processed/osv5m/detector_suitability/crop_quality_review.csv). Match by crop ID. Use the linked-by-path native PNG when a sheet viewer scales the page; consult the manifest's source image for context if needed.
2. Enter exactly one value in the blank quality column: **Suitable traffic sign crop**, **Genuine traffic sign but insufficient visual detail**, **Incorrect detection**, or **Uncertain**. Judge whether native pixels convey recognizable sign content for the intended experiment, not whether the enlarged view merely resembles a sign. Optionally add notes. Preserve IDs and save as CSV.
3. Compare outcomes by country and size band and count distinct image IDs with at least one crop marked suitable. Keep uncertain crops separate. This confirms suitability only for reviewed crops; unreviewed and detector-missed signs are unknown. Treat resulting image counts as confirmed minima, not a population-wide correction or detector accuracy metric.

## Final crop quality review

The corrected [review CSV](../data/processed/osv5m/detector_suitability/crop_quality_review.csv) contains 60 unique crop IDs and exactly one valid, nonblank judgment per row. All rows matched the saved precision/16 candidate set by crop and source image ID, country, confidence, predicted dimensions and size band. Counts below describe the reviewed crops only.

| Group | Reviewed | Suitable | Genuine, insufficient detail | Incorrect | Uncertain |
|---|---:|---:|---:|---:|---:|
| Overall | 60 | 46 (76.7%) | 14 (23.3%) | 0 | 0 |
| DE | 22 | 19 | 3 | 0 | 0 |
| GB | 19 | 13 | 6 | 0 | 0 |
| IT | 19 | 14 | 5 | 0 | 0 |
| 16–<20 px | 14 | 9 (64.3%) | 5 (35.7%) | 0 | 0 |
| ≥20 px | 46 | 37 (80.4%) | 9 (19.6%) | 0 | 0 |
| DE, 16–<20 px | 6 | 4 | 2 | 0 | 0 |
| DE, ≥20 px | 16 | 15 | 1 | 0 | 0 |
| GB, 16–<20 px | 4 | 2 | 2 | 0 | 0 |
| GB, ≥20 px | 15 | 11 | 4 | 0 | 0 |
| IT, 16–<20 px | 4 | 3 | 1 | 0 | 0 |
| IT, ≥20 px | 15 | 11 | 4 | 0 | 0 |

| Country | 16 px predicted-positive images | 16 px manually verified suitable images | 20 px predicted-positive images | 20 px manually verified suitable images |
|---|---:|---:|---:|---:|
| DE (n=100) | 15 | 12 | 12 | 9 |
| GB (n=100) | 10 | 9 | 10 | 8 |
| IT (n=100) | 13 | 10 | 12 | 10 |
| Overall (n=300) | 38 (12.7%) | 31 (10.3%) | 34 (11.3%) | 27 (9.0%) |

Image counts deduplicate source IDs within each threshold. The 20 px floor raises the reviewed suitable share from 76.7% to 80.4%, but drops nine suitable crops and four distinct images that have no verified suitable crop at 20 px (three DE, one GB). All 14 smaller crops were reviewed, as were 46 of 50 larger crops. Four larger crops remain ungraded, from four distinct images (three DE, one IT). One DE and the IT image already have a verified suitable crop at both floors; only the other two DE images could increase either verified image count. Thus the **within-pilot** range for images with suitable retained proposals is 31–33 at 16 px and 27–29 at 20 px, conditional on the recorded grades. These bounds neither count detector-missed signs nor describe uncertainty on future samples. Zero incorrect detections among reviewed crops does not certify the full set or a population error rate.

## Masking feasibility

B4's no-floor precision-oriented configuration missed 93/129 confirmed fronts; recall-oriented recovered 57/129 (44.2%), still missing 72 and producing 39 front-evaluation FPs. Even this lower threshold is not a validated sign-removal method. B4 localization metrics do not measure pixel-level removal; partial overlap, distant or small signs, and sign backs can leave residual cues.

The [six before/after comparisons and native masked PNGs](../data/processed/osv5m/detector_suitability/masking/) are illustrative. Seed **20261224** draws two per country among images with at least one recall-oriented detection (0.05 / 0.50, no floor); this conditions on predictions and is not a masking audit. Black rectangles cover native box pixels, leaving originals intact. Across the six images, 12 boxes were masked, seven below 16 px; the [example index](../data/processed/osv5m/detector_suitability/masking/examples.csv) gives union area from 88 to 15,582 pixels (about 0.02–4.46%). In DE 1002531823890180, overlapping rectangles visibly obscure adjacent context around a direction board while a distant dark panel remains. In GB 975256063246592, the edit is tiny and roadside sign-like details remain. Neither observation verifies the identity of the remaining objects. False detections can also mask non-sign content. Rectangle count, position, size, edges and covered background can encode country, scene or acquisition cues; residual signs can leave the comparison confounded in the other direction. Before interpreting full-vs-masked differences, assess masks in both training and testing, use the same source images and contributor-disjoint splits across conditions, and test whether mask geometry alone or a comparable non-sign occlusion explains differences. No masking protocol is finalized.

## Scaling requirements

Estimates are ceil(target / observed image yield): the number of source images needed **if the same rate of images with retained predictions transfers**, not verified counts of genuine, usable sign images. The [scaling CSV](../data/processed/osv5m/detector_suitability/tables/scaling_requirements.csv) covers all six settings; the preferred setting is summarized here. Availability comes from the existing [complete-training and archive counts](../reports/tables/wp1_2_3/country_candidates.csv); those are gross metadata counts including previously sampled images, not eligible reserves.

| Country | Archive 00 images / contributors | Training images / contributors | 300 predicted-positive images | 600 | 1,000 |
|---|---:|---:|---:|---:|---:|
| DE | 2,798 / 532 | 272,282 / 2,143 | 2,000 | 4,000 | 6,667 |
| GB | 1,348 / 166 | 137,648 / 563 | 3,000 | 6,000 | 10,000 |
| IT | 1,185 / 244 | 115,084 / 1,258 | 2,308 | 4,616 | 7,693 |

At precision/20, the 300 / 600 / 1,000 target estimates are DE 2,500 / 5,000 / 8,334; GB unchanged; IT 2,500 / 5,000 / 8,334. Archive 00 alone falls short of the preferred-setting point estimate for 300 images in GB and IT and 600 in all three. This is a local sourcing limitation, not a demonstrated shortage in complete OSV-5M. In particular, archive GB and IT cannot provide even 300 distinct contributors before filtering if the one-image-per-contributor pilot rule is carried forward. The larger metadata totals are not locally available images, proof of access or proof of balanced usable groups. Retain the current shortlist and screens.

For suitable-positive images, use the same formula with the **confirmed image count divided by 100**, not the reviewed fraction of suitable crops. These projections use the confirmed pilot minima as planning rates, not guaranteed conservative bounds on future source needs.

| Floor | Country | Confirmed pilot yield | Sources for 300 suitable images | 600 | 1,000 |
|---|---|---:|---:|---:|---:|
| 16 px | DE | 12% | 2,500 | 5,000 | 8,334 |
| 16 px | GB | 9% | 3,334 | 6,667 | 11,112 |
| 16 px | IT | 10% | 3,000 | 6,000 | 10,000 |
| 20 px | DE | 9% | 3,334 | 6,667 | 11,112 |
| 20 px | GB | 8% | 3,750 | 7,500 | 12,500 |
| 20 px | IT | 10% | 3,000 | 6,000 | 10,000 |

If both unresolved DE images qualified, DE's 300-image projection would fall to 2,143 at 16 px or 2,728 at 20 px. At the confirmed rates, archive 00 clears the gross 300-image estimate only for DE at 16 px, and does not clear any 600-image estimate. Multiple archives would likely be needed for these targets in GB and IT; neither the number of archives nor a balanced eligible reserve is established.

Small counts, one archive, contributor-first sampling, prior group exclusions and unreviewed or visually unusable crops limit extrapolation. Uniform archive scanning or sampling multiple images per contributor could yield a different rate. Contributor balancing and disjoint splitting can reduce effective yield further, especially with geographically clustered large groups or contributors spanning countries. The missing-review sensitivity is not a confidence interval; no IID interval or population-wide precision correction is justified by this draw. Check actual retained group sizes and split feasibility before deciding any larger experiment.

## Reproduction and checks

From the repository root in PowerShell, with the existing isolated environment, the local archive 00 and its joined metadata, frozen B4 manifest, smoke inputs/config, B2 country counts and checkpoint in their existing locations:

```powershell
# Rebuild reports and visuals from saved predictions; no GPU inference.
& .\.venv-detector\Scripts\python.exe src/data_preparation/run_detector_suitability.py analyze

# Optional full reproduction into a separate directory; one GPU pass.
& .\.venv-detector\Scripts\python.exe src/data_preparation/run_detector_suitability.py collect --output data/processed/osv5m/detector_suitability_reproduction
& .\.venv-detector\Scripts\python.exe src/data_preparation/run_detector_suitability.py analyze --output data/processed/osv5m/detector_suitability_reproduction
```

The runner refuses to overwrite saved predictions and leaves an existing owner review CSV intact. Timing is run-dependent. The generated B5 dataset, predictions and review materials are local and Git-ignored. Verified the seeded manifest ordering, 300 byte-identical archive exports, saved manifest fingerprint and box geometry, 18 yield and 54 scaling combinations, 60 unique review rows with native crop dimensions and blank judgments, and six native-sized nonempty masks. Pre/post SHA-256 snapshots matched for all 227 existing validation and WP1.2.3 report artifacts checked. No downloads, installs, training, additional annotations, threshold search, commit or push.
