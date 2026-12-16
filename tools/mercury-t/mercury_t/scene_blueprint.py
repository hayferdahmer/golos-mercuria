from __future__ import annotations

import argparse
import json
from pathlib import Path

RANGES = {"burroughs": (25, 65), "welsh": (25, 65), "burgess": (10, 35), "pelevin": (20, 65)}
REQUIRED_TEXT = {
    "dramatic": ("purpose", "pov", "desire", "resistance", "change", "exit_impulse"),
    "presence": ("spatial_anchor", "sensory_anchor", "action", "local_texture"),
    "reader": ("question_or_expectation", "emotional_trajectory", "reason_to_continue"),
}
COMPOSITION_FIELDS = ("burroughs", "welsh", "burgess", "pelevin", "other")


def validate_scene(scene: dict, root: Path) -> list[dict]:
    issues: list[dict] = []

    def issue(code: str, message: str) -> None:
        issues.append({"code": code, "severity": "ERROR", "scene_id": scene.get("id", ""), "message": message})

    if not isinstance(scene, dict):
        return [{"code": "scene_not_object", "severity": "ERROR", "scene_id": "", "message": "Карточка сцены должна быть JSON-объектом."}]

    for key in ("id", "title", "status", "source"):
        if not isinstance(scene.get(key), str) or not scene[key].strip():
            issue("missing_field", f"Поле {key!r} должно быть непустой строкой.")
    if scene.get("status") not in {"editorial_hypothesis", "author_approved"}:
        issue("invalid_status", "Статус должен быть editorial_hypothesis или author_approved.")

    source = scene.get("source", "")
    if isinstance(source, str) and source:
        rel = Path(source)
        if rel.is_absolute() or ".." in rel.parts or "draft" not in rel.parts or not source.endswith(".md"):
            issue("unsafe_source", "Источник должен указывать на Markdown-файл внутри каталога главы /draft/.")
        elif len(rel.parts) < 4 or rel.parts[0] != "manuscript" or rel.parts[1] != "chapters":
            issue("source_outside_chapter", "Источник карточки должен находиться в manuscript/chapters/<номер>/draft/." )
        elif not (root / rel).is_file():
            issue("source_missing", f"Файл рукописи не найден: {source}")

    for group, fields in REQUIRED_TEXT.items():
        values = scene.get(group)
        if not isinstance(values, dict):
            issue("missing_group", f"Отсутствует объект {group}.")
            continue
        for field in fields:
            if not isinstance(values.get(field), str) or not values[field].strip():
                issue("missing_field", f"Поле {group}.{field} должно быть заполнено.")

    composition = scene.get("composition")
    if not isinstance(composition, dict):
        issue("missing_group", "Отсутствует объект composition.")
        return issues

    values = []
    for field in COMPOSITION_FIELDS:
        value = composition.get(field)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            issue("invalid_composition_value", f"composition.{field} должно быть неотрицательным целым числом.")
        else:
            values.append(value)
    if len(values) == len(COMPOSITION_FIELDS) and sum(values) != 100:
        issue("composition_total", f"Состав сцены должен давать ровно 100%, сейчас: {sum(values)}%.")

    for author, (minimum, maximum) in RANGES.items():
        value = composition.get(author)
        if isinstance(value, int) and not isinstance(value, bool) and value != 0 and not minimum <= value <= maximum:
            issue("author_range", f"{author}: ненулевое значение должно быть в диапазоне {minimum}–{maximum}%, сейчас {value}%.")

    realization = composition.get("planned_realization_percent")
    if not isinstance(realization, int) or isinstance(realization, bool) or not 50 <= realization <= 70:
        issue("realization_range", "Плановая интенсивность реализации должна быть целым числом от 50 до 70%.")
    if not isinstance(composition.get("other_note"), str) or not composition["other_note"].strip():
        issue("missing_field", "composition.other_note должно пояснять остаток состава.")
    return issues


def analyze_registry(data: dict, root: Path) -> dict:
    if not isinstance(data, dict) or data.get("schema_version") != "1.0" or not isinstance(data.get("scenes"), list):
        raise ValueError("Scene registry must contain schema_version=1.0 and a scenes array.")
    seen: set[str] = set()
    reports = []
    for scene in data["scenes"]:
        issues = validate_scene(scene, root)
        scene_id = scene.get("id", "") if isinstance(scene, dict) else ""
        if scene_id in seen:
            issues.append({"code": "duplicate_id", "severity": "ERROR", "scene_id": scene_id, "message": "ID сцены повторяется в реестре."})
        seen.add(scene_id)
        reports.append({
            "scene_id": scene_id,
            "title": scene.get("title", "") if isinstance(scene, dict) else "",
            "source": scene.get("source", "") if isinstance(scene, dict) else "",
            "status": scene.get("status", "") if isinstance(scene, dict) else "",
            "issues": issues,
            "valid": not issues,
        })
    errors = sum(len(item["issues"]) for item in reports)
    return {
        "schema_version": "1.0",
        "analyzer": "Mercury T | Scene Blueprint",
        "mode": "deterministic_scene_card_validation_no_llm",
        "status": "NO_DATA" if not reports else ("COMPLETED" if errors == 0 else "REVIEW_REQUIRED"),
        "scenes": reports,
        "scene_count": len(reports),
        "issue_count": errors,
        "limitations": [
            "Проверяется полнота карточек и арифметика стилистического состава, а не качество художественного текста.",
            "Значения композиции и реализации являются авторской/редакторской оценкой; анализатор не выводит их из рукописи.",
            "Карточка со статусом editorial_hypothesis не является утверждённым каноном.",
            "Анализатор не предсказывает визуализацию, эмоции, интерес или дочитывание.",
        ],
    }


def render_markdown(result: dict) -> str:
    lines = [
        "# Mercury T | Scene Blueprint — проверка архитектуры сцен", "",
        f"**Статус:** {result['status']}  ",
        f"**Карточек:** {result['scene_count']} · **замечаний:** {result['issue_count']}", "",
        "> Это проверка заполненности и согласованности авторских карточек. Она не оценивает литературное качество или реакцию читателя.", "",
    ]
    if not result["scenes"]:
        lines.append("Карточки сцен не зарегистрированы. Это отсутствие данных, а не ошибка рукописи.")
    for scene in result["scenes"]:
        lines += [f"## {scene['scene_id']}: {scene['title']}", "",
                  f"**Источник:** {scene['source']} · **Статус карточки:** {scene['status']}", ""]
        if not scene["issues"]:
            lines.append("Карточка структурно корректна.")
        for item in scene["issues"]:
            lines.append(f"- **{item['severity']} · {item['code']}** — {item['message']}")
        lines.append("")
    lines += ["## Ограничения", ""] + [f"- {item}" for item in result["limitations"]]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate author-controlled scene blueprints.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--cards", default="tools/mercury-t/config/scene_cards.json")
    parser.add_argument("--output", default="06_TEXT_ANALYZER/reports/scene-blueprint-report.json")
    parser.add_argument("--summary", default="06_TEXT_ANALYZER/reports/scene-blueprint-report.md")
    args = parser.parse_args()
    root = Path(args.root)
    data = json.loads((root / args.cards).read_text(encoding="utf-8"))
    result = analyze_registry(data, root)
    output, summary = root / args.output, root / args.summary
    output.parent.mkdir(parents=True, exist_ok=True)
    summary.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown = render_markdown(result)
    summary.write_text(markdown, encoding="utf-8")
    print(markdown)
    return 1 if result["status"] == "REVIEW_REQUIRED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
