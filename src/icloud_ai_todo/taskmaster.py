from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .models import Task


def read_tasks_file(path: Path, tag: str) -> tuple[dict[str, Any], list[Task]]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    context = data.get(tag) or {}
    raw_tasks = context.get("tasks") or []
    tasks = [task_from_raw(item) for item in raw_tasks]
    return data, tasks


def task_from_raw(raw: dict[str, Any]) -> Task:
    return Task(
        id=str(raw.get("id", "")),
        title=str(raw.get("title") or ""),
        status=str(raw.get("status") or ""),
        priority=str(raw.get("priority") or ""),
        dependencies=[str(x) for x in (raw.get("dependencies") or [])],
        description=str(raw.get("description") or ""),
        details=str(raw.get("details") or ""),
        reminder=raw.get("reminder"),
    )


def write_tasks_file(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    finally:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass


def attach_reminder(data: dict[str, Any], tag: str, task_id: str, reminder: dict[str, Any]) -> bool:
    context = data.get(tag)
    if not context:
        return False
    for raw in context.get("tasks") or []:
        if str(raw.get("id", "")) == str(task_id):
            raw["reminder"] = reminder
            return True
    return False


def mark_tasks_done(path: Path, tag: str, ids: list[str]) -> list[str]:
    """Mark existing, unfinished tasks as done. Returns the ids actually changed."""
    data = json.loads(path.read_text(encoding="utf-8"))
    context = data.get(tag) or {}
    wanted = {str(i) for i in ids}
    changed: list[str] = []
    for raw in context.get("tasks") or []:
        rid = str(raw.get("id", ""))
        if rid in wanted and str(raw.get("status", "")).lower() != "done":
            raw["status"] = "done"
            changed.append(rid)
    if changed:
        write_tasks_file(path, data)
    return changed
