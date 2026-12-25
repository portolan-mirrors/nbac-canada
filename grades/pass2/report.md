# NBAC Canada catalog grade: A+

Rashid found no errors or warnings, I found no invented claims, and every documented query ran. Five of the eight areas got an A, which lifted the lowest area grade (B) to A. All the A and A+ requirements are met, so the grade is A+. The registry requirement is waived because this is a submission review.

| Area | Grade | Main reason |
|---|---|---|
| Machine contract | A | rashid clean (2 info notes, PTL-PRO-002); every column described and every code decoded |
| Honesty and drift | A | About 45 claims checked, all supported; counts and dates are generated; 6 claim-checks hold |
| Documentation | B | Thorough collection docs; root guide mentions a glob query it never shows (F3); one MRB example finds no burn (F4) |
| Access | A | 26 of 26 blocks ran against published URLs; S3 glob, bbox-pruned spatial query and COG window reads |
| Visuals | A | Both thumbnails pass the visual gate; 3 data-driven polygon styles; legend checks clean |
| Organization | A | Two single-dataset collections; decade subcatalogs; clean IDs |
| Maintenance | B | Items have no `updated` (F1) |
| Concision | B | Quirks, the licence block and the SEV_* weighting text repeat (F2) |

## Unmet A and A+ requirements

None. `registry` is waived for this submission (`facts.registry.submission`).

## Findings

All four are minor.

- **F1 (maintenance, missing):** none of the 57 item JSONs has `properties.updated`. Fix: write `updated` on every item in `tools/make_catalog.py`.
- **F2 (concision, duplicated):** the same text appears in several places:
  - The root AGENTS.md quirks repeat the collection quirks.
  - Four SEV_* column rows repeat NRCan's cross-border weighting sentences.
  - The licence and citation block is copied into all three READMEs.

  Fix: state each of these once and link to it from the other places.
- **F3 (documentation, missing):** the root AGENTS.md says "read the hive glob from S3", but its example queries only `items.parquet`. Fix: add the s3:// glob example.
- **F4 (documentation, weak):** the point-sampling example in most-recent-burn/AGENTS.md prints "no mapped fire" for both towns. Fix: sample a point inside a mapped perimeter.

## Not checked

- **CWFIS catalogue pages and two DOIs:** they returned 403 (`facts.links.refused`). I checked the claims against NRCan's PDF metadata exports instead.
- **Tile draw order:** I did not inspect it. The build code supports the claim.

Evidence: [report.json](report.json); `facts.json` is the grader's local fact file and is not committed.
