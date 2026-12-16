from __future__ import annotations

import argparse
import json
from pathlib import Path

from .psycho_rules import analyze_corpus, load_psycho_rules
from .psycho_knowledge import DEFAULT_KNOWLEDGE_DIR, enrich_report_with_knowledge, load_knowledge_bundle
from .story_bible import analyze_story_bible, load_story_bible, render_story_intelligence
from .text_utils import discover_drafts
from .promise_ledger import analyze_promise_ledger
from .combined_analysis import analyze_scene_combinations
from .reader_feedback import summarize_reader_feedback

VERSION = "1.3.0"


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
                for recommendation in finding.get("knowledge", []):
                    lines += [
                        f"**Psycho Lab · {recommendation['mechanism']}** · уровень источников: {recommendation['evidence_level']}",
                        recommendation["interpretation"],
                    ]
                    if recommendation.get("editor_questions"):
                        lines.append("Вопросы автору: " + " / ".join(recommendation["editor_questions"][:3]))
                    if recommendation.get("techniques"):
                        lines.append("Приёмы: " + "; ".join(item["name"] for item in recommendation["techniques"]))
                    if recommendation.get("cautions"):
                        lines.append("Ограничения: " + " / ".join(recommendation["cautions"][:2]))
                    if recommendation.get("references"):
                        lines.append("Источники: " + "; ".join(
                            f"[{item['title']} ({item.get('year') or 'б. д.'})]({item['url']})" if item.get("url")
                            else f"{item['title']} ({item.get('year') or 'б. д.'})"
                            for item in recommendation["references"]
                        ))
                    lines.append("")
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
        "## Mercury Psycho Lab", "",
        f"- Механизмов в библиотеке: {result.get('knowledge_base', {}).get('mechanisms', 0)}",
        f"- Литературных техник: {result.get('knowledge_base', {}).get('techniques', 0)}",
        f"- Научных и теоретических источников: {result.get('knowledge_base', {}).get('references', 0)}",
        f"- Концепций НЛП/риторики для критического разбора: {result.get('knowledge_base', {}).get('nlp_concepts', 0)}",
        "- Карточки в анализе — контекстные редакторские ориентиры, а не рекомендации по гарантированному воздействию.", "",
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
    for item in result["files"]:
        combined = item.get("combined_analysis", {})
        lines += ["", f"### Сочетания сигналов: {item['path']}", ""]
        for scene in combined.get("scenes", []):
            if scene["interactions"]:
                lines.append(f"- **{scene['scene_title']}**: " + "; ".join(x["editorial_hypothesis"] for x in scene["interactions"]))
        lines.append("Сочетания — редакторские гипотезы, не числовая оценка воздействия.")
    ledger = result.get("promise_ledger", {})
    lines += ["", "## Promise Ledger", "",
        f"- Зарегистрированных обещаний: {ledger.get('registered_promises', 0)}",
        f"- Кандидатов на ручную проверку: {ledger.get('review_candidates', 0)}",
        "- Статусы обещаний остаются под контролем автора.", ""]
    for promise in ledger.get("promises", []):
        lines.append(f"- **{promise['title']}** · статус: {promise['status']} · первое совпадение: {promise['first_detected_appearance'] or 'не найдено'} · callbacks: {promise['callback_count_after_first_appearance']}")
    feedback = result.get("reader_feedback", {})
    lines += ["", "## Reader Feedback", "",
        f"- Статус: {feedback.get('status', 'NO_DATA')}",
        f"- Ответов для агрегирования: {feedback.get('total_eligible_responses', 0)}",
        "- Сопоставление описательное и не доказывает причинность.", ""]
    for item in feedback.get("scenes", []):
        lines.append(f"- **{item['scene_key']}**: {item['responses']} ответов; продолжить хотели {item['wanted_to_continue']}; средняя вовлечённость: {item['mean_engagement_1_to_5']}; сигналы: {', '.join(item['automatic_signal_kinds']) or 'нет подтверждённых'}")
    if result.get("story_intelligence"):
        lines += ["", render_story_intelligence(result["story_intelligence"])]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Mercury T | Psycho — cross-section and cross-chapter engagement diagnostics")
    parser.add_argument("paths", nargs="*", help="Markdown manuscript files")
    parser.add_argument("--discover-drafts", action="store_true", help="scan manuscript/chapters/*/draft recursively; chapter 04 uses only the latest full draft")
    parser.add_argument("--root", default=".")
    parser.add_argument("--rules", default="tools/mercury-t/config/psycho_rules.json")
    parser.add_argument("--story-bible", default="tools/mercury-t/config/story_bible.json", help="author-controlled canon and reader-memory registry")
    parser.add_argument("--knowledge-dir", default=str(DEFAULT_KNOWLEDGE_DIR), help="Mercury Psycho Lab knowledge directory")
    parser.add_argument("--reader-feedback", default=None, help="Optional JSON file containing consented pseudonymous reader responses")
    parser.add_argument("--output", default="tools/mercury-t/reports/psycho-report.json")
    parser.add_argument("--summary", default="tools/mercury-t/reports/psycho-report.md")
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
    knowledge = load_knowledge_bundle(Path(args.knowledge_dir))
    for file_report in corpus["files"]:
        enrich_report_with_knowledge(file_report, knowledge)
        file_report["combined_analysis"] = analyze_scene_combinations(file_report)
    story_bible = load_story_bible(Path(args.story_bible))
    feedback_records = []
    if args.reader_feedback:
        feedback_path = Path(args.reader_feedback)
        if feedback_path.is_file():
            feedback_data = json.loads(feedback_path.read_text(encoding="utf-8-sig"))
            feedback_records = feedback_data.get("responses", []) if isinstance(feedback_data, dict) else feedback_data
    reader_feedback = summarize_reader_feedback(feedback_records, corpus["files"])
    result = {
        "schema_version": "1.1", "analyzer": "Mercury T", "version": VERSION,
        "mode": "deterministic_structural_heuristics_no_llm",
        "status": "COMPLETED" if documents else "NEUTRAL",
        **corpus,
        "knowledge_base": {
            "name": "Mercury Psycho Lab", "version": "1.0",
            "mechanisms": len(knowledge["mechanism_index"]),
            "techniques": len(knowledge["technique_index"]),
            "references": len(knowledge["reference_index"]),
            "nlp_concepts": len(knowledge["nlp"]["concepts"]),
            "evidence_levels": len(knowledge["evidence_levels"]["levels"]),
            "disclaimer": "Редакторские ориентиры, не измерение читательского эффекта."
        },
        "story_intelligence": analyze_story_bible(documents, story_bible),
        "promise_ledger": analyze_promise_ledger(documents, story_bible),
        "reader_feedback": reader_feedback,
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
