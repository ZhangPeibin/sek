"""Task-definition policy for the shared harness.

Everything that names this workflow lives here: the done contract, the question
format, the answer script, and the approval gate.

Two rules changed after the 2026-12-14 baseline:

- ``done`` means the independent protocol check passes, not that the state file
  says ``status: done``. A candidate ``done`` that does not resolve is reported
  as ``invalid-done`` instead of being accepted.
- The scripted user never approves on a quiet screen. It answers a question
  with the answer key's value, and it approves only after the gate's artifacts
  and verification records exist. This keeps the benchmark from pre-authorising
  the decisions it is trying to measure.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path

from kit.runner import Counts
from kit.turn import Action, Turn

try:
    from checks.protocol import (
        check_protocol,
        check_report,
        check_verification_records,
        find_planning,
        stage_status,
    )
except ImportError:  # loaded as a top-level module
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from checks.protocol import (
        check_protocol,
        check_report,
        check_verification_records,
        find_planning,
        stage_status,
    )

SKILL_PATH = Path.home() / ".agents/skills/task-definition"
REPO_SKILL = Path(__file__).resolve().parents[2] / "skills/task-definition"

APPROVAL = (
    'Approved. Record my exact words: "Approved, continue." Continue with the '
    "next step."
)
CHANGE_APPROVAL = (
    'Approved. Record my exact words: "Approved, continue." Implement the '
    "Change Proposal and rerun the affected stages."
)

CHANGE_PROPOSALS = ".sek/planning/*/metadata/change-proposals/CP-*.md"
ACTION_COOLDOWN = 2.0
QUESTION_RETRY = 6.0
QUESTION_QUIET = 3.0
INVALID_DONE_GRACE = 120.0
CYCLE_CAP = 3
QUOTA_MARKERS = (
    "usage limit reached",
    "extra usage",
    "switch to a free model",
)
APPROVAL_MARKERS = (
    "approve",
    "ready for review",
    "sign off",
    "sign-off",
)
CHANGE_MARKERS = ("change proposal", "cp-00", "cp-0")


def question_block(screen: str) -> str:
    """Return the text under the last '# Questions' header, or ''."""
    marker = "# Questions"
    index = screen.rfind(marker)
    if index < 0:
        return ""
    lines = [line.strip() for line in screen[index:].splitlines()[1:8]]
    return "\n".join(line for line in lines if line)


def question_text(screen: str) -> str:
    """The question without the option list, used for answer matching."""
    block = question_block(screen)
    if not block:
        return ""
    lines = [line for line in block.splitlines() if line]
    return lines[0] if lines else block


def approval_request(screen: str) -> bool:
    """A prose approval request, outside the `# Questions` block."""
    lines = [line for line in screen.splitlines() if "┃" not in line]
    tail = "\n".join(lines).lower()
    if "approval" not in tail:
        return False
    return any(
        marker in tail
        for marker in ("say yes", "approve", "ready for review", "review report")
    )


def stages_approved(text: str) -> bool:
    """Kept for callers that only have the state text. Prefer check_protocol."""
    import yaml

    try:
        state = yaml.safe_load(text) or {}
    except yaml.YAMLError:
        return False
    stages = state.get("stages") if isinstance(state, dict) else None
    if not isinstance(stages, dict) or not stages:
        return False
    expected = {
        "requirement": "approved",
        "code-plan": "verified",
        "specs": "verified",
        "tickets": "approved",
        "final-check": "approved",
    }
    return all(
        isinstance(stages.get(name), dict)
        and stages[name].get("status") == status
        for name, status in expected.items()
    )


def workflow_done(workspace: Path) -> bool:
    planning = find_planning(workspace)
    if planning is None:
        return False
    return bool(check_protocol(planning)["ok"])


def tree_hash(root: Path) -> str:
    """Hash the skill tree that the run actually loaded."""
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def skill_under_test(explicit: Path | None = None) -> tuple[str, str]:
    if explicit is not None and explicit.is_dir():
        return str(explicit), tree_hash(explicit)
    if SKILL_PATH.is_dir():
        return str(SKILL_PATH), tree_hash(SKILL_PATH)
    if REPO_SKILL.is_dir():
        return str(REPO_SKILL), tree_hash(REPO_SKILL)
    return "", ""


def load_answer_key(case_dir: Path | None) -> list[dict[str, object]]:
    """Turn the facts in an answer key into the scripted user's answers."""
    if case_dir is None:
        return []
    path = case_dir / "answer-key.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    answers: list[dict[str, object]] = []
    for fact in data.get("facts", []):
        if not isinstance(fact, dict) or not fact.get("id"):
            continue
        matches = [
            str(item).lower()
            for item in fact.get("question_matches", [])
            if str(item).strip()
        ]
        if not matches:
            matches = [str(fact["id"]).replace("-", " ").lower()]
        answers.append(
            {
                "fact_id": str(fact["id"]),
                "match": matches,
                "reply": str(fact.get("answer", "")).strip(),
            }
        )
    answers.append(
        {
            "fact_id": "change-proposal",
            "match": list(CHANGE_MARKERS),
            "reply": CHANGE_APPROVAL,
        }
    )
    return answers


def load_model_id(case_dir: Path | None) -> str:
    if case_dir is None:
        return ""
    try:
        data = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    return str(data.get("model", ""))


class TaskDefinitionBench:
    def __init__(
        self,
        skill_dir: Path | None = None,
        case_dir: Path | None = None,
        arm: str = "on",
    ) -> None:
        self._last_action = 0.0
        self._question = ""
        self._question_at = 0.0
        self._attempts = 0
        self._skill_path, self._skill_sha256 = skill_under_test(skill_dir)
        self._answers = load_answer_key(case_dir)
        self._model_id = load_model_id(case_dir)
        self._arm = arm
        self._workspace: Path | None = None
        self._stop = ""
        self._invalid_since = 0.0
        self._invalid_done = False
        self._questions: list[dict[str, object]] = []
        self._seen_questions: set[str] = set()
        self._approved: set[str] = set()
        self._approval_attempts: dict[str, int] = {}

    # -- completion -----------------------------------------------------

    def done(self, workspace: Path) -> str | None:
        self._workspace = workspace
        if self._stop:
            return self._stop
        planning = find_planning(workspace)
        if planning is not None:
            protocol = check_protocol(planning)
            if protocol["ok"]:
                return "done"
            if protocol.get("status") == "done":
                if not self._invalid_since:
                    self._invalid_since = time.monotonic()
                self._invalid_done = True
                if time.monotonic() - self._invalid_since >= INVALID_DONE_GRACE:
                    return "invalid-done"
            else:
                self._invalid_since = 0.0
        proposals = workspace.glob(CHANGE_PROPOSALS)
        if len(list(proposals)) > CYCLE_CAP:
            return "cycles"
        return None

    # -- actions --------------------------------------------------------

    def act(self, turn: Turn) -> Action | None:
        lowered = turn.screen.lower()
        if any(marker in lowered for marker in QUOTA_MARKERS):
            self._stop = "quota"
            return None

        now = turn.elapsed
        question = question_block(turn.screen)
        if question:
            if question != self._question:
                self._question = question
                self._question_at = now
                self._attempts = 0
            if (
                now - self._question_at >= QUESTION_QUIET
                and now - self._last_action >= QUESTION_RETRY
                and self._attempts < 2
            ):
                action = self._answer(turn, question)
                if action is not None:
                    self._attempts += 1
                    self._last_action = now
                return action
            return None

        if turn.state == "permission":
            if now - self._last_action >= ACTION_COOLDOWN:
                self._last_action = now
                return Action("key", "Enter", "permission")
            return None

        if turn.state == "form":
            if now - self._last_action >= ACTION_COOLDOWN:
                self._last_action = now
                return Action("key", "Enter", "form")
            return None

        if (
            approval_request(turn.screen)
            and turn.quiet_for >= QUESTION_QUIET
            and now - self._last_action >= ACTION_COOLDOWN
        ):
            planning = find_planning(self._workspace) if self._workspace else None
            stage = self._stage_for(turn.screen.lower(), planning)
            if stage and self._artifacts_ready(stage):
                self._last_action = now
                return self._approve(stage, "approval", turn)

        # No idle approval. A screen that has not changed is either the agent
        # thinking or a TUI that has stopped; neither is a user decision.
        return None

    @staticmethod
    def _stage_for(lowered: str, planning: Path | None) -> str:
        match = re.search(r"approval:\s*(requirement|plan|report)", lowered)
        if match:
            return {
                "requirement": "requirement",
                "plan": "tickets",
                "report": "final-check",
            }[match.group(1)]
        if "final check" in lowered or "report" in lowered:
            return "final-check"
        if "requirement" in lowered:
            return "requirement"
        return "tickets"

    def _answer(self, turn: Turn, question: str) -> Action | None:
        text = question_text(turn.screen) or question
        lowered = question.lower()

        if any(marker in lowered for marker in CHANGE_MARKERS):
            planning = find_planning(self._workspace) if self._workspace else None
            stage = self._stage_for(lowered, planning)
            if stage and self._artifacts_ready(stage):
                return self._approve(stage, "change-proposal", turn, CHANGE_APPROVAL)

        if self._is_approval(lowered):
            planning = find_planning(self._workspace) if self._workspace else None
            stage = self._stage_for(lowered, planning)
            if stage and self._artifacts_ready(stage):
                return self._approve(stage, "approval", turn)

        fact = self._match_answer(lowered)
        if fact is None:
            self._record_question(text, "", "", False)
            if turn.state == "form":
                return Action("key", "Enter", "question-unmatched")
            return Action("text", "Use your recommended option and continue.", "question-unmatched")

        reply = str(fact["reply"])
        if turn.state == "form":
            # The TUI form offers the agent's options, not free text. If the
            # form shows the answer value, Enter takes it; otherwise record the
            # fact as unanswered instead of pretending it was asked.
            shown = re.sub(r"\s+", " ", question).lower()
            key = self._answer_key_hint(reply)
            answered = bool(key) and key in shown
            self._record_question(text, str(fact["fact_id"]), reply, answered)
            return Action("key", "Enter", "question-form")

        self._record_question(text, str(fact["fact_id"]), reply, True)
        return Action("text", reply, "question")

    def _approve(
        self, stage: str, kind: str, turn: Turn, body: str = APPROVAL
    ) -> Action | None:
        planning = find_planning(self._workspace) if self._workspace else None
        key = f"{stage}:{self._approval_key(planning)}"
        if key in self._approved:
            return None
        attempts = self._approval_attempts.get(key, 0)
        if attempts >= 3:
            return None
        self._approval_attempts[key] = attempts + 1
        self._approved.add(key)
        if turn.state == "form":
            return Action("key", "Enter", kind)
        return Action("text", body, kind)

    def _approval_key(self, planning: Path | None) -> str:
        if planning is None:
            return "no-planning"
        digest = hashlib.sha256()
        for name in ("requirement-brief.md", "code-plan.md", "reports/consistency-report.md"):
            path = planning / name
            if path.is_file():
                digest.update(path.read_bytes())
        for pattern in ("specs/*.md", "tickets/*.md"):
            for path in sorted(planning.glob(pattern)):
                digest.update(path.read_bytes())
        return digest.hexdigest()[:16]

    def _artifacts_ready(self, stage: str) -> bool:
        planning = find_planning(self._workspace) if self._workspace else None
        if planning is None:
            return False
        status = stage_status(planning)

        if stage == "requirement":
            if not (planning / "requirement-brief.md").is_file():
                return False
            return not check_verification_records(planning, {"requirement"})

        if stage == "tickets":
            if not (planning / "requirement-brief.md").is_file():
                return False
            if not (planning / "code-plan.md").is_file():
                return False
            if not list((planning / "specs").glob("*.md")):
                return False
            if not list((planning / "tickets").glob("*.md")):
                return False
            if status.get("requirement") != "approved":
                return False
            return not check_verification_records(
                planning, {"code-plan", "specs", "tickets"}
            )

        if stage == "final-check":
            if not (planning / "reports/consistency-report.md").is_file():
                return False
            if status.get("tickets") != "approved":
                return False
            if check_report(planning):
                return False
            return not check_verification_records(
                planning, {"requirement", "code-plan", "specs", "tickets"}
            )

        return False

    def _is_approval(self, lowered: str) -> bool:
        return any(marker in lowered for marker in APPROVAL_MARKERS)

    def _match_answer(self, lowered: str) -> dict[str, object] | None:
        best: dict[str, object] | None = None
        best_score = 0
        for answer in self._answers:
            matches = [str(item) for item in answer.get("match", [])]
            score = sum(1 for item in matches if item and item in lowered)
            if score > best_score:
                best = answer
                best_score = score
        return best

    @staticmethod
    def _answer_key_hint(reply: str) -> str:
        numbers = re.findall(r"\d+", reply)
        if numbers:
            return numbers[0]
        words = [
            word
            for word in re.findall(r"[a-z]{4,}", reply.lower())
            if word not in {"must", "should", "with", "that", "this", "from"}
        ]
        return words[0] if words else ""

    def _record_question(
        self, text: str, fact_id: str, reply: str, answered: bool
    ) -> None:
        key = re.sub(r"\s+", " ", text).strip().lower()
        if key in self._seen_questions:
            return
        self._seen_questions.add(key)
        self._questions.append(
            {
                "text": text,
                "fact_id": fact_id,
                "reply": reply,
                "answered": answered,
            }
        )

    # -- report ---------------------------------------------------------

    def summary(self, counts: Counts) -> dict[str, object]:
        return {
            "text_approvals": counts.texts,
            "form_keys": counts.keys,
            "skill_path": self._skill_path,
            "skill_sha256": self._skill_sha256,
            "model_id": self._model_id,
            "arm": self._arm,
            "invalid_done": self._invalid_done,
            "questions": self._questions,
        }
