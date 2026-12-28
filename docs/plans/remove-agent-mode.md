# 移除 Agent Mode（Manager 始终作为大脑）开发计划

> 分支：`refactor/remove-agent-mode`
> 基线：`main @ d8f8bdf`（211 passed）
> 状态：已合并（PR [#5](https://github.com/PYmili/LittleQ/pull/5)，merge commit `8424c4c`）
> 结果：[验收报告](../reports/remove-agent-mode.md)

## 1. 目标

取消 `LITTLEQ_AGENT_MODE`（`placeholder` / `manager`）概念。小Q 始终以 **Manager Agent 作为大脑**运行，由 Manager 根据用户需求自行调度 Emotion / Identity / Safety / Plan / Developer 子 Agent 与本机 CLI Worker；不再由用户手动选择或切换 Agent 模式。

## 2. 范围

### 本次实现

- `Settings` 移除 `agent_mode` 字段；`.env` / `.env.example` 移除 `LITTLEQ_AGENT_MODE`
- `create_agent(settings)` 始终构造 `ManagerAgent`（完整多 Agent 团队 + 工具 + MCP）；缺少有效 `LITTLEQ_AI_API_KEY` 时启动即报明确错误
- 移除运行期 `PlaceholderAgent` 及占位回复；测试用协议桩放到 `tests/conftest.py`（仅测试替身，不进入运行时代码）
- 更新测试：工厂测试只验证 ManagerAgent 与 Key 校验；调整依赖默认 `create_app(settings)` 的测试使用测试桩
- 文档同步：README、AGENTS、docs/prompts.md、.env.example
- 独立审查 1 个（标准变更）并更新验证证据

### 不在本次范围

- 新增/修改 WebSocket 协议 v1
- 前端 Agent 选择 UI（本就不应存在，具体调度由 Manager 决定）
- 模型/子 Agent 热加载

## 3. 验收标准

- [x] 代码与文档中不再出现 `LITTLEQ_AGENT_MODE` / `agent_mode` / 运行期 `PlaceholderAgent`
- [x] `create_agent(settings)` 始终返回 `ManagerAgent`；缺少有效 Key 抛出 `ValueError`
- [x] 默认配置 `create_app` 在无 Key 时明确失败；测试通过注入测试桩覆盖协议/静态页面测试
- [x] `.venv/Scripts/python.exe -m pytest -q`、`ruff check`、`ruff format --check` 全部通过
- [x] 独立审查无遗留 blocker/major
- [x] README / AGENTS / docs/prompts.md / .env.example 同步

## 4. 风险与回滚

| 风险 | 处理 |
| --- | --- |
| 用户未配置 API Key 时启动失败（此前默认占位模式可启动） | 启动错误信息明确指向 `LITTLEQ_AI_API_KEY`；README 说明 |
| 测试依赖 placeholder 事件序列 | conftest 提供测试专用协议桩，保持原事件断言 |
| 回滚 | 本改动集中在配置、工厂、测试与文档，可 revert 恢复 |
