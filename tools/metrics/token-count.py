#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["tiktoken"]
# ///

"""Measure the token cost of loading this repository's rules.

A project reads the team rules first, then the rules for its stack under
`rules/tech/`. This script counts the tokens in each of those rule sets with a
real tokenizer and writes a committed Markdown report, a self-contained
HTML dashboard, and a JSON file.

Run it with uv so the tiktoken dependency installs itself:

    uv run tools/metrics/token-count.py
"""

from __future__ import annotations

import argparse
import html
import json
import subprocess
from pathlib import Path

import tiktoken

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent.parent
OUT_DIR = SCRIPT_DIR
STACKS = ["go", "flutter", "python", "react", "rust"]
TEAM_DIR = "rules/team"
TECH_DIR = "rules/tech"


def git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def markdown_files(dir_name: str) -> list[Path]:
    directory = ROOT / dir_name
    if not directory.is_dir():
        return []
    return sorted(p for p in directory.glob("*.md") if p.is_file())


def count_words(text: str) -> int:
    return len(text.split())


def measure_file(path: Path, encoding: tiktoken.Encoding) -> dict:
    text = path.read_text(encoding="utf-8")
    return {
        "path": path.relative_to(ROOT).as_posix(),
        "bytes": len(text.encode("utf-8")),
        "lines": text.count("\n") + (1 if text and not text.endswith("\n") else 0),
        "words": count_words(text),
        "tokens": len(encoding.encode(text)),
    }


def measure_bundle(
    bundle_id: str, label: str, files: list[Path], encoding: tiktoken.Encoding
) -> dict:
    per_file = [measure_file(path, encoding) for path in files]
    joined = "\n".join(path.read_text(encoding="utf-8") for path in files)
    totals = {
        "files": len(files),
        "bytes": sum(item["bytes"] for item in per_file),
        "lines": sum(item["lines"] for item in per_file),
        "words": sum(item["words"] for item in per_file),
        "tokens": len(encoding.encode(joined)),
    }
    return {
        "id": bundle_id,
        "label": label,
        "files": per_file,
        "totals": totals,
    }


def build_bundles(encoding: tiktoken.Encoding) -> list[dict]:
    team_files = markdown_files(TEAM_DIR)
    bundles = [
        measure_bundle(
            TEAM_DIR, "Team only (every project)", team_files, encoding
        )
    ]
    for stack in STACKS:
        stack_files = markdown_files(f"{TECH_DIR}/{stack}")
        if not stack_files:
            continue
        bundles.append(
            measure_bundle(
                stack,
                f"{stack} (team + {TECH_DIR}/{stack})",
                team_files + stack_files,
                encoding,
            )
        )
    return bundles


def team_tokens(bundles: list[dict]) -> int:
    for bundle in bundles:
        if bundle["id"] == TEAM_DIR:
            return bundle["totals"]["tokens"]
    return 0


def stack_bundles(bundles: list[dict]) -> list[dict]:
    return [bundle for bundle in bundles if bundle["id"] != TEAM_DIR]


def ascii_bar(value: int, maximum: int, width: int = 52) -> str:
    if maximum <= 0 or value <= 0:
        return ""
    return "█" * max(1, round(value / maximum * width))


def render_markdown(data: dict) -> str:
    encoding = data["encoding"]
    lines = [
        "# Rule token counts",
        "",
        "How many tokens a coding agent spends when it loads this repository's",
        "rules. A project reads the team rules first, then the rules for its",
        f"stack; each stack row below counts both. Measured with the `{encoding}`",
        "tokenizer from `tiktoken`.",
        "",
        f"- Commit: `{data['commit']}`",
        f"- Encoding: `{encoding}`",
        f"- Regenerate: `uv run tools/metrics/token-count.py`",
        "",
        "## Loading cost by stack",
        "",
        "| Rule set | Files | Lines | Words | Tokens |",
        "|---|---:|---:|---:|---:|",
    ]
    for bundle in data["bundles"]:
        t = bundle["totals"]
        lines.append(
            f"| {bundle['label']} | {t['files']} | {t['lines']} | "
            f"{t['words']} | {t['tokens']:,} |"
        )
    lines.append("")

    lines.extend(["## Token usage", "", "```text"])
    maximum = max(bundle["totals"]["tokens"] for bundle in data["bundles"])
    for bundle in data["bundles"]:
        tokens = bundle["totals"]["tokens"]
        lines.append(
            f"{bundle['label']:<30} {ascii_bar(tokens, maximum)} {tokens:,}"
        )
    lines.extend(["```", ""])

    lines.extend(["## Per-file breakdown", ""])
    for bundle in data["bundles"]:
        lines.extend(
            [
                f"### {bundle['label']}",
                "",
                "| File | Lines | Words | Tokens |",
                "|---|---:|---:|---:|",
            ]
        )
        for item in bundle["files"]:
            lines.append(
                f"| `{item['path']}` | {item['lines']} | {item['words']} | "
                f"{item['tokens']:,} |"
            )
        lines.append(
            f"| **Total** | **{bundle['totals']['lines']}** | "
            f"**{bundle['totals']['words']}** | "
            f"**{bundle['totals']['tokens']:,}** |"
        )
        lines.append("")

    lines.extend(
        [
            "## Notes",
            "",
            "- Tokens are counted on the concatenation of each rule set, so the",
            "  totals can differ slightly from the sum of per-file counts.",
            "- A different model tokenizer will give different numbers. Treat",
            f"  `{encoding}` as a stable comparison baseline, not an exact",
            "  budget for every model.",
            "",
        ]
    )
    return "\n".join(lines)


HTML_STYLE = """
    :root {
      --team: #2563eb;
      --stack: #f59e0b;
      --ink: #111827;
      --muted: #6b7280;
      --line: #e5e7eb;
      --bg: #f9fafb;
      --card: #ffffff;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 2.5rem 1.5rem 4rem;
      font: 15px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      color: var(--ink);
      background: var(--bg);
    }
    main { max-width: 980px; margin: 0 auto; }
    h1 { font-size: 1.9rem; margin: 0 0 .4rem; }
    h2 { font-size: 1.2rem; margin: 2.4rem 0 1rem; }
    .lede { color: var(--muted); max-width: 62ch; margin: 0 0 1.2rem; }
    .meta { display: flex; flex-wrap: wrap; gap: .5rem 1.4rem; color: var(--muted); font-size: .85rem; margin-bottom: 1.5rem; }
    .meta code { color: var(--ink); background: #eef2ff; padding: .1rem .4rem; border-radius: .3rem; }
    .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: .8rem; margin-bottom: 1rem; }
    .card { background: var(--card); border: 1px solid var(--line); border-radius: .6rem; padding: .9rem 1rem; }
    .card .k { color: var(--muted); font-size: .78rem; text-transform: uppercase; letter-spacing: .04em; }
    .card .v { font-size: 1.5rem; font-weight: 650; margin-top: .2rem; }
    .legend { display: flex; gap: 1.2rem; color: var(--muted); font-size: .82rem; margin: .2rem 0 1rem; }
    .legend span { display: inline-flex; align-items: center; gap: .4rem; }
    .swatch { width: .8rem; height: .8rem; border-radius: .2rem; display: inline-block; }
    .row { display: grid; grid-template-columns: 9.5rem 1fr 4.5rem; align-items: center; gap: .8rem; margin: .45rem 0; }
    .row .label { font-size: .88rem; }
    .row .value { text-align: right; font-variant-numeric: tabular-nums; color: var(--muted); font-size: .88rem; }
    .track { display: flex; height: 1.5rem; background: #fff; border: 1px solid var(--line); border-radius: .35rem; overflow: hidden; }
    .seg { height: 100%; }
    .seg.team { background: var(--team); }
    .seg.stack { background: var(--stack); }
    .filebar { height: .55rem; border-radius: .3rem; background: var(--stack); min-width: 2px; }
    details { background: var(--card); border: 1px solid var(--line); border-radius: .6rem; margin: .7rem 0; padding: .2rem .9rem; }
    summary { cursor: pointer; font-weight: 600; padding: .7rem 0; }
    table { width: 100%; border-collapse: collapse; font-size: .85rem; margin-bottom: .8rem; }
    th, td { text-align: left; padding: .35rem .4rem; border-bottom: 1px solid var(--line); }
    th.num, td.num { text-align: right; font-variant-numeric: tabular-nums; }
    td.bar { width: 38%; }
    .notes { color: var(--muted); font-size: .85rem; max-width: 68ch; }
    .notes li { margin: .3rem 0; }
"""


def render_html(data: dict) -> str:
    bundles = data["bundles"]
    stacks = stack_bundles(bundles)
    team = team_tokens(bundles)
    max_total = max((b["totals"]["tokens"] for b in stacks), default=team) or 1

    bars = []
    for bundle in stacks:
        total = bundle["totals"]["tokens"]
        stack = max(total - team, 0)
        bars.append(
            f'<div class="row">'
            f'<div class="label">{html.escape(bundle["id"].capitalize())}</div>'
            f'<div class="track">'
            f'<div class="seg team" style="width:{team / max_total * 100:.2f}%"></div>'
            f'<div class="seg stack" style="width:{stack / max_total * 100:.2f}%"></div>'
            f"</div>"
            f'<div class="value">{total:,}</div>'
            f"</div>"
        )

    cards = [
        ("Team baseline", f"{team:,}"),
    ]
    if stacks:
        cheapest = min(stacks, key=lambda b: b["totals"]["tokens"])
        priciest = max(stacks, key=lambda b: b["totals"]["tokens"])
        cards.append(
            (
                f"Cheapest: {cheapest['id']}",
                f"{cheapest['totals']['tokens']:,}",
            )
        )
        cards.append(
            (
                f"Priciest: {priciest['id']}",
                f"{priciest['totals']['tokens']:,}",
            )
        )
    card_html = "".join(
        f'<div class="card"><div class="k">{html.escape(k)}</div>'
        f'<div class="v">{v}</div></div>'
        for k, v in cards
    )

    details = []
    for bundle in bundles:
        max_file = max((item["tokens"] for item in bundle["files"]), default=1) or 1
        rows = []
        for item in bundle["files"]:
            width = item["tokens"] / max_file * 100
            rows.append(
                f"<tr>"
                f'<td><code>{html.escape(item["path"])}</code></td>'
                f'<td class="num">{item["lines"]}</td>'
                f'<td class="num">{item["words"]:,}</td>'
                f'<td class="num">{item["tokens"]:,}</td>'
                f'<td class="bar"><div class="filebar" style="width:{width:.2f}%"></div></td>'
                f"</tr>"
            )
        totals = bundle["totals"]
        rows.append(
            f"<tr>"
            f"<td><strong>Total</strong></td>"
            f'<td class="num"><strong>{totals["lines"]}</strong></td>'
            f'<td class="num"><strong>{totals["words"]:,}</strong></td>'
            f'<td class="num"><strong>{totals["tokens"]:,}</strong></td>'
            f"<td></td></tr>"
        )
        details.append(
            f"<details>"
            f"<summary>{html.escape(bundle['label'])}</summary>"
            f"<table><thead><tr><th>File</th><th class=\"num\">Lines</th>"
            f"<th class=\"num\">Words</th><th class=\"num\">Tokens</th>"
            f"<th></th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
            f"</details>"
        )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rule token counts</title>
<style>{HTML_STYLE}</style>
</head>
<body>
<main>
  <h1>Rule token counts</h1>
  <p class="lede">How many tokens a coding agent spends to load this
  repository's rules. A project reads <code>rules/team/</code> first, then
  <code>rules/tech/&lt;stack&gt;/</code>, so each stack bar counts both.</p>
  <div class="meta">
    <span>Commit <code>{html.escape(data["commit"])}</code></span>
    <span>Encoding <code>{html.escape(data["encoding"])}</code></span>
    <span>Regenerate <code>uv run tools/metrics/token-count.py</code></span>
  </div>
  <div class="cards">{card_html}</div>

  <h2>Loading cost by stack</h2>
  <div class="legend">
    <span><i class="swatch" style="background:var(--team)"></i> Team rules</span>
    <span><i class="swatch" style="background:var(--stack)"></i> Stack rules</span>
  </div>
  {''.join(bars)}

  <h2>Per-file breakdown</h2>
  {''.join(details)}

  <h2>Notes</h2>
  <ul class="notes">
    <li>Stack segments are the bundle total minus the team baseline, so the
    split is approximate at tokenizer boundaries.</li>
    <li>Tokens are counted on the concatenation of each rule set.</li>
    <li>A different model tokenizer gives different numbers. Treat
    <code>{html.escape(data["encoding"])}</code> as a stable baseline.</li>
  </ul>
</main>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--encoding",
        default="o200k_base",
        help="tiktoken encoding name (default: o200k_base)",
    )
    args = parser.parse_args()

    encoding = tiktoken.get_encoding(args.encoding)
    bundles = build_bundles(encoding)
    data = {
        "encoding": args.encoding,
        "commit": git_commit(),
        "bundles": bundles,
    }

    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / "token-report.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (OUT_DIR / "token-report.md").write_text(
        render_markdown(data), encoding="utf-8"
    )
    (OUT_DIR / "token-report.html").write_text(
        render_html(data), encoding="utf-8"
    )

    print(f"{'rule set':<30} {'files':>5} {'tokens':>10}")
    for bundle in bundles:
        t = bundle["totals"]
        print(f"{bundle['label']:<30} {t['files']:>5} {t['tokens']:>10,}")
    print(
        f"\nWrote {OUT_DIR / 'token-report.md'}, token-report.html, "
        "and token-report.json"
    )


if __name__ == "__main__":
    main()
