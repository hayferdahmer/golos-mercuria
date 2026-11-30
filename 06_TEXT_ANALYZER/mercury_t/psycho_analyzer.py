from __future__ import annotations

import argparse
import json
from pathlib import Path

from .psycho_rules import analyze_engagement, load_psycho_rules


def render_markdown(result: dict) -> str:
    lines = [
        "# Mercury T | Psycho — отчёт вовлечённости",
        "",
        f"**Режим:** {result['mode']}",
        f"**Статус:** {result['status']}",
        "",
        "> Отчёт выявляет текстовые признаки потенциальной вовлечённости. Он не измеряет подсознательное воздействие и не предсказывает реакцию реального читателя.",
        "> Все замечания — гипотезы для авторской проверки. Бот не переписывает текст и не требует добавлять приёмы механически.",
        "",
    ]
    if not result["files"]:
        lines.append("Анализируемые Markdown-файлы не найдены.")
    for item in result["files"]:
        lines += [
            f"## {item['path']}",
            "",
            f"**Объём:** {item['metrics']['words']} слов · {item['metrics']['paragraphs']} абзацев · {item['metrics']['sentences']} предложений",
            "",
            "### Карта вовлечения",
            "",
            "| Направление | Статус | Наблюдение |",
            "|---|---|---|",
        ]
        for axis in item["axes"]:
            lines.append(f"| {axis['name']} | **{axis['status']}** | {axis['summary']} |")
        lines += ["", "### Диагностические сигналы", ""]
        if not item["findings"]:
            lines.append("По текущим правилам выраженных сигналов не найдено. Это не доказывает ни наличие, ни отсутствие сильного читательского эффекта.")
        for finding in item["findings"]:
            lines += [
                f"#### {finding['kind']} · строка {finding['line']} · {finding['confidence']}",
                f"> {finding['evidence']}",
                "",
                finding["message"],
                "",
            ]
        lines += [
            "### Вопросы редактору",
            "",
            "- Возникает ли у читателя конкретный вопрос, на который хочется получить ответ?",
            "- Меняется ли положение героя или наше понимание происходящего к концу сцены?",
            "- Есть ли у сцены эмоциональная цена, а не только информация?",
            "- Получает ли читатель хотя бы одну частичную награду до следующей интриги?",
            "- Есть ли детали, смысл которых может измениться при перечитывании?",
            "",
        ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Mercury T | Psycho — deterministic engagement diagnostics")
    parser.add_argument("paths", nargs="*", help="Markdown files to analyze")
    parser.add_argument("--rules", default="06_TEXT_ANALYZER/config/psycho_rules.json")
    parser.add_argument("--output", default="06_TEXT_ANALYZER/psycho-report.json")
    parser.add_argument("--summary", default="06_TEXT_ANALYZER/psycho-report.md")
    args = parser.parse_args()

    rules = load_psycho_rules(Path(args.rules))
    reports = []
    for raw in args.paths:
        path = Path(raw)
        if path.is_file() and path.suffix.lower() == ".md":
            reports.append(analyze_engagement(path.as_posix(), path.read_text(encoding="utf-8"), rules))

    result = {
        "schema_version": "1.0",
        "analyzer": "Mercury T | Psycho",
        "version": "0.1.0",
        "mode": "deterministic_heuristics_no_llm",
        "status": "COMPLETED" if reports else "NEUTRAL",
        "files": reports,
        "limitations": [
            "Не измеряет подсознательное воздействие, удовольствие, зависимость или вероятность дочитать книгу.",
            "Не присваивает балл психологической силы и не подменяет читательское тестирование.",
            "Лексические и структурные признаки требуют проверки в контексте.",
            "Не изменяет исходные файлы."
        ]
    }
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.summary).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown = render_markdown(result)
    Path(args.summary).write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
