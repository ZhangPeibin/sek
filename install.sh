#!/bin/sh
# Install the SEK CLI with uv, which also provides the Python it runs on.
#
#   curl -LsSf https://raw.githubusercontent.com/ZhangPeibin/sek/main/install.sh | sh
#
# SEK_INSTALL_SPEC picks a different source, for example a local checkout.
set -eu

# stdin may be the installer itself (curl | sh). Leave both output streams
# alone when either is redirected, and keep uv in control of its own progress.
show_art() {
    [ -t 1 ] && [ -t 2 ] || return 1
    [ -z "${CI:-}${NO_COLOR:-}" ] || return 1
    case ${TERM:-} in ''|dumb) return 1 ;; esac
    case ${LC_ALL:-${LC_CTYPE:-${LANG:-}}} in
        *[Uu][Tt][Ff]-8*|*[Uu][Tt][Ff]8*) ;;
        *) return 1 ;;
    esac
    size=$(stty size <&2 2>/dev/null) || return 1
    [ "${size##* }" -ge 50 ]
}

banner() {
    # The standalone bootstrap runs before Python or the SEK package exists.
    printf '\n\033[1;96m  ▄██████  ███████  ██   ██\033[93m     ✦\033[0m    %s\n' '/\_/\'
    printf '\033[1;96m  ██▄▄▄▄   ██▄▄▄    ██ ▄█▀\033[0m          ( o.o )\033[93m  ✧\033[0m\n'
    printf '\033[1;94m   ▀▀▀▀██  ██▀▀▀    ██ ▀█▄\033[0m        ╭─────────╮\n'
    printf '\033[1;94m  ██████▀  ███████  ██   ██\033[0m       │   \033[96m>_\033[0m    │╭╯\n'
    printf '  Shared Engineering Knowledge    ╰─────────╯╯\n\n'
}

art=no
if show_art; then
    art=yes
    banner >&2
fi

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

if [ "$art" = yes ]; then
    printf '  \033[96m(=o.o=)\033[0m  Installing SEK with uv\n' >&2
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
if [ "$art" = yes ]; then
    printf '  \033[92m(=^.^=)  ✓  SEK is installed.\033[0m  Next:\n'
else
    echo "SEK is installed. Next:"
fi
echo "  sek update"
echo "  cd your/project && sek setup"
