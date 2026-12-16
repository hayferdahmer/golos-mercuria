"""Shared, dependency-free Russian prose parsing helpers.

This module extracts observable structure only. It deliberately does not claim
to understand semantics, grammar, subtext, or authorial intent.
"""
from __future__ import annotations

from dataclasses import dataclass
from bisect import bisect_right
import re

WORD_RE = re.compile(r"[А-Яа-яЁёA-Za-z0-9]+(?:[-‑’'][А-Яа-яЁёA-Za-z0-9]+)*")
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s{0,3}(\x60\x60\x60+|~~~+)(?:[A-Za-z0-9_+.-]+)?\s*$")
SCENE_BREAK_RE = re.compile(r"^\s*(?:(?:\*\s*){3,}|-{3,}|_{3,})\s*$")
ABBREVIATIONS = (
    "т. д.", "т. п.", "т. е.", "т.е.", "т.д.", "т.п.", "и т. д.", "и т. п.",
    "г.", "ул.", "пер.", "пр-т.", "им.", "стр.", "рис.", "табл.", "см.",
    "др.", "проф.", "доц.", "акад.", "канд.", "д-р.", "руб.", "коп.",
)

@dataclass(frozen=True)
class Paragraph:
    text: str
    line: int
    start: int
    end: int

@dataclass(frozen=True)
class Sentence:
    text: str
    line: int
    start: int
    end: int
    paragraph_index: int

@dataclass(frozen=True)
class Token:
    text: str
    norm: str
    line: int
    start: int
    end: int


def newline_offsets(text: str) -> list[int]:
    return [match.start() for match in re.finditer("\\n", text)]


def line_number_at(offset: int, offsets: list[int]) -> int:
    return bisect_right(offsets, offset) + 1


def _mask_range(chars: list[str], start: int, end: int) -> None:
    for i in range(start, end):
        if chars[i] not in "\r\n":
            chars[i] = " "


def prose_view(text: str, exclude_note_sections: bool = True) -> str:
    """Mask Markdown scaffolding while preserving source offsets and line breaks."""
    chars = list(text)
    lines = text.splitlines(keepends=True)
    offset = 0
    in_fence: str | None = None
    in_comment = False
    in_frontmatter = bool(lines and lines[0].strip() == "---")
    skip_notes = False
    for raw in lines:
        line = raw.rstrip("\r\n")
        end = offset + len(raw)
        if in_frontmatter:
            _mask_range(chars, offset, end)
            if offset > 0 and line.strip() == "---":
                in_frontmatter = False
            offset = end
            continue
        fence = FENCE_RE.match(line)
        if in_fence:
            _mask_range(chars, offset, end)
            if fence and fence.group(1)[0] == in_fence:
                in_fence = None
            offset = end
            continue
        if fence:
            in_fence = fence.group(1)[0]
            _mask_range(chars, offset, end)
            offset = end
            continue
        heading = HEADING_RE.match(line)
        if heading:
            heading_name = re.sub(r"[*_~\\x60]", "", heading.group(1)).strip().casefold()
            if exclude_note_sections and heading_name in {"заметки", "авторские заметки", "рабочие заметки", "редакторские заметки"}:
                skip_notes = True
            elif skip_notes:
                skip_notes = False
            _mask_range(chars, offset, end)
            offset = end
            continue
        if skip_notes:
            _mask_range(chars, offset, end)
            offset = end
            continue
        pos = 0
        while pos < len(line):
            if in_comment:
                close = line.find("-->", pos)
                if close < 0:
                    _mask_range(chars, offset + pos, end)
                    pos = len(line)
                else:
                    _mask_range(chars, offset + pos, offset + close + 3)
                    pos = close + 3
                    in_comment = False
            else:
                open_at = line.find("<!--", pos)
                if open_at < 0:
                    break
                close = line.find("-->", open_at + 4)
                if close < 0:
                    _mask_range(chars, offset + open_at, end)
                    in_comment = True
                    pos = len(line)
                else:
                    _mask_range(chars, offset + open_at, offset + close + 3)
                    pos = close + 3
        if SCENE_BREAK_RE.match(line):
            _mask_range(chars, offset, end)
        offset = end
    view = "".join(chars)
    view = re.sub(r"\x60[^\x60\n]*\x60", lambda m: " " * len(m.group()), view)
    view = re.sub(r"https?://\S+|www\.\S+", lambda m: " " * len(m.group()), view, flags=re.I)
    view = re.sub(r"\]\([^)]*\)", lambda m: "]" + " " * (len(m.group()) - 1), view)
    return view


def extract_paragraphs(view: str) -> list[Paragraph]:
    result: list[Paragraph] = []
    offsets = newline_offsets(view)
    for match in re.finditer(r"\S(?:.*?\S)?(?=\n\s*\n|\Z)", view, flags=re.S):
        value = match.group().strip()
        if value:
            result.append(Paragraph(value, line_number_at(match.start(), offsets), match.start(), match.end()))
    return result


def tokenize(view: str) -> list[Token]:
    offsets = newline_offsets(view)
    return [Token(m.group(), m.group().casefold().replace("ё", "е"),
                  line_number_at(m.start(), offsets), m.start(), m.end())
            for m in WORD_RE.finditer(view)]


def split_sentences(view: str, paragraphs: list[Paragraph] | None = None) -> list[Sentence]:
    """Conservative sentence segmentation with common Russian abbreviations protected."""
    paragraphs = paragraphs if paragraphs is not None else extract_paragraphs(view)
    offsets = newline_offsets(view)
    result: list[Sentence] = []
    for p_index, paragraph in enumerate(paragraphs):
        s = paragraph.text
        protected = s
        for abbr in sorted(ABBREVIATIONS, key=len, reverse=True):
            protected = re.sub(re.escape(abbr), lambda m: m.group().replace(".", "\u2024"), protected, flags=re.I)
        protected = re.sub(r"\b([А-ЯЁ])\.(?=\s*[А-ЯЁ]\.)", lambda m: m.group(1) + "\u2024", protected)
        protected = re.sub(r"\b([А-ЯЁ])\.(?=\s*[А-ЯЁ][а-яё])", lambda m: m.group(1) + "\u2024", protected)
        start = 0
        i = 0
        while i < len(protected):
            if protected[i] in ".!?…":
                if protected[i] == "." and i > 0 and i + 1 < len(protected) and protected[i - 1].isdigit() and protected[i + 1].isdigit():
                    i += 1
                    continue
                j = i + 1
                while j < len(protected) and protected[j] in ".!?…\"'»)]}”:;":
                    j += 1
                left = protected[start:i].strip()
                if WORD_RE.search(left):
                    raw = s[start:j].strip()
                    leading = len(s[start:j]) - len(s[start:j].lstrip())
                    actual_start = paragraph.start + start + leading
                    actual_end = paragraph.start + j
                    result.append(Sentence(raw, line_number_at(actual_start, offsets),
                                           actual_start, actual_end, p_index))
                start = j
                i = j
            else:
                i += 1
        tail = protected[start:].strip()
        if WORD_RE.search(tail):
            raw = s[start:].strip()
            leading = len(s[start:]) - len(s[start:].lstrip())
            actual_start = paragraph.start + start + leading
            result.append(Sentence(raw, line_number_at(actual_start, offsets),
                                   actual_start, paragraph.end, p_index))
    return result


def phrase_pattern(phrase: str) -> re.Pattern[str]:
    pieces = []
    for piece in phrase.split():
        if not piece:
            continue
        if piece.endswith("*"):
            pieces.append(re.escape(piece[:-1]) + r"[А-Яа-яЁёA-Za-z0-9-]*")
        else:
            pieces.append(re.escape(piece))
    if not pieces:
        return re.compile(r"(?!)")
    return re.compile(r"(?<![А-Яа-яЁёA-Za-z0-9‑’'-])" + r"\s+".join(pieces) +
                      r"(?![А-Яа-яЁёA-Za-z0-9‑’'-])", re.I)


def phrase_occurrences(view: str, phrase: str) -> list[re.Match[str]]:
    return list(phrase_pattern(phrase).finditer(view))


def line_excerpt(text: str, line: int, max_chars: int = 240) -> str:
    lines = text.splitlines()
    if not lines:
        return ""
    idx = max(0, min(len(lines) - 1, line - 1))
    return lines[idx].strip()[:max_chars]


def markdown_sections(text: str) -> list[tuple[str, int, str]]:
    """Split at Markdown headings and scene breaks, but never inside fenced code."""
    lines = text.splitlines()
    sections: list[tuple[str, int, list[str]]] = []
    current_title = "Текст без явного деления на сцены"
    line_offset = 0
    if lines and lines[0].strip() == "---":
        closing = next((index for index in range(1, len(lines)) if lines[index].strip() == "---"), None)
        if closing is not None:
            line_offset = closing + 1
            lines = lines[closing + 1:]
    current_line = line_offset + 1
    body: list[str] = []
    in_fence: str | None = None
    for relative_number, line in enumerate(lines, 1):
        number = relative_number + line_offset
        fence = FENCE_RE.match(line)
        if in_fence:
            body.append(line)
            if fence and fence.group(1)[0] == in_fence:
                in_fence = None
            continue
        if fence:
            in_fence = fence.group(1)[0]
            body.append(line)
            continue
        heading = HEADING_RE.match(line)
        if heading:
            if any(x.strip() for x in body):
                sections.append((current_title, current_line, body))
            current_title = re.sub(r"[*_~\\x60]", "", heading.group(1)).strip()
            current_line = number + 1
            body = []
        elif SCENE_BREAK_RE.match(line):
            if any(x.strip() for x in body):
                sections.append((current_title, current_line, body))
            current_title = f"Сцена после разделителя (строка {number})"
            current_line = number + 1
            body = []
        else:
            body.append(line)
    if any(x.strip() for x in body):
        sections.append((current_title, current_line, body))
    return [(title, start, "\n".join(body)) for title, start, body in sections]


def discover_drafts(root: str | None = None) -> list[str]:
    """Discover chapter drafts without double-counting chapter-IV scene fragments."""
    from pathlib import Path
    base = Path(root or ".")

    def is_redirect_stub(path: Path) -> bool:
        try:
            content = path.read_text(encoding="utf-8-sig").casefold()
        except OSError:
            return False
        first_line = content.splitlines()[0] if content.splitlines() else ""
        return (
            "прежняя часть" in first_line
            and "материал объединён" in content
            and "не является самостоятельным продолжением" in content
        )

    def eligible(path: Path) -> bool:
        return (
            path.is_file()
            and path.suffix.casefold() == ".md"
            and path.name.casefold() not in {"readme.md", "index.md"}
            and not is_redirect_stub(path)
        )

    def natural_key(path):
        return [int(part) if part.isdigit() else part.casefold()
                for part in re.split(r"(\d+)", path.as_posix())]

    files = []
    for chapter in base.glob("02_CHAPTER_*"):
        draft = chapter / "draft"
        if draft.is_dir():
            files.extend(path for path in draft.rglob("*.md") if eligible(path))

    for chapter in base.glob("03_CHAPTER_*"):
        draft = chapter / "draft"
        if not draft.is_dir():
            continue
        full_drafts = sorted(
            (path for path in draft.glob("chapter-*-full-draft-v*.md") if eligible(path)),
            key=natural_key,
        )
        if full_drafts:
            files.append(full_drafts[-1])
        else:
            files.extend(path for path in draft.rglob("*.md") if eligible(path))

    return [path.as_posix() for path in sorted(files, key=natural_key)]
