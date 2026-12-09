from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class Task:
    id: str
    title: str
    status: str
    priority: str
    dependencies: list[str] | None = None
    description: str = ""
    details: str = ""
    reminder: dict[str, Any] | None = None


def detect_locale(text: str) -> str:
    """Return 'zh' when the text contains CJK characters, otherwise 'en'."""
    return "zh" if any("\u4e00" <= ch <= "\u9fff" for ch in str(text or "")) else "en"


def task_locale(task: "Task") -> str:
    return detect_locale(" ".join([task.title, task.description, task.details]))


def normalize_status(status: str) -> str:
    return str(status or "").strip().lower().replace("_", "-")


def is_done(status: str) -> bool:
    return normalize_status(status) == "done"
