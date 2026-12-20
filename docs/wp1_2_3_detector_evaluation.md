# WP1.2.3 B4 — Traffic sign detector quality evaluation

## 1. Objective

Assess MTSD YOLOv4 localization and native crop yield on the frozen OSV-5M pilot, not class accuracy or final detector suitability.

## 2. Frozen validation dataset and verification

All 100 exported originals decoded at their manifest dimensions. Image IDs matched the manifest exactly: 34 DE, 33 GB, 33 IT, with 100 distinct nonmissing contributor IDs and 100 distinct nonmissing sequence IDs. All boxes had valid integer native edges and all review states agreed with box presence. There were 52 boxed reviews and 48 reviewed negatives, with 220 boxes: 129 confirmed fronts, 50 confirmed rears and 41 uncertain objects. There were **no discrepancies** from the prior counts.

The 45 original annotation entries matched the pre-extension backup, the old manifest matched the exact byte prefix, and both backup files and all 45 original JPEGs matched the recorded hashes. The [frozen inputs](../data/processed/detector_validation/frozen/) are exact byte copies. SHA-256:

| Frozen file | Digest |
|---|---|
| annotations.json | d555c7ef5db15bab929027b4c3d040950fe8ed65760667a826788417fa50da83 |
| sample_manifest.csv | e06b78079c885a8f11358518d6148c1a4d0a976491b50a1530d099268b70190b |

## 3. Detector and inference configuration

The [smoke-test pipeline](wp1_2_3_detector_smoke_test.md) ran once on all 100 images on the RTX 3060 using the isolated PyTorch 2.3.0+cu121 environment. It used batch size one, float32, a 960 px canvas, bilinear downscaling only (2 images downscaled), and right/bottom padding at 0.56. Collection used strict objectness and class-product thresholds > 0.01, multi-label class-aware NMS at 0.45, and the smoke-test merge/redundancy rule. Saved boxes are clipped to original pixel edges and retain model-canvas boxes, class IDs, names and scores. The matching experiments add no model passes.

Checkpoint SHA-256: `88da256b623a2859e8b7ce7d44f3a87cf764e3fd666235bcdc3891394d59425b`. The [prediction file](../data/processed/detector_validation/predictions.json) records the configuration checksum, per-image timings, caps and original-coordinate transform inputs. It contains 250 final boxes; no boxes were discarded after mapping/clipping. The maxima per image were 192 candidate labels and 44 class-aware NMS survivors before the merge rule: no truncation at the 30,000-candidate or 500-detection caps.

Measured wall time was **18.24 s**, from model load to collection completion before the JSON write, including a 0.53 s load. Synchronized forward passes totaled 15.09 s (median 0.051 s). Peak PyTorch allocation was 602 MiB and reservation 742 MiB (not whole-device usage). A first preflight failed resetting CUDA memory counters before initialization; explicit CUDA initialization fixed it before any model forward. The successful run emitted the non-fatal PyTorch meshgrid warning.

## 4. Evaluation methodology

Protocol fixed before inspecting predictions. Use continuous original-pixel edge coordinates without rounding or a primary size floor. Primary ground truth is confirmed front-facing only; secondary includes every non-uncertain front and rear box. The detector is not a facing classifier.

At each score threshold (inclusive), sort within each image by descending confidence, breaking ties by saved prediction order. For each prediction choose the unmatched eligible annotation with greatest IoU at or above the evaluation cutoff (0.50 primary, 0.30 and 0.75 sensitivity); annotation order breaks IoU ties. If no eligible match is available, check overlap with already matched eligible boxes at the same cutoff: count such a prediction as a duplicate false positive even if it also overlaps an excluded annotation. Only then ignore predictions meeting that IoU cutoff with excluded annotations (rear or uncertain in primary, uncertain only in secondary). Other unmatched predictions are false positives. An ignored annotation may absorb more than one prediction. Unmatched eligible boxes are false negatives. Negative-image rates use explicitly reviewed no-sign images, not images merely lacking confirmed fronts.

Run greedy class-agnostic NMS independently per image, at strict IoU > 0.30, 0.50 or 0.70, with the same confidence and tie order, and compare with no extra NMS. Audit potential adjacent-sign losses where a suppressed box was matched to a distinct sign before NMS, that sign is missed after NMS, and the suppressor was matched to another sign before NMS. Also audit lost matches with an unmatched suppressor, which can occur when a coarse box spans several panels. Inspect examples rather than equating overlap with duplication.

Crop-size recall conditions on manual dimensions while leaving prediction matching unchanged. Separately report crop yield and matched yield after requiring both predicted dimensions to meet each floor; do not rematch or remove small manual signs from overall recall. A potentially usable crop passes the proposed detector and size filters; only localization, not visual or classification utility, is measured. Dimensions are continuous edge differences; native crops for visual inspection use the integer manual edges. Precision, recall and IoU statistics with no denominator are blank; F1 is 2TP/(2TP+FP+FN), blank only if that denominator is zero.

Use confidence 0.25 and no extra NMS as a fixed reference for overall results; qualitative overlays use that same reference so duplicates remain visible. Inspect crops at native size and enlarged without claiming recovery of detail.


## 5. Overall detection performance

Fixed reference: confidence >= 0.25, no extra NMS. The same 89 predictions are evaluated in every row.

| Target | IoU | TP | FP | FN | Ignored | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Front | 0.30 | 53 | 34 | 76 | 2 | 60.9% | 41.1% | 49.1% |
| Front | 0.50 | 50 | 37 | 79 | 2 | 57.5% | 38.8% | 46.3% |
| Front | 0.75 | 23 | 66 | 106 | 0 | 25.8% | 17.8% | 21.1% |
| All confirmed | 0.30 | 53 | 34 | 126 | 2 | 60.9% | 29.6% | 39.8% |
| All confirmed | 0.50 | 50 | 37 | 129 | 2 | 57.5% | 27.9% | 37.6% |
| All confirmed | 0.75 | 23 | 66 | 156 | 0 | 25.8% | 12.8% | 17.2% |

At IoU 0.50, the 50 matches had mean IoU 0.739 and median 0.730; 16 of 37 FPs were duplicate predictions. There were 8 FPs over 48 reviewed negatives (0.167 per negative; 3/48 images affected, 6.25%). Rear recall was 0/50 at the reference for all three IoU cutoffs. The drop at 0.75 shows that boxes sufficient for coarse localization need not be tight enough to isolate individual panels. See the [complete summary](../reports/tables/wp1_2_3/detector_evaluation_summary.csv).

## 6. Confidence threshold investigation

[All eleven thresholds](../reports/tables/wp1_2_3/confidence_threshold_results.csv) use the same saved predictions. With no extra NMS, confidence 0.01 retains 250 boxes (59 TP, 187 FP, 70 FN, 4 ignored; 24.0% precision, 45.7% recall). At 0.50 there are 58 boxes (44 TP, 12 FP, 85 FN, 2 ignored; 78.6% precision, 34.1% recall). At 0.90 there are only 28 (27 TP, 1 FP, 102 FN; 96.4% precision, 20.9% recall). Lowering confidence recovers some signs, but even the lowest operating point misses more than half of eligible fronts.

Figures: [precision–recall sweep](../reports/figures/wp1_2_3/precision_recall.png), [metrics by confidence](../reports/figures/wp1_2_3/confidence_performance.png), [prediction count by confidence](../reports/figures/wp1_2_3/confidence_prediction_count.png). Curves connect only the tested operating points; they are not AP estimates.

## 7. Duplicate suppression investigation

At confidence 0.25:

| Extra NMS | Suppressed | TP | FP | Duplicate FP | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| None | 0 | 50 | 37 | 16 | 57.5% | 38.8% | 46.3% |
| 0.30 | 26 | 49 | 12 | 0 | 80.3% | 38.0% | 51.6% |
| 0.50 | 22 | 50 | 15 | 0 | 76.9% | 38.8% | 51.5% |
| 0.70 | 20 | 50 | 17 | 1 | 74.6% | 38.8% | 50.8% |

At confidence 0.01, NMS 0.50 removes 124 boxes and cuts duplicates from 87 to 1 without losing a matched sign; at confidence 0.90 it removes none. NMS 0.30 loses three matches at 0.01 and one at 0.25. Visual inspection of the three distinct [suppression-loss cases](../reports/figures/wp1_2_3/suppression_loss_audit.png) shows a broad prediction spanning stacked direction panels (308374724236560), another spanning side-by-side panels (816247322643279), and a shifted competing prediction on the same apparent panel (234296468455688, the 0.25 loss). In the first two, the broad box suppresses a valid individual-panel box; it does not itself match a distinct eligible panel. The audit found no case with both boxes individually matched to distinct panels before suppression. No such match losses were flagged at 0.50 or 0.70. Suppressed count is not synonymous with duplicate count. See the [44-configuration table](../reports/tables/wp1_2_3/duplicate_suppression_results.csv) and [comparison plot](../reports/figures/wp1_2_3/duplicate_suppression.png).

## 8. Crop size investigation

At confidence 0.25, NMS 0.50, IoU 0.50:

| Minimum each side | Manual signs (images) | Matched before crop filter | Conditional recall | Predicted crops (images) | Eligible matches after crop filter (images) |
|---|---:|---:|---:|---:|---:|
| None | 129 (37) | 50 | 38.8% | 67 (28) | 50 (24) |
| 5 | 100 (34) | 50 | 50.0% | 67 (28) | 50 (24) |
| 10 | 50 (27) | 38 | 76.0% | 50 (24) | 37 (21) |
| 16 | 28 (20) | 25 | 89.3% | 31 (19) | 22 (16) |
| 20 | 19 (16) | 17 | 89.5% | 26 (18) | 16 (14) |
| 24 | 8 (8) | 8 | 100% | 12 (8) | 5 (5) |
| 32 | 2 (2) | 2 | 100% | 6 (3) | 2 (2) |
| 48 | 2 (2) | 2 | 100% | 4 (3) | 2 (2) |

Below 10 px, only 12/79 manual fronts were matched; none of the 29 below 5 px were matched. The apparent perfect recall at 24+ px is based on eight signs and does not imply perfect retained crop yield. The [full table](../reports/tables/wp1_2_3/crop_size_results.csv) also gives the number of images with an eligible match before prediction-size filtering and compares the reference and candidate settings. See the [native size histogram](../reports/figures/wp1_2_3/native_sign_sizes.png) and [image yield plot](../reports/figures/wp1_2_3/crop_image_yield.png).

The [native crop sheet](../reports/figures/wp1_2_3/native_crop_contact_sheet.png) samples up to two confirmed fronts in each disjoint shorter-side bin in manifest/annotation order, using seed 20261221 plus the bin index. It shows the exact manual crop beside nearest-neighbor enlargement. Some 16–<20 px examples preserve recognizable shape or color but little fine detail; even a 24 px example has illegible detail. The 32–<48 px bin has no confirmed fronts. Enlargement shows the available pixels, not recovered information.

## 9. Country-specific results

Balanced candidate, before the crop floor for precision and recall; crop columns apply a 16 px minimum on both axes. Counts are descriptive.

| Country | Images | All boxes / confirmed / front | Precision | Recall | Negative FPs / negative images (affected) | Predicted crops / images | Matched crop images |
|---|---:|---:|---:|---:|---:|---:|---:|
| Germany | 34 | 75 / 62 / 48 | 21/27 (77.8%) | 21/48 (43.8%) | 1/13 (1) | 13 / 7 | 6 |
| United Kingdom | 33 | 39 / 27 / 13 | 6/10 (60.0%) | 6/13 (46.2%) | 4/21 (2) | 7 / 4 | 2 |
| Italy | 33 | 106 / 90 / 68 | 23/28 (82.1%) | 23/68 (33.8%) | 0/14 (0) | 11 / 8 | 8 |

The UK had fewer confirmed fronts and fewer images with a size-eligible match. Italy had the most confirmed fronts, the lowest measured front recall and the most matched crop images. These are sample-level differences, not grounds to rank or exclude countries. [Country table](../reports/tables/wp1_2_3/country_detector_results.csv).

## 10. Qualitative error analysis

All 100 [native-image overlays](../data/processed/detector_validation/overlays/) show manual boxes and reference predictions, with a legend distinguishing matches, misses, false positives, duplicates and ignored cases. The [error sheet](../reports/figures/wp1_2_3/error_analysis_contact_sheet.png) samples up to two instances per alphabetically sorted error category from manifest and box order, with seed 20261221 plus the category index; where available, ignored predictions are preferred for the excluded category. It includes a whole-scene thumbnail and enlarged region and is illustrative, not frequency-weighted.

The examples include independent successful panel matches on direction boards, repeated boxes on one round sign, small misses in distant stacks, larger misses in dark or glare-affected regions, a prediction mixing a parking sign and supplementary panel, and a bus route number detected in a reviewed negative. Rear or uncertain examples remain excluded under the documented rules; no review labels were changed.

## 11. Candidate detector configurations

| Candidate | Confidence / NMS | TP / FP / FN / ignored | Precision / recall | Predicted crop images / eligible matched crop images at 16 px |
|---|---|---|---|---|
| Precision-oriented | 0.75 / 0.30 | 36 / 1 / 93 / 0 | 97.3% / 27.9% | 14 / 14 |
| Balanced | 0.25 / 0.50 | 50 / 15 / 79 / 2 | 76.9% / 38.8% | 19 / 16 |
| Recall-oriented | 0.05 / 0.50 | 57 / 39 / 72 / 3 | 59.4% / 44.2% | 21 / 17 |

The precision candidate reduces contamination substantially at a cost of two size-qualified matched images relative to the balanced option in this sample. The balanced candidate keeps all reference matches and removes duplicate FPs. The recall candidate adds only one size-qualified matched image over balanced while adding 24 FPs before size filtering. Dropping further to 0.01 at NMS 0.50 adds two front matches but no additional 16 px matched images, so higher overall recall does not justify that operating point for crop collection here. Use 16 px per side as a provisional yield-oriented floor, with 20 px as a stricter comparison; crop size is not a test of symbol readability or freedom from shortcuts.

## 12. Limitations

- This small feasibility set uses contributor-aware rather than uniform image sampling, covers three countries and one archive, and was reviewed by one annotator. There is no inter-annotator estimate. Counts do not establish geographic representativeness of crop yield.
- OSV-5M and MTSD may overlap in imagery, contributors or sequences; detector training overlap was not verified. Unique review contributors and sequences do not establish training-set independence.
- IoU is sensitive to small shifts on small boxes. Some nominal false positives or misses reflect boundary or adjacent-panel disagreement rather than absent localization. Class labels and facing classification were not evaluated.
- The same 100 images were used for comparing and proposing settings; performance of the proposed candidates is exploratory and may be optimistic. A matched crop can still be unusable for the geographic task; rear and uncertain overlaps are not validated sign crops.

## 13. Recommended next steps

B4 is complete and its measurements remain unchanged. The separate [B5 pilot and crop review](wp1_2_3_detector_suitability.md#final-crop-quality-review) support using the precision-oriented configuration and provisional 16 px minimum for extraction in WP1.3. Neither B4 nor B5 validates complete sign masking. Audit retention and contributor/sequence groups during selection, and evaluate masking and its shortcuts at both training and test time before drawing conclusions from masked comparisons.

### Reproduction and checks

From the repository root in PowerShell:

```powershell
& .venv-detector/Scripts/python.exe src/data_preparation/evaluate_traffic_sign_detector.py freeze
& .venv-detector/Scripts/python.exe src/data_preparation/evaluate_traffic_sign_detector.py self-test
# Only before the first collection: refuses to overwrite saved predictions.
& .venv-detector/Scripts/python.exe src/data_preparation/evaluate_traffic_sign_detector.py collect
# Reuse saved predictions; the existing main environment supplies matplotlib.
& .venv/Scripts/python.exe src/data_preparation/evaluate_traffic_sign_detector.py evaluate --visuals
```

Synthetic checks cover exact and disjoint boxes, duplicates, multiple distinct signs, empty inputs, missed signs, negatives, rear and uncertainty handling, precedence, score and crop floors. For every run, code checks both accounting identities, prediction bounds and original-coordinate transform, and equality of frozen/live inputs before and after. Re-running evaluation produced byte-identical CSVs from unchanged predictions. Git ignores frozen files, raw data, predictions, full overlays, image-containing figure outputs, model weights and both environments; only lightweight tables and source/documentation are intended for version control.
