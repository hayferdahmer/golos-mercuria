from __future__ import annotations
import argparse, json, re, statistics, sys
from collections import Counter
from pathlib import Path
from .rules import load_rules, analyze_text

def main() -> int:
    parser = argparse.ArgumentParser(description="Mercury T deterministic text analyzer")
    parser.add_argument("paths", nargs="*", help="Markdown files to analyze")
    parser.add_argument("--rules", default="06_TEXT_ANALYZER/config/rules.json")
    parser.add_argument("--output", default="mercury-t-report.json")
    parser.add_argument("--summary", default="mercury-t-report.md")
    args = parser.parse_args()
    rules = load_rules(Path(args.rules))
    reports = []
    for raw in args.paths:
        path = Path(raw)
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        reports.append(analyze_text(path.as_posix(), text, rules))
    result = {
        "schema_version": "1.0",
        "analyzer": "Mercury T",
        "version": "0.1.0",
        "mode": "deterministic_no_llm",
        "status": "COMPLETED" if reports else "NEUTRAL",
        "files": reports,
        "disclaimer": "Человечность и художественная уникальность не измеряются этим алгоритмом. Числовые баллы не генерируются."
    }
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(args.summary).write_text(render_markdown(result), encoding="utf-8")
    print(render_markdown(result))
    return 0

def render_markdown(result: dict) -> str:
    lines = ["# Mercury T — отчёт анализа", "", f"**Режим:** без LLM, детерминированные проверки  ", f"**Статус:** {result['status']}", ""]
    lines += ["> Это диагностические сигналы, а не автоматический литературный вердикт. Бот не исправляет текст и не присваивает баллы человечности/уникальности.", ""]
    if not result["files"]:
        lines += ["Анализируемые Markdown-файлы не найдены."]
    for item in result["files"]:
        lines += [f"## {item['path']}", f"- Слова: {item['metrics']['words']}", f"- Предложения: {item['metrics']['sentences']}", f"- Абзацы: {item['metrics']['paragraphs']}", f"- Реплики/строки диалога: {item['metrics']['dialogue_lines']}", f"- Найдено сигналов: {len(item['findings'])}", ""]
        if item["findings"]:
            for f in item["findings"]:
                lines += [f"### {f['severity']} · {f['category']} · строка {f['line']}", f"> {f['evidence']}", f"", f"{f['message']}", f"Уверенность: {f['confidence']}. Это повод проверить контекст, а не команда переписывать фрагмент.", ""]
        else:
            lines += ["Явных механических сигналов по текущим правилам не найдено.", ""]
        lines += ["**Сильные стороны:** автоматический анализатор не оценивает художественную силу; здесь намеренно нет формальной похвалы.", ""]
    return "\n".join(lines)

if __name__ == "__main__":
    raise SystemExit(main())
