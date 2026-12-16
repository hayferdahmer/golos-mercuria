from __future__ import annotations
from itertools import combinations

MECHANISM_BY_FINDING = {
    "open_loops": "curiosity", "stakes": "consequence", "scene_turn": "agency_change",
    "emotional_transition": "affect_shift", "motif_echoes": "memory_callback",
    "promise_payoff_balance": "payoff", "ending_impulse": "continuation_cue"
}
INTERACTION_NOTES = {
    frozenset({"curiosity", "consequence"}): "Открытый вопрос соседствует с маркерами цены или последствий. Проверьте связь неизвестного с тем, что поставлено на карту.",
    frozenset({"curiosity", "memory_callback"}): "Вопрос сочетается с повторяющейся деталью. Проверьте, меняет ли возврат детали понимание вопроса.",
    frozenset({"agency_change", "affect_shift"}): "Маркеры изменения действия и эмоционального перехода встречаются вместе. Проверьте причинную связь выбора и переживания.",
    frozenset({"consequence", "affect_shift"}): "Ставки сочетаются с эмоциональным переходом. Проверьте, показана ли личная цена события через поведение.",
    frozenset({"curiosity", "payoff"}): "Открытые вопросы и возможные маркеры закрытия присутствуют вместе. Проверьте, получает ли читатель конкретное вознаграждение.",
    frozenset({"memory_callback", "payoff"}): "Повтор детали соседствует с возможным раскрытием. Проверьте, трансформирует ли контекст прежний смысл."
}

def analyze_scene_combinations(file_report: dict) -> dict:
    """Describe co-occurring heuristic signals without inventing a psychological score."""
    scenes = []
    for scene in file_report.get("scenes", []):
        active = []
        for finding in scene.get("findings", []):
            mechanism = MECHANISM_BY_FINDING.get(finding.get("kind"))
            if mechanism and finding.get("confidence") in {"средняя", "высокая"} and mechanism not in active:
                active.append(mechanism)
        interactions = []
        for pair in combinations(sorted(active), 2):
            note = INTERACTION_NOTES.get(frozenset(pair))
            if note:
                interactions.append({"mechanisms": list(pair), "editorial_hypothesis": note})
        scenes.append({
            "scene_id": scene.get("id"), "scene_title": scene.get("title"),
            "detected_mechanisms": active, "interactions": interactions,
            "note": "Сочетание сигналов не является измерением вовлечённости; проверяйте сцену целиком."
        })
    return {
        "scenes_with_combinations": sum(bool(x["interactions"]) for x in scenes),
        "scenes": scenes,
        "method": "deterministic_co_occurrence_of_medium_or_high_confidence_findings",
        "limitations": [
            "Механизмы представлены текстовыми прокси, а не прямыми измерениями реакции читателя.",
            "Отсутствие сигнала не означает отсутствия механизма в сцене.",
            "Сосуществование сигналов не доказывает причинную связь."
        ]
    }
