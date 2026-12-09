from __future__ import annotations

from .models import Task, normalize_status, task_locale

STATUS_ZH = {
    "pending": "待处理",
    "in-progress": "进行中",
    "deferred": "等待",
    "blocked": "阻塞",
    "done": "已完成",
    "review": "复核",
    "cancelled": "取消",
}


def task_notes(task: Task) -> str:
    locale = task_locale(task)
    status = normalize_status(task.status)
    if status == "pending":
        return ""
    return STATUS_ZH.get(status, task.status) if locale == "zh" else task.status


