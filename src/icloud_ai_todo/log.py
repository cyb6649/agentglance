from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path


class Logger:
    def __init__(self, path: Path | None = None):
        self.path = path

    def log(self, level: str, message: str, **fields):
        record = {
            "ts": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
            "level": level,
            "message": message,
        }
        record.update(fields)
        line = json.dumps(record, ensure_ascii=False)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        if level in ("error", "warn"):
            print(f"icloud-ai-todo: {message}", file=sys.stderr)


NULL_LOGGER = Logger()
