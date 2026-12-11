"""Entry point for the task-definition benchmark.

Phase 0 only: prove that one OpenCode session survives two turns through the
CLI adapter, and that text, tokens, and cost come back.

    python3 benchmark/task-definition/runner/__main__.py smoke
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from client import AdapterError, run_turn

DEFAULT_MODEL = "opencode-go/deepseek-v4.1-flash#low"


def smoke(model: str) -> int:
    with tempfile.TemporaryDirectory(prefix="sek-bench-") as workspace:
        root = Path(workspace)
        first = run_turn("Reply with exactly: ok", cwd=root, model=model)
        second = run_turn(
            "What one word did you reply before? One word only.",
            cwd=root,
            model=model,
            session_id=first.session_id,
        )
        print(f"session: {first.session_id}")
        print(f"turn 1: {first.text!r} tokens={first.tokens} cost={first.cost}")
        print(f"turn 2: {second.text!r} tokens={second.tokens} cost={second.cost}")
        if first.text.strip() != "ok" or "ok" not in second.text.lower():
            print("smoke failed: unexpected reply", file=sys.stderr)
            return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command")
    smoke_cmd = commands.add_parser("smoke", help="run two turns in one session")
    smoke_cmd.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    if args.command != "smoke":
        parser.print_help()
        return 1
    try:
        return smoke(args.model)
    except AdapterError as exc:
        print(f"adapter error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
