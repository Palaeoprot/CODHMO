"""WP5 Competency Query Runner: executes CODHMO q01-q11 + CQ-03/CQ-07 on candidates.ttl."""

from __future__ import annotations

from pathlib import Path
from rdflib import Graph

GITHUB_ROOT = Path(__file__).resolve().parents[3]
CODHMO_DIR = GITHUB_ROOT / "CODHMO"
CANDIDATES_TTL = CODHMO_DIR / "mining" / "validation" / "candidates.ttl"


def main() -> None:
    g = Graph().parse(CANDIDATES_TTL, format="turtle")

    # 1. Execute all existing CODHMO SPARQL queries (q01-q11) to ensure zero syntax/runtime errors
    queries = sorted((CODHMO_DIR / "queries").glob("q*.rq"))
    for qpath in queries:
        q_text = qpath.read_text(encoding="utf-8")
        res = list(g.query(q_text))
        print(f"{qpath.name}: {len(res)} rows")

    # 2. CQ-03: Unmapped candidate terms (no exact external CURIE)
    cq03 = """
    PREFIX cand: <https://codicum.eu/ontology/codhmo/candidates#>
    PREFIX crminf: <http://www.cidoc-crm.org/extensions/crminf/>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT ?label ?obj WHERE {
        ?c a skos:Concept ;
           skos:prefLabel ?label .
        ?p a crminf:I4_Proposition_Set ;
           rdf:subject ?c ;
           rdf:object ?obj .
        FILTER(STR(?obj) = "UNMAPPED" || STRSTARTS(STR(?obj), "codhmo:OpenClass"))
    } ORDER BY ?label
    """
    cq03_res = list(g.query(cq03))
    print(f"CQ-03 (unmapped / open-slot terms): {len(cq03_res)} rows")

    # 3. CQ-07: DocumentLocator separation check (must have dcterms:source, never conflated with SourceRecord)
    cq07 = """
    PREFIX codhmo: <https://codicum.eu/ontology/codhmo#>
    PREFIX dcterms: <http://purl.org/dc/terms/>
    SELECT ?loc ?src ?sec WHERE {
        ?loc a codhmo:DocumentLocator ;
             dcterms:source ?src ;
             codhmo:atSection ?sec .
    }
    """
    cq07_res = list(g.query(cq07))
    print(f"CQ-07 (DocumentLocator provenance anchors): {len(cq07_res)} rows")


if __name__ == "__main__":
    main()
