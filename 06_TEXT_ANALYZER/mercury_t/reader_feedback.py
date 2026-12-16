from __future__ import annotations
from collections import defaultdict

def summarize_reader_feedback(records: list[dict], file_reports: list[dict] | None = None) -> dict:
    """Aggregate consented pseudonymous reader reactions and align them with scene diagnostics."""
    grouped = defaultdict(list)
    for record in records:
        if isinstance(record, dict) and record.get("consent_for_aggregate") is True and record.get("scene_key"):
            grouped[str(record["scene_key"])].append(record)
    automatic = {}
    for report in file_reports or []:
        for scene in report.get("scenes", []):
            key = f"{report.get('path', '')}#{scene.get('id', '')}"
            automatic[key] = [f.get("kind") for f in scene.get("findings", [])
                              if f.get("confidence") in {"средняя", "высокая"}]
    summaries = []
    for key, items in sorted(grouped.items()):
        scores = [x["engagement_1_to_5"] for x in items
                  if isinstance(x.get("engagement_1_to_5"), int) and 1 <= x["engagement_1_to_5"] <= 5]
        questions = [q for x in items for q in x.get("remembered_questions", [])
                     if isinstance(q, str) and q.strip()]
        summaries.append({
            "scene_key": key, "responses": len(items),
            "wanted_to_continue": sum(x.get("wanted_to_continue") is True for x in items),
            "reported_stop_points": sum(bool(x.get("stop_point")) for x in items),
            "mean_engagement_1_to_5": round(sum(scores) / len(scores), 2) if scores else None,
            "reread_interest_yes": sum(x.get("reread_interest") == "yes" for x in items),
            "reread_interest_unsure": sum(x.get("reread_interest") == "unsure" for x in items),
            "remembered_questions": questions[:20],
            "automatic_signal_kinds": automatic.get(key, []),
            "comparison_note": "Описательное сопоставление; выборка и текстовые сигналы не позволяют делать причинные выводы."
        })
    return {
        "status": "AVAILABLE" if summaries else "NO_DATA",
        "scenes_with_reader_data": len(summaries),
        "total_eligible_responses": sum(x["responses"] for x in summaries),
        "scenes": summaries,
        "privacy": "Use pseudonymous reader IDs; do not collect names, contact details, or sensitive personal data.",
        "limitations": [
            "Самоотбор участников и размер выборки могут искажать результаты.",
            "Отзывы описывают конкретную группу, а не всех потенциальных покупателей.",
            "Совпадение сигнала и реакции не доказывает причинность."
        ]
    }
