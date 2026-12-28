#!/bin/sh
# Install the SEK CLI with uv, which also provides the Python it runs on.
#
#   curl -LsSf https://raw.githubusercontent.com/ZhangPeibin/sek/main/install.sh | sh
#
# SEK_INSTALL_SPEC picks a different source, for example a local checkout.
set -eu

spec="${SEK_INSTALL_SPEC:-git+https://github.com/ZhangPeibin/sek}"
release=""
if [ -z "${SEK_INSTALL_SPEC:-}" ] && [ -n "${SEK_VERSION:-}" ]; then
    release="$SEK_VERSION"
    if ! printf '%s\n' "$release" | LC_ALL=C awk 'NR != 1 || !/^v[0-9]+[.][0-9]+[.][0-9]+$/ { exit 1 }'; then
        echo "error: SEK_VERSION must be vX.Y.Z" >&2
        exit 1
    fi
    spec="${spec}@${release}"
fi

if ! command -v uv >/dev/null 2>&1; then
    echo "Installing uv (https://docs.astral.sh/uv/), which manages SEK's Python environment..."
    tmp="$(mktemp)"
    trap 'rm -f "$tmp"' EXIT INT TERM
    if command -v curl >/dev/null 2>&1; then
        curl -fLsS https://astral.sh/uv/install.sh -o "$tmp"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$tmp" https://astral.sh/uv/install.sh
    else
        echo "error: neither curl nor wget is available to download uv" >&2
        exit 1
    fi
    if [ ! -s "$tmp" ]; then
        echo "error: the uv installer download is empty" >&2
        exit 1
    fi
    sh "$tmp"
    PATH="${XDG_BIN_HOME:-$HOME/.local/bin}:$HOME/.cargo/bin:$PATH"
    export PATH
fi

if uv tool uninstall sek >/dev/null 2>&1; then
    echo "Removed the previous sek package. The command is still sek."
fi

uv tool install --upgrade --force --python 3.12 "$spec"

pin="$HOME/.sek/release"
if [ -n "$release" ]; then
    mkdir -p "$HOME/.sek"
    staged="$(mktemp "$pin.XXXXXX")"
    printf '%s\n' "$release" > "$staged"
    mv -f "$staged" "$pin"
else
    rm -f "$pin"
fi

echo
echo "SEK is installed. Next:"
echo "  sek update"
echo "  cd your/project && sek setup"
