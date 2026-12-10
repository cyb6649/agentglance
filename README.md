# iCloud AI Todo

[![CI](https://github.com/cyb6649/icloud-ai-todo/actions/workflows/ci.yml/badge.svg)](https://github.com/cyb6649/icloud-ai-todo/actions/workflows/ci.yml)

![iCloud AI Todo on iPhone](docs/assets/screenshot.png)

Agent tasks in iCloud: see progress on iPhone, add work from your phone, get a nudge when a batch finishes.

Task Master stays the source of truth. Codex, Claude Code, or dsh do the work. iCloud AI Todo is the thin layer that makes the work visible and interruptible from Apple Reminders. It is not a new to-do app and not live sync.

macOS only. v0.9.0.

## What it does

- Reads tasks from a Task Master project.
- Syncs them into one Reminders list per project.
- Uses the task title as-is — no `TM-x` prefixes.
- Leaves notes empty for pending tasks; other tasks get just the status word, in Chinese or English to match the task text.
- Sets a due time from priority, text length, dependencies and release-related keywords.
- Can build one opt-in "Today" list across several Task Master projects, sorted by priority and due time (read-only view).
- Checks a reminder off once when a task turns done; nothing after that.
- A reminder you add to the project list yourself becomes a new task (your notes become its description). Completed reminders are left alone.
- That means the project list is shared: private reminders you keep in the same list get pulled into Task Master too. Give the tool its own list if that matters.
- Add a task mid-run and the Stop hook blocks the end of the turn, handing the new task to the agent so it keeps going instead of stopping. (Codex and Claude Code; dsh can only queue it for the next prompt.)
- Completion loop: when a task is really done, the agent should call `task-master set-status <id> done`; as a fallback, the Stop hook also accepts one explicit line `TASK_DONE: <id>` (or `TASK_DONE: 1,2`) in the final message and marks those existing unfinished tasks done before syncing. Natural-language "done" is never guessed.
- On a finished batch — two or more tasks done in one sync, or the whole project done — leaves one summary reminder in a separate list, rings once, and is removed after it has rung. Overnight runs ring at 09:00. The alert and hook message follow the tasks' language.
- Runs automatically from Codex or Claude Code `SessionStart` / `Stop` hooks, or from a dsh plugin.

## Details

One Reminders list per project mirrors that project's tasks. A reminder you add to the project list becomes a task on the next sync; checking one off does not write back. The optional read-only "Today" list collects active tasks across projects. A finished batch leaves one alert that rings once and clears itself. Completion is explicit: `task-master set-status <id> done` or a final-message line `TASK_DONE: <id>`. Natural-language "done" is never guessed.

## What it does not do

- No editing an existing task from Reminders: changing its title or checking it off does not write back.
- The global "Today" list is read-only: it never pulls tasks from there.
- No system Inbox support; add reminders to the project list instead.
- No Backlog.md integration.
- No MCP server, no daemon, no EventKit.

## Requirements

- macOS.
- Python 3.11+ (`tomllib`).
- Node.js 18+ — only needed if the installer has to add Task Master.
- Task Master 0.43.1 project data (`.taskmaster/tasks/tasks.json`). The installer asks before installing Task Master; non-interactive runs need `ICLOUD_AI_TODO_AUTO_INSTALL_TASKMASTER=1`.
- RemCTL CLI for Reminders access: https://github.com/viticci/remctl/releases — check that `remctl doctor --for-agent --json` works.
- Codex hooks, Claude Code hooks, or dsh for automatic sync.

## Install

Clone once to a stable path. Hooks store this absolute path, so don't move or delete it afterwards.

```bash
git clone https://github.com/cyb6649/icloud-ai-todo.git ~/icloud-ai-todo
```

Then `cd` into your own Task Master project — not the clone — and run the installer:

```bash
cd /path/to/your/project
PYTHONPATH="$HOME/icloud-ai-todo/src" python3 -m icloud_ai_todo.cli doctor
bash "$HOME/icloud-ai-todo/scripts/install.sh"
```

The installer writes `icloud-ai-todo.toml`, creates the Reminders list, and registers `python3 -m icloud_ai_todo.cli sync --optional` as Codex `SessionStart` and `Stop` hooks.

The hook is generic: it runs in every Codex session but syncs only where an `icloud-ai-todo.toml` exists, so multiple projects can coexist.

If `~/.claude` exists, the same installer also registers `SessionStart` and `Stop` hooks in `~/.claude/settings.json`. Other settings there are left alone.

Re-running keeps an existing `icloud-ai-todo.toml`. To pick another list name:

```bash
BOARD_LIST_NAME=my-project bash "$HOME/icloud-ai-todo/scripts/install.sh"
```

Trust the new hooks in `/hooks`; they take effect in the next session.

Uninstall:

```bash
bash ~/icloud-ai-todo/scripts/uninstall.sh
```

This removes the hooks only. Reminders and task data are untouched.

## dsh

dsh has no shell hooks; it takes a Cordis plugin. `integrations/dsh` is that plugin: it waits for a session to go quiet, then runs sync in that session's directory.

```bash
bash ~/icloud-ai-todo/scripts/install-dsh.sh            # most recent non-desktop profile
bash ~/icloud-ai-todo/scripts/install-dsh.sh desktop    # DeepSeekRuntime desktop app
```

Restart dsh afterwards. For the desktop app the script links the plugin into the profile and appends one entry to `cordis.patch.yml`; to remove it, delete that `icloud-ai-todo` entry and the `node_modules/icloud-ai-todo-dsh` link, then restart.

## Commands

```bash
PYTHONPATH="$HOME/icloud-ai-todo/src" python3 -m icloud_ai_todo.cli doctor
PYTHONPATH="$HOME/icloud-ai-todo/src" python3 -m icloud_ai_todo.cli sync
```

## Tests

```bash
cd ~/icloud-ai-todo
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## 中文说明

把 agent 在 Task Master 里的任务和状态送到 iCloud，iPhone 和 Apple Watch 上看得见、能派活、能被通知。它不另造一套待办：Task Master 是事实源，Codex / Claude Code / dsh 负责干活，iCloud AI Todo 负责让人看得见、插得进手。项目列表里新加的条目会变成任务（备注进任务描述），勾选完成不会回写；可选的「今日」列表会汇总多个项目，但只读。同步发生在会话开始和结束，不是实时。安装步骤同上。设计文档（中文）：[PRD](docs/PRD.md) · [项目计划书](docs/PROJECT_PLAN.md)。
