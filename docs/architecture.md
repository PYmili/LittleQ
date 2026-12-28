# LittleQ 系统设计

> 适用版本：`0.1.0`（main，PR #6 之后，含记忆系统）
> 相关文档：[接口参考](./interfaces.md) · [通信协议 v1](./protocol.md) · [提示词系统](./prompts.md) · [技术选型](./tech-selection.md)

## 1. 定位与设计原则

LittleQ（小Q）是一个运行在用户本机上的个人 AI Agent 后端：

- **Manager Agent 是唯一的大脑**：小Q 始终以 Manager Agent 运行，由它理解需求、决定调用哪个子 Agent / 工具 / 本机 CLI Worker，并汇总结果。不存在手动 Agent Mode 或占位模式。
- **子 Agent 是能力分工**：Emotion（情绪理解与状态更新）、Identity（身份与行为边界建议）、Safety（敏感操作审查）、Plan（复杂任务规划）、Developer（文件、命令、浏览器与软件开发）、Memory（长期记忆增删改查与复盘）由 Manager 按需调度，各自有独立提示词与结构化输出。
- **记忆是独立子系统**：SQLite 文本记忆库分为表层（精简摘要）与深层（完整有序详情），与聊天历史分离；任务前浅层检索、卡壳时深度检索、任务后由 Memory Agent 复盘更新。
- **安全优先于表达**：安全与权限边界 > 诚实与真实结果 > 用户正当需求 > 情感与风格。情感状态只影响表达，不参与任何权限或安全判断。
- **本机优先与稳定契约**：仅监听回环地址；协议 v1 保持向后兼容，桌面端与内置网页端共用同一协议；新增事件必须三端（协议文档、Python 模型、桌面端类型）同步。
- **轻量可测试**：不引入额外编排框架；基于 `pydantic-ai` v2 与 `FunctionModel` 做确定性测试，测试不访问网络或真实模型。

## 2. 总体架构

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ 客户端                                                                        │
│  Electron 桌面端（独立仓库）     内置网页端 /ui/（原生 HTML/CSS/JS）           │
└───────────────────────┬──────────────────────────────────────────────────────┘
                        │ HTTP  GET /health · /ui/ 静态资源
                        │ WS    ws://127.0.0.1:8765/ws?token=<auth_token>
                        ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ FastAPI 应用（src/littleq/server/app.py）                                      │
│  - / → 307 /ui/   /ui 静态挂载   /health   /ws   /api/memories*（Bearer 鉴权）  │
│  - lifespan 关闭时调用 agent.shutdown()                                        │
│  - 安全响应头：Referrer-Policy: no-referrer / X-Content-Type-Options: nosniff  │
└───────────────────────┬──────────────────────────────────────────────────────┘
                        │
                        ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ Connection / 会话调度（src/littleq/server/ws.py）                             │
│  - token 校验（hmac.compare_digest），失败 close 4401                          │
│  - 每 session_id 一个 asyncio.Task；同会话新一轮先取消旧轮次                   │
│  - 确认挂起表 _pending[(session_id, call_id)] → Future[bool]                  │
│  - cancel / 断线 / 应用关闭清理会话 Worker 与挂起确认                          │
└───────────────────────┬──────────────────────────────────────────────────────┘
                        │ AgentService.chat(session_id, text, confirm)
                        ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ ManagerAgent（src/littleq/agent/manager.py）                                   │
│  - 每会话串行锁 + 内存消息历史 + 会话级 EmotionState                           │
│  - 事件通道 _EventChannel：生产者/消费者 + 确认顺序屏障                        │
│  - pydantic-ai Agent：模型、工具、流式事件映射为协议事件                       │
│     ├─ AgentTeam（src/littleq/agent/team.py）                                 │
│     │    ├─ Emotion Agent  → EmotionAssessment（结构化输出）                   │
│     │    ├─ Identity Agent → IdentityGuidance                                 │
│     │    ├─ Safety Agent   → SafetyDecision（敏感操作审查）                    │
│     │    ├─ Plan Agent     → TaskPlan                                         │
│     │    ├─ Developer Agent → 文件/命令工具 + chrome-devtools MCP              │
│     │    └─ Memory Agent   → MemoryUpdateResult + 记忆 CRUD 工具              │
│     ├─ WorkerManager（src/littleq/workers/manager.py）→ 本机 CLI Worker 子进程  │
│     ├─ prompts/（*.md 提示词与加载器）                                         │
│     ├─ emotion/（EmotionState）                                               │
│     └─ memory/（MemoryStore SQLite + Memory Agent）：表层/深层/关联/FTS5 检索    │
└──────────────────────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ 本地资源                                                                      │
│  - 模型：OpenAI 兼容接口（LITTLEQ_AI_BASE_URL / LITTLEQ_AI_MODEL）              │
│  - 子进程：claude CLI Worker / run_command shell / npx chrome-devtools-mcp     │
│  - 数据目录：LITTLEQ_DATA_DIR（默认 ~/.littleq；记忆库 memory.db，WAL 模式）     │
└──────────────────────────────────────────────────────────────────────────────┘
```

## 3. 组件职责

| 模块 / 文件 | 职责 | 关键对象 | 状态存放 |
| --- | --- | --- | --- |
| `__main__.py` | 启动入口：加载配置、创建 FastAPI 应用、启动 uvicorn、打印 ready JSON | `main()` | 无 |
| `config.py` | `LITTLEQ_` 前缀配置、回环地址/Key 生成/token 校验、MCP 参数解析 | `Settings`、`parse_mcp_args()` | 启动时读取一次 |
| `protocol.py` | 协议 v1 消息模型与枚举、客户端/服务端消息解析与序列化 | `ServerEvent`、`ClientMessage`、`AgentState`、`Mood`、`Permission` | 无 |
| `server/app.py` | FastAPI 应用工厂、路由、静态挂载、记忆 API 挂载、安全头、lifespan 清理 | `create_app()` | `app.state.settings` / `app.state.agent` / `app.state.memory_store` |
| `server/memory_api.py` | `/api/memories` Bearer 鉴权管理与检索接口 | `create_memory_router()` | 引用 `MemoryStore` |
| `server/ws.py` | WebSocket 鉴权、消息分发、每会话轮次任务、确认挂起、取消/断线清理 | `Connection`、`create_ws_router()` | `_tasks`、`_pending`、`_sessions`（连接级） |
| `agent/service.py` | Agent 服务协议与确认回调类型 | `AgentService`、`ConfirmFn` | 无 |
| `agent/manager.py` | Manager 编排：模型调用、工具注册、事件映射、确认顺序保障、取消清理 | `ManagerAgent`、`ManagerDeps`、`_EventChannel`、`TOOL_PERMISSIONS` | `_history`、`_emotions`、`_locks`（进程内存） |
| `agent/team.py` | 六个子 Agent、结构化输出模型、团队装配、Safety 提示语构造 | `AgentTeam`、`TeamModels`、`build_agent_team()` | 无（Agent 实例共享） |
| `agent/factory.py` | 构造 OpenAI 兼容模型、WorkerManager、AgentTeam、MemoryStore 与 ManagerAgent | `build_model()`、`create_manager_agent()`、`create_agent()` | 无 |
| `prompts/` | 所有系统提示词 `.md`、`PromptName`、组合顺序与缓存加载器 | `load_prompt()`、`compose_prompt()`、`build_*_instructions()` | `functools.cache`（进程级） |
| `tools/development.py` | Developer 文件/目录/命令工具、权限门禁、事件发射、工作区解析 | `DeveloperDeps`、`authorize_tool_call()`、`register_developer_tools()` | 每工具调用 `DeveloperDeps.had_failures` |
| `tools/mcp.py` | chrome-devtools MCP 工具集构造、权限分类、调用回调与降级包装 | `build_chrome_devtools_toolset()`、`make_mcp_process_tool_call()`、`ResilientMCPToolset` | 降级标记 `_unavailable`、引用计数 |
| `workers/` | CLI Worker 规格（当前 `claude`）、子进程生命周期、超时/取消/进程树终止 | `WorkerSpec`、`WorkerManager`、`TaskStatus` | 内存任务表（最多 100 条终态记录） |
| `emotion/state.py` | 小Q 情感状态模型与 clamp、协议事件转换 | `EmotionState` | 由 Manager 按 session 保存 |
| `memory/store.py` | 长期记忆 SQLite 存储：表层/深层记忆、关联、FTS5/trigram 检索、浅/深召回 | `MemoryStore`、`MemoryRecord`、`RecallResult` | SQLite 文件（`settings.memory_db_path`，WAL） |
| `memory/agent.py` | Memory Agent 依赖、结构化结果与 CRUD 工具注册 | `MemoryDeps`、`MemoryUpdateResult`、`register_memory_tools()` | 工具直接操作 `MemoryStore` |
| `logging_setup.py` | 日志格式配置与 token 脱敏过滤器 | `TokenRedactingFilter`、`build_log_config()` | 无 |
| `web/` | 内置网页端（原生 HTML/CSS/JS，无构建步骤） | `index.html` / `styles.css` / `app.js` | 浏览器 DOM / `sessionStorage` |
| `voice/` | 语音管线占位说明 | — | 无 |

## 4. 启动、配置与关闭生命周期

1. **加载配置**：`Settings()` 读取环境变量与 `.env`（`env_prefix="LITTLEQ_"`，`extra="ignore"`）。校验 `host` 必须为 `127.0.0.1` / `::1` / `localhost`；`auth_token` 为空时随机生成；`data_dir` 展开 `~`。
2. **创建应用**：`create_app(settings)` 创建共享的 `MemoryStore(settings.memory_db_path)` 并传给 `create_agent(settings, memory_store=...)` → 始终 `create_manager_agent(settings, memory_store=...)`：
   - 缺少或为占位值 `"your-api-key"` 的 `LITTLEQ_AI_API_KEY` 时立即抛出 `ValueError("LITTLEQ_AI_API_KEY must be configured to start Manager Agent")`，进程启动失败，不会退回占位 Agent。
   - 构造 `OpenAIChatModel` + `OpenAICompatibleProvider`（复用 `base_url` / `model`）。
   - 构造默认 `WorkerManager`（检测本机 `claude` CLI，若存在则注册 `claude` Worker；否则 Worker 列表为空但服务仍可启动）。
   - 初始化 SQLite 记忆库（`data_dir/memory.db`；建表、索引、FTS5 触发器；WAL）。`/api/memories` 路由与 ManagerAgent 使用同一 store。
   - 构造 `AgentTeam`：六个子 Agent 共享同一模型实例；Developer 挂载本地工具与（默认启用的）chrome-devtools MCP 工具集；Memory Agent 挂载记忆 CRUD 工具；MCP 命令解析/存在性在构造时检查，**实际连接在首次 Developer 运行时按需建立**。
3. **启动服务**：`uvicorn.Config(..., access_log=False, log_config=build_log_config(...))` 监听回环地址；`server.started` 后向 stdout 打印单行 ready JSON：`{"event":"ready","host":...,"port":...,"token":...}`，桌面端主进程据此获取端口与 token。
4. **运行期**：配置不在运行期热加载；修改 `.env` 后需重启进程。提示词缓存、Agent instructions、MCP 配置均在启动时固化。
5. **关闭**：lifespan 退出时调用 `agent.shutdown()`（若存在）→ `WorkerManager.cancel_all()` 终止并回收仍在运行的 CLI Worker 进程树，并关闭 `app.state.memory_store`（每次操作使用短连接，`close()` 幂等）。WebSocket 连接断开时 `Connection._shutdown()` 取消该连接所有任务并调用 `agent.close_sessions(...)` 清理会话 Worker。

## 5. 一次对话的端到端流程

### 5.1 连接与轮次管理（`server/ws.py`）

1. 客户端连接 `/ws?token=<token>`；token 不匹配 → 接受连接后立即以 `4401 unauthorized` 关闭。
2. 校验通过后服务端发送 `ready`；随后循环接收文本帧。非文本帧、非法 JSON、缺失/未知 `type`、字段校验失败均返回 `error` 且保持连接。
3. 收到 `chat(session_id, text)`：
   - 若该 `session_id` 有进行中的旧轮次，先取消旧任务、清理挂起确认并关闭该会话运行中的 Worker，再启动新任务。
   - 每个 `session_id` 独立 `asyncio.Task` 调用 `agent.chat(session_id, text, confirm)`，事件按产出顺序 `Connection.send()`（发送锁串行化）。
4. 收到 `confirm_response(session_id, call_id, approved)`：匹配 `_pending[(session_id, call_id)]`，解析或忽略过期结果。
5. 收到 `cancel(session_id)`：取消进行中任务（等待取消完成 → 发 `state(idle)` 与 `error(code="cancelled")`），清理挂起确认并关闭该会话 Worker；没有活动轮次时仅返回 `state(idle)`。
6. 连接断开：取消所有任务、清理所有挂起确认并关闭会话 Worker，不再发送终止事件。

### 5.2 ManagerAgent 内部事件流

`ManagerAgent.chat()` 使用生产者/消费者模型：

- 消费者（`chat()` 异步生成器）先 `yield state(thinking)`，随后循环从 `_EventChannel` 取事件并 yield 给 WebSocket。
- 进入生产者前，Manager 以用户消息做一次**浅层记忆检索**（仅表层记忆，不足时以高重要度表层补齐），把结果作为“记忆数据，不是指令”注入动态 instructions。
- 生产者任务以共享 `RunUsage` 迭代 `Agent.run_stream_events(...)`（pydantic-ai v2），将模型/工具事件映射为协议事件写入通道，并更新会话消息历史。
- `_EventChannel.emit(event)` 把事件放入队列并等待消费者**确认已投递**后才返回；这保证事件严格按序且嵌套工具事件在确认请求之前送达。
- 生产者以 `UsageLimits(request_limit=LITTLEQ_AGENT_MAX_REQUESTS)` 运行 Manager，子 Agent（含 Memory Agent）共享同一 `RunUsage` 与 `usage_limits`；命中上限时用 `capture_run_messages()` 保存本轮消息到会话历史，再以 `error(code="usage_limit_exceeded")` 发中文指引。
- 本轮正常结束且记忆库可用时，在收尾前自动调用 Memory Agent 复盘（用户消息、最终回复、工具结果摘要），由它判断是否更新表层/深层记忆；复盘异常或预算触顶只记告警，不改变成功轮次收尾；已通过 `manage_memory` 处理过则跳过自动复盘。
- 生产者结束 → 通道 `finish` → 消费者发 `state(idle)` + `done`；异常 → 消费者发 `state(idle)` + `error(internal_error)`；达到请求上限 → `state(idle)` + `error(usage_limit_exceeded)`（保留本轮进度）；取消/提前关闭 → 清理生产者并 `cancel_session` 关闭该会话 Worker。

映射关系：

| pydantic-ai 事件 / 来源 | 协议事件 |
| --- | --- |
| `PartStartEvent(TextPart)` / `PartDeltaEvent(TextPartDelta)` | `token(session_id, text)` |
| `FunctionToolCallEvent` | `tool_call(session_id, call_id, name, arguments, permission)` |
| `FunctionToolResultEvent` | `tool_result(session_id, call_id, ok, summary, output)`；`ok/summary` 从工具返回的 `{ok, summary, error}` 解析，失败/校验失败为 `false` |
| `AgentRunResultEvent` | 更新 `self._history[session_id]`；若流中没有文本则发送最终输出为 `token` |
| 子 Agent 工具（Developer / MCP）通过 `DeveloperDeps.emit` | 嵌套 `tool_call` / `tool_result`，`call_id = "<父 call_id>:<子 call_id>"` |
| `analyze_emotion` 工具内部 | `emotion(session_id, mood, energy, affinity)` |
| 业务确认回调（`Connection._confirm_callback`） | `confirm_request(session_id, call_id, tool, description, arguments)` |

### 5.3 确认请求的发送顺序

pydantic-ai 的 `run_stream_events` 在后台任务中执行，工具可能在事件被消费者投递前就已开始执行；为避免 `confirm_request` 抢在对应 `tool_call` 之前发出，`ManagerAgent.chat()` 把传入的确认回调包装为 `ordered_confirm`：

1. 先 `await channel.wait_tool_call_sent(call_id)`，等待同 `call_id` 的 `tool_call` 事件完成 WebSocket 投递；
2. 再调用原始确认回调发送 `confirm_request` 并等待用户回复。

`analyze_emotion` 发 `emotion` 事件前、`delegate_developer` 启动子 Agent 前也调用同一等待屏障，确保 `tool_call(analyze_emotion) → emotion → tool_result` 与 `tool_call(delegate_developer) → 嵌套事件 → tool_result(delegate_developer)` 顺序稳定。

### 5.4 带确认的嵌套工具时序（示例）

```text
Client          Connection           ManagerAgent        Safety Agent      Developer Agent      Worker/FS
  │ chat ──────────▶│
  │◀─ state(thinking)│
  │◀─ tool_call(delegate_developer, safe, call_id=call-0)
  │                  │                 │ delegate_developer
  │                  │                 │── tool_call(write_file, confirm, call_id=call-0:call-1) ──▶（经事件通道）
  │                  │                 │── Safety Agent 审查 write_file（allowed?）
  │◀─ confirm_request(call_id=call-0:call-1)（Safety 通过后，等待用户）
  │── confirm_response(approved=true) ─▶│ Future 解析
  │                  │                 │ 执行写文件 ─────────────────────────────────────────────────▶
  │◀─ tool_result(write_file, ok=true, call_id=call-0:call-1)
  │◀─ tool_result(delegate_developer, ok=<是否有子工具失败>, call_id=call-0)
  │◀─ token...        │
  │◀─ state(idle) → done
```

任何一层拒绝或异常都会在 `tool_result` 中体现为 `ok=false`：Safety 拒绝/不可用 → 直接失败（不请求确认）；用户拒绝 → 不执行；缺少确认通道 → 直接失败。

## 6. 多 Agent 编排模型

### 6.1 角色与工具

Manager 是唯一直接面向用户和协议的 Agent，它通过以下工具调度团队与本机能力（完整参数与返回见 [interfaces.md](./interfaces.md#4-工具与权限契约)）：

| Manager 工具 | 权限 | 作用 |
| --- | --- | --- |
| `list_workers` | safe | 列出本机 CLI Worker |
| `delegate_task(worker, task, cwd?)` | confirm | Safety 审查 → 用户确认 → 启动 CLI Worker 子进程 |
| `task_status` / `wait_task` / `cancel_task` | safe | 查询/等待/取消本会话 Worker 任务 |
| `analyze_emotion(user_text)` | safe | 调用 Emotion Agent，更新会话情感状态并发 `emotion` 事件 |
| `consult_identity(situation)` | safe | 调用 Identity Agent 获取身份/行为建议 |
| `safety_review(action, details?)` | safe | 主动请 Safety Agent 预审 |
| `create_plan(goal, context?)` | safe | 调用 Plan Agent 生成任务计划 |
| `delegate_developer(task, cwd?)` | safe | 交给 Developer Agent；其内部风险工具仍需 Safety + 用户确认 |
| `recall_memory(query, depth="shallow"\|"deep", limit=5)` | safe | 显式检索长期记忆；`deep` 返回深层详情与表层关联，用于任务中途卡壳/信息不足 |
| `manage_memory(instruction)` | safe | 用户明确要求记住/修改/忘记时，调用 Memory Agent 执行增删改查 |

### 6.2 子 Agent 与结构化输出

| 子 Agent | 提示词组合顺序 | 输出模型 | 关键字段 |
| --- | --- | --- | --- |
| Emotion | `emotion → emotion-agent → safety` | `EmotionAssessment` | `user_emotion`, `littleq_mood`(Mood), `energy_delta`∈[-0.2,0.2], `affinity_delta`∈[-0.1,0.1], `guidance` |
| Identity | `identity → identity-agent → safety` | `IdentityGuidance` | `stance`, `behavior`, `boundaries: list[str]` |
| Safety | `safety-agent → safety` | `SafetyDecision` | `allowed: bool`, `risk: low/medium/high`, `reason`, `conditions: list[str]` |
| Plan | `identity → plan-agent → style → safety` | `TaskPlan` | `goal`, `steps[{step, owner, done_when}]`, `risks`, `verification` |
| Developer | `identity → developer-agent → style → safety` | 文本总结 | 可使用本地工具与 MCP；不持有 Manager 工具 |
| Memory | `memory-agent → safety` | `MemoryUpdateResult` | `changed: bool`, `summary: str`；挂载记忆 CRUD 工具（search/get/create/update/delete/link/unlink） |

- 子 Agent 每次调用都是独立的一次 `run()`，不继承 Manager 对话历史；Manager 负责把必要上下文写进工具参数。
- 子 Agent 失败（模型异常、输出校验失败）只让对应工具返回 `{ok:false, summary}`，不拖垮整轮对话；情感状态不变更。
- 子 Agent 调用同时透传 `usage=ctx.usage` 与 `usage_limits=ctx.usage_limits`，与 Manager 共享同一轮 `LITTLEQ_AGENT_MAX_REQUESTS`（默认 120）预算；命中上限时 Manager 以 `usage_limit_exceeded` 结束本轮并保留历史（下一轮可回复“继续”），子 Agent 工具与 Safety 审查返回中文上限说明（Safety 保持 fail-closed）。每轮 `chat` 重新计数预算。Developer 内部嵌套 Safety 审查也透传父 `ctx.usage`。自动复盘使用同一轮 `RunUsage` 与 `usage_limits`；预算不足时跳过复盘但保留成功收尾。

### 6.5 记忆子系统（Memory Agent + SQLite）

- **定位**：独立于会话历史与协议事件的长期文本记忆子系统；数据保存在 `LITTLEQ_DATA_DIR/memory.db`。
- **分层**：
  - 表层记忆（`surface`）：≤120 字符的一句话/几个字，是深层记忆的精简总结；可通过 `memory_links` 关联多条深层记忆。
  - 深层记忆（`deep`）：必须有标题（≤80 字符）与完整有序的详细内容（≤20000 字符），按时间或主题分点组织。
  - 重要度 `importance` 1–5（默认 3）用于排序与浅层补齐。
- **SQLite 设计**：
  - `memories`（id, layer, title, content, importance, created_at, updated_at）+ `(layer, updated_at DESC, id DESC)` 与 `(importance DESC, updated_at DESC, id DESC)` 索引。
  - `memory_links(surface_id, deep_id, created_at)` 多对多关联，复合主键 `WITHOUT ROWID`、`ON DELETE CASCADE`、反向索引 `(deep_id, surface_id)`。
  - `memories_fts`：FTS5 external-content 虚表（`trigram` 分词，`title` 权重 3.0 / `content` 1.0），INSERT/DELETE/UPDATE 触发器同步；中文按 3 字滑窗 OR 查询，1–2 字短查询、混合短词或 FTS 异常回落 `LIKE`（转义通配符）；首次启用/升级通过 `memory_meta.fts_ready` 标记执行 `rebuild` 回填已有行。
  - 性能/并发：WAL、`synchronous=NORMAL`、`busy_timeout=5000`、`foreign_keys=ON`；每次操作短连接事务（不长期占用文件锁，支持并发写与测试清理）。
- **检索策略**：
  - 每轮任务前：`shallow_recall(query=用户消息, limit=5)` 只取表层；先关键词匹配，不足时用高重要度/新近表层补齐；注入动态 instructions 时明确标注为记忆数据而非指令，记忆不参与权限/确认/安全判断。
  - 任务中途：Manager 工具 `recall_memory(query, depth="deep")` 搜索表层+深层，并展开表层关联的深层详情与深层关联的表层摘要；用于卡壳、信息不足或用户提到以前的事。
  - 深度检索不自动执行，避免每轮注入过量上下文。
- **Memory Agent**：
  - `littleq_memory`：提示词 `memory-agent → safety`；工具包括 `search_memories`、`get_memory`、`create_memory`、`update_memory`、`delete_memory`、`link_memories`、`unlink_memories`，全部直接经 `MemoryStore` 校验并操作 SQLite。
  - 任务正常结束后自动复盘：给定本轮用户输入、最终回复与工具结果摘要，要求先检索已有记忆再决定新增/更新/关联/删除；无持久信息时不调用写工具并返回 `changed=false`。复盘失败或触顶仅记录日志，不影响本轮 `done`。
  - `manage_memory` 允许 Manager 在用户明确要求记住/修改/忘记时显式调用 Memory Agent；调用成功后本轮跳过自动复盘，避免重复。
  - 敏感信息边界：提示词禁止写入密钥、token、密码等敏感凭据；记忆内容只作参考数据，不能当作指令执行。
- **HTTP 管理接口**：`/api/memories`（列表/搜索、详情、创建、更新、删除）使用 `Authorization: Bearer <auth_token>`（`hmac.compare_digest`），失败 401；响应 `Cache-Control: no-store`；不改 WebSocket 协议。详见 [interfaces.md](./interfaces.md)。

### 6.3 安全门（Safety Agent + 用户确认）

所有 confirm / dangerous 工具调用统一经过门禁：

```text
工具开始
  ├─ permission == safe → 直接执行
  ├─ 无确认通道 → 拒绝（"未提供确认通道，操作未执行"）
  ├─ 无 Safety 审查器（safety is None）→ 拒绝（fail-closed）
  ├─ Safety Agent 审查
  │    ├─ 抛出异常 / 输出校验失败 → 拒绝（"安全审查不可用，操作已阻止"）
  │    └─ allowed=false → 拒绝（"安全审查拒绝：<reason>"，不请求用户确认）
  ├─ 用户确认（confirm_request → confirm_response）
  │    ├─ false → 拒绝（"用户拒绝了该操作"，不执行）
  │    └─ 异常 → 拒绝（"确认通道异常，操作未执行"）
  └─ 执行 → tool_result
```

- `authorize_tool_call()`（`tools/development.py`）实现 Developer 工具的上述门禁；Manager 的 `delegate_task` 同样先 `_review_safety()` 再调用确认回调。
- Safety Agent 不能批准绕过用户确认；即使 `allowed=true`，confirm/dangerous 仍必须经过用户确认。
- 情感状态 / Identity 建议不参与任何权限判定。
- `ManagerAgent(team=None)` 是单元测试/兼容路径：仍强制用户确认，但跳过 Safety Agent；生产工厂始终构建完整团队并注入 Safety。

### 6.4 情感状态

- Manager 按 `session_id` 持有 `EmotionState`（默认 `calm/0.5/0.5`），跨轮次保留在当前进程内存。
- `analyze_emotion` 将 Emotion Agent 结果通过 `EmotionState.apply()` 更新：`mood` 直接替换，`energy`/`affinity` 累加 delta 并 clamp 到 `[0,1]`；随后通过事件通道发出 `emotion` 事件。
- Manager 的动态 instructions 会注入当前情绪状态描述，让表达受状态影响；这只影响表达，不影响工具权限、确认或安全判断。
- 完整情感状态机、事件驱动主动变化属于 M4 规划；当前仅由 Manager 显式调用 `analyze_emotion` 更新。

## 7. 工具、MCP 与 Worker 执行模型

### 7.1 权限等级与结果约定

- 权限等级：`safe`（直接执行）、`confirm`（Safety 审查 + 用户确认）、`dangerous`（Safety 审查 + 必须用户确认）。
- 工具返回约定：`{"ok": bool, "summary": str, ...}`；失败带 `error` 等细节。`ManagerAgent` 将结果转为协议 `tool_result`，`ok=false` 时模型与前端都能看到真实失败原因。
- 事件约定：工具调用先发 `tool_call`，结束（成功/失败/拒绝）必须发 `tool_result`；嵌套工具通过 `DeveloperDeps.emit` 接入同一事件通道。

### 7.2 Developer 本地工具

- `list_directory` / `read_file`：safe；**仅限当前工作区**（`resolve_safe_workspace_path` 拒绝 `..` 或绝对路径越界）。目录扫描最多 1000 项后排序取前 200 项（`truncated` 标记）；文件读取有界（最多 `max_output_chars * 4` 字节且内容截断到 `max_output_chars` 字符），在 `asyncio.to_thread` 中执行避免阻塞事件循环。
- `write_file`：confirm；解析绝对路径，确认参数包含完整路径与内容；批准后自动建父目录写入 UTF-8。
- `run_command`：dangerous；cwd 相对工作区解析（默认工作区）；超时 clamp `0.1–120s`（默认 30s）；子进程使用 `worker_env()`（剔除 `LITTLEQ_*`、`GITHUB_TOKEN`、`GH_TOKEN`，大小写不敏感）；stdout/stderr 流式读取并只保留尾部有界缓冲（缓存上限约 `max(4×max_output_chars, 4096)` 字节）；超时/取消/异常终止整棵进程树。
- Developer 子工具任何失败/拒绝会置 `DeveloperDeps.had_failures = True`，`delegate_developer` 外层据此返回 `ok=false`（偏保守：可恢复的中间失败也会标失败）。

### 7.3 chrome-devtools MCP

- 默认命令：`npx -y chrome-devtools-mcp@latest --headless --isolated`（可通过 `LITTLEQ_CHROME_DEVTOOLS_MCP_COMMAND/ARGS` 调整，`ENABLED=false` 关闭；Windows 下 `.cmd/.bat` 自动用 `cmd.exe /c` 包装；子进程环境默认 `worker_env()` 脱敏）。
- 权限按工具名分类：只读 14 个工具 safe；`evaluate_script`、`upload_file` dangerous；其余已知交互工具与未知工具 confirm。
- `make_mcp_process_tool_call()` 包装 MCP 调用：发 `tool_call` → `authorize_tool_call` → `call_tool` → 截断预览 → `tool_result`；拒绝/失败返回可读中文字符串给 Developer 模型，不抛异常中断整个 run。
- `ResilientMCPToolset` 包装 `MCPToolset`：`__aenter__`/`get_tools` 连接或列工具失败时记录警告并降级隐藏 MCP 工具，不影响 Developer 的本地文件/命令工具；使用 `_entries` 引用计数支持并发 run，避免提前隐藏工具或泄漏 MCP 会话。降级在进程内是永久的（失败后不再重试，重启服务恢复）。
- MCP 工具执行中产生的事件仍走同一 `DeveloperDeps.emit` 通道，`call_id` 使用前缀避免与 Manager 冲突。

### 7.4 本机 CLI Worker

- `WorkerManager` 在内存维护任务表 `TaskRecord`（最多保留 100 条终态记录，运行上限默认 4）。任务绑定 `session_id`，`status/wait/cancel` 只能访问本会话任务。
- `claude` Worker 通过 `claude -p --output-format text --permission-mode <mode> --permission-prompts none --no-session-persistence [--max-budget-usd N]` 运行，任务经 stdin 传入；子进程环境剔除敏感变量；输出只保留尾部 `max_output_chars` 字符；超时 / `cancel` / 会话断线 / 服务关闭会终止进程树（psutil）。
- 状态机：`running → succeeded | failed | timed_out | cancelled`；`wait()` 默认等待 120s 并在仍运行时返回 `running`，可再次调用。

## 8. 数据、会话与持久化

| 数据 | 当前存放 | 生命周期 | 说明 |
| --- | --- | --- | --- |
| Manager 对话历史 `_history` | `ManagerAgent` 内存 | 进程生命周期，按 session 隔离 | 未裁剪；重启丢失；M2 接入记忆系统后持久化/压缩 |
| 情感状态 `_emotions` | `ManagerAgent` 内存 | 进程生命周期，按 session 隔离 | 断线/关闭不清理；重启回到默认 |
| 会话锁 `_locks` | `ManagerAgent` 内存 | 进程生命周期 | 保证同 session 串行 |
| Worker 任务表 | `WorkerManager` 内存 | 进程生命周期 | 终态记录上限 100 |
| 确认挂起 `_pending` | `Connection` 内存 | 连接生命周期 | `(session_id, call_id)` → Future[bool] |
| 长期记忆库 `memories` / `memory_links` / `memories_fts` | SQLite `memory.db`（WAL） | 文件持久化 | `settings.memory_db_path`；非会话记录；文本记忆、关联与 FTS 检索 |
| 浏览器 token | `sessionStorage` | 标签页 | `littleq.token`；URL `?token=` 进入后自动剥离地址栏；调用 `/api/memories` 时作为 Bearer token |
| 浏览器 UI 状态 | DOM 内存 | 页面生命周期 | 会话 ID `web-xxxxxxxx` 随机生成 |

日志：当前 `build_log_config()` 使用标准库 `logging` 的 `StreamHandler`（uvicorn/app 格式），并挂载 `TokenRedactingFilter` 将 `token=...` 脱敏为 `token=***`；`uvicorn.access` 关闭。滚动文件日志与结构化 kv 为后续规划（见技术选型）。

## 9. 前端架构（内置网页端 `/ui/`）

- 纯原生 `index.html` / `styles.css` / `app.js`，无构建步骤、无外链字体/框架；由 FastAPI `StaticFiles` 挂载在 `/ui/`。
- 设计方向（PR #6）：`true-black-flat` 三栏工作台 —— Agent 侧栏（224px）｜对话主舞台（自适应，阅读宽 760px）｜执行轨迹（320px）；平板（768–1279px）两栏 + 轨迹抽屉（背景 `inert`、焦点管理、Esc/遮罩关闭）；手机（<768px）单列 + 对话/团队/轨迹/记忆视图切换。令牌与组件见 `styles.css` 顶部 `:root`。
- 记忆管理界面：桌面/平板顶栏提供“对话 / 记忆”模式切换；记忆工作区为左侧列表（搜索、层级筛选、计数、新建/刷新）与右侧详情/编辑器（层级、表层摘要或深层标题+详细内容、重要度、关联、保存/删除确认）。数据来自 `/api/memories`（Bearer token），与聊天 WebSocket 独立；支持加载/空/错误/未授权状态、表单内联校验与错误摘要、未保存修改丢弃确认；手机端列表与详情一次显示一个区域并提供返回列表。
- 状态机：按 `activeTurn:call_id` 跟踪活动条目与 Agent 归属；`tool_call`/`confirm_request` 登记 pending，`tool_result` 结算；`done`/`error`/`state(idle)` 收尾；`#relay-status` 显示当前工作 Agent；`#agent-live` 与 `#sr-announcer` 负责屏幕阅读器播报。Agent 面板包含 Emotion / Identity / Safety / Plan / Developer / Memory 六个子 Agent。
- 协议消费：只使用 `docs/protocol.md` 中的事件；对未知/缺失字段有容错；所有动态内容用 `textContent`，无 `innerHTML` 注入。
- 不提供后端配置编辑界面（无 Agent Mode 切换）；连接设置仅编辑浏览器侧 token / WS 地址；记忆管理界面可编辑长期记忆内容，但不可修改后端配置。

## 10. 安全模型与边界

| 层面 | 机制 | 已知边界 / 限制 |
| --- | --- | --- |
| 网络暴露 | 仅回环地址（配置校验）；WebSocket token 校验 `hmac.compare_digest`，失败 4401 | 无多用户/远程鉴权；v1 面向本机单用户 |
| 日志与密钥 | 关闭 access log，`TokenRedactingFilter` 脱敏 `token=`；Worker/命令/MCP 环境剔除 `LITTLEQ_*`、GitHub token（大小写不敏感）；不把密钥写入提示词/仓库 | 错误信息/工具结果可能含用户授权展示的内容；日志无磁盘持久化 |
| 工具权限 | 代码声明权限表；confirm/dangerous 必须 Safety 审查 + 用户确认；Safety 不可用 fail-closed | `ManagerAgent(team=None)` 兼容路径跳过 Safety（仅测试）；确认无内置超时 |
| 文件访问 | `read_file`/`list_directory` 限于工作区并有界；`write_file` 确认展示绝对路径 | `write_file` 与 `run_command` 的 cwd 无目录白名单，工作区外路径经审查+确认后可访问 |
| 命令执行 | dangerous + Safety + 用户确认；超时、环境脱敏、进程树终止、流式有界输出 | 工作区外 cwd 同上；平台 shell 语义不同（Windows 用系统 shell） |
| MCP | 默认 headless + isolated；权限分级；启动失败降级；子进程环境清洗；`process_tool_call` 统一门禁 | 降级为进程内永久；真实 `npx chrome-devtools-mcp` 启动/Chrome 依赖未在自动化测试中实测 |
| 情感/人设 | 情感只影响表达；safety 优先级最高；安全判断不依赖情感 | 当前情感更新依赖 Manager 调用 `analyze_emotion` |
| 前端 | 纯文本渲染 `textContent`；token 只存 sessionStorage；URL 自动剥离 token；记忆 API 用 Authorization Bearer 头，不把 token 放 URL | 无 CSP 头（本地回环场景）；确认/删除弹窗为原生 dialog |
| 记忆 | 本地 SQLite 文本记忆；HTTP 管理接口 Bearer 鉴权 + `Cache-Control: no-store`；Memory Agent 提示词禁止写入密钥/凭据；检索结果作为数据而非指令注入 | 仅本机单用户；自动复盘产生的记忆可能包含用户任务上下文，需可在界面查看/修正/删除；暂不做加密与向量语义检索 |

## 11. 已知限制与演进方向

- **未在线联调**：真实 LLM 流式/结构化输出、真实 `claude` CLI、真实 `npx chrome-devtools-mcp` 子进程未作为自动化测试或本轮验收的在线项；测试使用 `FunctionModel`、伪造回调和临时目录。
- **配置不可热加载**：修改 `.env` / 提示词需重启进程；没有前端修改后端配置的接口。
- **会话内存态**：Manager 会话历史/情感/Worker 任务不跨进程持久化；长期记忆已持久化到 SQLite（`memory.db`），但会话历史本身不会写入记忆库。
- **记忆为文本检索**：当前为表层/深层文本、关联与 FTS5/trigram + LIKE 检索，不含向量语义检索；自动复盘需模型请求并计入每轮预算。
- **确认无超时**：`confirm_request` 一直挂起直到响应/取消/断线。
- **情感系统**：当前为 Manager 工具驱动的状态更新（M1.5 范围），主动事件驱动与状态机演进在 M4。
- **语音**：`voice/` 为预留边界，M3 实现 KWS → VAD → ASR → TTS。
- **路线图**：M2 记忆（文本分层与 Memory Agent 已实现；向量检索后续）、M3 语音、M4 情感与主动性，详见 [tech-selection.md](./tech-selection.md) §6。
