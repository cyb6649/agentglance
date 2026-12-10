from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


DEFAULT_CONFIG = {
    "taskmaster": {
        "project_root": ".",
        "tasks_file": ".taskmaster/tasks/tasks.json",
        "tag": "master",
    },
    "reminders": {
        "board_list": "",
        "remctl_bin": "remctl",
    },
    "sync": {
        "include_done": False,
        "pull": True,
    },
    "notify": {
        "enabled": True,
        "list": "iCloud AI Todo",
        "min_done": 2,
    },
    "global": {
        "enabled": False,
        "list": "iCloud AI Todo · 今日",
        "projects": [],
    },
}


@dataclass
class Config:
    project_root: Path
    tasks_file: Path
    tag: str
    board_list: str
    remctl_bin: str
    include_done: bool
    pull_enabled: bool = False
    notify_enabled: bool = False
    notify_list: str = "iCloud AI Todo"
    notify_min_done: int = 2
    global_enabled: bool = False
    global_list: str = "iCloud AI Todo · 今日"
    global_projects: list[str] | None = None


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def find_config(explicit: str | Path | None = None) -> Path | None:
    if explicit:
        return Path(explicit)
    cwd = Path.cwd()
    for candidate in (cwd / "icloud-ai-todo.toml", cwd / ".icloud-ai-todo" / "config.toml"):
        if candidate.exists():
            return candidate
    return None


def load_config(explicit: str | Path | None = None) -> Config:
    path = find_config(explicit)
    raw = dict(DEFAULT_CONFIG)
    if path:
        with path.open("rb") as fh:
            raw = _deep_merge(raw, tomllib.load(fh))
    tm = raw["taskmaster"]
    rem = raw["reminders"]
    sync = raw["sync"]
    root = Path(tm["project_root"]).expanduser().resolve()
    board_list = str(rem.get("board_list") or "").strip() or root.name
    tasks_file = Path(tm["tasks_file"])
    if not tasks_file.is_absolute():
        tasks_file = root / tasks_file
    return Config(
        project_root=root,
        tasks_file=tasks_file.resolve(),
        tag=str(tm["tag"]),
        board_list=board_list,
        remctl_bin=str(rem["remctl_bin"]),
        include_done=bool(sync.get("include_done", False)),
        pull_enabled=bool(sync.get("pull", True)),
        notify_enabled=bool(raw["notify"].get("enabled", True)),
        notify_list=str(raw["notify"].get("list") or "iCloud AI Todo"),
        notify_min_done=int(raw["notify"].get("min_done", 2)),
        global_enabled=bool(raw["global"].get("enabled", False)),
        global_list=str(raw["global"].get("list") or "iCloud AI Todo · 今日"),
        global_projects=[str(p) for p in (raw["global"].get("projects") or [])],
    )
