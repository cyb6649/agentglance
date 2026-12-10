# iCloud AI Todo 项目计划书

版本：v0.3  
日期：2026-12-09  
依据：`docs/PRD.md` v0.3  
状态：v0.1 已实现，进入收尾

## 1. 当前实现

- Task Master 项目 → 一个 Reminders 列表。
- 列表名安装时主动提供，默认 `Agent 待办同步项目`。
- Task Master 顶层任务 → 普通提醒事项。
- 标题 = Task Master 任务标题。
- pending 备注为空；非 pending 备注 = 状态。
- 根据优先级自动设置 due 时间 + 15 分钟 alarm。
- 任务从非 done 变 done 时打勾一次，之后 done 任务不参与同步。
- Codex `SessionStart` / `Stop` hook 自动同步。
- 只注册一个通用 hook；只在当前有 `icloud-ai-todo.toml` 的项目里同步。

## 2. 文件结构

```text
icloud-ai-todo/
  README.md
  LICENSE
  pyproject.toml
  config.example.toml
  docs/PRD.md
  docs/PROJECT_PLAN.md
  scripts/install.sh
  scripts/uninstall.sh
  src/icloud-ai-todo/
    cli.py
    config.py
    due.py
    log.py
    models.py
    notes.py
    remctl.py
    sync.py
    taskmaster.py
  tests/
    test_due.py
    test_models.py
    test_remctl.py
    test_sync.py
    test_taskmaster.py
```

## 3. 当前命令

```text
icloud-ai-todo doctor
icloud-ai-todo sync
（卸载是 scripts/uninstall.sh，不是子命令）
```

## 4. 已完成阶段

### Phase 0：准备

- README / LICENSE / pyproject / 配置示例。
- PRD / 项目计划书。

### Phase 1：Task Master 读路径

- 配置读取。
- 任务模型。
- 状态映射。
- 自动中英。
- 任务 ID 字符串化。

### Phase 2：RemCTL adapter

- lists / show / add / edit / done / undone / delete。
- add/edit 支持 due 和 alarm。
- JSON 解析和错误日志。

### Phase 3：同步引擎

- 新增/更新/完成。
- reminder id 写回任务对象。
- 无 STALE 标记。
- 重复同步不重复创建。

### Phase 4：提醒时间

- 按优先级生成 due。
- 提前 15 分钟 alarm。
- due 写回任务对象。

### Phase 5：安装与卸载

- 自动初始化 Task Master。
- 缺失 Task Master 时先询问；非交互需显式允许。
- 主动提供 Reminders 列表名。
- 注册/移除 Codex hooks。
- 备份 hooks.json / config.toml。

### Phase 6：验证

- 15 个单元测试通过。
- 真实 Reminders 集成验证通过。
- 当前项目手机端验证通过。
- Codex hook 自动触发验证通过。

## 5. 收尾任务

### 5.1 文档

- PRD / 项目计划已对齐当前版本。
- README 已对齐当前版本。

### 5.2 清理

- 旧 `Agent Board` / `Agent Done` 列表可保留或手动删除；代码不再使用。
- 当前 `Agent 待办同步项目` 列表是唯一使用中的项目列表。

### 5.3 开源

发布前检查清单：

- `README.md` 安装、信任 hook、卸载说明完整。
- `LICENSE` 存在。
- `config.example.toml` 无失效字段。
- `scripts/install.sh` 支持 `BOARD_LIST_NAME`。
- `scripts/uninstall.sh` 只移除 hooks，不删用户数据。
- `tests/` 35 个测试通过。
- 首次提交信息清晰。

## 6. 明确不做

- `Agent Done` 完成提醒列表。
- 真子任务投影。
- 大目标/里程碑层级。
- `Agent Inbox` 派活。
- Backlog.md adapter。
- MCP server。
- LaunchAgent / 常驻 watch。
- GUI / 网站 / 自动发布。

## 7. 风险

| 风险 | 对策 |
|---|---|
| Task Master 升级改变任务结构 | 冻结 0.43.1 |
| RemCTL CLI 参数变化 | adapter 集中封装 |
| 用户手改 Reminders 投影 | README 说明 Reminders 是视图 |
| reminder id 丢失后可能重建 | 已知边界 |
| 用户直接改 Reminders 状态 | 只读视图，文档明确不要手改 |
| due 策略不合口味 | 修改 due.py 后重新生成任务即可 |

## 8. 完成定义

当前版本完成 = PRD 第 12 节验收全部通过。
