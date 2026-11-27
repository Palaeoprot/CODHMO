"""WP0: Scoped corpus census and deduplication for Ontology Mining (Wayfinder 43).

Scans CODHMO, ZoomzPeak, Odense-BioMS-Tracker/docs, Reference-Data/MANIFESTS,
and non-proprietary folders in manuscripts/. Excludes patent-hold/proprietary
files and bulk sequence/structure directories. Outputs relative paths only.
"""

from __future__ import annotations

import csv
import hashlib
import re
from pathlib import Path

GITHUB_ROOT = Path(__file__).resolve().parents[3]
MINING_DIR = Path(__file__).resolve().parents[1]
CORPUS_DIR = MINING_DIR / "corpus"

INCLUDE_ROOTS = [
    ("CODHMO", Path("CODHMO")),
    ("ZoomzPeak", Path("ZoomzPeak")),
    ("Odense-BioMS-Tracker", Path("Odense-BioMS-Tracker/docs")),
    ("Reference-Data", Path("Reference-Data/MANIFESTS")),
    ("manuscripts", Path("manuscripts")),
]

EXCLUDE_DIR_NAMES = {
    ".git",
    ".venv",
    ".venv-docling",
    "__pycache__",
    ".pytest_cache",
    "mining",
    "_legacy_moved_to_MS2-Data",
    "20_Hominin_Enamel_PhASTM_pSAGE",
}

ALLOWED_EXTS = {".md", ".tsv", ".csv", ".ttl", ".yaml", ".yml", ".rq", ".py"}
PROPRIETARY_PATTERN = re.compile(r"\b(PhASTM|pSAGEd|phastm-gen|\.phasta)\b", re.IGNORECASE)
HEADING_PATTERN = re.compile(r"^#{1,6}\s+", re.MULTILINE)


def infer_role(repo: str, rel_path: str, ext: str) -> str:
    if repo == "CODHMO":
        if ext == ".ttl":
            return "ontology_or_shape"
        if ext == ".rq":
            return "competency_query"
        if "alignment" in rel_path:
            return "alignment_matrix"
        return "ontology_doc_or_tool"
    if repo == "ZoomzPeak":
        if ext in {".yaml", ".yml"} or "schema.py" in rel_path:
            return "data_standard"
        return "data_standard_doc_or_test"
    if repo == "Odense-BioMS-Tracker":
        return "crosswalk" if ext in {".tsv", ".csv"} else "linkage_doc"
    if repo == "Reference-Data":
        return "cv_manifest" if "cv" in rel_path or ext in {".yaml", ".yml"} else "manifest_or_script"
    if repo == "manuscripts":
        return "paper_table" if ext in {".tsv", ".csv"} else "paper_prose"
    return "other"


def main() -> None:
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    seen_hashes: dict[str, str] = {}
    manifest_rows: list[dict[str, str]] = []
    source_rows: dict[str, dict[str, str]] = {}
    excluded_proprietary = 0

    doc_counter = 0
    for repo_name, rel_root in INCLUDE_ROOTS:
        abs_root = GITHUB_ROOT / rel_root
        if not abs_root.exists():
            raise FileNotFoundError(f"Missing expected root: {rel_root}")

        for path in sorted(abs_root.rglob("*")):
            if not path.is_file():
                continue
            rel_to_github = path.relative_to(GITHUB_ROOT).as_posix()
            if any(part in EXCLUDE_DIR_NAMES for part in path.parts):
                continue
            ext = path.suffix.lower()
            if ext not in ALLOWED_EXTS:
                continue

            raw_bytes = path.read_bytes()
            text_sample = ""
            if ext in {".md", ".yaml", ".yml", ".tsv", ".csv"}:
                text_sample = raw_bytes.decode("utf-8", errors="replace")
                if repo_name == "manuscripts" and PROPRIETARY_PATTERN.search(text_sample):
                    excluded_proprietary += 1
                    continue

            sha256 = hashlib.sha256(raw_bytes).hexdigest()
            doc_counter += 1
            doc_id = f"DOC-{doc_counter:04d}"
            duplicate_of = seen_hashes.get(sha256, "")
            if not duplicate_of:
                seen_hashes[sha256] = doc_id

            heading_count = len(HEADING_PATTERN.findall(text_sample)) if ext == ".md" else 0
            needs_chunking = "true" if (ext == ".md" and len(raw_bytes) > 30_000) else "false"
            role = infer_role(repo_name, rel_to_github, ext)

            manifest_rows.append(
                {
                    "doc_id": doc_id,
                    "repo": repo_name,
                    "rel_path": rel_to_github,
                    "ext": ext,
                    "role": role,
                    "bytes": str(len(raw_bytes)),
                    "sha256": sha256[:16],
                    "duplicate_of": duplicate_of,
                    "heading_count": str(heading_count),
                    "needs_chunking": needs_chunking,
                }
            )

            # Group into source_registry by manuscript folder or repo
            parts = rel_to_github.split("/")
            source_key = f"{parts[0]}/{parts[1]}" if repo_name == "manuscripts" and len(parts) > 1 else repo_name
            if source_key not in source_rows:
                source_rows[source_key] = {
                    "source_id": source_key,
                    "repo": repo_name,
                    "file_count": "0",
                    "md_count": "0",
                    "table_count": "0",
                }
            sr = source_rows[source_key]
            sr["file_count"] = str(int(sr["file_count"]) + 1)
            if ext == ".md":
                sr["md_count"] = str(int(sr["md_count"]) + 1)
            elif ext in {".tsv", ".csv"}:
                sr["table_count"] = str(int(sr["table_count"]) + 1)

    manifest_path = CORPUS_DIR / "manifest.tsv"
    with manifest_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "doc_id",
                "repo",
                "rel_path",
                "ext",
                "role",
                "bytes",
                "sha256",
                "duplicate_of",
                "heading_count",
                "needs_chunking",
            ],
            delimiter="\t",
        )
        writer.writeheader()
        writer.writerows(manifest_rows)

    registry_path = CORPUS_DIR / "source_registry.tsv"
    with registry_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["source_id", "repo", "file_count", "md_count", "table_count"],
            delimiter="\t",
        )
        writer.writeheader()
        writer.writerows(sorted(source_rows.values(), key=lambda r: r["source_id"]))

    unique_count = sum(1 for r in manifest_rows if not r["duplicate_of"])
    dup_count = len(manifest_rows) - unique_count
    print(
        f"WP0 Census complete: {len(manifest_rows)} files indexed "
        f"({unique_count} unique, {dup_count} duplicates), "
        f"{excluded_proprietary} proprietary manuscript files excluded, "
        f"{len(source_rows)} sources registered."
    )


if __name__ == "__main__":
    main()
