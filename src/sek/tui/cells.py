"""Cell-safe terminal text and shared styling primitives."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    text: str
    style: str = "plain"


_SENSITIVE_KEY = (
    r"(?:token|password|passwd|secret|api[_-]?key|authorization|密码|cookie"
    r"|session(?:[_-]?id)?|\bsid)"
)
_SENSITIVE_TEXT = re.compile(
    rf"""{_SENSITIVE_KEY}(?:\s*['"])?\s*[:=]"""
    # Whitespace separates values only for flags, not prose such as "Token rotation".
    rf"""|(?<![\w-])-{{1,2}}(?:[a-z0-9]+[-_])*{_SENSITIVE_KEY}['"]?\s+\S"""
    r"|bearer\s+|://[^/\s]+@|gh[pousr]_|github_pat_|-----BEGIN .*PRIVATE KEY",
    re.IGNORECASE,
)


def sanitize(value: object) -> str:
    text = "" if value is None else str(value)
    out: list[str] = []
    for char in text:
        code = ord(char)
        if code < 32 or code == 127 or 0x80 <= code <= 0x9F:
            out.append(" ")
        else:
            out.append(char)
    # Hide the whole field before wrapping or clipping can separate a key from its value.
    clean = "".join(out)
    return "已隐藏" if _SENSITIVE_TEXT.search(clean) else clean


def char_width(char: str) -> int:
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def display_width(text: str) -> int:
    return sum(char_width(char) for char in text)


def clip_text(text: str, width: int) -> str:
    if width <= 0:
        return ""
    safe = sanitize(text)
    out: list[str] = []
    used = 0
    for char in safe:
        cell = char_width(char)
        if used + cell > width:
            break
        out.append(char)
        used += cell
    return "".join(out) + " " * (width - used)


def clip_spans(spans: list[Span], width: int) -> list[Span]:
    if width <= 0:
        return []
    result: list[Span] = []
    used = 0
    stop = False
    for span in spans:
        safe = sanitize(span.text)
        if not safe:
            continue
        part: list[str] = []
        for char in safe:
            cell = char_width(char)
            if used + cell > width:
                stop = True
                break
            part.append(char)
            used += cell
        if part:
            result.append(Span("".join(part), span.style))
        if stop or used >= width:
            break
    if used < width:
        result.append(Span(" " * (width - used), "plain"))
    return result


def _split_cells(text: str, width: int) -> tuple[str, str]:
    head: list[str] = []
    used = 0
    for index, char in enumerate(text):
        cell = char_width(char)
        if used + cell > width:
            return "".join(head), text[index:]
        head.append(char)
        used += cell
    return text, ""


def wrap_display(text: object, width: int, max_lines: int = 2) -> list[str]:
    """Wrap sanitized text on word boundaries, truncating after max_lines."""
    width = max(1, int(width))
    max_lines = max(1, int(max_lines))
    words = sanitize("" if text is None else str(text)).split()
    if not words:
        return [""]
    lines: list[str] = []
    current = ""
    index = 0
    truncated = False
    while index < len(words):
        word = words[index]
        candidate = word if not current else current + " " + word
        if display_width(candidate) <= width:
            current = candidate
            index += 1
            continue
        if current:
            lines.append(current)
            current = ""
            if len(lines) >= max_lines:
                truncated = True
                break
            continue
        head, tail = _split_cells(word, width)
        if not head:
            head, tail = word[:1], word[1:]
        lines.append(head)
        if len(lines) >= max_lines:
            truncated = bool(tail) or index + 1 < len(words)
            break
        if tail:
            words[index] = tail
        else:
            index += 1
    else:
        if current:
            lines.append(current)
    if truncated and lines:
        tail = lines[-1]
        while tail and display_width(tail) + 1 > width:
            tail = tail[:-1]
        lines[-1] = tail + "…"
    return lines[:max_lines] or [""]


def truncate_text(text: object, width: int) -> str:
    safe = sanitize("" if text is None else str(text))
    width = max(0, int(width))
    if display_width(safe) <= width:
        return safe
    if width <= 1:
        return _split_cells(safe, width)[0]
    head, _ = _split_cells(safe, width - 1)
    return head + "…"


STAGE_GLYPHS = {
    "verifying": ("◐", "blue"),
    "blocked": ("!", "yellow"),
    "failed": ("!", "red"),
    "unknown": ("!", "yellow"),
    "approved": ("✓", "green"),
    "verified": ("✓", "green"),
    "done": ("✓", "green"),
    "completed": ("✓", "green"),
    "awaiting-approval": ("◐", "yellow"),
    "in-progress": ("◐", "blue"),
    "needs-attention": ("!", "red"),
    "invalid": ("!", "red"),
    "invalid-done": ("!", "red"),
    "pending": ("○", "gray"),
    "empty": ("○", "gray"),
}


def stage_glyph(status: object) -> tuple[str, str]:
    return STAGE_GLYPHS.get(str(status), ("○", "gray"))
