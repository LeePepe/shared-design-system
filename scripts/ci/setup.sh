#!/usr/bin/env bash
set -euo pipefail

if [ -n "${RUNNER_TEMP:-}" ]; then
    export NPM_CONFIG_CACHE="${NPM_CONFIG_CACHE:-$RUNNER_TEMP/npm-cache}"
fi

root="$(git rev-parse --show-toplevel)"
cd "$root/Packages/DesignTokens"
exec ./scripts/ci/setup.sh
