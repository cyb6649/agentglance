# iCloud AI Todo PRD

版本：v0.6  
日期：2026-12-09  
状态：v0.1 已实现并验证

## 1. 定义

一个本地开源薄层：把 agent 的任务状态放进 iCloud。人可以在 iPhone / Watch 上看进度、派活、收到完成通知。

Task Master 是事实源，Codex / Claude Code / dsh 负责干活，Apple Reminders 只是给人看的视图和新增任务的入口。它不是第二个任务系统。

## 2. 当前范围

### 2.1 做什么

- 每个 Task Master 项目对应一个 Reminders 列表。
- Task Master 的顶层任务直接同步为该列表里的普通提醒事项。
- 标题直接使用 Task Master 任务标题，不加 `TM-x` 前缀。
- pending 备注为空；非 pending 备注只写状态。
- 根据任务优先级自动设置提醒时间，并提前 15 分钟提醒。
- 任务从非 done 变 done 时打勾一次，之后 done 任务不参与同步。
- Codex `SessionStart` 和 `Stop` hook 自动触发同步。
- 只注册一个通用 hook；它只在当前目录有 `icloud-ai-todo.toml` 时同步，多个项目可共存。
- 任务对象里写回 reminder id、列表、同步时间和 due 时间。
- 可选的「今日」全局列表：从配置里的多个 Task Master 项目读取未完成任务，按优先级和 due 时间排序，只读投影到单独列表。
- 完成闭环只认显式动作：agent 调用 `task-master set-status <id> done`，或最终消息里写 `TASK_DONE: <id>`。不根据自然语言推断完成。

### 2.2 不做什么

- 不做 `Agent Done` 完成提醒列表。
- 不做真子任务投影。
- 不做里程碑/大目标层级。
- 不做 Backlog.md adapter。
- 不做 MCP server。
- 不做常驻 daemon、LaunchAgent、文件监听。
- 不从全局「今日」列表派活，不修改全局列表里的任务状态。
- 不强制安装 Task Master：缺失时先询问，非交互需显式允许。
- 不自己碰 EventKit；只使用 RemCTL CLI。

## 3. 用户流程

1. 在 Task Master 项目中新增/修改任务。
2. Codex 开会话或一轮结束时触发 `icloud-ai-todo sync`。
3. 桥接器读取项目 todo。
4. 按 reminder id 找到已有提醒；没有就新建。
5. 更新标题、备注、完成状态和提醒时间。
6. 把 reminder id 和 due 时间写回任务对象。

## 4. 项目与列表

- 每个项目一个 Reminders 列表。
- 列表名由安装时主动提供：
  ```bash
  BOARD_LIST_NAME="Agent 待办同步项目" bash scripts/install.sh
  ```
- 交互安装时会提示输入；直接回车使用 `Agent 待办同步项目`。
- 配置里 `board_list` 为空时，回退到项目目录名。

## 5. 显示规则

### 5.1 标题

直接使用 Task Master 任务标题：

```text
按项目拆分 Reminders 列表
实现 Agent Inbox 派活
发布到 GitHub 开源
```

身份不靠标题，靠任务对象里写回的 reminder id。

### 5.2 备注

一行：

```text
待处理 · 13:31
进行中 · 13:31
已完成 · 13:31
```

中文任务用中文状态，英文任务用英文状态。

### 5.3 自动语言

- 任务标题/描述/详情含中文字符 → 中文状态。
- 否则 → 英文状态。

## 6. 提醒时间

Task Master 0.43.1 没有 due/deadline 字段。桥接器按优先级生成默认时间，并写回任务对象：

| 优先级 | 默认提醒时间 |
|---|---|
| high | 今天 18:00；若已过，则下一个工作日 09:00 |
| medium | 下一个工作日 18:00 |
| low | 下周五 18:00 |

每条提醒提前 15 分钟。

写回后使用已保存时间，不再每次重算。

## 7. 状态映射

| Task Master 状态 | Reminders 表现 |
|---|---|
| pending | 未完成，备注 `待处理` / `pending` |
| in-progress | 未完成，备注 `进行中` / `in-progress` |
| deferred | 未完成，备注 `等待` / `deferred` |
| blocked | 未完成，备注 `阻塞` / `blocked` |
| done | 完成 |

## 8. 身份与重复

- 每个任务对象的 `reminder` 字段保存：
  - `list`
  - `id`
  - `synced_at`
  - `title_id`
  - `last_status`
  - `due_at`
- 不再从标题解析 `TM-x` 来查找。
- 如果 id 丢失且提醒找不到，会新建；这是已知边界。

## 9. 源任务消失

不做 STALE 标记。Reminders 中的旧提醒保留原样，由用户自行清理。

## 10. 失败策略

- 单项失败：写日志，继续同步其他任务。
- 全局失败：写日志 + 当前 Codex 会话一行短提示。
- 不拒绝 agent 继续工作。

## 11. 安装

安装脚本做：

1. 检查/初始化 Task Master。
   - 缺失时先询问；非交互需 `ICLOUD_AI_TODO_AUTO_INSTALL_TASKMASTER=1`。
2. 主动询问或提供 Reminders 列表名。
3. 写 `icloud-ai-todo.toml`。
4. 创建项目列表。
5. 注册 Codex `SessionStart` / `Stop` hooks。
   - 通用 hook，只在当前目录有 `icloud-ai-todo.toml` 时同步。
6. 跑一次初始同步。

Codex 需要用户手动 `/hooks` 信任新 hook。

## 12. 验收

- Task Master 3 个任务同步为项目列表里的 3 条提醒。
- 标题无 `TM-x` 前缀。
- 备注只有状态+时间。
- high/medium/low 有正确 due 时间和 15 分钟 alarm。
- 任务从非 done 变 done 时打勾一次，之后 done 任务不参与同步。
- 重复同步不重复创建。
- 15 个单元测试通过。
- 真实 Codex 新会话触发同步成功。

## 13. 后续阶段

只在当前版本稳定后再考虑：

- `Agent Inbox` 派活。
- Backlog.md adapter。
- 多项目配置界面。
