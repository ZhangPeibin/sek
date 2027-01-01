import json
from pathlib import Path
from shutil import copyfile
from threading import Event

from sek.runtime.observation import scan
from sek.tui import app, render

FIXTURES = Path(__file__).parent / "fixtures/observations"


def test_provider_scoped_rows(tmp_path, monkeypatch):
    monkeypatch.setattr("sek.runtime.liveness.observe", lambda home, sources: {})
    expected = json.loads((FIXTURES / "expected.json").read_text())
    for name, item in expected.items():
        root = tmp_path / ".codex/sessions"
        root.mkdir(parents=True)
        copyfile(FIXTURES / name, root / name)
    result = scan(tmp_path, Event())
    assert not result.partial
    assert len(result.rows) == 1
    for row, item in zip(result.rows, expected.values()):
        assert (row.provider, row.id) == (item["provider"], item["id"])
        assert row.usage == tuple(item[k] for k in ("input", "output", "cache_read", "cache_write"))
        assert row.context == item["context"]
        assert row.compactions == 1
    assert app._map_key(ord("5")) == "area-agents"
    lines = render.view_body_lines({"observations": result}, None, area="agents")
    text = "".join(span.text for line in lines for span in line)
    assert "Cache R 5 W 0" in text and "Compactions 1" in text
    assert "23%" in text and "test-b" in text and "Unknown" in text


def test_empty_and_conflicting_sources(tmp_path):
    assert not scan(tmp_path, Event()).rows
    for project in ("a", "b"):
        root = tmp_path / ".codex/sessions" / project
        root.mkdir(parents=True)
        copyfile(FIXTURES / "rollout-shared.jsonl", root / "rollout-shared.jsonl")
    result = scan(tmp_path, Event())
    assert result.partial and not result.rows
    assert "Agents" in render.plain_text([render.area_tabs_line("agents", 24)])


def test_incremental_replacement_truncation_and_removal(tmp_path, monkeypatch):
    from sek.runtime import observation

    root = tmp_path / ".codex/sessions"
    root.mkdir(parents=True)
    path = root / "rollout-shared.jsonl"
    lines = (FIXTURES / path.name).read_bytes().splitlines(keepends=True)
    path.write_bytes(b"".join(lines[:3]))
    index = observation.SessionIndex(tmp_path)
    calls = []
    original = observation.parse

    def count(source, provider, stop, **kwargs):
        calls.append(source)
        return original(source, provider, stop, **kwargs)

    monkeypatch.setattr(observation, "parse", count)
    first = index.refresh(Event())
    assert first.rows[0].usage[:2] == (10, 4)
    assert index.refresh(Event()) == first
    assert calls == [path]
    with path.open("ab") as out:
        out.writelines(lines[3:])
    assert index.refresh(Event()).rows[0].context == 23
    path.write_bytes(b"".join(lines[:3]))
    assert index.refresh(Event()) == first
    other = tmp_path / "replacement"
    other.write_bytes(path.read_bytes().replace(b'test-a', b'test-z'))
    other.replace(path)
    assert index.refresh(Event()).rows[0].model == "test-z"
    path.unlink()
    assert index.refresh(Event()).rows == ()


def test_incomplete_scan_preserves_last_observation(tmp_path, monkeypatch):
    from sek.runtime import observation

    root = tmp_path / ".codex/sessions"
    root.mkdir(parents=True)
    path = root / "rollout-shared.jsonl"
    copyfile(FIXTURES / path.name, path)
    index = observation.SessionIndex(tmp_path)
    first = index.refresh(Event())
    assert first.rows[0].context == 23
    original = observation.os.walk

    def incomplete(folder, onerror):
        if folder == root:
            onerror(PermissionError())
            return
        yield from original(folder, onerror=onerror)

    with monkeypatch.context() as patch:
        patch.setattr(observation.os, "walk", incomplete)
        result = index.refresh(Event())
        assert result.partial and result.rows[0].stale
        text = render.plain_text(render.view_body_lines(
            {"observations": result}, None, area="agents"
        ))
        assert "Stale" in text
    stop = Event()
    stop.set()
    assert index.refresh(stop).partial
    assert index.refresh(Event()) == first


def test_append_parses_suffix_and_detects_prefix_rewrite(tmp_path, monkeypatch):
    from sek.runtime import observation

    root = tmp_path / ".codex/sessions"
    root.mkdir(parents=True)
    path = root / "rollout-shared.jsonl"
    original = (FIXTURES / path.name).read_bytes()
    path.write_bytes(original)
    index = observation.SessionIndex(tmp_path)
    monkeypatch.setattr(observation.liveness, "observe", lambda *args: {})
    index.refresh(Event())
    calls = []
    loads = json.loads

    def count(line):
        calls.append(line)
        return loads(line)

    extra = b'{"type":"compacted"}\n'
    with path.open("ab") as stream:
        stream.write(extra)
    with monkeypatch.context() as patch:
        patch.setattr(json, "loads", count)
        assert index.refresh(Event()).rows[0].compactions == 2
    assert calls == [extra]
    path.write_bytes(original.replace(b"test-b", b"test-z") + extra * 2)
    row = index.refresh(Event()).rows[0]
    assert row.model == "test-z" and row.compactions == 3
    assert observation.scan(tmp_path, Event()).rows == (row,)
