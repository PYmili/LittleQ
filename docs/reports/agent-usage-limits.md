# Agent 模型请求上限与兜底 验收报告

- 日期：2026-12-28
- 分支：`feat/agent-usage-limits`（基线 `main @ cc8e7f5`，提交 `fd488a8`、`3117fee`、`55e6b80`、`f2d4ad2`；状态：已合并，PR [#7](https://github.com/PYmili/LittleQ/pull/7)，merge commit `d779e8a`）
- 开发计划：[agent-usage-limits.md](../plans/agent-usage-limits.md)

## 问题根因

pydantic-ai 每次 `run` 的 `UsageLimits` 默认 `request_limit=50`。LittleQ 的 Manager 与全部子 Agent（Emotion / Identity / Safety / Plan / Developer）使用同一份 `usage=ctx.usage`，但从未显式传 `usage_limits`，因此：

1. Manager 单轮请求预算被限制在 50 次；
2. 子 Agent 继承共享用量后也按默认 50 检查，多步任务（尤其 Developer 工具循环 + Safety 复核）很快触顶；
3. 触顶后直接抛 `UsageLimitExceeded`，Manager 以 `internal_error` 结束且丢弃本轮已经执行过的消息历史，用户只能看到 pydantic-ai 的英文原始报错。

## 改动内容

- `src/littleq/config.py`：新增 `Settings.agent_max_requests`（`LITTLEQ_AGENT_MAX_REQUESTS`，默认 `120`，`gt=0`）。
- `src/littleq/agent/factory.py`：`create_manager_agent` 透传 `max_requests=settings.agent_max_requests`。
- `src/littleq/agent/manager.py`
  - 默认上限统一来自 `littleq.config.DEFAULT_AGENT_MAX_REQUESTS = 120`，新增 `ERROR_USAGE_LIMIT_EXCEEDED = "usage_limit_exceeded"` 与中文上限提示 `_usage_limit_message()`。
  - `ManagerAgent` 增加 `max_requests` 参数并校验 `> 0`；每轮 `run_stream_events(..., usage_limits=UsageLimits(request_limit=self._max_requests))`。
  - 所有子 Agent 调用（Emotion / Identity / Safety / Plan / Developer）同时透传 `usage_limits=ctx.usage_limits`，与 Manager 共享同一轮预算，按轮重新计数。
  - `capture_run_messages()` 包裹 Manager 本轮运行；命中 `UsageLimitExceeded` 时把已发生的消息（含已执行工具结果）保存到会话历史，再以 `state(idle)` + `error(code="usage_limit_exceeded", message=中文指引)` 收尾；下一轮可回复“继续”接着做。
  - 子 Agent 命中上限返回 `{ok:false, error:"usage_limit_exceeded", summary:中文指引}`；`_review_safety` 要求显式传入 `usage` 与 `usage_limits`，命中上限返回拒绝（fail-closed，不请求用户确认、不执行操作）。
  - `_EventChannel.fail(code, message)` 支持区分错误码；通用异常仍为 `internal_error`。
- 文档同步：`.env.example`、`README.md`、`docs/interfaces.md`、`docs/protocol.md`、`docs/architecture.md`（协议仅新增 `error.code` 枚举值，无字段结构变化）。
- 测试：`tests/test_agent_team.py` 新增 6 条、`tests/test_config.py` 新增 1 条、`tests/test_manager_agent.py` 扩展工厂断言。

## 验证证据

- `.venv/Scripts/python.exe -m pytest -q` → **218 passed**（基线 211 passed；新增 7 条用例，扩展 1 条）
- `.venv/Scripts/ruff.exe check .` → **All checks passed!**
- `.venv/Scripts/ruff.exe format --check src tests` → **53 files already formatted**
- 说明：`.venv/Scripts/ruff.exe format --check .` 会因基线 `docs/interfaces.md` 中已有 Python 代码块格式（PR #6 后文档整理引入）报需重排；该问题在 `cc8e7f5` 基线即存在，本次仅做必要文档行更新，未整篇重排以免产生无关 diff。
- 新增测试覆盖：
  - 命中上限时无 `done`，输出 `state(idle)` + `error(code="usage_limit_exceeded")`，中文消息含上限数字与“继续”指引，不含 pydantic 英文原始提示；
  - 命中上限后历史保留，下一轮“继续”能直接看到上一轮已完成工具返回并完成回复；
  - Manager 与子 Agent 共享同一预算（`max_requests=2` 时 Manager 1 次 + Emotion 1 次后触顶）；
  - 子 Agent 按 Manager 的 `max_requests=1` 触顶并返回中文工具错误，不回落默认 50；
  - 嵌套子 Agent 消息不污染 Manager 捕获历史；
  - Safety 审查触顶时 `delegate_task` 不请求确认、不启动 Worker；Developer 内部嵌套 Safety 审查触顶时 `write_file` 不请求确认、不执行；
  - 配置默认 120、环境变量覆盖、非法值 ≤0 被拒绝；`ManagerAgent(max_requests=0)` 抛 `ValueError`；工厂透传配置。
- 未运行项：
  - 压测：本次为请求预算与错误兜底逻辑，不涉及吞吐/并发性能目标，以并发单测与事件序列测试替代；
  - UI 验收：未改前端；网页端 `handleError` 已通用展示 `error.code` / `message`，无需改动；
  - 真实 LLM 在线联调：未在自动化测试中调用真实模型（使用 `FunctionModel` 驱动确定性的多步/嵌套流程）。

## 独立审查

- 独立只读审查（未参与实现）结论：**可合并，无 blocker / 无 major**。核对了 pydantic-ai 2.84.0 的 `capture_run_messages`、`UsageLimits`、`RequestReservation`、`RunContext` 实现与新增测试，确认共享预算、按轮计数、历史捕获/恢复、Worker 清理与 Safety fail-closed 行为符合预期。
- 审查提出的 minor 已处理：
  1. `docs/interfaces.md` §5 汇总表补充“达到模型请求上限 → `usage_limit_exceeded`”行；
  2. 提交验收报告并同步 `docs/README.md` 历史记录表；
  3. `_review_safety` 将 `usage` 与 `usage_limits` 改为必填关键字参数，消除回落到默认 50 的可能；
  4. 上限提示与文档示例补充“并重启服务后重试”；
  5. 默认值统一为 `config.DEFAULT_AGENT_MAX_REQUESTS` 单一常量，并在配置测试中断言；
  6. 新增 Developer 内部嵌套 Safety 审查触顶的 fail-closed 回归测试。
- 修复后复核（同一审查代理，只读 `git show 55e6b80`）：**无剩余 blocker/major，未引入新问题，结论可合并**；复跑 `pytest -q` → 218 passed、`ruff check .` 通过。

## 已知限制

- 请求上限按“用户轮次”共享计数：一次超长多步任务触顶后会暂停，需要用户回复“继续”（新一轮重新计数）或调大 `LITTLEQ_AGENT_MAX_REQUESTS` 后重启服务。
- 触顶时服务端会取消该会话本轮仍运行的 CLI Worker 任务（沿用既有失败清理语义）。
- 会话历史仍为进程内存态，服务重启后不保留。
