from __future__ import annotations

import argparse
import json
import shutil
import sys

from . import __version__
from .config import find_config, load_config
from .log import Logger
from .remctl import RemCTL, RemCTLError
from .sync import Syncer


def _logger(config) -> Logger:
    log_path = config.project_root / ".agentglance" / "sync.log"
    return Logger(log_path)


def cmd_doctor(args) -> int:
    config = load_config(args.config)
    problems = []
    if not config.tasks_file.exists():
        problems.append(f"missing tasks file: {config.tasks_file}")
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
        remctl = RemCTL(config.remctl_bin, logger=logger)
        syncer = Syncer(config, remctl, logger)
        stats = syncer.sync()
        print(json.dumps(stats, ensure_ascii=False))
        return 0
    except (RemCTLError, OSError, ValueError) as exc:
        logger.log("error", "sync failed", error=str(exc))
        print(f"agentglance: sync failed: {exc}", file=sys.stderr)
        return 1


def cmd_install(args) -> int:
    config = load_config(args.config)
    logger = _logger(config)
    remctl = RemCTL(config.remctl_bin, logger=logger)
    try:
        remctl.ensure_list(config.board_list)
    except RemCTLError as exc:
        logger.log("error", "install failed", error=str(exc))
        print(f"agentglance: install failed: {exc}", file=sys.stderr)
        return 1
    print("reminder lists ready")
    print("Codex hook registration is handled by scripts/install.sh")
    return 0


def cmd_uninstall(args) -> int:
    print("Codex hook removal is handled by scripts/uninstall.sh")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentglance", description="Agent Glance: Task Master to iCloud Reminders")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--config", help="path to agentglance.toml")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor").set_defaults(func=cmd_doctor)
    sync = sub.add_parser("sync")
    sync.add_argument("--optional", action="store_true", help="no-op when no agentglance.toml is present")
    sync.set_defaults(func=cmd_sync)
    sub.add_parser("install").set_defaults(func=cmd_install)
    sub.add_parser("uninstall").set_defaults(func=cmd_uninstall)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
