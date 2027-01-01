"""Terminal-only feedback for the installer. Command output stays on stdout."""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Event, Thread


def _enabled() -> bool:
    return (
        sys.stdout.isatty()
        and sys.stderr.isatty()
        and os.environ.get("TERM", "") not in ("", "dumb")
        and not os.environ.get("NO_COLOR")
        and not os.environ.get("CI")
        and (sys.stderr.encoding or "").lower() in ("utf-8", "utf8")
        and shutil.get_terminal_size().columns >= 50
    )


def _frame(action: str, tick: int) -> str:
    # A bouncing star indicates activity without guessing a percentage.
    position = abs(5 - tick % 10)
    face = "=-.-=" if tick % 17 == 8 else "=o.o="
    trail = ["·"] * 6
    trail[position] = "\033[93m✦\033[0m"
    return f"\r  \033[96m({face})\033[0m  {action}   {' '.join(trail)}"


@contextmanager
def working(action: str) -> Iterator[None]:
    if not _enabled():
        yield
        return

    stream = sys.stderr
    stop = Event()

    def animate() -> None:
        tick = 0
        while not stop.wait(0.13):
            tick += 1
            print(_frame(action, tick), file=stream, end="", flush=True)

    print(_frame(action, 0), file=stream, end="", flush=True)
    worker = Thread(target=animate, name="sek-install", daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()
        print("\r\033[2K", file=stream, end="", flush=True)


def ready(*, skills: int | None = None, rules: int | None = None) -> None:
    if not _enabled():
        return
    totals = [
        f"{count} {name}{'' if count == 1 else 's'}"
        for count, name in ((skills, "skill"), (rules, "rule"))
        if count is not None
    ]
    # Match the standalone shell banner, with a happy face on completion.
    print(
        "\n\033[1;96m  ▄██████  ███████  ██   ██\033[93m     ✦\033[0m    /\\_/\\\n"
        "\033[1;96m  ██▄▄▄▄   ██▄▄▄    ██ ▄█▀\033[0m          ( ^.^ )\033[93m  ✧\033[0m\n"
        "\033[1;94m   ▀▀▀▀██  ██▀▀▀    ██ ▀█▄\033[0m        ╭─────────╮\n"
        "\033[1;94m  ██████▀  ███████  ██   ██\033[0m       │   \033[96m>_\033[0m    │╭╯\n"
        "  Shared Engineering Knowledge    ╰─────────╯╯\n\n"
        f"  \033[92m✓ Installed\033[0m   {'  ·  '.join(totals)}\n",
        file=sys.stderr,
    )
