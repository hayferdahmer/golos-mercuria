"""Search the curated Mercury-R source catalog (metadata/annotations only)."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
from typing import Any

def load_library(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != "mercury-r-source-library/1.0":
        raise ValueError("Unsupported Mercury-R source-library schema.")
    ids = [item.get("id") for item in data.get("sources", [])]
    if any(not value for value in ids) or len(ids) != len(set(ids)):
        raise ValueError("Every source needs a unique non-empty ID.")
    return data

def search_sources(library: dict[str, Any], query: str = "", dimension: str | None = None) -> list[dict[str, Any]]:
    terms = [x.casefold() for x in re.findall(r"[\w-]+", query, flags=re.UNICODE)]
    results = []
    for item in library.get("sources", []):
        dimensions = item.get("dimensions", [])
        if dimension and "all" not in dimensions and dimension not in dimensions:
            continue
        haystack = " ".join(str(item.get(k, "")) for k in ("id", "title", "author", "type", "role", "tags")).casefold()
        if terms and not all(term in haystack for term in terms):
            continue
        results.append({k: item.get(k) for k in ("id", "title", "author", "year", "type", "trust_level", "url", "rights", "role")})
    return results

def main() -> int:
    parser = argparse.ArgumentParser(description="Search curated Mercury-R research references")
    parser.add_argument("query", nargs="?", default="")
    parser.add_argument("--dimension", choices=("sexuality_intimacy", "psychoactive_states", "violence_coercion", "embodiment_physiology", "adult_emotional_intensity"))
    parser.add_argument("--library", default="tools/mercury-t/knowledge/mercury_r/sources.json")
    args = parser.parse_args()
    library = load_library(Path(args.library))
    print(json.dumps(search_sources(library, args.query, args.dimension), ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
