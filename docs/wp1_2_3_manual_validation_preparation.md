# WP1.2.3 B3 — Manual traffic sign detector validation preparation

## 1. Objective

Prepare a small, independent manual-annotation sample for assessing MTSD YOLOv4 localization, false positives, missed signs, duplicates and crop sizes. After the first 45 images were reviewed, the project owner chose to extend the sample to 100 for a more reliable basis for detector evaluation and downstream dataset preparation. **100 is a pragmatic project target, not a scientifically derived minimum sample size.** This remains a feasibility assessment, not a comprehensive benchmark. Preparation is complete; **All 100 images have been manually reviewed and frozen** for the [B4 evaluation](wp1_2_3_detector_evaluation.md). No detector inference or automatic annotation was used during manual review.

## 2. Accepted country screening decision and justification

The four accepted eligibility screens apply to complete training metadata: at least **10,000 images**, at least **100 distinct contributors**, no individual contributor above **15%**, and no combined top-five contributor share above **40%**. These are pragmatic screening heuristics, not scientifically established numerical requirements. The prior targeted literature review supports controlling contributor imbalance and acquisition-related data leakage, but found no universally applicable numerical thresholds for contributor diversity or concentration. No additional literature review or threshold sensitivity analysis was performed here.

The working assumption is that these criteria provide a sufficiently diverse starting dataset. Empirically optimizing them is outside the scope of this 75-hour project. The [existing shortlist](wp1_2_3_country_selection.md) is retained: DE, GB, IT, ES, IN, DK, TR, AT, CZ and CH. Reconsider country selection only if subsequent traffic sign filtering or contributor-disjoint splitting shows insufficient data availability or contributor diversity. Contributor-disjoint splitting remains mandatory for the corresponding evaluation protocol.

## 3. Sampling methodology

The [preparation script](../src/data_preparation/prepare_detector_validation_sample.py) reads the existing archive 00 metadata join, restricting it to DE, GB and IT. It excludes all ten IDs in the smoke-test **input** manifest and excludes missing contributor or sequence IDs (blank, `nan`, `null`, `none` after trimming and case normalization for the missingness check only). Remaining IDs are kept as released.

Using Python 3.12 and one `random.Random(20261220)` instance, the original draw made 15 rounds in fixed DE → GB → IT order. At each draw the script enumerates contributors in string-sorted order, retaining only globally unused contributors with at least one row whose sequence and image ID are both globally unused. It draws one eligible contributor uniformly, then one eligible row uniformly from that contributor's rows sorted by image ID. It reserves the contributor, sequence and image ID globally. The script fails if these constraints cannot be met rather than silently relaxing them.

The extension uses the same algorithm with a fresh `random.Random(20261221)` and the original 45 image, contributor and sequence IDs already reserved globally. It makes 18 rounds in the same DE → GB → IT order, followed by one DE-only draw. The script's `--extend-to-100` option requires the checksummed pre-extension backup and a matching live 45-image dataset. Run it only with the annotator stopped. It stages the 55 new exports and appends their manifest rows in draw order, leaving the original rows in place.

Contributor-aware sampling is **not uniform image-level sampling**: at each draw an image in a smaller eligible contributor group is more likely to be chosen than an image in a larger one. Selection used metadata only, not detector predictions or visual sign presence. Images without signs were not filtered; their count for the full sample will only be known after annotation.

Only the selected ZIP members were read and exported. The [manifest](../data/processed/detector_validation/sample_manifest.csv) records the source member, path relative to the manifest directory, metadata IDs, native dimensions and seed for each image.

## 4. Sample composition

| Country | Original | Added | Total images | Distinct contributors | Distinct sequences |
|---|---:|---:|---:|---:|---:|
| Germany (DE) | 15 | 19 | 34 | 34 | 34 |
| United Kingdom (GB) | 15 | 18 | 33 | 33 | 33 |
| Italy (IT) | 15 | 18 | 33 | 33 | 33 |
| **Total** | **45** | **55** | **100** | **100** | **100** |

These are preliminary validation candidates, not final experimental classes. All images are 512 pixels high, with native widths from 512 to 1,113 pixels.

## 5. Contributor and sequence diversity

Across the complete sample, there are no repeated contributor IDs or sequence IDs, including across country boundaries. There are no missing contributor or sequence IDs. The identifiers do not establish that scenes, devices or real-world contributors are independent.

## 6. Annotation rules

Apply the [manual annotation guidelines](traffic_sign_annotation_guidelines.md). Box eligible visible sign panels in original pixels and separately flag rear faces and uncertain objects. Do not set a minimum crop size in this round. Record reviewed positives, rear-only or uncertain-only reviews, reviewed negatives and drafts distinctly via the review status and box labels.

## 7. Annotation interface usage

From the project root in PowerShell, launch the [local annotator](../src/data_preparation/annotate_detector_validation.py):

```powershell
& .\.venv\Scripts\python.exe src/data_preparation/annotate_detector_validation.py
```

Open [the annotator](http://127.0.0.1:8765/) in a desktop browser. Use one browser tab. Use the zoom slider and scroll the image pane to inspect the full scene. Drag to draw a box, then select it to edit its coordinates, facing or uncertainty. Click **Apply box edits** to accept changed fields or **Delete box** to remove a box. After all boxes are complete, choose the review status and click **Save image** before navigating. For partial work, save as **Unreviewed / draft**. Use **Previous**, **Next**, or the image selector to navigate. Reopening the interface starts on the first unreviewed image and restores saved drafts.

**Save image** updates [annotations.json](../data/processed/detector_validation/annotations.json). **Export saved JSON** downloads a copy of the same saved data. The file is UTF-8 JSON with `schema_version: 1` and an `images` object keyed by manifest image ID. Each entry has a `status` of `unreviewed`, `reviewed_with_signs` (one or more boxes, including possible rear/uncertain-only cases), or `reviewed_no_signs` (no boxes). Each box contains `xyxy: [left, top, right, bottom]` in integer original-pixel edges, `facing: "front" | "rear" | "uncertain"` and a Boolean `uncertain`. The top-left origin is (0, 0), right/bottom are exclusive edges bounded by the image width/height, and crop width and height are the edge differences. Stop the server with Ctrl+C after saving.

## 8. Technical verification results

**100-image extension**

- Verified all 45 original images had been reviewed before making changes: 23 had recorded boxes and 22 were reviewed negatives. Backed up the [original annotations](../data/processed/detector_validation/backups/pre_extension_45/annotations.json) and [original manifest](../data/processed/detector_validation/backups/pre_extension_45/sample_manifest.csv), recorded their [SHA-256 checksums](../data/processed/detector_validation/backups/pre_extension_45/SHA256SUMS.txt) and fingerprinted all 45 [original JPEGs](../data/processed/detector_validation/backups/pre_extension_45/original_images_SHA256SUMS.txt).
- Confirmed every original JSON entry is identical to its backed-up entry, the backed-up CSV is a byte-for-byte prefix of the updated manifest, and all 45 original JPEG hashes and both backup hashes still match.
- Verified 100 unique image IDs, exactly 34 DE / 33 GB / 33 IT, 100 distinct nonmissing contributor IDs and 100 distinct nonmissing sequence IDs, and no overlap with the ten smoke-test IDs. Reproduced the extension selection in manifest order. All 55 additions decode at the logged native dimensions and match their archive member bytes.
- At extension handoff, the unchanged annotator listed all 100 images and opened image 46 (ID `203557261355404`) with **45/100 reviewed**. At that point the remaining 55 entries were unreviewed. All are now complete. Git ignores the images, manifest, annotations, backups and checksums.

**Original 45-image preparation**

- Confirmed 45 unique image IDs, exactly 15 per country, 45 unique nonmissing contributors and sequences, and zero intersections with the ten smoke-test image IDs. Re-running the selection in memory reproduced the manifest order.
- Decoded all 45 exported JPEGs, matched their dimensions to the manifest and checked the bytes against the original ZIP members. No resize or recompression was performed.
- Exercised the browser with synthetic boxes on a temporary dataset copy. Checked exact original-pixel coordinates at fit and a second zoom level; edited coordinates, recorded rear facing and uncertainty, deleted a box, saved a boxed review and a reviewed negative, reloaded and resumed on the first unreviewed image.
- Started a fresh server process and confirmed the saved states and box fields survived restart. Verified that the JSON download matches the saved data and that the server rejects an out-of-bounds box without changing the saved file.
- Confirmed that the interface serves originals and manually entered boxes only. No detector outputs are loaded. The original annotation file was initialized with 45 unreviewed entries and zero boxes.

## 9. Limitations

The sample is small, nearly balanced by design, restricted to one archive and three countries, and not representative of the full dataset or all sign systems. More images do not establish precision for country- or size-specific comparisons; those depend on the numbers of reviewed signs and negatives. The [B4 evaluation](wp1_2_3_detector_evaluation.md) reports observed sign prevalence and candidate crop yield for this sample. Smoke-test image exclusion does not rule out similar scenes or overlap with the detector's training data; overlap has not been verified.

## 10. Next steps

The [B4 evaluation](wp1_2_3_detector_evaluation.md) independently verified 52 boxed reviews, 48 reviewed negatives, and 220 boxes (129 confirmed fronts, 50 confirmed rears and 41 uncertain). It records the frozen checksums, measured detector performance and provisional crop floors; final suitability is deferred to B5.
