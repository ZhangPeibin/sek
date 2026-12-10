# Repository metrics

Reports about this repository itself, measured from the Markdown rules.

## Rule token counts

`token-count.py` answers one question: how many tokens does a coding agent
spend when it loads the rules for a project?

A project reads the rules in this order:

1. `rules/team/` first.
2. The directory for its stack under `rules/tech/`: `rules/tech/go/`, `rules/tech/flutter/`, `rules/tech/python/`, `rules/tech/react/`, or `rules/tech/rust/`.

So a Rust project loads `rules/team/` plus `rules/tech/rust/`. The script measures that pair,
and the same pair for every stack, with a real tokenizer.

### Run it

```bash
uv run tools/metrics/token-count.py
```

`uv` reads the inline dependency block in the script and installs `tiktoken`
for the run, so nothing is installed globally.

Pass another tokenizer when you need it:

```bash
uv run tools/metrics/token-count.py --encoding cl100k_base
```

### Outputs

- `token-report.md`: plain-text summary with a text bar chart.
- `token-report.html`: visual dashboard with stacked bars, summary cards, and
  collapsible per-file breakdowns. Open it in a browser; it is one file with
  no external assets.
- `token-report.json`: the same data for scripts.

All three files are committed. Regenerate and commit them after a rule change,
so the diff shows whether the rules grew or shrank and by how much.

### What the numbers mean

Tokens are counted with the `o200k_base` tokenizer by default, on the
concatenation of each rule set. Another model tokenizes the same text
differently, so treat the count as a stable comparison baseline, not an exact
budget.
