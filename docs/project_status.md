# Project checkpoint — 2026-12-19

## Current status

WP1 data acquisition and technical feasibility are complete through **WP1.2.3 B1**. The project has a verified local OSV-5M subset, reproducible EDA, and a pretrained traffic-sign detector that runs on the RTX 3060. Scientific detector validation and dataset feasibility for the downstream geographic comparison are still open. No experimental country list, split, masking protocol, or crop threshold has been finalized.

## Completed work

| Work package | Result |
|---|---|
| [WP1.2.1 — Dataset investigation](wp1_2_1_dataset_investigation.md) | Reviewed OSV-5M structure, labels, splits, provenance, image access, and annotation and licensing gaps. |
| [WP1.2.2 — Metadata validation](wp1_2_2_metadata_validation.md) and [individual image access](wp1_2_2_image_accessibility.md) | Verified a bounded CSV sample. The stored URLs returned HTTP 403 for all eight tested records. Hugging Face ZIP ranges worked for indexes, but no selected image was retrieved within budget. |
| [WP1.2.2 — Local acquisition](wp1_2_2_local_dataset_acquisition.md) and [Part C EDA](wp1_2_2_dataset_eda.md) | Downloaded and verified the pinned training CSV and archive 00 only. Inspected full metadata and archive composition, and decoded 200 seeded samples without fully extracting the archive. |
| [WP1.2.3 A — Detector investigation](wp1_2_3_detector_investigation.md) | Identified MTSD YOLOv4 as the broad-sign candidate. COCO's stop-sign and traffic-light classes do not substitute for general traffic-sign detection. |
| [WP1.2.3 B1 — Detector feasibility](wp1_2_3_detector_smoke_test.md) | **Technically completed.** The isolated PyTorch 2.3.0/CUDA 12.1 environment restored the public TorchScript loader. The existing MTSD YOLOv4 checkpoint ran on all ten prepared images on the RTX 3060, producing original-coordinate boxes and native-resolution overlays. The main environment was unchanged; no fallback or training was needed. |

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

- The ten images do not constitute independent ground truth. Recall, false positives, box quality, geographic variation, and usable sign yield are unknown. Empty predictions do not certify sign-free images; repeated boxes do not prove separate signs.
- Contributor-disjoint splitting must account for actual group sizes and cross-country contributors, plus sequence and geographic overlap. Shared Mapillary provenance makes overlap between MTSD and OSV-5M possible but unverified. Applicable weight and image usage and attribution terms remain unresolved for broader use or redistribution.
- Native-resolution signs may be too small for useful crops even when detected. The smoke-test images fit the input canvas without resizing, so the observed run did not exercise the downscaling path. Masking must be assessed at training and test time, including whether the mask itself creates shortcuts.

## Exact next task

**WP1.2.3 B2 — Independent manual detector validation and usable-sign feasibility.**

1. Select preliminary candidate countries from the archive and EDA based on contributor diversity, concentration, actual group sizes, and available images and sequences. Do not select final experimental countries yet.
2. Establish annotation rules for eligible sign faces, rear views, lights, markings, commercial signs, ambiguous objects, and occlusion/truncation.
3. Prepare an independent manual validation sample before inspecting model predictions, with verified positives and negatives and original-pixel boxes. Do not select the primary sample using the detector under evaluation.
4. Evaluate detection quality, box alignment, duplicate suppression, confidence thresholds, and minimum usable crop dimensions, reporting counts and denominators by sign size and geography where supported.
5. Estimate whether the local data can supply enough usable sign images across sufficiently diverse contributor groups before planning larger acquisition or experiments.
