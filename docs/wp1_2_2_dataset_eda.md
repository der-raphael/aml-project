# WP1.2.2 Part C – OSV-5M exploratory data analysis

## Scope and reproducibility

This analysis uses only the accepted local `train.csv` and `images/train/00.zip`; no downloads, Mapillary API calls, model inference, training or full archive extraction were performed. Results describe the supplied release, not verified real-world geography or an experimental split. Source and acquisition details are in [the local acquisition report](wp1_2_2_local_dataset_acquisition.md).

Run from the project root using the existing Python 3.12 environment:

```powershell
.venv/Scripts/python.exe src/data_preparation/analyze_osv5m_dataset.py
```

The script streams CSV rows, retains identifiers as strings, and uses an intermediate SQLite database for exact grouping. It writes the archive join and image-quality sample under `data/processed/osv5m/`, then removes the scratch database on successful completion. If interrupted, the scratch database is deliberately left in place and the script stops on the next run instead of silently mixing runs; inspect and remove or move that generated scratch file before rerunning. The final full run took **178.546 seconds**, with an approximately **982,614,016-byte peak RSS**, sampled every 0.5 seconds using `psutil` (a lower bound on instantaneous peak; not a system-wide memory measurement). Contact sheets were subsequently regenerated from the saved sample using the documented seeded selection; this small additional operation is not included in that duration.

Missing means a string that, after trimming and case-insensitive comparison, is empty, `nan`, `null` or `none`. Nonmissing identifiers retain their original characters; no `.0` stripping, numeric conversion, case folding or other identifier normalization is applied. Missing values are excluded from distinct contributor and sequence counts and concentration numerators, while **all country rows**, including any missing-contributor rows, remain in concentration denominators. Country and sequence counts represent source strings, not validated geographic or identity labels. Country and group-size tables and all other machine-readable results are linked below.

## Complete training metadata

| Measure | Observed value |
|---|---:|
| Records / unique nonmissing image IDs | 4,894,684 / 4,894,684 |
| Duplicate image ID values / extra duplicate rows | 0 / 0 |
| Duplicate image IDs with conflicting full rows | 0 |
| Nonmissing country codes | 222 |
| Unique contributor ID strings / sequence strings | 20,393 / 1,391,425 |
| Contributor ID strings appearing in multiple countries | 2,344 |
| Invalid or missing latitude/longitude pairs | 0 |
| Contributor ID strings linked to multiple nonmissing usernames | 0 |
| Usernames linked to multiple nonmissing contributor ID strings | 0 |

Duplicate conflicts compare SHA-256 fingerprints of complete ordered CSV rows; there were no duplicate nonmissing IDs to investigate. Valid coordinates are finite numbers in the standard latitude/longitude ranges; that does **not** establish correct country, placement or capture location. The zero-conflict ID/username counts describe observed nonmissing string mappings only, not verified real persons or stability over time. There were **20,393 distinct nonmissing ID/username pairs**; both fields were missing on 119 records.

All 4,894,565 nonmissing contributor-ID occurrences consist of digits followed by `.0`; the other 119 are missing. No nonmissing occurrence used digits-only or another format. In a separate check of the distinct observed ID strings, none of their digit portions was at least 2^53. This does not establish how the values were generated or rule out upstream conversion, identity errors or other precision issues. The original strings are retained. The [field-by-field missing-value table](../reports/tables/wp1_2_2/missing_values.csv) includes every column. For example, `sub-region` is missing in 1,580,976 records, `region` in 25,526, `road_index` in 112,481, and `city` in 159; `id`, `country`, `sequence`, latitude and longitude have no missing values under this rule.

Group-size distributions are highly uneven. Across nonmissing contributor IDs, the median is **8 images**, the 90th percentile **255**, the 99th percentile **3,717**, and the maximum **337,238**; 4,009 contributor IDs have one image. Across nonmissing sequences, the corresponding values are **2**, **8**, **25** and **168**, with 629,922 single-image sequences. These are group-weighted nearest-rank percentiles, not image-weighted summaries. See the [contributor frequency table](../reports/tables/wp1_2_2/images_per_contributor_frequency.csv) and [sequence frequency table](../reports/tables/wp1_2_2/images_per_sequence_frequency.csv).

## Archive 00 composition

All **50,000** image filename stems matched exactly one metadata row, with no unmatched member, and the archive-specific metadata table contains the original fields and ZIP member paths. Archive 00 covers **190 of the 222** nonmissing training country codes; 32 training codes are absent locally. It is geographically broad at the country-code level, not restricted to the four countries of the earlier CSV-prefix sample. It is nevertheless uneven: the US contributes **12,566 / 50,000 (25.1%)** of archive images. Coverage within countries, cities and capture conditions is not established by country counts. The archive is approximately **1.02%** of training records; its agreement with some full-data proportions is not evidence that archive assignment is random or representative.

The archive has 3 missing contributor IDs/usernames, 16,169 missing `sub-region` values, 242 missing `region` values and 1,175 missing `road_index` values. [Missing values](../reports/tables/wp1_2_2/missing_values.csv) lists every field, including zeros. The [country summary](../reports/tables/wp1_2_2/country_summary.csv) provides full and archive image counts, distinct contributor and sequence counts, largest contributor group sizes and concentration shares for every country. The [archive metadata table](../data/processed/osv5m/archive_00_metadata.csv) and [country-contributor group sizes](../data/processed/osv5m/country_contributor_group_sizes.csv) are local and Git-ignored.

## Image-quality sample and contact sheets

With seed **12022**, the script cycles once at a time through alphabetically sorted archive country codes, selecting one available image per country per pass until 200 are chosen. Within each country, contributor IDs and their rows are seeded-shuffled; the available contributor with the fewest previously sampled images **globally** is selected, with shuffled order breaking ties. Missing contributors form a single unknown group. This deliberately balances country codes and limits contributor repetition, but cannot eliminate it when a country has few choices. It is **not a representative random sample of all images**.

The sample has **200 images from 190 countries**, with one image in 180 countries and two in ten. It contains 191 contributor ID strings; the most-represented string appears seven times. Pillow decoded **200/200** members directly from the ZIP. Widths range from **567 to 1,113 pixels**, all heights are **512 pixels**, and member file sizes range from **19,350 to 132,955 bytes**. The most frequent resolutions are 682×512 (110 images) and 910×512 (69). The [image-quality table](../data/processed/osv5m/image_quality_sample.csv) records each ID, country, contributor, sequence, member path, decode outcome, width, height, aspect ratio, file size and any failure reason. File sizes are uncompressed ZIP-member bytes, not necessarily comparable to original upstream image sizes.

A separate seeded random selection (seed **12023**) chooses 60 of the 200 sampled rows for three 20-image contact sheets. The [first](../reports/figures/wp1_2_2/contact_sheet_1.jpg), [second](../reports/figures/wp1_2_2/contact_sheet_2.jpg) and [third](../reports/figures/wp1_2_2/contact_sheet_3.jpg) sheets are local and Git-ignored because they contain source-image thumbnails. They are for manual inspection; their small thumbnail size can obscure signs. Successful decoding alone does not establish sharpness, scene suitability, usable sign size or sign presence. **Traffic-sign frequency was not measured or inferred.**

## Candidate considerations and leakage

These are examples for further feasibility investigation, **not final country selections**:

| Country | Training images | Contributor IDs | Sequences | Largest / top five contributor shares | Archive images / contributors / sequences |
|---|---:|---:|---:|---:|---:|
| DE | 272,282 | 2,143 | 97,921 | 4.9% / 18.5% | 2,798 / 532 / 2,723 |
| IT | 115,084 | 1,258 | 32,243 | 8.1% / 26.6% | 1,185 / 244 / 1,123 |
| IN | 50,604 | 1,300 | 14,173 | 10.7% / 37.8% | 505 / 152 / 478 |
| US | 1,218,664 | 2,499 | 378,970 | 23.1% / 43.9% | 12,566 / 833 / 12,108 |
| PK | 64,025 | 42 | 8,797 | 95.4% / 99.4% | 657 / 9 / 610 |

DE, IT and IN offer substantial counts and more diverse contributor strings than some comparably sized countries; DE has the lowest top-five share of these examples. The US has much more data but a large contributor group. In PK, one contributor supplies **61,094 of 64,025** images, leaving only 2,931 outside that group; assigning every image to contributor-disjoint partitions forces this contributor's partition to contain at least 95.4% of PK images, so a conventional balanced within-country split would require exclusions or a different design. This arithmetic does not validate contributor identity or demonstrate a workable split for any country.

For all candidates, inspect the actual country-specific contributor group sizes, geographic coverage and sequence overlap before allocating groups. Since **2,344 contributor IDs occur in multiple countries**, a split made independently within each country can leak the same acquisition source across partitions; grouping must be assessed globally. Sequence separation alone does not guarantee contributor separation. Repeated vehicles, cameras, overlays, lighting or capture practices may support acquisition-related shortcuts instead of geographic generalization. Contributor IDs and usernames are imperfect proxies, so even string-disjoint partitions cannot prove independence. Country counts say nothing about usable sign availability.

Before experiments, separately establish a defensible minimum sign-crop size and assess masking in both training and testing, including whether mask shapes, locations or other artifacts themselves identify country or capture source. No claim about traffic-sign frequency, detector quality or contributor-disjoint experimental feasibility follows from this EDA.

## Visualizations and outputs

- [Top 20 countries by images](../reports/figures/wp1_2_2/top20_countries_images.png) and [by contributors](../reports/figures/wp1_2_2/top20_countries_contributors.png).
- [Contributor concentration in the 20 largest countries](../reports/figures/wp1_2_2/contributor_concentration.png).
- [Images per contributor](../reports/figures/wp1_2_2/images_per_contributor.png) and [per sequence](../reports/figures/wp1_2_2/images_per_sequence.png), both with logarithmic axes.
- [Archive country distribution](../reports/figures/wp1_2_2/archive_00_countries.png): top 20 codes plus an aggregated remainder; the table gives all codes.
- [Sample resolution distribution](../reports/figures/wp1_2_2/sample_resolution.png).
- [Machine-readable summary](../reports/tables/wp1_2_2/summary.json), country and missingness tables, group-size frequency tables, and local generated metadata tables linked above.
