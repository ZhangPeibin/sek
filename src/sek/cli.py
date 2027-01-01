from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, cache, config, doctor, fs, importer, install_ui, publish, rules, skills, status, tui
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
    with install_ui.working("Syncing rules & skills"):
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
    activity = "Previewing rules" if args.dry_run else "Importing rules"
    with install_ui.working(activity):
        result = importer.run(Path.cwd(), stacks, args.team_only, dry_run=args.dry_run)
    if args.dry_run:
        print("Dry run:")
        for action, path in result.changes:
            print(f"{action} {path}")
        if not result.changes:
            print("No changes.")
    else:
        _print_rules(result, args.team_only)
        install_ui.ready(rules=len(result.rules))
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
    with install_ui.working("Installing skills"):
        result = skills.install(args.agent, args.copy)
    _print_skills(result)
    install_ui.ready(skills=len(result.skills))
    return 0


def _skills_reinstall(args: argparse.Namespace) -> int:
    with install_ui.working("Reinstalling skills"):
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
    install_ui.ready(skills=len(result.skills))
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
    if not args.json and tui.interactive():
        return tui.launch(Path.cwd())
    data = status.collect(Path.cwd())
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(status.render_text(data))
    return 0


def _inspect_runtime(args: argparse.Namespace) -> int:
    from .runtime.migration import inspect

    from .runtime.rehearsal import rehearse

    from .runtime import cutover
    if args.operation in ("inspect", "rehearse"):
        operation = rehearse if args.operation == "rehearse" else inspect
        output = operation(args.source)
    elif args.operation == "verify":
        output = cutover.verify(args.root.absolute(), args.id)
    elif not args.confirm:
        raise SekError(1, "Archive changes require --confirm.")
    elif args.operation == "stage":
        output = cutover.stage(args.source, args.root.absolute(), args.id)
    else:
        output = cutover.switch(args.root.absolute(), args.id, rollback=args.operation == "rollback")
    print(json.dumps(output))
    return 0


def _handoff(args: argparse.Namespace) -> int:
    from .runtime import handoff, managed

    home = Path.home()
    action, target = args.action, args.target
    if args.run is not None and action != "create":
        raise SekError(1, "--run applies only to creation.")
    if action == "list":
        if target or args.confirm:
            raise SekError(1, "List takes no target.")
        output = [handoff.show(home, task) for task in handoff._ids(home)]
    elif not target:
        raise SekError(1, "Select a session or task ID.")
    elif action == "show":
        output = handoff.show(home, target)
    elif not args.confirm:
        raise SekError(1, "This operation requires --confirm for the selected target.")
    elif action == "create":
        output = {"task": handoff.create(home, target, Path.cwd(), run=args.run)}
    elif handoff._read(home, target)["project"] != str(Path.cwd().resolve()):
        raise SekError(1, "Select a handoff owned by this project.")
    elif action == "reconcile":
        output = handoff.reconcile(home, target)
    elif action == "cancel":
        handoff.cancel(home, target)
        output = handoff.show(home, target)
    elif action == "delete":
        handoff.delete(home, target)
        output = {"deleted": target}
    elif action == "retry":
        data = handoff.show(home, target)
        if data["state"] not in ("failed", "cancelled"):
            raise SekError(1, "Only failed or cancelled handoffs can be retried.")
        output = {"task": handoff.create(home, data["session"], Path(data["project"]), target)}
    else:
        output = handoff.continue_task(home, target)
    print(json.dumps(output))
    return 0


def _agents(args: argparse.Namespace) -> int:
    from dataclasses import asdict
    from threading import Event
    from .runtime import managed
    from .runtime.observation import scan

    if args.action == "stop":
        if not args.confirm or not args.run_id or not args.session or args.workspace or args.role or args.ticket:
            raise SekError(1, "Use sek agents stop RUN_ID --session SESSION_ID --confirm.")
        print(json.dumps(managed.request_exit(Path.home(), args.run_id, args.session)))
        return 0
    if args.session:
        raise SekError(1, "--session applies only to stop.")
    assignment = None
    if args.workspace or args.ticket or args.role:
        if args.action not in ("start", "resume") or not args.workspace or not args.role:
            raise SekError(1, "Specify a workspace and role on start or resume.")
        items = status.collect(Path.cwd())["workspaces"]
        matches = [w for w in items if w["slug"] == args.workspace]
        if len(matches) != 1:
            raise SekError(1, "Select one existing workspace.")
        if args.role in ("implementer", "verifier") and not args.ticket:
            raise SekError(1, "Select a ticket for this role.")
        if args.ticket and sum(t.get("id") == args.ticket for t in matches[0]["tickets"]) != 1:
            raise SekError(1, "Select one existing ticket.")
        assignment = {"workspace": args.workspace, "ticket": args.ticket, "role": args.role}
    if args.action in ("start", "resume"):
        if not args.confirm or (args.action == "resume") != bool(args.run_id):
            raise SekError(1, "Use sek agents start --confirm in the intended project.")
        if args.action == "resume":
            from .runtime.handoff import source_for, holders
            source = source_for(Path.home(), args.run_id, Path.cwd())
            if holders(source):
                raise SekError(1, "Session is already open.")
        run = managed.start(Path.home(), Path.cwd(), assignment=assignment, resume=args.run_id)
        print(json.dumps({"run": run, "state": "launched",
                          "attach": f"tmux -L sek-{run} attach -t codex"}))
        return 0
    if args.confirm:
        raise SekError(1, "Confirmation applies only to start.")
    if args.action == "show" and args.run_id:
        print(json.dumps(managed.status(Path.home(), args.run_id)))
        return 0
    if args.action != "list" or args.run_id is not None:
        raise SekError(1, "Use sek agents show RUN_ID.")
    snapshot = scan(Path.home(), Event())
    if args.json:
        print(json.dumps(asdict(snapshot)))
    else:
        if snapshot.partial:
            print("Incomplete scan", file=sys.stderr)
        for item in snapshot.rows:
            state = "Stale" if item.stale else item.state
            print(item.provider, ascii(item.id), state, ascii(item.project), ascii(item.model))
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
    with install_ui.working("Installing skills"):
        skill_result = skills.install(args.agent, args.copy)
    _print_skills(skill_result, show_commit=False)
    print()
    with install_ui.working("Importing rules"):
        rule_result = importer.run(Path.cwd(), stacks, args.team_only)
    _print_rules(rule_result, args.team_only, show_commit=False)
    print(f"Commit: {rule_result.commit}")
    install_ui.ready(skills=len(skill_result.skills), rules=len(rule_result.rules))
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

    runtime = commands.add_parser("runtime", help="inspect offline runtime data")
    migration = runtime.add_subparsers(required=True).add_parser("migrate")
    operations = migration.add_subparsers(required=True, dest="operation")
    for name in ("inspect", "rehearse"):
        command = operations.add_parser(name)
        command.add_argument("source", type=Path, help="private offline Mudi snapshot directory")
        command.set_defaults(handler=_inspect_runtime)

    for name in ("stage", "activate", "verify", "rollback"):
        command = operations.add_parser(name, allow_abbrev=False)
        if name == "stage":
            command.add_argument("source", type=Path)
        command.add_argument("root", type=Path, help="separate, private archive directory")
        command.add_argument("id", help="migration version ID")
        if name != "verify":
            command.add_argument("--confirm", action="store_true")
        command.set_defaults(handler=_inspect_runtime)

    handoff = commands.add_parser("handoff", allow_abbrev=False, help="manage private Codex handoffs")
    handoff.add_argument("action", choices=["list", "show", "create", "cancel", "retry", "reconcile", "continue", "delete"])
    handoff.add_argument("target", nargs="?")
    handoff.add_argument("--confirm", action="store_true")
    handoff.add_argument("--run", help="inherit the verified run assignment")
    handoff.set_defaults(handler=_handoff)

    agents = commands.add_parser("agents", allow_abbrev=False, help="observe or start local Codex sessions")
    agents.add_argument("action", choices=["list", "start", "resume", "show", "stop"], nargs="?", default="list")
    agents.add_argument("run_id", nargs="?")
    agents.add_argument("--confirm", action="store_true")
    agents.add_argument("--json", action="store_true")
    agents.add_argument("--session")
    agents.add_argument("--workspace")
    agents.add_argument("--ticket")
    agents.add_argument("--role", choices=["writer", "checker", "implementer", "verifier"])
    agents.set_defaults(handler=_agents)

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
