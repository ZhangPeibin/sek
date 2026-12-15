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
OPTION_RE = re.compile(r"^(\d+)\.\s+(.*)$")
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
    "requests", "percent", "absolute",
}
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


def _box(line: str) -> str | None:
    """The text inside the question panel's left border, or None."""
    if "┃" not in line:
        return None
    return line.split("┃", 1)[1].strip()


def form_question(screen: str) -> dict[str, object] | None:
    """Parse the active question-tool panel from the screen.

    The panel is a bordered box headed `# Questions` or `Questions` whose
    options are numbered lines under the prompt. A transcript also echoes the
    question afterwards, so callers only read this while the form is open.
    """
    lines = screen.splitlines()
    start = None
    for index, line in enumerate(lines):
        if _box(line) in ("Questions", "# Questions"):
            start = index
    if start is None:
        return None
    prompt: list[str] = []
    options: list[tuple[int, str]] = []
    for line in lines[start:]:
        content = _box(line)
        if content is None or not content:
            continue
        if content in ("Questions", "# Questions"):
            continue
        if "enter submit" in content or content.startswith(("↑↓", "esc ")):
            continue
        match = OPTION_RE.match(content)
        if match:
            options.append((int(match.group(1)), match.group(2).strip()))
            continue
        if not options:
            prompt.append(content)
    return {
        "prompt": " ".join(prompt).strip(),
        "options": options,
        "editing": "esc close" in screen or "↑↓ select" not in screen,
    }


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
        self._facts_answered: set[str] = set()
        self._answered_prompts: set[str] = set()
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
        if turn.state == "form":
            form = form_question(turn.screen)
            if form is not None and form["prompt"]:
                return self._answer_form(turn, form)
            if now - self._last_action >= ACTION_COOLDOWN:
                self._last_action = now
                return Action("key", "Enter", "form")
            return None

        if turn.state == "permission":
            if now - self._last_action >= ACTION_COOLDOWN:
                self._last_action = now
                return Action("key", "Enter", "permission")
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
        # thinking or a TUI that has stopped; neither is a user decision. The
        # `# Questions` echo left in the transcript after a form closes is not
        # an open question either: the form is the only answer surface.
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

    def _answer_form(self, turn: Turn, form: dict[str, object]) -> Action | None:
        """Drive one interactive question panel until it closes."""
        prompt = str(form["prompt"])
        key = ("edit:" if form["editing"] else "form:") + re.sub(
            r"\s+", " ", prompt
        ).lower()
        now = turn.elapsed
        if key != self._question:
            self._question = key
            self._question_at = now
            self._attempts = 0
        if now - self._question_at < QUESTION_QUIET:
            return None
        wait = QUESTION_RETRY if self._attempts else ACTION_COOLDOWN
        if now - self._last_action < wait or self._attempts >= 3:
            return None
        action = self._plan_form(turn, form)
        if action is not None:
            self._attempts += 1
            self._last_action = now
        return action

    def _plan_form(self, turn: Turn, form: dict[str, object]) -> Action | None:
        prompt = str(form["prompt"])
        options: list[tuple[int, str]] = list(form["options"])  # type: ignore[arg-type]
        editing = bool(form["editing"])
        lowered = prompt.lower()
        first = options[0][0] if options else 1

        planning = find_planning(self._workspace) if self._workspace else None
        change = any(marker in lowered for marker in CHANGE_MARKERS)
        if change or self._is_approval(lowered):
            stage = self._stage_for(lowered, planning)
            if stage and self._artifacts_ready(stage):
                kind = "change-proposal" if change else "approval"
                return self._approve_form(stage, kind, options)
            self._record_question(prompt, "", "", False)
            return None

        fact = self._match_answer(lowered)
        prompt_key = re.sub(r"\s+", " ", prompt).strip().lower()
        if (
            fact is not None
            and str(fact["fact_id"]) in self._facts_answered
            and prompt_key not in self._answered_prompts
        ):
            # The fact is settled; a follow-up that reuses its words is a new
            # question about an undecided detail, so take the recommendation.
            fact = None
        if fact is None:
            self._record_question(prompt, "", "", False)
            return self._form_select(
                self._recommended_index(options), "question-recommended", editing
            )

        fact_id = str(fact["fact_id"])
        reply = str(fact["reply"])
        if editing:
            self._record_question(prompt, fact_id, reply, True)
            return Action("text", reply, "question-form")

        index = self._option_for_reply(reply, options)
        if index is not None:
            chosen = next(text for number, text in options if number == index)
            self._record_question(prompt, fact_id, chosen, True)
            return self._form_select(index, "question-form", editing)

        free = next(
            (number for number, text in options if "type your own" in text.lower()),
            None,
        )
        if free is not None:
            # Selecting the free-text option opens an edit field; the reply is
            # typed on the next screen.
            return self._form_select(free, "question-form", editing)

        chosen = options[0][1] if options else ""
        self._record_question(prompt, fact_id, chosen, False)
        return self._form_select(first, "question-unmatched", editing)

    def _approve_form(
        self, stage: str, kind: str, options: list[tuple[int, str]]
    ) -> Action | None:
        planning = find_planning(self._workspace) if self._workspace else None
        key = f"form:{stage}:{self._approval_key(planning)}"
        attempts = self._approval_attempts.get(key, 0)
        if attempts >= 3:
            return None
        self._approval_attempts[key] = attempts + 1
        self._approved.add(key)
        index = 1
        for number, text in options:
            low = text.lower()
            if "approve" in low or low.strip() in {"yes", "proceed"}:
                index = number
                break
        return self._form_select(index, kind, False)

    @staticmethod
    def _recommended_index(options: list[tuple[int, str]]) -> int:
        for number, text in options:
            if "recommended" in text.lower():
                return number
        return options[0][0] if options else 1

    @staticmethod
    def _form_select(index: int, kind: str, editing: bool) -> Action:
        if editing:
            return Action("key", "Enter", kind)
        if index <= 1:
            return Action("key", "Enter", kind)
        keys = ",".join(["Down"] * (index - 1) + ["Enter"])
        return Action("keys", keys, kind)

    @staticmethod
    def _option_for_reply(reply: str, options: list[tuple[int, str]]) -> int | None:
        """Return the option number that states the answer key's value."""
        text = re.sub(r"\s+", " ", reply.lower()).strip()
        numbers = set(re.findall(r"\d+", text))
        anchors = [
            word
            for word in re.findall(r"[a-z]{4,}", text)
            if word not in STOPWORDS and word not in UNIT_WORDS
        ]
        for number, label in options:
            if "type your own" in label.lower():
                continue
            shown = re.sub(r"\s+", " ", label.lower()).strip()
            if numbers and not numbers <= set(re.findall(r"\d+", shown)):
                continue
            hits = sum(1 for word in anchors if word in shown)
            if anchors and hits * 2 < len(anchors):
                continue
            if numbers or anchors:
                return number
        return None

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

    def _record_question(
        self, text: str, fact_id: str, reply: str, answered: bool
    ) -> None:
        key = re.sub(r"\s+", " ", text).strip().lower()
        if not key or key in {"┃", "#", "questions"}:
            return
        if fact_id and answered:
            self._facts_answered.add(fact_id)
            self._answered_prompts.add(key)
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
