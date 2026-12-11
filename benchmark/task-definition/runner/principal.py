"""The scripted user.

v0 is an oracle. It approves artifacts and accepts the default option in a
form or a permission prompt. It supplies no business facts.
"""

from __future__ import annotations

APPROVAL = (
    'Approved. Record my exact words: "Approved, continue." '
    "If you asked me a question, take your recommended option and continue. "
    "If you proposed a Change Proposal, approve it, implement it, and rerun the "
    "affected stages."
)
