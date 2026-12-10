from __future__ import annotations

from datetime import datetime, timedelta

from .models import Task, normalize_status


def next_weekday(now: datetime) -> datetime:
    day = now + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def next_friday(now: datetime) -> datetime:
    day = now + timedelta(days=1)
    while day.weekday() != 4:
        day += timedelta(days=1)
    return day


def task_complexity(task: Task) -> int:
    score = 0
    text = " ".join([task.title, task.description, task.details]).lower()
    if len(text) > 300:
        score += 1
    if len(text) > 800:
        score += 1
    if len(task.dependencies or []) > 0:
        score += 1
    if "github" in text or "发布" in text or "release" in text:
        score += 1
    return score


def suggested_due(task: Task, now: datetime | None = None) -> datetime:
    now = now or datetime.now().astimezone()
    priority = (task.priority or "").lower()
    complexity = task_complexity(task)
    # Important + urgent: today; important but not urgent: tomorrow; else later.
    if priority == "high":
        return now.replace(hour=18, minute=0, second=0, microsecond=0)
    if priority == "medium":
        return next_weekday(now).replace(hour=18, minute=0, second=0, microsecond=0)
    if complexity >= 2:
        return next_weekday(now).replace(hour=18, minute=0, second=0, microsecond=0)
    return next_friday(now).replace(hour=18, minute=0, second=0, microsecond=0)


def due_arg(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M")


def alarm_arg(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M")


def alert_time(now: datetime | None = None) -> datetime:
    """When to ring for a finished batch: right away in the day, 09:00 otherwise."""
    now = now or datetime.now().astimezone()
    if 8 <= now.hour < 22:
        return now.replace(second=0, microsecond=0) + timedelta(minutes=1)
    morning = now.replace(hour=9, minute=0, second=0, microsecond=0)
    return morning if now.hour < 8 else morning + timedelta(days=1)
