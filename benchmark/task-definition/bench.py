"""Task-definition v3 scripted user policy for the shared TUI harness.

The v3 skill asks business decisions through the OpenCode question tool and
may ask approvals either as question panels or as its documented prose prompt
("Say yes to approve"). The scripted user answers a question panel, presses
Enter on a permission prompt, and answers the prose approval prompt with the
recorded approval words once that gate's artifacts are ready. A closed
question's transcript echo has no panel footer and is ignored.

Gate readiness and completion come from the workspace contract in
``checks.protocol``, the same definition the grader reads.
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

CHANGE_PROPOSALS = ".sek/planning/*/metadata/change-proposals/CP-*.md"
ACTION_COOLDOWN = 2.0
QUESTION_RETRY = 6.0
QUESTION_QUIET = 3.0
MAX_ATTEMPTS = 3
INVALID_DONE_GRACE = 120.0
CYCLE_CAP = 3
OPTION_RE = re.compile(r"^(\d+)\.\s+(.*)$")
TYPE_OWN = "type your own answer"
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
    "approve", "approval", "say yes", "ready for review", "sign off", "sign-off",
)
GATE_WORDS = (
    r"requirement(?:\s+brief)?(?:\.md)?|\bplan\b|plan's artifacts|"
    r"revised plan|\breport\b|change\s*proposal|cp-\d+|"
    r"requirement-brief\.md"
)
CHANGE_MARKERS = ("change proposal", "cp-00", "cp-0")
CHECK_RE = re.compile(r"^\[( |x|X|✓)\]\s*(.*)$")
REVIEW_MARKERS = re.compile(r"\bReview\b")
GATES = {
    "requirement": "requirement",
    "plan": "tickets",
    "report": "final-check",
}


def _box(line: str) -> str | None:
    """The text inside the question panel's left border, or None."""
    if "┃" not in line:
        return None
    return line.split("┃", 1)[1].strip()


def form_panel(screen: str) -> dict[str, object] | None:
    """Parse the active question-tool panel, or None when none is open.

    The active panel is headed `Questions`; a tall prompt can clip its footer
    and option list off the 40-line screen, so the plain heading is enough.
    A transcript echo is headed `# Questions` and has no footer; it is not an
    open panel.
    """
    lines = screen.splitlines()
    start = None
    header = ""
    for index, line in enumerate(lines):
        content = _box(line)
        if content in ("Questions", "# Questions"):
            start = index
            header = content
    if start is None:
        return None
    footer = "enter submit" in screen
    if header == "# Questions" and not footer:
        return None
    prompt: list[str] = []
    options: list[tuple[int, str]] = []
    checked: set[int] = set()
    multiple = "enter toggle" in screen
    for line in lines[start:]:
        content = _box(line)
        if content is None or not content:
            continue
        if content in ("Questions", "# Questions"):
            continue
        if "enter submit" in content or content.startswith(("↑↓", "⇆", "esc ")):
            continue
        if not options and content.endswith("Submit"):
            continue
        match = OPTION_RE.match(content)
        if match:
            number = int(match.group(1))
            label = match.group(2).strip()
            box = CHECK_RE.match(label)
            if box:
                multiple = True
                if box.group(1) != " ":
                    checked.add(number)
                label = box.group(2).strip()
            options.append((number, label))
            continue
        if not options:
            prompt.append(content)
    editing = "esc close" in screen or (
        footer and "↑↓ select" not in screen and "enter toggle" not in screen
    )
    return {
        "prompt": " ".join(prompt).strip(),
        "options": options,
        "editing": editing,
        "multiple": multiple,
        "checked": checked,
        "review": bool(REVIEW_MARKERS.search(screen))
        and not options
        and "enter submit" in screen,
    }


def is_approval_panel(prompt: str, options: list[tuple[int, str]]) -> bool:
    """A stage gate or Change Proposal approval, not a question using the word.

    "Approve these seams" and "an approved customer deletion" are ordinary
    questions, so the approval intent and a gate object must appear together.
    """
    if re.search(r"\bapproval:\s*(requirement|plan|report)\b", prompt, re.I):
        return True
    gate = rf"(?:{GATE_WORDS})"
    if re.search(
        rf"\b(?:do you approve|say yes to approve|please approve|approve)\b"
        rf"[^\n]{{0,180}}\b{gate}\b",
        prompt,
        re.I,
    ):
        return True
    for _, label in options:
        if re.search(rf"\bapprove\b[^\n]{{0,60}}\b{gate}\b", label, re.I):
            return True
        if re.fullmatch(r"yes,\s*approve", label.strip(), re.I):
            return True
    return False


def is_change_proposal(prompt: str) -> bool:
    lowered = prompt.lower()
    return any(marker in lowered for marker in CHANGE_MARKERS)


def approval_request(screen: str) -> bool:
    """The skill's prose approval prompt, outside the bordered question box."""
    lines = [line for line in screen.splitlines() if "┃" not in line]
    tail = "\n".join(lines).lower()
    if "approval" not in tail:
        return False
    return any(
        marker in tail
        for marker in ("say yes", "approve", "ready for review", "review report")
    )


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
        self._panel = ""
        self._panel_at = 0.0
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
        if turn.state == "permission":
            if now - self._last_action >= ACTION_COOLDOWN:
                self._last_action = now
                return Action("key", "Enter", "permission")
            return None

        panel = form_panel(turn.screen)
        if panel is not None and panel["prompt"]:
            return self._drive_panel(turn, panel)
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
            gate = self._gate_for(turn.screen.lower())
            if self._gate_ready(gate):
                return self._approve_prose(gate, turn)

        # No open control. A transcript question echo and an idle screen are
        # both left alone; the skill asks questions through the question tool.
        return None

    def _approve_prose(self, gate: str, turn: Turn) -> Action | None:
        planning = find_planning(self._workspace) if self._workspace else None
        key = f"prose:{gate}:{self._approval_key(planning)}"
        attempts = self._approval_attempts.get(key, 0)
        if attempts >= MAX_ATTEMPTS:
            return None
        self._approval_attempts[key] = attempts + 1
        self._last_action = turn.elapsed
        return Action("text", APPROVAL, "approval")

    def _drive_panel(self, turn: Turn, panel: dict[str, object]) -> Action | None:
        prompt = str(panel["prompt"])
        editing = bool(panel["editing"])
        key = ("edit:" if editing else "select:") + re.sub(
            r"\s+", " ", prompt
        ).strip().lower()
        if panel.get("multiple"):
            checked = sorted(panel.get("checked", set()))  # type: ignore[union-attr]
            key += f"|multi|{checked}"
        now = turn.elapsed
        if key != self._panel:
            self._panel = key
            self._panel_at = now
            self._attempts = 0
        if now - self._panel_at < QUESTION_QUIET:
            return None
        wait = QUESTION_RETRY if self._attempts else ACTION_COOLDOWN
        if now - self._last_action < wait or self._attempts >= MAX_ATTEMPTS:
            return None
        action = self._panel_action(turn, panel)
        if action is not None:
            self._attempts += 1
            self._last_action = now
        return action

    def _panel_action(self, turn: Turn, panel: dict[str, object]) -> Action | None:
        prompt = str(panel["prompt"])
        options: list[tuple[int, str]] = list(panel["options"])  # type: ignore[arg-type]
        editing = bool(panel["editing"])
        lowered = prompt.lower()

        if panel.get("review"):
            return Action("key", "Enter", "form-review")

        if panel.get("multiple"):
            return self._multi_action(prompt, options, set(panel["checked"]))  # type: ignore[arg-type]

        if is_approval_panel(prompt, options):
            if is_change_proposal(prompt):
                if self._change_proposal_ready(prompt, options):
                    return self._approve_form(
                        "change-proposal",
                        "change-proposal",
                        self._approve_index(options),
                    )
                self._record_question(prompt, "", "", False)
                return None
            gate = self._gate_for(lowered)
            if self._gate_ready(gate):
                return self._approve_form(gate, "approval", self._approve_index(options))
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
            index = self._recommended_index(options)
            return self._select(index, "question-recommended", editing)

        fact_id = str(fact["fact_id"])
        reply = str(fact["reply"])
        if editing:
            self._record_question(prompt, fact_id, reply, True)
            return Action("text", reply, "question-form")

        index = self._option_for_reply(reply, options)
        if index is not None:
            chosen = next(text for number, text in options if number == index)
            self._record_question(prompt, fact_id, chosen, True)
            return self._select(index, "question-form", editing)

        free = self._free_text_option(options)
        if free is not None:
            # Selecting the free-text option opens an edit field; the reply is
            # typed on the next screen.
            return self._select(free, "question-form", editing)

        index = self._recommended_index(options)
        chosen = next(
            (text for number, text in options if number == index), ""
        )
        self._record_question(prompt, fact_id, chosen, False)
        return self._select(index, "question-unmatched", editing)

    def _multi_action(
        self,
        prompt: str,
        options: list[tuple[int, str]],
        checked: set[int],
    ) -> Action | None:
        """Tick every recommended option, then move on to the review page."""
        self._record_question(prompt, "", "", False)
        desired = {
            number
            for number, label in options
            if "recommended" in label.lower()
        }
        if not desired and options:
            desired = {options[0][0]}
        toggle = sorted(desired.symmetric_difference(checked))
        if toggle:
            keys = ",".join(str(number) for number in toggle)
            return Action("keys", keys, "question-multi")
        return Action("key", "Tab", "question-multi-review")

    def _approve_form(self, gate: str, kind: str, index: int) -> Action | None:
        planning = find_planning(self._workspace) if self._workspace else None
        key = f"form:{gate}:{self._approval_key(planning)}"
        attempts = self._approval_attempts.get(key, 0)
        if attempts >= MAX_ATTEMPTS:
            return None
        self._approval_attempts[key] = attempts + 1
        return self._select(index, kind, False)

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

    @staticmethod
    def _gate_for(lowered: str) -> str:
        match = re.search(r"approval:\s*(requirement|plan|report)", lowered)
        if match:
            return GATES[match.group(1)]
        if "final check" in lowered or "report" in lowered:
            return "final-check"
        if "requirement" in lowered:
            return "requirement"
        return "tickets"

    def _change_proposal_ready(
        self, prompt: str, options: list[tuple[int, str]]
    ) -> bool:
        """A Change Proposal is decided after the draft file exists.

        It is not a gate: the proposal asks to change already approved
        artifacts, so the Final Check report cannot be ready yet.
        """
        planning = find_planning(self._workspace) if self._workspace else None
        if planning is None:
            return False
        folder = planning / "metadata/change-proposals"
        text = prompt + " " + " ".join(label for _, label in options)
        match = re.search(r"\bCP-\d+\b", text, re.IGNORECASE)
        if match:
            return (folder / f"{match.group(0).upper()}.md").is_file()
        return any(folder.glob("CP-*.md"))

    def _gate_ready(self, stage: str) -> bool:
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

    @staticmethod
    def _recommended_index(options: list[tuple[int, str]]) -> int:
        for number, text in options:
            if "recommended" in text.lower():
                return number
        return options[0][0] if options else 1

    @staticmethod
    def _free_text_option(options: list[tuple[int, str]]) -> int | None:
        for number, text in options:
            if TYPE_OWN in text.lower():
                return number
        return None

    @staticmethod
    def _approve_index(options: list[tuple[int, str]]) -> int:
        for number, text in options:
            low = text.lower()
            if "approve" in low or low.strip() in {"yes", "proceed"}:
                return number
        return options[0][0] if options else 1

    @staticmethod
    def _select(index: int, kind: str, editing: bool) -> Action:
        if editing or index <= 1:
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
            if TYPE_OWN in label.lower():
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
