from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import fs
from .errors import SekError

LABELS = {
    "spec": ("sek:spec", "SEK feature spec"),
    "ticket": ("sek:ticket", "SEK development ticket"),
}
TITLE_RE = {
    "spec": re.compile(r"^# Feature Spec (F\d{3}):\s*(.+)$"),
    "ticket": re.compile(r"^# (T\d{3})\s+[—–-]\s+(.+)$"),
}
ID_RE = {
    "spec": re.compile(r"\b(F\d{3})\b"),
    "ticket": re.compile(r"\b(T\d{3})\b"),
}
# Keep this grammar aligned with plan-it/scripts/planning_common.py. The CLI
# can publish a workspace without the skill being installed.
AC_SECTION = re.compile(r"^##[ \t]+Acceptance Criteria[ \t]*$(.*?)(?=^##\s+|\Z)", re.M | re.S)
AC_DEFINITION = re.compile(r"[-*]\s+(\*\*|`|)(AC-\d+)\1\s*[:：]\s*(\S.*)")
AC_CHECKBOX = re.compile(r"[-*]\s+\[[ xX]\]\s+(AC-\d+)")


@dataclass
class Artifact:
    kind: str
    key: str
    artifact_id: str
    path: Path
    content: str
    title: str


@dataclass(frozen=True)
class Result:
    repo: str
    created: list[str]
    updated: list[str]
    unchanged: list[str]
    closed: list[str]


def _gh(project: Path, args: list[str], *, input_text: str | None = None) -> str:
    if shutil.which("gh") is None:
        raise SekError(1, "gh is not installed. Install the GitHub CLI and run `gh auth login`.")
    try:
        proc = subprocess.run(
            ["gh", *args],
            cwd=project,
            input=input_text,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise SekError(1, "gh is not installed. Install the GitHub CLI and run `gh auth login`.") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip().splitlines()
        message = detail[-1] if detail else f"exit {proc.returncode}"
        raise SekError(1, f"gh {' '.join(args[:2])} failed: {message}")
    return proc.stdout.strip()


def _current_repo(project: Path) -> str:
    return _gh(project, ["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"])


def _load_state(path: Path) -> dict:
    if not path.exists():
        return {"repo": "", "issues": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SekError(3, f"invalid publish state {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("issues", {}), dict):
        raise SekError(3, f"invalid publish state {path}")
    return {"repo": data.get("repo", ""), "issues": data.get("issues", {})}


def _save_state(path: Path, repo: str, issues: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fs.atomic_write(
        path,
        json.dumps({"repo": repo, "issues": issues}, indent=2, sort_keys=True) + "\n",
    )


def _select_workspace(project: Path, name: str | None) -> Path:
    base = project / ".sek" / "planning"
    if not base.is_dir():
        raise SekError(1, "no .sek/planning directory. Run the plan-it workflow first.")
    if name:
        workspace = base / name
        if not workspace.is_dir():
            raise SekError(1, f"workspace not found: {workspace}")
        return workspace
    candidates = sorted(
        path
        for path in base.iterdir()
        if path.is_dir() and ((path / "specs").is_dir() or (path / "tickets").is_dir())
    )
    if not candidates:
        raise SekError(1, "no planning workspace found under .sek/planning.")
    if len(candidates) > 1:
        names = ", ".join(path.name for path in candidates)
        raise SekError(1, f"multiple workspaces found: {names}. Pass --workspace <name>.")
    return candidates[0]


def _requirement_id(workspace: Path) -> str:
    brief = workspace / "requirement-brief.md"
    if not brief.is_file():
        return ""
    match = re.search(r"REQ-\d+", brief.read_text(encoding="utf-8"))
    return match.group(0) if match else ""


def _artifact(kind: str, path: Path, slug: str) -> Artifact:
    content = path.read_text(encoding="utf-8")
    first = content.splitlines()[0] if content.splitlines() else ""
    match = TITLE_RE[kind].match(first)
    if match:
        artifact_id, name = match.group(1), match.group(2)
    else:
        found = ID_RE[kind].search(first)
        artifact_id = found.group(1) if found else path.stem.split("-")[0]
        name = first.lstrip("# ").strip() or path.stem
    return Artifact(
        kind=kind,
        key=f"{kind}:{artifact_id}",
        artifact_id=artifact_id,
        path=path,
        content=content,
        title=f"[SEK] {slug} / {artifact_id} — {name}",
    )


def _expand_criteria(ticket: Artifact, specs: dict[str, Artifact]) -> str:
    text = ticket.content
    sections = list(AC_SECTION.finditer(text))
    if not sections or re.search(r"^##\s+Requirements\s*$", text, re.M):
        return text

    references = "\n".join(section[1] for section in sections)
    ids = ", ".join(re.findall(r"\bAC-\d+\b", references)) or "missing AC ID"
    context = f"{ticket.path.name} ({ids})"
    if len(sections) > 1:
        raise SekError(3, f"{context}: duplicate Acceptance Criteria sections")
    section = sections[0]
    header = text.split("\n## ", 1)[0]
    targets = re.findall(r"^\*\*Spec:\*\*[ \t]*(.+)$", header, re.M)
    path = targets[0].strip().strip("`").replace("\\", "/") if len(targets) == 1 else ""
    spec = specs.get(path)
    if not spec:
        raise SekError(3, f"{context}: missing, unknown or ambiguous Spec")
    parents = re.findall(r"^\*\*Parent Feature:\*\*[ \t]*(\S+)", header, re.M)
    features = re.findall(r"^\*\*Feature:\*\*[ \t]*(\S+)", spec.content.split("\n## ", 1)[0], re.M)
    if parents != [spec.artifact_id] or (features and features != parents):
        raise SekError(3, f"{context}: missing or inconsistent Parent Feature for {path}")

    definitions: dict[str, list[str]] = {}
    criteria = AC_SECTION.findall(spec.content)
    if len(criteria) > 1:
        raise SekError(3, f"{context}: duplicate Acceptance Criteria sections in {path}")
    if criteria:
        for line in criteria[0].splitlines():
            if match := AC_DEFINITION.fullmatch(line.strip()):
                definitions.setdefault(match[2], []).append(match[3])

    seen: set[str] = set()
    lines = references.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        checkbox = AC_CHECKBOX.fullmatch(line.strip())
        if not checkbox:
            raise SekError(3, f"{context}: expected a single AC checkbox per line")
        ac = checkbox[1]
        if ac in seen or len(definitions.get(ac, [])) != 1:
            raise SekError(3, f"{context}: unknown or duplicate {ac} for {path}")
        seen.add(ac)
        lines[index] = line.replace(ac, f"{ac}: {definitions[ac][0]}")
    if not seen:
        raise SekError(3, f"{context}: empty Acceptance Criteria")
    return text[:section.start(1)] + "".join(lines) + text[section.end(1):]


def _artifacts(workspace: Path) -> list[Artifact]:
    items: list[Artifact] = []
    for kind, folder, pattern in (("spec", "specs", "F*.md"), ("ticket", "tickets", "T*.md")):
        directory = workspace / folder
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob(pattern)):
            items.append(_artifact(kind, path, workspace.name))
    specs = {
        item.path.relative_to(workspace).as_posix(): item
        for item in items if item.kind == "spec"
    }
    for item in items:
        if item.kind == "ticket":
            item.content = _expand_criteria(item, specs)
    return items


def _render(artifact: Artifact, slug: str, requirement: str, numbers: dict[str, int]) -> str:
    header = [
        f"<!-- sek:workspace:{slug} -->",
        f"<!-- sek:artifact:{artifact.kind}:{artifact.artifact_id} -->",
        "",
    ]
    if requirement:
        header.append(f"**Requirement:** {requirement}")
    source = f".sek/planning/{slug}/{artifact.path.parent.name}/{artifact.path.name}"
    header.extend([f"**Workspace:** `{slug}`", f"**Source:** `{source}`", "", "---", ""])
    body = "\n".join(header) + artifact.content
    if artifact.kind == "ticket" and numbers:
        body = _apply_blocked_by(body, numbers)
    return body


def _apply_blocked_by(body: str, numbers: dict[str, int]) -> str:
    match = re.search(r"(?ms)^## Blocked by\s*$\n(.*?)(?=^## |\Z)", body)
    if not match:
        return body
    section = match.group(1)

    def replace(found: re.Match[str]) -> str:
        ticket = found.group(1)
        number = numbers.get(ticket)
        return f"#{number} ({ticket})" if number else found.group(0)

    updated = re.sub(r"\b(T\d{3})\b", replace, section)
    return body[: match.start(1)] + updated + body[match.end(1):]


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _ensure_labels(project: Path, repo: str, dry_run: bool) -> None:
    raw = _gh(project, ["label", "list", "--repo", repo, "--json", "name", "--limit", "1000"])
    existing = {item.get("name") for item in json.loads(raw)} if raw else set()
    for label, description in LABELS.values():
        if label in existing or dry_run:
            continue
        _gh(
            project,
            ["label", "create", label, "--repo", repo, "--color", "1D76DB", "--description", description],
        )


def _create(project: Path, repo: str, artifact: Artifact, body: str) -> int:
    label = LABELS[artifact.kind][0]
    url = _gh(
        project,
        [
            "issue",
            "create",
            "--repo",
            repo,
            "--title",
            artifact.title,
            "--body-file",
            "-",
            "--label",
            label,
        ],
        input_text=body,
    )
    return int(url.rstrip("/").rsplit("/", 1)[-1])


def _edit(project: Path, repo: str, number: int, artifact: Artifact, body: str) -> None:
    _gh(
        project,
        ["issue", "edit", str(number), "--repo", repo, "--title", artifact.title, "--body-file", "-"],
        input_text=body,
    )


def _close(project: Path, repo: str, number: int) -> None:
    _gh(
        project,
        ["issue", "close", str(number), "--repo", repo, "--comment", "Removed from the planning workspace."],
    )


def run(project: Path, workspace: str | None, dry_run: bool) -> Result:
    ws = _select_workspace(project, workspace)
    repo = _current_repo(project)
    state_path = ws / "metadata" / "github.json"
    state = _load_state(state_path)
    if state["repo"] and state["repo"] != repo:
        raise SekError(
            3,
            f"publish state records {state['repo']}, current repository is {repo}. "
            f"Remove {state_path} to start over.",
        )
    artifacts = _artifacts(ws)
    if not artifacts:
        raise SekError(1, f"no specs or tickets to publish in {ws}")
    requirement = _requirement_id(ws)
    _ensure_labels(project, repo, dry_run)

    issues: dict[str, dict] = dict(state["issues"])
    created: list[str] = []
    updated: list[str] = []
    unchanged: list[str] = []
    closed: list[str] = []
    next_number = max((int(item.get("number", 0)) for item in issues.values()), default=0) + 1

    for artifact in artifacts:
        if artifact.key in issues:
            continue
        body = _render(artifact, ws.name, requirement, {})
        if dry_run:
            number = next_number
            next_number += 1
            issues[artifact.key] = {"number": number, "body_sha256": _digest(body)}
            created.append(f"{artifact.key} #{number} (would create)")
        else:
            number = _create(project, repo, artifact, body)
            issues[artifact.key] = {"number": number, "body_sha256": _digest(body)}
            _save_state(state_path, repo, issues)
            created.append(f"{artifact.key} #{number}")

    numbers = {
        item.artifact_id: int(issues[item.key]["number"])
        for item in artifacts
        if item.kind == "ticket" and item.key in issues
    }

    for artifact in artifacts:
        body = _render(artifact, ws.name, requirement, numbers)
        digest = _digest(body)
        record = issues[artifact.key]
        if record.get("body_sha256") == digest:
            unchanged.append(f"{artifact.key} #{record['number']}")
            continue
        if dry_run:
            updated.append(f"{artifact.key} #{record['number']} (would update)")
        else:
            _edit(project, repo, int(record["number"]), artifact, body)
            record["body_sha256"] = digest
            _save_state(state_path, repo, issues)
            updated.append(f"{artifact.key} #{record['number']}")

    current = {item.key for item in artifacts}
    for key in sorted(set(issues) - current):
        number = int(issues[key]["number"])
        if dry_run:
            closed.append(f"{key} #{number} (would close)")
        else:
            _close(project, repo, number)
            del issues[key]
            _save_state(state_path, repo, issues)
            closed.append(f"{key} #{number}")

    if not dry_run and not state_path.exists():
        _save_state(state_path, repo, issues)

    return Result(repo=repo, created=created, updated=updated, unchanged=unchanged, closed=closed)
