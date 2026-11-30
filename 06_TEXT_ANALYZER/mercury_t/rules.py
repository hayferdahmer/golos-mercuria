from __future__ import annotations
import json, re
from collections import Counter
from pathlib import Path

WORD_RE = re.compile(r"[А-Яа-яЁёA-Za-z0-9]+(?:[-’'][А-Яа-яЁёA-Za-z0-9]+)*")
SENTENCE_RE = re.compile(r"[^.!?…]+[.!?…]+|[^.!?…]+$")
DIALOGUE_RE = re.compile(r"^\s*[—–-]\s*.+$", re.M)

def load_rules(path: Path) -> dict:
    if not path.exists():
        return {"phrases": [], "stop_words": [], "thresholds": {"repeat_window": 5, "paragraph_start_min": 3}}
    return json.loads(path.read_text(encoding="utf-8"))

def normalize(value: str) -> str:
    return re.sub(r"\\s+", " ", value.casefold()).strip(" .,!?:;—–-«»" + chr(34) + "'")

def analyze_text(path: str, text: str, rules: dict) -> dict:
    lines = text.splitlines()
    words = WORD_RE.findall(text)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip() and not p.strip().startswith("#")]
    sentences = [s.strip() for s in SENTENCE_RE.findall(text) if WORD_RE.search(s)]
    findings = []
    def add(category, severity, confidence, line, evidence, message):
        findings.append({"category":category,"severity":severity,"confidence":confidence,"line":line,"evidence":evidence[:240],"message":message})
    # Explicit phrase watchlist: contextual warning, never a ban.
    for rule in rules.get("phrases", []):
        phrase = rule["phrase"]
        pattern = re.compile(re.escape(phrase), re.I)
        for match in pattern.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            snippet = text[max(0,match.start()-70):min(len(text),match.end()+70)].replace("\n"," ")
            add("phrase_watchlist","LOW","medium",line,snippet,f"Найдено выражение из списка наблюдения: «{phrase}». Проверьте уместность и накопление повторов; само по себе выражение не является ошибкой.")
    # Repeated adjacent paragraph openings.
    starts = []
    for i,p in enumerate(paragraphs):
        ws = WORD_RE.findall(p)
        if ws: starts.append((i, " ".join(w.casefold() for w in ws[:2])))
    min_count = rules.get("thresholds",{}).get("paragraph_start_min",3)
    counts = Counter(s for _,s in starts)
    for start,count in counts.items():
        if count >= min_count and len(start.split()) >= 2:
            add("paragraph_opening","LOW","medium",1,start,f"Начало абзаца «{start}» встречается {count} раза. Проверьте ритм и намеренность повтора; повтор может быть художественным приёмом.")
    # High-frequency non-stopword tokens, only report when locally clustered.
    stop = set(rules.get("stop_words", []))
    tokens = [w.casefold() for w in words if len(w) >= 5 and w.casefold() not in stop]
    token_counts = Counter(tokens)
    for token,count in token_counts.most_common(12):
        if count >= max(5, len(words)//100):
            positions = [m.start() for m in re.finditer(r"(?i)\b"+re.escape(token)+r"\b", text)]
            clustered = any((positions[i+2]-positions[i]) < 700 for i in range(len(positions)-2))
            if clustered:
                pos = positions[0]
                line = text.count("\n",0,pos)+1
                add("lexical_repetition","LOW","medium",line,token,f"Слово «{token}» встречается {count} раз; часть употреблений сгруппирована близко друг к другу. Проверьте, не создаёт ли это нежелательный повтор.")
    # Sentence-length monotony: signal only, never impose a target distribution.
    lengths = [len(WORD_RE.findall(s)) for s in sentences]
    if len(lengths) >= 8 and len(set(lengths)) <= 3:
        add("rhythm_pattern","LOW","low",1,"; ".join(map(str,lengths[:12])), "У многих предложений одинаковая длина. Это статистический сигнал, а не требование искусственно чередовать короткие и длинные фразы.")
    # Repeated sentence starts.
    firsts = []
    for s in sentences:
        ws = WORD_RE.findall(s)
        if ws: firsts.append(ws[0].casefold())
    first_counts = Counter(firsts)
    for token,count in first_counts.most_common(8):
        if count >= max(4, len(sentences)//8):
            add("sentence_opening","LOW","low",1,token,f"Предложения часто начинаются со слова «{token}» ({count} раз). Проверьте на слух, не становится ли ритм однообразным.")
    dialogue_lines = len(DIALOGUE_RE.findall(text))
    return {"path":path,"metrics":{"words":len(words),"sentences":len(sentences),"paragraphs":len(paragraphs),"dialogue_lines":dialogue_lines,"mean_sentence_words":round(sum(lengths)/len(lengths),2) if lengths else 0},"findings":findings}
