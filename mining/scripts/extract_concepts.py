"""WP2: Paper-level & TSV concept mining (Wayfinder 43 / 43a).

Mines deduplicated non-proprietary manuscripts, Odense-BioMS-Tracker crosswalks,
ZoomzPeak schema, and Reference-Data CV manifests for concepts, synonyms,
definitions, relationships, and exact DocumentLocator/SourceRecord provenance.
"""

from __future__ import annotations

import argparse
import csv
import re
from dataclasses import dataclass
from pathlib import Path

GITHUB_ROOT = Path(__file__).resolve().parents[3]
MINING_DIR = Path(__file__).resolve().parents[1]
MANIFEST_PATH = MINING_DIR / "corpus" / "manifest.tsv"
EXTRACTION_DIR = MINING_DIR / "extraction"

PILOT_PREFIXES = (
    "manuscripts/12_ZoomzPeak/",
    "manuscripts/14_Codicum_BioMS_Parchment_Proteomics_Framework/",
    "manuscripts/03_ZooMS_FAIR_Framework_White_Paper/",
    "Odense-BioMS-Tracker/docs/codicum_metadata_crosswalk.tsv",
    "Reference-Data/MANIFESTS/ms1_envelope_schema.cv.yaml",
    "ZoomzPeak/src/zoomzpeak/schema.py",
)


@dataclass(frozen=True)
class ConceptRule:
    preferred_label: str
    category: str
    proposed_standard: str
    proposed_curie: str
    disposition: str
    patterns: tuple[str, ...]
    synonyms: tuple[str, ...]


CONCEPT_RULES: tuple[ConceptRule, ...] = (
    ConceptRule("ZooMS", "IDENTIFICATION_METHOD", "CODHMO", "codhmo:OpenClass_D28", "propose_new_term", (r"\bZooMS\b", r"\bZooarchaeology by Mass Spectrometry\b"), ("Zooarchaeology by Mass Spectrometry", "peptide mass fingerprinting", "PMF")),
    ConceptRule("MALDI-ToF", "MS_INSTRUMENT_MODEL", "HUPO-PSI", "MS:1000075", "exact_reuse", (r"\bMALDI-ToF(?:-MS)?\b", r"\bmatrix-assisted laser desorption"), ("MALDI", "MALDI-TOF MS")),
    ConceptRule("LC-MS/MS", "OBSERVATION_EVENT", "HUPO-PSI", "MS:1000294", "exact_reuse", (r"\bLC-MS/MS\b", r"\btandem mass spectrometry\b"), ("shotgun proteomics", "tandem MS")),
    ConceptRule("mzPeak", "ZOOMZPEAK_TABLE_OR_FIELD", "HUPO-PSI", "UNMAPPED", "propose_new_term", (r"\bmzPeak\b",), ("mzPeak format",)),
    ConceptRule("ZoomzPeak", "ZOOMZPEAK_TABLE_OR_FIELD", "ZoomzPeak", "UNMAPPED", "propose_new_term", (r"\bZoomzPeak\b", r"\bmzPeakMS-ZooMS\b"), ("mzPeakMS-ZooMS",)),
    ConceptRule("mzML", "ZOOMZPEAK_TABLE_OR_FIELD", "HUPO-PSI", "MS:1000584", "exact_reuse", (r"\bmzML\b",), ()),
    ConceptRule("SDRF-Proteomics", "OBSERVATION_EVENT", "HUPO-PSI", "UNMAPPED", "propose_new_term", (r"\bSDRF(?:-Proteomics)?\b",), ("SDRF",)),
    ConceptRule("PSI-MS", "MS_ACQUISITION_PARAM", "HUPO-PSI", "MS:1000000", "exact_reuse", (r"\bPSI-MS\b", r"\bHUPO-PSI\b"), ("HUPO-PSI",)),
    ConceptRule("hydroxyproline", "PTM_OR_DAMAGE", "UNIMOD", "UNIMOD:35", "exact_reuse", (r"\bhydroxyproline\b", r"\b4-Hyp\b", r"\bHyp\b"), ("Hyp", "4-Hyp", "hydroxylation of proline")),
    ConceptRule("deamidation", "PTM_OR_DAMAGE", "UNIMOD", "UNIMOD:7", "exact_reuse", (r"\bdeamidation\b", r"\bdeamidated\b"), ("Gln/Asn deamidation", "glutamine deamidation")),
    ConceptRule("glycation", "PTM_OR_DAMAGE", "UNIMOD", "UNIMOD:285", "exact_reuse", (r"\bglycation\b", r"\badvanced glycation end-?products?\b", r"\bAGEs?\b"), ("AGE", "hexose modification")),
    ConceptRule("collagen", "MATERIAL_TYPE", "CIDOC-CRM", "crm:E57_Material", "skos_type", (r"\bcollagen\b", r"\bCOL1A[123]\b", r"\bCOL3A1\b"), ("Type I collagen", "COL1A1", "COL1A2", "COL3A1")),
    ConceptRule("keratin", "MATERIAL_TYPE", "CIDOC-CRM", "crm:E57_Material", "skos_type", (r"\bkeratin\b", r"\bKRT\d+\b"), ("epidermal keratin",)),
    ConceptRule("amelogenin", "PEPTIDE_IDENTIFICATION", "CODHMO", "codhmo:PeptideIdentification", "exact_reuse", (r"\bamelogenin\b", r"\bAMEL[XY]\b"), ("AMELX", "AMELY")),
    ConceptRule("parchment", "MATERIAL_TYPE", "CODHMO", "codhmo:parchment", "exact_reuse", (r"\bparchment\b", r"\bvellum\b"), ("vellum", "animal skin writing support")),
    ConceptRule("bone", "MATERIAL_TYPE", "CODHMO", "codhmo:bone", "exact_reuse", (r"\bbone\b",), ("osseous tissue",)),
    ConceptRule("dentine", "MATERIAL_TYPE", "CODHMO", "codhmo:dentine", "exact_reuse", (r"\bdentine?\b",), ("dentin",)),
    ConceptRule("enamel", "ANATOMICAL_TISSUE", "UBERON", "UBERON:0001090", "exact_reuse", (r"\benamel\b",), ("dental enamel",)),
    ConceptRule("animal glue", "MATERIAL_TYPE", "CODHMO", "codhmo:collagen-adhesive", "exact_reuse", (r"\banimal glue\b", r"\bcollagen adhesive\b", r"\brabbit-skin glue\b", r"\bisinglass\b"), ("collagen adhesive", "rabbit-skin glue", "isinglass")),
    ConceptRule("thermal age", "QUALITY_METRIC", "NEW", "UNMAPPED", "propose_new_term", (r"\bthermal age\b", r"\bthermal-age\b"), ("effective burial temperature age",)),
    ConceptRule("Parchment Quality Index", "QUALITY_METRIC", "NEW", "UNMAPPED", "propose_new_term", (r"\bParchment Quality Index\b", r"\bPQI\b"), ("PQI",)),
    ConceptRule("false discovery rate", "QUALITY_METRIC", "HUPO-PSI", "MS:1002350", "exact_reuse", (r"\bfalse discovery rate\b", r"\bFDR\b"), ("FDR", "q-value")),
    ConceptRule("peptide-spectrum match", "PEPTIDE_IDENTIFICATION", "HUPO-PSI", "MS:1002345", "exact_reuse", (r"\bpeptide-spectrum match\b", r"\bPSMs?\b"), ("PSM",)),
    ConceptRule("retention time", "MS_ACQUISITION_PARAM", "HUPO-PSI", "MS:1000894", "exact_reuse", (r"\bretention time\b",), ("RT",)),
    ConceptRule("centroid spectrum", "MS_ACQUISITION_PARAM", "HUPO-PSI", "MS:1000127", "exact_reuse", (r"\bcentroid(?:ed)?\b", r"\bis_centroided\b"), ("centroided",)),
    ConceptRule("profile spectrum", "MS_ACQUISITION_PARAM", "HUPO-PSI", "MS:1000128", "exact_reuse", (r"\bprofile spectrum\b", r"\bprofile spectra\b"), ("profile mode",)),
    ConceptRule("CIDOC CRM", "HERITAGE_OBJECT", "CIDOC-CRM", "crm:E22_Human-Made_Object", "exact_reuse", (r"\bCIDOC[- ]CRM\b", r"\bCRMsci\b", r"\bCRMinf\b"), ("CRMsci", "CRMinf")),
    ConceptRule("fragment identifier", "FRAGMENT", "CODHMO", "codhmo:Fragment", "exact_reuse", (r"\bfragment_id\b", r"\bfragment ID\b", r"\bfragm\. no\b"), ("fragment_id", "fragm. no")),
    ConceptRule("MALDI spot position", "ZOOMZPEAK_TABLE_OR_FIELD", "ZoomzPeak", "UNMAPPED", "propose_new_term", (r"\bspot_pos\b", r"\bplate_psp\b"), ("spot_pos", "plate_psp")),
    ConceptRule("collagen crosslink", "PTM_OR_DAMAGE", "NEW", "UNMAPPED", "propose_new_term", (r"\bcross-?links?\b", r"\bpyridinoline\b", r"\bhistidinohydroxymerodesmosine\b"), ("cross-link", "enzymatic crosslink")),
)

DEF_CUE = re.compile(r"\b(is defined as|defined as|refers to|means|denotes|measured as|calculated as)\b", re.IGNORECASE)
METHOD_CUE = re.compile(r"\b(method|protocol|digestion|trypsin|acquisition|instrument|maldi|lc-ms|extracted|centroid)\b", re.IGNORECASE)
CURIE_RE = re.compile(r"^(MS|UNIMOD|NCBITaxon|UBERON|codhmo|crm|crmsci|crminf|prov|aat):\S+$")


def classify_context(line: str) -> str:
    if DEF_CUE.search(line):
        return "definition"
    if METHOD_CUE.search(line):
        return "methods"
    return "results"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true", help="Run on 3-paper pilot + crosswalk/schema only")
    args = parser.parse_args()

    EXTRACTION_DIR.mkdir(parents=True, exist_ok=True)
    with MANIFEST_PATH.open("r", encoding="utf-8") as f:
        manifest = list(csv.DictReader(f, delimiter="\t"))

    entities_rows: list[dict[str, str]] = []
    rel_rows: list[dict[str, str]] = []
    evidence_rows: list[dict[str, str]] = []

    compiled = [
        (rule, [re.compile(p, re.IGNORECASE) for p in rule.patterns])
        for rule in CONCEPT_RULES
    ]

    ev_counter = 0
    for doc in manifest:
        if doc["duplicate_of"]:
            continue
        rel_path = doc["rel_path"]
        if args.pilot and not any(rel_path.startswith(p) for p in PILOT_PREFIXES):
            continue
        if doc["ext"] not in {".md", ".tsv", ".csv", ".yaml", ".yml", ".py"}:
            continue

        abs_path = GITHUB_ROOT / rel_path
        lines = abs_path.read_text(encoding="utf-8", errors="replace").splitlines()
        doc_seen_terms: set[str] = set()

        # Table header mining for TSV/CSV
        if doc["ext"] in {".tsv", ".csv"} and lines:
            sep = "\t" if doc["ext"] == ".tsv" else ","
            headers = [h.strip() for h in lines[0].split(sep) if h.strip()]
            for rule, regexes in compiled:
                for h in headers:
                    if any(rx.search(h) for rx in regexes):
                        ev_counter += 1
                        ev_id = f"EV-{ev_counter:05d}"
                        doc_seen_terms.add(rule.preferred_label)
                        evidence_rows.append(
                            {
                                "evidence_id": ev_id,
                                "preferred_label": rule.preferred_label,
                                "doc_id": doc["doc_id"],
                                "locator_type": "document_locator",
                                "at_section_or_table": Path(rel_path).name,
                                "at_line_or_key": f"header:{h}",
                                "context_type": "schema",
                                "quote": f"Column header `{h}` in {Path(rel_path).name}",
                                "confidence": "0.95",
                            }
                        )
                        entities_rows.append(
                            {
                                "doc_id": doc["doc_id"],
                                "preferred_label": rule.preferred_label,
                                "surface_form": h,
                                "category": rule.category,
                                "proposed_standard": rule.proposed_standard,
                                "proposed_curie": rule.proposed_curie,
                                "alignment_disposition": rule.disposition,
                                "evidence_id": ev_id,
                            }
                        )
                        break

        # Prose / YAML / Python line mining (cap per term per doc to keep evidence concise)
        term_hits_in_doc: dict[str, int] = {}
        current_heading = "root"
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            if doc["ext"] == ".md" and stripped.startswith("#"):
                current_heading = stripped.lstrip("#").strip()[:80]
                continue
            for rule, regexes in compiled:
                if term_hits_in_doc.get(rule.preferred_label, 0) >= 3:
                    continue
                for rx in regexes:
                    m = rx.search(stripped)
                    if m:
                        term_hits_in_doc[rule.preferred_label] = term_hits_in_doc.get(rule.preferred_label, 0) + 1
                        ev_counter += 1
                        ev_id = f"EV-{ev_counter:05d}"
                        doc_seen_terms.add(rule.preferred_label)
                        quote = stripped[:260].replace("\t", " ")
                        ctx = "schema" if doc["ext"] in {".yaml", ".yml", ".py"} else classify_context(stripped)
                        evidence_rows.append(
                            {
                                "evidence_id": ev_id,
                                "preferred_label": rule.preferred_label,
                                "doc_id": doc["doc_id"],
                                "locator_type": "document_locator",
                                "at_section_or_table": current_heading,
                                "at_line_or_key": f"L{idx}",
                                "context_type": ctx,
                                "quote": quote,
                                "confidence": "0.92" if ctx in {"definition", "schema"} else "0.85",
                            }
                        )
                        entities_rows.append(
                            {
                                "doc_id": doc["doc_id"],
                                "preferred_label": rule.preferred_label,
                                "surface_form": m.group(0),
                                "category": rule.category,
                                "proposed_standard": rule.proposed_standard,
                                "proposed_curie": rule.proposed_curie,
                                "alignment_disposition": rule.disposition,
                                "evidence_id": ev_id,
                            }
                        )
                        break

        # Co-occurrence typed relationship candidates within the same document
        if "ZooMS" in doc_seen_terms and "MALDI-ToF" in doc_seen_terms:
            rel_rows.append({"doc_id": doc["doc_id"], "subject": "ZooMS", "predicate": "crm:P33_used_specific_technique", "object": "MALDI-ToF"})
        if "hydroxyproline" in doc_seen_terms and "collagen" in doc_seen_terms:
            rel_rows.append({"doc_id": doc["doc_id"], "subject": "collagen", "predicate": "codhmo:hasPTMObservation", "object": "hydroxyproline"})
        if "deamidation" in doc_seen_terms and "collagen" in doc_seen_terms:
            rel_rows.append({"doc_id": doc["doc_id"], "subject": "collagen", "predicate": "codhmo:hasPTMObservation", "object": "deamidation"})
        if "parchment" in doc_seen_terms and "ZooMS" in doc_seen_terms:
            rel_rows.append({"doc_id": doc["doc_id"], "subject": "parchment", "predicate": "crmsci:O8i_was_observed_by", "object": "ZooMS"})

    def write_tsv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t")
            w.writeheader()
            w.writerows(rows)

    write_tsv(
        EXTRACTION_DIR / "paper_entities.tsv",
        ["doc_id", "preferred_label", "surface_form", "category", "proposed_standard", "proposed_curie", "alignment_disposition", "evidence_id"],
        entities_rows,
    )
    write_tsv(
        EXTRACTION_DIR / "paper_relationships.tsv",
        ["doc_id", "subject", "predicate", "object"],
        rel_rows,
    )
    write_tsv(
        EXTRACTION_DIR / "evidence.tsv",
        ["evidence_id", "preferred_label", "doc_id", "locator_type", "at_section_or_table", "at_line_or_key", "context_type", "quote", "confidence"],
        evidence_rows,
    )

    valid_curie_or_unmapped = sum(
        1 for r in entities_rows if r["proposed_curie"] == "UNMAPPED" or CURIE_RE.match(r["proposed_curie"])
    )
    pct = (100.0 * valid_curie_or_unmapped / len(entities_rows)) if entities_rows else 0.0
    mode = "PILOT" if args.pilot else "FULL"
    print(
        f"WP2 {mode} complete: {len(entities_rows)} entity mentions, "
        f"{len(rel_rows)} relationship candidates, {len(evidence_rows)} evidence records; "
        f"CURIE/UNMAPPED validity: {pct:.1f}%."
    )


if __name__ == "__main__":
    main()
