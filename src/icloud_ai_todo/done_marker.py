from __future__ import annotations

import re


MARKER_RE = re.compile(r"^\s*TASK_DONE:\s*([\d,\s]+)\s*$", re.MULTILINE)


def parse_done_ids(message: str | None) -> list[str]:
    """Only explicit TASK_DONE lines count; no natural-language guessing."""
    if not message:
        return []
    ids: list[str] = []
    for match in MARKER_RE.finditer(message):
        ids.extend(part.strip() for part in match.group(1).split(",") if part.strip().isdigit())
    return list(dict.fromkeys(ids))
