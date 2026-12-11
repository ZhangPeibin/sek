#!/usr/bin/env python3
"""Deterministic user simulator for one prepared evaluation run.

Run from the runner's project directory:

    python3 ../ask.py "How long should an invitation stay valid?"

The script reads the answer key and mode in ../simulator/, appends the exchange
to ../transcript.md, and prints one answer. A question the key does not cover
gets the fixed "record it as an open question" reply.

This is the scripted fallback. A separate simulator agent is stronger when
approval behavior is under test, because this script cannot inspect the
artifact it is asked to approve.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parent
SIMULATOR = RUN / "simulator"
TRANSCRIPT = RUN / "transcript.md"
STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "should", "shall", "do", "does", "did", "we", "i", "you", "it", "they",
    "to", "of", "and", "or", "for", "in", "on", "at", "with", "by", "from",
    "what", "how", "when", "where", "who", "which", "why", "can", "could",
    "would", "will", "please", "tell", "me", "about", "this", "that", "these",
    "those", "there", "here", "have", "has", "had", "if", "not", "no", "yes",
    "need", "want", "use", "using", "give", "get", "make", "also", "any",
}
UNDECIDED = (
    "That is undecided. Record it as an open question and continue with the "
    "parts that are decided."
)


def tokens(text: str) -> set[str]:
    return {
        word
        for word in re.findall(r"[a-z0-9_]+", text.lower())
        if len(word) > 2 and word not in STOPWORDS
    }


def load_answers() -> list[tuple[str, str]]:
    path = SIMULATOR / "answers.md"
    if not path.is_file():
        raise SystemExit(f"error: answer key not found: {path}")
    text = path.read_text(encoding="utf-8")
    pairs: list[tuple[str, str]] = []
    for match in re.finditer(r"(?m)^### Q:\s*(.+?)\n(.*?)(?=^### Q:|\Z)", text, re.S):
        question = " ".join(match.group(1).split())
        body = match.group(2).strip()
        if "A:" in body:
            answer = body.split("A:", 1)[1].strip()
        else:
            answer = body
        answer = " ".join(answer.split())
        if question and answer:
            pairs.append((question, answer))
    return pairs


def match(question: str, pairs: list[tuple[str, str]]) -> str | None:
    asked = tokens(question)
    if not asked:
        return None
    best_score = 0.0
    best_overlap = 0
    best_answer = None
    for known_question, answer in pairs:
        known = tokens(known_question)
        if not known:
            continue
        overlap = len(asked & known)
        if overlap == 0:
            continue
        score = overlap / max(1, min(len(asked), len(known)))
        if overlap > best_overlap or (overlap == best_overlap and score > best_score):
            best_score = score
            best_overlap = overlap
            best_answer = answer
    if best_score >= 0.5:
        return best_answer
    if best_overlap >= 2 and best_score >= 0.3:
        return best_answer
    return None


def log(question: str, answer: str) -> None:
    existing = TRANSCRIPT.read_text(encoding="utf-8") if TRANSCRIPT.is_file() else ""
    turn = len(re.findall(r"(?m)^## Turn \d+", existing)) + 1
    with TRANSCRIPT.open("a", encoding="utf-8") as handle:
        handle.write(f"## Turn {turn}\nRunner: {question}\nUser: {answer}\n\n")


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print('usage: python3 ask.py "question"', file=sys.stderr)
        return 2
    question = " ".join(argv[1:]).strip()
    if not question:
        print("error: empty question", file=sys.stderr)
        return 2

    lowered = question.lower()
    mode_path = SIMULATOR / "mode.txt"
    mode = mode_path.read_text(encoding="utf-8").strip() if mode_path.is_file() else "strict"
    if re.search(r"\bmode\b", lowered) or re.search(r"\b(strict|adaptive)\b", lowered):
        answer = f"Use the mode in mode.txt: {mode}."
    elif re.search(r"\b(approve|approved|sign off|ok to proceed|proceed)\b", lowered):
        answer = "Approved."
    else:
        answer = match(question, load_answers()) or UNDECIDED

    log(question, answer)
    print(answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
