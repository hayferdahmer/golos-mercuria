from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

WORD_RE = re.compile(r"[А-Яа-яЁёA-Za-z0-9]+(?:[-’'][А-Яа-яЁёA-Za-z0-9]+)*")
SENTENCE_RE = re.compile(r"[^.!?…]+[.!?…]+|[^.!?…]+$")
PARAGRAPH_RE = re.compile(r"(?m)(?:^\s*\n)+|(?=^\s*#{1,6}\s)")
QUESTION_RE = re.compile(r"\?")
QUOTE_LINE_RE = re.compile(r"(?m)^\s*[—–-]\s*\S+")


def load_psycho_rules(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _paragraphs_with_lines(text: str) -> list[tuple[int, str]]:
    result = []
    for match in re.finditer(r"(?ms)^.*?(?=\n\s*\n|\Z)", text):
        value = match.group().strip()
        if not value or value.startswith("#"):
            continue
        result.append((text.count("\n", 0, match.start()) + 1, value))
    return result


def _axis(name: str, count: int, summary: str, minimum: int = 1) -> dict:
    if count >= minimum:
        status = "Есть признаки"
    elif count == 0:
        status = "Не обнаружено"
    else:
        status = "Слабый сигнал"
    return {"name": name, "status": status, "summary": summary, "evidence_count": count}


def analyze_engagement(path: str, text: str, rules: dict) -> dict:
    words = WORD_RE.findall(text)
    paragraphs = _paragraphs_with_lines(text)
    sentences = [s.strip() for s in SENTENCE_RE.findall(text) if WORD_RE.search(s)]
    findings: list[dict] = []

    def add(kind: str, line: int, evidence: str, message: str, confidence: str = "низкая") -> None:
        findings.append({
            "kind": kind,
            "line": line,
            "evidence": re.sub(r"\s+", " ", evidence)[:260],
            "message": message,
            "confidence": confidence,
        })

    lowered = text.casefold()
    question_count = len(QUESTION_RE.findall(text))
    curiosity_terms = rules.get("curiosity_terms", [])
    curiosity_hits = [term for term in curiosity_terms if term.casefold() in lowered]
    question_lines = [i + 1 for i, line in enumerate(text.splitlines()) if "?" in line]
    if question_count:
        add(
            "Вопросы и незакрытые петли",
            question_lines[0] if question_lines else 1,
            "Вопросительные конструкции присутствуют в тексте",
            f"Найдено вопросительных знаков: {question_count}; лексических маркеров любопытства: {len(curiosity_hits)}. Проверьте, создают ли они у читателя конкретный вопрос, а не просто риторическую интонацию."
        )
    else:
        add(
            "Вопросы и незакрытые петли", 1, "Явных вопросительных знаков нет",
            "Это не недостаток само по себе. Проверьте, возникает ли любопытство через действие, странную деталь, противоречие или обещание будущего ответа."
        )

    # Scene movement: lexical cues are deliberately broad and treated as weak evidence.
    cue_groups = rules.get("scene_cues", {})
    cue_hits = {}
    for group, terms in cue_groups.items():
        hits = [term for term in terms if term.casefold() in lowered]
        cue_hits[group] = hits
    movement_count = sum(bool(v) for v in cue_hits.values())
    if movement_count < 3:
        add(
            "Движение сцены", 1, "Автоматические маркеры цели / препятствия / выбора / изменения выражены слабо",
            "Проверьте сцену по цепочке: чего персонаж хочет сейчас → что мешает → что он делает → что меняется. Маркеры могут быть выражены поступком и не обязаны называться словами."
        )
    else:
        add(
            "Движение сцены", 1, "Обнаружены маркеры: " + "; ".join(f"{k}: {', '.join(v[:3])}" for k, v in cue_hits.items() if v),
            "Есть текстовые признаки движения сцены. Проверьте причинную связь: приводит ли препятствие к выбору или последствию, меняющему ситуацию?"
        )

    # Stakes and cost.
    stakes_terms = rules.get("stakes_terms", [])
    stakes_hits = [term for term in stakes_terms if term.casefold() in lowered]
    if not stakes_hits:
        add(
            "Ставки и цена", 1, "Словарь явных маркеров последствий не сработал",
            "Проверьте, что герой может потерять, кому причинит вред его выбор и почему происходящее важно именно сейчас. Ставки могут быть тихими и личными."
        )
    else:
        add(
            "Ставки и цена", 1, ", ".join(stakes_hits[:8]),
            f"Найдены возможные маркеры последствий ({len(stakes_hits)}). Само наличие слов не доказывает, что читатель почувствует цену происходящего."
        )

    # Emotional range and contrast.
    emotion = rules.get("emotion_groups", {})
    emotion_hits = {group: [term for term in terms if term.casefold() in lowered] for group, terms in emotion.items()}
    active_emotions = [group for group, hits in emotion_hits.items() if hits]
    if len(active_emotions) < 2:
        add(
            "Эмоциональная динамика", 1, "Недостаточно разных эмоциональных маркеров для автоматического сопоставления",
            "Проверьте, меняется ли эмоциональное состояние персонажа в самой сцене. Не добавляйте эмоции ради отчёта: сдержанность и эмоциональная пустота тоже могут быть намеренными."
        )
    else:
        add(
            "Эмоциональная динамика", 1, "Эмоциональные группы: " + ", ".join(active_emotions),
            "В тексте встречаются разные эмоциональные поля. Проверьте, есть ли переход, конфликт чувств или разрыв между внешним поведением и внутренним состоянием."
        )

    # Motif / rereadability candidates: repeated configured motifs and spaced lexical echoes.
    motifs = rules.get("motifs", [])
    motif_hits = [m for m in motifs if lowered.count(m.casefold()) >= 2]
    content_words = [w.casefold() for w in words if len(w) >= 6]
    counts = Counter(content_words)
    echo_stop = set(rules.get("echo_stop_words", []))\n    echo_candidates = [w for w, c in counts.most_common(30) if c >= 3 and w not in echo_stop and lowered.find(w) >= 0][:10]
    if motif_hits or echo_candidates:
        add(
            "Мотивы и потенциал перечитывания", 1,
            "Повторяющиеся мотивы: " + ", ".join(motif_hits[:8]) + "; лексические эхо-кандидаты: " + ", ".join(echo_candidates[:8]),
            "Повтор может связывать удалённые эпизоды и менять смысл при перечитывании, но может быть и случайностью. Проверьте, возвращается ли деталь в новом контексте и получает ли дополнительный смысл."
        )
    else:
        add(
            "Мотивы и потенциал перечитывания", 1, "Устойчивые повторяющиеся мотивы по текущему словарю не обнаружены",
            "Проверьте, есть ли ранние детали, которые позднее приобретают второй смысл. Это может быть предмет, жест, фраза, документ, образ или противоречие."
        )

    # Paragraph / sentence rhythm variation.
    sentence_lengths = [len(WORD_RE.findall(s)) for s in sentences]
    paragraph_lengths = [len(WORD_RE.findall(p)) for _, p in paragraphs]
    rhythm_variety = len(set(sentence_lengths)) if sentence_lengths else 0
    paragraph_variety = len(set(paragraph_lengths)) if paragraph_lengths else 0
    if len(sentences) >= 6 and rhythm_variety <= 2:
        add(
            "Ритм и смена темпа", 1, f"Различных длин предложений: {rhythm_variety}",
            "Возможна монотонность синтаксического рисунка. Но ровный ритм может быть осознанным голосом или состоянием героя — проверяйте чтением вслух, не статистикой."
        )
    else:
        add(
            "Ритм и смена темпа", 1, f"Различных длин предложений: {rhythm_variety}; длин абзацев: {paragraph_variety}",
            "Статистика показывает вариативность формы, но не оценивает музыкальность прозы. Проверьте, совпадает ли темп с напряжением сцены."
        )

    # Ending hook: inspect only the last non-heading paragraph, with cautious pattern cues.
    ending = paragraphs[-1] if paragraphs else (1, "")
    ending_line, ending_text = ending
    ending_words = WORD_RE.findall(ending_text)
    hook_patterns = rules.get("ending_hook_terms", [])
    ending_hits = [term for term in hook_patterns if term.casefold() in ending_text.casefold()]
    ending_has_question = "?" in ending_text
    if ending_has_question or ending_hits:
        add(
            "Финальный импульс сцены", ending_line, ending_text,
            "Финал содержит возможный крючок (вопрос или маркер решения / угрозы / открытия). Проверьте, рождает ли он желание продолжить, а не только обрывает сцену."
        )
    else:
        add(
            "Финальный импульс сцены", ending_line, ending_text,
            "Явный лексический маркер крючка не найден. Это не приговор: сильный финал может быть образом, поступком, эмоциональным сдвигом или тихим осознанием. Оцените его после короткой паузы."
        )

    axes = [
        _axis("Любопытство и открытые вопросы", question_count + len(curiosity_hits), f"Вопросительные знаки: {question_count}; маркеры любопытства: {len(curiosity_hits)}"),
        _axis("Цель, препятствие и изменение", movement_count, f"Групп сценического движения с маркерами: {movement_count}", 3),
        _axis("Ставки и последствия", len(stakes_hits), f"Найдено маркеров: {len(stakes_hits)}"),
        _axis("Эмоциональная динамика", len(active_emotions), f"Эмоциональных групп с маркерами: {len(active_emotions)}", 2),
        _axis("Мотивы и перечитываемость", len(motif_hits) + len(echo_candidates), f"Мотивов: {len(motif_hits)}; эхо-кандидатов: {len(echo_candidates)}"),
        _axis("Импульс продолжить чтение", int(ending_has_question or bool(ending_hits)), "Есть вопрос или словесный маркер крючка" if ending_has_question or ending_hits else "Автоматический маркер финального крючка не найден"),
    ]

    return {
        "path": path,
        "metrics": {
            "words": len(words),
            "sentences": len(sentences),
            "paragraphs": len(paragraphs),
            "dialogue_lines": len(QUOTE_LINE_RE.findall(text)),
            "questions": question_count,
        },
        "axes": axes,
        "findings": findings,
    }
