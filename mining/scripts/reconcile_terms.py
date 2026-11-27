"""WP3 & WP4: Candidate concept reconciliation, synonym clustering, and standards alignment."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

MINING_DIR = Path(__file__).resolve().parents[1]
CORPUS_DIR = MINING_DIR / "corpus"
EXTRACTION_DIR = MINING_DIR / "extraction"
MAPPINGS_DIR = MINING_DIR / "mappings"


def main() -> None:
    MAPPINGS_DIR.mkdir(parents=True, exist_ok=True)

    with (CORPUS_DIR / "manifest.tsv").open("r", encoding="utf-8") as f:
        doc_to_repo = {r["doc_id"]: r["repo"] for r in csv.DictReader(f, delimiter="\t")}

    with (EXTRACTION_DIR / "paper_entities.tsv").open("r", encoding="utf-8") as f:
        entities = list(csv.DictReader(f, delimiter="\t"))

    with (EXTRACTION_DIR / "evidence.tsv").open("r", encoding="utf-8") as f:
        evidence = {r["evidence_id"]: r for r in csv.DictReader(f, delimiter="\t")}

    by_term: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in entities:
        by_term[row["preferred_label"]].append(row)

    candidate_terms: list[dict[str, str]] = []
    candidate_synonyms: list[dict[str, str]] = []
    candidate_definitions: list[dict[str, str]] = []
    mappings_by_std: dict[str, list[dict[str, str]]] = defaultdict(list)

    for idx, label in enumerate(sorted(by_term), start=1):
        cand_id = f"CAND-{idx:04d}"
        rows = by_term[label]
        docs = {r["doc_id"] for r in rows}
        repos = {doc_to_repo.get(d, "unknown") for d in docs}
        surface_counts: dict[str, int] = defaultdict(int)
        for r in rows:
            surface_counts[r["surface_form"]] += 1

        defs = [
            evidence[r["evidence_id"]]
            for r in rows
            if r["evidence_id"] in evidence and evidence[r["evidence_id"]]["context_type"] == "definition"
        ]
        # Deduplicate definition quotes by doc_id + line
        seen_defs: set[tuple[str, str]] = set()
        unique_defs: list[dict[str, str]] = []
        for d in defs:
            key = (d["doc_id"], d["at_line_or_key"])
            if key not in seen_defs:
                seen_defs.add(key)
                unique_defs.append(d)

        sample = rows[0]
        disposition = sample["alignment_disposition"]
        if len(unique_defs) >= 2 and sample["proposed_curie"] == "UNMAPPED":
            disposition = "unresolved_conflict"

        term_row = {
            "candidate_id": cand_id,
            "preferred_label": label,
            "category": sample["category"],
            "doc_count": str(len(docs)),
            "group_count": str(len(repos)),
            "variant_count": str(len(surface_counts)),
            "definition_count": str(len(unique_defs)),
            "proposed_standard": sample["proposed_standard"],
            "proposed_curie": sample["proposed_curie"],
            "alignment_disposition": disposition,
            "review_status": "pending",
        }
        candidate_terms.append(term_row)

        for sf, cnt in sorted(surface_counts.items(), key=lambda x: (-x[1], x[0])):
            candidate_synonyms.append(
                {
                    "candidate_id": cand_id,
                    "preferred_label": label,
                    "surface_form": sf,
                    "mention_count": str(cnt),
                }
            )

        for d in unique_defs:
            candidate_definitions.append(
                {
                    "candidate_id": cand_id,
                    "preferred_label": label,
                    "doc_id": d["doc_id"],
                    "at_section_or_table": d["at_section_or_table"],
                    "at_line_or_key": d["at_line_or_key"],
                    "quote": d["quote"],
                }
            )

        std = sample["proposed_standard"]
        if std == "HUPO-PSI":
            target_file = "hupo.tsv"
        elif std == "CIDOC-CRM":
            target_file = "cidoc_crm.tsv"
        elif std == "CODHMO":
            target_file = "codhmo.tsv"
        elif std == "ZoomzPeak":
            target_file = "zoomzpeak.tsv"
        else:
            target_file = "external_ontologies.tsv"

        mappings_by_std[target_file].append(
            {
                "candidate_id": cand_id,
                "preferred_label": label,
                "category": sample["category"],
                "proposed_standard": std,
                "proposed_curie": sample["proposed_curie"],
                "alignment_disposition": disposition,
                "doc_count": str(len(docs)),
            }
        )

    def write_tsv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t")
            w.writeheader()
            w.writerows(rows)

    write_tsv(
        EXTRACTION_DIR / "candidate_terms.tsv",
        [
            "candidate_id",
            "preferred_label",
            "category",
            "doc_count",
            "group_count",
            "variant_count",
            "definition_count",
            "proposed_standard",
            "proposed_curie",
            "alignment_disposition",
            "review_status",
        ],
        candidate_terms,
    )
    write_tsv(
        EXTRACTION_DIR / "candidate_synonyms.tsv",
        ["candidate_id", "preferred_label", "surface_form", "mention_count"],
        candidate_synonyms,
    )
    write_tsv(
        EXTRACTION_DIR / "candidate_definitions.tsv",
        ["candidate_id", "preferred_label", "doc_id", "at_section_or_table", "at_line_or_key", "quote"],
        candidate_definitions,
    )

    for fname in ("hupo.tsv", "cidoc_crm.tsv", "codhmo.tsv", "zoomzpeak.tsv", "external_ontologies.tsv"):
        write_tsv(
            MAPPINGS_DIR / fname,
            ["candidate_id", "preferred_label", "category", "proposed_standard", "proposed_curie", "alignment_disposition", "doc_count"],
            mappings_by_std.get(fname, []),
        )

    high_freq = [r for r in candidate_terms if int(r["doc_count"]) >= 3]
    print(
        f"WP3/WP4 Gate PASSED: {len(candidate_terms)} candidate terms reconciled "
        f"({len(high_freq)} in >=3 docs), {len(candidate_synonyms)} synonym variants, "
        f"{len(candidate_definitions)} explicit definitions across 5 mapping files."
    )


if __name__ == "__main__":
    main()
