from __future__ import annotations

import io
import json
import subprocess
from types import SimpleNamespace
from urllib.request import HTTPSHandler
from urllib.response import addinfourl

import pytest

from sek import pull_request
from sek.pull_request import PullRequest, PullRequestError, fetch_pull_request, valid_repository

REPO = "acme-co/app.py"
SHA = "a" * 40
BASE = f"/repos/{REPO}"
PULL = BASE + "/pulls/42"
RUNS = BASE + f"/commits/{SHA}/check-runs?per_page=100&page=1&filter=latest"
STATUS = BASE + f"/commits/{SHA}/status?per_page=100&page=1"
REVIEWS = PULL + "/reviews?per_page=100&page=1"
HEADING = "## Security-sensitive change — human review required"
APPROVED = {"user": {"login": "Alex"}, "state": "APPROVED", "commit_id": SHA}
CHANGES = {"user": {"login": "alex"}, "state": "CHANGES_REQUESTED"}


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> dict:
    responses = {
        PULL: {
            "number": 42, "base": {"repo": {"full_name": REPO}},
            "head": {"sha": SHA}, "state": "open", "merged": False, "draft": False,
            "body": None, "requested_reviewers": [], "requested_teams": [],
        },
        RUNS: {"total_count": 0, "check_runs": []},
        STATUS: {"total_count": 0, "statuses": []},
        REVIEWS: [],
    }

    def run(command, *, stdin, stdout, stderr, check, timeout, env):
        assert command[:-1] == ["/bin/gh", "api", "--hostname", "github.com", "--method", "GET"]
        assert stdin == stderr == subprocess.DEVNULL
        assert env["GH_PROMPT_DISABLED"] == "1" and check and 0 < timeout <= 8
        assert command[-1] in responses
        response = responses[command[-1]]
        if isinstance(response, Exception):
            raise response
        stdout.write(response if isinstance(response, bytes) else json.dumps(response).encode())
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(pull_request, "time", SimpleNamespace(monotonic=lambda: 0))
    monkeypatch.setattr(pull_request.shutil, "which", lambda cmd: "/bin/gh")
    monkeypatch.setattr(pull_request.subprocess, "run", run)
    return responses


def test_reads_head_checks_and_keeps_security_review_separate(github: dict) -> None:
    github[PULL].update(body=f"Summary\r\n\r\n{HEADING}\r\n", draft=True)
    github[RUNS] = {"total_count": 4, "check_runs": [
        {"name": "test", "status": "completed", "conclusion": "success"},
        {"name": "lint", "status": "completed", "conclusion": "neutral"},
        {"name": "build", "status": "in_progress", "conclusion": None},
        {"name": "integration", "status": "completed", "conclusion": "cancelled"},
    ]}
    github[STATUS] = {"total_count": 2, "statuses": [
        {"context": "ci\x1b\n\ud800x", "state": "error"},
        {"context": "deploy", "state": "pending"},
    ]}
    github[REVIEWS] = [CHANGES, APPROVED, dict(APPROVED, state="COMMENTED")]
    assert fetch_pull_request(REPO, 42) == PullRequest(
        state="draft", sha=SHA, review="approved", security_required=True,
        checks=(
            ("test", "passed"), ("lint", "skipped"), ("build", "pending"),
            ("integration", "failed"), ("ci   x", "failed"), ("deploy", "pending"),
        ),
    )


@pytest.mark.parametrize(("state", "merged", "expected"), [
    ("open", False, "open"), ("closed", False, "closed"), ("closed", True, "merged"),
])
def test_pr_state_without_checks_or_votes(github: dict, state: str, merged: bool, expected: str) -> None:
    github[PULL].update(state=state, merged=merged, body="quoted " + HEADING)
    assert fetch_pull_request(REPO, 42) == PullRequest(expected, SHA, (), "none", False)


@pytest.mark.parametrize(("reviews", "expected"), [
    ([APPROVED, CHANGES], "changes_requested"),
    ([CHANGES, dict(APPROVED, user={"login": "another"})], "changes_requested"),
    ([APPROVED, dict(APPROVED, state="DISMISSED")], "none"),
    ([dict(APPROVED, commit_id="b" * 40)], "pending"),
    ([CHANGES, dict(APPROVED, state="PENDING")], "changes_requested"),
])
def test_review_uses_latest_decision_per_reviewer(github: dict, reviews: list, expected: str) -> None:
    github[REVIEWS] = reviews
    assert fetch_pull_request(REPO, 42).review == expected


def test_outstanding_review_request_keeps_approval_pending(github: dict) -> None:
    github[PULL]["requested_teams"] = [{"name": "engineering"}]
    github[REVIEWS] = [APPROVED]
    assert fetch_pull_request(REPO, 42).review == "pending"


def test_later_pages_can_reverse_green_results(github: dict) -> None:
    statuses = [{"context": f"job-{i}", "state": "success"} for i in range(100)]
    github[STATUS] = {"total_count": 101, "statuses": statuses}
    github[STATUS.replace("&page=1", "&page=2")] = {
        "total_count": 101, "statuses": [{"context": "last", "state": "failure"}],
    }
    github[REVIEWS] = [APPROVED] * 100
    github[REVIEWS.replace("&page=1", "&page=2")] = [CHANGES]
    pull = fetch_pull_request(REPO, 42)
    assert len(pull.checks) == 101
    assert pull.checks[-1] == ("last", "failed")
    assert pull.review == "changes_requested"


@pytest.mark.parametrize("repo", [
    None, "owner", "host/owner/repo", "a/..", "a/.", "-a/b", "a/b?query", "a@host/b",
    "a/b\n", "a%2fb/c", "a" * 40 + "/repo", "a/" + "b" * 101,
])
def test_invalid_repository_is_rejected_before_io(github: dict, repo: object) -> None:
    assert not valid_repository(repo)
    with pytest.raises(ValueError, match="invalid GitHub"):
        fetch_pull_request(repo, 42)


@pytest.mark.parametrize("number", [True, 0, -1, 1.5, "12", 1_000_000_000])
def test_invalid_pr_number_is_rejected_before_io(github: dict, number: object) -> None:
    with pytest.raises(ValueError, match="invalid GitHub"):
        fetch_pull_request(REPO, number)


@pytest.mark.parametrize(("path", "response"), [
    (PULL, b"bad JSON"),
    (PULL, {"head": {"sha": "../other"}}), (PULL, []),
    (RUNS, {"total_count": 2, "check_runs": []}),
    (RUNS, {"total_count": 1, "check_runs": [
        {"name": "ci", "status": "completed", "conclusion": "unknown"},
    ]}),
    (STATUS, {"total_count": 1, "statuses": [{"context": "x" * 1025, "state": "success"}]}),
    (STATUS, None), (REVIEWS, [{}]), (REVIEWS, {"message": "secret"}),
    (PULL, subprocess.CalledProcessError(1, "gh", stderr=b"secret")),
    (PULL, subprocess.TimeoutExpired("gh", 8)), (PULL, OSError("secret")),
])
def test_bad_response_never_returns_partial_success_or_raw_errors(github: dict, path, response) -> None:
    github[path] = response
    with pytest.raises(PullRequestError, match="GitHub") as caught:
        fetch_pull_request(REPO, 42)
    assert "secret" not in str(caught.value)


def test_rejects_oversized_but_valid_json(github: dict) -> None:
    github[PULL]["body"] = "x" * (4 * 1024 * 1024)
    with pytest.raises(PullRequestError, match="Invalid"):
        fetch_pull_request(REPO, 42)


@pytest.mark.parametrize("fields", [
    {"number": 41}, {"base": {"repo": {"full_name": "org/other"}}}, {"head": {"sha": "../other"}},
])
def test_rejects_mismatched_or_malformed_pr(github: dict, fields: dict) -> None:
    github[PULL].update(fields)
    with pytest.raises(PullRequestError, match="Invalid"):
        fetch_pull_request(REPO, 42)


def test_review_page_limit_cannot_produce_partial_approval(github: dict) -> None:
    for page in range(1, 6):
        github[REVIEWS.replace("&page=1", f"&page={page}")] = [APPROVED] * 100
    with pytest.raises(PullRequestError, match="Invalid"):
        fetch_pull_request(REPO, 42)


def test_timeout_applies_across_all_requests(github: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    times = iter([0, 1, 9])
    monkeypatch.setattr(pull_request.time, "monotonic", lambda: next(times))
    with pytest.raises(PullRequestError, match="unavailable"):
        fetch_pull_request(REPO, 42)


@pytest.mark.parametrize("redirect", [False, True])
def test_without_gh_uses_anonymous_https_without_redirects(
    github: dict, monkeypatch: pytest.MonkeyPatch, redirect: bool,
) -> None:
    def respond(handler, request):
        assert request.get_method() == "GET" and request.host == "api.github.com"
        assert request.get_header("Authorization") is None and 0 < request.timeout <= 8
        headers = {"Location": "https://other.example/path"} if redirect else {}
        data = json.dumps(github[request.selector]).encode()
        response = addinfourl(io.BytesIO(data), headers, request.full_url, 302 if redirect else 200)
        response.msg = "Redirect" if redirect else "OK"
        return response

    monkeypatch.setenv("NO_PROXY", "*")
    monkeypatch.setattr(pull_request.shutil, "which", lambda cmd: None)
    monkeypatch.setattr(HTTPSHandler, "https_open", respond)
    if redirect:
        with pytest.raises(PullRequestError, match="unavailable"):
            fetch_pull_request(REPO, 42)
    else:
        assert fetch_pull_request(REPO, 42) == PullRequest("open", SHA, (), "none", False)
