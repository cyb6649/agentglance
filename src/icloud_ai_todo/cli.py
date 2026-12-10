from __future__ import annotations

import argparse
import json
import shutil
import sys

from . import __version__
from .config import find_config, load_config
from .done_marker import parse_done_ids
from .log import Logger
from .models import detect_locale
from .remctl import RemCTL, RemCTLError
from .sync import Syncer
from .taskmaster import mark_tasks_done


def _logger(config) -> Logger:
    log_path = config.project_root / ".icloud-ai-todo" / "sync.log"
    return Logger(log_path)


def cmd_doctor(args) -> int:
    config = load_config(args.config)
    problems = []
    if not config.tasks_file.exists():
        problems.append(f"missing tasks file: {config.tasks_file}")
    else:
        try:
            json.loads(config.tasks_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            problems.append(f"invalid tasks file: {exc}")
    if not shutil.which(config.remctl_bin):
        problems.append(f"missing remctl: {config.remctl_bin}")
    print(json.dumps({
        "ok": not problems,
        "version": __version__,
        "tasks_file": str(config.tasks_file),
        "remctl": config.remctl_bin,
        "board_list": config.board_list,
        "problems": problems,
    }, ensure_ascii=False, indent=2))
    return 0 if not problems else 1


def cmd_sync(args) -> int:
    if args.config is None and find_config() is None and getattr(args, "optional", False):
        return 0
    config = load_config(args.config)
    logger = _logger(config)
    try:
        if not config.tasks_file.exists():
            raise FileNotFoundError(f"missing tasks file: {config.tasks_file}")
        if getattr(args, "hook", False):
            try:
                payload = json.loads(sys.stdin.read() or "{}") or {}
            except json.JSONDecodeError:
                payload = {}
            if not bool(payload.get("stop_hook_active")):
                changed = mark_tasks_done(
                    config.tasks_file,
                    config.tag,
                    parse_done_ids(payload.get("last_assistant_message")),
                )
                if changed:
                    logger.log("info", "marked tasks done", ids=",".join(changed))
        else:
            payload = {}
        remctl = RemCTL(config.remctl_bin, logger=logger)
        syncer = Syncer(config, remctl, logger)
        stats = syncer.sync()
        if getattr(args, "hook", False):
            decision = hook_decision(syncer.last_pulled, bool(payload.get("stop_hook_active")))
            if decision:
                print(json.dumps(decision, ensure_ascii=False))
            return 0
        print(json.dumps(stats, ensure_ascii=False))
        return 0
    except (RemCTLError, OSError, ValueError) as exc:
        logger.log("error", "sync failed", error=str(exc))
        print(f"icloud-ai-todo: sync failed: {exc}", file=sys.stderr)
        return 1


def hook_decision(pulled: list[str], stop_hook_active: bool) -> dict | None:
    """Keep the agent going when Reminders delivered new work mid-session."""
    if not pulled or stop_hook_active:
        return None
    names = "、".join(pulled[:5])
    if detect_locale(" ".join(pulled)) == "zh":
        reason = f"提醒事项里新派了 {len(pulled)} 个任务：{names}。已同步进任务列表，请接着推进它们。"
    else:
        reason = f"{len(pulled)} new task(s) from Reminders: {', '.join(pulled[:5])}. Continue with them."
    return {
        "decision": "block",
        "reason": reason,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="icloud-ai-todo", description="iCloud AI Todo: Task Master to iCloud Reminders")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--config", help="path to icloud-ai-todo.toml")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor").set_defaults(func=cmd_doctor)
    sync = sub.add_parser("sync")
    sync.add_argument("--optional", action="store_true", help="no-op when no icloud-ai-todo.toml is present")
    sync.add_argument("--hook", action="store_true", help="Stop-hook mode: block stopping when new tasks arrived")
    sync.set_defaults(func=cmd_sync)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
