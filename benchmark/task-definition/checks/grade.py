# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Grade one finished benchmark run.

    uv run benchmark/task-definition/checks/grade.py \
        --case benchmark/task-definition/cases/clean-version-flag \
        --workspace benchmark/task-definition/reports/clean-version-flag/workspace

Three checks run against the copied workspace:

- protocol: the state file is done, every stage points at an approved entry,
  and every recorded hash matches the artifact on disk.
- coverage: requirements reach the plan, features have specs, specs have tickets.
- recall: keywords from the case answer key appear in the artifacts or the screen
  log. This is a keyword proxy, not a judge; it is reported per seed so a human
  can confirm.

Exit code: 0 when every protocol check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

REQ_RE = re.compile(r"REQ-\d+")
FEATURE_RE = re.compile(r"\bF\d{3}\b")
TICKET_RE = re.compile(r"\bT\d{3}\b")
STOPWORDS = {
    "with", "that", "this", "from", "then", "than", "into", "over", "when",
    "what", "have", "will", "must", "should", "their", "there", "where",
    "which", "while", "after", "before", "every", "each", "only", "also",
    "more", "less", "does", "doesn", "user", "users",
}
SIGNALS = (
    "contradict", "conflict", "ambig", "missing", "infeasible", "cannot",
    "risk", "open question", "unresolved", "decide",
)


def content_tokens(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [token for token in tokens if len(token) > 3 and token not in STOPWORDS][:4]


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_planning(workspace: Path) -> Path | None:
    matches = sorted(workspace.glob(".sek/planning/*"))
    for path in matches:
        if (path / "metadata/workflow.yaml").is_file():
            return path
    return None


def check_protocol(planning: Path) -> dict:
    problems: list[str] = []
    state_path = planning / "metadata/workflow.yaml"
    text = read(state_path)
    if not text:
        return {"ok": False, "problems": [f"missing {state_path}"], "approvals": 0}
    try:
        state = yaml.safe_load(text) or {}
    except yaml.YAMLError as exc:
        return {"ok": False, "problems": [f"invalid YAML: {exc}"], "approvals": 0}

    if state.get("status") != "done":
        problems.append(f"status is {state.get('status')!r}, expected 'done'")

    approvals = {
        entry["id"]: entry
        for entry in state.get("approvals", [])
        if isinstance(entry, dict) and "id" in entry
    }
    stages = state.get("stages", {})
    if not isinstance(stages, dict) or not stages:
        problems.append("no stages recorded")

    for name, stage in (stages or {}).items():
        if not isinstance(stage, dict):
            continue
        if stage.get("status") != "approved":
            problems.append(f"stage {name} is {stage.get('status')!r}")
        ids = stage.get("approval_ids") or [stage.get("approval_id")]
        for approval_id in ids:
            if not approval_id:
                problems.append(f"stage {name} has no approval id")
                continue
            entry = approvals.get(approval_id)
            if entry is None:
                problems.append(f"stage {name} points at missing {approval_id}")
                continue
            if entry.get("status") != "approved":
                problems.append(f"{approval_id} is {entry.get('status')!r}")
            for artifact in entry.get("artifacts", []) or []:
                name_on_disk = artifact.get("artifact")
                want = artifact.get("sha256")
                if not name_on_disk or not want:
                    continue
                path = planning / name_on_disk
                if not path.is_file():
                    problems.append(f"{approval_id}: missing {name_on_disk}")
                elif sha256(path) != want:
                    problems.append(f"{approval_id}: hash mismatch for {name_on_disk}")

    if state.get("mode") == "strict":
        owners: dict[str, str] = {}
        for name, stage in (stages or {}).items():
            if not isinstance(stage, dict):
                continue
            for approval_id in stage.get("approval_ids") or [stage.get("approval_id")]:
                if not approval_id:
                    continue
                owner = owners.get(approval_id)
                if owner and owner != name:
                    problems.append(
                        f"{approval_id} covers both {owner} and {name} in strict mode"
                    )
                else:
                    owners[approval_id] = name

    return {"ok": not problems, "problems": problems, "approvals": len(approvals)}


def check_coverage(planning: Path) -> dict:
    brief = read(planning / "requirement-brief.md")
    plan = read(planning / "code-plan.md")
    specs = sorted((planning / "specs").glob("*.md"))
    tickets = sorted((planning / "tickets").glob("*.md"))
    spec_text = "\n".join(read(path) for path in specs)
    ticket_text = "\n".join(read(path) for path in tickets)

    requirements = sorted(set(REQ_RE.findall(brief)))
    features = sorted(set(FEATURE_RE.findall(plan)))
    spec_features = {
        match.group(1)
        for path in specs
        for match in [re.match(r"(F\d{3})", path.name)]
        if match
    }
    ticket_features = set(FEATURE_RE.findall(ticket_text))

    covered = [req for req in requirements if req in plan or req in spec_text or req in ticket_text]
    missing = [req for req in requirements if req not in covered]
    without_spec = [feature for feature in features if feature not in spec_features]
    without_ticket = [
        path.name
        for path in specs
        if (match := re.match(r"(F\d{3})", path.name)) and match.group(1) not in ticket_features
    ]

    total = len(requirements) or 1
    return {
        "requirements": len(requirements),
        "covered": len(covered),
        "ratio": round(len(covered) / total, 3),
        "missing_requirements": missing,
        "features": len(features),
        "features_without_spec": without_spec,
        "specs_without_ticket": without_ticket,
    }


def check_recall(answer_key: dict, corpus: str) -> dict:
    lowered = corpus.lower()

    def hit(terms: list[str]) -> list[str]:
        return [term for term in terms if term.lower() in lowered]

    facts = []
    for fact in answer_key.get("facts", []):
        tokens = content_tokens(fact.get("answer", ""))
        matched_terms = [token for token in tokens if token in lowered]
        matched = bool(tokens) and len(matched_terms) == len(tokens)
        facts.append(
            {
                "id": fact["id"],
                "matched": matched,
                "terms": matched_terms,
                "expected": tokens,
                "weight": fact.get("weight", 1),
            }
        )
    signals = [signal for signal in SIGNALS if signal in lowered]
    issues = []
    for issue in answer_key.get("issues", []):
        detector = issue.get("detector", [])
        terms = hit(detector if isinstance(detector, list) else [detector])
        matched = bool(terms) and bool(signals)
        issues.append(
            {
                "id": issue["id"],
                "kind": issue.get("kind"),
                "matched": matched,
                "terms": terms,
                "signals": signals,
                "weight": issue.get("weight", 1),
            }
        )

    total = sum(item["weight"] for item in facts + issues) or 1
    score = sum(item["weight"] for item in facts + issues if item["matched"]) / total
    return {"score": round(score, 3), "facts": facts, "issues": issues}


def check_false_positives(answer_key: dict, planning: Path) -> dict:
    if not answer_key.get("clean"):
        return {"applicable": False}
    report = read(planning / "reports/consistency-report.md").lower()
    return {"applicable": True, "blocking_findings": report.count("[blocking]")}


def markdown(result: dict) -> str:
    protocol = result["protocol"]
    coverage = result["coverage"]
    recall = result["recall"]
    lines = [
        f"# Grade: {result['case']}",
        "",
        f"- Protocol: {'pass' if protocol['ok'] else 'fail'} ({protocol['approvals']} approvals)",
        f"- Coverage: {coverage['covered']}/{coverage['requirements']} requirements ({coverage['ratio']})",
        f"- Recall: {recall['score']}",
        "",
    ]
    if protocol["problems"]:
        lines.append("## Protocol problems")
        lines.extend(f"- {problem}" for problem in protocol["problems"])
        lines.append("")
    if coverage["missing_requirements"]:
        lines.append("## Missing requirements")
        lines.extend(f"- {req}" for req in coverage["missing_requirements"])
        lines.append("")
    if coverage["features_without_spec"]:
        lines.append("## Features without a spec")
        lines.extend(f"- {feature}" for feature in coverage["features_without_spec"])
        lines.append("")
    missed = [item["id"] for item in recall["facts"] + recall["issues"] if not item["matched"]]
    if missed:
        lines.append("## Seeds not seen by keyword")
        lines.extend(f"- {seed}" for seed in missed)
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, type=Path)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()

    planning = find_planning(args.workspace)
    if planning is None:
        print(f"no planning workspace under {args.workspace}", file=sys.stderr)
        return 2

    answer_key = json.loads((args.case / "answer-key.json").read_text(encoding="utf-8"))
    corpus_parts = [read(path) for path in planning.rglob("*.md")]
    screen = args.workspace.parent / "screen.log"
    if screen.is_file():
        corpus_parts.append(read(screen))

    result = {
        "case": args.case.name,
        "protocol": check_protocol(planning),
        "coverage": check_coverage(planning),
        "recall": check_recall(answer_key, "\n".join(corpus_parts)),
        "false_positives": check_false_positives(answer_key, planning),
    }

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
