"""WP2+ Deep Pass: Unseeded concept & acronym mining across non-proprietary manuscripts.

Discovers candidate domain terms, acronyms (e.g. 'Full Term (ACRONYM)'),
and quantitative metrics/ratios not yet in the 30 seed rules of extract_concepts.py.
"""

from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

GITHUB_ROOT = Path(__file__).resolve().parents[3]
MINING_DIR = Path(__file__).resolve().parents[1]
MANIFEST_PATH = MINING_DIR / "corpus" / "manifest.tsv"
CANDIDATES_PATH = MINING_DIR / "extraction" / "candidate_terms.tsv"
OUT_MD = MINING_DIR / "proposals" / "new_concepts" / "UNSEEDED_CANDIDATES.md"

# Pattern: "Multi Word Term (ACRONYM)" where ACRONYM is 2-8 uppercase/digit/hyphen chars
ACRONYM_DEF_RE = re.compile(
    r"\b([A-Z][a-zA-Z0-9-]{2,}(?:\s+[a-zA-Z][a-zA-Z0-9-]{2,}){1,4})\s*\(([A-Z][A-Z0-9-]{1,7})\)"
)

# Domain-relevant metric / phenomenon suffixes not in seed list
DOMAIN_TERM_RE = re.compile(
    r"\b(isomeri[sz]ation|racemi[sz]ation|hydrolysis|backbone cleavage|diagene(?:sis|tic)|"
    r"glycoprotein|glycosylation|isotopic envelope|monoisotopic|mass accuracy|"
    r"sequence coverage|tryptic|semi-tryptic|non-tryptic|chymotrypsin|"
    r"peptidome|palaeoproteom(?:ics|e)|biocodicology|codicolog(?:y|ical)|"
    r"follicle pattern|palimpsest|parchment-making|lime-?unhairing|"
    r"gelatinisation|denaturation|cross-?linked|fructoselysine|carboxymethyllysine)\b",
    re.IGNORECASE,
)


def main() -> None:
    with CANDIDATES_PATH.open("r", encoding="utf-8") as f:
        seeded_labels = {r["preferred_label"].lower() for r in csv.DictReader(f, delimiter="\t")}

    with MANIFEST_PATH.open("r", encoding="utf-8") as f:
        manifest = [
            r
            for r in csv.DictReader(f, delimiter="\t")
            if not r["duplicate_of"] and r["repo"] == "manuscripts" and r["ext"] == ".md"
        ]

    term_docs: dict[str, set[str]] = defaultdict(set)
    term_counts: Counter[str] = Counter()
    term_example: dict[str, tuple[str, str]] = {}
    acronym_docs: dict[tuple[str, str], set[str]] = defaultdict(set)

    for doc in manifest:
        text = (GITHUB_ROOT / doc["rel_path"]).read_text(encoding="utf-8", errors="replace")
        for m in DOMAIN_TERM_RE.finditer(text):
            norm = m.group(1).lower().replace("-", " ")
            if norm in seeded_labels:
                continue
            term_docs[norm].add(doc["doc_id"])
            term_counts[norm] += 1
            if norm not in term_example:
                term_example[norm] = (doc["doc_id"], doc["rel_path"])

        for m in ACRONYM_DEF_RE.finditer(text):
            full_term, acro = m.group(1).strip(), m.group(2).strip()
            if full_term.lower() in seeded_labels or acro.lower() in {"fig", "tab", "eq", "ref", "dna", "rna", "usa", "uk"}:
                continue
            acronym_docs[(acro, full_term)].add(doc["doc_id"])

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S (UTC)")
    lines = [
        "# Unseeded Concept & Acronym Discovery (WP2 Deep Pass)",
        f"**Date & Time:** {now_str}",
        "",
        f"Scanned `{len(manifest)}` unique non-proprietary manuscript `.md` files for domain terms and `Term (ACRONYM)` pairs not in the 30 seed rules.",
        "",
        "## 1. High-Frequency Unseeded Domain Terms (≥ 3 documents)",
        "",
        "| Term | Docs | Mentions | First Seen | Proposed Standard / Target | Status |",
        "|---|---|---|---|---|---|",
    ]
    for term, cnt in term_counts.most_common():
        docs = term_docs[term]
        if len(docs) < 3:
            continue
        doc_id, rel_path = term_example[term]
        lines.append(f"| {term} | {len(docs)} | {cnt} | `{doc_id}` (`{rel_path}`) | `CODHMO` / `PSI-MS` / `UNIMOD` (triage) | pending |")

    lines.extend([
        "",
        "## 2. Discovered `Full Term (ACRONYM)` Pairs (≥ 2 documents)",
        "",
        "| Acronym | Expanded Term | Docs | Status |",
        "|---|---|---|---|",
    ])
    for (acro, full), docs in sorted(acronym_docs.items(), key=lambda x: (-len(x[1]), x[0][0])):
        if len(docs) < 2:
            continue
        lines.append(f"| `{acro}` | {full} | {len(docs)} | pending |")

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    n_terms = sum(1 for t, d in term_docs.items() if len(d) >= 3)
    n_acros = sum(1 for k, d in acronym_docs.items() if len(d) >= 2)
    print(f"Deep pass complete: {n_terms} unseeded domain terms (>=3 docs) and {n_acros} acronym pairs (>=2 docs) written to UNSEEDED_CANDIDATES.md.")


if __name__ == "__main__":
    main()
