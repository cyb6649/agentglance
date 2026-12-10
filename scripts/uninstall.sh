#!/usr/bin/env bash
# Remove icloud-ai-todo hooks from Codex and Claude Code. Reminders and task data are left untouched.
set -euo pipefail

CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
CLAUDE_HOOKS="${CLAUDE_HOME:-$HOME/.claude}/settings.json"

STAMP="$(date +%Y%m%d-%H%M%S)"

python3 - "$CODEX_HOME/hooks.json" "$CLAUDE_HOOKS" "$STAMP" <<'PY'
import json
import sys
from pathlib import Path

stamp = sys.argv[3]
for raw in sys.argv[1:3]:
    path = Path(raw)
    if not path.exists():
        print(f"skip: {path} not found")
        continue
    original = path.read_text(encoding="utf-8")
    data = json.loads(original)
    changed = False
    for event in ("SessionStart", "Stop"):
        groups = data.get("hooks", {}).get(event, [])
        kept = []
        for group in groups:
            hooks = [h for h in group.get("hooks", []) if "icloud_ai_todo.cli" not in str(h.get("command", ""))]
            if len(hooks) != len(group.get("hooks", [])):
                changed = True
            if hooks:
                group["hooks"] = hooks
                kept.append(group)
        if changed:
            data["hooks"][event] = kept
    if changed:
        path.with_suffix(path.suffix + f".bak-icloud-ai-todo-uninstall-{stamp}").write_text(
            original, encoding="utf-8"
        )
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"icloud-ai-todo hooks removed: {path}")
    else:
        print(f"no icloud-ai-todo hooks found: {path}")
PY

echo "Reminders and task data were left untouched."
