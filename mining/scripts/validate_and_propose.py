"""WP5 & WP6: RDF candidate graph assembly, SHACL/SPARQL validation, and community review packages."""

from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef
from rdflib.namespace import DCTERMS, SKOS

GITHUB_ROOT = Path(__file__).resolve().parents[3]
CODHMO_DIR = GITHUB_ROOT / "CODHMO"
MINING_DIR = Path(__file__).resolve().parents[1]
EXTRACTION_DIR = MINING_DIR / "extraction"
VALIDATION_DIR = MINING_DIR / "validation"
PROPOSALS_DIR = MINING_DIR / "proposals"

CODHMO = Namespace("https://codicum.eu/ontology/codhmo#")
CRMSCI = Namespace("http://www.cidoc-crm.org/extensions/crmsci/")
CRMINF = Namespace("http://www.cidoc-crm.org/extensions/crminf/")
CAND = Namespace("https://codicum.eu/ontology/codhmo/candidates#")


def main() -> None:
    VALIDATION_DIR.mkdir(parents=True, exist_ok=True)
    for sub in ("new_concepts", "relationship_proposals", "merge_proposals", "unresolved"):
        (PROPOSALS_DIR / sub).mkdir(parents=True, exist_ok=True)

    with (EXTRACTION_DIR / "candidate_terms.tsv").open("r", encoding="utf-8") as f:
        terms = list(csv.DictReader(f, delimiter="\t"))
    with (EXTRACTION_DIR / "candidate_synonyms.tsv").open("r", encoding="utf-8") as f:
        synonyms = list(csv.DictReader(f, delimiter="\t"))
    with (EXTRACTION_DIR / "candidate_definitions.tsv").open("r", encoding="utf-8") as f:
        definitions = list(csv.DictReader(f, delimiter="\t"))
    with (EXTRACTION_DIR / "paper_relationships.tsv").open("r", encoding="utf-8") as f:
        rels = list(csv.DictReader(f, delimiter="\t"))

    # WP5: Build candidate RDF graph respecting D6 (SKOS), D7 (reification), D10/D22 (no domain/range)
    g = Graph().parse(CODHMO_DIR / "ontology" / "codhmo.ttl", format="turtle")
    g.bind("cand", CAND)
    g.bind("crminf", CRMINF)

    scheme = CAND.CandidateScheme
    g.add((scheme, RDF.type, SKOS.ConceptScheme))
    g.add((scheme, SKOS.prefLabel, Literal("CODHMO Mining Candidate Concepts", lang="en")))

    for t in terms:
        node = CAND[t["candidate_id"]]
        g.add((node, RDF.type, SKOS.Concept))
        g.add((node, SKOS.inScheme, scheme))
        g.add((node, SKOS.prefLabel, Literal(t["preferred_label"], lang="en")))

        # Reify each candidate alignment as a CRMinf belief + proposition (D7)
        belief = CAND[f"Belief_{t['candidate_id']}"]
        prop = CAND[f"Prop_{t['candidate_id']}"]
        obs = CAND[f"Obs_{t['candidate_id']}"]
        g.add((belief, RDF.type, CODHMO.MaterialHypothesis))
        g.add((belief, CRMINF.J4_that, prop))
        g.add((belief, CRMINF.J5_holds_to_be, CODHMO.tentative))
        g.add((prop, RDF.type, CRMINF.I4_Proposition_Set))
        g.add((prop, RDF.subject, node))
        g.add((prop, RDF.predicate, SKOS.closeMatch))
        g.add((prop, RDF.object, Literal(t["proposed_curie"])))
        g.add((obs, RDF.type, CRMSCI.S4_Single_Observation))
        g.add((obs, CODHMO.supports, belief))

    # Attach DocumentLocator nodes for explicit definitions (with required dcterms:source IRI)
    for idx, d in enumerate(definitions, start=1):
        loc = CAND[f"DocLoc_{idx:04d}"]
        g.add((loc, RDF.type, CODHMO.DocumentLocator))
        g.add((loc, DCTERMS.source, URIRef(f"https://codicum.eu/ontology/codhmo/corpus/{d['doc_id']}")))
        g.add((loc, CODHMO.atSection, Literal(d["at_section_or_table"])))
        g.add((loc, CODHMO.atLine, Literal(d["at_line_or_key"])))
        g.add((CAND[d["candidate_id"]], CODHMO.hasDocumentLocator, loc))

    cand_ttl = VALIDATION_DIR / "candidates.ttl"
    g.serialize(destination=cand_ttl, format="turtle")

    # Verify zero rdfs:domain / rdfs:range added (D10/D22)
    domain_range_count = sum(1 for _ in g.triples((None, RDFS.domain, None))) + sum(
        1 for _ in g.triples((None, RDFS.range, None))
    )
    if domain_range_count > 0:
        raise AssertionError(f"D10/D22 violation: found {domain_range_count} rdfs:domain/range triples")

    shapes_g = Graph().parse(CODHMO_DIR / "shapes" / "codhmo-core-shapes.ttl", format="turtle")
    conforms, _, results_text = validate(
        g,
        shacl_graph=shapes_g,
        inference="rdfs",
        abort_on_first=False,
    )
    (VALIDATION_DIR / "shacl_report.txt").write_text(results_text, encoding="utf-8")
    if not conforms:
        raise AssertionError(f"SHACL validation failed:\n{results_text}")

    # Run CQ-03 via SPARQL on candidate graph
    cq03 = """
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT ?label WHERE {
        ?c a skos:Concept ;
           skos:prefLabel ?label .
    } ORDER BY ?label
    """
    q_res = list(g.query(cq03))
    print(f"WP5 Gate PASSED: SHACL conforms=True (0 violations), D10/D22 domain/range=0, {len(q_res)} SKOS concepts queried.")

    # WP6: Generate community review Markdown packages
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S (UTC)")

    new_concepts = [t for t in terms if t["alignment_disposition"] in {"propose_new_term", "unresolved_conflict"}]
    nc_lines = [
        "# New Concept Proposals (WP6 Review Package)",
        f"**Date & Time:** {now_str}",
        "",
        "Proposals below have `review_status = pending`. Do not merge into `CODHMO/ontology/codhmo.ttl` or `ZoomzPeak` without human sign-off.",
        "",
        "| ID | Preferred Label | Category | Docs | Proposed Standard | Disposition | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for t in new_concepts:
        nc_lines.append(
            f"| {t['candidate_id']} | {t['preferred_label']} | {t['category']} | {t['doc_count']} | {t['proposed_standard']} | {t['alignment_disposition']} | {t['review_status']} |"
        )
    (PROPOSALS_DIR / "new_concepts" / "NEW_CONCEPTS_REVIEW.md").write_text("\n".join(nc_lines) + "\n", encoding="utf-8")

    rel_counts = Counter((r["subject"], r["predicate"], r["object"]) for r in rels)
    rp_lines = [
        "# Relationship Proposals (WP6 Review Package)",
        f"**Date & Time:** {now_str}",
        "",
        "| Subject | Predicate | Object | Supporting Docs | Status |",
        "|---|---|---|---|---|",
    ]
    for (s, p, o), cnt in rel_counts.most_common():
        rp_lines.append(f"| {s} | `{p}` | {o} | {cnt} | pending |")
    (PROPOSALS_DIR / "relationship_proposals" / "RELATIONSHIPS_REVIEW.md").write_text("\n".join(rp_lines) + "\n", encoding="utf-8")

    syn_lines = [
        "# Synonym & Surface-Form Merge Proposals (WP6 Review Package)",
        f"**Date & Time:** {now_str}",
        "",
        "| Candidate ID | Preferred Label | Observed Surface Form | Mentions | Status |",
        "|---|---|---|---|---|",
    ]
    for s in synonyms:
        syn_lines.append(f"| {s['candidate_id']} | {s['preferred_label']} | {s['surface_form']} | {s['mention_count']} | pending |")
    (PROPOSALS_DIR / "merge_proposals" / "SYNONYMS_REVIEW.md").write_text("\n".join(syn_lines) + "\n", encoding="utf-8")

    conflicts = [t for t in terms if int(t["definition_count"]) >= 2 or t["alignment_disposition"] == "unresolved_conflict"]
    cf_lines = [
        "# Unresolved Conflicts & Competing Definitions (WP6 Review Package)",
        f"**Date & Time:** {now_str}",
        "",
        "Terms with multiple explicit definitions across documents are retained here for community adjudication.",
        "",
        "| Candidate ID | Preferred Label | Explicit Definitions | Proposed CURIE | Disposition |",
        "|---|---|---|---|---|",
    ]
    for c in conflicts:
        cf_lines.append(
            f"| {c['candidate_id']} | {c['preferred_label']} | {c['definition_count']} | {c['proposed_curie']} | {c['alignment_disposition']} |"
        )
    (PROPOSALS_DIR / "unresolved" / "CONFLICTS_AND_GAPS.md").write_text("\n".join(cf_lines) + "\n", encoding="utf-8")

    print(
        f"WP6 Gate PASSED: Generated 4 review packages "
        f"({len(new_concepts)} new/gap concepts, {len(rel_counts)} relation types, "
        f"{len(synonyms)} synonym rows, {len(conflicts)} multi-definition/conflict items)."
    )


if __name__ == "__main__":
    main()
