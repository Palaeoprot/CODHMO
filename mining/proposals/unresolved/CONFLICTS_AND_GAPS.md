# Unresolved Conflicts & Competing Definitions (WP6/WP7 Adjudicated)
**Date & Time:** 2026-11-27 17:10:00 (+01:00)

Terms with multiple `definition`-context hits in `extraction/candidate_definitions.tsv` were audited and adjudicated below.

| Candidate ID | Preferred Label | Explicit Definitions | Proposed CURIE | Disposition | Adjudication (WP7) |
|---|---|---|---|---|---|
| CAND-0002 | LC-MS/MS | 2 | `MS:1000294` | `exact_reuse` | **Resolved — no conflict.** Both quotes (`DOC-0079`, `DOC-0192`) are study/methods mentions of tandem MS; retain `MS:1000294`. |
| CAND-0013 | centroid spectrum | 2 | `MS:1000127` | `exact_reuse` | **Resolved — no conflict.** Both quotes (`DOC-0165`, `DOC-0192`) refer to centroided MS spectra; retain `MS:1000127` (`ZoomzPeak` `is_centroided`). |
| CAND-0014 | collagen | 2 | `crm:E57_Material` | `skos_type` | **Resolved — no conflict.** Model material type as `skos:Concept` (`crm:E57_Material`) and native vs. denatured state via `codhmo:MaterialStateScheme` (D6). |
| CAND-0016 | deamidation | 3 | `UNIMOD:7` | `split_required` | **Genuine metric conflict (`DOC-0413` L30).** Chemical PTM (`UNIMOD:7`) is distinct from derived `deamid_ratio` / fraction formulas (which can exceed `1.0` depending on definition). Keep `UNIMOD:7` for the PTM; model derived deamidation metrics under `DerivedQualityMetricScheme` (D33) with explicit formula provenance. |
| CAND-0018 | enamel | 2 | `UBERON:0001090` | `exact_reuse` | **Resolved — no conflict.** Both quotes (`DOC-0192`, `DOC-0315`) refer to dental enamel tissue; retain `UBERON:0001090`. |
| CAND-0019 | false discovery rate | 2 | `MS:1002350` | `exact_reuse` | **Resolved — scope note.** Retain `MS:1002350` (FDR) and `MS:1002354` (PSM-level q-value); require `DatabaseSearch` provenance to state whether FDR is PSM-, peptide-, or protein-level. |
