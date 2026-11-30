from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from .text_utils import WORD_RE, extract_paragraphs, line_number_at, markdown_sections, newline_offsets, phrase_occurrences, prose_view, split_sentences, tokenize

DEFAULT_RULES = {
    "open_loop_terms": ["не мог объяснить", "не сходил*", "не совпадал*", "не должен был", "не до конца", "никто не знал", "что-то было не так", "не мог понять", "не помнил, кто", "не помнил, как", "не помнил, откуда", "не помнил, что", "не помнил, почему", "почему", "зачем", "откуда", "кто это"],
    "scene_cues": {
        "goal": ["хотел*", "решил*", "пытал*", "намеревал*", "собирал*", "искал*", "нужно было"],
        "obstacle": ["однако", "отказал*", "не позволил", "не смог*", "мешал*", "преградил*", "сорвал*"],
        "choice": ["выбрал*", "согласил*", "отказал*", "соврал*", "признал*", "сделал выбор"],
        "change": ["после этого", "с тех пор", "теперь", "впервые", "больше не", "уже не", "обнаружил*", "оказал*", "выяснил*"]
    },
    "stakes_terms": ["риск*", "угроз*", "последств*", "заплатить", "необратим*", "не успел*", "ответственност*", "потерять", "потерял*", "предал*", "виноват*", "цена ошибки"],
    "emotion_groups": {
        "страх и тревога": ["страх*", "боял*", "тревог*", "ужас*", "испуг*", "паник*"],
        "гнев и раздражение": ["злил*", "ярост*", "раздраж*", "ненавид*", "гнев*"],
        "близость и тепло": ["любил*", "нежност*", "тепл*", "забот*", "обнял*", "скучал*"],
        "стыд и вина": ["стыд*", "вин*", "совест*", "унижен*", "неловк*"],
        "интерес и удивление": ["интерес*", "любопыт*", "удивил*", "заинтерес*", "непонят*"]
    },
    "motifs": ["тишин*", "звонк*", "голос*", "памят*", "имя", "рукопис*", "меркур*"],
    "closure_terms": ["нашёл*", "нашла", "объяснил*", "ответил*", "оказал*", "выяснил*", "вернул*", "вспомнил*", "узнал*", "наконец", "признал*", "решил*"],
    "ending_turn_terms": ["в этот момент", "впервые за", "дверь открылась", "оказал*", "выяснил*", "он решил", "она решила", "он отказался", "она отказалась", "он понял", "она поняла"],
    "echo_stop_words": ["никита", "человек", "женщина", "мужчина", "время", "который", "которая", "которые", "сказал", "посмотрел", "сейчас", "самый", "самая", "самые", "может", "будто", "словно", "просто", "всегда", "иногда", "снова", "потом", "сразу", "однако", "потому", "когда", "тогда", "ничего", "никогда", "каждый", "другой", "другая", "другие", "этого", "этот", "эта", "эти", "свой", "свои", "себя", "него", "неё", "ними", "было", "были", "есть", "будет", "стал", "стала", "стали", "делать", "говорить", "думать", "знать", "видеть", "мог", "могла", "могли"]
}


def load_psycho_rules(path: Path) -> dict:
    if not path.exists():
        return DEFAULT_RULES
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Psycho rules must be a JSON object: {path}")
    merged = dict(DEFAULT_RULES)
    merged.update(data)
    return merged


def _has_term(text: str, term: str) -> bool:
    return bool(phrase_occurrences(text, term))


def _term_hits(text: str, terms: list[str]) -> list[str]:
    return [term for term in terms if _has_term(text, term)]


def _sections(text: str) -> list[dict]:
    raw_sections = markdown_sections(text)
    sections = []
    for index, (title, start_line, body) in enumerate(raw_sections, 1):
        if title.strip().casefold() in {"заметки", "авторские заметки", "рабочие заметки", "редакторские заметки"}:
            continue
        view = prose_view(body)
        local_paragraphs = extract_paragraphs(view)
        local_sentences = split_sentences(view, local_paragraphs)
        if not tokenize(view):
            continue
        paragraphs = [replace(p, line=p.line + start_line - 1) for p in local_paragraphs]
        sentences = [replace(s, line=s.line + start_line - 1) for s in local_sentences]
        sections.append({"id": index, "title": title, "start_line": start_line,
                         "view": view, "paragraphs": paragraphs, "sentences": sentences})
    if not sections and tokenize(prose_view(text)):
        view = prose_view(text)
        paragraphs = extract_paragraphs(view)
        sentences = split_sentences(view, paragraphs)
        sections = [{"id": 1, "title": "Текст без явного деления на сцены", "start_line": 1,
                     "view": view, "paragraphs": paragraphs, "sentences": sentences}]
    return sections


def _scene_analysis(section: dict, rules: dict, stop: set[str]) -> dict:
    view = section["view"]
    paragraphs = section["paragraphs"]
    sentences = section["sentences"]
    findings = []

    def add(kind: str, line: int, evidence: str, message: str, confidence: str = "низкая", count: int = 1) -> None:
        findings.append({"kind": kind, "line": line,
                         "evidence": re.sub(r"\s+", " ", evidence).strip()[:260],
                         "message": message, "confidence": confidence, "occurrences": count})

    # Open-loop candidates are explicit questions and selected unresolved/anomaly cues.
    loop_candidates = []
    for sentence in sentences:
        sentence_text = sentence.text
        dialogue = bool(re.match(r"^\s*[—–-]\s*", sentence_text))
        question_body = re.sub(r"^\s*[—–-]\s*", "", sentence_text)
        interrogative_start = bool(re.match(r"^(?:почему|зачем|кто|что|где|когда|откуда|куда|как|чей|чья|чьё|чьи)\b", question_body, re.I))
        # Short everyday dialogue questions are conversational turns, not automatically
        # narrative open loops. Explicit mystery questions remain eligible.
        is_open_question = "?" in sentence_text and (not dialogue or interrogative_start)
        hits = _term_hits(sentence_text, rules.get("open_loop_terms", []))
        if is_open_question or hits:
            words = [token.norm for token in tokenize(sentence_text)
                     if len(token.norm) >= 6 and token.norm not in stop]
            loop_candidates.append({"line": sentence.line, "text": sentence_text[:220], "terms": hits,
                                    "anchors": list(dict.fromkeys(words))[:5]})
    if loop_candidates:
        add("open_loops", loop_candidates[0]["line"], loop_candidates[0]["text"],
            f"Найдено {len(loop_candidates)} возможных открытых вопроса/аномалии. Проверьте, понимает ли читатель, чего именно он ждёт, и получает ли позже частичный ответ.",
            "средняя", len(loop_candidates))
    else:
        add("open_loops", section["start_line"], "Явные вопросительные или заданные словарём аномальные конструкции не обнаружены",
            "Любопытство может создаваться действием, образом или противоречием без вопросительного знака. Проверьте, что именно читатель хочет узнать после сцены.")

    # A scene turn is only suggested when cue groups occur in distinct sentences.
    cue_groups = rules.get("scene_cues", {})
    cue_sentence_map = {}
    for group, terms in cue_groups.items():
        matched = []
        for sentence_index, sentence in enumerate(sentences):
            hits = _term_hits(sentence.text, terms)
            if hits:
                matched.append({"line": sentence.line, "sentence_index": sentence_index, "hits": hits})
        cue_sentence_map[group] = matched
    active_groups = [group for group, hits in cue_sentence_map.items() if hits]
    distinct_sentences = {item["sentence_index"] for group in cue_sentence_map.values() for item in group}
    if len(active_groups) >= 3 and len(distinct_sentences) >= 3:
        evidence = "; ".join(
            f"{group}: {', '.join(term for item in hits[:2] for term in item['hits'][:2])}"
            for group, hits in cue_sentence_map.items() if hits
        )
        add("scene_turn", section["start_line"], evidence,
            "Маркеры цели/сопротивления/выбора/изменения распределены по нескольким предложениям. Это ещё не доказывает причинную дугу: проверьте, меняет ли выбор положение героя.",
            "средняя", len(active_groups))
    else:
        add("scene_turn", section["start_line"], f"Группы с маркерами: {', '.join(active_groups) if active_groups else 'нет'}",
            "Автоматически не подтверждена полная цепочка цели → сопротивления → выбора → изменения. Она может быть показана невербально; проверьте, чего персонаж добивается и что к концу стало иначе.")

    stakes = _term_hits(view, rules.get("stakes_terms", []))
    if stakes:
        add("stakes", section["start_line"], ", ".join(stakes[:8]),
            f"Найдено {len(stakes)} словесных маркеров цены/последствий. Проверьте конкретно: что герой может потерять, кто заплатит и почему это важно сейчас.",
            "средняя", len(stakes))
    else:
        add("stakes", section["start_line"], "Явные маркеры цены/последствий не обнаружены",
            "Ставки могут быть тихими и личными. Проверьте, есть ли эмоциональная, социальная, профессиональная или моральная цена происходящего.")

    # Emotional change is a transition between paragraph-level affect groups.
    emotion_groups = rules.get("emotion_groups", {})
    paragraph_emotions = []
    for paragraph in paragraphs:
        groups = [name for name, terms in emotion_groups.items() if _term_hits(paragraph.text, terms)]
        if groups:
            paragraph_emotions.append({"line": paragraph.line, "groups": groups})
    transitions = []
    for previous, current in zip(paragraph_emotions, paragraph_emotions[1:]):
        if set(previous["groups"]) != set(current["groups"]):
            transitions.append((previous, current))
    if transitions:
        previous, current = transitions[0]
        add("emotional_transition", current["line"],
            f"{', '.join(previous['groups'])} → {', '.join(current['groups'])}",
            f"Обнаружено {len(transitions)} возможных переходов между эмоциональными полями соседних отмеченных абзацев. Проверьте, проживается ли изменение в действии, а не только обозначается словами.",
            "средняя", len(transitions))
    elif paragraph_emotions:
        add("emotional_transition", paragraph_emotions[0]["line"], ", ".join(paragraph_emotions[0]["groups"]),
            "Эмоциональные маркеры есть, но алгоритм не нашёл явного перехода между абзацами. Сдержанность или одно устойчивое состояние могут быть намеренными.")
    else:
        add("emotional_transition", section["start_line"], "Словарь эмоциональных маркеров не сработал",
            "Это не означает эмоциональную пустоту: чувства могут выражаться жестом, выбором, ритмом и тем, что персонаж не говорит.")

    # Motifs are candidates only; recurrence does not prove symbolism.
    motif_records = []
    motif_mentions = []
    line_offsets = newline_offsets(view)
    for motif in rules.get("motifs", []):
        matches = phrase_occurrences(view, motif)
        if matches:
            lines = [line_number_at(match.start(), line_offsets) + section["start_line"] - 1 for match in matches]
            motif_mentions.append({"motif": motif, "count": len(matches), "lines": lines})
            if len(matches) >= 2:
                motif_records.append({"motif": motif, "count": len(matches), "lines": lines})
    if motif_records:
        top = motif_records[:8]
        add("motif_echoes", top[0]["lines"][0],
            "; ".join(f"{item['motif']} ×{item['count']}" for item in top),
            "Повторяющиеся детали-кандидаты обнаружены. Повтор станет мотивом только если контекст меняет или наращивает их смысл; не приписывайте символику автоматически.",
            "средняя", sum(item["count"] for item in top))

    closure_hits = _term_hits(view, rules.get("closure_terms", []))
    if loop_candidates and not closure_hits:
        add("promise_payoff_balance", loop_candidates[0]["line"],
            f"Открытых петель: {len(loop_candidates)}; явных маркеров частичного закрытия: 0",
            "Проверьте баланс обещаний и вознаграждений: читатель получает хотя бы один локальный ответ, эмоциональный сдвиг или завершённое действие, пока ждёт большой разгадки?")
    elif closure_hits:
        add("promise_payoff_balance", section["start_line"], ", ".join(closure_hits[:8]),
            f"Есть {len(closure_hits)} возможных маркеров раскрытия/завершения. Проверьте, действительно ли они закрывают ранее возникший вопрос, а не просто встречаются в тексте.",
            "низкая", len(closure_hits))

    # No generic cliffhanger requirement: inspect only explicit cues in the last sentence.
    if sentences:
        ending = sentences[-1]
        end_hits = _term_hits(ending.text, rules.get("ending_turn_terms", []))
        if "?" in ending.text or end_hits:
            add("ending_impulse", ending.line, ending.text,
                "В последнем предложении есть явный вопрос или маркер поворота. Проверьте, хочется ли читателю продолжить именно из-за возникшего смысла, а не из-за искусственного обрыва.",
                "средняя")
        else:
            add("ending_impulse", ending.line, ending.text,
                "Лексический маркер поворота не найден. Тихий образ, жест, пауза или завершённая эмоция тоже могут удерживать внимание; оцените финальную ноту без требования клиффхэнгера.")

    lengths = [len(WORD_RE.findall(sentence.text)) for sentence in sentences]
    dialogue_lines = sum(1 for line in view.splitlines() if re.match(r"^\s*[—–-]\s+\S", line))
    words = tokenize(view)
    return {
        "id": section["id"], "title": section["title"], "start_line": section["start_line"],
        "metrics": {"words": len(words), "paragraphs": len(paragraphs), "sentences": len(sentences),
                    "dialogue_lines": dialogue_lines,
                    "mean_sentence_words": round(sum(lengths) / len(lengths), 2) if lengths else 0},
        "open_loops": loop_candidates,
        "motifs": motif_records,
        "motif_mentions": motif_mentions,
        "closure_markers": closure_hits,
        "findings": findings,
    }


def analyze_engagement(path: str, text: str, rules: dict) -> dict:
    stop = {str(item).casefold().replace("ё", "е") for item in rules.get("echo_stop_words", [])}
    sections = _sections(text)
    scenes = [_scene_analysis(section, rules, stop) for section in sections]
    total_words = sum(scene["metrics"]["words"] for scene in scenes)
    total_paragraphs = sum(scene["metrics"]["paragraphs"] for scene in scenes)
    total_sentences = sum(scene["metrics"]["sentences"] for scene in scenes)
    loops = [loop for scene in scenes for loop in scene["open_loops"]]
    motif_summary: dict[str, dict] = {}
    for scene in scenes:
        for motif in scene["motif_mentions"]:
            item = motif_summary.setdefault(motif["motif"], {"count": 0, "sections": []})
            item["count"] += motif["count"]
            item["sections"].append(scene["title"])
    corpus_findings = []
    for motif, item in motif_summary.items():
        if len(set(item["sections"])) >= 2:
            corpus_findings.append({
                "kind": "сквозной мотив-кандидат",
                "evidence": f"{motif}: {item['count']} упоминаний в {len(set(item['sections']))} разделах",
                "message": "Проверьте, меняется ли значение детали при возвращении. Частотность сама по себе не доказывает мотив."
            })
    candidate_callbacks = []
    for scene_index, scene in enumerate(scenes):
        later_text = " ".join(later_section["view"] for later_section in sections[scene_index + 1:])
        later_words = {token.norm for token in tokenize(later_text)}
        for loop in scene["open_loops"]:
            for anchor in loop.get("anchors", []):
                if len(anchor) >= 7 and anchor not in stop and anchor in later_words:
                    candidate_callbacks.append({
                        "anchor": anchor, "opened_in_section": scene["title"],
                        "returned_in_later_section": True,
                        "message": "Слово из возможной открытой петли возвращается в более позднем разделе. Проверьте, связан ли возврат с тем же вопросом и получает ли он ответ."
                    })
    recurrent_motifs = [motif for motif, item in motif_summary.items() if item["count"] >= 2]
    axes = [
        {"name": "Любопытство и открытые петли", "status": "Есть кандидаты" if loops else "Не обнаружены",
         "observation": f"Возможных вопросов/аномалий: {len(loops)}"},
        {"name": "Движение сцен", "status": "Проверить вручную",
         "observation": f"Структурных разделов для анализа: {len(scenes)}"},
        {"name": "Ставки и последствия", "status": "Проверить вручную",
         "observation": "См. сигналы каждой сцены; словесные маркеры не равны реальным ставкам"},
        {"name": "Эмоциональная динамика", "status": "Проверить вручную",
         "observation": "Ищутся переходы между эмоциональными полями, а не количество слов об эмоциях"},
        {"name": "Мотивы и перечитываемость", "status": "Есть кандидаты" if recurrent_motifs else "Не обнаружены",
         "observation": f"Повторяющихся мотивов-кандидатов: {len(recurrent_motifs)}; сквозных: {len(corpus_findings)}"},
        {"name": "Отложенные ответы", "status": "Есть кандидаты" if candidate_callbacks else "Проверить вручную",
         "observation": f"Открытых петель: {len(loops)}; возможных точных возвратов в следующих разделах: {len(candidate_callbacks)}"},
        {"name": "Импульс продолжить", "status": "Проверить вручную",
         "observation": "Анализируются последние предложения разделов; клиффхэнгер не является обязательным"},
    ]
    return {
        "path": path,
        "metrics": {"words": total_words, "paragraphs": total_paragraphs,
                    "sentences": total_sentences, "sections": len(scenes)},
        "axes": axes,
        "scenes": scenes,
        "corpus_findings": corpus_findings,
        "candidate_callbacks": candidate_callbacks,
        "limitations": [
            "Не измеряет подсознательное воздействие, удовольствие, зависимость или вероятность дочитать.",
            "Не понимает подтекст и не определяет художественную силу; словарные совпадения — только кандидаты.",
            "Не исправляет исходный текст и не навязывает клиффхэнгеры, конфликт или эмоциональные слова."
        ],
    }


def analyze_corpus(documents: list[tuple[str, str]], rules: dict) -> dict:
    """Analyze files and find configured motif echoes across chapters."""
    reports = [analyze_engagement(path, text, rules) for path, text in documents]
    global_motifs: dict[str, list[str]] = defaultdict(list)
    for report in reports:
        for scene in report["scenes"]:
            for motif in scene["motif_mentions"]:
                global_motifs[motif["motif"]].append(report["path"])
    echoes = []
    for motif, paths in sorted(global_motifs.items()):
        unique_paths = list(dict.fromkeys(paths))
        if len(unique_paths) >= 2:
            echoes.append({
                "motif": motif, "files": unique_paths, "mentions_in_analyzed_sections": len(paths),
                "message": "Деталь возвращается в разных файлах. Проверьте, возникает ли новый смысловой слой и не является ли повтор случайным."
            })
    callbacks = [
        dict(callback, opened_in=report["path"], returned_in="поздний раздел того же файла")
        for report in reports for callback in report.get("candidate_callbacks", [])
    ]
    for index, report in enumerate(reports):
        for scene in report["scenes"]:
            for loop in scene["open_loops"]:
                for anchor in loop.get("anchors", []):
                    if len(anchor) < 7 or anchor in {"никита", "человек", "женщина", "мужчина", "время", "история"}:
                        continue
                    for later_path, later_text in documents[index + 1:]:
                        later_words = {token.norm for token in tokenize(prose_view(later_text))}
                        if anchor in later_words:
                            callbacks.append({
                                "anchor": anchor, "opened_in": report["path"], "returned_in": later_path,
                                "message": "Слово из возможной открытой петли встречается в более позднем файле. Проверьте, связан ли возврат с тем же вопросом и получает ли он ответ."
                            })
    return {
        "files": reports, "cross_file_echoes": echoes, "candidate_callbacks": callbacks,
        "corpus_metrics": {
            "files": len(reports), "words": sum(report["metrics"]["words"] for report in reports),
            "sections": sum(report["metrics"]["sections"] for report in reports)
        }
    }
