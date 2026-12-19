# WP1.2.3 Part B1 – Traffic-sign detector feasibility

## Outcome

**MTSD YOLOv4 ran on all ten prepared OSV-5M images on the RTX 3060.** The isolated PyTorch 2.3.0/CUDA 12.1 environment resolved the loader incompatibility. No fallback, additional model or dataset download, or training was needed.

The Git-ignored [predictions](../data/processed/osv5m/traffic_sign_detector_smoke_test/mtsd/predictions.json) include original-coordinate `xyxy` boxes, class IDs and labels, confidence, original-pixel box dimensions and per-image timing. See the [native-resolution overlays](../data/processed/osv5m/traffic_sign_detector_smoke_test/mtsd/annotated/) and [prediction contact sheet](../data/processed/osv5m/traffic_sign_detector_smoke_test/mtsd/contact_sheet.jpg). The original JPEGs remain unchanged.

| Image ID | Country | Predicted boxes | GPU forward (s) |
|---|---|---:|---:|
| 914759479345402 | JP | 15 | 0.590 |
| 251767643396409 | AM | 0 | 9.845 |
| 378358676831964 | FI | 0 | 0.052 |
| 1291608787907758 | RS | 1 | 0.051 |
| 259149815957124 | AT | 12 | 0.052 |
| 501268854620398 | AD | 0 | 0.052 |
| 1383158745402804 | AE | 0 | 0.051 |
| 856583158404061 | AF | 0 | 0.051 |
| 174709311214854 | AG | 0 | 0.051 |
| 293298002427698 | AL | 0 | 0.051 |

This run returned **28 boxes across three images** at the upstream 0.01 confidence cutoff (score range 0.014–0.960). Multi-label output can assign several labels to the same physical region; seven empty outputs do not establish that the images are sign-free. There is no independent ground truth and no accuracy, precision, recall or sign-frequency estimate.

Model load took 0.510 s. Synchronized forward passes took 10.845 s total (median 0.051 s); the 9.845 s second call is included, and its cause was not measured. Preprocessing, forward and box/overlay preparation took 12.284 s total, excluding original JPEG decoding and output writes. Peak PyTorch CUDA allocation was 630,940,160 bytes (602 MiB); peak allocator reservation was 778,043,392 bytes (742 MiB), not whole-device usage. The checkpoint ran in float32, batch size one. PyTorch emitted a non-fatal meshgrid indexing warning.

All overlays matched their source dimensions. Every saved box was positive-area, in bounds, and drawn at its recorded top-left pixel; recorded widths/heights equal the coordinate differences. The contact sheet was visually checked: overlays are positioned on their corresponding scene regions, including roadside objects in the Japanese and Austrian images. This checks coordinate alignment, not whether each detection is correct. All ten source images fit inside the input canvas without resizing, so these results exercise the padding-only coordinate path, not downscaling or tiling.

**Next step:** before using these predictions to select or mask data, apply the independently annotated validation protocol in [Part A](wp1_2_3_detector_investigation.md). In particular, inspect the effect of inherited merge-NMS redundancy filtering, low-confidence multi-label duplicates, small-sign recall and geographic variation.

## Initial attempt (historical)

**Blocked: no detector inference was completed.** The MTSD-trained checkpoint was obtained, but its documented `torch.jit.load` call failed in the existing environment. The selected fallback, YOLO-World, requires an unavailable CLIP text encoder and its installed integration attempts automatic dependency installation. No protections were disabled and no dependencies installed or modified. Consequently no bounding boxes, annotated images, prediction contact sheet, inference timings, GPU memory figures, precision or recall exist. The script is a reproducible **input-preparation and preflight script**, not a working inference implementation.

## Candidate 1: SegTrackDetect MTSD YOLOv4

The [source repository](https://github.com/deepdrivepl/SegTrackDetect) lists MTSD YOLOv4 as a TorchScript detector with a 960×960 input. Its [v0.1 release](https://github.com/deepdrivepl/SegTrackDetect/releases/tag/v0.1) lists `yolov4_MTSD.pt` at **263,533,011 bytes**; the release URL returned HTTP 200 on a metadata request and the entire checkpoint was downloaded from that project release. Local size matches the listed size. Local SHA-256 is `88da256b623a2859e8b7ce7d44f3a87cf764e3fd666235bcdc3891394d59425b`; no independently published SHA-256 was established, so this is a local fingerprint, not independent integrity authentication. The model file is under Git-ignored `models/detector_pilot/`. Total model-body downloads in this investigation: **263,533,011 bytes**, below 1 GB.

The project [detector loader](https://github.com/deepdrivepl/SegTrackDetect/blob/main/detector/detector.py) calls `torch.jit.load(weights)` and moves the result to the device; it describes BCHW input and postprocessed `[x1,y1,x2,y2,confidence,class]` results. The [model configuration](https://github.com/deepdrivepl/SegTrackDetect/blob/main/detector/configs/yolo.py) specifies identity model preprocessing, 960×960 input, confidence threshold 0.01, IoU threshold 0.45, multi-label and merge enabled. The configuration contains **314 class strings**, grouped by prefixes `regulatory`, `warning`, `information`, `complementary`, and `other-sign`; the exact list is in the linked configuration. Image resizing, padding, pixel scaling and coordinate restoration depend on the surrounding pipeline and were not independently validated. These are source-code descriptions, not observed model output.

The repository declares MIT for its code. The checkpoint's independent license and any third-party components were not established; the [MTSD paper](https://arxiv.org/abs/1909.04422) describes the dataset as freely available for academic research, not a blanket grant for all uses. Check current dataset, model and dependency terms before broader use. MTSD and OSV-5M are both Mapillary-derived, so training-image/sequence overlap is possible but unverified. The project's [Dockerfile](https://github.com/deepdrivepl/SegTrackDetect/blob/main/Dockerfile) specifies PyTorch 2.3.0 with CUDA 12.1 and several additional packages; that container was not installed or run.

Observed environment: Python 3.12, `torch 2.16.0+cu132`, CUDA available and NVIDIA GeForce RTX 3060 detected. A direct attempt to call the project's documented loader failed immediately with `AttributeError: module 'torch.jit' has no attribute 'load'`; no checkpoint deserialization or inference occurred. The installed internal serialization module contains a function named `load`, but its own documentation says it is not intended for direct import. It was not invoked as a substitute for the missing public API. The failure establishes a compatibility blocker, not that the checkpoint is defective or that CUDA inference would otherwise work. TorchScript models can contain executable behavior; successful deserialization would still require an appropriate trust decision. First-candidate investigation stayed within the 15-minute limit.

## Fallback: Ultralytics YOLO-World

[Official documentation](https://docs.ultralytics.com/models/yolo-world/) describes open-vocabulary detection using user-supplied text classes, and the [official Ultralytics assets release](https://github.com/ultralytics/assets/releases/tag/v8.3.0) lists `yolov8s-worldv2.pt` at **25,923,032 bytes**. This verifies release metadata, not a downloaded checkpoint. Ultralytics describes its licensing options in its [license documentation](https://www.ultralytics.com/license); evaluate AGPL-3.0 obligations and any other applicable model/data rights for the intended use.

The existing environment has Ultralytics 8.4.249, but module discovery found **no `clip`, `open_clip`, or `transformers` package**. Inspection of the installed Ultralytics text-model implementation shows it imports `clip` and, on failure, invokes a requirement installer for the Ultralytics CLIP repository. That path was not invoked because environment changes are prohibited. No fallback checkpoint, text encoder or other model was downloaded; no text prompts or images were passed through YOLO-World. The official prompt-based interface suggests testing terms such as `traffic sign`, `road sign` and `speed limit sign` in a future controlled setup, but their box coverage and false-positive rates are unknown. This is a dependency preflight blocker, not a negative detection result.

## Inputs and outputs

The script selects the five requested IDs, then the first five distinct IDs in the existing image-quality sample's file order. It reads only those ten ZIP members, saves their original JPEG bytes, and verifies that Pillow decodes them. The requested IDs correspond to JP, AM, FI, RS and AT; the additional images correspond to AD, AE, AF, AG and AL. All ten decoded and retain their original widths and 512-pixel heights. Their IDs, country strings, member paths, resolutions, sizes and SHA-256 values are in the [local preflight manifest](../data/processed/osv5m/traffic_sign_detector_smoke_test/preflight_manifest.json). These are smoke-test inputs, **not ground truth**.

Running the script without `--infer` prepares inputs and reports preflight information only. For the completed run, preparation was not repeated; the saved originals and manifest were reused. The original images and manifest are Git-ignored; the checkpoint is also Git-ignored. No complete archive was extracted.

## Runtime follow-up

### Root cause and environment

The main environment imports both `torch` and `torch.jit` from its own site-packages, not a local module. Installed metadata reports `2.16.0+cu132`, installer `pip`, and no `direct_url.json`; the original index cannot be recovered from that metadata. The JIT initializer matches its installed wheel RECORD digest and the [upstream v2.16.0 initializer](https://github.com/pytorch/pytorch/blob/v2.16.0/torch/jit/__init__.py) after line-ending normalization. That source no longer re-exports the TorchScript `load` API, even though a private implementation remains installed. This is an upstream API compatibility change, not evidence of shadowing or corruption of the module in question. The main environment was left unchanged.

The machine has Windows Python 3.12.10, RTX 3060 (12 GiB), and NVIDIA driver 610.88. The isolated `.venv-detector` uses the official Windows CPython 3.12 CUDA 12.1 wheels for PyTorch 2.3.0 and torchvision 0.18.0, matching the original [SegTrackDetect runtime](https://github.com/deepdrivepl/SegTrackDetect/blob/main/Dockerfile) where applicable. These wheels bundle their CUDA runtime; no system CUDA installation or configuration change is needed. The standalone inference path does not require the full upstream ROI, tracking or evaluation stack.

See [requirements-detector.txt](../requirements-detector.txt) for the installed package versions, including NumPy 1.26.4 and Pillow 10.4.0. `pip check` passed. The large wheel downloads were approximately 2.7 GB combined with other dependency downloads, below the 8 GB cap; this is based on package sizes, not a byte-level network capture.

### Checkpoint and permissions

The reused artifact is the checkpoint published by the SegTrackDetect release author in [v0.1](https://github.com/deepdrivepl/SegTrackDetect/releases/tag/v0.1) (asset 199239175, uploaded by `koseq`). Size and local SHA-256 match the prior download record; GitHub's asset metadata supplies no independent digest. Read-only inspection found a TorchScript archive with model code and pickle metadata, not a data-only tensor file. Loading can execute model behavior; the official project release was used as the provenance basis for this local academic test. The script checks the reviewed file fingerprint and uses only the supported public TorchScript loader; no private loader, unsafe loading flags or protection changes are used. A virtual environment isolates dependencies, not executable code. Project code is MIT; there is no separate weight grant identified in the release. The MTSD paper describes academic research availability. The smoke test is local research only; redistribution or other uses are not established by this review.

### Reproduction

With the earlier ten-image manifest, originals and checkpoint still in place, run from the project root:

```powershell
py -3.12 -m venv .venv-detector
& .venv-detector/Scripts/python.exe -m pip --isolated install -r requirements-detector.txt
$pilot = 'data/processed/osv5m/traffic_sign_detector_smoke_test'
curl.exe -fsS 'https://raw.githubusercontent.com/deepdrivepl/SegTrackDetect/21a6c91aefdf070bf465a49f6b04fc02ae76f88b/detector/configs/yolo.py' -o "$pilot/upstream_yolo_config.py.txt"
& .venv-detector/Scripts/python.exe src/data_preparation/test_traffic_sign_detector.py --infer
```

The class map is read with Python's AST literal parser, not executed. The standalone script uses one full-image window, not ROI selection, video tracking or cross-window suppression. It converts JPEGs to RGB in [0,1], scales down only if necessary, preserves aspect ratio, and pads right/bottom to 960×960 with 0.56. It applies the upstream confidence and class-aware merge-NMS settings, restores coordinates using actual rounded resize dimensions, clips to source bounds, and excludes degenerate boxes. Predictions remain unvalidated hypotheses; the 0.01 confidence cutoff is inherited from upstream, not tuned for this task.
