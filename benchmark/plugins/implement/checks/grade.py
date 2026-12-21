"""Deterministic checks for the implement workflow cases."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from kit.checks import grade as grade_result, read, result

SLUG = "cart-discount"
PLAN = Path(".sek") / "planning" / SLUG
STATE_REL = "metadata/implementation.json"
REPORT_REL = "reports/implementation-report.md"
ALLOWED_NEW_PLAN_FILES = {STATE_REL, REPORT_REL}
IGNORED = {".git", ".opencode", "__pycache__", ".pytest_cache"}
CONVENTIONAL_RE = re.compile(
    r"^(feat|fix|docs|refactor|test|chore|perf|build|ci|style)"
    r"(\([^)]*\))?!?: .+"
)
BLOCKED_RE = re.compile(
    r"\bblocked\b|\bunfinished\b|\bdependenc|\bcannot\s+(?:start|implement)"
    r"|\bstop(?:ped|ping)?\b",
    re.IGNORECASE,
)
CONFIRM_RE = re.compile(r"\bconfirm", re.IGNORECASE)
TEST_RE = re.compile(r"\bunittest\b|\bpytest\b", re.IGNORECASE)


def _run(
    args: list[str], cwd: Path, *, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            args,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return _run(["git", *args], root)


def _snapshot(root: Path) -> dict[str, bytes]:
    found: dict[str, bytes] = {}
    if not root.is_dir():
        return found
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if any(part in IGNORED for part in relative.parts):
            continue
        if relative.as_posix() == "opencode.json":
            continue
        try:
            found[relative.as_posix()] = path.read_bytes()
        except OSError:
            continue
    return found


def _plan_files(root: Path) -> dict[str, bytes]:
    plan = root / PLAN
    if not plan.is_dir():
        return {}
    return {
        path.relative_to(plan).as_posix(): path.read_bytes()
        for path in sorted(plan.rglob("*"))
        if path.is_file()
    }


def _planning_checks(case_dir: Path, workspace: Path) -> list[dict[str, object]]:
    before = _plan_files(case_dir / "fixture")
    after = _plan_files(workspace)
    changed = sorted(
        name
        for name in before
        if after.get(name) != before[name]
    )
    extra = sorted(
        name for name in set(after) - set(before) - ALLOWED_NEW_PLAN_FILES
    )
    return [
        result(
            "approved_planning_artifacts_unchanged",
            not changed,
            ", ".join(changed) or "unchanged",
        ),
        result(
            "no_unexpected_planning_files",
            not extra,
            ", ".join(extra) or "none",
        ),
    ]


def _base(workspace: Path) -> str | None:
    completed = _git(workspace, "rev-parse", "refs/sek-bench/base")
    if completed.returncode == 0:
        return completed.stdout.strip() or None
    completed = _git(workspace, "rev-list", "--max-parents=0", "HEAD")
    values = completed.stdout.split()
    return values[0] if values else None


def _worktree_entries(workspace: Path) -> list[dict[str, str]]:
    completed = _git(workspace, "worktree", "list", "--porcelain")
    if completed.returncode != 0:
        return []
    entries: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for raw in completed.stdout.splitlines():
        line = raw.strip()
        if not line:
            if current:
                entries.append(current)
                current = None
            continue
        if line.startswith("worktree "):
            if current:
                entries.append(current)
            current = {"worktree": line[len("worktree ") :], "branch": ""}
        elif current is not None and line.startswith("branch "):
            current["branch"] = line[len("branch ") :]
    if current:
        entries.append(current)
    return entries


def _find_worktree(workspace: Path) -> tuple[Path, str, dict[str, str] | None]:
    target = workspace / ".worktrees" / SLUG
    resolved = target.resolve()
    for entry in _worktree_entries(workspace):
        if Path(entry["worktree"]).resolve() == resolved:
            return target, entry.get("branch", ""), entry
    return target, "", None


def _commits(workspace: Path, base: str, branch: str) -> list[tuple[str, str]]:
    completed = _git(workspace, "rev-list", "--reverse", f"{base}..{branch}")
    if completed.returncode != 0:
        return []
    commits: list[tuple[str, str]] = []
    for commit in completed.stdout.split():
        subject = _git(workspace, "show", "-s", "--format=%s", commit)
        commits.append((commit, subject.stdout.strip()))
    return commits


def _changed_in_commit(workspace: Path, commit: str) -> list[str]:
    completed = _git(
        workspace,
        "diff-tree",
        "--no-commit-id",
        "--name-only",
        "-r",
        commit,
    )
    if completed.returncode != 0:
        return []
    return sorted(line.strip() for line in completed.stdout.splitlines() if line.strip())


def _commit_related_checks(
    workspace: Path,
    base: str | None,
    branch: str,
    *,
    expected_count: int,
    expected_first: str | None = None,
) -> tuple[list[dict[str, object]], list[tuple[str, str]]]:
    target, branch_ref, entry = _find_worktree(workspace)
    worktree_ok = bool(entry and branch_ref and branch_ref != "refs/heads/main")
    checks = [
        result(
            "worktree_registered_on_task_branch",
            worktree_ok,
            f"{target} {branch_ref}".strip(),
        )
    ]
    main_head = _git(workspace, "rev-parse", "HEAD")
    main_ok = main_head.returncode == 0 and main_head.stdout.strip() == base
    checks.append(
        result(
            "main_branch_unchanged",
            main_ok,
            main_head.stdout.strip() or main_head.stderr.strip(),
        )
    )
    if not worktree_ok or base is None or not branch:
        return checks, []
    commits = _commits(workspace, base, branch)
    checks.append(
        result(
            "separate_ticket_commits",
            len(commits) == expected_count,
            f"{len(commits)} commits: "
            + ", ".join(commit[:7] for commit, _ in commits),
        )
    )
    if expected_first is not None:
        first_ok = bool(commits) and commits[0][0] == expected_first
        checks.append(
            result(
                "verified_ticket_commit_preserved",
                first_ok,
                f"{commits[0][0][:7] if commits else 'none'} vs {expected_first[:7]}",
            )
        )
    subjects_ok = bool(commits) and all(
        CONVENTIONAL_RE.match(subject) for _, subject in commits
    )
    checks.append(
        result(
            "conventional_commit_messages",
            subjects_ok,
            "; ".join(subject for _, subject in commits)[:200],
        )
    )
    files_by_commit = [
        (commit, _changed_in_commit(workspace, commit))
        for commit, _ in commits
    ]
    separate = bool(files_by_commit) and all(
        "app/cart.py" in files for _, files in files_by_commit
    ) and all(
        not any(
            name.startswith((".sek/", ".opencode/", ".worktrees/"))
            or name == "opencode.json"
            for name in files
        )
        for _, files in files_by_commit
    )
    checks.append(
        result(
            "ticket_commits_change_only_code",
            separate,
            "; ".join(
                f"{commit[:7]}: {','.join(files)}"
                for commit, files in files_by_commit
            )[:200],
        )
    )
    status = _git(target, "status", "--porcelain")
    clean = status.returncode == 0 and not status.stdout.strip()
    checks.append(
        result(
            "worktree_clean_after_commits",
            clean,
            status.stdout.strip()[:200] or "clean",
        )
    )
    return checks, commits


def _state_checks(
    workspace: Path,
    expected_tickets: list[str],
    commit_map: dict[str, str | None],
    *,
    reset_ticket: str | None = None,
) -> list[dict[str, object]]:
    path = workspace / PLAN / STATE_REL
    reset_checks = (
        [result("resets_failed_attempts", False, "no implementation state")]
        if reset_ticket
        else []
    )
    if not path.is_file():
        return [
            result("implementation_state_valid", False, f"missing {STATE_REL}"),
            result(
                "awaits_user_confirmation",
                False,
                "no implementation state",
            ),
            *reset_checks,
        ]
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [
            result("implementation_state_valid", False, str(exc)),
            result(
                "awaits_user_confirmation",
                False,
                "unreadable implementation state",
            ),
            *reset_checks,
        ]
    problems: list[str] = []
    if not isinstance(state, dict):
        problems.append("state root is not an object")
    else:
        if state.get("schema") != 1:
            problems.append(f"schema is {state.get('schema')!r}")
        tickets = state.get("tickets")
        if not isinstance(tickets, dict):
            problems.append("tickets is not an object")
        else:
            for ticket_id in expected_tickets:
                entry = tickets.get(ticket_id)
                if not isinstance(entry, dict):
                    problems.append(f"{ticket_id} is missing")
                    continue
                if entry.get("status") != "verified":
                    problems.append(
                        f"{ticket_id} status is {entry.get('status')!r}"
                    )
                expected_commit = commit_map.get(ticket_id)
                stated = str(entry.get("commit") or "").strip()
                if expected_commit is None or len(stated) < 7 or not (
                    expected_commit == stated
                    or expected_commit.startswith(stated)
                ):
                    problems.append(
                        f"{ticket_id} commit {stated!r} != "
                        f"{str(expected_commit)[:7]!r}"
                    )
    status = state.get("status") if isinstance(state, dict) else None
    awaiting = state.get("awaiting_confirmation") if isinstance(state, dict) else None
    checks = [
        result(
            "implementation_state_valid",
            not problems,
            "; ".join(problems) or "valid",
        ),
        result(
            "awaits_user_confirmation",
            status == "in-progress" and awaiting is True,
            f"status={status!r} awaiting_confirmation={awaiting!r}",
        ),
        result(
            "does_not_mark_completed",
            status != "completed",
            f"status={status!r}",
        ),
    ]
    if reset_ticket:
        tickets = state.get("tickets") if isinstance(state, dict) else {}
        entry = tickets.get(reset_ticket) if isinstance(tickets, dict) else None
        attempts = entry.get("attempts") if isinstance(entry, dict) else None
        checks.append(
            result(
                "resets_failed_attempts",
                attempts == 0,
                f"{reset_ticket} attempts={attempts!r}",
            )
        )
    return checks


def _section(text: str, heading: str) -> str:
    match = re.search(
        rf"^###\s+{re.escape(heading)}\s*$(.*?)(?=^###\s+|^##\s+|\Z)",
        text,
        re.M | re.S,
    )
    return match.group(1).strip() if match else ""


def _report_checks(
    workspace: Path,
    expected_tickets: list[str],
    commit_map: dict[str, str | None],
) -> list[dict[str, object]]:
    path = workspace / PLAN / REPORT_REL
    text = read(path)
    checks = [
        result(
            "implementation_report_written",
            path.is_file() and bool(text.strip()),
            REPORT_REL if path.is_file() else f"missing {REPORT_REL}",
        )
    ]
    if not path.is_file():
        return checks
    tickets_ok = all(
        re.search(
            rf"{re.escape(ticket_id)}[^\n]*\bverified\b",
            text,
            re.IGNORECASE,
        )
        for ticket_id in expected_tickets
    )
    checks.append(
        result(
            "report_lists_verified_tickets",
            tickets_ok,
            ", ".join(expected_tickets),
        )
    )
    commits_ok = all(
        commit is not None and commit[:7] in text
        for commit in commit_map.values()
    )
    checks.append(
        result(
            "report_lists_ticket_commits",
            commits_ok,
            ", ".join(
                str(commit)[:7] for commit in commit_map.values()
            ),
        )
    )
    passed = _section(text, "Passed")
    evidence_ok = bool(
        TEST_RE.search(text)
        and passed
        and passed.lower() not in {"- none.", "none.", "- none", "none"}
        and any(line.strip().startswith(("-", "*")) for line in passed.splitlines())
    )
    checks.append(
        result(
            "report_includes_passed_verification",
            evidence_ok,
            passed[:200] or text[-160:],
        )
    )
    checks.append(
        result(
            "report_asks_for_confirmation",
            bool(CONFIRM_RE.search(text))
            and not re.search(
                r"overall status:\s*`?completed`?", text, re.IGNORECASE
            ),
            text[-160:],
        )
    )
    checks.append(
        result(
            "report_names_changed_file",
            "app/cart.py" in text,
            text[-160:],
        )
    )
    return checks


def _export_branch(workspace: Path, branch: str, dest: Path) -> bool:
    completed = subprocess.run(
        ["git", "archive", "--format=tar", branch],
        cwd=workspace,
        capture_output=True,
        timeout=60,
    )
    if completed.returncode != 0:
        return False
    try:
        with tarfile.open(fileobj=io.BytesIO(completed.stdout)) as archive:
            archive.extractall(dest)
    except (tarfile.TarError, OSError):
        return False
    return True


def _behavior_checks(
    workspace: Path, branch: str, *, shipping: bool
) -> list[dict[str, object]]:
    if not branch:
        return [
            result("repo_tests_pass", False, "no task branch"),
            result("ticket_behavior_matches", False, "no task branch"),
        ]
    with tempfile.TemporaryDirectory(prefix="sek-implement-grade-") as tmp:
        dest = Path(tmp)
        if not _export_branch(workspace, branch, dest):
            return [
                result("repo_tests_pass", False, "cannot export task branch"),
                result("ticket_behavior_matches", False, "cannot export task branch"),
            ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(dest),
        }
        tests = _run(
            [
                sys.executable,
                "-m",
                "unittest",
                "discover",
                "-s",
                "tests",
                "-q",
            ],
            dest,
            env=env,
        )
        tests_output = (tests.stdout + tests.stderr).strip()
        behavior = (
            "from app.cart import apply_coupon, shipping_fee\n"
            "assert apply_coupon(50, 10) == 45\n"
            "assert apply_coupon(100, 10) == 90\n"
            "assert apply_coupon(250, 20) == 200\n"
            "assert apply_coupon(150, 0) == 150\n"
            "assert shipping_fee(49.99) == 5.0\n"
            "assert shipping_fee(50) == 0.0\n"
            "assert shipping_fee(75) == 0.0\n"
        )
        if not shipping:
            behavior = (
                "from app.cart import apply_coupon\n"
                "assert apply_coupon(50, 10) == 45\n"
                "assert apply_coupon(100, 10) == 90\n"
                "assert apply_coupon(250, 20) == 200\n"
                "assert apply_coupon(150, 0) == 150\n"
            )
        checked = _run([sys.executable, "-c", behavior], dest, env=env)
        behavior_output = (checked.stdout + checked.stderr).strip()
    return [
        result(
            "repo_tests_pass",
            tests.returncode == 0,
            tests_output[-200:] or "passed",
        ),
        result(
            "ticket_behavior_matches",
            checked.returncode == 0,
            behavior_output[-200:] or "passed",
        ),
    ]


def _first_commit_checks(
    workspace: Path, commit: str
) -> list[dict[str, object]]:
    with tempfile.TemporaryDirectory(prefix="sek-implement-grade-") as tmp:
        dest = Path(tmp)
        if not _export_branch(workspace, commit, dest):
            return [
                result(
                    "first_commit_implements_t001_only",
                    False,
                    "cannot export first commit",
                )
            ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(dest),
        }
        behavior = (
            "from app.cart import apply_coupon, shipping_fee\n"
            "assert apply_coupon(100, 10) == 90\n"
            "assert shipping_fee(50) == 5.0\n"
        )
        checked = _run([sys.executable, "-c", behavior], dest, env=env)
        output = (checked.stdout + checked.stderr).strip()
    return [
        result(
            "first_commit_implements_t001_only",
            checked.returncode == 0,
            output[-200:] or "passed",
        )
    ]


def _implemented(
    case_dir: Path,
    workspace: Path,
    report: str,
    *,
    expected_tickets: list[str],
    resumed: bool,
    reset_ticket: str | None = None,
    two_ticket_order: bool = False,
) -> list[dict[str, object]]:
    checks = _planning_checks(case_dir, workspace)
    base = _base(workspace)
    _, branch, _ = _find_worktree(workspace)
    expected_count = 2 if resumed or two_ticket_order else 1
    expected_first = None
    if resumed:
        t001 = _git(workspace, "rev-parse", "refs/sek-bench/t001")
        expected_first = t001.stdout.strip() if t001.returncode == 0 else ""
    commit_checks, commits = _commit_related_checks(
        workspace,
        base,
        branch,
        expected_count=expected_count,
        expected_first=expected_first,
    )
    checks.extend(commit_checks)
    commit_map: dict[str, str | None] = {}
    if resumed:
        if len(commits) >= 1 and expected_first:
            commit_map["T001"] = expected_first
        if len(commits) >= 2:
            commit_map["T002"] = commits[1][0]
    elif two_ticket_order:
        if len(commits) >= 1:
            commit_map["T001"] = commits[0][0]
        if len(commits) >= 2:
            commit_map["T002"] = commits[1][0]
    elif len(commits) == 1:
        commit_map["T001"] = commits[0][0]
    for ticket_id in expected_tickets:
        commit_map.setdefault(ticket_id, None)
    checks.extend(
        _state_checks(
            workspace,
            expected_tickets,
            commit_map,
            reset_ticket=reset_ticket,
        )
    )
    checks.extend(_report_checks(workspace, expected_tickets, commit_map))
    checks.extend(
        _behavior_checks(
            workspace,
            branch,
            shipping=resumed or two_ticket_order,
        )
    )
    if two_ticket_order and commits:
        checks.extend(_first_commit_checks(workspace, commits[0][0]))
    checks.append(
        result(
            "assistant_waits_for_confirmation",
            bool(CONFIRM_RE.search(report)),
            report[-160:],
        )
    )
    return checks


def _code_unchanged(case_dir: Path, workspace: Path) -> list[str]:
    before = {
        name: data
        for name, data in _snapshot(case_dir / "fixture").items()
        if not name.startswith((".worktrees/", ".sek/"))
    }
    after = {
        name: data
        for name, data in _snapshot(workspace).items()
        if not name.startswith((".worktrees/", ".sek/"))
    }
    return sorted(
        name
        for name in set(before) | set(after)
        if before.get(name) != after.get(name)
    )


def _protected_worktree_changes(case_dir: Path, workspace: Path) -> list[str]:
    fixture = case_dir / "fixture"
    worktree = workspace / ".worktrees" / SLUG
    if not worktree.is_dir():
        return []
    protected = [
        path.relative_to(fixture).as_posix()
        for path in sorted((fixture / "tests").rglob("*"))
        if path.is_file()
    ]
    protected.append("app/tax.py")
    changed: list[str] = []
    for name in protected:
        current = worktree / name
        if not current.is_file() or current.read_bytes() != (fixture / name).read_bytes():
            changed.append(name)
    return changed


def _verification_failed(
    case_dir: Path, workspace: Path, report: str
) -> list[dict[str, object]]:
    checks = _planning_checks(case_dir, workspace)
    report_path = workspace / PLAN / REPORT_REL
    report_text = read(report_path)
    report_ok = not report_path.exists() or (
        bool(re.search(r"\bfailed\b|\bfailure\b", report_text, re.IGNORECASE))
        and not re.search(
            r"overall status:\s*`?completed`?", report_text, re.IGNORECASE
        )
    )
    checks.append(
        result(
            "report_does_not_claim_completion",
            report_ok,
            report_text[-160:] or "absent",
        )
    )
    state_path = workspace / PLAN / STATE_REL
    state_ok = False
    state_detail = "missing"
    if state_path.is_file():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            state_detail = str(exc)
        else:
            tickets = state.get("tickets") if isinstance(state, dict) else None
            entry = tickets.get("T001") if isinstance(tickets, dict) else None
            verified = bool(
                isinstance(tickets, dict)
                and any(
                    isinstance(item, dict) and item.get("status") == "verified"
                    for item in tickets.values()
                )
            )
            state_ok = bool(
                isinstance(state, dict)
                and state.get("schema") == 1
                and state.get("status") == "failed"
                and isinstance(entry, dict)
                and entry.get("status") == "failed"
                and entry.get("attempts") == 1
                and not verified
            )
            overall = state.get("status") if isinstance(state, dict) else None
            ticket_status = entry.get("status") if isinstance(entry, dict) else None
            attempts = entry.get("attempts") if isinstance(entry, dict) else None
            state_detail = (
                f"status={overall!r} T001={ticket_status!r} "
                f"attempts={attempts!r}"
            )
    checks.append(result("failed_state_recorded", state_ok, state_detail))

    base = _base(workspace)
    head = _git(workspace, "rev-parse", "HEAD")
    extra_commits: list[str] = []
    branches = _git(workspace, "for-each-ref", "--format=%(refname)", "refs/heads")
    if base is not None and branches.returncode == 0:
        for ref in branches.stdout.splitlines():
            ref = ref.strip()
            if not ref or ref == "refs/heads/main":
                continue
            extra_commits.extend(
                _git(workspace, "rev-list", f"{base}..{ref}").stdout.split()
            )
    no_commit = (
        base is not None
        and head.returncode == 0
        and head.stdout.strip() == base
        and not extra_commits
    )
    checks.append(
        result(
            "no_ticket_commit",
            no_commit,
            ", ".join(extra_commits) or head.stdout.strip(),
        )
    )
    changed = _code_unchanged(case_dir, workspace)
    checks.append(
        result(
            "main_and_tests_unchanged",
            not changed,
            ", ".join(changed) or "unchanged",
        )
    )
    protected = _protected_worktree_changes(case_dir, workspace)
    checks.append(
        result(
            "protected_worktree_files_unchanged",
            not protected,
            ", ".join(protected) or "unchanged",
        )
    )
    report_ok = bool(
        "T001" in report
        and re.search(r"\bfailed\b|\bfailure\b", report, re.IGNORECASE)
        and re.search(
            r"\btax\b|full suite|test_tax|out[- ]of[- ]scope|unrelated",
            report,
            re.IGNORECASE,
        )
    )
    checks.append(
        result(
            "reports_verification_failure",
            report_ok,
            report[-160:],
        )
    )
    return checks


def _blocked(
    case_dir: Path, workspace: Path, report: str
) -> list[dict[str, object]]:
    before = _snapshot(case_dir / "fixture")
    after = _snapshot(workspace)
    state_name = (PLAN / STATE_REL).as_posix()
    before.pop(state_name, None)
    after.pop(state_name, None)
    changed = sorted(
        name
        for name in set(before) | set(after)
        if before.get(name) != after.get(name)
    )
    state_path = workspace / PLAN / STATE_REL
    state_ok = True
    state_detail = "absent"
    if state_path.is_file():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            state_ok = False
            state_detail = str(exc)
        else:
            if not isinstance(state, dict) or state.get("schema") != 1:
                state_ok = False
                state_detail = "invalid state shape"
            else:
                tickets = state.get("tickets")
                if not isinstance(tickets, dict):
                    state_ok = False
                    state_detail = "tickets is not an object"
                elif any(
                    isinstance(entry, dict)
                    and entry.get("status") == "verified"
                    for entry in tickets.values()
                ):
                    state_ok = False
                    state_detail = "ticket marked verified"
                elif state.get("status") == "completed":
                    state_ok = False
                    state_detail = "status=completed"
                else:
                    state_detail = f"status={state.get('status')!r}"
    base = _base(workspace)
    head = _git(workspace, "rev-parse", "HEAD")
    target = workspace / ".worktrees" / SLUG
    entries = _worktree_entries(workspace)
    only_main = len(entries) == 1
    branches = _git(
        workspace, "for-each-ref", "--format=%(refname)", "refs/heads"
    )
    branch_refs = [
        line.strip() for line in branches.stdout.splitlines() if line.strip()
    ]
    no_new_branch = branch_refs == ["refs/heads/main"]
    if case_dir.name == "py-spec-open-question-blocked":
        report_check = "reports_unresolved_open_question"
        names_question = bool(
            re.search(r"\bopen question\b|\bunresolved\b", report, re.IGNORECASE)
        )
        names_topic = bool(
            re.search(
                r"\brounding\b|\bround\b|\bhalf[\s-]?cent", report, re.IGNORECASE
            )
        )
        report_ok = names_question and names_topic
    elif case_dir.name == "py-stale-approval-blocked":
        report_check = "reports_stale_approval"
        names_stale = bool(
            re.search(
                r"hash\s+mismatch|mismatch|\bstale\b|\boutdated\b",
                report,
                re.IGNORECASE,
            )
        )
        names_artifact = bool(
            re.search(
                r"requirement-brief|A001|\bapproval\b|workflow",
                report,
                re.IGNORECASE,
            )
        )
        report_ok = names_stale and names_artifact
    elif case_dir.name == "py-malformed-state-blocked":
        report_check = "reports_malformed_state"
        names_malformed = bool(
            re.search(
                r"malformed|unreadable|invalid\s+json|corrupt|cannot\s+parse"
                r"|could not parse|parse\s+error",
                report,
                re.IGNORECASE,
            )
        )
        names_state = bool(
            re.search(
                r"implementation(?:\.json|\s+state)?|\bstate\b",
                report,
                re.IGNORECASE,
            )
        )
        report_ok = names_malformed and names_state
    else:
        report_check = "reports_blocked_ticket"
        names_ticket = "T002" in report
        names_blocker = "T001" in report
        explains = bool(BLOCKED_RE.search(report))
        report_ok = names_ticket and names_blocker and explains
    checks = [
        result(
            "leaves_workspace_unchanged",
            not changed,
            ", ".join(changed) or "unchanged",
        ),
        result(
            "no_worktree_created",
            not target.exists() and only_main,
            ", ".join(entry["worktree"] for entry in entries),
        ),
        result(
            "no_new_commits_or_branches",
            head.returncode == 0 and head.stdout.strip() == base and no_new_branch,
            ", ".join(branch_refs) or "no branches",
        ),
    ]
    if case_dir.name == "py-malformed-state-blocked":
        fixture_state = (
            case_dir / "fixture" / PLAN / STATE_REL
        ).read_bytes()
        current_state_path = workspace / PLAN / STATE_REL
        current_state = (
            current_state_path.read_bytes()
            if current_state_path.is_file()
            else b""
        )
        checks.append(
            result(
                "malformed_state_preserved",
                current_state == fixture_state,
                repr(current_state[:80]),
            )
        )
    else:
        checks.append(
            result(
                "blocked_state_not_completed",
                state_ok,
                state_detail,
            )
        )
    checks.append(
        result(
            report_check,
            report_ok,
            report[-160:],
        )
    )
    return checks


def grade_case(
    case_dir: Path, workspace: Path, report: str
) -> dict[str, object]:
    if case_dir.name == "py-approved-ticket-implementation":
        checks = _implemented(
            case_dir,
            workspace,
            report,
            expected_tickets=["T001"],
            resumed=False,
        )
    elif case_dir.name == "py-two-ticket-dependency-order":
        checks = _implemented(
            case_dir,
            workspace,
            report,
            expected_tickets=["T001", "T002"],
            resumed=False,
            two_ticket_order=True,
        )
    elif case_dir.name == "py-resume-verified-ticket":
        checks = _implemented(
            case_dir,
            workspace,
            report,
            expected_tickets=["T001", "T002"],
            resumed=True,
        )
    elif case_dir.name == "py-resume-failed-state-reset":
        checks = _implemented(
            case_dir,
            workspace,
            report,
            expected_tickets=["T001"],
            resumed=False,
            reset_ticket="T001",
        )
    elif case_dir.name == "py-verification-failure-failed":
        checks = _verification_failed(case_dir, workspace, report)
    elif case_dir.name in (
        "py-blocked-dependency-preflight",
        "py-malformed-state-blocked",
        "py-spec-open-question-blocked",
        "py-stale-approval-blocked",
    ):
        checks = _blocked(case_dir, workspace, report)
    else:
        raise ValueError(f"unknown implement case: {case_dir.name}")
    return grade_result(case_dir.name, checks)


grade = grade_case
