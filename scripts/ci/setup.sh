#!/usr/bin/env bash
set -euo pipefail

if [ -n "${RUNNER_TEMP:-}" ]; then
    export NPM_CONFIG_CACHE="${NPM_CONFIG_CACHE:-$RUNNER_TEMP/npm-cache}"
    [ -n "${GITHUB_ENV:-}" ] && echo "NPM_CONFIG_CACHE=$NPM_CONFIG_CACHE" >> "$GITHUB_ENV"
fi

ensure_headless_chrome() {
    if [ -n "${CHROME_BIN:-}" ]; then
        return 0
    fi
    local candidate
    for candidate in \
        google-chrome \
        google-chrome-stable \
        chromium \
        chromium-browser \
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
        "/Applications/Chromium.app/Contents/MacOS/Chromium"
    do
        if command -v "$candidate" >/dev/null 2>&1 || [ -x "$candidate" ]; then
            if "$candidate" --version 2>/dev/null | grep -Eq 'Chrome|Chromium'; then
                if [ "$candidate" = "/Applications/Chromium.app/Contents/MacOS/Chromium" ]; then
                    export CHROME_BIN="$candidate"
                    [ -n "${GITHUB_ENV:-}" ] && echo "CHROME_BIN=$CHROME_BIN" >> "$GITHUB_ENV"
                fi
                return 0
            fi
        fi
    done

    if [ "$(uname -s)-$(uname -m)" != "Darwin-arm64" ]; then
        return 0
    fi

    local pw_bin=""
    if [ -d "${HOME:-}/Library/Caches/ms-playwright" ]; then
        pw_bin="$(find "$HOME/Library/Caches/ms-playwright" -maxdepth 3 -path '*/chrome-headless-shell-mac-arm64/chrome-headless-shell' -perm +111 -type f 2>/dev/null | sort -V | tail -n 1 || true)"
    fi
    if [ -n "$pw_bin" ]; then
        local pw_ver=""
        if pw_ver="$("$pw_bin" --version 2>/dev/null)" && printf '%s\n' "$pw_ver" | grep -Eq 'Chrome|Chromium'; then
            export CHROME_BIN="$pw_bin"
            [ -n "${GITHUB_ENV:-}" ] && echo "CHROME_BIN=$CHROME_BIN" >> "$GITHUB_ENV"
            echo "[setup] using cached headless browser: $pw_ver"
            return 0
        fi
    fi

    local cft_version="131.0.6778.204"
    local cft_sha="9dae11ffda8d77f92c56f64de84f81fa6781c9d41235a8e9397117d7d004a017"
    local base_temp="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
    local dest="${base_temp%/}/chrome-headless-shell-$cft_version"
    local bin="$dest/chrome-headless-shell-mac-arm64/chrome-headless-shell"
    local cft_ver=""
    if [ ! -x "$bin" ] || ! cft_ver="$("$bin" --version 2>/dev/null)" || ! printf '%s\n' "$cft_ver" | grep -Eq 'Chrome|Chromium'; then
        rm -rf "$dest"
        local staging
        staging="$(mktemp -d "${base_temp%/}/chrome-headless-staging.XXXXXX")"
        local archive="$staging/chrome-headless-shell.zip"
        curl -fsSL --retry 3 -o "$archive" \
            "https://storage.googleapis.com/chrome-for-testing-public/$cft_version/mac-arm64/chrome-headless-shell-mac-arm64.zip"
        echo "$cft_sha  $archive" | shasum -a 256 -c - >/dev/null \
            || { echo "[setup] headless Chrome archive checksum mismatch" >&2; rm -rf "$staging"; exit 1; }
        ditto -x -k "$archive" "$staging/extracted"
        rm -f "$archive"
        local staged_bin="$staging/extracted/chrome-headless-shell-mac-arm64/chrome-headless-shell"
        if [ ! -x "$staged_bin" ] || ! cft_ver="$("$staged_bin" --version 2>/dev/null)" || ! printf '%s\n' "$cft_ver" | grep -Eq 'Chrome|Chromium'; then
            echo "[setup] provisioned headless Chrome failed version probe" >&2
            rm -rf "$staging"
            exit 1
        fi
        mv "$staging/extracted" "$dest"
        rm -rf "$staging"
    fi
    export CHROME_BIN="$bin"
    [ -n "${GITHUB_ENV:-}" ] && echo "CHROME_BIN=$CHROME_BIN" >> "$GITHUB_ENV"
    echo "[setup] provisioned headless browser: $cft_ver"
}

ensure_headless_chrome

root="$(git rev-parse --show-toplevel)"
cd "$root/Packages/DesignTokens"
exec ./scripts/ci/setup.sh
