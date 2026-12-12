"""Grade a code-review report against a curated answer key."""

from __future__ import annotations

import json
import re
from pathlib import Path


def grade(case_dir: Path, workspace: Path, report: str) -> dict[str, object]:
    key = json.loads((case_dir / "answer-key.json").read_text(encoding="utf-8"))
    checks: list[dict[str, object]] = []
    pattern = r"FINDINGS:\s*0\b" if key.get("expect_clean") else r"FINDINGS:\s*[1-9]"
    match = re.search(pattern, report, re.IGNORECASE)
    checks.append(
        {
            "name": "reports_count",
            "required": True,
            "passed": match is not None,
            "evidence": match.group(0) if match else "",
        }
    )

    for finding in key.get("required", []):
        pattern = finding["pattern"]
        match = re.search(pattern, report, re.IGNORECASE | re.DOTALL)
        checks.append(
            {
                "name": finding["name"],
                "required": True,
                "passed": match is not None,
                "evidence": match.group(0).strip()[:200] if match else "",
            }
        )

    return {
        "case": case_dir.name,
        "required": all(
            check["passed"] for check in checks if check["required"]
        ),
        "graders": checks,
    }
