"""Read-only observation of local provider transcripts."""
from __future__ import annotations

import hashlib
import json
from copy import copy
import os
import stat
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from threading import Event

from . import index, liveness
from .usage import Totals


@dataclass(frozen=True)
class Observation:
    provider: str
    id: str
    project: str
    model: str | None
    usage: tuple[int, int, int, int]
    context: int | None
    window: int | None
    compactions: int
    open_turn: bool | None = None
    stale: bool = False
    state: str = "Unknown"
    lifetime_usd: float | None = None
    run_usage: tuple[int, int, int, int] | None = None
    run_usd: float | None = None


@dataclass(frozen=True)
class Snapshot:
    rows: tuple[Observation, ...]
    partial: bool


def _counts(obj, *keys):
    if not isinstance(obj, dict) or "input_tokens" not in obj:
        return None
    values = tuple(obj.get(key, 0) for key in keys)
    if all(type(v) is int and 0 <= v < 2**64 for v in values):
        return values
    return None


@dataclass
class _Checkpoint:
    offset: int
    digest: bytes
    row: Observation
    totals: Totals


def _prefix(stream, checkpoint, digest, stop):
    remaining = checkpoint.offset
    while remaining and not stop.is_set():
        block = stream.read(min(remaining, 1024 * 1024))
        if not block:
            return False
        digest.update(block)
        remaining -= len(block)
    return not remaining and digest.digest() == checkpoint.digest


def parse(path: Path, provider: str, stop: Event, *, since=None, checkpoints=None) -> Observation | None:
    totals = Totals(since)
    native = None
    cwd = model = context = window = total = None
    open_turn = None
    compactions = 0
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        key = (path, since)
        previous = checkpoints.get(key) if checkpoints is not None else None
        if previous and _prefix(stream, previous, digest, stop):
            old = previous.row
            native, cwd, model = old.id, old.project, old.model
            context, window, total = old.context, old.window, old.usage
            open_turn, compactions = old.open_turn, old.compactions
            totals = copy(previous.totals)
        elif previous:
            stream.seek(0)
            digest = hashlib.sha256()
        complete = True
        for line in stream:
            if checkpoints is not None:
                digest.update(line)
                complete = line.endswith(b"\n")
            if stop.is_set():
                return None
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if not isinstance(row, dict):
                continue
            kind = row.get("type")
            payload = row.get("payload")
            if kind == "compacted":
                compactions += 1
            if not isinstance(payload, dict):
                continue
            if kind == "session_meta":
                if native is not None and native != payload.get("id"):
                    return None
                native = payload.get("id")
                cwd = payload.get("cwd")
            elif kind == "turn_context":
                model = payload.get("model", model)
            elif kind == "event_msg":
                if payload.get("type") == "task_started":
                    open_turn = True
                elif payload.get("type") in ("task_complete", "turn_aborted"):
                    open_turn = False
                if payload.get("type") == "context_compacted":
                    compactions += 1
                info = payload.get("info")
                if payload.get("type") != "token_count" or not isinstance(info, dict):
                    continue
                usage = _counts(info.get("total_token_usage"), "input_tokens",
                                "output_tokens", "cached_input_tokens")
                if usage and usage[0] >= usage[2]:
                    totals.add(usage, row.get("timestamp"), model)
                    total = (usage[0] - usage[2], usage[1], usage[2], 0)
                last = _counts(info.get("last_token_usage"), "input_tokens", "output_tokens")
                context = sum(last) if last else None
                size = info.get("model_context_window")
                window = size if type(size) is int and 0 < size < 2**64 else None
        offset = stream.tell()
    if not isinstance(native, str) or not native or total is None:
        return None
    result = Observation(provider, native, Path(cwd).name if isinstance(cwd, str) else "",
                       model if isinstance(model, str) else None, total, context, window, compactions, open_turn,
                       lifetime_usd=totals.usd if since is None and totals.tokens == total else None,
                       run_usage=totals.tokens if since is not None and totals.valid else None,
                       run_usd=totals.usd if since is not None and totals.valid else None)
    if checkpoints is not None:
        if complete:
            checkpoints[key] = _Checkpoint(offset, digest.digest(), result, totals)
        else:
            checkpoints.pop(key, None)
    return result


@dataclass(frozen=True)
class _Entry:
    signature: tuple[int, ...]
    row: Observation | None


def _signature(info: os.stat_result) -> tuple[int, ...]:
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


class SessionIndex:
    """A single collector owns the working set and publishes disposable snapshots."""

    def __init__(self, home: Path):
        self.home = home
        self.loaded = False
        self._checkpoints = {}
        self._runs = {}
        self.roots = {
            "codex": home / ".codex/sessions",
        }
        self._entries: dict[Path, _Entry] = {}

    def refresh(self, stop: Event) -> Snapshot:
        if not self.loaded:
            self.loaded = True
            for path, record in index.load(self.home).items():
                try:
                    signature, data = record
                    if not isinstance(data, dict) or not isinstance(signature, list):
                        continue
                    provider = data["provider"]
                    if not path.is_relative_to(self.roots[provider]) or ".." in path.parts:
                        continue
                    if not all(isinstance(data[k], str) for k in ("id", "project")):
                        continue
                    if data["model"] is not None and not isinstance(data["model"], str):
                        continue
                    usage = tuple(data["usage"])
                    if len(usage) != 4 or not all(type(n) is int and n >= 0 for n in usage):
                        continue
                    if any(n is not None and (type(n) is not int or n < 0)
                           for n in (data["context"], data["window"], data["compactions"])):
                        continue
                    if "lifetime_usd" not in data:
                        continue
                    if data["lifetime_usd"] is not None and type(data["lifetime_usd"]) not in (int, float):
                        continue
                    data.update(usage=usage, state="Unknown", stale=False, run_usage=None, run_usd=None)
                    self._entries[path] = _Entry(tuple(signature), Observation(**data))
                except (TypeError, ValueError, KeyError):
                    continue
        entries = {}
        stale = set()
        partial = False

        for provider, root in self.roots.items():
            complete = True

            def failed(error: OSError) -> None:
                nonlocal complete
                if not (isinstance(error, FileNotFoundError) and error.filename == str(root)):
                    complete = False

            for folder, dirs, files in os.walk(root, onerror=failed):
                if stop.is_set():
                    return Snapshot((), True)
                dirs[:] = [name for name in dirs if name != "subagents"]
                for name in files:
                    if stop.is_set():
                        return Snapshot((), True)
                    if not name.endswith(".jsonl"):
                        continue
                    if provider == "codex" and not name.startswith("rollout-"):
                        continue
                    path = Path(folder) / name
                    try:
                        info = path.lstat()
                        if not stat.S_ISREG(info.st_mode):
                            continue
                        signature = _signature(info)
                        old = self._entries.get(path)
                        if old and old.signature == signature:
                            entries[path] = old
                            continue
                        row = parse(path, provider, stop, checkpoints=self._checkpoints)
                        if _signature(path.lstat()) != signature:
                            complete = False
                            continue
                        entries[path] = _Entry(signature, row)
                    except OSError:
                        complete = False

            if not complete:
                partial = True
                for path, old in self._entries.items():
                    if path.is_relative_to(root) and path not in entries:
                        entries[path] = old
                        stale.add(path)

        if stop.is_set():
            return Snapshot((), True)
        if entries != self._entries:
            index.publish(self.home, (
                (os.fsencode(path), json.dumps([entry.signature, asdict(entry.row)]))
                for path, entry in entries.items() if entry.row is not None
            ))
        self._entries = entries
        states = liveness.observe(self.home, {
            path: entry.row for path, entry in entries.items()
            if path not in stale and entry.row is not None
        })
        runs = {}
        rows = {}
        for path, entry in entries.items():
            row = entry.row
            if row is None:
                continue
            key = (row.provider, row.id)
            if key in rows:
                partial = True
                rows[key] = None
            else:
                state, started = states.get(path, ("Unknown", None))
                current = None
                if started is not None and not stop.is_set():
                    identity = (path, entry.signature, started)
                    current = self._runs.get(identity)
                    if current is None:
                        try:
                            current = parse(path, row.provider, stop, since=started, checkpoints=self._checkpoints)
                            if _signature(path.lstat()) != entry.signature:
                                current = None
                                partial = True
                        except OSError:
                            partial = True
                            current = None
                    if current:
                        runs[identity] = current
                rows[key] = replace(row, stale=path in stale, state=state,
                                    run_usage=current.run_usage if current else None,
                                    run_usd=current.run_usd if current else None)
        keep = {(path, None) for path in entries}
        keep.update((path, start) for path, _, start in runs)
        self._checkpoints = {k: v for k, v in self._checkpoints.items() if k in keep}
        self._runs = runs
        return Snapshot(tuple(rows[k] for k in sorted(rows) if rows[k]), partial)


def scan(home: Path, stop: Event) -> Snapshot:
    return SessionIndex(home).refresh(stop)
