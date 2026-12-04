#!/usr/bin/env bash
# Build an apx app and vendor the shared telcompany_core wheel into its .build dir.
set -euo pipefail
APP_DIR="$(pwd)"
LIB_DIR="$(cd "$(dirname "$0")/../libs/telcompany_core" && pwd)"
(cd "$LIB_DIR" && rm -rf dist && uv build --wheel -q)
apx build
WHEEL="$(ls "$LIB_DIR"/dist/telcompany_core-*.whl | head -1)"
cp "$WHEEL" "$APP_DIR/.build/"
echo "$(basename "$WHEEL")" >> "$APP_DIR/.build/requirements.txt"
