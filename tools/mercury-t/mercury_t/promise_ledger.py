from __future__ import annotations
import re
from .text_utils import line_number_at, newline_offsets, prose_view

def _natural_key(value: str) -> list:
    return [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", value)]

def _compile(patterns: list[str]) -> tuple[list[re.Pattern], bool]:
    compiled, invalid = [], False
    for pattern in patterns:
        try:
            compiled.append(re.compile(pattern, re.I | re.S))
        except re.error:
            invalid = True
    return compiled, invalid

def analyze_promise_ledger(documents: list[tuple[str, str]], registry: dict) -> dict:
    """Find author-registered promise seeds/callbacks; never infer or change status."""
    ordered = sorted(documents, key=lambda item: _natural_key(item[0]))
    promises, results, invalid_ids = registry.get("promises", []), [], []
    for promise in promises:
        if not isinstance(promise, dict) or not promise.get("id"):
            continue
        seed_regex, bad_seed = _compile(promise.get("seed_patterns", []))
        callback_regex, bad_callback = _compile(promise.get("callback_patterns", []))
        if bad_seed or bad_callback:
            invalid_ids.append(promise["id"])
        appearances = []
        for path, raw_text in ordered:
            text = prose_view(raw_text)
            offsets = newline_offsets(text)
            for kind, regexes in (("seed", seed_regex), ("callback", callback_regex)):
                for regex in regexes:
                    for match in regex.finditer(text):
                        appearances.append({
                            "path": path, "line": line_number_at(match.start(), offsets),
                            "kind": kind, "evidence": re.sub(r"\s+", " ", match.group(0)).strip()[:180]
                        })
        appearances.sort(key=lambda x: (_natural_key(x["path"]), x["line"], x["kind"]))
        first = next((x for x in appearances if x["kind"] == "seed"), None)
        first_key = (_natural_key(first["path"]), first["line"]) if first else None
        callbacks = [x for x in appearances if x["kind"] == "callback" and first_key is not None
                     and (_natural_key(x["path"]), x["line"]) > first_key]
        review_after = promise.get("review_after_chapters")
        stale = False
        if first and isinstance(review_after, int) and review_after > 0 and promise.get("status", "open") == "open":
            chapter_re = re.compile(r"(?:chapter|chapter_|глава)[-_ ]?(\d+)", re.I)
            first_match = chapter_re.search(first["path"])
            if first_match:
                first_num = int(first_match.group(1))
                later = {int(m.group(1)) for path, _ in ordered
                         if (m := chapter_re.search(path)) and int(m.group(1)) > first_num}
                stale = sum(1 for n in later if n - first_num <= review_after) >= review_after and not callbacks
        results.append({
            "id": promise["id"], "title": promise.get("title", promise["id"]),
            "status": promise.get("status", "open"), "author_status_is_preserved": True,
            "first_detected_appearance": first, "callback_count_after_first_appearance": len(callbacks),
            "callbacks": callbacks, "review_candidate": stale,
            "reader_question": promise.get("reader_question"),
            "note": "Возможное забытое обещание: нужна авторская проверка; статус не изменён." if stale
                    else "Совпадения не доказывают смысловую связь или разрешение."
        })
    return {
        "status": "READY" if promises else "NO_REGISTERED_PROMISES",
        "registered_promises": len(results),
        "review_candidates": sum(bool(x["review_candidate"]) for x in results),
        "invalid_pattern_entries": invalid_ids, "promises": results,
        "policy": "No promise is created, resolved, closed, or rewritten automatically.",
        "limitations": [
            "Поиск основан на авторских regex-шаблонах и не понимает синонимы или подтекст.",
            "Отсутствие совпадений не доказывает, что обещание забыто.",
            "Автоматический кандидат не меняет авторский статус и требует чтения контекста.",
            "Порог по главам работает только при распознаваемой нумерации в пути файла."
        ]
    }
