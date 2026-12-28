# Agent 模型请求上限与兜底 开发计划

> 分支：`feat/agent-usage-limits`
> 基线：`main @ cc8e7f5`
> 状态：已合并（PR [#7](https://github.com/PYmili/LittleQ/pull/7)，merge commit `d779e8a`）
> 结果：[验收报告](../reports/agent-usage-limits.md)

## 1. 目标

修复多步任务触发 pydantic-ai 默认 `UsageLimits(request_limit=50)` 报错的问题：LittleQ 的 Manager 与子 Agent 共享同一轮用量，50 次预算对多步编排过小，且命中后直接以 `internal_error` 结束、丢弃本轮已完成的工具进度。

本次为该上限提供显式配置，并在命中时给出可恢复的兜底行为。

## 2. 范围

- `Settings.agent_max_requests`（`LITTLEQ_AGENT_MAX_REQUESTS`，默认 `120`，必须 > 0），由工厂传入 `ManagerAgent(max_requests=...)`。
- Manager 每轮 `run_stream_events(..., usage_limits=UsageLimits(request_limit=max_requests))`；所有子 Agent 调用同时透传 `usage=ctx.usage` 与 `usage_limits=ctx.usage_limits`，共享同一轮预算，不再各自回落到默认 50。
- 子 Agent/安全审查命中上限时返回可读中文说明（安全审查继续 fail-closed）。
- Manager 命中上限时：用 `capture_run_messages()` 保存本轮已发生的消息到会话历史（保留工具进度，下一轮可回复“继续”接着做），以 `state(idle)` + `error(code="usage_limit_exceeded", message=中文指引)` 正常收尾并清理本轮 Worker。
- 文档同步：`.env.example`、`README.md`、`docs/interfaces.md`、`docs/protocol.md`、`docs/architecture.md`。

### 非目标

- 不改 WebSocket 字段结构、工具权限、Safety/确认门禁
- 不增加按 token/费用计费的限额配置
- 不改前端交互与桌面端仓库

## 3. 验收标准

- [x] 默认请求上限高于 50 且可通过环境变量覆盖，非法值（≤0）被拒绝
- [x] Manager 请求上限生效；子 Agent 共享同一预算而非各自 50 次
- [x] 命中上限：无 `done`，输出 `state(idle)` + `error(code="usage_limit_exceeded")`，中文消息含上限值与“继续”指引
- [x] 命中上限后会话历史保留本轮消息，下一轮模型能看到之前已执行的工具结果并继续完成
- [x] 子 Agent 命中上限返回可读中文错误；Safety 审查命中上限仍拒绝操作（fail-closed）
- [x] 既有测试全量通过，新增回归测试覆盖上述行为
- [x] 独立审查无遗留 blocker/major，验收报告完成

## 4. 风险与回滚

| 风险 | 处理 |
| --- | --- |
| 捕获消息与子 Agent 嵌套 run 相互污染 | 利用 pydantic-ai `capture_run_messages` 只捕获最内层首个 run 的语义，用测试验证子 Agent 不污染、历史含已执行工具返回 |
| 历史中残留未完成请求导致下一轮异常 | 通过 `run_stream_events` + `capture_run_messages` 实测中断尾部可恢复性，覆盖“继续”回归测试 |
| 命中上限时仍有运行中 Worker | 沿用现有 `finally` 的 `cancel_session` 清理，文档说明 |
| 回滚 | 改动集中在 config/manager/factory 与文档，可整体 revert |
