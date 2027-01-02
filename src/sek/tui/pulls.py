"""Resolve one workspace's GitHub reference and refresh it outside curses."""

from __future__ import annotations

import logging
import os
import re
import subprocess
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from queue import SimpleQueue
from threading import Thread

from ..pull_request import PullRequest, PullRequestError, fetch_pull_request, valid_repository

LOGGER = logging.getLogger(__name__)
REFRESH_INTERVAL = timedelta(minutes=5)
_REFERENCE = re.compile(r"(?<![a-zA-Z0-9_/])PR[ \t]+#([1-9][0-9]{0,8})(?![a-zA-Z0-9_])")


@dataclass(frozen=True)
class PullView:
    number: int | None
    message: str = ""
    repository: str = ""
    pull: PullRequest | None = None
    requested_at: datetime | None = None


@dataclass(frozen=True)
class _ConfigStamp:
    path: Path
    inode: int
    modified: int
    changed: int

    @classmethod
    def read(cls, path: Path) -> _ConfigStamp | None:
        try:
            info = path.stat()
        except OSError:
            return None
        return cls(path, info.st_ino, info.st_mtime_ns, info.st_ctime_ns)


def _config_stamp(project: Path) -> _ConfigStamp | None:
    # Git resolves the shared config for both ordinary and linked worktrees.
    result = subprocess.run(
        ["git", "rev-parse", "--git-path", "config"],
        cwd=project, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, timeout=2, check=False,
    )
    if result.returncode:
        return None
    return _ConfigStamp.read(project / os.fsdecode(result.stdout).removesuffix("\n"))


def _repository(project: Path) -> str | None:
    result = subprocess.run(
        ["git", "config", "--local", "--get-all", "remote.origin.url"],
        cwd=project, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, timeout=2, check=False,
    )
    if result.returncode:
        return None
    remote = result.stdout.decode("ascii").rstrip("\n")
    for prefix in ("git@github.com:", "https://github.com/", "ssh://git@github.com/"):
        if remote.startswith(prefix):
            repo = remote[len(prefix):].removesuffix("/").removesuffix(".git")
            return repo if valid_repository(repo) else None
    return None


def _load(project: Path, number: int, results: SimpleQueue[tuple[PullView, _ConfigStamp | None]]) -> None:
    stamp = None
    try:
        # Capture the version before reading origin so a change during fetch invalidates the result.
        stamp = _config_stamp(project)
        repo = _repository(project) if stamp else None
        if not repo:
            view = PullView(number, "需要 GitHub 仓库 origin")
        else:
            view = PullView(number, repository=repo, pull=fetch_pull_request(repo, number))
    except (OSError, subprocess.SubprocessError, UnicodeError, PullRequestError):
        view = PullView(number, "GitHub 暂不可用 · r 重试")
    except Exception as exc:
        # Keep the dashboard usable without exposing remote output or credentials.
        LOGGER.error("Pull request refresh failed (%s)", type(exc).__name__)
        view = PullView(number, "读取失败 · r 重试")
    results.put((view, stamp))


class PullMonitor:
    """Keep at most one request in flight, even while switching workspaces."""

    def __init__(self, project: Path) -> None:
        self.project = project
        self.offline = os.environ.get("SEK_GITHUB_OFFLINE") == "1"
        self.results: SimpleQueue[tuple[PullView, _ConfigStamp | None]] = SimpleQueue()
        self.config: _ConfigStamp | None = None
        self.cache: dict[int, PullView] = {}
        self.pending: tuple[int, datetime | None] | None = None

    def view(self, item: dict, override: int | None, now: datetime, *, refresh: bool) -> PullView | None:
        number = override
        if number is None:
            evidence = item.get("implementation") or {}
            numbers = {int(n) for key in ("integration_next", "integration_checks")
                       for n in _REFERENCE.findall(evidence.get(key, ""))}
            if not numbers:
                return None
            if len(numbers) > 1:
                return PullView(None, "多个 PR · 输入 :pr 编号 选择")
            number = numbers.pop()
        if self.offline:
            return PullView(number, "离线模式")
        if refresh and self.pending and self.pending[0] == number:
            # Coalesce repeated refreshes without ever showing the superseded result.
            self.pending = number, None
        if self.pending and not self.results.empty():
            requested, started = self.pending
            result, stamp = self.results.get_nowait()
            if stamp != self.config:
                self.cache.clear()
                self.config = stamp
            # A new origin can have an unrelated PR with the same number.
            self.cache = {key: value for key, value in self.cache.items()
                          if value.repository == result.repository and value.requested_at
                          and now < value.requested_at + REFRESH_INTERVAL}
            # Time spent away from the dashboard counts towards the refresh interval.
            if started is not None:
                self.cache[requested] = replace(result, requested_at=started)
            self.pending = None
        if self.config and _ConfigStamp.read(self.config.path) != self.config:
            self.cache.clear()
            self.config = None
        if number in self.cache:
            cached = self.cache[number]
            if not refresh and cached.requested_at and now < cached.requested_at + REFRESH_INTERVAL:
                return cached
            del self.cache[number]
        if self.pending is None:
            self.pending = number, now
            # A DNS lookup may outlive the socket timeout. Never hold up terminal exit.
            Thread(target=_load, args=(self.project, number, self.results), daemon=True).start()
        return PullView(number, "正在读取 GitHub…")
