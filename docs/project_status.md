# Project checkpoint — 2026-12-20

## Current status

**WP1.2 — Dataset investigation and feasibility is complete**, including the B5 manual crop quality evaluation. The [final assessment](wp1_2_final_assessment.md) records evidence and decisions. Use OSV-5M from the official Hugging Face ZIP archives and MTSD YOLOv4 for crop extraction (confidence 0.75, class-agnostic NMS IoU 0.30, provisional 16 px minimum on both axes). Final countries, contributor-disjoint split feasibility, licensing for broader use and a validated masking protocol remain open.

## Completed work

| Work package | Result |
|---|---|
| [WP1.2.1 — Dataset investigation](wp1_2_1_dataset_investigation.md) | Reviewed OSV-5M structure, labels, splits, provenance, image access, and annotation and licensing gaps. |
| [WP1.2.2 — Metadata validation](wp1_2_2_metadata_validation.md) and [individual image access](wp1_2_2_image_accessibility.md) | Verified a bounded CSV sample. The stored URLs returned HTTP 403 for all eight tested records. Hugging Face ZIP ranges worked for indexes, but no selected image was retrieved within budget. |
| [WP1.2.2 — Local acquisition](wp1_2_2_local_dataset_acquisition.md) and [Part C EDA](wp1_2_2_dataset_eda.md) | Downloaded and verified the pinned training CSV and archive 00 only. Inspected full metadata and archive composition, and decoded 200 seeded samples without fully extracting the archive. |
| [WP1.2.3 A — Detector investigation](wp1_2_3_detector_investigation.md) | Identified MTSD YOLOv4 as the broad-sign candidate. COCO's stop-sign and traffic-light classes do not substitute for general traffic-sign detection. |
| [WP1.2.3 B1 — Detector feasibility](wp1_2_3_detector_smoke_test.md) | **Technically completed.** The isolated PyTorch 2.3.0/CUDA 12.1 environment restored the public TorchScript loader. The existing MTSD YOLOv4 checkpoint ran on all ten prepared images on the RTX 3060, producing original-coordinate boxes and native-resolution overlays. The main environment was unchanged; no fallback or training was needed. |
| [WP1.2.3 B2 — Preliminary country selection](wp1_2_3_country_selection.md) | Screened all 222 country codes using complete training metadata. Ten pass all four accepted criteria. DE, GB and IT are convenient candidates for local detector validation; archive availability did not determine the shortlist. |
| [WP1.2.3 B3 — Manual validation preparation](wp1_2_3_manual_validation_preparation.md) | **Preparation complete.** Extended the reviewed 45-image sample to 100 images (34 DE, 33 GB, 33 IT) to improve the reliability of detector evaluation and downstream preparation. The 100-image target is a pragmatic project decision, not a scientifically derived minimum. Verified preservation of all 45 original annotations, images, and manifest rows against local checksummed backups and image hashes. The 55 additions use the same contributor-aware draw with seed 20261221; contributor and sequence IDs remain globally unique, with no smoke-test images. The one-archive, three-country sample remains a feasibility set, not a representative benchmark. |
| [WP1.2.3 B4 — Detector quality evaluation](wp1_2_3_detector_evaluation.md) | **Complete.** Verified all 100 reviews and preserved the original 45. Ran one RTX 3060 pass; at confidence 0.25 and IoU 0.50, the front-sign reference had 57.5% precision and 38.8% recall. Extra class-agnostic NMS at 0.50 improved precision to 76.9% at the same recall. At a 16 px floor, that configuration yielded eligible matched crops in 16/100 images. Settings are exploratory. |
| [WP1.2.3 B5 — Detector suitability](wp1_2_3_detector_suitability.md) | **Complete.** All 60 crop reviews are valid: 46 suitable and 14 genuine but lacking detail. At 16 px, 31 of 300 pilot images have a verified suitable crop versus 38 predicted positive; at 20 px, 27 versus 34. Four larger crops remain outside the review and could add at most two images at either floor. Archive 00 falls short of the 300-suitable-image projection for GB and IT; masking remains illustrative only. |

## Country screening decision

The accepted screens are at least 10,000 available images and 100 distinct contributors per country, a maximum individual contributor share of 15%, and a maximum combined top-five share of 40%. These are pragmatic heuristics, not scientifically established numerical requirements. The prior targeted literature review supports controlling contributor imbalance and acquisition-related data leakage, but did not identify universal numerical thresholds. We assume these criteria provide a sufficiently diverse starting dataset; empirically optimizing them is outside the 75-hour project scope.

Retain the ten-country shortlist (DE, GB, IT, ES, IN, DK, TR, AT, CZ and CH). Reconsider it only if traffic sign filtering or contributor-disjoint splitting demonstrates insufficient data availability or contributor diversity. Contributor-disjoint splitting remains mandatory for the corresponding evaluation protocol.

## Dataset and EDA findings

- Both downloaded file sizes and SHA-256 digests matched their published LFS metadata. The CSV parsed to **4,894,684 records with distinct image IDs** across 222 country codes; no duplicate IDs or invalid coordinate pairs were found under the documented checks.
- Archive 00 contains **50,000 matched JPEGs** across **190 of 222** country codes. Coverage is broad but uneven: the US accounts for 25.1% of the archive. All 200 sampled images decoded; their height was 512 pixels. This does not establish sign availability.
- The full training data contain **20,393 contributor ID strings** and **1,391,425 sequence strings**; **2,344 contributor IDs** appear in multiple countries. Contributor IDs were kept as supplied and are not verified real-world identities. The largest contributor accounts for 4.9% of DE images versus 95.4% of PK images, illustrating why country counts alone are insufficient for planning disjoint splits.

## External review of the ten-image smoke test

These observations were supplied by an external review of the [local predictions](../data/processed/osv5m/traffic_sign_detector_smoke_test/mtsd/predictions.json). They were not recomputed at this checkpoint. “Raw” here means the saved detector output before the external review's extra filtering; it is not the model tensor before the detector's own postprocessing.

| Observation | Result |
|---|---:|
| Raw predictions | 28 across three images |
| Predicted regions after experimental class-agnostic NMS at IoU 0.5 | 12 |
| Raw predictions at least 16 × 16 original pixels | 1 |
| Raw predictions at least 20 × 20 original pixels | 0 |
| Median shorter bounding-box dimension | Approximately 13 original pixels |
| Raw predictions retained at confidence ≥ 0.10 / 0.25 / 0.50 | 15 / 10 / 7 |

These are preliminary smoke-test observations, **not accuracy measurements, counts of true signs, or finalized filtering settings**.

## Remaining limitations

- The ten smoke-test images had no independent ground truth. B4 measures recall, false positives, box quality and crop yield on a separate small feasibility sample; it does not establish geographically representative yield. Empty predictions do not certify sign-free images; repeated boxes do not prove separate signs.
- Contributor-disjoint splitting must account for actual group sizes and cross-country contributors, plus sequence and geographic overlap. Shared Mapillary provenance makes overlap between MTSD and OSV-5M possible but unverified. Applicable weight and image usage and attribution terms remain unresolved for broader use or redistribution.
- Native-resolution signs may be too small for useful crops even when detected. The smoke-test images fit the input canvas without resizing, so the observed run did not exercise the downscaling path. Masking must be assessed at training and test time, including whether the mask itself creates shortcuts.

## Exact next task

**WP1.3 — Automated image selection:** implement bounded ZIP/member candidate selection, a resumable detector/crop extraction runner, and a per-country retention and contributor/sequence audit. Expected outputs are a reproducible candidate manifest, local predictions/crops and a crop manifest, and yield/diversity and split-feasibility reports. Start with available data; see the [WP1.3 handoff](wp1_2_final_assessment.md#wp13-handoff--automated-image-selection).
