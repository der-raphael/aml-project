# WP1.2.3 B2 — Preliminary country selection

## 1. Objective

Identify countries where OSV-5M could support a contributor-disjoint comparison of geographic classification with and without traffic-sign information. Screen on **complete training metadata** and use archive 00 only to identify convenient options for detector validation. This is not a final experimental country list.

## 2. Data sources and methodology

- The [WP1.2.2 country summary](../reports/tables/wp1_2_2/country_summary.csv) supplies training and archive counts for images, unique contributor IDs and unique sequence IDs, plus largest and top-five contributor shares. The [EDA report](wp1_2_2_dataset_eda.md) documents how those were computed.
- The [country–contributor group sizes](../data/processed/osv5m/country_contributor_group_sizes.csv) supply one row per country and nonmissing contributor ID. Subtract the sum of these group sizes from each country's training image total to obtain its missing-ID count. Use the same groups to check the published contributor counts and shares and to measure overlap. The original training CSV was not reread.
- The [archive 00 metadata join](../data/processed/osv5m/archive_00_metadata.csv) supplies one row per matched local image. Count missing contributor IDs directly and independently check the archive counts and shares against the EDA summary. The checks reconcile to 4,894,684 training images across 222 country codes, 50,000 archive images across 190 codes, and respectively 119 and 3 missing contributor IDs ([EDA missingness totals](../reports/tables/wp1_2_2/missing_values.csv)).

Use the EDA missing-value rule: after trimming and ignoring case for the missingness check only, empty, `nan`, `null` and `none` are missing. Otherwise keep IDs verbatim, including `.0`. Distinct counts exclude missing IDs. All images in a country are in the denominator of its concentration and missing-ID shares; concentration numerators use only known IDs. For countries with no local images, archive counts are zero and archive shares are blank because there is no denominator. The CSV stores shares as fractions in [0, 1]; percentages below are rounded for display only.

## 3. Preliminary screening

The four criteria are inclusive, applied to the complete training metadata, and are **working heuristics, not scientific standards or final requirements**.

| Criterion | Why use it? | Pass | Fail |
|---|---|---:|---:|
| At least 10,000 images | Provides a starting pool before sign and quality filtering. | 58 | 164 |
| At least 100 unique contributor IDs | Favors more independent allocation choices than image count alone. | 49 | 173 |
| Largest contributor share at most 15% | Reduces the chance that one indivisible group dominates a class in one split. | 22 | 200 |
| Top-five contributor share at most 40% | Flags dependence on a handful of groups even if no single group exceeds 15%. | 15 | 207 |
| All four | Defines the preliminary shortlist. | 10 | 212 |

The criteria were evaluated on integer counts or exact count ratios before rounding. The [all-country CSV](../reports/tables/wp1_2_3/country_candidates.csv) gives each result, side-by-side training and archive statistics with explicit prefixes, and the shortlist/reserve status for all 222 codes. The 1,000-image archive flag describes convenience only.

## 4. Country-level comparison — complete training dataset

All ten rows below pass all four screens. “IDs ≥100 images” counts known country-specific contributor groups of that size before filtering; the second number counts groups whose ID is not observed in any of the **other nine shortlisted countries**. This additional diagnostic shows how many larger groups can be moved without coupling another shortlisted class. It is not a cutoff or a proposed allocation.

| Country | Images | Contributor IDs | Sequence IDs | Largest / top five | Missing contributor IDs | IDs ≥100 images (all / shortlist-exclusive) |
|---|---:|---:|---:|---:|---:|---:|
| DE | 272,282 | 2,143 | 97,921 | 4.89% / 18.46% | 54 (0.0198%) | 343 / 185 |
| GB | 137,648 | 563 | 34,544 | 14.48% / 37.66% | 2 (0.0015%) | 113 / 76 |
| IT | 115,084 | 1,258 | 32,243 | 8.14% / 26.56% | 0 | 137 / 75 |
| ES | 96,508 | 657 | 21,339 | 6.78% / 25.90% | 0 | 121 / 76 |
| IN | 50,604 | 1,300 | 14,173 | 10.70% / 37.77% | 3 (0.0059%) | 65 / 59 |
| DK | 46,230 | 350 | 12,560 | 12.96% / 33.05% | 3 (0.0065%) | 51 / 33 |
| TR | 43,877 | 312 | 8,279 | 10.21% / 34.85% | 0 | 68 / 59 |
| AT | 39,249 | 421 | 12,115 | 7.91% / 35.09% | 0 | 59 / 17 |
| CZ | 20,407 | 219 | 4,640 | 9.80% / 31.44% | 0 | 40 / 17 |
| CH | 19,917 | 324 | 6,381 | 6.96% / 26.68% | 0 | 43 / 13 |

## 5. Recommended preliminary candidates

- **Germany (DE), Italy (IT), and Spain (ES)** offer large pools and comparatively low concentration. Their largely similar continental European sign conventions make them useful for testing finer geographic cues rather than a single broad sign-system contrast.
- **United Kingdom (GB)** offers a large pool and a left-driving, English-language contrast with continental Europe. Its largest group is near the 15% cutoff; check how much of that group survives sign filtering.
- **India (IN)** adds the clearest non-European geographic and language/script contrast among the passers, along with left-hand traffic like GB. It has 1,300 IDs, but only 65 groups have 100 or more images; many small groups need not translate to many usable sign examples.
- **Denmark (DK) and Türkiye (TR)** extend the range of northern European and transcontinental settings. DK broadens the European comparison; TR can test for local differences within broadly comparable sign conventions. Neither requires claiming that sign systems are wholly distinct.
- **Austria (AT), Czechia (CZ), and Switzerland (CH)** add closely related European cases, where shared sign conventions and, in some areas, languages make fine-grained comparisons interesting. Their smaller pools and higher cross-country coupling warrant particular attention; e.g., only 13 of CH's 43 groups with at least 100 images are shortlist-exclusive.

The shortlist is Europe-heavy and is not intended to represent global geography or the world's sign systems. Sign and driving-system comparisons here are **reasons to test**, not measurements of what appears in OSV-5M. Sign text, symbols and roadside placement may matter, but so may non-sign cues such as road-side conventions, scenery and capture practices.

**Conditional geographic reserves (not strict passes):** Brazil (BR: 140,599 images, 506 IDs, 11.68% largest, 42.01% top five) and Mexico (MX: 53,468 images, 448 IDs, 14.44% largest, 41.68% top five) fail only the top-five criterion. They would add South and North American comparisons, with different language contexts and potentially different sign conventions. No relaxation is necessary now. If the shortlist becomes too small or an Americas contrast is important, test a **43% top-five ceiling**, holding the other thresholds fixed, and rerun the analysis on the actual sign-filtered groups. A separate count-only sensitivity case is Bangladesh (BD: 8,482 images, 106 IDs, 12.4% largest, 36.4% top five); lowering the image floor to 8,000 is more defensible if measured sign yield supports it than admitting highly dominated classes. These are examples, not a rescreened shortlist.

## 6. Immediate pilot options — archive 00 only

**Start with DE, GB and IT** for local detector validation. Each has over 1,000 matches and at least 166 observed contributor IDs in archive 00, with GB offering a contrast to DE and IT. **ES** is a practical fallback at 963 images; **IN** could add non-European coverage with 505 images across 152 observed IDs if the pilot can accommodate it. Neither fails scientific screening.

| Country | Local images | Local contributor IDs | Local sequence IDs | Local largest / top five |
|---|---:|---:|---:|---:|
| DE | 2,798 | 532 | 2,723 | 4.93% / 18.83% |
| GB | 1,348 | 166 | 1,283 | 14.69% / 38.58% |
| IT | 1,185 | 244 | 1,123 | 9.20% / 29.28% |
| ES | 963 | 181 | 915 | 7.48% / 26.48% |
| IN | 505 | 152 | 478 | 8.91% / 38.42% |
| TR | 493 | 94 | 457 | 10.14% / 32.45% |
| DK | 428 | 70 | 410 | 14.95% / 35.75% |
| AT | 393 | 111 | 372 | 8.40% / 38.93% |
| CH | 202 | 78 | 189 | 7.92% / 27.23% |
| CZ | 179 | 57 | 169 | 11.17% / 37.99% |

DE accounts for all three missing IDs in archive 00 (0.1072% of DE's local images). Descriptively, 168 of the 190 locally represented codes exceed 15% for their largest group, and 177 exceed 40% for their top five; very small local samples can be concentrated by construction. None of the ten shortlisted countries exceeds either ceiling locally, but the distributions shift: CZ's top five rise from 31.44% in training to 37.99% locally. High local availability does not imply scientific suitability: archive 00 has 12,566 US images with local concentration of 23.19% / 44.85%, while the US fails both concentration screens in the full metadata as well. Archive 00 is neither assumed random nor representative.

## 7. Cross-country contributor overlap

Across the ten shortlisted countries, **606 of 6,543 distinct known contributor IDs** appear in at least two of the ten, accounting for **412,877 of 841,806 images (49.0%)**. In the corresponding archive subset, **146 of 1,478 distinct known IDs** are observed in at least two shortlisted countries locally, accounting for **2,493 of 8,494 images (29.4%)**. These local overlap counts are computed from archive observations alone; a contributor observed in only one country locally may still be shared in the full training metadata.

| Country | IDs shared with another shortlisted country (training) | Training images from those IDs |
|---|---:|---:|
| AT | 227 | 31,473 |
| CH | 150 | 15,541 |
| CZ | 102 | 13,456 |
| DE | 431 | 175,701 |
| DK | 85 | 23,269 |
| ES | 185 | 38,204 |
| GB | 108 | 38,033 |
| IN | 28 | 3,233 |
| IT | 245 | 65,405 |
| TR | 49 | 8,562 |

Illustrative high-volume shared IDs (all of their shortlisted country counts shown): `103606985215406.0` appears in DE (13,327), AT (133), IT (85) and DK (1); `108954524668583.0` appears in DE (11,564), CZ (751), AT (354), CH (104) and ES (2); `100185728893555.0` appears in IT (9,365) and ES (23). The largest pairwise overlaps by ID count are DE–AT (164), DE–IT (151) and DE–ES (123). Pairwise counts are not additive because an ID can occur in more than two countries.

To enumerate **all** shared IDs and their per-country counts (not just the examples), run from the project root using the existing local EDA table:

```powershell
$shortlist = (Import-Csv reports/tables/wp1_2_3/country_candidates.csv |
    Where-Object preliminary_candidate_status -eq 'shortlisted').country
Import-Csv data/processed/osv5m/country_contributor_group_sizes.csv |
    Where-Object { $_.country -in $shortlist } |
    Group-Object -Property creator_id |
    Where-Object Count -gt 1 |
    ForEach-Object { $_.Group } |
    Sort-Object creator_id, country
```

Assign each contributor ID to **one** partition globally, not independently by country, and balance country yields jointly using per-contributor vectors of retained images. For example, assigning the 13,327-image DE group above to training would also assign its AT, IT and DK rows to training if retained. Large shared groups make simultaneous country balance harder even when each country individually passes. Recheck sequence overlap and link groups if the same sequence spans IDs; assess geographic and near-duplicate leakage separately. Missing-ID rows cannot be certified contributor-disjoint; exclude them from the primary comparison unless reliably resolved. No split was created or shown feasible here.

## 8. Additional acquisition, if needed

All ten countries have some local coverage. CZ (179) and CH (202) have the smallest local pools, followed by AT (393), DK (428), TR (493) and IN (505), so expanding these classes beyond a small pilot may require other archives. The larger DE, GB, IT and ES pools could also need expansion if usable signs are rare or come from too few groups. Archive 00 is one of 98 training archives; the full metadata demonstrates that more records exist, but this analysis did not establish which archives contain them, whether their images are suitable, or how many archives would be needed. After measuring usable-sign yield and contributor coverage, map target images or contributor groups to archive membership before deciding whether targeted acquisition is worthwhile. No additional archive was downloaded.

## 9. Assumptions and limitations

- Country, contributor and sequence values are released metadata strings, not verified locations, real-world identities or guarantees of independent capture. Repeated cameras, vehicles, routes and overlays can still create shortcuts across different IDs.
- Image counts are metadata records or matched ZIP members, not confirmed traffic-sign images. No signs were annotated, no detector was run, and there is no estimate of true sign frequency, crop size, or retained group balance. Full training metadata was not reprocessed and the existing archive was not decoded again.
- The analysis does not establish balanced splits, usable sign quotas, within-country coverage, or the absence of pretraining/test overlap. No experimental country selection is final.

## 10. Recommended next step

Define manual annotation rules, then sample an independent set from diverse contributors and sequences before viewing predictions. Use DE, GB and IT as convenient starting points within the planned 100–200-image pilot; include verified negatives and native-pixel boxes. Measure detector quality and usable-sign yield by country and sign size, document a minimum usable native crop size before classification experiments, and rerun the country and overlap analysis on retained images. Only then assess balanced global splits and additional acquisition. Evaluate masking at both training and test time so masks do not introduce shortcuts of their own.
