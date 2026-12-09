# Agent Glance

![Agent Glance on iPhone](docs/assets/screenshot.png)

你的 agent 在 Task Master 里拆任务、推进度。Agent Glance 把任务当前的状态同步进 Apple Reminders，经 iCloud 出现在 iPhone 和 Apple Watch 上——人离开电脑，也知道干到哪了。

它不是新的 todo 系统。Task Master 里的 todo 是唯一事实源，Reminders 是一面只读的镜子：在提醒事项里改状态不会回写到 Task Master；同步发生在每次 Codex 会话开始和结束，不是逐秒直播。

**English:** Your agent breaks work down in Task Master. Agent Glance mirrors each task's current state into Apple Reminders, so progress reaches your iPhone and Watch through iCloud. Task Master stays the single source of truth; Reminders is read-only, synced at the start and end of each Codex session — not live. macOS only.

## 状态

当前为 v0.1.1，已实现并验证。仅支持 macOS。设计见：

- [PRD](docs/PRD.md)
- [项目计划书](docs/PROJECT_PLAN.md)

## 第一版做什么

- 从 Task Master 读取任务。
- 同步到 Apple Reminders 的**项目列表**：一个项目一个列表。
- 标题直接使用 Task Master 任务标题，不加 `TM-x` 前缀。
- pending 备注为空；非 pending 只写状态。中英文按任务文本自动判断。
- 根据优先级、复杂度线索和依赖关系设置到期提醒；任务从非 done 变 done 时只打勾一次，随后不同步。
- 由 Codex `SessionStart` 和 `Stop` hooks 自动触发。

## 第一版不做什么

- 不从 Reminders Inbox 派活。
- 不接 Backlog.md。
- 不让用户通过 Reminders 直接改任务状态。
- 不写 MCP server、不做常驻 daemon、不碰 EventKit。

## 依赖

- **macOS**。
- **Python 3.11+**（代码使用 `tomllib`）。
- **Node.js 18+**，仅用于自动安装 Task Master。
- **Task Master `0.43.1`** 的项目 todo 数据（`.taskmaster/tasks/tasks.json`）。缺失时安装脚本会先询问是否在本机安装；非交互环境需设置 `AGENTGLANCE_AUTO_INSTALL_TASKMASTER=1`。
- **RemCTL CLI**，负责 Apple Reminders 权限和读写。先安装 RemCTL：
  - https://github.com/viticci/remctl/releases
  - 安装后确认 `remctl doctor --for-agent --json` 正常
- **Codex hooks**，用于自动同步。

## 命令

```text
agentglance doctor
agentglance sync
```

## 使用

先 clone 到固定位置。hook 里写的是这个目录的绝对路径，装好后不要移动或删除它。

```bash
git clone https://github.com/cyb6649/agentglance.git ~/agentglance
```

然后 cd 到**你自己的、已经初始化 Task Master 的项目目录**，再运行安装脚本。不要在 clone 目录里跑：

```bash
cd /path/to/your/project
PYTHONPATH="$HOME/agentglance/src" python3 -m agentglance.cli doctor
bash "$HOME/agentglance/scripts/install.sh"
```

安装脚本会写 `agentglance.toml`，创建项目提醒事项列表，并把 `agentglance sync` 注册为 Codex `SessionStart` 和 `Stop` hooks。

安装的是一个**通用 hook**：它在任意 Codex 会话里运行，但只在当前目录存在 `agentglance.toml` 时同步。因此多个项目可以共存，不会互相覆盖。

重跑安装脚本不会覆盖已有的 `agentglance.toml`；要换列表名，用 `BOARD_LIST_NAME=新名字 bash scripts/install.sh`。

Codex 需要你在 `/hooks` 里信任新 hook；新会话开始生效。

卸载：

```bash
bash /path/to/agentglance/scripts/uninstall.sh
```

卸载只移除 hooks，不动提醒事项和任务数据。

## 测试

```bash
cd ~/agentglance
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
