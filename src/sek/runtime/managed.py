"""Explicit Codex launches and read-only evidence checks for one run."""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..errors import SekError
from . import liveness
from .index import private_root


def record_path(home: Path, run: str) -> Path:
    if not re.fullmatch("[0-9a-f]{32}", run):
        raise SekError(1, "Invalid run ID.")
    return private_root(home) / f"run-{run}.json"


def _publish(path, record, *, create=False):
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(record, stream)
            stream.flush()
            os.fsync(stream.fileno())
        if create:
            os.link(name, path)
        else:
            os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def _tmux(run, *args):
    executable = shutil.which("tmux")
    if not executable:
        raise SekError(1, "Managed sessions require tmux.")
    env = os.environ.copy()
    env.pop("TMUX", None)
    result = subprocess.run(
        [executable, "-f", "/dev/null", "-L", "sek-" + run, *args],
        stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=5, env=env,
    )
    return int(result.stdout.strip())


class LaunchUncertain(SekError):
    """tmux may have created a process, so do not retry automatically."""


def start(home: Path, project: Path, *, assignment=None, resume=None, artifact=None) -> str:
    binary = shutil.which("codex")
    if not binary or not shutil.which("tmux"):
        raise SekError(1, "Install Codex CLI and tmux before starting a session.")
    project = project.resolve(strict=True)
    if not project.is_dir():
        raise SekError(1, "Select a project directory.")
    run = secrets.token_hex(16)
    path = record_path(home, run)
    record = {"run": run, "project": str(project), "phase": "starting"}
    if assignment:
        record["assignment"] = assignment
    args = []
    if resume:
        if not re.fullmatch("[a-zA-Z0-9_][a-zA-Z0-9_-]{0,127}", resume):
            raise SekError(1, "Invalid Codex session ID.")
        args = ["resume", resume]
        record["resume"] = resume
    elif artifact:
        args = ["--add-dir", str(artifact.parent),
                f"Read the Handoff Artifact at {artifact} and continue the work in this new Codex CLI Session."]
        record["handoff"] = artifact.parent.name.removeprefix("task-")
    _publish(path, record, create=True)
    try:
        # Multiple argv elements force direct exec, even when paths contain shell syntax.
        pid = _tmux(run, "new-session", "-d", "-P", "-F", "#{pane_pid}",
                    "-s", "codex", "-c", str(project), "--", "/usr/bin/env",
                    str(Path(binary).absolute()), *args)
        current = liveness._processes().get(pid)
        if not current:
            raise ValueError("launch process disappeared")
        record.update(phase="launched", pid=pid, started=current[0])
        _publish(path, record)
    except (OSError, ValueError, subprocess.SubprocessError, OverflowError) as exc:
        raise LaunchUncertain(1, f"Unconfirmed launch {run}. Review before retrying.") from exc
    return run


def native_id(path: Path, project: Path) -> str | None:
    found = None
    with path.open("rb") as stream:
        for line in stream:
            row = json.loads(line)
            if not isinstance(row, dict):
                return None
            if row.get("type") != "session_meta":
                continue
            payload = row.get("payload")
            if not isinstance(payload, dict):
                return None
            native, cwd = payload.get("id"), payload.get("cwd")
            if not isinstance(native, str) or not native or found not in (None, native):
                return None
            if not isinstance(cwd, str) or not Path(cwd).is_absolute():
                return None
            if Path(cwd).resolve(strict=True) != project:
                return None
            found = native
    return found


def _descendants(pid):
    parents = {}
    for line in liveness._read("/bin/ps", "-U", str(os.getuid()), "-o", "pid=,ppid=").splitlines():
        child, parent = map(int, line.split())
        parents[child] = parent
    tree = {pid}
    while True:
        children = {p for p, parent in parents.items() if parent in tree}
        if children <= tree:
            return tree
        tree.update(children)


def _binding(home, project, pid, before):
    tree = _descendants(pid)
    candidates = {p for p in tree if p in before and before[p][1] == b"codex"}
    if len(candidates) != 1:
        return None
    child = next(iter(candidates))
    holders = liveness._codex(before)
    paths = [p for p, owners in holders.items() if child in owners
             and p.name.startswith("rollout-")]
    if len(paths) != 1 or holders[paths[0]] != {child}:
        return None
    path = paths[0]
    root = (home / ".codex/sessions").resolve(strict=True)
    if not path.resolve(strict=True).is_relative_to(root) or path.is_symlink():
        return None
    native = native_id(path, project)
    if not native or child not in _descendants(pid):
        return None
    after = liveness._processes()
    if any(before[p] != after.get(p) for p in (pid, child)):
        return None
    if liveness._codex(after).get(path) != {child}:
        return None
    return native


def status(home: Path, run: str) -> dict:
    path = record_path(home, run)
    result = {"run": run, "state": "review"}
    try:
        info = path.lstat()
        if path.is_symlink() or not path.is_file() or info.st_uid != os.getuid() or info.st_mode & 0o077:
            return result
        record = json.loads(path.read_bytes())
        if not isinstance(record, dict) or record.get("run") != run or record.get("phase") != "launched":
            return result
        pid = record["pid"]
        if type(pid) is not int or pid <= 0 or type(record["started"]) is not int:
            return result
        if _tmux(run, "display-message", "-p", "-t", "codex:0.0", "#{pane_pid}") != pid:
            return result
        before = liveness._processes()
        if pid not in before or before[pid][0] != record["started"]:
            return result
        native = _binding(home, Path(record["project"]), pid, before)
        if not native or record.get("resume", native) != native:
            return {**result, "state": "unlinked"}
        return {**result, "state": "linked", "session_id": native}
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError,
            subprocess.SubprocessError, SekError):
        return result


def associations(home, project, rows, stop):
    """Only independently verified runs with a visible, unique live row qualify."""
    active = {r.id: r for r in rows if not r.stale and r.state in ("Busy", "Idle")}
    if not active:
        return ()
    linked = {}
    for path in private_root(home).glob("run-*.json"):
        if stop.is_set():
            return ()
        try:
            if path.is_symlink() or not path.is_file():
                continue
            record = json.loads(path.read_bytes())
            if not isinstance(record, dict) or record.get("project") != str(project.resolve()):
                continue
            assignment = record.get("assignment")
            if not isinstance(assignment, dict):
                continue
            if not all(isinstance(assignment.get(k), str) for k in ("workspace", "role")):
                continue
            run = path.stem[4:]
            identity = status(home, run)
            native = identity.get("session_id")
            if identity["state"] != "linked" or native not in active:
                continue
            linked[native] = None if native in linked else {
                "run": run, "session": native, "state": active[native].state,
                "workspace": assignment["workspace"], "role": assignment["role"],
                "ticket": str(assignment.get("ticket") or ""),
            }
        except (OSError, ValueError, RecursionError, SekError):
            continue
    return tuple(link for link in linked.values() if link)


def request_exit(home: Path, run: str, session: str) -> dict:
    """Request graceful termination only for the explicitly identified idle run."""
    import signal
    from threading import Event
    from .observation import parse

    try:
        identity = status(home, run)
        if identity.get("session_id") != session or identity.get("state") != "linked":
            raise SekError(1, "Run does not have the requested verified session.")
        record = json.loads(record_path(home, run).read_bytes())
        before = liveness._processes()
        parent = record["pid"]
        if before[parent][0] != record["started"]:
            raise SekError(1, "Launch identity changed.")
        tree = _descendants(parent)
        codex = [p for p in tree if p in before and before[p][1] == b"codex"]
        if len(codex) != 1:
            raise SekError(1, "Expected one live Codex process.")
        child = codex[0]
        held = liveness._codex(before)
        paths = [p for p, owners in held.items() if owners == {child}
                 and p.name.startswith("rollout-")]
        if len(paths) != 1:
            raise SekError(1, "Ambiguous Codex rollout.")
        path = paths[0]
        stamp = path.stat()
        row = parse(path, "codex", Event())
        if row is None or row.id != session or row.open_turn is not False:
            raise SekError(1, "Codex is busy or its idle state cannot be established.")
        if status(home, run) != identity:
            raise SekError(1, "Run changed before exit.")
        after = liveness._processes()
        current = path.stat()
        if (any(after.get(pid) != before[pid] for pid in (child, parent))
                or (current.st_ino, current.st_ctime_ns) != (stamp.st_ino, stamp.st_ctime_ns)):
            raise SekError(1, "Process or transcript changed before exit.")
        os.kill(child, signal.SIGTERM)
        return {"run": run, "state": "exit-requested", "session_id": session}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError,
            RecursionError, OverflowError) as exc:
        raise SekError(1, "Cannot verify or request exit for this run.") from exc
