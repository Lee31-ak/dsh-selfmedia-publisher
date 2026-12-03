#!/usr/bin/env bash
# dsh-selfmedia-publisher bootstrap: install the publisher into a workspace.
# Usage: setup.sh <workspace-absolute-path>
set -euo pipefail

ASSETS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="${1:?usage: setup.sh <workspace-absolute-path>}"
[ -d "$WS" ] || { echo "workspace not found: $WS" >&2; exit 1; }
WS="$(cd "$WS" && pwd)"

PY_BIN="${PYTHON:-python3}"
command -v "$PY_BIN" >/dev/null 2>&1 || {
  echo "python3 not found. macOS: xcode-select --install   Linux/Windows: install Python 3.10+" >&2
  exit 1
}

echo "→ copying publisher/ to $WS/publisher"
mkdir -p "$WS/publisher"
cp -R "$ASSETS_DIR/publisher/." "$WS/publisher/"
rm -rf "$WS/publisher/__pycache__" "$WS/publisher/.venv" "$WS/publisher/.sessions" \
       "$WS/publisher/.logs" "$WS/publisher/.prep" "$WS/publisher/state.json"

echo "→ copying outbox template"
mkdir -p "$WS/outbox"
cp -R "$ASSETS_DIR/template" "$WS/outbox/_template"

echo "→ writing AGENTS.md (skipped if present)"
if [ ! -f "$WS/AGENTS.md" ]; then
  cp "$ASSETS_DIR/AGENTS.md.tpl" "$WS/AGENTS.md"
else
  echo "  $WS/AGENTS.md already exists, left unchanged"
fi

echo "→ creating venv + installing dependencies (playwright markdown pillow)"
"$PY_BIN" -m venv "$WS/publisher/.venv"
"$WS/publisher/.venv/bin/pip" install -q --upgrade pip
"$WS/publisher/.venv/bin/pip" install -q playwright markdown pillow

echo ""
echo "✅ done. Next steps:"
echo "  1) $WS/publisher/.venv/bin/python $WS/publisher/login.py     # scan QR to log in (each platform once)"
echo "  2) create content in outbox/ (or let the agent do it from a template + images)"
echo "  3) $WS/publisher/.venv/bin/python $WS/publisher/publish.py --latest   # one-click publish"
