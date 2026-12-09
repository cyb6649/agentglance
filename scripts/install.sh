#!/usr/bin/env bash
# Install Agent Glance into the current Codex setup.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
TARGET_PROJECT="$(pwd -P)"
STAMP="$(date +%Y%m%d-%H%M%S)"

if [ "$TARGET_PROJECT" = "$PROJECT_DIR" ]; then
  echo "Run this from the Task Master project you want to sync, not from the agentglance clone." >&2
  echo "Usage: cd /path/to/your/project && bash /path/to/agentglance/scripts/install.sh" >&2
  exit 1
fi

[ -f "$CODEX_HOME/hooks.json" ] && cp "$CODEX_HOME/hooks.json" "$CODEX_HOME/hooks.json.bak-agentglance-$STAMP"
[ -f "$CODEX_HOME/config.toml" ] && cp "$CODEX_HOME/config.toml" "$CODEX_HOME/config.toml.bak-agentglance-$STAMP"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! PYTHON_BIN="$(command -v "$PYTHON_BIN")"; then
  echo "python3 not found. Install Python 3.11 or newer." >&2
  exit 1
fi
export PYTHONPATH="$PROJECT_DIR/src${PYTHONPATH:+:$PYTHONPATH}"

if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "Python 3.11 or newer is required." >&2
  exit 1
fi

BOARD_LIST_NAME="${BOARD_LIST_NAME:-}"
if [ -f "$TARGET_PROJECT/agentglance.toml" ] && [ -z "$BOARD_LIST_NAME" ]; then
  KEEP_CONFIG=1
else
  KEEP_CONFIG=0
  if [ -z "$BOARD_LIST_NAME" ]; then
    DEFAULT_LIST="$(basename "$TARGET_PROJECT")"
    if [ -t 0 ]; then
      printf 'Reminders list name [%s]: ' "$DEFAULT_LIST"
      read -r BOARD_LIST_NAME || true
    fi
    BOARD_LIST_NAME="${BOARD_LIST_NAME:-$DEFAULT_LIST}"
  fi
fi

echo "Checking Task Master..."
if [ ! -f "$TARGET_PROJECT/.taskmaster/tasks/tasks.json" ]; then
  if [ "${AGENTGLANCE_AUTO_INSTALL_TASKMASTER:-0}" != "1" ]; then
    if [ -t 0 ]; then
      printf 'Task Master not found. Install task-master-ai@0.43.1 now? [y/N] '
      read -r answer || true
      case "$answer" in y|Y|yes|YES) ;; *) echo "Install Task Master first, or rerun with AGENTGLANCE_AUTO_INSTALL_TASKMASTER=1." >&2; exit 1 ;; esac
    else
      echo "Task Master not found. Rerun with AGENTGLANCE_AUTO_INSTALL_TASKMASTER=1 to install it." >&2
      exit 1
    fi
  fi
  echo "Installing and initializing Task Master..."
  if ! command -v npm >/dev/null 2>&1; then
    echo "Node.js (npm) is required to install Task Master: https://nodejs.org/" >&2
    exit 1
  fi
  if [ ! -x "$TARGET_PROJECT/node_modules/.bin/task-master" ]; then
    [ -f "$TARGET_PROJECT/package.json" ] || (cd "$TARGET_PROJECT" && npm init -y >/dev/null)
    (cd "$TARGET_PROJECT" && npm install task-master-ai@0.43.1 --no-audit --no-fund)
  fi
  (cd "$TARGET_PROJECT" && ./node_modules/.bin/task-master init -y --skip-install --no-git --no-aliases --name "$(basename "$TARGET_PROJECT")" --description "Task Master project for $(basename "$TARGET_PROJECT")")
  mkdir -p "$TARGET_PROJECT/.taskmaster/tasks"
  [ -f "$TARGET_PROJECT/.taskmaster/tasks/tasks.json" ] || printf '{"master":{"tasks":[]}}\n' > "$TARGET_PROJECT/.taskmaster/tasks/tasks.json"
fi

REMCTL_PATH="$(command -v remctl || true)"
if [ -z "$REMCTL_PATH" ] && [ -x "$HOME/bin/remctl" ]; then
  REMCTL_PATH="$HOME/bin/remctl"
fi
if [ -z "$REMCTL_PATH" ]; then
  echo "remctl not found; install RemCTL first." >&2
  exit 1
fi

if [ "$KEEP_CONFIG" = 1 ]; then
  echo "Keeping existing agentglance.toml (set BOARD_LIST_NAME to rewrite it)."
else
  [ -f "$TARGET_PROJECT/agentglance.toml" ] && cp "$TARGET_PROJECT/agentglance.toml" "$TARGET_PROJECT/agentglance.toml.bak-$STAMP"
  cat > "$TARGET_PROJECT/agentglance.toml" <<EOF
[taskmaster]
project_root = "$TARGET_PROJECT"
tasks_file = ".taskmaster/tasks/tasks.json"
tag = "master"

[sync]
include_done = false

[reminders]
# One Reminders list per project.
board_list = "$BOARD_LIST_NAME"
remctl_bin = "$REMCTL_PATH"

EOF
fi

echo "Checking Task Master project..."
"$PYTHON_BIN" -m agentglance.cli --config "$TARGET_PROJECT/agentglance.toml" doctor || echo "warning: doctor reported problems" >&2

echo "Preparing reminder lists..."
"$PYTHON_BIN" -m agentglance.cli --config "$TARGET_PROJECT/agentglance.toml" install

CLAUDE_SETTINGS=""
if [ -d "${CLAUDE_HOME:-$HOME/.claude}" ]; then
  CLAUDE_SETTINGS="${CLAUDE_HOME:-$HOME/.claude}/settings.json"
  [ -f "$CLAUDE_SETTINGS" ] && cp "$CLAUDE_SETTINGS" "$CLAUDE_SETTINGS.bak-agentglance-$STAMP"
fi

echo "Registering hooks..."
AGENTGLANCE_SRC="$PROJECT_DIR/src" AGENTGLANCE_PY="$PYTHON_BIN" \
  "$PYTHON_BIN" - "$CODEX_HOME/hooks.json" "$CLAUDE_SETTINGS" <<'PY'
import json
import os
import shlex
import sys
from pathlib import Path

src = os.environ["AGENTGLANCE_SRC"]
python = os.environ["AGENTGLANCE_PY"]
sync_cmd = f'PYTHONPATH={shlex.quote(src)} {shlex.quote(python)} -m agentglance.cli sync --optional'
stop_cmd = sync_cmd + " --hook"

for raw in sys.argv[1:]:
    if not raw:
        continue
    path = Path(raw)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    hooks = data.setdefault("hooks", {})

    def install(event):
        groups = hooks.get(event, [])
        groups = [g for g in groups if not any("agentglance.cli" in str(h.get("command", "")) for h in g.get("hooks", []))]
        command = stop_cmd if event == "Stop" else sync_cmd
        groups.append({"hooks": [{"type": "command", "command": command, "timeout": 20}]})
        hooks[event] = groups

    install("SessionStart")
    install("Stop")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"hooks registered: {path}")
PY

echo "Running initial sync..."
if ! "$PYTHON_BIN" -m agentglance.cli --config "$TARGET_PROJECT/agentglance.toml" sync; then
  echo "Initial sync failed. Hooks are registered and will retry on the next Codex session." >&2
  exit 1
fi

echo
echo "Installed. In Codex, review/trust the new hooks in /hooks and start a new session."
