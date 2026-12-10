# Agent Glance

[![CI](https://github.com/cyb6649/agentglance/actions/workflows/ci.yml/badge.svg)](https://github.com/cyb6649/agentglance/actions/workflows/ci.yml)

![Agent Glance on iPhone](docs/assets/screenshot.png)

Your agent breaks work down in Task Master. Agent Glance mirrors each task's current state into Apple Reminders, so progress reaches your iPhone and Apple Watch through iCloud — leave the desk and still know where things stand.

It is not another to-do app. Task Master stays the source of truth and Reminders is a mirror you can also write to: a reminder you add to the project list becomes a task on the next sync; checking one off does not write back. Sync runs at the start and end of each agent session — not live.

macOS only. v0.6.1.

## What it does

- Reads tasks from a Task Master project.
- Syncs them into one Reminders list per project.
- Uses the task title as-is — no `TM-x` prefixes.
- Leaves notes empty for pending tasks; other tasks get just the status word, in Chinese or English to match the task text.
- Sets a due time from priority, text length, dependencies and release-related keywords.
- Checks a reminder off once when a task turns done; nothing after that.
- A reminder you add to the project list yourself becomes a new task (your notes become its description). Completed reminders are left alone.
- That means the project list is shared: private reminders you keep in the same list get pulled into Task Master too. Give the tool its own list if that matters.
- Add a task mid-run and the Stop hook blocks the end of the turn, handing the new task to the agent so it keeps going instead of stopping. (Codex and Claude Code; dsh can only queue it for the next prompt.)
- On a finished batch — two or more tasks done in one sync, or the whole project done — leaves one summary reminder in a separate list, rings once, and is removed after it has rung. Overnight runs ring at 09:00. The alert and hook message follow the tasks' language.
- Runs automatically from Codex or Claude Code `SessionStart` / `Stop` hooks, or from a dsh plugin.

## What it does not do

- No editing an existing task from Reminders: changing its title or checking it off does not write back.
- No system Inbox support; add reminders to the project list instead.
- No Backlog.md integration.
- No MCP server, no daemon, no EventKit.

## Requirements

- macOS.
- Python 3.11+ (`tomllib`).
- Node.js 18+ — only needed if the installer has to add Task Master.
- Task Master 0.43.1 project data (`.taskmaster/tasks/tasks.json`). The installer asks before installing Task Master; non-interactive runs need `AGENTGLANCE_AUTO_INSTALL_TASKMASTER=1`.
- RemCTL CLI for Reminders access: https://github.com/viticci/remctl/releases — check that `remctl doctor --for-agent --json` works.
- Codex hooks, Claude Code hooks, or dsh for automatic sync.

## Install

Clone once to a stable path. Hooks store this absolute path, so don't move or delete it afterwards.

```bash
git clone https://github.com/cyb6649/agentglance.git ~/agentglance
```

Then `cd` into your own Task Master project — not the clone — and run the installer:

```bash
cd /path/to/your/project
PYTHONPATH="$HOME/agentglance/src" python3 -m agentglance.cli doctor
bash "$HOME/agentglance/scripts/install.sh"
```

The installer writes `agentglance.toml`, creates the Reminders list, and registers `python3 -m agentglance.cli sync --optional` as Codex `SessionStart` and `Stop` hooks.

The hook is generic: it runs in every Codex session but syncs only where an `agentglance.toml` exists, so multiple projects can coexist.

If `~/.claude` exists, the same installer also registers `SessionStart` and `Stop` hooks in `~/.claude/settings.json`. Other settings there are left alone.

Re-running keeps an existing `agentglance.toml`. To pick another list name:

```bash
BOARD_LIST_NAME=my-project bash "$HOME/agentglance/scripts/install.sh"
```

Trust the new hooks in `/hooks`; they take effect in the next session.

Uninstall:

```bash
bash ~/agentglance/scripts/uninstall.sh
```

This removes the hooks only. Reminders and task data are untouched.

## dsh

dsh has no shell hooks; it takes a Cordis plugin. `integrations/dsh` is that plugin: it waits for a session to go quiet, then runs sync in that session's directory.

```bash
bash ~/agentglance/scripts/install-dsh.sh            # most recent non-desktop profile
bash ~/agentglance/scripts/install-dsh.sh desktop    # DeepSeekRuntime desktop app
```

Restart dsh afterwards. For the desktop app the script links the plugin into the profile and appends one entry to `cordis.patch.yml`; to remove it, delete that `agentglance` entry and the `node_modules/agentglance-dsh` link, then restart.

## Commands

```bash
PYTHONPATH="$HOME/agentglance/src" python3 -m agentglance.cli doctor
PYTHONPATH="$HOME/agentglance/src" python3 -m agentglance.cli sync
```

## Tests

```bash
cd ~/agentglance
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## 中文说明

把 agent 在 Task Master 里的任务状态同步到 Apple Reminders，经 iCloud 出现在 iPhone 和 Apple Watch 上。Task Master 是唯一事实源，Reminders 是单向视图：在提醒事项里新加的条目会变成任务（备注进任务描述），勾选完成不会回写，不会改任务状态，同步发生在每次 Codex 会话开始和结束，不是实时。安装步骤同上。设计文档（中文）：[PRD](docs/PRD.md) · [项目计划书](docs/PROJECT_PLAN.md)。
