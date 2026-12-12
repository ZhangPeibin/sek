"""Screen markers and launch command for one agent host.

Everything that depends on the rendered interface lives here. When an agent
release changes a hint or a status line, edit one profile instead of the loop.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Host:
    command: str
    ready: str       # the input box is up
    form: str        # a form waits for its default key
    permission: str  # a permission prompt is open
    interrupt: str   # the agent is still working
    model: str       # the status line that names the model


OPENCODE = Host(
    command="opencode",
    ready="ctrl+p commands",
    form="enter submit",
    permission="Permission required",
    interrupt="esc interrupt",
    model="Build ·",
)
