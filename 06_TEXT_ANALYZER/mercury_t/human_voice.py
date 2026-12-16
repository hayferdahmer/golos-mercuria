from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path

from .text_utils import discover_drafts

VERSION = "1.0.0"
SKIP_NAMES = {"README.md"}
WORD_RE = re.compile(r"[А-Яа-яЁёA-Za-z0-9]+(?:[-'][А-Яа-яЁёA-Za-z0-9]+)*")
CONTRAST_RE = re.compile(r"\bне\s+(?:просто|только|столько)\b[^.!?;\n]{0,180}?\b(?:а|но|сколько)\b", re.I)
FILLER_RE = re.compile(r"\b(?:важно отметить|следует отметить|стоит подчеркнуть|в целом|таким образом|в заключение|кроме того|в современном мире|играет ключевую роль|широкий спектр|является важным аспектом)\b", re.I)
EXPLANATION_RE = re.compile(r"^\s*(?:это означало|это значило|так он понял|так она поняла|именно поэтому|получалось, что|вот почему|в итоге|таким образом)\b", re.I)
NOMINAL_RE = re.compile(r"\b[А-Яа-яЁё-]{5,}(?:ация|яция|ение|ание|ирование|ировка|ость)\b", re.I)
TRIPLE_RE = re.compile(r"\b[^,.;:!?()\n]{1,45},\s*[^,.;:!?()\n]{1,45}\s+(?:и|а также)\s+[^,.;:!?()\n]{1,45}", re.I)


def discover_manuscripts(root: Path) -> list[Path]:
    found = []
    for chapter_dir in sorted(root.glob("02_CHAPTER_*")):
        for folder in ("draft", "clean"):
            base = chapter_dir / folder
            if base.exists():
                found.extend(p for p in sorted(base.rglob("*.md")) if p.name not in SKIP_NAMES)
    # Chapter IV has a canonical full build under 03_CHAPTER_04/draft.
    # Reuse the selector to exclude old full versions and individual scene fragments.
    root = root.resolve()
    for path in discover_drafts(str(root)):
        candidate = Path(path)
        try:
            relative = candidate.relative_to(root)
        except ValueError:
            continue
        if relative.parts and relative.parts[0].startswith("03_CHAPTER_"):
            found.append(candidate)
    return found


def visible_markdown(text: str) -> str:
    fence = chr(96) * 3
    text = re.sub(re.escape(fence) + r".*?" + re.escape(fence), "", text, flags=re.S)
    text = re.sub(r"~~~.*?~~~", "", text, flags=re.S)
    text = re.sub(r"\x60[^\x60]*\x60", "", text)
    return text


def paragraphs_with_lines(text: str) -> list[tuple[int, str]]:
    result, start, chunk = [], None, []
    for number, line in enumerate(text.splitlines(), 1):
        if line.strip():
            if start is None:
                start = number
            chunk.append(line.strip())
        elif chunk:
            result.append((start or number, "\n".join(chunk)))
            start, chunk = None, []
    if chunk:
        result.append((start or 1, "\n".join(chunk)))
    return result


def excerpt(text: str, limit: int = 260) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned if len(cleaned) <= limit else cleaned[:limit - 1].rstrip() + "…"


def finding(category: str, level: str, line: int, evidence: str, why: str) -> dict:
    return {"category": category, "level": level, "line": line, "evidence": excerpt(evidence), "why_review": why}


def analyze_text(path: str, raw: str) -> dict:
    text = visible_markdown(raw)
    paragraphs = paragraphs_with_lines(text)
    lines = text.splitlines()
    word_count = len(WORD_RE.findall(text))
    findings = []
    dialogue_lines = sum(bool(re.match(r"^\s*—\s*", line)) for line in lines)
    narrative_dashes, dialogue_inner_dashes = [], 0

    for line_no, line in enumerate(lines, 1):
        if re.match(r"^\s*—\s*", line):
            dialogue_inner_dashes += max(0, line.count("—") - 1)
        else:
            for match in re.finditer("—", line):
                narrative_dashes.append((line_no, match.start(), line))

    dash_rate = len(narrative_dashes) * 1000 / max(word_count, 1)
    for line_no, paragraph in paragraphs:
        narrative_paragraph = "\n".join(line for line in paragraph.split("\n") if not re.match(r"^\s*—\s*", line))
        count = narrative_paragraph.count("—")
        if count >= 2:
            findings.append(finding("DASH_CLUSTER", "REVIEW", line_no, paragraph,
                f"В одном авторском абзаце {count} длинных тире. Проверить функцию каждой паузы; не заменять автоматически."))
    if dash_rate >= 12:
        findings.append(finding("NARRATIVE_DASH_DENSITY", "PATTERN",
            narrative_dashes[0][0] if narrative_dashes else 1,
            f"{len(narrative_dashes)} повествовательных тире на {word_count} слов; {dash_rate:.1f} на 1000 слов.",
            "Высокая плотность — повод для отдельного чтения. Диалоговые тире исключены; автоматической замены нет."))

    contrasts, triples, fillers, explanations, nominalizations = [], [], [], [], []
    for line_no, line in enumerate(lines, 1):
        if re.match(r"^\s*(?:#|—)", line):
            continue
        contrasts.extend((line_no, m.group()) for m in CONTRAST_RE.finditer(line))
        triples.extend((line_no, m.group()) for m in TRIPLE_RE.finditer(line))
        fillers.extend((line_no, m.group()) for m in FILLER_RE.finditer(line))
        if EXPLANATION_RE.search(line):
            explanations.append((line_no, line))
        nominalizations.extend((line_no, m.group()) for m in NOMINAL_RE.finditer(line))

    for line_no, phrase in contrasts:
        findings.append(finding("CONTRAST_TEMPLATE", "REVIEW", line_no, phrase,
            "Проверить, выражает ли противопоставление реальную мысль или автоматически придаёт фразе значительность."))
    def is_compact_list(phrase: str) -> bool:
        if re.search(r"\bно\s+и\b", phrase, re.I):
            return False
        parts = re.split(r",\s*|\s+(?:и|а также)\s+", phrase, flags=re.I)
        if len(parts) != 3:
            return False
        for part in parts:
            tokens = WORD_RE.findall(part)
            if not tokens or len(tokens) > 3:
                return False
            if re.search(r"\b[А-Яа-яЁё]+(?:ит|ут|ют|ал|ала|али|ил|ила|или|ает|яют|ел|ела|ели|ёл|ёла|ёли|лся|лась|лись)\b", part, re.I):
                return False
        return True

    triples = [(line_no, phrase) for line_no, phrase in triples if is_compact_list(phrase)]
    triple_rate = len(triples) * 1000 / max(word_count, 1)
    if len(triples) >= 3 and triple_rate >= 0.5:
        for line_no, phrase in triples[:12]:
            findings.append(finding("TRIADIC_LIST", "REVIEW", line_no, phrase,
                "Тройка сама по себе нормальна. Проверить накопление одинаковых перечислений и необходимость каждого элемента."))
    for line_no, phrase in fillers:
        findings.append(finding("METADISCOURSE_FILLER", "REVIEW", line_no, phrase,
            "Проверить, несёт ли вводная формула смысл и принадлежит ли она голосу персонажа."))
    for line_no, line in explanations:
        findings.append(finding("EXPLANATORY_WRAPUP", "REVIEW", line_no, line,
            "Проверить, не объясняет ли предложение вывод, уже показанный действием или репликой."))

    nominal_rate = len(nominalizations) * 1000 / max(word_count, 1)
    if nominal_rate >= 18:
        findings.append(finding("NOMINALIZATION_DENSITY", "PATTERN",
            nominalizations[0][0] if nominalizations else 1,
            f"{len(nominalizations)} кандидатов на {word_count} слов; {nominal_rate:.1f} на 1000. Примеры: {', '.join(x[1] for x in nominalizations[:12])}",
            "Морфологическая эвристика. Проверить, не заменяют ли существительные простые действия; профессиональный язык не вычищать."))

    starts = {}
    for line_no, paragraph in paragraphs:
        tokens = WORD_RE.findall(paragraph.casefold())
        if len(tokens) >= 4:
            starts.setdefault(" ".join(tokens[:3]), []).append(line_no)
    for key, positions in starts.items():
        if len(positions) >= 3:
            findings.append(finding("REPEATED_PARAGRAPH_OPENING", "PATTERN", positions[0],
                f"Начало «{key}» повторяется в строках {', '.join(map(str, positions[:8]))}.",
                "Проверить ритм соседних сцен. Повтор может быть намеренным мотивом."))

    lengths = [len(p) for _, p in paragraphs if len(p) >= 35]
    uniform_windows = 0
    if len(lengths) >= 8:
        for i in range(len(lengths) - 5):
            window = lengths[i:i + 6]
            mean = statistics.mean(window)
            if mean and statistics.pstdev(window) / mean <= 0.18:
                uniform_windows += 1
    if uniform_windows:
        findings.append(finding("PARAGRAPH_RHYTHM_UNIFORMITY", "PATTERN", 1,
            f"{uniform_windows} окон из 6 соседних абзацев имеют коэффициент вариации длины ≤ 0.18.",
            "Статистика не видит функцию абзацев. Не дробить и не удлинять их ради искусственного разброса."))

    counts = {}
    for item in findings:
        counts[item["category"]] = counts.get(item["category"], 0) + 1
    return {
        "path": path, "words": word_count, "paragraphs": len(paragraphs),
        "dialogue_lines": dialogue_lines, "dialogue_inner_dashes": dialogue_inner_dashes,
        "narrative_dashes": len(narrative_dashes), "narrative_dash_per_1000_words": round(dash_rate, 2),
        "contrast_patterns": len(contrasts), "triadic_lists": len(triples),
        "metadiscourse_fillers": len(fillers), "explanatory_openings": len(explanations),
        "nominalization_candidates": len(nominalizations), "findings_by_category": counts,
        "findings": findings,
    }


def render_markdown(result: dict) -> str:
    lines = [
        "# Mercury T | Human Voice — редакторский отчёт", "",
        f"**Версия:** {result['version']}  ",
        f"**Режим:** {result['mode']}  ",
        f"**Файлов:** {len(result['files'])} · **Слов:** {result['total_words']} · **Сигналов:** {result['finding_count']}", "",
        "> Это не детектор ИИ. Анализатор не определяет происхождение текста и не оценивает «человечность». Он показывает повторяемые конструкции для ручной проверки. Рукопись не изменяется.", "",
    ]
    if not result["files"]:
        lines.append("Художественные файлы не найдены.")
    for item in result["files"]:
        lines += [
            f"## {item['path']}", "",
            f"**Объём:** {item['words']} слов · {item['paragraphs']} абзацев · {item['dialogue_lines']} диалоговых строк",
            f"**Тире:** {item['narrative_dashes']} в повествовании ({item['narrative_dash_per_1000_words']} на 1000 слов); {item['dialogue_inner_dashes']} внутри диалоговых строк. Тире в начале реплики не учитываются.",
            f"**Паттерны:** противопоставления — {item['contrast_patterns']}; тройные перечисления — {item['triadic_lists']}; вводные формулы — {item['metadiscourse_fillers']}; объясняющие заходы — {item['explanatory_openings']}; существительные-кандидаты — {item['nominalization_candidates']}.", "",
        ]
        for f in item["findings"]:
            lines += [f"### {f['category']} · {f['level']} · строка {f['line']}", f"> {f['evidence']}", "", f["why_review"], ""]
        if not item["findings"]:
            lines.append("Сигналов по текущим эвристикам нет. Это не сертификат качества.")
    lines += [
        "## Ограничения", "",
        "- Пунктуационные и риторические приёмы не доказывают машинное происхождение.",
        "- Тройки, тире, противопоставления и номинализации встречаются в хорошей прозе и могут быть необходимы.",
        "- Анализатор не понимает подтекст, ритм чтения, голос персонажа и авторское намерение.",
        "- Все сигналы требуют ручной классификации: исправить, оставить или отметить как ложное срабатывание.",
        "- Нет автоматических замен, коммитов, блокировок и баллов «человечности».", "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Mercury T | Human Voice — deterministic prose diagnostics")
    parser.add_argument("--root", default=".")
    parser.add_argument("--output", default="06_TEXT_ANALYZER/reports/human-voice-report.json")
    parser.add_argument("--summary", default="06_TEXT_ANALYZER/reports/human-voice-report.md")
    args = parser.parse_args()
    unique_documents = {}
    for path in discover_manuscripts(Path(args.root)):
        try:
            raw = path.read_text(encoding="utf-8-sig")
        except OSError:
            continue
        import hashlib
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        previous = unique_documents.get(digest)
        if previous is None or (path.parent.name == "clean" and previous[0].parent.name != "clean"):
            unique_documents[digest] = (path, raw)
    files = [analyze_text(path.as_posix(), raw) for path, raw in unique_documents.values()]
    result = {
        "schema_version": "1.0", "analyzer": "Mercury T | Human Voice", "version": VERSION,
        "mode": "deterministic_stdlib_no_llm", "total_words": sum(x["words"] for x in files),
        "finding_count": sum(len(x["findings"]) for x in files), "files": files,
        "disclaimer": "Не определяет происхождение текста. Не изменяет рукопись. Сигналы требуют ручной проверки.",
    }
    output, summary = Path(args.output), Path(args.summary)
    output.parent.mkdir(parents=True, exist_ok=True)
    summary.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown = render_markdown(result)
    summary.write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
