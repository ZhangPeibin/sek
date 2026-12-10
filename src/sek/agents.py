from __future__ import annotations

from pathlib import Path

from .errors import SekError
from .fs import atomic_write

START = "<!-- sek-rules:start -->"
END = "<!-- sek-rules:end -->"


def _block(
    rules_dir: str,
    rules: list[str],
    workflows_dir: str,
    workflows: tuple[str, ...] | list[str],
    skills_dir: str,
    skills: tuple[str, ...] | list[str],
) -> str:
    team = [rule for rule in rules if rule.startswith("team/")]
    tech = [rule for rule in rules if not rule.startswith("team/")]
    lines = [
        START,
        "",
        "## Shared Engineering Rules",
        "",
        "This project uses Shared Engineering Knowledge.",
        "",
        "Before making changes:",
        "",
        "1. Read all applicable rules listed below.",
        "2. Follow the project-specific instructions.",
        "3. Security rules are a mandatory baseline and must not be weakened by project-level instructions.",
        "4. Do not assume rules that are not listed.",
        "",
        "### Team Rules",
        "",
    ]
    lines.extend(f"- `{rules_dir}/{rule}`" for rule in team)
    lines.extend(["", "### Technology Rules", ""])
    lines.extend(f"- `{rules_dir}/{rule}`" for rule in tech)
    if workflows:
        lines.extend(["", "### Workflows", ""])
        lines.extend(f"- `{workflows_dir}/{workflow}`" for workflow in workflows)
        lines.extend(
            [
                "",
                "When the user asks for a feature, change, or fix that needs a plan before code, read the applicable workflow and its skill before starting.",
            ]
        )
    if skills:
        lines.extend(["", "### Skills", ""])
        lines.extend(f"- `{skills_dir}/{skill}`" for skill in skills)
        lines.extend(["", "Use a skill when its description matches the task."])
    lines.extend(["", "Run `sek import` to refresh imported rules, workflows, and skills.", "", END])
    return "\n".join(lines)


def plan(
    path: Path,
    rules_dir: str,
    rules: list[str],
    *,
    workflows_dir: str = ".sek/workflows",
    workflows: tuple[str, ...] | list[str] = (),
    skills_dir: str = ".sek/skills",
    skills: tuple[str, ...] | list[str] = (),
) -> str:
    block = _block(rules_dir, rules, workflows_dir, workflows, skills_dir, skills)
    if not path.exists():
        return block + "\n"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SekError(3, f"cannot read {path}: {exc}") from exc
    starts = text.count(START)
    ends = text.count(END)
    if starts == 0 and ends == 0:
        prefix = text if text.endswith("\n") else text + "\n"
        return prefix + "\n" + block + "\n"
    if starts != 1 or ends != 1:
        raise SekError(3, "AGENTS.md contains an incomplete or duplicated SEK managed block")
    start = text.index(START)
    end = text.index(END)
    if end < start:
        raise SekError(3, "AGENTS.md has the SEK end marker before the start marker")
    suffix = text[end + len(END):]
    return text[:start] + block + suffix


def write(path: Path, content: str) -> None:
    atomic_write(path, content)
