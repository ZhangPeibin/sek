"""Read one GitHub pull request and the checks on its head commit."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass
from http.client import HTTPException
from urllib.request import HTTPRedirectHandler, Request, build_opener

_SECURITY_HEADING = "## Security-sensitive change — human review required"
_MAX_BYTES = 4 * 1024 * 1024
_PAGE_SIZE = 100
_MAX_PAGES = 5
_TIMEOUT = 8


class PullRequestError(Exception):
    """The pull request could not be read in full."""


@dataclass(frozen=True)
class PullRequest:
    state: str
    sha: str
    checks: tuple[tuple[str, str], ...]
    review: str
    security_required: bool


def valid_repository(repository: object) -> bool:
    return isinstance(repository, str) and re.fullmatch(
        r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?/(?!\.{1,2}\Z)[A-Za-z0-9_.-]{1,100}",
        repository,
    ) is not None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _GitHub:
    def __init__(self, repository: str) -> None:
        self.base = f"/repos/{repository}"
        self.gh = shutil.which("gh")
        self.deadline = time.monotonic() + _TIMEOUT

    def get(self, path: str) -> object:
        timeout = self.deadline - time.monotonic()
        if timeout <= 0:
            raise TimeoutError
        endpoint = self.base + path
        if self.gh:
            # Keep both subprocess output streams out of the terminal. Spool
            # stdout so an oversized response cannot exhaust process memory.
            with tempfile.TemporaryFile() as output:
                subprocess.run(
                    [self.gh, "api", "--hostname", "github.com", "--method", "GET", endpoint],
                    stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.DEVNULL,
                    env={**os.environ, "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1"},
                    check=True, timeout=timeout,
                )
                output.seek(0)
                raw = output.read(_MAX_BYTES + 1)
        else:
            request = Request("https://api.github.com" + endpoint, headers={"User-Agent": "sek"})
            with build_opener(_NoRedirect).open(request, timeout=timeout) as response:
                raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ValueError("oversized GitHub response")
        return json.loads(raw.decode("utf-8"))

    def entries(self, path: str, field: str = "") -> Iterator[dict]:
        total = None
        for page in range(1, _MAX_PAGES + 1):
            query = f"?per_page={_PAGE_SIZE}&page={page}"
            if field == "check_runs":
                query += "&filter=latest"
            result = self.get(path + query)
            if field:
                if not isinstance(result, dict):
                    raise ValueError("invalid GitHub page")
                count = result["total_count"]
                if type(count) is not int or not 0 <= count <= _PAGE_SIZE * _MAX_PAGES:
                    raise ValueError("invalid GitHub result count")
                if total is not None and total != count:
                    raise ValueError("GitHub result count changed")
                total = count
                result = result[field]
            if not isinstance(result, list) or len(result) > _PAGE_SIZE:
                raise ValueError("invalid GitHub page")
            for item in result:
                if not isinstance(item, dict):
                    raise ValueError("invalid GitHub item")
                yield item
            if total is not None:
                received = (page - 1) * _PAGE_SIZE + len(result)
                if received == total:
                    return
                if received > total or len(result) < _PAGE_SIZE:
                    raise ValueError("inconsistent GitHub page")
            elif len(result) < _PAGE_SIZE:
                return
        # Never report success on a partial set of checks or reviews.
        raise ValueError("too many GitHub pages")


def _name(value: object) -> str:
    if not isinstance(value, str) or len(value) > 1024:
        raise ValueError("invalid GitHub check name")
    name = "".join(c if c.isprintable() else " " for c in value).strip()
    if not name:
        raise ValueError("invalid GitHub check name")
    return name


def _checks(api: _GitHub, sha: str) -> Iterator[tuple[str, str]]:
    conclusions = {
        "success": "passed", "skipped": "skipped", "neutral": "skipped",
        "failure": "failed", "cancelled": "failed", "timed_out": "failed",
        "action_required": "failed", "stale": "failed", "startup_failure": "failed",
    }
    for run in api.entries(f"/commits/{sha}/check-runs", "check_runs"):
        status, conclusion = run["status"], run["conclusion"]
        if status == "completed":
            state = conclusions[conclusion]
        elif status in ("queued", "in_progress", "requested", "waiting", "pending") and conclusion is None:
            state = "pending"
        else:
            raise ValueError("invalid GitHub check status")
        yield _name(run["name"]), state

    # The combined status endpoint returns only the latest state per context.
    states = {"success": "passed", "failure": "failed", "error": "failed", "pending": "pending"}
    for entry in api.entries(f"/commits/{sha}/status", "statuses"):
        yield _name(entry["context"]), states[entry["state"]]


def _review(reviews: Iterator[dict], sha: str, requested: bool) -> str:
    # GitHub returns reviews chronologically. Comments do not revoke a vote.
    decisions = {}
    for review in reviews:
        state = review["state"]
        if state == "COMMENTED":
            continue
        if state == "PENDING":
            requested = True
            continue
        login = review["user"]["login"]
        if not isinstance(login, str) or not login.strip() or len(login) > 100:
            raise ValueError("invalid GitHub reviewer")
        if state == "APPROVED" and review["commit_id"] != sha:
            state = "PENDING"
        if state not in ("APPROVED", "PENDING", "CHANGES_REQUESTED", "DISMISSED"):
            raise ValueError("invalid GitHub review")
        decisions[login.casefold()] = state
    if "CHANGES_REQUESTED" in decisions.values():
        return "changes_requested"
    if requested or "PENDING" in decisions.values():
        return "pending"
    if "APPROVED" in decisions.values():
        return "approved"
    return "none"


def fetch_pull_request(repository: str, number: int) -> PullRequest:
    """Fetch a snapshot without opening a browser or prompting for credentials."""
    if not valid_repository(repository) or type(number) is not int or not 1 <= number <= 999_999_999:
        raise ValueError("invalid GitHub repository or pull request number")
    try:
        api = _GitHub(repository)
        path = f"/pulls/{number}"
        pull = api.get(path)
        if not isinstance(pull, dict):
            raise ValueError("invalid GitHub pull request")
        base = pull["base"]["repo"]["full_name"]
        if (not valid_repository(base) or base.casefold() != repository.casefold()
                or type(pull["number"]) is not int or pull["number"] != number):
            raise ValueError("unexpected GitHub pull request")
        sha = pull["head"]["sha"]
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError("invalid GitHub head commit")
        state, merged, draft = pull["state"], pull["merged"], pull["draft"]
        if state not in ("open", "closed") or type(merged) is not bool or type(draft) is not bool:
            raise ValueError("invalid GitHub pull request state")
        if merged and state != "closed":
            raise ValueError("inconsistent GitHub pull request state")
        if merged:
            state = "merged"
        elif state == "open" and draft:
            state = "draft"
        body = pull["body"]
        if body is not None and not isinstance(body, str):
            raise ValueError("invalid GitHub pull request body")
        reviewers, teams = pull["requested_reviewers"], pull["requested_teams"]
        if not isinstance(reviewers, list) or not isinstance(teams, list):
            raise ValueError("invalid GitHub review requests")
        return PullRequest(
            state=state,
            sha=sha,
            checks=tuple(_checks(api, sha)),
            review=_review(api.entries(path + "/reviews"), sha, bool(reviewers or teams)),
            security_required=any(line.strip() == _SECURITY_HEADING for line in (body or "").splitlines()),
        )
    except (OSError, HTTPException, subprocess.SubprocessError) as exc:
        raise PullRequestError("GitHub pull request unavailable") from exc
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        raise PullRequestError("Invalid GitHub pull request response") from exc
