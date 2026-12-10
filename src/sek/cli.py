from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, cache, config, fs, importer, rules, skills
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


def _list(args: argparse.Namespace) -> int:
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


def _import(args: argparse.Namespace) -> int:
    stacks = _stacks(args.stack)
    if stacks and args.team_only:
        raise SekError(1, "--stack and --team-only are mutually exclusive")
    result = importer.run(Path.cwd(), stacks, args.team_only)
    if result.stacks:
        print(f"Stacks: {', '.join(result.stacks)}")
    else:
        print("Stacks: none detected" if not args.team_only else "Stacks: team only")
    print("Imported:")
    for rule in result.rules:
        print(f"  {rule}")
    if result.cleaned:
        print("Cleaned legacy imports:")
        for path in result.cleaned:
            print(f"  {path}")
    print(f"Commit: {result.commit}")
    return 0


def _skills_install(args: argparse.Namespace) -> int:
    result = skills.install(args.agent, args.copy)
    print("Installed skills:")
    for name in result.skills:
        print(f"  {name}")
    if result.links:
        print("Links:")
        for link in result.links:
            print(f"  {link['agent']}: {link['path']} ({link['mode']})")
    else:
        print("Links: none. Pass --agent to link an agent.")
    print(f"Commit: {result.commit}")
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


def build() -> Parser:
    parser = Parser(prog="sek", description="Shared Engineering Knowledge CLI")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command")

    update = commands.add_parser("update", help="refresh the local rules cache")
    update.set_defaults(handler=_update)

    listing = commands.add_parser("list", help="list cached rules")
    listing.add_argument("--stack", help="limit technology rules to a stack")
    listing.set_defaults(handler=_list)

    importer_cmd = commands.add_parser("import", help="import rules into this project")
    importer_cmd.add_argument("--stack", help="comma-separated stacks to import")
    importer_cmd.add_argument("--team-only", action="store_true", help="import only team rules")
    importer_cmd.set_defaults(handler=_import)

    skills_cmd = commands.add_parser("skills", help="install or list agent skills")
    skills_sub = skills_cmd.add_subparsers(dest="skills_command")
    skills_install = skills_sub.add_parser("install", help="install skills for the current user")
    skills_install.add_argument(
        "--agent",
        help="comma-separated agents: claude-code, codex, opencode, cursor, or all",
    )
    skills_install.add_argument(
        "--copy", action="store_true", help="copy skills instead of symlinking"
    )
    skills_install.set_defaults(handler=_skills_install)
    skills_list = skills_sub.add_parser("list", help="list installed skills")
    skills_list.set_defaults(handler=_skills_list)
    skills_uninstall = skills_sub.add_parser("uninstall", help="remove installed skills")
    skills_uninstall.set_defaults(handler=_skills_uninstall)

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
