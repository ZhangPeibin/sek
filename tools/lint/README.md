# Rule lint

`check_rules.py` runs a cheap, objective check over the Markdown rule files
under `rules/team/` and `rules/tech/`. It catches the defects that are not worth a human
review pass and that drift easily:

- a file name that is not lowercase kebab-case
- no single H1, or an H1 that is not the first line
- a missing `Purpose`, `Scope`, or `Rules`/`Checklist` section
- a relative link that points to a file that does not exist
- the mandatory file not linked from the root `README.md`

It does not judge the content of a rule. That stays in review. The script uses
only the Python standard library.

## Run it

```bash
python3 tools/lint/check_rules.py
```

It prints each problem as `file:line: message` and exits non-zero on a
failure. A clean run prints `ok: N rule file(s) passed.`

## In CI

`.github/workflows/rules-lint.yml` runs the script on every pull request and
on `main`. Add a local run before you push; the CI run is the backstop, not
the first check.
