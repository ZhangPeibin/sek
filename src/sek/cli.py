from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, cache, config, doctor, fs, importer, publish, rules, skills, status, tui
from .errors import SekError


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        print(f"Error: {message}", file=sys.stderr)
        raise SystemExit(1)


def _stacks(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def _update(_args: argparse.Namespace) -> int:
    settings = config.load(create=True)
    commit = cache.update(settings, config.paths())
    print("Updating engineering knowledge...")
    print(f"Source: {fs.redact_url(settings.rules_repo)}")
    print(f"Ref: {settings.rules_ref}")
    print(f"Resolved: {commit}")
    print("Rules cache updated.")
    return 0


def _print_rules(result: importer.Result, team_only: bool, *, show_commit: bool = True) -> None:
    if result.stacks:
        print(f"Stacks: {', '.join(result.stacks)}")
    else:
        print("Stacks: none detected" if not team_only else "Stacks: team only")
    print("Imported:")
    for rule in result.rules:
        print(f"  {rule}")
    if result.cleaned:
        print("Cleaned legacy imports:")
        for path in result.cleaned:
            print(f"  {path}")
    if show_commit:
        print(f"Commit: {result.commit}")


def _print_skills(result: skills.Result, *, show_commit: bool = True) -> None:
    print("Skills:")
    for name in result.skills:
        print(f"  {name}")
    if result.links:
        for link in result.links:
            print(f"  {link['agent']}: {link['path']} ({link['mode']})")
    else:
        print("  links: none. Pass --agent to link an agent.")
    if show_commit:
        print(f"Commit: {result.commit}")


def _rules_install(args: argparse.Namespace) -> int:
    stacks = _stacks(args.stack)
    if stacks and args.team_only:
        raise SekError(1, "--stack and --team-only are mutually exclusive")
    result = importer.run(Path.cwd(), stacks, args.team_only, dry_run=args.dry_run)
    if args.dry_run:
        print("Dry run:")
        for action, path in result.changes:
            print(f"{action} {path}")
        if not result.changes:
            print("No changes.")
    else:
        _print_rules(result, args.team_only)
    return 0


def _rules_list(args: argparse.Namespace) -> int:
    place = config.paths()
    cache.require_cache(place)
    catalog = rules.load(place.cache)
    chosen = _stacks(args.stack)
    rules.validate_stacks(catalog, chosen)
    print("Team rules:")
    for rule in catalog.team:
        print(f"  {rule.split('/', 1)[1]}")
    print()
    print("Technology stacks:")
    for stack in sorted(catalog.tech):
        if chosen and stack not in chosen:
            continue
        print(f"  {stack} ({len(catalog.tech[stack])} rules)")
    return 0


def _skills_install(args: argparse.Namespace) -> int:
    result = skills.install(args.agent, args.copy)
    _print_skills(result)
    return 0


def _skills_reinstall(args: argparse.Namespace) -> int:
    removed, result = skills.reinstall(args.agent, args.copy, args.force)
    print("Removed skills:")
    if removed.skills:
        for name in removed.skills:
            print(f"  {name}")
    else:
        print("  none")
    if result.replaced:
        print("Replaced:")
        for path in result.replaced:
            print(f"  {path}")
    print()
    _print_skills(result)
    return 0


def _skills_list(_args: argparse.Namespace) -> int:
    installed = skills.listing()
    if not installed:
        print("No skills installed. Run `sek skills install`.")
        return 0
    for entry in installed:
        print(f"{entry['name']}:")
        for link in entry["links"]:
            print(f"  {link['agent']}: {link['path']} ({link['mode']})")
    return 0


def _skills_uninstall(_args: argparse.Namespace) -> int:
    result = skills.uninstall()
    if not result.skills:
        print("No skills installed.")
        return 0
    print("Uninstalled skills:")
    for name in result.skills:
        print(f"  {name}")
    if result.links:
        print("Removed links:")
        for link in result.links:
            print(f"  {link['agent']}: {link['path']}")
    return 0


def _publish_github(args: argparse.Namespace) -> int:
    result = publish.run(Path.cwd(), args.workspace, args.dry_run)
    print(f"Repository: {result.repo}")
    for label, items in (
        ("Created", result.created),
        ("Updated", result.updated),
        ("Unchanged", result.unchanged),
        ("Closed", result.closed),
    ):
        for item in items:
            print(f"  {label}: {item}")
    if args.dry_run:
        print("Dry run: no changes written.")
    return 0


def _doctor(args: argparse.Namespace) -> int:
    report = doctor.collect(Path.cwd())
    if args.json:
        print(json.dumps(report.as_dict(), indent=2))
    else:
        for check in report.checks:
            print(f"{check.name}: {check.status} {check.detail}".rstrip())
    return report.exit_code


def _status(args: argparse.Namespace) -> int:
    data = status.collect(Path.cwd())
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(status.render_text(data))
    return 0


def _dashboard(_args: argparse.Namespace) -> int:
    if not tui.interactive():
        raise SekError(
            1,
            "sek dashboard needs an interactive terminal; run `sek status` for text output.",
        )
    return tui.launch(Path.cwd())


def _bare(_args: argparse.Namespace) -> int:
    if tui.interactive():
        return tui.launch(Path.cwd())
    return _status(argparse.Namespace(json=False))


def _setup(args: argparse.Namespace) -> int:
    stacks = _stacks(args.stack)
    if stacks and args.team_only:
        raise SekError(1, "--stack and --team-only are mutually exclusive")
    skill_result = skills.install(args.agent, args.copy)
    _print_skills(skill_result, show_commit=False)
    print()
    rule_result = importer.run(Path.cwd(), stacks, args.team_only)
    _print_rules(rule_result, args.team_only, show_commit=False)
    print(f"Commit: {rule_result.commit}")
    return 0


def _add_agent_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--agent",
        help="comma-separated agents: claude-code, codex, opencode, cursor, or all",
    )
    parser.add_argument(
        "--copy", action="store_true", help="copy skills instead of symlinking"
    )


def build() -> Parser:
    parser = Parser(prog="sek", description="Shared Engineering Knowledge CLI")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command")

    update = commands.add_parser("update", help="refresh the local rules cache")
    update.set_defaults(handler=_update)

    rules_cmd = commands.add_parser("rules", help="install or list rules")
    rules_sub = rules_cmd.add_subparsers(dest="rules_command")
    rules_install = rules_sub.add_parser("install", help="import rules into this project")
    rules_install.add_argument("--stack", help="comma-separated stacks to import")
    rules_install.add_argument("--team-only", action="store_true", help="import only team rules")
    rules_install.add_argument("--dry-run", action="store_true", help="preview changes without writing")
    rules_install.set_defaults(handler=_rules_install)
    rules_list = rules_sub.add_parser("list", help="list cached rules")
    rules_list.add_argument("--stack", help="limit technology rules to a stack")
    rules_list.set_defaults(handler=_rules_list)

    skills_cmd = commands.add_parser("skills", help="install or list agent skills")
    skills_sub = skills_cmd.add_subparsers(dest="skills_command")
    skills_install = skills_sub.add_parser("install", help="install skills for the current user")
    _add_agent_options(skills_install)
    skills_install.set_defaults(handler=_skills_install)
    skills_list = skills_sub.add_parser("list", help="list installed skills")
    skills_list.set_defaults(handler=_skills_list)
    skills_uninstall = skills_sub.add_parser("uninstall", help="remove installed skills")
    skills_uninstall.set_defaults(handler=_skills_uninstall)
    skills_reinstall = skills_sub.add_parser(
        "reinstall", help="remove installed skills, then install them again"
    )
    _add_agent_options(skills_reinstall)
    skills_reinstall.add_argument(
        "--force",
        action="store_true",
        help="replace paths sek did not install and remove locally modified copies",
    )
    skills_reinstall.set_defaults(handler=_skills_reinstall)

    setup = commands.add_parser("setup", help="install skills and import rules")
    _add_agent_options(setup)
    setup.add_argument("--stack", help="comma-separated stacks to import")
    setup.add_argument("--team-only", action="store_true", help="import only team rules")
    setup.set_defaults(handler=_setup)

    publish_cmd = commands.add_parser("publish", help="publish planning artifacts")
    publish_sub = publish_cmd.add_subparsers(dest="publish_command")
    github = publish_sub.add_parser("github", help="publish specs and tickets as GitHub issues")
    github.add_argument("--workspace", help="planning workspace under .sek/planning/")
    github.add_argument("--dry-run", action="store_true", help="print the plan without writing")
    github.set_defaults(handler=_publish_github)

    doctor_cmd = commands.add_parser("doctor", help="diagnose the local installation and project")
    doctor_cmd.add_argument("--json", action="store_true", help="print JSON")
    doctor_cmd.set_defaults(handler=_doctor)

    status_cmd = commands.add_parser(
        "status", help="show planning workspace status for this project"
    )
    status_cmd.add_argument("--json", action="store_true", help="print JSON")
    status_cmd.set_defaults(handler=_status)

    dashboard = commands.add_parser("dashboard", help="open the terminal planning tracker")
    dashboard.set_defaults(handler=_dashboard)

    version = commands.add_parser("version", help="print the CLI version")
    version.set_defaults(handler=lambda args: (print(__version__), 0)[1])
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    if not getattr(args, "handler", None):
        if getattr(args, "command", None) is None:
            args.handler = _bare
        else:
            parser.print_help()
            return 1
    try:
        return int(args.handler(args))
    except SekError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        return exc.code
    except OSError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
