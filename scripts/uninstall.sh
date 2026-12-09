#!/usr/bin/env bash
# Remove agentglance hooks from Codex. Reminders and task data are left untouched.
set -euo pipefail

CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
HOOKS="$CODEX_HOME/hooks.json"
[ -f "$HOOKS" ] || { echo "no hooks.json; nothing to remove"; exit 0; }

STAMP="$(date +%Y%m%d-%H%M%S)"
cp "$HOOKS" "$HOOKS.bak-agentglance-uninstall-$STAMP"

python3 - "$HOOKS" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
data = json.loads(path.read_text(encoding="utf-8"))
changed = False
for event in ("SessionStart", "Stop"):
    groups = data.get("hooks", {}).get(event, [])
    kept = []
    for group in groups:
        hooks = [h for h in group.get("hooks", []) if "agentglance.cli" not in str(h.get("command", ""))]
        if len(hooks) != len(group.get("hooks", [])):
            changed = True
        if hooks:
            group["hooks"] = hooks
            kept.append(group)
    if changed:
        data["hooks"][event] = kept
if changed:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("agentglance hooks removed")
else:
    print("no agentglance hooks found")
PY

echo "Reminders and task data were left untouched."
