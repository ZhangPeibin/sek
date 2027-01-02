#!/usr/bin/env python3
"""Check the rule files under rules/ and the skill files under skills/.

Runs on every pull request and fails on a cheap, objective defect:
- a file name that is not lowercase kebab-case
- no single H1, or an H1 that is not the first line
- a missing Purpose, Scope, or Rules/Checklist section (rules only)
- a relative link, or a `references/` or `assets/` path, that does not exist
- missing or invalid team and Python rule declarations in AGENTS.md
- the mandatory file not linked from the root README
- a stage reference in `workflow.yaml` that does not exist, or a stage file
  that no stage references, when the skill has a `workflow.yaml`
- a template in `assets/` that no stage reference or verify guide mentions
- a reference file that no other file mentions
- a `SKILL.md` without `name` or `description` in its frontmatter

It stays out of the judgment calls. Content quality is for review, not a
script. Standard library only, so CI needs no install step.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULE_DIRS = [ROOT / "rules" / "team", ROOT / "rules" / "tech"]
MANDATORY = "rules/team/ai-engineering-rules.md"
# Keep a minimum even if a change deletes both a rule and its declaration.
REQUIRED_AGENT_RULES = {
    MANDATORY,
    "rules/team/code-style.md",
    "rules/team/git.md",
    "rules/team/security.md",
    "rules/team/testing.md",
    "rules/tech/python/architecture.md",
    "rules/tech/python/error-handling.md",
    "rules/tech/python/testing.md",
}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*\.md$")
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"^\s*(```+|~~~+)")
H1_RE = re.compile(r"^#\s+(.+)$")
H2_RE = re.compile(r"^##\s+(.+)$")
SKILLS_DIR = ROOT / "skills"
STAGE_RE = re.compile(r"^ +reference:\s*(\S+)\s*$", re.M)
STAGE_ID_RE = re.compile(r"^ +- id:\s*(\S+)\s*$", re.M)
SKILL_PATH_RE = re.compile(r"`((?:references|assets)/[^`\s]+)`")
FRONTMATTER_KEY_RE = re.compile(r"^([A-Za-z_-]+):\s*(\S.*)$")


def iter_rule_files() -> list[Path]:
    files: list[Path] = []
    for directory in RULE_DIRS:
        if directory.is_dir():
            files.extend(sorted(directory.glob("*.md")))
            files.extend(sorted(directory.glob("*/*.md")))
    return files


def strip_fences(text: str) -> list[tuple[int, str]]:
    """Return (line_number, line) for lines outside fenced code blocks."""
    result: list[tuple[int, str]] = []
    fence: str | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(1)[0] * 3
            if fence is None:
                fence = marker
            elif line.strip().startswith(fence):
                fence = None
            continue
        if fence is None:
            result.append((number, line))
    return result


def check_headings(
    path: Path, visible: list[tuple[int, str]], first_line: bool = True
) -> list[str]:
    problems: list[str] = []
    relative = path.relative_to(ROOT)
    h1 = [(n, m.group(1)) for n, line in visible for m in [H1_RE.match(line)] if m]
    if len(h1) != 1:
        problems.append(f"{relative}: expected exactly one H1, found {len(h1)}")
    elif first_line:
        first_content = next((n for n, line in visible if line.strip()), None)
        if first_content != h1[0][0]:
            problems.append(f"{relative}: H1 must be the first non-empty line")
    return problems


def check_links(path: Path, visible: list[tuple[int, str]]) -> list[str]:
    problems: list[str] = []
    relative = path.relative_to(ROOT)
    for number, line in visible:
        for match in LINK_RE.finditer(line):
            target = match.group(1).strip()
            if " " in target:
                target = target.split(" ", 1)[0]
            if target.startswith(("#", "http://", "https://", "mailto:")) or not target:
                continue
            clean = target.split("#", 1)[0].split("?", 1)[0]
            if not clean:
                continue
            if not (path.parent / clean).resolve().exists():
                problems.append(f"{relative}:{number}: broken link -> {target}")
    return problems


def check_file(path: Path) -> list[str]:
    problems: list[str] = []
    relative = path.relative_to(ROOT)

    if not NAME_RE.match(path.name):
        problems.append(f"{relative}: file name is not lowercase kebab-case")

    if any((ROOT / part).is_symlink() for part in (*relative.parents, relative)):
        return [f"{relative}: rule path contains a symlink"]
    try:
        if not path.is_file():
            return [f"{relative}: expected a regular rule file"]
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"{relative}: cannot read rule: {exc}"]
    visible = strip_fences(text)
    problems.extend(check_headings(path, visible))

    headings = {m.group(1).strip() for _, line in visible for m in [H2_RE.match(line)] if m}
    for required in ("Purpose", "Scope"):
        if required not in headings:
            problems.append(f"{relative}: missing '## {required}' section")
    if "Rules" not in headings and "Checklist" not in headings:
        problems.append(f"{relative}: missing '## Rules' or '## Checklist' section")

    problems.extend(check_links(path, visible))
    return problems


def check_agent_rules(files: list[Path]) -> list[str]:
    agents = ROOT / "AGENTS.md"
    try:
        text = agents.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"AGENTS.md: cannot read rule declarations: {exc}"]

    sections = {"### Team Rules": "rules/team", "### Technology Rules": "rules/tech/python"}
    expected = {
        path.relative_to(ROOT).as_posix()
        for path in files
        if path.parent.relative_to(ROOT).as_posix() in sections.values()
    }
    declared: set[str] = set()
    problems = [
        f"AGENTS.md: required rule file missing: {rule}"
        for rule in sorted(REQUIRED_AGENT_RULES - expected)
    ]
    directory = None
    for number, line in strip_fences(text):
        if line.startswith("#"):
            directory = sections.get(line.strip())
        elif directory and line.strip():
            match = re.fullmatch(r"- `([^`]+)`", line.strip())
            if not match or match[1] not in expected or not match[1].startswith(directory + "/"):
                problems.append(f"AGENTS.md:{number}: invalid or missing rule in {directory}: {line}")
            else:
                declared.add(match[1])
    for rule in sorted(expected - declared):
        problems.append(f"AGENTS.md: missing declaration for {rule}")
    return problems


def check_readme() -> list[str]:
    readme = ROOT / "README.md"
    if not readme.is_file():
        return ["README.md not found"]
    if MANDATORY not in readme.read_text(encoding="utf-8"):
        return [f"README.md: does not link the mandatory {MANDATORY}"]
    return []


def check_skill_coverage(root: Path = ROOT) -> list[str]:
    readme = root / "README.md"
    skills = root / "skills"
    if not readme.is_file() or not skills.is_dir():
        return []
    text = readme.read_text(encoding="utf-8")
    problems: list[str] = []
    for skill in sorted(skills.iterdir()):
        if not skill.is_dir() or skill.name.startswith("."):
            continue
        if f"`{skill.name}`" not in text:
            problems.append(f"README.md: does not mention the `{skill.name}` skill")
    return problems


def check_frontmatter(path: Path) -> list[str]:
    relative = path.relative_to(ROOT)
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return [f"{relative}: frontmatter must open on the first line"]

    data: dict[str, str] = {}
    closed = False
    for line in lines[1:]:
        if line.strip() == "---":
            closed = True
            break
        match = FRONTMATTER_KEY_RE.match(line)
        if match:
            data[match.group(1)] = match.group(2).strip()

    if not closed:
        return [f"{relative}: frontmatter is not closed"]

    return [
        f"{relative}: frontmatter is missing '{key}'"
        for key in ("name", "description")
        if not data.get(key)
    ]


def stage_references(workflow: Path) -> tuple[list[str], int]:
    text = workflow.read_text(encoding="utf-8")
    references = [match.group(1) for match in STAGE_RE.finditer(text)]
    return references, len(STAGE_ID_RE.findall(text))


def check_skill(skill: Path) -> list[str]:
    problems: list[str] = []
    relative = skill.relative_to(ROOT)
    skill_file = skill / "SKILL.md"
    workflow = skill / "workflow.yaml"

    if not skill_file.is_file():
        return [f"{relative}: missing SKILL.md"]
    problems.extend(check_frontmatter(skill_file))

    if workflow.is_file():
        references, stages = stage_references(workflow)
        if not references or not stages:
            problems.append(f"{workflow.relative_to(ROOT)}: no stages found")
        elif len(references) != stages:
            problems.append(
                f"{workflow.relative_to(ROOT)}: {stages} stage(s) but "
                f"{len(references)} reference(s)"
            )
        for reference in references:
            if not (skill / reference).is_file():
                problems.append(
                    f"{workflow.relative_to(ROOT)}: "
                    f"reference does not exist -> {reference}"
                )
        other_text = "\n".join(
            item.read_text(encoding="utf-8")
            for item in sorted((skill / "references").glob("*.md"))
        )
        for path in sorted((skill / "references").glob("to-*.md")):
            name = path.relative_to(skill).as_posix()
            if name not in references and name not in other_text:
                problems.append(
                    f"{path.relative_to(ROOT)}: no stage in workflow.yaml references it"
                )

        usage_text = "\n".join(
            [workflow.read_text(encoding="utf-8")]
            + [
                (skill / reference).read_text(encoding="utf-8")
                for reference in references
                if (skill / reference).is_file()
            ]
        )
        for asset in sorted((skill / "assets").glob("*")):
            if asset.is_file() and f"assets/{asset.name}" not in usage_text:
                problems.append(
                    f"{asset.relative_to(ROOT)}: no stage reference or verify guide mentions it"
                )

    for path in sorted(skill.rglob("*.md")):
        if not path.is_file():
            continue
        if path.name != "SKILL.md" and not NAME_RE.match(path.name):
            problems.append(
                f"{path.relative_to(ROOT)}: file name is not lowercase kebab-case"
            )
        text = path.read_text(encoding="utf-8")
        visible = strip_fences(text)
        problems.extend(
            check_headings(path, visible, first_line=path.name != "SKILL.md")
        )
        problems.extend(check_links(path, visible))
        for target in SKILL_PATH_RE.findall(text):
            clean = target.split("#", 1)[0]
            if clean and not (skill / clean).is_file():
                problems.append(
                    f"{path.relative_to(ROOT)}: path does not exist -> {target}"
                )

    corpus = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(skill.rglob("*"))
        if path.is_file() and path.suffix in {".md", ".yaml"}
    )
    for path in sorted((skill / "references").glob("*.md")):
        if f"references/{path.name}" not in corpus:
            problems.append(f"{path.relative_to(ROOT)}: no file mentions it")

    return problems


def main() -> int:
    files = iter_rule_files()
    if not files:
        print("no rule files found", file=sys.stderr)
        return 1

    skills: list[Path] = []
    if SKILLS_DIR.is_dir():
        skills = sorted(path for path in SKILLS_DIR.iterdir() if path.is_dir())
    if not skills:
        print("no skill directories found", file=sys.stderr)
        return 1

    problems: list[str] = []
    for path in files:
        problems.extend(check_file(path))
    for skill in skills:
        problems.extend(check_skill(skill))
    problems.extend(check_agent_rules(files))
    problems.extend(check_readme())
    problems.extend(check_skill_coverage())

    if problems:
        for problem in problems:
            print(problem)
        print(
            f"\n{len(problems)} problem(s) in {len(files)} rule file(s) "
            f"and {len(skills)} skill(s)."
        )
        return 1

    print(f"ok: {len(files)} rule file(s) and {len(skills)} skill(s) passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
