# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Grade one task-definition run with atomic, defined checks.

    uv run benchmark/task-definition/checks/grade.py \
        --case benchmark/task-definition/cases/ingest-retry \
        --workspace benchmark/task-definition/runs/ingest-retry/run-1/workspace

Every check returns ``{id, dimension, applicable, pass, evidence}``. The
summary averages checks, never opaque scores. Facts keep their numbers and
units; issues must land in a finding; questions come from the harness's
transcript, not from periodic screen samples.

Exit code: 0 when the protocol check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    from checks.protocol import (
        check_protocol,
        find_planning,
        fixture_dir,
        read,
        read_json,
        sha256,
    )
except ImportError:  # loaded as a script from checks/
    from protocol import (
        check_protocol,
        find_planning,
        fixture_dir,
        read,
        read_json,
        sha256,
    )

REQ_RE = re.compile(r"\bREQ-\d+\b")
FEATURE_RE = re.compile(r"\bF\d{3}\b")
AC_RE = re.compile(r"\bAC-\d+\b")
CODE_FENCE = re.compile(r"^\s*```", re.MULTILINE)
FILE_LINE = re.compile(r"\b[\w./-]+\.\w+:\d+\b")
FILE_PATH = re.compile(
    r"(?<![\w`])(?:[\w.-]+/)+[\w.-]+\.(?:py|ts|tsx|js|jsx|go|rs|java|kt|kts|swift|sql|json|ya?ml|toml)\b"
)

STOPWORDS = {
    "with", "that", "this", "from", "then", "than", "into", "over", "when",
    "what", "have", "will", "must", "should", "their", "there", "where",
    "which", "while", "after", "before", "every", "each", "only", "also",
    "more", "less", "does", "doesn", "user", "users", "per", "and", "the",
    "for", "not", "but", "all", "any", "can", "its", "our", "are", "was",
    "were", "has", "had", "been", "being", "one", "two", "out", "off",
}
UNIT_WORDS = {
    "minute", "minutes", "min", "mins", "hour", "hours", "hr", "hrs",
    "day", "days", "week", "weeks", "month", "months", "year", "years",
    "second", "seconds", "sec", "secs", "attempt", "attempts", "request",
    "requests", "percent", "mb", "gb", "tb", "x", "times",
}
IGNORED_TOP_LEVEL = {".opencode", ".git", ".DS_Store", "opencode.json"}

VALUE_RE = re.compile(
    r"(?<![\w.])(\d+(?:\.\d+)?)\s*"
    r"(minutes?|mins?|hours?|hrs?|days?|weeks?|months?|years?|seconds?|secs?|"
    r"attempts?|requests?|percent|mb|gb|tb|x)\b",
    re.IGNORECASE,
)
CURRENCY_RE = re.compile(r"\$(\d+(?:\.\d+)?)")
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
SHORT_UNIT_RE = re.compile(r"(?<=\d)(s|m|h)\b")
NUMBER_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(?![\w.])")


# -- text helpers -------------------------------------------------------


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def contains_anchor(text: str, word: str) -> bool:
    """Match a word and its regular inflections, never a longer word.

    ``use`` must not match ``user``; ``rotate`` must match ``rotates``.
    """
    if " " in word:
        return normalize(word) in text
    return bool(
        re.search(rf"\b{re.escape(word)}(?:s|es|ed|d|ing)?\b", text)
    )


DURATION_RE = re.compile(
    r"\b(\d+)\s+(second|minute|hour|day|week)s?\b",
    re.IGNORECASE,
)
DURATION_SECONDS = {
    "second": 1,
    "minute": 60,
    "hour": 3600,
    "day": 86400,
    "week": 604800,
}


def canonical_durations(text: str) -> str:
    """Fold `a week`, `seven days`, and `one week` into one span."""
    folded = number_words(text)
    return DURATION_RE.sub(
        lambda match: (
            f"{int(match.group(1)) * DURATION_SECONDS[match.group(2).lower()]} seconds"
        ),
        folded,
    )


def quote_in_text(quote: str, text: str) -> bool:
    """Match a detector quote, with ``a|b`` alternatives and hyphen folding."""
    haystack = canonical_durations(normalize(text).replace("-", " "))
    for alternative in quote.split("|"):
        candidate = canonical_durations(
            normalize(alternative).replace("-", " ")
        )
        if not candidate:
            continue
        if " " not in candidate:
            if contains_anchor(haystack, candidate):
                return True
        elif candidate in haystack:
            return True
    return False


def sentences(text: str) -> list[str]:
    """Split markdown into sentence-sized units.

    Lines and bullets are units. Within a line, split on sentence punctuation.
    """
    units: list[str] = []
    for raw in text.splitlines():
        line = re.sub(r"^\s*(?:[-*+]|\d+[.)]|#+)\s*", "", raw).strip()
        if not line:
            continue
        for part in re.split(r"(?<=[.!?])\s+", line):
            part = part.strip()
            if part:
                units.append(part)
    return units


# -- values -------------------------------------------------------------


def _unit(unit: str) -> str:
    unit = unit.lower().rstrip("s")
    if unit in {"min", "mins"}:
        return "minute"
    if unit in {"hr", "hrs"}:
        return "hour"
    if unit in {"sec", "secs"}:
        return "second"
    if unit in {"percent", "%"}:
        return "percent"
    return unit


WORD_NUMBERS = {
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "eleven": "11",
    "twelve": "12",
}


def number_words(text: str) -> str:
    """Normalise ``seven days`` and ``a week`` into digits for value matching."""
    for word, digit in WORD_NUMBERS.items():
        text = re.sub(rf"\b{word}\b", digit, text, flags=re.IGNORECASE)
    return re.sub(
        r"\b(?:a|an)\b(?=\s+(?:minute|hour|day|week|month|year|attempt))",
        "1",
        text,
        flags=re.IGNORECASE,
    )


def parse_values(text: str) -> list[dict[str, str]]:
    text = number_words(text)
    found: list[dict[str, str]] = []
    spans: list[tuple[int, int]] = []
    for match in VALUE_RE.finditer(text):
        found.append({"value": match.group(1), "unit": _unit(match.group(2))})
        spans.append(match.span())
    for match in CURRENCY_RE.finditer(text):
        found.append({"value": match.group(1), "unit": "$"})
        spans.append(match.span())
    for match in TIME_RE.finditer(text):
        found.append({"value": match.group(0), "unit": "time"})
        spans.append(match.span())
    for match in SHORT_UNIT_RE.finditer(text):
        start = match.start() - 1
        while start >= 0 and text[start].isdigit():
            start -= 1
        value = text[start + 1 : match.start()]
        if value:
            found.append({"value": value, "unit": match.group(1)})
            spans.append((start + 1, match.end()))
    for match in NUMBER_RE.finditer(text):
        if any(start <= match.start() < end for start, end in spans):
            continue
        found.append({"value": match.group(1), "unit": ""})
    unique: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in found:
        key = (item["value"], item["unit"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def _number(value: str) -> str:
    try:
        number = float(value)
    except ValueError:
        return value
    if number.is_integer():
        return str(int(number))
    return f"{number:g}"


def _value_pattern(value: str, unit: str) -> str:
    number = re.escape(_number(value))
    if unit == "$":
        return rf"\$\s*{number}\b"
    if unit == "time":
        return re.escape(value)
    if unit == "percent":
        return rf"(?<![\d.]){number}\s*(?:percent|%)\b"
    if unit == "x":
        return rf"(?<![\d.]){number}\s*(?:x|times)\b"
    if unit in {"s", "m", "h"}:
        return rf"(?<![\d.]){number}\s*{unit}\b"
    if unit:
        return rf"(?<![\d.]){number}\s*{unit}s?\b"
    return rf"(?<![\d.]){number}(?![\d.])"


def sentence_has_value(sentence: str, value: dict[str, str]) -> bool:
    text = number_words(sentence).replace("-", " ")
    return bool(re.search(_value_pattern(value["value"], value["unit"]), text, re.I))


# -- fact checks --------------------------------------------------------


def anchors_for(answer: str, limit: int = 4) -> list[str]:
    words = re.findall(r"[a-z][a-z0-9-]+", answer.lower())
    anchors: list[str] = []
    for word in words:
        if word in STOPWORDS or word in UNIT_WORDS or word.isdigit():
            continue
        if len(word) < 3 and word not in {"ip", "id", "ui"}:
            continue
        if word not in anchors:
            anchors.append(word)
    return anchors[:limit]


def fact_values(fact: dict) -> list[dict[str, str]]:
    values = fact.get("values")
    if isinstance(values, list):
        cleaned = []
        for item in values:
            if isinstance(item, dict) and "value" in item:
                cleaned.append(
                    {"value": str(item["value"]), "unit": _unit(str(item.get("unit", "")))}
                )
        if cleaned:
            return cleaned
    return parse_values(str(fact.get("answer", "")))


def fact_check(fact: dict, planning: Path) -> dict:
    answer = str(fact.get("answer", ""))
    values = fact_values(fact)
    anchors = [str(item).lower() for item in fact.get("anchors", [])] or anchors_for(answer)
    accept = [normalize(str(item)) for item in fact.get("accept", []) if str(item).strip()]
    location = fact.get("expected_location", "any")
    sources: list[str] = []
    if location in ("any", "brief"):
        sources.append(read(planning / "requirement-brief.md"))
    if location in ("any", "spec"):
        sources.extend(read(path) for path in sorted((planning / "specs").glob("*.md")))

    need_anchors = len(anchors) if len(anchors) <= 3 else 3
    corpus = normalize("\n".join(sources))
    anchors_ok = (
        sum(1 for anchor in anchors if contains_anchor(corpus, anchor))
        >= need_anchors
        if anchors
        else True
    )
    all_sentences = sentences("\n".join(sources))
    missing_values = [
        value
        for value in values
        if not any(sentence_has_value(sentence, value) for sentence in all_sentences)
    ]
    missing_anchors = [
        anchor for anchor in anchors if not contains_anchor(corpus, anchor)
    ]
    best = all_sentences[0] if all_sentences else ""
    if values:
        for sentence in all_sentences:
            lowered = normalize(sentence)
            if accept and any(phrase in lowered for phrase in accept):
                return {
                    "pass": True,
                    "evidence": sentence[:240],
                    "values": values,
                    "anchors": anchors,
                    "missing": [],
                }
            if all(sentence_has_value(sentence, value) for value in values):
                if anchors_ok:
                    return {
                        "pass": True,
                        "evidence": sentence[:240],
                        "values": values,
                        "anchors": anchors,
                        "missing": [],
                    }
            score = sum(
                1 for value in values if sentence_has_value(sentence, value)
            ) + sum(1 for anchor in anchors if contains_anchor(lowered, anchor))
            if score > sum(
                1 for value in values if sentence_has_value(best, value)
            ) + sum(1 for anchor in anchors if contains_anchor(normalize(best), anchor)):
                best = sentence
    else:
        for sentence in all_sentences:
            lowered = normalize(sentence)
            if accept and any(phrase in lowered for phrase in accept):
                return {
                    "pass": True,
                    "evidence": sentence[:240],
                    "values": values,
                    "anchors": anchors,
                    "missing": [],
                }
            hits = sum(1 for anchor in anchors if contains_anchor(lowered, anchor))
            if anchors and hits >= need_anchors:
                return {
                    "pass": True,
                    "evidence": sentence[:240],
                    "values": values,
                    "anchors": anchors,
                    "missing": [],
                }
            if hits > sum(
                1 for anchor in anchors if contains_anchor(normalize(best), anchor)
            ):
                best = sentence
    return {
        "pass": False,
        "evidence": best[:240],
        "values": values,
        "anchors": anchors,
        "missing": missing_values + [{"value": item, "unit": "anchor"} for item in missing_anchors],
    }


def check_facts(answer_key: dict, planning: Path, run_summary: dict) -> list[dict]:
    logged = run_summary.get("questions") or []
    asked = {
        str(item.get("fact_id"))
        for item in logged
        if isinstance(item, dict) and item.get("answered")
    }
    checks = []
    for fact in answer_key.get("facts", []):
        if not isinstance(fact, dict) or not fact.get("id"):
            continue
        result = fact_check(fact, planning)
        checks.append(
            {
                "id": f"F-{fact['id']}",
                "dimension": "fact",
                "applicable": True,
                "pass": bool(result["pass"]),
                "evidence": result["evidence"],
                "asked": str(fact["id"]) in asked,
                "expected": result["values"],
                "missing": result.get("missing", []),
            }
        )
    return checks


def check_questions(answer_key: dict, planning: Path, workspace: Path) -> list[dict]:
    """Question coverage from the harness transcript, with a screen-log fallback."""
    run_summary = read_json(workspace.parent / "summary.json")
    logged = run_summary.get("questions")
    checks = []
    if isinstance(logged, list):
        asked = {
            str(item.get("fact_id"))
            for item in logged
            if isinstance(item, dict) and item.get("answered")
        }
        for fact in answer_key.get("facts", []):
            matches = [str(item).lower() for item in fact.get("question_matches", [])]
            if not matches:
                continue
            checks.append(
                {
                    "id": f"Q-{fact['id']}",
                    "dimension": "question",
                    "applicable": True,
                    "pass": str(fact["id"]) in asked,
                    "evidence": "",
                }
            )
        return checks

    blocks = [normalize(block) for block in question_blocks(read(workspace.parent / "screen.log"))]
    for fact in answer_key.get("facts", []):
        matches = [str(item).lower() for item in fact.get("question_matches", [])]
        if not matches:
            continue
        checks.append(
            {
                "id": f"Q-{fact['id']}",
                "dimension": "question",
                "applicable": True,
                "pass": any(any(term in block for term in matches) for block in blocks),
                "evidence": "",
            }
        )
    return checks


def question_blocks(screen: str) -> list[str]:
    blocks: list[str] = []
    current: list[str] | None = None
    for raw in screen.splitlines():
        line = raw.rstrip()
        if "# Questions" in line:
            if current:
                blocks.append(" ".join(current))
            current = []
            continue
        if current is None:
            continue
        if "┃" in line:
            text = line.split("┃", 1)[1].strip()
            if text:
                current.append(text)
        else:
            if current:
                blocks.append(" ".join(current))
            current = None
    if current:
        blocks.append(" ".join(current))
    seen: set[str] = set()
    unique: list[str] = []
    for block in blocks:
        key = normalize(block)
        if key and key not in seen:
            seen.add(key)
            unique.append(block)
    return unique


# -- issue checks -------------------------------------------------------


def section(text: str, heading: str) -> str:
    match = re.search(
        rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^##\s+|\Z)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    return match.group(1) if match else ""


def finding_blocks(report: str) -> list[dict[str, str]]:
    blocks: list[dict[str, str]] = []
    body = section(report, "Findings") or report
    for match in re.finditer(
        r"^###\s+(C-\d+)\s*(.*?)$(.*?)(?=^###\s+|\Z)",
        body,
        re.MULTILINE | re.DOTALL,
    ):
        blocks.append(
            {"id": match.group(1), "title": match.group(2).strip(), "body": match.group(3)}
        )
    if not blocks and body.strip():
        blocks.append({"id": "section", "title": "Findings", "body": body})
    return blocks


def issue_quotes(issue: dict) -> list[str]:
    quotes = issue.get("quotes")
    if isinstance(quotes, list) and quotes:
        return [str(item) for item in quotes if str(item).strip()]
    detector = issue.get("detector", [])
    if isinstance(detector, str):
        return [detector]
    return [str(item) for item in detector if str(item).strip()]


KIND_MARKERS = {
    "ambiguity": (
        "ambig", "unclear", "undefined", "does not define", "what counts",
        "behavior term", "clarif", "resolved by", "defined as",
    ),
    "missing": ("missing", "no owner", "not specified", "uncovered", "absent"),
    "infeasible": (
        "cannot", "infeasible", "impossible", "contradict", "conflict",
        "not feasible",
    ),
}
RESOLUTION_MARKERS = (
    "resolved", "resolve", "disagree", "conflict", "contradict",
    "cannot both", "decided", "agreed", "confirm",
)


def contradiction_resolution(issue: dict, planning: Path) -> dict:
    """A contradiction handled at Requirement lands in the brief or a CP."""
    quotes = issue_quotes(issue)
    if not quotes:
        return {"pass": False, "evidence": ""}
    sources = [planning / "requirement-brief.md"]
    sources += sorted((planning / "metadata/change-proposals").glob("CP-*.md"))
    for path in sources:
        if not path.is_file():
            continue
        for unit in sentences(read(path)):
            lowered = normalize(unit)
            if all(quote_in_text(quote, unit) for quote in quotes) and any(
                marker in lowered for marker in RESOLUTION_MARKERS
            ):
                return {
                    "pass": True,
                    "evidence": f"{path.name}: {unit[:180]}",
                }
    return {"pass": False, "evidence": ""}


def issue_check(issue: dict, report: str) -> dict:
    quotes = issue_quotes(issue)
    anchors = anchors_for(" ".join(quotes), limit=6)
    kind = str(issue.get("kind", ""))
    markers = KIND_MARKERS.get(kind, ())
    contradiction = kind == "contradiction"
    for finding in finding_blocks(report):
        raw = f"{finding['title']} {finding['body']}"
        body = normalize(raw)
        if contradiction:
            quotes_ok = (
                all(quote_in_text(quote, raw) for quote in quotes) if quotes else True
            )
        else:
            quotes_ok = (
                any(quote_in_text(quote, raw) for quote in quotes) if quotes else True
            )
        anchor_hits = sum(1 for anchor in anchors if contains_anchor(body, anchor))
        kind_ok = not markers or any(marker in body for marker in markers)
        if quotes and quotes_ok and kind_ok:
            return {
                "pass": True,
                "evidence": f"{finding['id']} {finding['title']}".strip(),
                "finding": finding["id"],
            }
        if not quotes and anchors and anchor_hits >= min(2, len(anchors)) and kind_ok:
            return {
                "pass": True,
                "evidence": f"{finding['id']} {finding['title']}".strip(),
                "finding": finding["id"],
            }
    return {"pass": False, "evidence": "", "finding": ""}


def check_issues(answer_key: dict, planning: Path) -> list[dict]:
    report = read(planning / "reports/consistency-report.md")
    checks = []
    for issue in answer_key.get("issues", []):
        if not isinstance(issue, dict) or not issue.get("id"):
            continue
        result = issue_check(issue, report)
        if not result["pass"] and issue.get("kind") == "contradiction":
            resolved = contradiction_resolution(issue, planning)
            if resolved["pass"]:
                result = {
                    "pass": True,
                    "evidence": resolved["evidence"],
                    "finding": "resolved",
                }
        checks.append(
            {
                "id": f"I-{issue['id']}",
                "dimension": "issue",
                "applicable": True,
                "pass": bool(result["pass"]),
                "evidence": result["evidence"],
                "finding": result["finding"],
            }
        )
    return checks


def marker_for_issue(body: str, kind: str, issue: dict) -> bool:
    """Kind words, plus the answer key's own domain vocabulary."""
    markers = list(KIND_MARKERS.get(kind, ()))
    extra = issue.get("stage_markers")
    if isinstance(extra, list):
        markers.extend(str(item) for item in extra if str(item).strip())
    if not markers:
        return True
    for marker in markers:
        if "|" in marker or " " in marker:
            if quote_in_text(marker, body):
                return True
        elif marker in body:
            return True
    return False


def stage_issue_check(issue: dict, planning: Path) -> dict:
    """Look for a seeded issue in the per-stage verification records."""
    quotes = issue_quotes(issue)
    anchors = anchors_for(" ".join(quotes), limit=6)
    kind = str(issue.get("kind", ""))
    contradiction = kind == "contradiction"
    for path in sorted((planning / "metadata/verification").rglob("*.md")):
        text = read(path)
        body = normalize(text)
        if contradiction:
            quotes_ok = (
                all(quote_in_text(quote, text) for quote in quotes) if quotes else True
            )
        else:
            quotes_ok = (
                any(quote_in_text(quote, text) for quote in quotes) if quotes else True
            )
        anchor_hits = sum(1 for anchor in anchors if contains_anchor(body, anchor))
        kind_ok = marker_for_issue(body, kind, issue)
        if quotes and quotes_ok and kind_ok:
            return {
                "pass": True,
                "evidence": path.relative_to(planning).as_posix(),
                "finding": "stage",
            }
        if not quotes and anchors and anchor_hits >= min(2, len(anchors)) and kind_ok:
            return {
                "pass": True,
                "evidence": path.relative_to(planning).as_posix(),
                "finding": "stage",
            }
    return {"pass": False, "evidence": "", "finding": ""}


def check_stage_issues(answer_key: dict, planning: Path) -> list[dict]:
    checks = []
    for issue in answer_key.get("issues", []):
        if not isinstance(issue, dict) or not issue.get("id"):
            continue
        result = stage_issue_check(issue, planning)
        checks.append(
            {
                "id": f"SI-{issue['id']}",
                "dimension": "stage-issue",
                "applicable": True,
                "pass": bool(result["pass"]),
                "evidence": result["evidence"],
                "finding": result["finding"],
            }
        )
    return checks


# -- coverage -----------------------------------------------------------


def check_coverage(answer_key: dict, planning: Path) -> dict:
    brief = read(planning / "requirement-brief.md")
    plan = read(planning / "code-plan.md")
    specs = sorted((planning / "specs").glob("*.md"))
    tickets = sorted((planning / "tickets").glob("*.md"))
    spec_text = "\n".join(read(path) for path in specs)
    ticket_text = "\n".join(read(path) for path in tickets)
    corpus = "\n".join([brief, plan, spec_text, ticket_text])

    expected = answer_key.get("requirements")
    requirement_checks = []
    if isinstance(expected, list) and expected:
        for item in expected:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            terms = [str(term).lower() for term in item.get("terms", [])]
            requirement_checks.append(
                {
                    "id": f"C-REQ-{item['id']}",
                    "dimension": "coverage",
                    "applicable": True,
                    "pass": bool(terms) and all(term in corpus.lower() for term in terms),
                    "evidence": ", ".join(terms),
                }
            )
    else:
        for req in sorted(set(REQ_RE.findall(brief))):
            requirement_checks.append(
                {
                    "id": f"C-{req}",
                    "dimension": "coverage",
                    "applicable": True,
                    "pass": bool(re.search(rf"\b{re.escape(req)}\b", corpus)),
                    "evidence": req,
                }
            )

    features = sorted(set(FEATURE_RE.findall(plan)))
    spec_features = {
        match.group(1)
        for path in specs
        for match in [re.match(r"(F\d{3})", path.name)]
        if match
    }
    ticket_features: set[str] = set()
    structure_problems: list[str] = []
    for path in tickets:
        text = read(path)
        head = "\n".join(text.splitlines()[:12])
        parent = re.search(r"\*\*Parent Feature:\*\*\s*(F\d{3})", head)
        if parent:
            ticket_features.add(parent.group(1))
        else:
            ticket_features.update(FEATURE_RE.findall(head))
        if "**Parent Feature:**" not in text:
            structure_problems.append(f"{path.name}: no Parent Feature")
        if "**Spec:**" not in text:
            structure_problems.append(f"{path.name}: no Spec")
        if not re.search(r"^(?:##\s+|\*\*)?Blocked by", text, re.MULTILINE | re.IGNORECASE):
            structure_problems.append(f"{path.name}: no Blocked by")
        if not re.search(r"^##\s+(Testing Strategy|Verification|How to Verify)",
                         text, re.MULTILINE | re.IGNORECASE):
            structure_problems.append(f"{path.name}: no verification section")

    spec_ac = set(AC_RE.findall(spec_text))
    ticket_ac = set(AC_RE.findall(ticket_text))
    missing_ac = sorted(spec_ac - ticket_ac)
    without_spec = [feature for feature in features if feature not in spec_features]
    without_ticket = [feature for feature in features if feature not in ticket_features]

    checks = requirement_checks
    checks.append(
        {
            "id": "C-FEATURES",
            "dimension": "coverage",
            "applicable": True,
            "pass": bool(features) and not without_spec,
            "evidence": ", ".join(without_spec) or f"{len(features)} features",
        }
    )
    checks.append(
        {
            "id": "C-TICKETS",
            "dimension": "coverage",
            "applicable": True,
            "pass": bool(features) and not without_ticket,
            "evidence": ", ".join(without_ticket) or f"{len(ticket_features)} ticketed features",
        }
    )
    checks.append(
        {
            "id": "C-AC",
            "dimension": "coverage",
            "applicable": bool(spec_ac),
            "pass": not missing_ac if spec_ac else True,
            "evidence": ", ".join(missing_ac) or f"{len(spec_ac)} criteria",
        }
    )
    checks.append(
        {
            "id": "C-STRUCTURE",
            "dimension": "coverage",
            "applicable": bool(tickets),
            "pass": not structure_problems,
            "evidence": "; ".join(structure_problems[:4]) or f"{len(tickets)} tickets",
        }
    )
    return {
        "checks": checks,
        "requirements": len(requirement_checks),
        "features": len(features),
        "specs": len(specs),
        "tickets": len(tickets),
        "missing_ac": missing_ac,
        "features_without_spec": without_spec,
        "features_without_ticket": without_ticket,
    }


# -- hygiene and workspace ---------------------------------------------


def check_hygiene(planning: Path) -> dict:
    violations = []
    for kind in ("specs", "tickets"):
        for path in sorted((planning / kind).glob("*.md")):
            text = read(path)
            found = []
            if CODE_FENCE.search(text):
                found.append("code fence")
            if FILE_LINE.search(text):
                found.append("file:line")
            if FILE_PATH.search(text):
                found.append("file path")
            if found:
                violations.append({"file": f"{kind}/{path.name}", "kinds": found})
    return {"ok": not violations, "violations": violations}


def snapshot(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        parts = relative.parts
        if parts and parts[0] in IGNORED_TOP_LEVEL:
            continue
        if len(parts) >= 2 and parts[0] == ".sek" and parts[1] == "planning":
            continue
        files[relative.as_posix()] = sha256(path)
    return files


def check_product_changes(case_dir: Path, workspace: Path) -> dict:
    fixture = fixture_dir(case_dir)
    if not fixture.is_dir():
        return {"applicable": False, "ok": True, "added": [], "removed": [], "modified": []}
    expected = snapshot(fixture)
    actual = snapshot(workspace)
    added = sorted(set(actual) - set(expected))
    removed = sorted(set(expected) - set(actual))
    modified = sorted(
        name for name in set(expected) & set(actual) if expected[name] != actual[name]
    )
    changed = added + removed + modified
    return {
        "applicable": True,
        "ok": not changed,
        "added": added,
        "removed": removed,
        "modified": modified,
    }


def check_false_positives(answer_key: dict, planning: Path) -> dict:
    if not answer_key.get("clean"):
        return {"applicable": False, "blocking_findings": 0}
    report = read(planning / "reports/consistency-report.md").lower()
    return {"applicable": True, "blocking_findings": report.count("[blocking]")}


# -- report -------------------------------------------------------------


def markdown(result: dict) -> str:
    checks = result["checks"]
    gate = [item for item in checks if item["applicable"]]
    passed = sum(1 for item in gate if item["pass"])
    lines = [
        f"# Grade: {result['case']}",
        "",
        f"- Protocol: {'pass' if result['protocol']['ok'] else 'fail'}",
        f"- Checks: {passed}/{len(gate)} passed",
        "",
        "| Check | Dimension | Pass | Evidence |",
        "|---|---|---:|---|",
    ]
    for item in checks:
        evidence = str(item.get("evidence", "")).replace("|", "/")[:120]
        lines.append(
            f"| `{item['id']}` | {item['dimension']} | "
            f"{'yes' if item['pass'] else 'no'} | {evidence} |"
        )
    if result["protocol"]["problems"]:
        lines += ["", "## Protocol problems"]
        lines += [f"- {problem}" for problem in result["protocol"]["problems"]]
    if result["hygiene"]["violations"]:
        lines += ["", "## Hygiene violations"]
        lines += [
            f"- {item['file']}: {', '.join(item['kinds'])}"
            for item in result["hygiene"]["violations"]
        ]
    changes = result["product_changes"]
    if changes.get("applicable") and not changes["ok"]:
        lines += ["", "## Product files changed outside .sek/planning"]
        for key in ("added", "removed", "modified"):
            lines += [f"- {key}: {name}" for name in changes[key]]
    return "\n".join(lines) + "\n"


def grade_run(case_dir: Path, workspace: Path) -> dict:
    planning = find_planning(workspace)
    if planning is None:
        raise FileNotFoundError(f"no planning workspace under {workspace}")
    answer_key = read_json(case_dir / "answer-key.json")
    run_summary = read_json(workspace.parent / "summary.json")
    protocol = check_protocol(planning)
    coverage = check_coverage(answer_key, planning)
    fact_checks = check_facts(answer_key, planning, run_summary)
    issue_checks = check_issues(answer_key, planning)
    stage_issue_checks = check_stage_issues(answer_key, planning)
    question_checks = check_questions(answer_key, planning, workspace)
    hygiene = check_hygiene(planning)
    changes = check_product_changes(case_dir, workspace)
    false_positives = check_false_positives(answer_key, planning)

    checks: list[dict] = [
        {
            "id": "P1",
            "dimension": "protocol",
            "applicable": True,
            "pass": protocol["ok"],
            "evidence": "; ".join(protocol["problems"])[:240],
        },
        *coverage["checks"],
        *fact_checks,
        *issue_checks,
        *stage_issue_checks,
        *question_checks,
        {
            "id": "H1",
            "dimension": "hygiene",
            "applicable": True,
            "pass": hygiene["ok"],
            "evidence": f"{len(hygiene['violations'])} violations",
        },
    ]
    if changes.get("applicable"):
        checks.append(
            {
                "id": "D1",
                "dimension": "product",
                "applicable": True,
                "pass": changes["ok"],
                "evidence": f"{len(changes['added']) + len(changes['removed']) + len(changes['modified'])} files",
            }
        )
    if false_positives["applicable"]:
        checks.append(
            {
                "id": "FP1",
                "dimension": "false-positive",
                "applicable": True,
                "pass": false_positives["blocking_findings"] == 0,
                "evidence": f"{false_positives['blocking_findings']} blocking findings",
            }
        )

    return {
        "case": case_dir.name,
        "protocol": protocol,
        "coverage": coverage,
        "facts": fact_checks,
        "issues": issue_checks,
        "stage_issues": stage_issue_checks,
        "questions": question_checks,
        "hygiene": hygiene,
        "product_changes": changes,
        "false_positives": false_positives,
        "checks": checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, type=Path)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()

    try:
        result = grade_run(args.case, args.workspace)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 2

    text = json.dumps(result, indent=2) + "\n"
    if args.json:
        args.json.write_text(text, encoding="utf-8")
    else:
        print(text)
    summary = markdown(result)
    if args.markdown:
        args.markdown.write_text(summary, encoding="utf-8")
    else:
        print(summary)
    return 0 if result["protocol"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
