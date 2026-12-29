"""Passive observations only. A display state never authorizes an operation."""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path


def _read(*args: str) -> bytes:
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env={**os.environ, "LC_ALL": "C"}, timeout=3, check=True)
    if result.stderr:
        raise ValueError("incomplete process scan")
    return result.stdout


def _processes():
    output = _read("/bin/ps", "-ww", "-U", str(os.getuid()), "-o", "pid=,stat=,lstart=,comm=")
    processes = {}
    for line in output.splitlines():
        pid, status, day, month, date, clock, year, command = line.split(None, 7)
        start = b" ".join((day, month, date, clock, year)).decode("ascii")
        timestamp = int(datetime.strptime(start, "%a %b %d %H:%M:%S %Y").timestamp())
        if not status.startswith(b"Z"):
            processes[int(pid)] = (timestamp, os.path.basename(command))
    if os.getpid() not in processes:
        raise ValueError("missing current process")
    return processes


def _codex(processes):
    pids = {pid for pid, (_, name) in processes.items() if name == b"codex"}
    if not pids:
        return {}
    holders = _holders(pids)
    after = _processes()
    if any(processes[p] != after.get(p) for p in pids):
        raise ValueError("process identity changed")
    return holders


def _holders(pids):
    raw = _read("/usr/sbin/lsof", "-nP", "-p", ",".join(map(str, sorted(pids))), "-F0pn")
    seen = set()
    holders = {}
    pid = None
    for token in raw.split(b"\0"):
        token = token.lstrip(b"\n")
        if token.startswith(b"p"):
            pid = int(token[1:])
            seen.add(pid)
        elif token.startswith(b"n/") and token.endswith(b".jsonl"):
            holders.setdefault(Path(os.fsdecode(token[1:])), set()).add(pid)
    if seen != pids:
        raise ValueError("incomplete holder scan")
    return holders


_ERRORS = (OSError, subprocess.SubprocessError, ValueError, OverflowError, RecursionError)


def observe(home, sources):
    if not sources:
        return {}
    try:
        processes = _processes()
    except _ERRORS:
        return {}
    try:
        codex = _codex(processes) if any(r.provider == "codex" for r in sources.values()) else {}
    except _ERRORS:
        codex = None
    result = {}
    for path, row in sources.items():
        if codex is not None:
            holders = codex.get(path, set())
            if not holders:
                result[path] = ("Exited", None)
            elif len(holders) == 1 and type(row.open_turn) is bool:
                result[path] = ("Busy" if row.open_turn else "Idle", processes[next(iter(holders))][0])
    return result
