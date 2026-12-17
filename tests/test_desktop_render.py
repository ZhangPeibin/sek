from __future__ import annotations

from pathlib import Path

from sek.desktop import render


def stage(stage_id: str, status: str, **overrides) -> dict:
    data = {
        "id": stage_id,
        "status": status,
        "checks": [],
        "verification": {"problems": []},
        "approval": None,
    }
    data.update(overrides)
    return data


def stages() -> list[dict]:
    return [
        stage("requirement", "approved"),
        stage("code-plan", "verified"),
        stage("specs", "verified"),
        stage("tickets", "awaiting-approval"),
        stage("final-check", "pending"),
    ]


def workspace(**overrides) -> dict:
    data = {
        "slug": "login",
        "title": "Requirement REQ-001: Login",
        "requirement": "REQ-001",
        "status": "in-progress",
        "current_stage": "tickets",
        "attention": None,
        "problems": [],
        "stages": stages(),
        "published": None,
    }
    data.update(overrides)
    return data


def test_workspace_label_shows_slug_and_status() -> None:
    label = render.workspace_label({"slug": "login", "status": "done"})
    assert "login" in label
    assert "done" in label


def test_render_workspace_shows_summary_and_all_stages() -> None:
    html = render.render_workspace(workspace())

    assert "Requirement REQ-001: Login" in html
    assert "REQ-001" in html
    assert "in-progress" in html
    assert "tickets" in html
    positions = []
    for stage_id, status in (
        ("requirement", "approved"),
        ("code-plan", "verified"),
        ("specs", "verified"),
        ("tickets", "awaiting-approval"),
        ("final-check", "pending"),
    ):
        assert stage_id in html
        assert status in html
        positions.append(html.index(f"<b>{stage_id}</b>"))
    assert positions == sorted(positions)
    assert "Attention" not in html
    assert "Published issues" not in html


def test_render_workspace_collects_stage_problems() -> None:
    custom = stages()
    custom[3] = stage(
        "tickets",
        "needs-attention",
        checks=["missing tickets/T001-login.md"],
        verification={"problems": ["metadata/verification/tickets/F001.md: missing"]},
        approval={"problems": ["approval A002 is missing"]},
    )
    html = render.render_workspace(workspace(stages=custom))

    assert "missing tickets/T001-login.md" in html
    assert "metadata/verification/tickets/F001.md: missing" in html
    assert "approval A002 is missing" in html


def test_render_workspace_shows_attention_only_when_present() -> None:
    attention = {
        "kind": "approval",
        "stage": "tickets",
        "approval_name": "Plan",
        "message": "Plan is ready for approval",
    }
    html = render.render_workspace(workspace(attention=attention))

    assert "<h2>Attention</h2>" in html
    assert "approval" in html
    assert "tickets" in html
    assert "Plan is ready for approval" in html

    without = render.render_workspace(workspace(attention=None))
    assert "<h2>Attention</h2>" not in without


def test_render_workspace_links_complete_published_issue() -> None:
    published = {
        "repo": "ZhangPeibin/sek",
        "issues": [
            {"kind": "spec", "id": "F001", "number": 12},
            {"kind": "ticket", "id": "T001", "number": 13},
        ],
        "problems": [],
    }
    html = render.render_workspace(workspace(published=published))

    assert '<a href="https://github.com/ZhangPeibin/sek/issues/12">#12</a> (F001)' in html
    assert '<a href="https://github.com/ZhangPeibin/sek/issues/13">#13</a> (T001)' in html


def test_render_workspace_does_not_link_partial_published_metadata() -> None:
    without_repo = render.render_workspace(
        workspace(
            published={
                "repo": "",
                "issues": [{"kind": "spec", "id": "F001", "number": 12}],
                "problems": [],
            }
        )
    )
    assert "#12 (F001)" in without_repo
    assert "<a href=" not in without_repo

    without_number = render.render_workspace(
        workspace(
            published={
                "repo": "ZhangPeibin/sek",
                "issues": [
                    {"kind": "spec", "id": "F001", "number": 12},
                    {"kind": "ticket", "id": "T001"},
                ],
                "problems": [],
            }
        )
    )
    assert '<a href="https://github.com/ZhangPeibin/sek/issues/12">#12</a>' in without_number
    assert "T001" in without_number
    assert "issues/None" not in without_number
    assert without_number.count("<a href=") == 1


def test_render_workspace_shows_published_problems() -> None:
    html = render.render_workspace(
        workspace(
            published={
                "repo": "",
                "issues": [],
                "problems": ["metadata/github.json: invalid JSON"],
            }
        )
    )
    assert "Published issues" in html
    assert "metadata/github.json: invalid JSON" in html


def test_render_workspace_escapes_dynamic_text() -> None:
    malicious = workspace(
        slug="x<script>",
        title='<b>Title & "quotes"</b>',
        requirement="<REQ>",
        status="<b>bad</b>",
        current_stage="<img src=x>",
        attention={"kind": "<k>", "stage": "<s>", "message": "<m>"},
        problems=["<script>alert(1)</script>"],
        stages=[
            stage(
                "<i>",
                "<u>",
                checks=["<em>check</em>"],
                verification={"problems": ["<p>verify</p>"]},
                approval={"problems": ["<q>approve</q>"]},
            )
        ],
        published={
            "repo": 'owner/repo" onclick="alert(1)',
            "issues": [{"kind": "spec", "id": "<F001>", "number": 3}],
            "problems": ["<p>publish</p>"],
        },
    )
    html = render.render_workspace(malicious)

    assert "&lt;b&gt;Title &amp; &quot;quotes&quot;&lt;/b&gt;" in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "&lt;img src=x&gt;" in html
    assert "&lt;k&gt;" in html
    assert "&lt;s&gt;" in html
    assert "&lt;m&gt;" in html
    assert "&lt;i&gt;" in html
    assert "&lt;u&gt;" in html
    assert "&lt;em&gt;check&lt;/em&gt;" in html
    assert "&lt;p&gt;verify&lt;/p&gt;" in html
    assert "&lt;q&gt;approve&lt;/q&gt;" in html
    assert "&lt;F001&gt;" in html
    assert "&lt;p&gt;publish&lt;/p&gt;" in html
    assert "&lt;REQ&gt;" in html
    assert "<script>" not in html
    assert "<img src=x>" not in html
    assert 'onclick="alert(1)' not in html
    assert "<b>Title" not in html


def test_render_workspace_shows_invalid_workspace_data_as_returned() -> None:
    html = render.render_workspace(
        workspace(
            status="invalid",
            current_stage="requirement",
            attention={"kind": "invalid", "stage": None, "message": "line 3: bad"},
            problems=["line 3: unknown top-level key"],
            stages=[stage("requirement", "needs-attention", checks=["missing workflow"])],
            published=None,
        )
    )
    assert "invalid" in html
    assert "line 3: unknown top-level key" in html
    assert "line 3: bad" in html
    assert "missing workflow" in html


def test_render_empty_and_error_states() -> None:
    empty = render.render_empty(Path("/tmp/project"))
    assert "No planning workspaces in /tmp/project" in empty

    error = render.render_error("<boom & stuff>", project=Path("/tmp/<project>"))
    assert "Status error" in error
    assert "&lt;boom &amp; stuff&gt;" in error
    assert "&lt;project&gt;" in error
    assert "<boom" not in error
