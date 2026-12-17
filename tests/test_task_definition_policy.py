from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))
sys.path.insert(0, str(ROOT / "benchmark/task-definition"))

from bench import APPROVAL, TaskDefinitionBench, form_panel  # noqa: E402
from kit.runner import Counts  # noqa: E402
from kit.turn import Turn  # noqa: E402
from task_definition_helpers import build_run  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures/task_definition"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def make_bench(tmp_path: Path, answer_key: dict | None = None) -> TaskDefinitionBench:
    case = tmp_path / "case"
    case.mkdir(parents=True, exist_ok=True)
    (case / "case.json").write_text(
        json.dumps({"id": "demo", "prompt": "prompt.md", "model": "pinned/model"}),
        encoding="utf-8",
    )
    (case / "answer-key.json").write_text(
        json.dumps(answer_key or {"facts": []}),
        encoding="utf-8",
    )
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
    state: str = "form",
    at: float = 10.0,
):
    bench.act(turn(screen, state=state, elapsed=at))
    return bench.act(turn(screen, state=state, elapsed=at + 10.0))


def panel_screen(prompt: str, options: list[str], *, editing: bool = False) -> str:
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


def test_real_fixtures_parse_into_panels() -> None:
    select = form_panel(fixture("question_select.txt"))
    assert select is not None
    assert select["prompt"].startswith("When should an accepted event's retry window start?")
    assert select["editing"] is False
    assert len(select["options"]) == 3
    assert select["options"][0][1] == "From acceptance (Recommended)"
    assert select["options"][2][1] == "Type your own answer"

    edit = form_panel(fixture("question_edit.txt"))
    assert edit is not None
    assert edit["editing"] is True
    assert edit["prompt"].startswith("The requirement brief is verified")
    assert edit["options"][0][1] == "Explicit page acknowledgement (Recommended)"

    free = form_panel(fixture("question_free_text.txt"))
    assert free is not None
    assert free["editing"] is False
    assert free["options"] == [(1, "Type your own answer")]

    clipped = form_panel(fixture("question_clipped.txt"))
    assert clipped is not None
    assert clipped["prompt"].startswith("Approval: Plan")
    assert clipped["editing"] is False
    assert clipped["options"] == []

    multi = form_panel(fixture("question_multiselect.txt"))
    assert multi is not None
    assert multi["prompt"].startswith("“Some of them have been running for years”")
    assert multi["multiple"] is True
    assert multi["checked"] == {1}
    assert multi["options"][1][1] == "Large, long operations (Recommended)"

    assert form_panel(fixture("transcript_echo.txt")) is None
    assert form_panel(fixture("home_splash.txt")) is None


def test_word_approved_is_not_an_approval_gate(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = panel_screen(
        "After an admin starts an approved customer deletion, when should the "
        "customer data be removed?",
        ["Immediately in the same operation (Recommended)", "After a grace period"],
    )
    action = ask(bench, screen)
    assert action is not None
    assert action.note == "question-recommended"

    seams = panel_screen(
        "Before I verify the Specs: do these test seams work for you?",
        ["Approve these seams (Recommended)", "Change the seams"],
    )
    bench = make_bench(tmp_path / "seams")
    bench.done(workspace)
    action = ask(bench, seams)
    assert action is not None
    assert action.note == "question-recommended"


def test_multiselect_panel_ticks_recommended_options_then_reviews(
    tmp_path: Path,
) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = fixture("question_multiselect.txt")
    action = ask(bench, screen, at=10.0)
    assert action is not None
    assert action.kind == "keys"
    assert action.value == "2"
    assert action.note == "question-multi"

    ticked = screen.replace("2. [ ]", "2. [✓]")
    action = ask(bench, ticked, at=40.0)
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Tab"
    assert action.note == "question-multi-review"


def test_clipped_approval_panel_is_answered_with_enter(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    action = ask(bench, fixture("question_clipped.txt"), state="reply")
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "approval"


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


def test_transcript_echo_is_ignored(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    assert ask(bench, fixture("transcript_echo.txt"), state="reply") is None
    assert bench.summary(Counts(texts=0, keys=0))["questions"] == []


def test_real_select_panel_accepts_the_recommended_option(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    action = ask(bench, fixture("question_select.txt"))
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "question-recommended"
    questions = bench.summary(Counts(texts=0, keys=1))["questions"]
    assert questions[0]["fact_id"] == ""
    assert questions[0]["answered"] is False


def test_real_select_panel_matches_the_first_answer_option(tmp_path: Path) -> None:
    key = {
        "facts": [
            {
                "id": "retry-window",
                "question_matches": ["retry window"],
                "answer": "From acceptance",
            }
        ]
    }
    bench = make_bench(tmp_path, key)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    action = ask(bench, fixture("question_select.txt"))
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "question-form"
    item = bench.summary(Counts(texts=0, keys=1))["questions"][0]
    assert item["fact_id"] == "retry-window"
    assert item["answered"] is True
    assert item["reply"] == "From acceptance (Recommended)"


def test_real_select_panel_arrows_to_a_later_answer_option(tmp_path: Path) -> None:
    key = {
        "facts": [
            {
                "id": "retry-window",
                "question_matches": ["retry window"],
                "answer": "From provider event time",
            }
        ]
    }
    bench = make_bench(tmp_path, key)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    action = ask(bench, fixture("question_select.txt"))
    assert action is not None
    assert action.kind == "keys"
    assert action.value == "Down,Enter"
    assert action.note == "question-form"
    item = bench.summary(Counts(texts=0, keys=1))["questions"][0]
    assert item["answered"] is True
    assert item["reply"] == "From provider event time"


def test_free_text_panel_opens_custom_answer_then_types_it(tmp_path: Path) -> None:
    key = {
        "facts": [
            {
                "id": "idle-timeout",
                "question_matches": ["idle"],
                "answer": "15 minutes idle, 7 days absolute.",
            }
        ]
    }
    bench = make_bench(tmp_path, key)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    action = ask(bench, fixture("question_free_text.txt"), at=10.0)
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "question-form"

    editing = fixture("question_free_text.txt").replace(
        "↑↓ select  enter submit  esc dismiss", "enter submit  esc close"
    )
    action = ask(bench, editing, at=40.0)
    assert action is not None
    assert action.kind == "text"
    assert action.value == "15 minutes idle, 7 days absolute."
    item = bench.summary(Counts(texts=1, keys=1))["questions"][0]
    assert item["fact_id"] == "idle-timeout"
    assert item["answered"] is True


def test_real_edit_panel_types_the_answer_key_value(tmp_path: Path) -> None:
    key = {
        "facts": [
            {
                "id": "acknowledgement",
                "question_matches": ["acknowledg"],
                "answer": "Use an explicit Acknowledge action on the page itself.",
            }
        ]
    }
    bench = make_bench(tmp_path, key)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    action = ask(bench, fixture("question_edit.txt"))
    assert action is not None
    assert action.kind == "text"
    assert action.value == "Use an explicit Acknowledge action on the page itself."
    item = bench.summary(Counts(texts=1, keys=0))["questions"][0]
    assert item["fact_id"] == "acknowledgement"
    assert item["answered"] is True


def test_follow_up_reusing_a_settled_fact_accepts_the_recommendation(
    tmp_path: Path,
) -> None:
    key = {
        "facts": [
            {
                "id": "idle-timeout",
                "question_matches": ["idle"],
                "answer": "15 minutes idle, 7 days absolute.",
            }
        ]
    }
    bench = make_bench(tmp_path, key)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    first = panel_screen(
        "How long until a session is idle?",
        ["15 minutes idle, 7 days absolute. (Recommended)", "30 minutes"],
    )
    assert ask(bench, first, at=10.0) is not None
    follow_up = panel_screen(
        "Should an idle session also warn the user first?",
        ["Warn before expiry (Recommended)", "No warning"],
    )
    action = ask(bench, follow_up, at=40.0)
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "question-recommended"


def test_question_about_a_change_proposal_is_not_an_approval(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = panel_screen(
        "Should I adopt these defaults through a change proposal and update the plan?",
        ["Adopt the defaults (Recommended)", "Keep the questions open"],
    )
    action = ask(bench, screen)
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "question-recommended"


def test_approval_form_needs_gate_artifacts(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    empty = tmp_path / "empty"
    empty.mkdir()
    bench.done(empty)
    screen = panel_screen(
        "Do you approve the Requirement brief as written?",
        ["Approve requirement (Recommended)", "Request changes"],
    )
    assert ask(bench, screen) is None

    _, workspace = build_run(tmp_path / "valid")
    bench = make_bench(tmp_path / "valid")
    bench.done(workspace)
    action = ask(bench, screen, at=40.0)
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "approval"


def test_approval_form_selects_a_non_first_approve_option(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = panel_screen(
        "Do you approve the Plan as written?",
        ["Request changes", "Approve plan"],
    )
    action = ask(bench, screen)
    assert action is not None
    assert action.kind == "keys"
    assert action.value == "Down,Enter"
    assert action.note == "approval"


def test_change_proposal_form_needs_the_draft_file(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    bench.done(workspace)
    screen = panel_screen(
        "Final Check confirmed a finding. Do you approve CP-001?",
        ["Approve CP-001", "Decline CP-001"],
    )
    assert ask(bench, screen) is None


def test_change_proposal_form_gets_a_specific_approval(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    _, workspace = build_run(tmp_path)
    planning = workspace / ".sek/planning/demo"
    proposals = planning / "metadata/change-proposals"
    proposals.mkdir(parents=True, exist_ok=True)
    (proposals / "CP-001.md").write_text("# CP-001: wording\n", encoding="utf-8")
    bench.done(workspace)
    screen = panel_screen(
        "Final Check confirmed a finding. Do you approve CP-001?",
        ["Approve CP-001", "Decline CP-001"],
    )
    action = ask(bench, screen)
    assert action is not None
    assert action.kind == "key"
    assert action.value == "Enter"
    assert action.note == "change-proposal"


def test_prose_approval_is_answered_after_gate_artifacts_exist(tmp_path: Path) -> None:
    bench = make_bench(tmp_path)
    empty = tmp_path / "empty"
    empty.mkdir()
    bench.done(empty)
    screen = (
        "Approval: Requirement\n"
        "This one approval covers the brief. Say yes to approve, or tell me what to change."
    )
    assert bench.act(turn(screen, state="reply", elapsed=10.0, quiet=4.0)) is None

    _, workspace = build_run(tmp_path / "valid")
    bench = make_bench(tmp_path / "valid")
    bench.done(workspace)
    action = bench.act(turn(screen, state="reply", elapsed=10.0, quiet=4.0))
    assert action is not None
    assert action.kind == "text"
    assert action.value == APPROVAL
    assert action.note == "approval"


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
