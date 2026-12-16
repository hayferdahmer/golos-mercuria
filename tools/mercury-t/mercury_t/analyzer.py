from __future__ import annotations

import argparse
import json
from pathlib import Path

from .rules import analyze_corpus, load_rules
from .story_bible import analyze_story_bible, load_story_bible, render_story_intelligence
from .text_utils import discover_drafts

VERSION = "2.0.0"


def render_markdown(result: dict) -> str:
    lines = [
        "# Mercury T — отчёт технической и стилистической диагностики", "",
        f"**Версия:** {result['version']}  ",
        f"**Режим:** {result['mode']}  ",
        f"**Статус:** {result['status']}", "",
        "> Анализатор ищет проверяемые текстовые паттерны, а не определяет художественную ценность. Предупреждение — повод перечитать место, не приказ исправить.",
        "> Исходные файлы не изменяются. Человечность, уникальность и грамматическая корректность целиком не оцениваются.", "",
    ]
    if not result["files"]:
        lines.append("Черновики не найдены.")
    lines += [
        f"**В корпусе:** {result['corpus_metrics']['files']} файлов · {result['corpus_metrics']['words']} слов · "
        f"{len(result['cross_file_repeated_sentences'])} повторяющихся предложений между файлами · "
        f"{len(result['cross_file_watchlist'])} повторов watchlist между файлами", ""
    ]
    for item in result["files"]:
        metrics = item["metrics"]
        lines += [
            f"## {item['path']}", "",
            f"**Объём:** {metrics['words']} слов · {metrics['sentences']} предложений · {metrics['paragraphs']} абзацев",
            f"**Диалог:** {metrics['dialogue_lines']} реплик/строк · доля слов в репликах {metrics['dialogue_word_share']:.1%}",
            f"**Средняя длина предложения:** {metrics['mean_sentence_words']} слова · максимум {metrics['longest_sentence_words']}", "",
            f"**Сигналов для проверки:** {len(item['findings'])}", ""
        ]
        if not item["findings"]:
            lines.append("Механических сигналов по текущим правилам не обнаружено. Это не сертификат безошибочности.")
        for finding in item["findings"]:
            lines += [
                f"### {finding['category']} · строка {finding['line']} · уверенность: {finding['confidence']}",
                f"> {finding['evidence']}", "", finding["message"], ""
            ]
    if result["cross_file_repeated_sentences"]:
        lines += ["## Одинаковые предложения в разных файлах", ""]
        for item in result["cross_file_repeated_sentences"]:
            locations = ", ".join(f"{loc['path']}:{loc['line']}" for loc in item["locations"])
            lines.append(f"- **{item['normalized']}** — {locations}. {item['message']}")
        lines.append("")
    if result["cross_file_watchlist"]:
        lines += ["## Повторы фраз watchlist между файлами", ""]
        for item in result["cross_file_watchlist"]:
            lines.append(f"- **{item['phrase']}** — {', '.join(item['files'])}")
        lines.append("")
    lines += [
        "## Ограничения метода", "",
        "- Анализ русского языка выполняется без морфологического словаря и внешнего NLP; разные падежные/видовые формы могут не объединяться.",
        "- Эвристики не определяют грамматические ошибки, авторскую намеренность или голос персонажа.",
        "- Кодовые блоки, заголовки и рабочие заметки исключаются из анализа; исходный Markdown остаётся нетронутым.",
        "- Не существует машинного балла человечности или уникальности в этом модуле.", ""
    ]
    if result.get("story_intelligence"):
        lines += ["", render_story_intelligence(result["story_intelligence"])]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Mercury T — conservative deterministic manuscript diagnostics")
    parser.add_argument("paths", nargs="*", help="Markdown files")
    parser.add_argument("--discover-drafts", action="store_true", help="scan manuscript/chapters/*/draft recursively; chapter 04 uses only the latest full draft")
    parser.add_argument("--root", default=".", help="repository root used by --discover-drafts")
    parser.add_argument("--rules", default="tools/mercury-t/config/rules.json")
    parser.add_argument("--story-bible", default="tools/mercury-t/config/story_bible.json", help="author-controlled canon and reader-memory registry")
    parser.add_argument("--output", default="tools/mercury-t/reports/mercury-t-report.json")
    parser.add_argument("--summary", default="tools/mercury-t/reports/mercury-t-report.md")
    args = parser.parse_args()

    paths = list(args.paths)
    if args.discover_drafts:
        paths.extend(discover_drafts(args.root))
    paths = list(dict.fromkeys(paths))
    rules = load_rules(Path(args.rules))
    documents = []
    missing = []
    for raw in paths:
        path = Path(raw)
        if not path.is_file() or path.suffix.casefold() != ".md":
            missing.append(raw)
            continue
        documents.append((path.as_posix(), path.read_text(encoding="utf-8-sig")))
    corpus = analyze_corpus(documents, rules)
    result = {
        "schema_version": "1.0",
        "analyzer": "Mercury T",
        "version": VERSION,
        "mode": "deterministic_stdlib_no_llm",
        "status": "COMPLETED" if documents else "NEUTRAL",
        **corpus,
        "story_intelligence": analyze_story_bible(documents, load_story_bible(Path(args.story_bible))),
        "missing_inputs": missing,
        "disclaimer": "Сигналы не являются ошибками по умолчанию. Нет автоматического исправления, оценки человечности или уникальности.",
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
