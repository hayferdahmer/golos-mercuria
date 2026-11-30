from __future__ import annotations

import argparse
import json
from pathlib import Path

from .psycho_rules import analyze_corpus, load_psycho_rules
from .story_bible import analyze_story_bible, load_story_bible, render_story_intelligence
from .text_utils import discover_drafts

VERSION = "1.1.0"


def render_markdown(result: dict) -> str:
    lines = [
        "# Mercury T | Psycho — карта читательской вовлечённости", "",
        f"**Версия:** {result['version']}  ",
        f"**Режим:** {result['mode']}  ",
        f"**Статус:** {result['status']}", "",
        "> Это диагностика потенциальных литературных механизмов, а не измерение подсознательного воздействия или прогноз дочитывания.",
        "> Бот не пишет текст за автора, не требует клиффхэнгеров и не меняет исходные файлы. Все выводы — гипотезы для проверки чтением.", "",
        "## Сводка корпуса", "",
        f"- Файлов: {result['corpus_metrics']['files']}",
        f"- Слов: {result['corpus_metrics']['words']}",
        f"- Структурных разделов: {result['corpus_metrics']['sections']}",
        f"- Сквозных мотивов-кандидатов: {len(result['cross_file_echoes'])}",
        f"- Кандидатов отложенных возвратов: {len(result['candidate_callbacks'])}", ""
    ]
    for item in result["files"]:
        metrics = item["metrics"]
        lines += [
            f"## {item['path']}", "",
            f"**Объём:** {metrics['words']} слов · {metrics['paragraphs']} абзацев · {metrics['sentences']} предложений · {metrics['sections']} структурных разделов", "",
            "### Карта вовлечения", "", "| Направление | Статус | Наблюдение |", "|---|---|---|"
        ]
        for axis in item["axes"]:
            lines.append(f"| {axis['name']} | **{axis['status']}** | {axis['observation']} |")
        lines += ["", "### Анализ разделов", ""]
        for scene in item["scenes"]:
            scene_metrics = scene["metrics"]
            lines += [
                f"#### {scene['title']} · строка {scene['start_line']}",
                f"{scene_metrics['words']} слов · {scene_metrics['paragraphs']} абзацев · {scene_metrics['sentences']} предложений · средняя длина {scene_metrics['mean_sentence_words']} слова", ""
            ]
            for finding in scene["findings"]:
                lines += [
                    f"**{finding['kind']}** · строка {finding['line']} · уверенность: {finding['confidence']}",
                    f"> {finding['evidence']}", "", finding["message"], ""
                ]
            if scene["open_loops"]:
                lines.append("**Возможные открытые петли:**")
                for loop in scene["open_loops"]:
                    lines.append(f"- Строка {loop['line']}: {loop['text']}")
                lines.append("")
        if item["corpus_findings"]:
            lines += ["### Сквозные мотивы-кандидаты внутри файла", ""]
            for finding in item["corpus_findings"]:
                lines.append(f"- **{finding['evidence']}** — {finding['message']}")
            lines.append("")
    if result["cross_file_echoes"]:
        lines += ["## Возвращающиеся детали между файлами", ""]
        for echo in result["cross_file_echoes"]:
            lines.append(f"- **{echo['motif']}** — {', '.join(echo['files'])}. {echo['message']}")
        lines.append("")
    if result["candidate_callbacks"]:
        lines += ["## Возможные отложенные возвраты", ""]
        for callback in result["candidate_callbacks"]:
            lines.append(f"- **{callback['anchor']}**: {callback['opened_in']} → {callback['returned_in']}. {callback['message']}")
        lines.append("")
    lines += [
        "## Читательская проверка", "",
        "Автоматический отчёт не заменяет тестовых читателей. Для проверки конкретного фрагмента фиксируйте: где читатель захотел продолжить; где захотел остановиться; какой вопрос запомнил; какую деталь вспомнил спустя время; захотел ли перечитать и почему.", "",
        "## Ограничения", ""
    ]
    for limitation in result["limitations"]:
        lines.append(f"- {limitation}")
    lines += [
        "- Словари и точные совпадения не распознают сарказм, метафору, подтекст, синонимы и сложные грамматические формы.",
        "- Структурный раздел Markdown не всегда совпадает с художественной сценой; при отсутствии разделителей анализируется глава/файл целиком.",
        "- Никаких числовых коэффициентов «зависимости», психологической силы или вероятности дочитывания не рассчитывается.", ""
    ]
    if result.get("story_intelligence"):
        lines += ["", render_story_intelligence(result["story_intelligence"])]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Mercury T | Psycho — cross-section and cross-chapter engagement diagnostics")
    parser.add_argument("paths", nargs="*", help="Markdown manuscript files")
    parser.add_argument("--discover-drafts", action="store_true", help="scan 02_CHAPTER_*/draft recursively")
    parser.add_argument("--root", default=".")
    parser.add_argument("--rules", default="06_TEXT_ANALYZER/config/psycho_rules.json")
    parser.add_argument("--story-bible", default="06_TEXT_ANALYZER/config/story_bible.json", help="author-controlled canon and reader-memory registry")
    parser.add_argument("--output", default="06_TEXT_ANALYZER/reports/psycho-report.json")
    parser.add_argument("--summary", default="06_TEXT_ANALYZER/reports/psycho-report.md")
    args = parser.parse_args()

    paths = list(dict.fromkeys(list(args.paths) + (discover_drafts(args.root) if args.discover_drafts else [])))
    rules = load_psycho_rules(Path(args.rules))
    documents = []
    missing = []
    for raw in paths:
        path = Path(raw)
        if path.is_file() and path.suffix.casefold() == ".md":
            documents.append((path.as_posix(), path.read_text(encoding="utf-8-sig")))
        else:
            missing.append(raw)
    corpus = analyze_corpus(documents, rules)
    result = {
        "schema_version": "1.0", "analyzer": "Mercury T | Psycho", "version": VERSION,
        "mode": "deterministic_structural_heuristics_no_llm",
        "status": "COMPLETED" if documents else "NEUTRAL",
        **corpus,
        "story_intelligence": analyze_story_bible(documents, load_story_bible(Path(args.story_bible))),
        "missing_inputs": missing,
        "limitations": [
            "Не измеряет подсознательное воздействие, удовольствие, зависимость или вероятность дочитать.",
            "Не подменяет реальных читателей и не распознаёт подтекст с человеческой надёжностью.",
            "Не изменяет исходные файлы; все предупреждения требуют авторской проверки."
        ],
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
