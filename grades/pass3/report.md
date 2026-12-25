# NBAC Canada catalog grade: A+ (pass 3, after nbac-canada#1)

Rashid found no errors or warnings, no claim is invented, and seven of the eight areas are A, which lifts the lowest area (concision, B) to A. Every A and A+ requirement is met, so the grade stays A+ (pass 2 was A+). Registry membership is waived for a submission review.

| Area | Grade | Main reason |
|---|---|---|
| Machine contract | A | rashid 0 errors, 0 warnings (2 info, PTL-PRO-002); most-recent-burn is a single-file collection (PORTO-CORE-017/072) |
| Honesty and drift | A | 48 claims checked, all supported; 6 claim-checks hold; counts and dates generated |
| Documentation | A | The MRB docs describe one 30 m COG and why the 250 m version is not mirrored; pass-2 F3 and F4 are fixed |
| Access | A | 26 of 27 blocks ran against published URLs, including the new COG path; the 27th is a runner flake (see below) |
| Visuals | A | Both thumbnails viewed and pass the gate; the MRB overview is rebuilt from the 30 m raster and legible |
| Organization | A | Two collections, one dataset each; decade subcatalogs |
| Maintenance | A | All 55 items carry `updated`; via, contact and nav links at every level |
| Concision | B | The licence and citation block is still repeated in three READMEs (F1) |

## Unmet A and A+ requirements

None. `registry` is waived (`facts.registry.submission`).

## Findings

- **F1 (concision, minor, duplicated):** carried over from pass 2. The licence and citation block appears in all three READMEs, and the root quirks repeat the collection quirks. Fix: state each once and link to it.

## Not checked

- **CWFIS catalogue pages and DOIs:** they returned 403 (`facts.links.refused`). The claims were checked against NRCan's PDF exports instead.
- **Root AGENTS.md line 27 (DuckDB, 2023 polygons):** `facts.queries[0]` says "query runner returned no result". The block is unchanged since pass 2, where it passed, and passed in an earlier collection run today. Run by hand, it returns `2023_346 QC 969354`, so this is a runner flake and does not count against the catalog.

Evidence: [report.json](report.json); `facts.json` is the grader's local fact file and is not committed.
