# Manager Agent 与本地 CLI Worker 编排 开发计划

> 分支：`feat/python-backend-init`（PR [#1](https://github.com/PYmili/LittleQ/pull/1) 尚未合并，本次在其上继续提交）
> 基线：`c73374d`
> 状态：已合并（PR [#1](https://github.com/PYmili/LittleQ/pull/1)，merge commit `beb84c0`）
> 结果：[验收报告](../reports/manager-agent.md)

## 1. 目标

让小Q 真正能在电脑上工作：小Q 作为 **Manager Agent**，使用轻量框架 `pydantic-ai` 负责理解需求、拆解任务、调用工具；具体复杂任务交给本机已安装的 Agent CLI（当前接入 `claude`）在独立子进程中完成，小Q 负责任务派发、状态查询、等待、取消与结果汇总。

## 2. 范围

### 本次实现

- 依赖：`pydantic-ai-slim[openai]`（Manager Agent 的模型/工具/流式事件）+ `psutil`（子进程树取消与回收）
- `workers` 模块：
  - `WorkerSpec`（CLI Worker 定义：命令、参数模板、超时、说明）
  - `WorkerManager`（内存任务表：`delegate` / `status` / `wait` / `cancel` / `list_workers` / `cancel_session` / `cancel_all`；任务绑定 `session_id`、输出尾部截断、并发上限、超时、进程树终止、子进程环境剔除敏感变量）
  - 默认 Worker：检测本机 `claude` CLI 并生成非交互调用规格（`-p --output-format text --permission-mode acceptEdits --permission-prompts none --max-budget-usd 5 --no-session-persistence`，任务经 stdin 传入）
- `ManagerAgent`（实现 `AgentService`）：
  - 基于 `pydantic-ai` `Agent` + `OpenAIChatModel` + `OpenAICompatibleProvider`（复用现有 `LITTLEQ_AI_*` 配置）
  - 工具：`list_workers`（safe）、`delegate_task`（confirm，需用户确认后才会启动 Worker）、`task_status`（safe）、`wait_task`（safe）、`cancel_task`（safe）
  - 流式事件映射为协议事件：`state(thinking)`、`token`、`tool_call`、`confirm_request`（经确认回调）、`tool_result`、`state(idle)`、`done` / `error`
  - 按 `session_id` 维护会话消息历史（内存）
- WebSocket 确认流打通：`AgentService.chat` 增加确认回调；`Connection` 实现 `confirm_request` / `confirm_response` 的 pending future（按 `(session_id, call_id)` 隔离），用户拒绝时工具不执行；`cancel`/替换/断线/服务关闭清理该会话 Worker
- 配置：`LITTLEQ_AGENT_MODE`（`placeholder` / `manager`，默认 `placeholder`）、`LITTLEQ_WORKER_TIMEOUT_SECONDS`、`LITTLEQ_MAX_WORKER_TASKS`、`LITTLEQ_MAX_OUTPUT_CHARS`、`LITTLEQ_CLAUDE_PERMISSION_MODE`、`LITTLEQ_CLAUDE_MAX_BUDGET_USD`
- 依赖与文档同步：`pyproject.toml`、`uv.lock`、`.env.example`、`docs/tech-selection.md`、`README.md`、`AGENTS.md`、`docs/protocol.md`
- 测试：WorkerManager 生命周期（成功/失败/超时/取消/cwd 校验/并发上限/会话归属/环境隔离/UTF-8 校验）、ManagerAgent 事件映射与确认流（`FunctionModel` 驱动，不访问真实模型）、WS 确认流与取消/断线清理（批准/拒绝/跨会话错配/后台任务取消/断线终止 Worker）

### 不在本次范围

- 真实调用云端 LLM 的在线冒烟（无可用 Key；由注入的 `FunctionModel` 覆盖确定性路径）
- 真实启动 `claude` CLI 执行任务的冒烟（会消耗配额且不可控；测试用本地假 Worker 子进程覆盖进程生命周期，命令构造单测覆盖真实规格）
- 其他 CLI Worker（codex、gemini 等）与 Worker 配置界面
- 任务持久化、跨进程恢复、队列调度、流式输出增量推送（当前为完成后取输出尾部）
- 语音、长期记忆、情感更新（M2–M4）

## 3. 核心设计

### 3.1 工具与权限

| 工具 | 权限 | 说明 |
| --- | --- | --- |
| `list_workers` | safe | 列出可用 Worker 及说明 |
| `delegate_task(worker, task, cwd?)` | confirm | 用户确认后启动 CLI 子进程执行任务，返回 `task_id` |
| `task_status(task_id)` | safe | 查询任务状态与输出尾部 |
| `wait_task(task_id, timeout_seconds?)` | safe | 等待任务结束或超时（上限受配置约束） |
| `cancel_task(task_id)` | safe | 终止子进程树，标记为 `cancelled` |

- 权限由 ManagerAgent 的工具权限表声明，不信任模型自述；`delegate_task` 未获确认绝不启动进程。
- 状态机：`running → succeeded | failed | timed_out | cancelled`。

### 3.2 事件流

协议 v1 事件类型不变，确认流从占位变为真实使用：

```
state(thinking) → tool_call(delegate_task, permission=confirm)
  → confirm_request → confirm_response(approved)
  → tool_result(delegate_task) → tool_call(wait_task, permission=safe) → tool_result(...)
  → token* → state(idle) → done
```

- `confirm_request.call_id` 与对应 `tool_call.call_id` 一致（优先使用工具调用的 `tool_call_id`）。
- 用户拒绝：`tool_result.ok=false`，不启动子进程，允许模型向用户解释。

### 3.3 配置

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `LITTLEQ_AGENT_MODE` | `placeholder` | `manager` 时启用真实 Manager Agent |
| `LITTLEQ_WORKER_TIMEOUT_SECONDS` | `600` | 单个 Worker 任务默认超时 |
| `LITTLEQ_MAX_WORKER_TASKS` | `4` | 同时运行的任务上限 |
| `LITTLEQ_MAX_OUTPUT_CHARS` | `8000` | 任务输出尾部保留字符数 |
| `LITTLEQ_CLAUDE_PERMISSION_MODE` | `acceptEdits` | Claude Worker 权限模式（`acceptEdits`/`auto`/`bypassPermissions`/`manual`/`dontAsk`/`plan`） |
| `LITTLEQ_CLAUDE_MAX_BUDGET_USD` | `5` | Claude Worker 单任务预算上限（美元，`0` 不限制） |

## 4. 任务拆分

| 编号 | 任务 | 负责人 | 交付物 |
| --- | --- | --- | --- |
| M-A | 研究 pydantic-ai v2 / claude CLI 用法、写开发计划 | 主代理 | 本计划、依赖选型结论 |
| M-B | 添加轻量依赖并实现 `workers` 模块 + 测试 | 主代理（子代理审查） | `src/littleq/workers/**`、`tests/test_workers.py` |
| M-C | WebSocket 确认流 + 接口调整 | 主代理 | `server/ws.py`、`agent/service.py`、`tests/test_ws.py` |
| M-D | ManagerAgent（pydantic-ai）+ 事件映射 + 测试 | 主代理 | `src/littleq/agent/manager.py`、`tests/test_manager_agent.py` |
| M-E | 配置/工厂接入、文档同步 | 主代理 | `config.py`、`server/app.py`、`README.md`、`AGENTS.md`、`tech-selection.md` |
| M-F | 独立审查、修复复核、验收报告、提交推送 | 主代理 + 审查子代理 | 审查记录、`docs/reports/manager-agent.md` |

## 5. 测试 / 审查 / 验收

- 单元：WorkerManager（成功/失败/超时/取消/参数校验/并发上限/输出截断/会话归属/环境隔离）、命令构造（含 Windows `.cmd` 包装）
- 集成：真实子进程假 Worker 生命周期；`FunctionModel` 驱动 ManagerAgent 流式事件与工具调用；WS 确认批准/拒绝/跨会话错配/运行中 Worker 取消与断线清理
- 负例：未确认/无确认通道不启动 Worker；未知 Worker/任务；非法 cwd；并发超限；非法 UTF-8；参数校验失败与未知工具 `ok=false`；模型异常后清理 Worker
- 不涉及真实外部请求：`pydantic_ai.models.ALLOW_MODEL_REQUESTS = False` 在 `tests/conftest.py` 的 autouse fixture 中禁用真实模型请求
- 压测：不适用（本地单用户编排，无吞吐指标）；验收阶段执行 20 并发 WS 冒烟（结果见验收报告，未作为独立压测脚本入库）
- 独立审查：1 个未参与实现的子代理按后端/安全/协议维度审查 diff，修复后同一代理两次复核
- 既有失败基线：31 passed（上一次验收，无失败）；改后 62 passed

## 6. 验收标准

- [x] `pydantic-ai-slim[openai]` 与 `psutil` 加入依赖且 `uv sync` 成功
- [x] WorkerManager 全部单测通过，真实子进程假 Worker 可成功/失败的 delegate → wait → 结果汇总，可 cancel/timeout
- [x] ManagerAgent 使用 pydantic-ai，事件流映射符合协议；`delegate_task` 必须经确认回调批准才启动进程，拒绝不启动
- [x] WS `confirm_request` / `confirm_response` 端到端可用，按 `(session_id, call_id)` 隔离
- [x] `LITTLEQ_AGENT_MODE=manager` 时 `create_app` 构造 ManagerAgent；默认 `placeholder` 不破坏既有测试
- [x] `uv run ruff check .`、`uv run ruff format --check .`、`uv run pytest -q` 全部通过（62 passed）
- [x] 文档（README / AGENTS / tech-selection / protocol / .env.example）同步
- [x] 独立审查无遗留 blocker/major，提交并推送

## 7. 风险与回滚

| 风险 | 处理 |
| --- | --- |
| pydantic-ai 版本/API 与 Context7 文档有差异 | 安装后以实际包 API 为准并跑测试验证 |
| 子进程在 Windows 上无法直接执行 `claude.cmd` | 解析 `shutil.which` 结果，`.cmd/.bat` 用 `cmd.exe /c` 包装 |
| 取消/超时残留子进程树 | 使用 psutil 终止整棵进程树并 `wait()` 回收；测试中断言进程退出 |
| 用户未配置真实 API Key 时启用 manager | 默认 `placeholder`；文档说明切换要求；启动时不联网 |
| 真实 claude 调用不可控/消耗配额 | 本次不自动调用真实 claude；命令构造单测 + 假 Worker 子进程验证 |
| 回滚 | 本功能集中在新增模块与少量接口调整，可 revert 对应提交恢复 M0 行为 |
