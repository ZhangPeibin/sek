from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))
sys.path.insert(0, str(ROOT / "benchmark/task-definition"))

from bench import APPROVAL, TaskDefinitionBench  # noqa: E402
from kit.runner import Counts  # noqa: E402
from kit.turn import Turn  # noqa: E402
from task_definition_helpers import ANSWER_KEY, build_run  # noqa: E402


def make_bench(tmp_path: Path) -> TaskDefinitionBench:
    case = tmp_path / "case"
    case.mkdir(exist_ok=True)
    (case / "case.json").write_text(
        json.dumps({"id": "demo", "prompt": "prompt.md", "model": "pinned/model"}),
        encoding="utf-8",
    )
    (case / "answer-key.json").write_text(json.dumps(ANSWER_KEY), encoding="utf-8")
    return TaskDefinitionBench(case_dir=case)


def turn(
    screen: str, *, state: str = "reply", elapsed: float = 10.0, quiet: float = 0.0
) -> Turn:
    return Turn(
        screen=screen,
        state=state,
        interrupted=False,
        changed=quiet == 0.0,
        quiet_for=quiet,
        elapsed=elapsed,
    )


def ask(
    bench: TaskDefinitionBench,
    screen: str,
    state: str = "reply",
    at: float = 10.0,
):
    bench.act(turn(screen, state=state, elapsed=at))
    return bench.act(turn(screen, state=state, elapsed=at + 10.0))


def form_screen(prompt: str, options: list[str], *, editing: bool = False) -> str:
    lines = ["  ┃  Questions", "  ┃", f"  ┃  {prompt}", "  ┃"]
    for number, text in enumerate(options, 1):
        lines.append(f"  ┃  {number}. {text}")
    lines.append("  ┃")
    footer = (
        "enter submit  esc close"
        if editing
        else "↑↓ select  enter submit  esc dismiss"
    )
    lines.append(f"  ┃  {footer}")
    return "\n".join(lines)


def test_done_requires_the_protocol_contract(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path, stage_id="A999")
    assert bench.done(workspace) is None
    bench._invalid_since = time.monotonic() - 121
    assert bench.done(workspace) == "invalid-done"


def test_done_accepts_a_valid_workspace(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    assert bench.done(workspace) == "done"


def test_idle_screen_is_not_an_approval(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    assert bench.act(turn("Build · model\nctrl+p commands", elapsed=30.0)) is None


def test_prose_approval_is_detected_after_the_artifacts_exist(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = "Approval: Requirement\nThis one approval covers the brief. Say yes."
    action = bench.act(turn(screen, elapsed=10.0, quiet=4.0))
    assert action is not None
    assert action.value == APPROVAL
    assert bench.act(turn(screen, elapsed=20.0, quiet=4.0)) is None


def test_form_question_types_the_answer_key_value_and_records_it(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    prompt = "How long until a session is idle?"
    select = form_screen(prompt, ["30 minutes (Recommended)", "Type your own answer"])
    action = ask(bench, select, state="form", at=10.0)
    assert action is not None
    assert action.kind == "keys"
    assert action.value == "Down,Enter"

    edit = form_screen(
        prompt, ["30 minutes (Recommended)", "Type your own answer"], editing=True
    )
    action = ask(bench, edit, state="form", at=40.0)
    assert action is not None
    assert action.kind == "text"
    assert action.value == "15 minutes idle, 7 days absolute."
    questions = bench.summary(Counts(texts=1, keys=1))["questions"]
    assert questions[0]["fact_id"] == "idle-timeout"
    assert questions[0]["answered"] is True


def test_form_question_matching_an_option_selects_it(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = form_screen(
        "How long until a session is idle?",
        ["15 minutes idle, 7 days absolute. (Recommended)", "30 minutes"],
    )
    action = ask(bench, screen, state="form")
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    questions = bench.summary(Counts(texts=0, keys=1))["questions"]
    assert questions[0]["fact_id"] == "idle-timeout"
    assert questions[0]["answered"] is True


def test_form_question_without_the_value_is_marked_unanswered(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = form_screen(
        "How long until a session is idle?",
        ["30 minutes (Recommended)", "1 hour"],
    )
    action = ask(bench, screen, state="form")
    assert action is not None
    assert action.kind == "key"
    assert action.note == "question-unmatched"
    questions = bench.summary(Counts(texts=0, keys=1))["questions"]
    assert questions[0]["answered"] is False


def test_unmatched_question_accepts_the_recommended_option(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = form_screen(
        "May the Specs use these test seams?",
        ["Use these seams (Recommended)", "Name another seam"],
    )
    action = ask(bench, screen, state="form")
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "question-recommended"


def test_follow_up_reusing_a_settled_fact_accepts_the_recommendation(
    tmp_path: Path,
) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    first = form_screen(
        "How long until a session is idle?",
        ["15 minutes idle, 7 days absolute. (Recommended)", "30 minutes"],
    )
    assert ask(bench, first, state="form", at=10.0) is not None
    follow_up = form_screen(
        "Should an idle session also warn the user first?",
        ["Warn before expiry (Recommended)", "No warning"],
    )
    action = ask(bench, follow_up, state="form", at=40.0)
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "question-recommended"


def test_echoed_question_without_a_form_is_ignored(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = (
        "  ┃  # Questions\n"
        "  ┃\n"
        "  ┃  How long until a session is idle?\n"
        "  ┃  30 minutes (Recommended)\n"
    )
    assert ask(bench, screen) is None
    assert bench.summary(Counts(texts=0, keys=0))["questions"] == []


def test_approval_form_needs_artifacts_on_disk(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    empty = tmp_path / "empty"
    empty.mkdir()
    bench.done(empty)
    screen = form_screen(
        "Do you approve the Requirement brief as written?",
        ["Approve requirement (Recommended)", "Request changes"],
    )
    assert ask(bench, screen, state="form") is None

    _, workspace = build_run(tmp_path / "valid")
    bench = make_bench(tmp_path / "valid")
    bench.done(workspace)
    action = ask(bench, screen, state="form", at=40.0)
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "approval"


def test_approval_form_selects_a_non_first_approve_option(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = form_screen(
        "Do you approve the Plan as written?",
        ["Request changes", "Approve plan"],
    )
    action = ask(bench, screen, state="form")
    assert action is not None
    assert action.kind == "keys"
    assert action.value == "Down,Enter"
    assert action.note == "approval"


def test_change_proposal_form_gets_a_specific_approval(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = form_screen(
        "Approve Change Proposal CP-001?",
        ["Approve (Recommended)", "Decline"],
    )
    action = ask(bench, screen, state="form")
    assert action is not None
    assert action.note == "change-proposal"


def test_question_about_a_change_proposal_is_not_an_approval(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = form_screen(
        "Should I adopt these defaults through a change proposal and update the plan?",
        ["Adopt the defaults (Recommended)", "Keep the questions open"],
    )
    action = ask(bench, screen, state="form")
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "question-recommended"


def test_quota_in_agent_output_is_ignored(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    screen = "┃ a 429 Too Many Requests response\nBuild · model\nctrl+p commands"
    assert bench.act(turn(screen)) is None
    assert bench._stop == ""


def test_quota_modal_stops_the_run(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    screen = "    ┃ OpenCode Go weekly usage limit reached\nBuild · model"
    assert bench.act(turn(screen)) is None
    assert bench.done(tmp_path) == "quota"


def test_summary_records_model_and_arm(tmp_path: Path) -> None:
    bench = TaskDefinitionBench(case_dir=None, arm="off")
    summary = bench.summary(Counts(texts=0, keys=0))
    assert summary["arm"] == "off"
    assert summary["questions"] == []
    assert summary["invalid_done"] is False
    assert summary["model_id"] == ""
