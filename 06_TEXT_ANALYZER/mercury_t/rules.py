from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from .text_utils import WORD_RE, extract_paragraphs, line_excerpt, line_number_at, newline_offsets, phrase_occurrences, prose_view, split_sentences, tokenize

DEFAULT_RULES = {"phrases": [], "stop_words": [], "thresholds": {"local_window_words": 80, "local_repeat_min": 3, "paragraph_opening_min": 2, "sentence_opening_min": 4}}


def load_rules(path: Path) -> dict:
    if not path.exists():
        return DEFAULT_RULES.copy()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Rules file must contain a JSON object: {path}")
    return data


def analyze_text(path: str, text: str, rules: dict) -> dict:
    """Return conservative editorial diagnostics for one Markdown manuscript file."""
    view = prose_view(text)
    tokens = tokenize(view)
    paragraphs = extract_paragraphs(view)
    sentences = split_sentences(view, paragraphs)
    findings: list[dict] = []

    def add(category: str, confidence: str, line: int, evidence: str, message: str, occurrences: int = 1) -> None:
        findings.append({
            "category": category,
            "severity": "REVIEW",
            "confidence": confidence,
            "line": line,
            "occurrences": occurrences,
            "evidence": re.sub(r"\s+", " ", evidence).strip()[:260],
            "excerpt": line_excerpt(text, line),
            "message": message,
        })

    # Phrase watchlist: exact phrase boundaries, with every occurrence located.
    line_offsets = newline_offsets(view)
    for rule in rules.get("phrases", []):
        phrase = rule.get("phrase", "") if isinstance(rule, dict) else str(rule)
        if not phrase.strip():
            continue
        matches = phrase_occurrences(view, phrase)
        if matches:
            first = matches[0]
            line = line_number_at(first.start(), line_offsets)
            add("phrase_watchlist", "high", line, phrase,
                f"Выражение «{phrase}» найдено {len(matches)} раз(а). Это не ошибка: проверьте контекст, голос персонажа и накопление повторов.", len(matches))
            findings[-1]["locations"] = [line_number_at(match.start(), line_offsets) for match in matches]

    # One sliding window over the token stream keeps this linear in manuscript size.
    stop = {str(x).casefold().replace("ё", "е") for x in rules.get("stop_words", [])}
    thresholds = rules.get("thresholds", {})
    window = max(20, int(thresholds.get("local_window_words", 80)))
    minimum = max(3, int(thresholds.get("local_repeat_min", 3)))
    window_counts: Counter[str] = Counter()
    reported_words: set[str] = set()
    left = 0
    for right, token in enumerate(tokens):
        window_counts[token.norm] += 1
        while right - left + 1 > window:
            window_counts[tokens[left].norm] -= 1
            left += 1
        if len(token.norm) >= 5 and token.norm not in stop and token.norm not in reported_words and window_counts[token.norm] >= minimum:
            cluster = [t for t in tokens[left:right + 1] if t.norm == token.norm]
            reported_words.add(token.norm)
            add("local_word_repetition", "medium", cluster[0].line, token.norm,
                f"Точная словоформа «{token.text}» встречается {len(cluster)} раз(а) в окне примерно {window} слов (строки {', '.join(map(str, dict.fromkeys(t.line for t in cluster)))}). Проверьте слухом: повтор может быть ритмическим или смысловым.", len(cluster))

    # Repeated paragraph openings (first two lexical tokens).
    opening_min = max(2, int(thresholds.get("paragraph_opening_min", 2)))
    opening_map: dict[str, list[int]] = {}
    for paragraph in paragraphs:
        p_tokens = tokenize(paragraph.text)
        if len(p_tokens) >= 2:
            key = " ".join(t.norm for t in p_tokens[:2])
            opening_map.setdefault(key, []).append(paragraph.line)
    for opening, lines in opening_map.items():
        if len(lines) >= opening_min:
            add("paragraph_opening", "medium", lines[0], opening,
                f"Начало из двух слов повторяется в {len(lines)} абзацах (строки {', '.join(map(str, lines[:8]))}). Проверьте, намеренный ли это рефрен или случайная однотипность.", len(lines))

    # Repeated sentence openings, excluding configured stop words.
    sentence_min = max(3, int(thresholds.get("sentence_opening_min", 4)))
    first_map: dict[str, list[int]] = {}
    for sentence in sentences:
        words = tokenize(sentence.text)
        if words and words[0].norm not in stop and len(words[0].norm) >= 4:
            first_map.setdefault(words[0].norm, []).append(sentence.line)
    for word, lines in sorted(first_map.items(), key=lambda x: (-len(x[1]), x[0])):
        if len(lines) >= sentence_min:
            add("sentence_opening", "low", lines[0], word,
                f"Предложения начинаются со слова «{word}» {len(lines)} раз(а). Это статистический сигнал; оцените ритм при чтении вслух.", len(lines))

    # Detect only long runs of near-identical sentence lengths.
    lengths = [len(WORD_RE.findall(sentence.text)) for sentence in sentences]
    run = 1
    longest_run = 1
    for a, b in zip(lengths, lengths[1:]):
        if abs(a - b) <= 1:
            run += 1
            longest_run = max(longest_run, run)
        else:
            run = 1
    if len(lengths) >= 8 and longest_run >= 6:
        add("rhythm_run", "low", sentences[0].line, "; ".join(map(str, lengths[:20])),
            f"Обнаружена серия из {longest_run} соседних предложений почти одинаковой длины. Проверьте звучание, но не ломайте намеренный ровный ритм.", longest_run)

    long_limit = max(35, int(thresholds.get("long_sentence_words", 45)))
    long_sentences = [(sentence, count) for sentence, count in zip(sentences, lengths) if count > long_limit]
    for sentence, count in long_sentences[:12]:
        add("long_sentence", "low", sentence.line, sentence.text,
            f"Предложение содержит {count} слов (порог сигнала: {long_limit}). Проверьте ясность синтаксической связи и дыхание фразы; длина сама по себе не недостаток.")
    if len(long_sentences) > 12:
        add("long_sentence_summary", "low", long_sentences[12][0].line, f"ещё {len(long_sentences) - 12} длинных предложений",
            f"Всего предложений длиннее {long_limit} слов: {len(long_sentences)}. В отчёте показаны первые 12, чтобы не перегружать автора.", len(long_sentences))

    # Exact duplicate adjacent sentences are a stronger mechanical signal.
    normalized_sentences = [re.sub(r"\W+", " ", sentence.text.casefold()).strip() for sentence in sentences]
    for index in range(1, len(normalized_sentences)):
        if normalized_sentences[index] and normalized_sentences[index] == normalized_sentences[index - 1]:
            sentence = sentences[index]
            add("adjacent_duplicate_sentence", "high", sentence.line, sentence.text,
                "Два соседних предложения совпадают после удаления пунктуации. Проверьте, не является ли это случайным дублированием.", 2)

    dialogue_lines = sum(1 for line in view.splitlines() if re.match(r"^\s*[—–-]\s+\S", line))
    dialogue_words = sum(len(WORD_RE.findall(line)) for line in view.splitlines() if re.match(r"^\s*[—–-]\s+\S", line))
    return {
        "path": path,
        "metrics": {
            "words": len(tokens),
            "sentences": len(sentences),
            "paragraphs": len(paragraphs),
            "dialogue_lines": dialogue_lines,
            "dialogue_words": dialogue_words,
            "dialogue_word_share": round(dialogue_words / len(tokens), 3) if tokens else 0,
            "mean_sentence_words": round(sum(lengths) / len(lengths), 2) if lengths else 0,
            "longest_sentence_words": max(lengths, default=0),
        },
        "findings": findings,
        "method": "conservative_stdlib_heuristics",
    }


def analyze_corpus(documents: list[tuple[str, str]], rules: dict) -> dict:
    """Analyze files and surface exact repeated sentences/watchlist phrases across files."""
    reports = [analyze_text(path, text, rules) for path, text in documents]
    sentence_locations: dict[str, list[dict]] = {}
    phrase_locations: dict[str, list[str]] = {}
    for path, source in documents:
        view = prose_view(source)
        for sentence in split_sentences(view):
            normalized = re.sub(r"\W+", " ", sentence.text.casefold()).strip()
            if len(normalized.split()) >= 6:
                sentence_locations.setdefault(normalized, []).append(
                    {"path": path, "line": sentence.line, "text": sentence.text[:180]})
        for rule in rules.get("phrases", []):
            phrase = rule.get("phrase", "") if isinstance(rule, dict) else str(rule)
            if phrase and phrase_occurrences(view, phrase):
                phrase_locations.setdefault(phrase, []).append(path)

    repeated_sentences = []
    for normalized, locations in sentence_locations.items():
        distinct_files = list(dict.fromkeys(item["path"] for item in locations))
        if len(distinct_files) >= 2:
            repeated_sentences.append({
                "normalized": normalized, "locations": locations,
                "message": "Одинаковое предложение встречается в разных файлах. Это может быть намеренный рефрен или цитата; проверьте контекст и авторский замысел."
            })
    repeated_watchlist = [
        {"phrase": phrase, "files": list(dict.fromkeys(paths)), "file_count": len(set(paths))}
        for phrase, paths in phrase_locations.items() if len(set(paths)) >= 2
    ]
    return {
        "files": reports,
        "cross_file_repeated_sentences": repeated_sentences,
        "cross_file_watchlist": repeated_watchlist,
        "corpus_metrics": {
            "files": len(reports),
            "words": sum(item["metrics"]["words"] for item in reports),
            "sentences": sum(item["metrics"]["sentences"] for item in reports),
        },
    }
