#!/bin/sh
# Release the SEK CLI: bump versions, update CHANGELOG, test, open and merge a
# release pull request, then push the version tag that starts the release
# workflow.
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

usage() {
    cat <<'USAGE'
Usage: tools/release.sh <version> [--dry-run] [--no-merge] [--skip-tests]

<version>       New semantic version, for example 0.2.0 or v0.2.0.
--dry-run       Validate and print the plan without editing files.
--no-merge      Stop after opening the release pull request.
--skip-tests    Skip the local `uv run pytest` run.
-h, --help      Show this help.
USAGE
}

DRY_RUN=0
NO_MERGE=0
SKIP_TESTS=0
VERSION=""
for arg in "$@"; do
    case "$arg" in
        --dry-run) DRY_RUN=1 ;;
        --no-merge) NO_MERGE=1 ;;
        --skip-tests) SKIP_TESTS=1 ;;
        -h|--help) usage; exit 0 ;;
        -*) echo "error: unknown option: $arg" >&2; usage >&2; exit 2 ;;
        *)
            if [ -n "$VERSION" ]; then
                echo "error: unexpected argument: $arg" >&2
                exit 2
            fi
            VERSION="$arg"
            ;;
    esac
done

if [ -z "$VERSION" ]; then
    usage >&2
    exit 2
fi
VERSION="${VERSION#v}"
if ! printf '%s\n' "$VERSION" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$'; then
    echo "error: version must be X.Y.Z: $VERSION" >&2
    exit 2
fi

if [ "$(git rev-parse --abbrev-ref HEAD)" != "main" ]; then
    echo "error: release must run from main" >&2
    exit 1
fi
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    echo "error: working tree has uncommitted changes" >&2
    exit 1
fi

git pull --ff-only origin main

if git rev-parse -q --verify "refs/tags/v$VERSION" >/dev/null 2>&1; then
    echo "error: tag v$VERSION already exists" >&2
    exit 1
fi

CURRENT_VERSION="$(python3 - "$ROOT/pyproject.toml" <<'PY'
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
match = re.search(r'(?ms)^\[project\][\s\S]*?^version\s*=\s*"([^"]+)"', text)
if match is None:
    raise SystemExit("error: cannot read project.version from pyproject.toml")
print(match.group(1))
PY
)"

python3 - "$CURRENT_VERSION" "$VERSION" <<'PY'
import sys


def parts(value: str) -> tuple[int, ...]:
    return tuple(int(item) for item in value.split("."))


if parts(sys.argv[2]) <= parts(sys.argv[1]):
    print(
        f"error: new version {sys.argv[2]} must be greater than current {sys.argv[1]}",
        file=sys.stderr,
    )
    raise SystemExit(1)
PY

BRANCH="chore/release-v$VERSION"

if [ "$DRY_RUN" -eq 1 ]; then
    echo "Dry run: would release v$VERSION (current v$CURRENT_VERSION)"
    echo "  update pyproject.toml, src/sek/__init__.py, CHANGELOG.md"
    if [ "$SKIP_TESTS" -eq 0 ]; then
        echo "  run uv run pytest"
    fi
    echo "  create branch $BRANCH, commit, push, and open a release PR"
    if [ "$NO_MERGE" -eq 0 ]; then
        echo "  wait for PR checks, squash merge, then tag and push v$VERSION"
    fi
    exit 0
fi

export ROOT NEW_VERSION="$VERSION"
python3 - <<'PY'
import os
import re
from datetime import date
from pathlib import Path

root = Path(os.environ["ROOT"])
version = os.environ["NEW_VERSION"]

pyproject = root / "pyproject.toml"
lines = pyproject.read_text(encoding="utf-8").splitlines(keepends=True)
in_project = False
updated = False
for index, line in enumerate(lines):
    stripped = line.strip()
    if stripped == "[project]":
        in_project = True
        continue
    if in_project and line.startswith("["):
        in_project = False
        continue
    if in_project and re.match(r'^version\s*=\s*"[^"]+"', line):
        lines[index] = f'version = "{version}"\n'
        updated = True
        break
if not updated:
    raise SystemExit("error: cannot update project.version in pyproject.toml")
new_pyproject = "".join(lines)

init = root / "src" / "sek" / "__init__.py"
init_text = init.read_text(encoding="utf-8")
new_init, count = re.subn(
    r'(?m)^(__version__\s*=\s*")[^"]+(")',
    lambda match: match.group(1) + version + match.group(2),
    init_text,
    count=1,
)
if count != 1:
    raise SystemExit("error: cannot update __version__ in src/sek/__init__.py")

changelog = root / "CHANGELOG.md"
changelog_text = changelog.read_text(encoding="utf-8")
match = re.search(
    r"(?ms)^## \[Unreleased\][ \t]*\n(.*?)(?=^## \[|\Z)", changelog_text
)
if match is None:
    raise SystemExit("error: CHANGELOG.md has no [Unreleased] section")
body = match.group(1)
if not body.strip():
    raise SystemExit("error: CHANGELOG.md [Unreleased] section is empty")
heading = (
    "## [Unreleased]\n\n"
    f"## [v{version}] - {date.today().isoformat()}\n"
)
new_changelog = changelog_text[: match.start()] + heading + body + changelog_text[match.end():]

pyproject.write_text(new_pyproject, encoding="utf-8")
init.write_text(new_init, encoding="utf-8")
changelog.write_text(new_changelog, encoding="utf-8")
PY

if [ "$SKIP_TESTS" -eq 0 ]; then
    if ! uv run pytest; then
        echo "error: tests failed; restoring release file edits" >&2
        git checkout -- pyproject.toml src/sek/__init__.py CHANGELOG.md
        exit 1
    fi
fi

git switch -c "$BRANCH"
git add pyproject.toml src/sek/__init__.py CHANGELOG.md
git commit -m "chore(release): v$VERSION"
git push -u origin "$BRANCH"
gh pr create \
    --title "chore(release): v$VERSION" \
    --body "Release v$VERSION. Bump package versions and move CHANGELOG entries under v$VERSION."

if [ "$NO_MERGE" -eq 1 ]; then
    echo "Opened release PR for $BRANCH. After merging it, run:"
    echo "  git switch main && git pull --ff-only origin main"
    echo "  git tag v$VERSION && git push origin v$VERSION"
    exit 0
fi

gh pr checks "$BRANCH" --watch --interval 10
gh pr merge "$BRANCH" --squash --delete-branch
git switch main
git pull --ff-only origin main
git tag -a "v$VERSION" -m "v$VERSION"
git push origin "v$VERSION"
echo "Released v$VERSION. The release workflow is creating the GitHub Release."
