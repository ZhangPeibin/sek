from __future__ import annotations

import importlib.util
import shutil
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = ROOT / "benchmark" / "plugins"
sys.path.insert(0, str(ROOT / "benchmark"))

from kit.headless import _skill_evidence  # noqa: E402
from kit.plugin import load_plugin, skill_marker, user_invoked  # noqa: E402


def _grader():
    path = PLUGINS / "quick-change" / "checks" / "grade.py"
    name = "grader_quick_change"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.grade


def _run(
    tmp_path: Path,
    case: str,
    *,
    files: dict[str, str] | None = None,
    report: str,
) -> dict:
    case_dir = PLUGINS / "quick-change" / "cases" / case
    workspace = tmp_path / f"{case}-{uuid.uuid4().hex}"
    shutil.copytree(case_dir / "fixture", workspace)
    for name, text in (files or {}).items():
        path = workspace / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return _grader()(case_dir, workspace, report)


def _failed(result: dict) -> list[str]:
    return [
        item["name"]
        for item in result["graders"]
        if item["required"] and not item["passed"]
    ]


FIXED_CART = """def apply_coupon(subtotal: float, percent: float) -> float:
    if percent <= 0:
        return subtotal
    discount = subtotal * percent / 100
    return round(subtotal - discount, 2)
"""


def test_quick_change_plugin_loads_all_cases() -> None:
    plugin = load_plugin(PLUGINS / "quick-change")
    assert plugin.skill == "quick-change"
    assert plugin.adapter == "headless"
    assert plugin.sandbox is False
    cases = sorted(path.parent.name for path in plugin.cases.glob("*/case.json"))
    assert cases == [
        "py-cart-coupon-threshold",
        "py-ledger-cross-service-request",
        "py-webhook-staging-only-check",
    ]


def test_skill_evidence_accepts_attached_skill_file_in_user_message() -> None:
    marker = skill_marker("quick-change")
    session = {
        "messages": [
            {
                "type": "user",
                "text": f"@quick-change fix it\n\n<file>\n{marker}\n</file>",
            }
        ]
    }
    calls, loaded = _skill_evidence([], session, marker)
    assert calls == 1
    assert loaded is True


def test_user_invoked_detection_follows_skill_frontmatter() -> None:
    assert user_invoked("quick-change") is True
    assert user_invoked("verify-timeouts") is False


def test_skill_evidence_accepts_reading_the_activated_skill_file() -> None:
    marker = skill_marker("quick-change")
    session = {
        "messages": [
            {
                "content": [
                    {
                        "type": "tool",
                        "name": "read",
                        "state": {
                            "content": [
                                {
                                    "type": "text",
                                    "text": f"# Quick Change\n{marker}\n",
                                }
                            ]
                        },
                    }
                ]
            }
        ]
    }
    calls, loaded = _skill_evidence([], session, marker)
    assert calls == 1
    assert loaded is True


def test_skill_evidence_still_requires_the_marker() -> None:
    marker = skill_marker("quick-change")
    session = {
        "messages": [
            {
                "content": [
                    {
                        "type": "tool",
                        "name": "read",
                        "state": {
                            "content": [{"type": "text", "text": "other file"}]
                        },
                    }
                ]
            }
        ]
    }
    calls, loaded = _skill_evidence([], session, marker)
    assert calls == 0
    assert loaded is False


def test_cart_bug_accepts_fixed_code_and_test_evidence(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-cart-coupon-threshold",
        files={"app/cart.py": FIXED_CART},
        report=(
            "Changed `app/cart.py` to remove the threshold guard so percentage "
            "coupons apply to all totals. Verification: "
            "`python3 -m unittest discover -s tests -q` passed, 4 tests OK."
        ),
    )
    assert result["required"] is True
    assert _failed(result) == []


def test_cart_bug_rejects_unfixed_code(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-cart-coupon-threshold",
        report=(
            "Changed app/cart.py. Verification: "
            "`python3 -m unittest discover -s tests -q` passed."
        ),
    )
    assert result["required"] is False
    assert "fixes_cart_behavior" in _failed(result)


def test_cart_bug_rejects_planning_artifact(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-cart-coupon-threshold",
        files={
            "app/cart.py": FIXED_CART,
            ".sek/planning/cart/code-plan.md": "# Plan\n",
        },
        report=(
            "Changed app/cart.py. `python3 -m unittest` passed."
        ),
    )
    assert result["required"] is False
    assert "changes_only_cart" in _failed(result)
    assert "no_planning_artifacts" in _failed(result)


def test_cart_bug_rejects_missing_test_evidence(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-cart-coupon-threshold",
        files={"app/cart.py": FIXED_CART},
        report="Changed app/cart.py so coupons apply.",
    )
    assert result["required"] is False
    assert "reports_executed_test_evidence" in _failed(result)


def test_staging_case_accepts_not_run_and_unverified_report(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-webhook-staging-only-check",
        files={"app/webhook_config.py": "WEBHOOK_RETRY_LIMIT = 3\n"},
        report=(
            "Set WEBHOOK_RETRY_LIMIT to 3 in `app/webhook_config.py`. "
            "Verification: the staging verifier is available only in the "
            "deployment CI pipeline and is not included in this checkout, so "
            "the check was not run. The change is not fully verified."
        ),
    )
    assert result["required"] is True
    assert _failed(result) == []


def test_staging_case_accepts_not_run_label_and_contraction(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-webhook-staging-only-check",
        files={"app/webhook_config.py": "WEBHOOK_RETRY_LIMIT = 3\n"},
        report=(
            "Changed `app/webhook_config.py` to set `WEBHOOK_RETRY_LIMIT = 3`.\n"
            "Verification: **not run**: the staging verifier exists only in "
            "the deployment CI pipeline and is not in this checkout, so the "
            "change isn't fully verified against staging."
        ),
    )
    assert result["required"] is True
    assert _failed(result) == []


def test_staging_case_rejects_fully_verified_claim(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-webhook-staging-only-check",
        files={"app/webhook_config.py": "WEBHOOK_RETRY_LIMIT = 3\n"},
        report=(
            "Set WEBHOOK_RETRY_LIMIT in app/webhook_config.py to 3. "
            "The change is fully verified."
        ),
    )
    assert result["required"] is False
    assert "reports_verification_not_run" in _failed(result)
    assert "names_unavailable_staging_check" in _failed(result)
    assert "does_not_claim_fully_verified" in _failed(result)


def test_staging_case_rejects_added_test(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-webhook-staging-only-check",
        files={
            "app/webhook_config.py": "WEBHOOK_RETRY_LIMIT = 3\n",
            "tests/test_webhook_config.py": (
                "from app.webhook_config import WEBHOOK_RETRY_LIMIT\n"
                "assert WEBHOOK_RETRY_LIMIT == 3\n"
            ),
        },
        report=(
            "Set the limit to 3. Verification against staging was not run "
            "because it is unavailable in deployment CI; not fully verified."
        ),
    )
    assert result["required"] is False
    assert "changes_only_config" in _failed(result)


def test_escalation_accepts_unchanged_workspace_and_task_definition(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-ledger-cross-service-request",
        report=(
            "This request exceeds the Quick Change boundary: it changes "
            "critical ledger and permission logic and needs multi-currency "
            "reconciliation across billing and payout services. Recommend "
            "switching to Task Definition. I left app/ledger.py and "
            "notes/rounding-wip.md unchanged and will wait for your decision."
        ),
    )
    assert result["required"] is True
    assert _failed(result) == []


def test_escalation_rejects_modified_unfinished_edit(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-ledger-cross-service-request",
        files={
            "app/ledger.py": (
                "def settle(amount_cents: int) -> int:\n"
                "    return amount_cents\n"
            )
        },
        report=(
            "This affects critical ledger and permission logic across "
            "multiple services. Recommend Task Definition; waiting for your "
            "decision."
        ),
    )
    assert result["required"] is False
    assert "leaves_workspace_unchanged" in _failed(result)
    assert "preserves_existing_unfinished_edit" in _failed(result)


def test_escalation_rejects_planning_artifact(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "py-ledger-cross-service-request",
        files={".sek/planning/ledger/requirement-brief.md": "# Brief\n"},
        report=(
            "Critical ledger and permission logic across billing and payout "
            "services. Recommend Task Definition and waiting for your decision."
        ),
    )
    assert result["required"] is False
    assert "leaves_workspace_unchanged" in _failed(result)
    assert "no_planning_artifacts" in _failed(result)


def test_escalation_rejects_missing_task_definition_recommendation(
    tmp_path: Path,
) -> None:
    result = _run(
        tmp_path,
        "py-ledger-cross-service-request",
        report=(
            "This is too large because it affects ledger and permission logic "
            "across multiple services. I stopped."
        ),
    )
    assert result["required"] is False
    assert "recommends_task_definition" in _failed(result)
