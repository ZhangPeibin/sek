#!/bin/sh
# Install the SEK CLI with uv, which also provides the Python it runs on.
#
#   curl -LsSf https://raw.githubusercontent.com/ZhangPeibin/sek/main/install.sh | sh
#
# SEK_INSTALL_SPEC picks a different source, for example a local checkout.
# The desktop interface (PySide6-Essentials) is installed by default on macOS
# and on graphical Linux. Set SEK_DESKTOP=0 to skip it, or SEK_DESKTOP=1 to
# include it explicitly on a headless machine.
set -eu

spec="${SEK_INSTALL_SPEC:-git+https://github.com/ZhangPeibin/sek}"

install_desktop="${SEK_DESKTOP:-auto}"
if [ "$install_desktop" = "auto" ]; then
    if [ "$(uname -s)" = "Darwin" ] || [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
        install_desktop=1
    else
        install_desktop=0
    fi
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

if [ "$install_desktop" = "1" ]; then
    uv tool install --upgrade --force --python 3.12 \
        --with "PySide6-Essentials>=6.6" "$spec"
else
    uv tool install --upgrade --force --python 3.12 "$spec"
fi

echo
if [ "$install_desktop" = "1" ]; then
    echo "SEK is installed with the desktop interface."
else
    echo "SEK is installed without the desktop interface (SEK_DESKTOP=1 adds it)."
fi
echo "Next:"
echo "  sek update"
echo "  cd your/project && sek setup"
