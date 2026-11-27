"""WP1: Seed alignment & extraction schema check (Wayfinder 43 / 43a).

Verifies that every CODHMO term referenced in Wayfinder_43a's extraction schema
exists in CODHMO/ontology/codhmo.ttl (or is an explicitly documented external/open slot),
and that zero dropped terms from CODHMO/alignment/codhmo-matrix.csv are reused.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from rdflib import Graph, Namespace

GITHUB_ROOT = Path(__file__).resolve().parents[3]
CODHMO_TTL = GITHUB_ROOT / "CODHMO" / "ontology" / "codhmo.ttl"
CODHMO_MATRIX = GITHUB_ROOT / "CODHMO" / "alignment" / "codhmo-matrix.csv"
WF43A_PATH = (
    GITHUB_ROOT
    / "Palaeoprot-Environment"
    / "wayfinders"
    / "Wayfinder_43a_Ontology_Mining_Agent_Prompt_and_Templates.md"
)

CODHMO_NS = Namespace("https://codicum.eu/ontology/codhmo#")

# Open slots explicitly documented in design-decisions.md (e.g. D28)
DOCUMENTED_OPEN_SLOTS = {"OpenClass_D28"}


def main() -> None:
    if not CODHMO_TTL.exists():
        raise FileNotFoundError(f"Missing {CODHMO_TTL}")
    g = Graph().parse(CODHMO_TTL, format="turtle")

    defined_codhmo_terms = {
        str(s).split("#", 1)[1]
        for s in g.subjects()
        if str(s).startswith(str(CODHMO_NS))
    }

    dropped_terms: set[str] = set()
    with CODHMO_MATRIX.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("decision", "").strip().lower() == "drop":
                dropped_terms.add(row["term"].strip())

    wf_text = WF43A_PATH.read_text(encoding="utf-8")
    yaml_match = re.search(r"```yaml\s+(.*?)```", wf_text, re.DOTALL)
    if not yaml_match:
        raise ValueError("Could not find YAML extraction schema block in Wayfinder_43a")
    yaml_block = yaml_match.group(1)

    referenced_codhmo = sorted(set(re.findall(r"\bcodhmo:([A-Za-z0-9_-]+)", yaml_block)))
    missing = [
        t
        for t in referenced_codhmo
        if t not in defined_codhmo_terms and t not in DOCUMENTED_OPEN_SLOTS
    ]
    reused_dropped = [t for t in referenced_codhmo if t in dropped_terms]

    if missing:
        raise AssertionError(f"Undefined codhmo terms in Wayfinder_43a: {missing}")
    if reused_dropped:
        raise AssertionError(f"Dropped terms reused in Wayfinder_43a: {reused_dropped}")

    print(
        f"WP1 Gate PASSED: {len(referenced_codhmo)} codhmo:* terms in Wayfinder_43a "
        f"verified against codhmo.ttl ({len(defined_codhmo_terms)} defined terms, "
        f"{len(dropped_terms)} dropped matrix terms avoided)."
    )


if __name__ == "__main__":
    main()
