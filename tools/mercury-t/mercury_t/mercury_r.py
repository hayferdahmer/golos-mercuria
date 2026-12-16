"""Evidence-first Mercury-R scanner and weighted-score calculator.

The scanner finds review candidates only; it never infers a dimension score.
A percentage is emitted only from an evidence-linked human adjudication.
"""
from __future__ import annotations
import argparse, hashlib, json, re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any
from .text_utils import prose_view, extract_paragraphs

VERSION = "0.1.0"
DIMENSIONS = ("sexuality_intimacy", "psychoactive_states", "violence_coercion", "embodiment_physiology", "adult_emotional_intensity")

def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def load_config(path: Path) -> dict[str, Any]:
    config = json.loads(path.read_text(encoding="utf-8"))
    weights = config["weights"]
    if set(weights) != set(DIMENSIONS) or sum(weights.values()) != 100:
        raise ValueError("Mercury-R weights must define five dimensions and sum to 100.")
    if any(not isinstance(v, int) or v < 0 for v in weights.values()):
        raise ValueError("Weights must be non-negative integers.")
    return config

def scan_evidence(path: str, text: str, config: dict[str, Any]) -> list[dict[str, Any]]:
    """Find lexical candidates with stable IDs and exact source locations."""
    paragraphs = extract_paragraphs(prose_view(text))
    evidence, seen = [], set()
    for dimension in DIMENSIONS:
        for raw_term in config["candidate_terms"].get(dimension, []):
            prefix = raw_term.endswith("*")
            term = raw_term[:-1] if prefix else raw_term
            if not term:
                continue
            suffix = r"[А-Яа-яЁёA-Za-z0-9-]*" if prefix else ""
            pattern = re.compile(r"(?<![А-Яа-яЁёA-Za-z0-9])" + re.escape(term) + suffix + r"(?![А-Яа-яЁёA-Za-z0-9])", re.IGNORECASE)
            for paragraph in paragraphs:
                for match in pattern.finditer(paragraph.text):
                    key = (dimension, paragraph.line, raw_term.casefold())
                    if key in seen:
                        continue
                    seen.add(key)
                    before = paragraph.text[max(0, match.start()-90):match.start()]
                    after = paragraph.text[match.end():match.end()+130]
                    evidence.append({
                        "id": f"E{len(evidence)+1:04d}", "dimension": dimension,
                        "candidate_term": raw_term, "line": paragraph.line,
                        "excerpt": paragraph.text[:420],
                        "match_context": (before + "⟦" + match.group() + "⟧" + after).strip(),
                        "review_note": "Словарный кандидат; не доказательство художественной реализации.",
                        "source_path": path
                    })
    return evidence

def validate_adjudication(data: dict[str, Any], evidence: list[dict[str, Any]], source_sha: str, config: dict[str, Any]) -> None:
    if data.get("schema_version") != "mercury-r-adjudication/1.0":
        raise ValueError("Unsupported adjudication schema_version.")
    if data.get("source_sha256") != source_sha:
        raise ValueError("Adjudication source SHA-256 does not match analyzed text.")
    scores = data.get("dimension_scores")
    if not isinstance(scores, dict) or set(scores) != set(DIMENSIONS):
        raise ValueError("dimension_scores must contain exactly the five dimensions.")
    allowed = {item["id"] for item in evidence}
    for dimension in DIMENSIONS:
        item = scores[dimension]
        rating = item.get("rating")
        if not isinstance(rating, int) or isinstance(rating, bool) or not 0 <= rating <= 5:
            raise ValueError(f"{dimension}.rating must be an integer from 0 to 5.")
        rationale = item.get("rationale")
        if not isinstance(rationale, str) or len(rationale.strip()) < 20:
            raise ValueError(f"{dimension}.rationale must contain at least 20 characters.")
        refs = item.get("evidence_ids", [])
        if not isinstance(refs, list) or any(ref not in allowed for ref in refs):
            raise ValueError(f"{dimension}.evidence_ids contains an unknown candidate ID.")
        if rating >= 3 and not refs:
            raise ValueError(f"{dimension}: ratings 3–5 require linked evidence.")
        if any(next(item for item in evidence if item["id"] == ref)["dimension"] != dimension for ref in refs):
            raise ValueError(f"{dimension}: evidence IDs must belong to the same dimension.")
    if data.get("layer") not in config["thresholds"]:
        raise ValueError("layer must be external, caesia, or fragment.")

def calculate_score(scores: dict[str, Any], weights: dict[str, int]) -> dict[str, Any]:
    contributions, total = {}, Decimal("0")
    for dimension in DIMENSIONS:
        rating = Decimal(str(scores[dimension]["rating"]))
        contribution = rating / Decimal(5) * Decimal(weights[dimension])
        contributions[dimension] = {"rating": int(rating), "weight": weights[dimension], "contribution": float(contribution)}
        total += contribution
    rounded = int(total.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return {"contributions": contributions, "score_exact": float(total), "score_percent": rounded}

def analyze(path: str, text: str, config: dict[str, Any], adjudication: dict[str, Any] | None = None) -> dict[str, Any]:
    source_sha = sha256_text(text)
    evidence = scan_evidence(path, text, config)
    result = {
        "schema_version": "mercury-r-report/1.0", "analyzer": "Mercury-R", "version": VERSION,
        "source": {"path": path, "sha256": source_sha, "characters": len(text)},
        "status": "HUMAN_REVIEW_REQUIRED", "evidence_candidates": evidence,
        "candidate_counts": {d: sum(x["dimension"] == d for x in evidence) for d in DIMENSIONS},
        "score": None, "threshold": None,
        "method": {"scanner": "deterministic_dictionary_candidates", "scoring": "human_adjudication_only",
                   "warning": "Candidate counts are not scores. No percentage is inferred by the scanner."}
    }
    if adjudication is not None:
        manual = adjudication.get("manual_evidence", [])
        if not isinstance(manual, list):
            raise ValueError("manual_evidence must be a list.")
        source_lines = text.splitlines()
        prose_lines = prose_view(text).splitlines()
        for index, item in enumerate(manual, 1):
            if not isinstance(item, dict):
                raise ValueError("Each manual evidence item must be an object.")
            dimension, line, excerpt = item.get("dimension"), item.get("line"), item.get("excerpt")
            if dimension not in DIMENSIONS or not isinstance(line, int) or not 1 <= line <= len(source_lines):
                raise ValueError("Each manual evidence item needs a valid dimension and 1-based line.")
            if (not isinstance(excerpt, str) or len(excerpt.strip()) < 8
                    or excerpt.strip() not in source_lines[line-1]
                    or excerpt.strip() not in prose_lines[line-1]):
                raise ValueError("Manual evidence excerpt must occur verbatim in prose on the stated source line.")
            evidence.append({
                "id": f"M{index:04d}", "dimension": dimension, "candidate_term": "manual",
                "line": line, "excerpt": excerpt.strip(), "match_context": excerpt.strip(),
                "review_note": "Ручное текстовое свидетельство, внесённое оценщиком.",
                "source_path": path
            })
        validate_adjudication(adjudication, evidence, source_sha, config)
        methods = adjudication.get("artistic_methods", [])
        if not isinstance(methods, list):
            raise ValueError("artistic_methods must be a list.")
        allowed_methods = set(config.get("artistic_methods", []))
        allowed_ids = {item["id"] for item in evidence}
        for method in methods:
            if not isinstance(method, dict) or method.get("method") not in allowed_methods:
                raise ValueError("Each artistic method must use a controlled method ID.")
            refs = method.get("evidence_ids", [])
            if not isinstance(refs, list) or not refs or any(ref not in allowed_ids for ref in refs):
                raise ValueError("Each artistic method needs at least one valid evidence ID.")
            if not isinstance(method.get("note"), str) or len(method["note"].strip()) < 8:
                raise ValueError("Each artistic method needs a short explanatory note.")
        layer = adjudication["layer"]
        score = calculate_score(adjudication["dimension_scores"], config["weights"])
        minimum = config["thresholds"][layer]
        result.update({"status": "HUMAN_ADJUDICATED", "layer": layer, "adjudication": adjudication,
                       "artistic_methods": methods, "score": score,
                       "threshold": {"minimum": minimum, "status": "PASS" if score["score_percent"] >= minimum else "BELOW_THRESHOLD"}})
    return result

def render_markdown(report: dict[str, Any]) -> str:
    lines = ["# Mercury-R — доказательный отчёт", "", f"Статус: {report['status']}",
             f"Источник: {report['source']['path']}", f"SHA-256: {report['source']['sha256']}", "",
             "> Совпадения — кандидаты для чтения, не баллы. Процент появляется только после пяти обоснованных оценок.", ""]
    if report["score"] is None:
        lines += ["## Оценка не рассчитана", "", "Сканер собрал места для проверки. Заполните adjudication JSON; не повышайте оценку за число совпадений.", ""]
    else:
        lines += [f"## Mercury-R: {report['score']['score_percent']}%",
                  f"Порог: {report['threshold']['minimum']}% · {report['threshold']['status']}", "",
                  "| Измерение | Балл | Вес | Вклад | Обоснование |", "|---|---:|---:|---:|---|"]
        for key, item in report["score"]["contributions"].items():
            rationale = report["adjudication"]["dimension_scores"][key]["rationale"].replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {key} | {item['rating']}/5 | {item['weight']}% | {item['contribution']:.1f} п.п. | {rationale} |")
        lines.append("")
        lines += ["## Использованные художественные методы", ""]
        if report.get("artistic_methods"):
            for method in report["artistic_methods"]:
                lines.append(f"- {method['method']}: {method['note']} (evidence: {', '.join(method['evidence_ids'])})")
        else:
            lines.append("Методы не размечены.")
        lines.append("")
    lines += ["## Кандидаты текстовых свидетельств", ""]
    if not report["evidence_candidates"]:
        lines.append("Словарных кандидатов не найдено. Это не доказывает отсутствия материала.")
    for item in report["evidence_candidates"]:
        lines += [f"### {item['id']} · {item['dimension']} · строка {item['line']}", f"> {item['excerpt']}", "",
                  f"Контекст совпадения: {item['match_context']}", ""]
    return "\n".join(lines)

def main() -> int:
    parser = argparse.ArgumentParser(description="Mercury-R evidence-first scoring")
    parser.add_argument("path", help="Markdown chapter or narrative-layer file")
    parser.add_argument("--layer", choices=("external", "caesia", "fragment"), default="external")
    parser.add_argument("--config", default="tools/mercury-t/config/mercury_r_rubric.json")
    parser.add_argument("--adjudication", help="human-reviewed JSON; source SHA must match")
    parser.add_argument("--output", default="tools/mercury-t/reports/mercury-r-report.json")
    parser.add_argument("--summary", default="tools/mercury-t/reports/mercury-r-report.md")
    args = parser.parse_args()
    source_path = Path(args.path)
    text = source_path.read_text(encoding="utf-8-sig")
    config = load_config(Path(args.config))
    adjudication = None
    if args.adjudication:
        adjudication = json.loads(Path(args.adjudication).read_text(encoding="utf-8"))
        if "layer" not in adjudication:
            adjudication["layer"] = args.layer
        elif adjudication["layer"] != args.layer:
            raise ValueError("CLI --layer must match adjudication JSON layer; refusing silent threshold mismatch.")
    report = analyze(source_path.as_posix(), text, config, adjudication)
    output, summary = Path(args.output), Path(args.summary)
    output.parent.mkdir(parents=True, exist_ok=True)
    summary.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown = render_markdown(report)
    summary.write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
