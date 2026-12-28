# Manager Agent 与本地 CLI Worker 编排 验收报告

- 日期：2026-12-28
- 分支：`feat/python-backend-init`（基线 `c73374d`，功能提交 `eea2142`、文档 `af785dd`、审查修复 `93f2aa5` / `5bdfbb7`）
- 环境：Windows 11；Python 3.12.16（uv 管理）；uv 0.13.6；pydantic-ai-slim 2.84.0；psutil 7.2.2；本地服务端口 18769 / 18770（冒烟）
- 设计规格：[开发计划](../plans/manager-agent.md) · [技术选型](../tech-selection.md) · [协议 v1](../protocol.md)

## 功能验收

| 项目 | 结果 | 证据 |
| --- | --- | --- |
| 轻量依赖接入 | 通过 | `pyproject.toml` / `uv.lock`：`pydantic-ai-slim[openai]` 2.84.0、`psutil` 7.2.2（openai 3.76.1 为传递依赖），`uv sync` 成功 |
| WorkerManager 生命周期 | 通过 | 真实假 Worker 子进程：`delegate → wait` 成功（参数/stdio 两种传参）、非 0 退出捕获 stderr、超时 `timed_out`、取消终止进程（psutil 校验 PID 消失）、并发上限、cwd 校验、输出尾部截断 |
| ManagerAgent（pydantic-ai）工具与事件映射 | 通过 | `FunctionModel` 驱动：`list_workers` / `delegate_task` / `wait_task` / `task_status` 事件序列、permission 值、`token` 流式、`ToolResult` 解析 |
| 确认流安全 | 通过 | 拒绝确认与无确认通道时不启动 Worker；WS `confirm_request` 挂起、`confirm_response` 恢复、跨会话错配忽略、等待确认时 `cancel` 中止；`call_id` 与 `tool_call` 一致 |
| 取消/断线清理运行中的 Worker | 通过 | WS `cancel` 与连接断开均终止运行中的 Worker 进程（轮询 PID 确认消失，`active_count()==0`） |
| 工具失败真值 | 通过 | 参数校验失败（`outcome=retried`）与未知工具映射 `tool_result.ok=false`；`_summarize_tool_result` 单测覆盖失败/拒绝 |
| Worker 环境隔离 | 通过 | 子进程环境剔除 `LITTLEQ_*` 与 `GITHUB_TOKEN`，假 Worker 实测输出 `LITTLEQ=no`、`GITHUB=no` |
| 会话隔离与串行 | 通过 | 任务绑定 `session_id`，跨会话 `status/wait/cancel` 返回 not found；同会话 `ManagerAgent` 使用 `asyncio.Lock` 串行 |
| 配置与工厂 | 通过 | `LITTLEQ_AGENT_MODE`（默认 `placeholder`）、Worker 超时/并发/输出上限、`LITTLEQ_CLAUDE_PERMISSION_MODE`、`LITTLEQ_CLAUDE_MAX_BUDGET_USD`；manager 模式占位 Key 被拒绝 |
| 真实服务 manager 模式启动 | 通过 | 端口 18769，`sk-test` 占位 Key：`/health` 正常、WS `ready`、`ping→pong`，未发起模型请求 |
| 文档同步 | 通过 | README / AGENTS / tech-selection / protocol / .env.example 与实现一致 |

## 测试与压测

- `uv run ruff check .` → All checks passed
- `uv run ruff format --check .` → 42 files already formatted
- `uv run pytest -q` → **62 passed**（3.22s；无 warning）
- 真实子进程验证：Worker 生命周期测试运行真实 Python 假 Worker（非 mock subprocess），含超时/取消/环境隔离/输出截断
- 真实模型 / 真实 `claude` CLI 调用：**未运行**（无可用模型 Key；真实 `claude` 调用会消耗配额且不可控）。替代证据：`FunctionModel` 驱动完整工具与确认事件流、命令构造单测验证 `cmd.exe /c claude.CMD -p ... --permission-mode acceptEdits --permission-prompts none --max-budget-usd 5`，并依据 Tavily 核实 `echo prompt | claude -p` 的 stdin 用法
- 既有失败基线：上轮 31 passed 无失败；本轮 62 passed
- 并发冒烟（端口 18770，placeholder 模式）：20 个并发 WS 连接各自 `ready → ping → chat → done`，**20/20 完成，0 错误**，总耗时 0.06s，p50 27ms，p95 28ms，max 50ms
- 压测：未运行独立压测（本地单用户管理场景，无吞吐 SLA）；以并发冒烟作为替代证据

## 独立审查

- 审查代理：1 个独立子代理（未参与实现），只读审查 `eda617d..af785dd`；修复后由同一代理复核。
- 初次发现：blocker 0 / major 5 / minor 6 / nit 3。
- 主要发现与修复（提交 `93f2aa5`）：
  - major 1 WS `cancel`/断线不终止已启动 Worker 且取消轮次丢失 `task_id` → 任务绑定 `session_id`，`cancel`/断线/应用关闭调用 `cancel_session`/`shutdown` 终止该会话运行中的 Worker；补取消/断线测试
  - major 2 `_run` 未捕获通用异常导致永久 `running` 与进程泄漏 → 增加异常兜底、UTF-8 校验、spawn 前/后取消竞态处理、finally 兜底终止进程、消费 runner 异常
  - major 3 `terminate_process_tree` 竞态与阻塞事件循环 → 全程容错 `NoSuchProcess/AccessDenied`，`psutil.wait_procs` 放入 `asyncio.to_thread`
  - major 4 工具参数校验失败/未知工具误报 `ok=true` → 以 `ToolReturnPart.outcome` 判定，提取可读错误摘要；补单测与事件流测试
  - major 5 Claude Worker 权限能力与文档不符、无预算上限 → 增加 `--permission-prompts none`、`--max-budget-usd 5`（可配置 0 关闭），权限模式可配置，修正描述与文档
  - minor：取消/等待工具状态语义、确认描述使用解析后的绝对 cwd 与任务摘要、Worker 环境变量剔除敏感项、任务记录上限 100 与 16 位 task_id、同会话锁串行、全局模型开关移入 conftest autouse fixture、文档状态同步
- 第一次复核（`93f2aa5` 后）：确认前述 5 条 major 已修复，但指出 2 条剩余 major——① 空闲会话（上轮已 `done`、Worker 仍在后台）的 `cancel` 不终止 Worker；② 取消发生在事件发送暂停点或 Manager 异常结束时不清理 Worker、`task_id` 丢失 → 修复（`5bdfbb7`）：WS `cancel`/替换轮次统一 `_close_session_workers`；`ManagerAgent.chat` 用 `completed` 标志在 `finally` 中未完成即 `cancel_session`；`terminate_process_tree` 的 `proc.wait()` 加超时；补 3 个回归测试（后台任务取消、生成器提前关闭、模型异常后清理）
- 最终复核（`5bdfbb7` 后）：**无剩余 blocker / major，修复验证通过**；62 passed、ruff 通过、无残留测试 Worker 进程
- 最终复核非阻断 caveat：极端情况下 terminate/kill 均失败时进程可能仍存活且无告警日志；多连接共享同一 `session_id` 时断线清理按会话粒度可能影响另一连接的后台 Worker（单桌面端单连接不触发）；正常完成轮次后有意保留后台 Worker；应用 lifespan `shutdown()` 路径无专门测试；会话历史内存未裁剪（M2）

## 未验证 / 限制

- 真实 LLM 在线流式与真实 `claude` CLI 任务未在本机实测；`OpenAIChatModel` 与 DeepSeek 等兼容接口的实际流式/工具调用行为需配置真实 Key 后验证
- Claude Worker 使用 `--output-format text`：权限被自动拒绝时进程可能仍以 0 退出，当前无法区分“权限拒绝”与“任务完成”；后续可切 `--output-format json` 解析 `is_error` / `permission_denials`
- 默认权限模式 `acceptEdits` 会自动批准文件编辑，需要额外授权的命令会被自动拒绝（不阻塞）；如确需放开可配置 `LITTLEQ_CLAUDE_PERMISSION_MODE=bypassPermissions`（安全风险需用户自行确认）
- Worker 输出通过 `communicate()` 全量读入后再截断尾部，超大输出仍有内存峰值风险（任务场景预计输出受限，未在本轮改造为流式有界读取）
- 超时/取消时已产生的部分输出不会被保留
- ManagerAgent 的会话历史保存在内存且未裁剪（无窗口/摘要），重启丢失；按路线图归入 M2 记忆系统处理
- 任务表为内存存储，保留最近 100 条终态记录；不跨进程持久化
- 确认弹窗 UI 由桌面端仓库实现，本仓库只验证协议事件
- 已有 caveats：极端情况下 terminate/kill 均失败时进程可能残留且暂无告警日志；多 WS 连接共享同一 `session_id` 时断线清理按会话粒度（单窗口场景不触发）；正常 `done` 后后台 Worker 会保留，需用户 `cancel`/断线/服务关闭才终止；应用 lifespan `shutdown()` 路径未单独测试

## 保留的未提交改动

- 无。所有改动均已合并到 `main`（PR [#1](https://github.com/PYmili/LittleQ/pull/1)，merge commit `beb84c0`）。

## 验收环境与清理

- 启动的服务 / 端口：`littleq` 实例 18769（manager 模式启动冒烟）、18770（20 并发冒烟）；均由主代理启动并在测试后按 PID 终止
- 端口复核：`netstat` 确认 18769/18770 无 LISTENING 残留；临时日志与数据目录已删除
- 桌面端：`LittleQ-Desktop` 未修改
