from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from typing import Any

from .log import Logger, NULL_LOGGER


class RemCTLError(RuntimeError):
    pass


@dataclass
class Reminder:
    id: str
    title: str
    notes: str = ""
    completed: bool = False
    list_name: str = ""
    due: str = ""


class RemCTL:
    def __init__(self, binary: str = "remctl", timeout: int = 20, logger: Logger | None = None):
        self.binary = binary
        self.timeout = timeout
        self.log = logger or NULL_LOGGER

    def resolve(self) -> str:
        found = shutil.which(self.binary)
        if not found:
            raise RemCTLError(f"remctl not found on PATH: {self.binary}")
        return found

    def run(self, args: list[str], check: bool = True) -> dict[str, Any] | list[Any]:
        cmd = [self.resolve(), *args]
        try:
            result = subprocess.run(
                cmd,
                text=True,
                capture_output=True,
                timeout=self.timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise RemCTLError(f"remctl timed out: {' '.join(args)}") from exc
        if result.returncode != 0:
            if check:
                raise RemCTLError(f"remctl failed ({result.returncode}): {result.stderr.strip()}")
            self.log.log("warn", "remctl failed", args=" ".join(args), error=result.stderr.strip()[:200])
        stdout = result.stdout.strip()
        if not stdout and check:
            raise RemCTLError(f"remctl returned no JSON: {' '.join(args)}")
        if not stdout:
            return {}
        try:
            return json.loads(stdout)
        except json.JSONDecodeError as exc:
            if check:
                raise RemCTLError(f"remctl returned invalid JSON: {stdout[:200]}") from exc
            self.log.log("warn", "remctl invalid JSON", stdout=stdout[:200])
            return {}

    def lists(self) -> list[str]:
        data = self.run(["lists", "--json"])
        items = data.get("items", []) if isinstance(data, dict) else data
        out = []
        for item in items or []:
            if isinstance(item, dict):
                name = item.get("name") or item.get("title")
            else:
                name = str(item)
            if name:
                out.append(str(name))
        return out

    def ensure_list(self, name: str) -> None:
        if name in self.lists():
            return
        self.run(["list-create", name, "--json"])

    def show_list(self, name: str, include_completed: bool = False) -> list[Reminder]:
        args = ["show", name, "--json"]
        if include_completed:
            args.append("--completed")
        data = self.run(args)
        items = data.get("items", []) if isinstance(data, dict) else data
        return [self._to_reminder(item, name) for item in (items or []) if isinstance(item, dict)]

    def get(self, reminder_id: str) -> Reminder:
        # show/export drop notes; info keeps them, so pull reads through here.
        data = self.run(["info", str(reminder_id), "--json"])
        return self._to_reminder(data if isinstance(data, dict) else {}, "")

    def add(self, title: str, list_name: str, notes: str = "", due: str | None = None, alarm: str | None = None) -> Reminder:
        args = ["add", title, "--list", list_name, "--notes", notes, "--json"]
        if due:
            args.extend(["--due", due])
        if alarm:
            args.extend(["--alarm", alarm])
        data = self.run(args)
        return self._to_reminder(data if isinstance(data, dict) else {}, list_name)

    def edit(
        self,
        reminder_id: str,
        *,
        title: str | None = None,
        notes: str | None = None,
        due: str | None = None,
        alarm: str | None = None,
    ) -> None:
        args = ["edit", str(reminder_id), "--json"]
        if title is not None:
            args.extend(["--title", title])
        if notes is not None:
            args.extend(["--notes", notes])
        if due is not None:
            args.extend(["--due", due])
        if alarm is not None:
            args.extend(["--alarm", alarm])
        self.run(args)

    def mark_done(self, reminder_id: str) -> None:
        self.run(["done", str(reminder_id), "--json"], check=False)

    def mark_undone(self, reminder_id: str) -> None:
        self.run(["undone", str(reminder_id), "--json"], check=False)

    def delete(self, reminder_id: str) -> None:
        self.run(["delete", str(reminder_id), "--force", "--json"], check=False)

    @staticmethod
    def _to_reminder(item: dict[str, Any], list_name: str) -> Reminder:
        # add --json returns a UUID in `id` and the stable numeric id in
        # `numericId`; show/search/delete use the numeric id. Prefer it.
        rid = item.get("numericId") or item.get("id")
        if rid is None:
            rid = item.get("reminder_id") or item.get("external_id") or ""
        return Reminder(
            id=str(rid),
            title=str(item.get("title") or ""),
            notes=str(item.get("notes") or ""),
            completed=bool(item.get("completed")),
            list_name=str(item.get("list") or item.get("list_name") or list_name),
            due=str(item.get("dueDate") or item.get("due") or ""),
        )
