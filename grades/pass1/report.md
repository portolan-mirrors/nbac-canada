# NBAC Canada catalog grade: B

The data, metadata and claims are solid (rashid clean, all 20 examples and 5 claim checks pass, no invented claims). The grade is B because four areas have minor defects and the CI requirement is not met: the scheduled docs check never runs the Python examples.

| Area | Grade | Main reason |
|---|---|---|
| Machine contract | A | rashid 0 errors and 0 warnings; all 25 columns described, codes decoded |
| Honesty and drift | A | every claim checked holds; counts are generated; claim checks are in place |
| Documentation | B | HTTPS glob pattern in 6 subcatalogs fails; DuckDB versions conflict; GB code ambiguity not flagged; wrong record linked in the MRB citation |
| Access | A | all examples run on published URLs; S3 hive glob and bbox-pruned spatial query |
| Visuals | B | good thumbnails and 3 data-driven styles, but most-recent-burn has no style |
| Organization | A | one dataset per collection; decade subcatalogs |
| Maintenance | B | two cited GitHub tool links 404 (repo not pushed); Python examples are outside CI |
| Concision | B | the agent-guide pointer and the citation block are repeated |

## Unmet A and A+ requirements

- A `ci`: `tests/test_queries.py` only runs ```sql blocks and claim checks. The most-recent-burn Python examples are never checked.
- A+ `candid`: no quantified accuracy (and no statement that there is none), and no named biases.
- A+ `experience`: most-recent-burn has no style.

## Findings (all minor) and fixes

See `report.json` for the quotes, the evidence and the pointers into `facts.json`.

1. F1 Broken links to `tools/build_data.py` and `tools/fields.py` (`/links/broken`). Fix: push `main` to GitHub.
2. F2 CI never runs the Python blocks. Fix: extend the docs check to run them.
3. F3 The decade AGENTS.md files give an HTTPS brace glob, which DuckDB rejects. Fix: use the s3:// form.
4. F4 The root AGENTS.md says DuckDB 1.5 needs the setting; the collection guide says 2.0. Fix: state one verified version.
5. F5 NRCan's code `GB` means both Georgian Bay Islands and CFB Goose Bay, and the docs do not flag it. Fix: document disambiguation by ADMIN_NAME.
6. F6 The most-recent-burn citation links the polygon metadata record. Fix: link record 71e65a89.
7. F7 The release list says "1 years". Fix: singularize in the template.
8. F8 most-recent-burn has no default style. Fix: add a raster style.
9. F9 Text is repeated: the agent-guide pointer appears twice per README, and the citation block is copied into three READMEs. Fix: deduplicate.

## Not checked

- doi.org and the CWFIS catalogue pages returned 403 to the link checker. The reference text matches NRCan's metadata PDFs.
- The Hilbert row order was not measured.
