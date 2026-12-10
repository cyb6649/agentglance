#!/usr/bin/env bash
# Register icloud-ai-todo with dsh (DeepSeekRuntime): install a small Cordis plugin
# into one profile and mount it. Restart dsh afterwards.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
DSH_HOME="${DSH_HOME:-$HOME/.dsh}"
PROFILE="${1:-}"

if [ -z "$PROFILE" ]; then
  while IFS= read -r f; do
    name="$(basename "$(dirname "$f")")"
    [ "$name" = "desktop" ] && continue
    PROFILE="$name"
    break
  done < <(ls -t "$DSH_HOME"/profiles/*/package.json 2>/dev/null)
fi
[ -n "$PROFILE" ] || { echo "no dsh profile found under $DSH_HOME/profiles" >&2; exit 1; }

PROFILE_DIR="$DSH_HOME/profiles/$PROFILE"
PATCH="$PROFILE_DIR/cordis.patch.yml"
STAMP="$(date +%Y%m%d-%H%M%S)"

[ -f "$PATCH" ] && cp "$PATCH" "$PATCH.bak-icloud-ai-todo-$STAMP"
[ -f "$PROFILE_DIR/package.json" ] && cp "$PROFILE_DIR/package.json" "$PROFILE_DIR/package.json.bak-icloud-ai-todo-$STAMP"

PYTHON_BIN="$(command -v python3 || true)"
[ -n "$PYTHON_BIN" ] || { echo "python3 not found" >&2; exit 1; }

echo "Installing plugin into dsh profile '$PROFILE'..."
if [ "$PROFILE" = "desktop" ]; then
  # The CLI refuses plugin management for the Electron-owned profile, so link
  # the package where its loader resolves names from.
  mkdir -p "$PROFILE_DIR/node_modules"
  ln -sfn "$PROJECT_DIR/integrations/dsh" "$PROFILE_DIR/node_modules/icloud-ai-todo-dsh"
  echo "linked plugin into $PROFILE_DIR/node_modules"
else
  dsh plugin --profile "$PROFILE" add "link:$PROJECT_DIR/integrations/dsh"
fi

if grep -q "icloud-ai-todo-dsh" "$PATCH"; then
  echo "icloud-ai-todo entry already present in $PATCH"
else
  cat >> "$PATCH" <<EOF

- id: icloud-ai-todo
  name: icloud-ai-todo-dsh
  config:
    command: "PYTHONPATH='$PROJECT_DIR/src' $PYTHON_BIN -m icloud_ai_todo.cli sync --optional"
EOF
  echo "Added icloud-ai-todo entry to $PATCH"
fi

if [ "$PROFILE" = "desktop" ]; then
  echo "Restart DeepSeekRuntime to load the plugin."
elif dsh --profile "$PROFILE" --dump-config >/dev/null 2>&1; then
  echo "dsh profile '$PROFILE' composes. Restart dsh to load the plugin."
else
  echo "warning: profile no longer composes; restore $PATCH from the .bak file" >&2
  exit 1
fi
