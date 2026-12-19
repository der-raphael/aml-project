# WP1.2.2 – Local OSV-5M subset acquisition

## Result

On 2026-12-19, the two requested files were downloaded and validated from the official [OSV-5M Hugging Face repository](https://huggingface.co/datasets/osv5m/osv5m) at revision `cff33609b56b54d8743b7ee7a416eb8433e9a681`. No other archives were downloaded and no complete archive was extracted. The [local machine-readable manifest](../data/raw/osv5m/local_acquisition_manifest.json) records the measurements; the downloaded data and manifest are Git-ignored.

## Preflight and method

- The project drive had **209,496,518,656 bytes free** immediately before the scripted acquisition. Neither requested file was present. Existing local files were the accepted metadata sample, its summary, and the previous image-access pilot outputs.
- `git check-ignore -v` confirmed that `.gitignore`'s `data/raw/**` rule excludes both destination files.
- The script read the pinned [root listing](https://huggingface.co/api/datasets/osv5m/osv5m/tree/cff33609b56b54d8743b7ee7a416eb8433e9a681?recursive=false) and [training archive listing](https://huggingface.co/api/datasets/osv5m/osv5m/tree/cff33609b56b54d8743b7ee7a416eb8433e9a681/images/train?recursive=false), including their LFS SHA-256 object IDs and sizes. It required at least **20,874,154,692 bytes** free: twice the two reported file sizes plus a 10 GB allowance for later extraction. The observed archive member expansion is approximately 2.51 GB, comfortably within that allowance; filesystem overhead is additional.
- The existing `curl` executable followed HTTPS redirects, reported progress, retried transient failures and used `--continue-at -` with `.part` files for resumption. A file was moved to its final path only after size and SHA-256 matched the repository's LFS metadata. Existing final files are checked and reused rather than overwritten; mismatches stop the script. Resume capability was configured but was not exercised by an interruption in this run.
- Reproduce from the project root using the existing environment: `.venv/Scripts/python.exe src/data_preparation/download_osv5m_subset.py`. A later run contacts the pinned listings, checks available space and hashes existing files before reuse. Network availability and repository access may change. No dependencies were installed.

## File integrity and timing

| File under `data/raw/osv5m/` | Repository and actual size | Published LFS and local SHA-256 | Download time |
|---|---:|---|---:|
| `train.csv` | 2,915,296,639 bytes | `e227f37faf2102d97d10a60b0c78658e896e783b53081d0ca08eb73acdd10206` | 249.360 s |
| `images/train/00.zip` | 2,521,780,707 bytes | `d5e323b36ff953705942681ff0edeb47820158ab2d58e34218332624a4def254` | 212.281 s |

Both sizes and SHA-256 hashes match the pinned repository listings. The download times total **461.641 seconds**; complete execution, including hashing, ZIP checks, image decoding and CSV parsing, took **507.625 seconds**. Times reflect this run, not a throughput guarantee. No download errors were reported.

The drive had **202,899,648,512 bytes free** after validation, a net decrease of **6,596,870,144 bytes**. The requested files themselves total **5,437,077,346 bytes**; the difference is a whole-drive free-space change, not a measurement attributable solely to this task, and can include other activity or filesystem allocation. Temporary `.part` files were renamed into place after verification, not retained as duplicate full files.

## CSV and archive validation

- The complete CSV parsed with Python's standard `csv.DictReader` in strict mode, preserving all field values, including IDs, as strings. It contained **4,894,684 data records** in this run; no rows with missing or extra fields were encountered. This count is one fewer than the 4,894,685 train images reported in the previously reviewed paper; the reason for the discrepancy was not investigated and should not be inferred.
- The ZIP contains **50,001 entries**: a `00/` directory and **50,000 JPEG image members**, with 50,000 distinct filename stems. Example paths include `00/181393113831089.jpg` and `00/346368943791346.jpg`. ZIP CRC validation passed for all entries.
- The archive file occupies **2,521,780,707 bytes**. The sum of compressed member sizes is **2,513,155,713 bytes**, and the sum of uncompressed member sizes is **2,513,155,713 bytes**; the difference from the archive file size is ZIP structure overhead. These are byte sums, not the disk space that extraction would necessarily consume.
- A streaming comparison against all CSV records found **50,000 of 50,000 unique image filename stems** as CSV `id` strings; **0** were unmatched. This establishes string membership, not geographic correctness, per-record uniqueness in the CSV, or verified image content identity beyond the filename join.
- Pillow fully decoded five evenly spaced ZIP image members directly without extraction. Their dimensions were **682×512**, **682×512**, **682×512**, **683×512**, and **910×512** pixels; all five filename stems matched CSV IDs. These five samples do not establish that all images decode or are suitable for traffic-sign analysis. The CRC scan checks compressed data integrity, not image semantics or visual quality.

## Limitations

No Mapillary API calls, detection, training, experimental dataset construction or full extraction were performed. The source paper and dataset card state different CC BY-SA versions; applicable image licensing and creator attribution remain to be resolved before broader use. Image and metadata matching does not resolve contributor-disjointness, geographic correctness, masking effects or minimum usable sign-crop size.
