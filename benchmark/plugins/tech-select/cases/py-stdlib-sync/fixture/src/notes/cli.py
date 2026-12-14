"""Command-line entry point for notes."""

from __future__ import annotations

import argparse

from .store import NoteStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="notes")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add")
    add.add_argument("text")
    sub.add_parser("list")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = NoteStore()
    if args.command == "add":
        store.add(args.text)
        print("added")
    elif args.command == "list":
        for note in store.all():
            print(note)
    return 0
