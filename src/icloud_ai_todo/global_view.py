from __future__ import annotations

from pathlib import Path

from .due import due_arg, suggested_due
from .models import Task, is_done, normalize_status
from .notes import task_notes
from .taskmaster import read_tasks_file


def global_items(projects: list[str], tag: str) -> list[tuple[str, Task, str]]:
    """Collect active tasks from configured Task Master projects."""
    items: list[tuple[str, Task, str]] = []
    for raw in projects:
        root = Path(raw).expanduser()
        tasks_file = root / ".taskmaster" / "tasks" / "tasks.json"
        if not tasks_file.exists():
            continue
        try:
            _, tasks = read_tasks_file(tasks_file, tag)
        except Exception:
            continue
        name = root.name
        for task in tasks:
            if is_done(task.status):
                continue
            items.append((name, task, due_arg(suggested_due(task))))
    priority = {"high": 0, "medium": 1, "low": 2}
    items.sort(key=lambda item: (priority.get(normalize_status(item[1].priority), 9), item[2], item[1].title))
    return items


def item_title(project: str, task: Task) -> str:
    return f"{project}: {task.title}"


def item_notes(project: str, task: Task) -> str:
    notes = task_notes(task)
    return f"{project} · {notes}" if notes else project
