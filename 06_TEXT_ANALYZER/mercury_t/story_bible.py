from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .text_utils import prose_view


def load_story_bible(path: Path) -> dict:
    if not path.exists():
        return {"schema_version": "1.0", "entities": [], "timeline": {"events": []},
                "plot_threads": [], "reader_memory": [],
                "policy": {"missing_mention_is_not_a_contradiction": True}}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Story bible must contain a JSON object: {path}")
    for key in ("entities", "plot_threads", "reader_memory"):
        if not isinstance(data.get(key, []), list):
            raise ValueError(f"Story bible field '{key}' must be an array")
    return data


def _natural_key(value: str) -> list:
    return [int(part) if part.isdigit() else part.casefold()
            for part in re.split(r"(\d+)", value)]


def _compile(pattern: str, flags: str = "i") -> re.Pattern:
    flag_value = re.I if "i" in flags.casefold() else 0
    if "m" in flags.casefold():
        flag_value |= re.M
    if "s" in flags.casefold():
        flag_value |= re.S
    return re.compile(pattern, flag_value)


def _line_at(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _excerpt(text: str, start: int, end: int, limit: int = 220) -> str:
    value = re.sub(r"\s+", " ", text[max(0, start - 100):min(len(text), end + 100)]).strip()
    return value[:limit]


def _matches(text: str, patterns: list[str], limit: int = 20) -> list[dict]:
    found = []
    seen = set()
    for pattern in patterns:
        try:
            regex = _compile(pattern)
        except re.error as exc:
            found.append({"pattern": pattern, "error": str(exc)})
            continue
        for match in regex.finditer(text):
            key = (match.start(), match.end())
            if key in seen:
                continue
            seen.add(key)
            found.append({
                "pattern": pattern,
                "line": _line_at(text, match.start()),
                "excerpt": _excerpt(text, match.start(), match.end())
            })
            if len(found) >= limit:
                return sorted(found, key=lambda item: item.get("line", 0))
    return sorted(found, key=lambda item: item.get("line", 0))


def _alias_patterns(aliases: list[str]) -> list[re.Pattern]:
    result = []
    for alias in aliases:
        escaped = re.escape(alias).replace(r"\ ", r"\s+")
        result.append(re.compile(r"(?<!\w)" + escaped + r"(?!\w)", re.I))
    return result


def _entity_mentions(text: str, aliases: list[str]) -> list[dict]:
    found = []
    for regex in _alias_patterns(aliases):
        for match in regex.finditer(text):
            found.append({
                "line": _line_at(text, match.start()),
                "alias": match.group(),
                "excerpt": _excerpt(text, match.start(), match.end())
            })
    found.sort(key=lambda item: item["line"])
    return found[:100]


def _paragraph_contains_alias(text: str, start: int, aliases: list[str]) -> bool:
    left = text.rfind("\n\n", 0, start) + 2
    right = text.find("\n\n", start)
    if right < 0:
        right = len(text)
    paragraph = text[left:right]
    return any(regex.search(paragraph) for regex in _alias_patterns(aliases))


def analyze_story_bible(documents: list[tuple[str, str]], bible: dict) -> dict:
    ordered = sorted(documents, key=lambda item: _natural_key(item[0]))
    entity_reports = []
    all_conflicts = []

    for entity in bible.get("entities", []):
        aliases = entity.get("aliases", [entity.get("name", "")])
        per_file = []
        for path, text in ordered:
            view = prose_view(text)
            mentions = _entity_mentions(view, aliases)
            if not mentions:
                continue
            conflicts = []
            for rule in entity.get("conflict_patterns", []):
                try:
                    regex = _compile(rule.get("pattern", ""), rule.get("flags", "i"))
                except re.error as exc:
                    conflicts.append({"rule_id": rule.get("id"), "error": str(exc)})
                    continue
                for match in regex.finditer(view):
                    if _paragraph_contains_alias(view, match.start(), aliases):
                        item = {
                            "entity_id": entity.get("id"),
                            "entity": entity.get("name"),
                            "rule_id": rule.get("id"),
                            "description": rule.get("description", "Возможное расхождение с каноном."),
                            "path": path,
                            "line": _line_at(text, match.start()),
                            "evidence": _excerpt(view, match.start(), match.end()),
                            "status": "REVIEW_CANDIDATE",
                            "message": "Это кандидат на проверку, а не доказанная ошибка. Учитывайте цитату, сон, воспоминание, отрицание, ненадёжную точку зрения и хронологию."
                        }
                        conflicts.append(item)
                        all_conflicts.append(item)
            per_file.append({
                "path": path,
                "mentions": len(mentions),
                "first_mention": mentions[0],
                "last_mention": mentions[-1],
                "conflicts": conflicts
            })
        entity_reports.append({
            "id": entity.get("id"),
            "name": entity.get("name"),
            "canon_status": entity.get("canon_status", "unconfirmed"),
            "facts": entity.get("facts", []),
            "fact_verification": "not_semantically_verifiable",
            "files_with_mentions": len(per_file),
            "mention_files": per_file,
            "editorial_questions": entity.get("editorial_questions", [])
        })

    thread_reports = []
    for thread in bible.get("plot_threads", []):
        appearances = []
        patterns = thread.get("patterns", [])
        for path, text in ordered:
            hits = _matches(prose_view(text), patterns)
            if hits:
                appearances.append({"path": path, "mentions": len(hits), "evidence": hits[:8]})
        resolution_appearances = []
        for path, text in ordered:
            hits = _matches(prose_view(text), thread.get("resolution_patterns", []))
            if hits:
                resolution_appearances.append({"path": path, "evidence": hits[:8]})
        thread_reports.append({
            "id": thread.get("id"),
            "title": thread.get("title"),
            "status_in_registry": thread.get("status", "untracked"),
            "canon_status": thread.get("canon_status", "unconfirmed"),
            "reader_question": thread.get("reader_question"),
            "question_status": thread.get("question_status", "author_review"),
            "known_facts": thread.get("known_facts", []),
            "appearances": appearances,
            "resolution_candidates": resolution_appearances,
            "resolution_status": "candidate_detected" if resolution_appearances else thread.get("resolution_status", "not_configured"),
            "message": "Совпадение маркера не доказывает, что сюжетный вопрос получил ответ. Статус линии не меняется автоматически."
        })

    memory_reports = []
    all_memory_callbacks = []
    for anchor in bible.get("reader_memory", []):
        appearances = []
        for path, text in ordered:
            view = prose_view(text)
            seed_hits = _matches(view, anchor.get("seed_patterns", []))
            callback_hits = _matches(view, anchor.get("callback_patterns", []))
            if seed_hits or callback_hits:
                appearances.append({
                    "path": path,
                    "seed_hits": seed_hits[:8],
                    "callback_hits": callback_hits[:8]
                })
        first_location = None
        for appearance in appearances:
            combined = list({(hit["line"], hit["excerpt"]): hit
                             for hit in appearance["seed_hits"] + appearance["callback_hits"]}.values())
            if combined:
                first_hit = min(combined, key=lambda item: item["line"])
                first_location = {"path": appearance["path"], "line": first_hit["line"], "excerpt": first_hit["excerpt"]}
                break
        callbacks = []
        if first_location:
            passed_first = False
            for appearance in appearances:
                combined = sorted(
                    {(hit["line"], hit["excerpt"]): hit
                     for hit in appearance["seed_hits"] + appearance["callback_hits"]}.values(),
                    key=lambda item: item["line"]
                )
                for hit in combined:
                    is_first = (not passed_first and appearance["path"] == first_location["path"]
                                and hit["line"] == first_location["line"]
                                and hit["excerpt"] == first_location["excerpt"])
                    if is_first:
                        passed_first = True
                        continue
                    if appearance["path"] != first_location["path"] or hit["line"] > first_location["line"]:
                        callback = {
                            "anchor_id": anchor.get("id"),
                            "title": anchor.get("title"),
                            "first_seen": first_location,
                            "returned_at": {"path": appearance["path"], "line": hit["line"], "excerpt": hit["excerpt"]},
                            "status": "CALLBACK_CANDIDATE",
                            "message": "Деталь возвращается после первого появления. Проверьте, изменилось ли её значение и помогает ли возврат переосмыслить ранний фрагмент."
                        }
                        callbacks.append(callback)
                        all_memory_callbacks.append(callback)
        memory_reports.append({
            "id": anchor.get("id"),
            "title": anchor.get("title"),
            "importance": anchor.get("importance", "unspecified"),
            "canon_status": anchor.get("canon_status", "unconfirmed"),
            "first_seen": first_location,
            "appearances": appearances,
            "callback_candidates": callbacks,
            "intended_re_read_effect": anchor.get("intended_re_read_effect", ""),
            "author_notes": anchor.get("author_notes", "")
        })

    timeline = bible.get("timeline", {})
    timeline_events = []
    for event in timeline.get("events", []):
        appearances = []
        for path, text in ordered:
            hits = _matches(prose_view(text), event.get("patterns", []))
            if hits:
                appearances.append({"path": path, "evidence": hits[:8]})
        timeline_events.append({
            "id": event.get("id"), "title": event.get("title"),
            "author_order": event.get("order"), "appearances": appearances,
            "status": "AUTHOR_ORDER_REQUIRES_MANUAL_REVIEW"
        })

    return {
        "schema_version": "1.0",
        "method": "author_controlled_registry_plus_conservative_regex_candidates",
        "chronological_order": [path for path, _ in ordered],
        "entities": entity_reports,
        "possible_canon_conflicts": all_conflicts,
        "plot_threads": thread_reports,
        "reader_memory": memory_reports,
        "reader_memory_callback_candidates": all_memory_callbacks,
        "timeline": {
            "events": timeline_events,
            "configured_events": len(timeline.get("events", [])),
            "note": timeline.get("note", "Хронология требует авторского заполнения.")
        },
        "coverage": {
            "registered_entities": len(bible.get("entities", [])),
            "entities_mentioned": sum(1 for item in entity_reports if item["files_with_mentions"]),
            "registered_plot_threads": len(thread_reports),
            "registered_memory_anchors": len(memory_reports),
            "files_analyzed": len(ordered)
        },
        "policy": bible.get("policy", {}),
        "limitations": [
            "Факты канона выводятся из авторского реестра, но их истинность в тексте не подтверждается одним совпадением слов.",
            "Конфликтные шаблоны находят только явно заданные формулировки; отсутствие сигнала не доказывает непротиворечивость.",
            "Регулярные выражения не понимают отрицание, иронию, цитату, сон, флэшбек, ненадёжного рассказчика и смысловой контекст.",
            "Возврат детали является кандидатом на callback, но не доказывает изменение смысла или эффект перечитывания.",
            "События и порядок временной линии должны быть внесены и утверждены автором."
        ]
    }


def render_story_intelligence(result: dict) -> str:
    lines = [
        "## Mercury Story Intelligence", "",
        f"- Файлов в анализе: {result['coverage']['files_analyzed']}",
        f"- Зарегистрировано персонажей/сущностей: {result['coverage']['registered_entities']}",
        f"- Возможных конфликтов канона: {len(result['possible_canon_conflicts'])}",
        f"- Сюжетных линий в реестре: {result['coverage']['registered_plot_threads']}",
        f"- Кандидатов возврата читательских деталей: {len(result['reader_memory_callback_candidates'])}",
        f"- Событий временной линии: {result['timeline']['configured_events']}", ""
    ]
    if result["possible_canon_conflicts"]:
        lines += ["### Кандидаты на противоречие канону", ""]
        for item in result["possible_canon_conflicts"]:
            lines.append(f"- **{item['entity']} · {item['path']}:{item['line']}** — {item['description']} Фрагмент: «{item['evidence']}». {item['message']}")
        lines.append("")
    else:
        lines += ["Кандидатов на противоречие по настроенным шаблонам не обнаружено. Это не доказывает полную согласованность текста.", ""]
    lines += ["### Персонажи и канон", ""]
    for entity in result["entities"]:
        lines.append(f"- **{entity['name']}** — упоминается в {entity['files_with_mentions']} файлах; фактов в реестре: {len(entity['facts'])}. Семантическая проверка фактов не выполняется.")
    lines += ["", "### Сюжетные линии", ""]
    for thread in result["plot_threads"]:
        locations = ", ".join(item["path"] for item in thread["appearances"]) or "маркеры пока не найдены"
        lines.append(f"- **{thread['title']}** — статус реестра: {thread['status_in_registry']}; появления: {locations}. {thread['message']}")
    lines += ["", "### Память читателя и возвраты", ""]
    for anchor in result["reader_memory"]:
        first = anchor["first_seen"]
        first_text = f"{first['path']}:{first['line']}" if first else "первое появление не найдено"
        lines.append(f"- **{anchor['title']}** — впервые найдено: {first_text}; кандидатов возврата: {len(anchor['callback_candidates'])}.")
        for callback in anchor["callback_candidates"]:
            location = callback["returned_at"]
            lines.append(f"  - Возврат: {location['path']}:{location['line']} — {callback['message']}")
    lines += ["", "### Временная линия", "", result["timeline"]["note"]]
    if not result["timeline"]["events"]:
        lines.append("События ещё не внесены в утверждённую хронологию.")
    lines += ["", "### Ограничения Story Intelligence", ""]
    lines.extend(f"- {item}" for item in result["limitations"])
    lines.append("")
    return "\n".join(lines)
