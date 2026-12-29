"""Validate a Mudi handoff without returning its contents in diagnostics."""

from ..errors import SekError

HEADINGS = (
    "# Handoff", "## Objective", "## Current State", "## Decisions",
    "## Completed", "## Remaining", "## Files Changed", "## Verification",
    "## Risks And Blockers", "## Next Action",
)


def validate(content: bytes) -> None:
    try:
        lines = content.decode("utf-8").splitlines()
    except UnicodeError as exc:
        raise SekError(1, "Invalid handoff encoding.") from exc
    positions = []
    for i, line in enumerate(lines):
        if "-----BEGIN " in line and "PRIVATE KEY-----" in line:
            raise SekError(1, "Handoff contains private key material.")
        if line.lstrip().startswith("#"):
            if any(text in line.lower() for text in ("transcript", "tool output")):
                raise SekError(1, "Unexpected private handoff section.")
        if line.startswith(("# ", "## ")):
            positions.append(i)
    if tuple(lines[i] for i in positions) != HEADINGS:
        raise SekError(1, "Invalid handoff structure.")
    positions.append(len(lines))
    for i in (1, 2, 5, 9):
        if not any(line.strip() for line in lines[positions[i]+1:positions[i+1]]):
            raise SekError(1, "Missing required handoff content.")
