# LittleQ 接口参考

> 适用版本：`0.1.0`（main，PR #6 之后，含记忆系统）
> 相关文档：[系统设计](./architecture.md) · [通信协议 v1](./protocol.md) · [配置模板](../.env.example) · [开发指南](./development.md)

本文档汇总 LittleQ 的对外接口与内部模块契约：运行时入口、HTTP/WS 接口、配置项、工具与权限、Worker/MCP 接口、Python 内部 API 与扩展约定。**WebSocket 协议字段以 [protocol.md](./protocol.md) 与 `src/littleq/protocol.py` 为唯一事实来源**；本文提供索引与示例。

## 1. 运行时与传输接口

### 1.1 启动进程与标准输出

```bash
uv run littleq        # 读取 .env / LITTLEQ_* 环境变量，启动 FastAPI + Uvicorn
```

- 监听地址：`LITTLEQ_HOST`（仅允许 `127.0.0.1` / `::1` / `localhost`），端口 `LITTLEQ_PORT`（默认 `8765`）。
- 启动要求：必须配置有效 `LITTLEQ_AI_API_KEY`（空或字面值 `your-api-key` 会在 `create_agent()` 抛出 `ValueError`，进程启动失败）。
- 就绪后向 stdout 打印单行 JSON（桌面端据此发现端口与 token）：

```json
{"event": "ready", "host": "127.0.0.1", "port": 8765, "token": "<auth_token>"}
```

- `LITTLEQ_AUTH_TOKEN` 留空时每次启动随机生成；已配置时使用固定值。
- 关闭（SIGINT/进程退出）触发 FastAPI lifespan → `ManagerAgent.shutdown()` → `WorkerManager.cancel_all()` 终止并回收运行中的 CLI Worker 进程树，并关闭共享 `MemoryStore`（幂等）。

### 1.2 HTTP 接口

| 方法 | 路径 | 响应 | 说明 |
| --- | --- | --- | --- |
| `GET` | `/` | `307` → `/ui/` | 重定向到内置网页端 |
| `GET` | `/ui/`、`/ui/<file>` | 静态文件 | 挂载 `src/littleq/web/`；目录穿越返回 404；带 ETag/Last-Modified |
| `GET` | `/health` | `200 {"status":"ok","version":"0.1.0"}` | 健康检查 |
| `GET` | `/api/memories` | `200 {items, total, counts}` | 列表/搜索长期记忆；查询参数 `layer=surface\|deep`、`q`、`limit`(1–200，默认 50)、`offset`(≥0) |
| `GET` | `/api/memories/{id}` | `200 MemoryItem` / `404` | 读取单条记忆（含关联 id） |
| `POST` | `/api/memories` | `201 MemoryItem` / `422` | 创建记忆；body `{layer, content, title?, importance?, deep_ids?}` |
| `PATCH` | `/api/memories/{id}` | `200 MemoryItem` / `404` / `422` | 更新 `title` / `content` / `importance` / 表层 `deep_ids`（替换关联）；不允许改 `layer` |
| `DELETE` | `/api/memories/{id}` | `204` / `404` | 删除记忆；删除深层时级联清除表层关联 |
| 任意 `/api/memories*` 存储异常 | `503 {"detail":"记忆存储暂不可用"}` | — | SQLite 锁超时/store 已关闭等内部存储错误；响应同样 `Cache-Control: no-store` |

- 安全响应头：`Referrer-Policy: no-referrer`、`X-Content-Type-Options: nosniff`。
- 记忆 HTTP API 鉴权：所有 `/api/memories*` 请求必须带 `Authorization: Bearer <LITTLEQ_AUTH_TOKEN>`（`hmac.compare_digest`），缺失或错误返回 `401`（`WWW-Authenticate: Bearer`）；成功/错误响应带 `Cache-Control: no-store`。
- `MemoryItem` 字段：`id`、`layer`、`title`、`content`、`importance`（1–5）、`created_at`、`updated_at`（UTC ISO 字符串）、`deep_ids`（表层出向关联，有序）、`surface_ids`（深层入向关联，有序）。
- 校验：`layer ∈ surface/deep`；内容去空白后非空；表层内容 ≤120 字符；深层必须有标题（≤80 字符）且内容 ≤20000 字符；关联目标必须存在且为深层；单条表层最多关联 100 条深层（`MAX_LINKS_PER_MEMORY`）；记忆 id 与 offset 必须在 SQLite 64 位正整数范围内；`extra` 字段被拒绝（422）。422 detail 为字符串（领域校验）或 FastAPI 默认列表（请求体结构校验）；422/404/401/503 响应也带 `Cache-Control: no-store`。
- 无后端配置编辑接口；没有修改 Agent Mode 的 HTTP/WS 消息。桌面端仍只通过 WebSocket v1 通信，记忆管理目前由内置网页端调用上述 HTTP 接口。

### 1.3 WebSocket 接口

- 地址：`ws://127.0.0.1:8765/ws?token=<auth_token>`（同源网页端默认 `ws://<host>/ws`，可用 `?ws=` 覆盖）。
- 鉴权失败：服务端先接受握手，再以关闭码 `4401`（reason `unauthorized`）关闭；成功则立即下发 `ready`。
- 文本 JSON 帧，`snake_case`；字段模型见 `src/littleq/protocol.py`（Pydantic v2）。

客户端 → 服务端：

| type | 字段 | 说明 |
| --- | --- | --- |
| `ping` | — | 心跳，服务端回 `pong` |
| `chat` | `session_id: str`, `text: str` | 发起一轮；同 `session_id` 进行中旧轮次会先被取消（并清理其 Worker） |
| `confirm_response` | `session_id: str`, `call_id: str`, `approved: bool` | 按 `(session_id, call_id)` 匹配挂起确认；不存在/过期忽略 |
| `cancel` | `session_id: str` | 取消该会话当前轮次；无活动轮次时只回 `state(idle)`；同时终止该会话运行中的 Worker |

服务端 → 客户端：

| type | 字段 | 说明 |
| --- | --- | --- |
| `ready` | `protocol: int(=1)`, `version: str` | 握手完成 |
| `pong` | — | 心跳响应 |
| `state` | `session_id`, `state` | `idle` / `listening` / `thinking` / `speaking` / `working` |
| `emotion` | `session_id`, `mood`, `energy`, `affinity` | `mood ∈ calm/happy/curious/focused/concerned`；`energy`、`affinity ∈ [0,1]` |
| `asr_partial` | `session_id`, `text` | 语音中间结果（预留，M3） |
| `asr_final` | `session_id`, `text` | 语音最终结果（预留，M3） |
| `token` | `session_id`, `text` | 流式回复文本增量 |
| `tool_call` | `session_id`, `call_id`, `name`, `arguments: dict`, `permission` | 开始调用工具；`permission ∈ safe/confirm/dangerous` |
| `tool_result` | `session_id`, `call_id`, `ok: bool`, `summary: str`, `output?` | 工具结果；`output` 为空时省略 |
| `confirm_request` | `session_id`, `call_id`, `tool`, `description`, `arguments: dict` | 请求确认 confirm/dangerous 操作；**无内置超时** |
| `done` | `session_id`, `message_id` | 本轮正常结束标识（与带 `session_id` 的 `error` 互斥） |
| `error` | `session_id?`, `code`, `message` | 错误；带 `session_id` 表示该轮次终止 |

错误码：`invalid_message`（非法 JSON/非文本帧/字段校验失败）、`unsupported_message`（未知或非字符串 `type`）、`internal_error`（Agent 异常终止本轮）、`usage_limit_exceeded`（本轮模型请求达到 `LITTLEQ_AGENT_MAX_REQUESTS` 上限，暂停并保留进度）、`cancelled`（本轮被取消）。

**嵌套工具约定**：子 Agent（Developer / MCP）内部工具同样以 `tool_call` / `tool_result` / `confirm_request` 呈现，`call_id` 为 `<父 call_id>:<子 call_id>`，避免与父调用冲突；顺序保持 `tool_call → confirm_request → tool_result`。完整示例见 [protocol.md](./protocol.md)。

事件示例：

```json
{"type":"tool_call","session_id":"s-1","call_id":"call-0:call-1","name":"write_file","arguments":{"path":"D:/demo/note.txt","content":"hello"},"permission":"confirm"}
{"type":"confirm_request","session_id":"s-1","call_id":"call-0:call-1","tool":"write_file","description":"写入文件 D:/demo/note.txt（共 5 个字符）","arguments":{"path":"D:/demo/note.txt","content":"hello"}}
{"type":"tool_result","session_id":"s-1","call_id":"call-0:call-1","ok":true,"summary":"已写入文件 D:/demo/note.txt（5 字节）","output":{"ok":true,"path":"D:/demo/note.txt","bytes_written":5}}
{"type":"emotion","session_id":"s-1","mood":"curious","energy":0.62,"affinity":0.58}
{"type":"error","session_id":"s-1","code":"cancelled","message":"turn cancelled"}
```

### 1.4 内置网页端接口约定

- 静态资源：`/ui/index.html`、`/ui/styles.css`、`/ui/app.js`。
- 入口参数：`?token=<token>`（自动连接并 `history.replaceState` 剥离地址栏 token，存入 `sessionStorage["littleq.token"]`）、`?ws=ws://host:port/ws`（覆盖 WS 地址）。
- 页面不直接调用 HTTP 配置接口；仅通过 WebSocket 收发对话消息；记忆管理通过 `fetch` 调用同源 `/api/memories*` 并附带 `Authorization: Bearer <token>`（token 取自输入框或 `sessionStorage["littleq.token"]`，不进入 URL/日志），响应 `cache: "no-store"`。
- 模式切换：桌面/平板顶栏 `.mode-nav`（对话/记忆，`aria-pressed`）；手机视图标签 `.view-tab[data-view="memory"]`。`#app` 维护 `data-mode="chat|memory"` 与 `data-mobile-view="chat|team|activity|memory"`。
- 关键 DOM 约定（修改 UI 时保留）：`#conn-badge/#connect-btn/#settings-toggle/#conn-settings/#conn-form/#token-input/#ws-url`、`#vital-state/#state-label/#state-hint/#vital-emotion/#mood-label/#energy-meter/#affinity-meter`、`#agent-team/#agent-grid/#agent-live`（含 `#agent-memory`）、`#chat-workspace/#chat-panel/#chat-log/#messages/#composer/#message-input/#send-btn/#cancel-btn`、`#activity-panel/#activity-list/#activity-count/#activity-toggle/#activity-close`、`#memory-workspace` 及 `#memory-list/#memory-search/#memory-new/#memory-refresh/#memory-form/#memory-title/#memory-content/#memory-importance/#memory-deep-links/#memory-save/#memory-delete/#memory-dialog`、`#confirm-dialog` 及 `#confirm-tool/#confirm-agent-field/#confirm-agent/#confirm-permission/#confirm-desc/#confirm-arguments/#confirm-reject/#confirm-approve/#confirm-cancel-turn`、`#sr-announcer`；图标模板 `tpl-icon-pending/ok/fail/ended`。

## 2. 配置项（`Settings`）

来源：`src/littleq/config.py`（`pydantic-settings`，`env_prefix="LITTLEQ_"`，读取 `.env`，未知环境变量忽略）。未设置 `LITTLEQ_AGENT_MODE`——该配置已移除。

| 配置项（环境变量） | 字段 | 默认值 | 约束 / 说明 |
| --- | --- | --- | --- |
| `LITTLEQ_HOST` | `host` | `127.0.0.1` | 仅允许 `127.0.0.1` / `::1` / `localhost`，否则校验失败 |
| `LITTLEQ_PORT` | `port` | `8765` | 监听端口 |
| `LITTLEQ_AUTH_TOKEN` | `auth_token` | 空（启动生成 `secrets.token_urlsafe(24)`） | WS 鉴权 token；`token` property 返回该值 |
| `LITTLEQ_DATA_DIR` | `data_dir` | `~/.littleq` | 展开 `~`；持久化数据目录；记忆库固定为其下 `memory.db`（`memory_db_path` property） |
| `LITTLEQ_AI_API_KEY` | `ai_api_key` | 空 | 必填（有效 Key）；空或 `your-api-key` 启动报错 |
| `LITTLEQ_AI_BASE_URL` | `ai_base_url` | `https://api.deepseek.com/v1` | OpenAI 兼容接口地址 |
| `LITTLEQ_AI_MODEL` | `ai_model` | `deepseek-chat` | 模型名称 |
| `LITTLEQ_AGENT_MAX_REQUESTS` | `agent_max_requests` | `120` | > 0；每轮用户消息内 Manager 与全部子 Agent 共享的模型请求上限；命中后以 `error(code="usage_limit_exceeded")` 结束本轮并保留会话历史；修改后需重启服务生效 |
| `LITTLEQ_WORKER_TIMEOUT_SECONDS` | `worker_timeout_seconds` | `600` | > 0；Worker 任务默认超时（秒） |
| `LITTLEQ_MAX_WORKER_TASKS` | `max_worker_tasks` | `4` | > 0；并发 CLI Worker 任务上限 |
| `LITTLEQ_MAX_OUTPUT_CHARS` | `max_output_chars` | `8000` | > 0；Worker/命令/文件读取/Developer 工具输出截断与读取上限 |
| `LITTLEQ_CLAUDE_PERMISSION_MODE` | `claude_permission_mode` | `acceptEdits` | `acceptEdits` / `auto` / `bypassPermissions` / `manual` / `dontAsk` / `plan` |
| `LITTLEQ_CLAUDE_MAX_BUDGET_USD` | `claude_max_budget_usd` | `5.0` | ≥ 0；`0` 表示不传 `--max-budget-usd` |
| `LITTLEQ_CHROME_DEVTOOLS_MCP_ENABLED` | `chrome_devtools_mcp_enabled` | `true` | 是否向 Developer 挂载 chrome-devtools MCP |
| `LITTLEQ_CHROME_DEVTOOLS_MCP_COMMAND` | `chrome_devtools_mcp_command` | `npx` | 启动命令（`shutil.which` 解析；Windows `.cmd/.bat` 用 `cmd.exe /c`） |
| `LITTLEQ_CHROME_DEVTOOLS_MCP_ARGS` | `chrome_devtools_mcp_args` | `-y chrome-devtools-mcp@latest --headless --isolated` | 经 `parse_mcp_args()` 按平台拆分为 argv（Windows 保留未加引号的反斜杠路径并剥离外层引号） |
| `LITTLEQ_LOG_LEVEL` | `log_level` | `INFO` | 日志级别（uvicorn / app logger） |

工具/示例：`parse_mcp_args(value: str) -> tuple[str, ...]`（空字符串 → `()`；Windows 非 POSIX 规则，POSIX 用 `shlex` POSIX 规则）。

## 3. 工具接口约定

### 3.1 通用约定

- **权限等级**：`safe` 直接执行；`confirm` 需 Safety 审查 + 用户确认；`dangerous` 需 Safety 审查 + 必须用户确认。
- **工具返回**：统一返回 `dict`，至少含 `{"ok": bool, "summary": str}`；失败带 `error` 及上下文（如 `path` / `exit_code` / `timeout_seconds`）；参数校验失败或未知工具由 `ManagerAgent._summarize_tool_result` 映射为 `ok=false`。
- **事件发射**：工具执行先发 `tool_call`，再按需 `confirm_request`，最后必须发 `tool_result`（成功/失败/拒绝均发）；事件投递失败仅记录 warning，不中断 Agent 循环。
- **Manager 权限表**（`littleq.agent.manager.TOOL_PERMISSIONS`）：`delegate_task` = confirm；其余 Manager 工具（`list_workers`、`task_status`、`wait_task`、`cancel_task`、`analyze_emotion`、`consult_identity`、`safety_review`、`create_plan`、`delegate_developer`、`recall_memory`、`manage_memory`）= safe。未在表中的未知工具按 `dangerous` 展示。
- **Developer 权限表**（`littleq.tools.development.DEVELOPER_TOOL_PERMISSIONS`）：`list_directory`/`read_file` = safe；`write_file` = confirm；`run_command` = dangerous。
- 说明：`littleq.tools.registry` 中的 `ToolSpec` / `ToolRegistry` 是早期通用注册表骨架（有独立单测）；当前 Manager / Developer 的实际工具通过 pydantic-ai `@agent.tool` 装饰器直接注册，权限与门禁由上述模块级权限表和 `authorize_tool_call` 声明。

### 3.2 Manager 工具（pydantic-ai 工具）

| 工具 | 权限 | 参数（类型，默认） | 返回（成功示例字段） | 行为 / 失败语义 |
| --- | --- | --- | --- | --- |
| `list_workers` | safe | — | `list[{name, description, available}]` | 列出本机注册 Worker 及命令是否存在 |
| `delegate_task` | confirm | `worker: str`, `task: str`, `cwd: str \| None = None` | `{ok, task_id, status, summary}` | 解析 cwd（`WorkerManager.resolve_cwd`）→ Safety 审查（团队启用时）→ 确认 → `WorkerManager.delegate(..., session_id)`；拒绝/无确认/无 Safety/启动失败返回 `ok=false` |
| `task_status` | safe | `task_id: str` | `{ok, task_id, worker, status, cwd, started_at, finished_at, exit_code, output, stderr, error, summary}` | 仅可访问本会话任务 |
| `wait_task` | safe | `task_id: str`, `timeout_seconds: float = 120` | 同上；`running` 时 `ok=false` | 等待任务结束或超时；`succeeded` 才 `ok=true` |
| `cancel_task` | safe | `task_id: str` | 任务记录字段 + `ok=true` | 终止进程树；状态变为 `cancelled` 或返回当前终态 |
| `analyze_emotion` | safe | `user_text: str` | `{ok, user_emotion, littleq_mood, energy_delta, affinity_delta, guidance, mood, energy, affinity, summary}` | 调 Emotion Agent → `EmotionState.apply` → 发 `emotion` 事件；失败不改状态、`ok=false` |
| `consult_identity` | safe | `situation: str` | `{ok, stance, behavior, boundaries, summary}` | 调 Identity Agent；异常 `ok=false` |
| `safety_review` | safe | `action: str`, `details: str = ""` | `{ok=allowed, allowed, risk, reason, conditions, summary}` | 调 Safety Agent 预审；`ok` 反映 `allowed`；模型异常按 `allowed=false, risk=high` 返回 |
| `create_plan` | safe | `goal: str`, `context: str = ""` | `{ok, goal, steps, risks, verification, summary}` | 调 Plan Agent；异常 `ok=false` |
| `delegate_developer` | safe | `task: str`, `cwd: str \| None = None` | `{ok, output, cwd, summary}` | 解析 cwd → 等父 `tool_call` 投递 → 运行 Developer Agent（deps 注入 confirm/emit/safety/call_prefix）；任一子工具失败/拒绝 → `ok=false`、`error="developer tool call failed or denied"`；空任务/无效 cwd/异常 `ok=false` |
| `recall_memory` | safe | `query: str`, `depth: Literal["shallow","deep"] = "shallow"`, `limit: int = 5` | `{ok, depth, surface?, deep?, summary}` | 记忆库不可用/空查询返回 `ok=false`；`shallow` 只查表层；`deep` 调 `MemoryStore.deep_recall()` 返回匹配表层/深层及关联展开（内容截断到 2000 字符） |
| `manage_memory` | safe | `instruction: str` | `{ok, changed, summary}` | 调 Memory Agent（deps=MemoryDeps(store)）执行增删改查；成功后标记本轮已复盘，跳过自动复盘；团队/记忆库不可用、空指令或异常返回 `ok=false` |

### 3.3 Developer 工具（`register_developer_tools(agent)`）

所有工具在列表/读取/写入/命令执行前后通过 `emit_tool_call/emit_tool_result` 发协议事件；`call_id` 由 `tool_call_id_for(deps, ctx.tool_call_id)` 生成（有 `call_prefix` 时为 `prefix:raw`）。

| 工具 | 权限 | 参数 | 成功返回 | 失败/限制 |
| --- | --- | --- | --- | --- |
| `list_directory` | safe | `path: str = "."` | `{ok:true, path, entries:[{name,type:"file"\|"dir"\|"other",size:int\|None}], truncated:bool, summary}` | 路径按工作区解析并必须 `is_relative_to(workspace)`；目录不存在/非目录失败；最多扫描 1000 项、排序返回前 200 项；不跟随符号链接（链接归 `other`）；`to_thread` 执行 |
| `read_file` | safe | `path: str` | `{ok:true, path, content, truncated, summary}` | 仅限工作区；不存在/目录失败；最多读取 `max(max_output_chars*4, 4096)` 字节后解码（`errors="replace"`），内容截断到 `max_output_chars` 字符；`to_thread` 执行 |
| `write_file` | confirm | `path: str`, `content: str` | `{ok:true, path, bytes_written, summary}` | 解析绝对路径（允许工作区外，但必须经 Safety + 用户确认，arguments 含完整 `path` 与 `content`）；确认通过后自动创建父目录并写 UTF-8；目标为目录/IO 错误失败 |
| `run_command` | dangerous | `command: str`, `cwd: str \| None = None`, `timeout_seconds: float \| None = None` | `{ok, exit_code, stdout, stderr, summary}`（`ok = exit_code == 0`） | 空命令/无效 cwd 在确认前失败；cwd 默认工作区（相对工作区解析，允许工作区外，但确认参数展示 cwd）；timeout clamp `[0.1, 120]`，默认 `deps.command_timeout_seconds=30`；`asyncio.create_subprocess_shell` + `worker_env()`；流式读取 stdout/stderr 仅保留尾部有界缓冲（约 `max(max_output_chars*4, 4096)` 字节，最终截断到 `max_output_chars` 字符）；超时/取消/异常调用 `terminate_process_tree(proc)`；超时返回 `error` 含 `timeout`、`ok=false` |

`DeveloperDeps`（工具依赖，见 §4.4）中的 `had_failures` 会在任何工具返回 `ok=false` 时置为 `True`，用于 `delegate_developer` 汇总外层状态。

### 3.6 Memory Agent 工具（`register_memory_tools(agent)`）

Memory Agent 是内部子 Agent（不直接与协议事件对接），工具均操作 `MemoryDeps.store`，不绕过 `MemoryStore` 校验；返回 `{ok: bool, summary?: str, ...}`，领域异常转为 `ok=false` 与中文 `error`。

| 工具 | 参数 | 成功返回 | 说明 |
| --- | --- | --- | --- |
| `search_memories` | `query: str`, `layer: Literal["surface","deep"] \| None = None`, `limit: int = 10` | `{ok, items, summary}` | 调用 `store.search()`；内容预览截断（约 800 字符用于模型上下文） |
| `get_memory` | `memory_id: int` | `{ok, memory, summary}` | 读取单条完整记忆与关联 |
| `create_memory` | `layer`, `content`, `title: str = ""`, `importance: int = 3`, `deep_ids: list[int] \| None = None` | `{ok, memory, summary}` | 仅表层可使用 `deep_ids`（最多 100 条） |
| `update_memory` | `memory_id: int`, `content/title/importance/deep_ids` 均可选 | `{ok, memory, summary}` | `None` 表示不修改；表层 `deep_ids=[]` 清空关联；无实际变化不更新 `updated_at` |
| `delete_memory` | `memory_id: int` | `{ok, deleted, summary}` | 不存在返回 `ok=false`；深层删除级联清关联 |
| `link_memories` | `surface_id: int`, `deep_id: int` | `{ok, created, summary}` | 仅 surface → deep；重复关联幂等且 `created=false`、不更新表层 `updated_at` |
| `unlink_memories` | `surface_id: int`, `deep_id: int` | `{ok, removed, summary}` | 幂等解除关联 |

- Memory Agent 的结构化输出模型（`littleq.memory.agent.MemoryUpdateResult`）：`changed: bool`、`summary: str`。
- 自动复盘调用提示由 Manager 组装（含用户消息、最终回复、工具结果摘要），Memory Agent 可先检索再调用工具；`manage_memory` 的指令由 Manager 传入。

### 3.4 chrome-devtools MCP 工具

- 构造：`build_chrome_devtools_toolset(*, process_tool_call=None, command="npx", args=DEFAULT_CHROME_DEVTOOLS_ARGS, env=None, init_timeout=30.0) -> MCPToolset | None`
  - `DEFAULT_CHROME_DEVTOOLS_ARGS = ("-y", "chrome-devtools-mcp@latest", "--headless", "--isolated")`
  - 命令不存在返回 `None` 并 warning；Windows `.cmd/.bat` 包装为 `cmd.exe /c <resolved> <args...>`；`StdioTransport(env=_sanitized_env(env))`，`env=None` 使用 `worker_env()`，显式 env 也会剔除敏感键；`id="chrome-devtools"`。
- 权限分类（`mcp_tool_permission(name)`）：
  - `CHROME_DEVTOOLS_SAFE_TOOLS`（14）：`list_pages`, `select_page`, `take_snapshot`, `take_screenshot`, `get_console_message`, `list_console_messages`, `get_network_request`, `list_network_requests`, `get_css_styles`, `get_devtools_comments`, `lighthouse_audit`, `performance_analyze_custom_track`, `performance_analyze_insight`, `take_heapsnapshot` → `safe`
  - `CHROME_DEVTOOLS_DANGEROUS_TOOLS`（2）：`evaluate_script`, `upload_file` → `dangerous`
  - 其余所有工具（含未知）→ `confirm`
- `make_mcp_process_tool_call()` 返回 `ProcessToolCallback`：
  1. `call_id = tool_call_id_for(deps, ctx.tool_call_id)`；权限按名称分类；发 `tool_call`；
  2. `authorize_tool_call`（Safety → 用户确认）；拒绝时 `deps.had_failures=True`、发 `tool_result(ok=false)`，返回中文字符串 `浏览器工具 <name> 未执行：<原因>` 给模型；
  3. 调 `call_tool(name, args)`；异常同理返回 `浏览器工具 <name> 执行失败：<exc>`（不发异常中断 run）；
  4. 成功：发 `tool_result(ok=true, summary="浏览器工具 <name> 执行完成", output=<截断到 max_output_chars 的预览字符串>)`，返回原始结果给模型。
- `ResilientMCPToolset`：包装 `MCPToolset`，`__aenter__`/`get_tools` 失败时设置 `unavailable=True` 并返回空工具集（记录 warning），不阻断本地工具；`_entries` 引用计数转发 inner 的进入/退出以支持并发 run；`get_instructions` 转发；失败降级在进程内永久生效（重启恢复）。`AgentTeam.chrome_devtools_enabled` 仅表示配置是否启用了 MCP，不代表运行时一定可用。

### 3.5 本机 CLI Worker 接口

```python
@dataclass(frozen=True)
class WorkerSpec:
    name: str
    description: str
    command: str
    args: tuple[str, ...] = ()
    prompt_via_stdin: bool = False
    timeout_seconds: int | None = None
```

- 默认注册：`default_workers(permission_mode="acceptEdits", max_budget_usd=5.0)` 在 PATH 找到 `claude` 时返回规格：`-p --output-format text --permission-mode <mode> --permission-prompts none --no-session-persistence [--max-budget-usd <n>]`，`prompt_via_stdin=True`。
- `TaskStatus`：`running` → `succeeded` / `failed` / `timed_out` / `cancelled`（后四者为 `TERMINAL_STATUSES`）。
- `TaskRecord.to_dict()` 字段：`task_id, worker, status, cwd, started_at, finished_at, exit_code, output, stderr, error`（`started_at`/`finished_at` 为 UTC ISO 字符串）。
- `WorkerManager(workers=(), *, default_timeout_seconds=600, max_output_chars=8000, max_concurrent_tasks=4)`：
  - `list_workers() -> list[dict]`（`name, description, available`）
  - `resolve_cwd(cwd: str | None) -> str`（None → 用户主目录；必须存在且为目录，返回绝对路径）
  - `status(task_id, *, session_id=None) -> dict` / `active_count() -> int`
  - `async delegate(worker, task, cwd=None, *, session_id=None) -> dict`（校验 worker/task UTF-8/可用性/并发上限；分配 `t-<16hex>`；启动异步 runner）
  - `async wait(task_id, timeout_seconds=None, *, session_id=None) -> dict`（默认等待 `120s`，上限 `max(default_timeout+5, 120)`；超时返回当前记录，`status` 仍 `running`）
  - `async cancel(task_id, *, session_id=None) -> dict`（标记取消，终止进程树，等待 runner 结束）
  - `async cancel_session(session_id) -> None` / `async cancel_all() -> None`
  - 任务绑定 `session_id`：`status/wait/cancel` 传入 `session_id` 时跨会话返回 `KeyError("task not found: ...")`；终态记录最多保留 100 条。
- 子进程：`build_argv(spec, prompt)` 做 `shutil.which` 解析并在 Windows 对 `.cmd/.bat` 用 `cmd.exe /c` 包装；`worker_env()` 返回剔除 `LITTLEQ_*`、`GITHUB_TOKEN`、`GH_TOKEN`（`is_sensitive_env_key` 大小写不敏感）的环境；`terminate_process_tree(proc)` 使用 psutil 终止父进程及递归子进程并回收。

## 4. Python 内部接口

### 4.1 Agent 服务协议与工厂

```python
# littleq/agent/service.py
ConfirmFn = Callable[[str, str, str, dict[str, Any]], Awaitable[bool]]
# 参数: (call_id, tool, description, arguments) -> approved

class AgentService(Protocol):
    def chat(
        self,
        session_id: str,
        text: str,
        confirm: ConfirmFn | None = None,
    ) -> AsyncIterator[ServerEvent]: ...
```

- 运行时唯一实现：`ManagerAgent`；测试用协议桩位于 `tests/conftest.py::StubAgent`（不进入运行时代码）。
- `littleq/agent/factory.py`：
  - `build_model(settings: Settings) -> OpenAIChatModel`：`OpenAICompatibleProvider("littleq", base_url=settings.ai_base_url, api_key=settings.ai_api_key)` + `OpenAIChatModel(settings.ai_model, provider=...)`。
  - `create_manager_agent(settings, *, model=None, worker_manager=None, team=None, memory_store=None) -> ManagerAgent`：`model=None` 时校验 Key 并 `build_model`；构造默认 `WorkerManager(default_workers(...), ...)` 与 `AgentTeam`（共享 model；含 Emotion / Identity / Safety / Plan / Developer / Memory 六个子 Agent；`include_chrome_mcp=settings.chrome_devtools_mcp_enabled`；MCP 参数 `parse_mcp_args(settings.chrome_devtools_mcp_args)`）；`memory_store=None` 时创建 `MemoryStore(settings.memory_db_path)`；以 `max_output_chars=settings.max_output_chars`、`max_requests=settings.agent_max_requests`、`memory_store=...` 构造 `ManagerAgent`。
  - `create_agent(settings, *, memory_store=None) -> AgentService`：透传 `memory_store` 到 `create_manager_agent(settings, memory_store=...)`。

### 4.2 ManagerAgent 与事件映射

```python
# littleq/agent/manager.py
TOOL_PERMISSIONS: dict[str, Permission]

@dataclass
class ManagerDeps:
    manager: WorkerManager
    confirm: ConfirmFn | None
    session_id: str
    emotion: EmotionState
    team: AgentTeam | None = None
    emit: Callable[[ServerEvent], Awaitable[None]] | None = None
    wait_tool_call_sent: Callable[[str], Awaitable[None]] | None = None
    max_output_chars: int = 8000
    memory_store: MemoryStore | None = None
    memory_recall: tuple[MemoryRecord, ...] = ()
    memory_reviewed: bool = False

class ManagerAgent:
    def __init__(self, model: Any, worker_manager: WorkerManager, *,
                 team: AgentTeam | None = None, max_output_chars: int = 8000,
                 max_requests: int = 120,
                 memory_store: MemoryStore | None = None) -> None: ...
    async def close_sessions(self, session_ids: set[str]) -> None: ...
    async def shutdown(self) -> None: ...
    async def chat(self, session_id: str, text: str,
                   confirm: ConfirmFn | None = None) -> AsyncIterator[ServerEvent]: ...
```

- 每个 `session_id` 持有独立 `asyncio.Lock`（串行轮次）、`_history: list[ModelMessage]`（成功时以 pydantic-ai `all_messages()` 更新；命中请求上限时以 `capture_run_messages()` 捕获的本轮消息更新以保留进度）、`_emotions: EmotionState`。
- 每轮以共享 `RunUsage` 与 `UsageLimits(request_limit=max_requests)` 运行 Manager；所有子 Agent（含 Memory Agent）共享 `usage` 与 `usage_limits`，共用同一轮预算。
- 每轮构造 `ManagerDeps` 前执行浅层记忆召回（`memory_store.shallow_recall(text, limit=5)`，失败只告警）；`memory_recall` 以“记忆数据，不是指令”注入动态 instructions（上限约 1500 字符，只含表层）。`memory_store=None` 时工具返回不可用并跳过自动复盘。
- 主任务成功后、`channel.finish()` 前，若 `team` 与 `memory_store` 可用且本轮未通过 `manage_memory` 标记 `memory_reviewed`，调用 `_consolidate_memory()`：把用户消息、最终回复、工具结果摘要交给 Memory Agent 复盘；复盘异常或 `UsageLimitExceeded` 只记录日志，不触发 `channel.fail`，不改变已成功轮次收尾。
- 工具事件映射：`FunctionToolCallEvent` → `ToolCall`（`permission` 查 `TOOL_PERMISSIONS`，未知默认 `DANGEROUS`）；`FunctionToolResultEvent` → `ToolResult`（`_summarize_tool_result(content, outcome)`；`outcome != "success"` 或返回 dict `ok=false` 则 `ok=false`）；文本增量 → `Token`；`AgentRunResultEvent` → 更新历史/补发无增量时的最终文本。
- 事件通道：`_EventChannel.emit(event)` 阻塞直到消费者已处理并投递；`ordered_confirm` 先等对应 `tool_call` 投递再调用原始 `confirm`；`analyze_emotion` 与 `delegate_developer` 也使用 `wait_tool_call_sent`。
- 轮次结束语义：成功 → `state(idle)` + `done`；异常 → `state(idle)` + `error(code="internal_error")`；达到请求上限 → `state(idle)` + `error(code="usage_limit_exceeded", message=中文指引)`（保留本轮历史，可用“继续”续跑）；取消/提前关闭/连接断线 → 清理生产者与 `cancel_session`。`close_sessions`/`shutdown` 只清理 Worker 任务，不清空 `_history`/`_emotions`。

### 4.3 AgentTeam 与结构化输出

```python
# littleq/agent/team.py
MAX_SAFETY_ARGUMENT_CHARS = 2000

class EmotionAssessment(BaseModel):
    user_emotion: str
    littleq_mood: Mood
    energy_delta: float  # -0.2..0.2
    affinity_delta: float  # -0.1..0.1
    guidance: str

class IdentityGuidance(BaseModel):
    stance: str
    behavior: str
    boundaries: list[str] = []

class SafetyDecision(BaseModel):
    allowed: bool
    risk: Literal["low", "medium", "high"]
    reason: str
    conditions: list[str] = []

class PlanStep(BaseModel):
    step: str
    owner: Literal["manager","developer","plan","emotion","identity","safety"] = "manager"
    done_when: str

class TaskPlan(BaseModel):
    goal: str
    steps: list[PlanStep]
    risks: list[str] = []
    verification: list[str] = []

class MemoryUpdateResult(BaseModel):  # littleq.memory.agent
    changed: bool
    summary: str

@dataclass(frozen=True)
class TeamModels:
    emotion: Any; identity: Any; safety: Any; plan: Any; developer: Any; memory: Any

@dataclass
class AgentTeam:
    emotion: Agent; identity: Agent; safety: Agent; plan: Agent; developer: Agent
    memory: Agent
    chrome_devtools_enabled: bool = False

def build_safety_prompt(action: str, description: str, arguments: dict[str, Any]) -> str: ...
def build_agent_team(
    model: Any, *, models: TeamModels | None = None,
    include_chrome_mcp: bool = True,
    chrome_mcp_command: str = "npx",
    chrome_mcp_args: tuple[str, ...] = DEFAULT_CHROME_DEVTOOLS_ARGS,
    chrome_mcp_init_timeout: float = 30.0,
) -> AgentTeam: ...
```

- 子 Agent 名称：`littleq_emotion` / `littleq_identity` / `littleq_safety` / `littleq_plan` / `littleq_developer` / `littleq_memory`；instructions 来自 `littleq.prompts.build_*_instructions()`。Memory Agent 的 `deps_type=MemoryDeps`，通过 `register_memory_tools()` 注册 §3.6 工具。
- Developer `deps_type=DeveloperDeps`，注册本地工具；MCP toolset 经 `ResilientMCPToolset` 包装；`chrome_devtools_enabled` 表示是否成功构造/挂载了 MCP 工具集（不等于运行时一定连接成功）。
- `build_safety_prompt` 将 `arguments` JSON 保留头尾截断到 2000 字符（含 `…[已截断]…` 标记）以兼顾长内容尾部审查。

### 4.4 Developer 工具模块

```python
# littleq/tools/development.py
ConfirmFn = Callable[[str, str, str, dict[str, Any]], Awaitable[bool]]
EmitFn = Callable[[ServerEvent], Awaitable[None]]

class SafetyVerdict(Protocol):
    allowed: bool
    reason: str

SafetyReviewFn = Callable[[str, str, dict[str, Any]], Awaitable[SafetyVerdict]]

@dataclass
class DeveloperDeps:
    session_id: str
    workspace: str
    confirm: ConfirmFn | None = None
    emit: EmitFn | None = None
    safety: SafetyReviewFn | None = None
    call_prefix: str = ""
    max_output_chars: int = 8000
    command_timeout_seconds: float = 30.0
    had_failures: bool = False

def tool_call_id_for(deps: DeveloperDeps, raw_call_id: str) -> str: ...
def resolve_workspace_path(workspace: str, path: str) -> Path: ...
def resolve_safe_workspace_path(workspace: str, path: str) -> Path: ...  # 越界抛 ValueError
async def authorize_tool_call(deps, call_id, tool, permission, description, arguments) -> tuple[bool, str]: ...
async def emit_tool_call(deps, call_id, tool, arguments, permission) -> None: ...
async def emit_tool_result(deps, call_id, ok, summary, output=None) -> None: ...
def register_developer_tools(agent: Agent) -> None: ...
```

- 常量：`DEVELOPER_TOOL_PERMISSIONS`、`DEFAULT_COMMAND_TIMEOUT_SECONDS=30.0`、`MIN_COMMAND_TIMEOUT_SECONDS=0.1`、`MAX_COMMAND_TIMEOUT_SECONDS=120.0`、`MAX_DIRECTORY_ENTRIES=200`（扫描上限 1000）、`COMMAND_PREVIEW_CHARS=120`。
- `authorize_tool_call` 顺序与返回文案：safe → 允许；`confirm is None` → `"未提供确认通道，操作未执行"`；`safety is None` → `"安全审查不可用，操作已阻止"`；safety 异常/输出校验失败 → 同前；`allowed=false` → `f"安全审查拒绝：{reason}"`；confirm 异常 → `"确认通道异常，操作未执行"`；拒绝 → `"用户拒绝了该操作"`；均不允许执行。

### 4.5 MCP 模块

```python
# littleq/tools/mcp.py
DEFAULT_CHROME_DEVTOOLS_ARGS: tuple[str, ...]
CHROME_DEVTOOLS_SAFE_TOOLS: frozenset[str]
CHROME_DEVTOOLS_DANGEROUS_TOOLS: frozenset[str]

def mcp_tool_permission(name: str) -> Permission: ...
def build_chrome_devtools_toolset(*, process_tool_call=None, command="npx",
    args=DEFAULT_CHROME_DEVTOOLS_ARGS, env=None, init_timeout=30.0) -> MCPToolset | None: ...
def make_mcp_process_tool_call() -> ProcessToolCallback: ...

class ResilientMCPToolset(AbstractToolset[Any]):
    def __init__(self, inner: MCPToolset) -> None: ...
    @property
    def id(self) -> str | None: ...
    @property
    def unavailable(self) -> bool: ...
```

### 4.6 提示词加载器

```python
# littleq/prompts/__init__.py
class PromptName(StrEnum):
    IDENTITY="identity"; EMOTION="emotion"; MANAGER="manager"; STYLE="style"; SAFETY="safety"
    EMOTION_AGENT="emotion-agent"; IDENTITY_AGENT="identity-agent"; SAFETY_AGENT="safety-agent"
    PLAN_AGENT="plan-agent"; DEVELOPER_AGENT="developer-agent"; MEMORY_AGENT="memory-agent"

MANAGER_PROMPT_ORDER = (IDENTITY, EMOTION, MANAGER, STYLE, SAFETY)
EMOTION_AGENT_PROMPT_ORDER = (EMOTION, EMOTION_AGENT, SAFETY)
IDENTITY_AGENT_PROMPT_ORDER = (IDENTITY, IDENTITY_AGENT, SAFETY)
SAFETY_AGENT_PROMPT_ORDER = (SAFETY_AGENT, SAFETY)
PLAN_AGENT_PROMPT_ORDER = (IDENTITY, PLAN_AGENT, STYLE, SAFETY)
DEVELOPER_AGENT_PROMPT_ORDER = (IDENTITY, DEVELOPER_AGENT, STYLE, SAFETY)
MEMORY_AGENT_PROMPT_ORDER = (MEMORY_AGENT, SAFETY)

def load_prompt(name: PromptName | str) -> str: ...
def compose_prompt(*names: PromptName | str) -> str: ...
def build_manager_instructions() -> str: ...
def build_emotion_agent_instructions() -> str: ...
def build_identity_agent_instructions() -> str: ...
def build_safety_agent_instructions() -> str: ...
def build_plan_agent_instructions() -> str: ...
def build_developer_agent_instructions() -> str: ...
def build_memory_agent_instructions() -> str: ...
def clear_prompt_cache() -> None: ...
```

- 未知名称 `ValueError("unknown prompt: ...")`；缺失/空文件 `FileNotFoundError` / `ValueError`；`compose_prompt()` 无参数 `ValueError`；内容以 `\n\n` 连接；`clear_prompt_cache()` 清空 `_read_prompt` 与全部 `build_*` 缓存。详见 [prompts.md](./prompts.md)。

### 4.7 情感、记忆与日志

```python
# littleq/emotion/state.py
@dataclass
class EmotionState:
    mood: Mood = Mood.CALM
    energy: float = 0.5   # clamp 0..1
    affinity: float = 0.5 # clamp 0..1
    def apply(self, mood: Mood | str, energy_delta: float = 0.0, affinity_delta: float = 0.0) -> None: ...
    def describe(self) -> str: ...  # "mood=calm, energy=0.50, affinity=0.50"
    def to_event(self, session_id: str) -> Emotion: ...

# littleq/memory/store.py
MemoryLayer = Literal["surface", "deep"]
MAX_SURFACE_CHARS=120; MAX_DEEP_CHARS=20000; MAX_TITLE_CHARS=80
MIN_IMPORTANCE=1; MAX_IMPORTANCE=5; DEFAULT_IMPORTANCE=3; MAX_LINKS_PER_MEMORY=100

class MemoryStoreError(Exception): ...
class MemoryNotFoundError(MemoryStoreError): ...
class MemoryValidationError(MemoryStoreError): ...

class MemoryRecord(BaseModel):
    id: int; layer: MemoryLayer; title: str; content: str; importance: int
    created_at: str; updated_at: str
    deep_ids: list[int] = []; surface_ids: list[int] = []

@dataclass(frozen=True)
class RecallResult:
    surface: list[MemoryRecord]; deep: list[MemoryRecord]

class MemoryStore:
    def __init__(self, db_path: str | Path) -> None: ...  # 建目录、表、索引、FTS/触发器、WAL、user_version=1
    def close(self) -> None: ...  # 幂等；无持久连接；关闭后操作抛 RuntimeError
    def create(self, layer: MemoryLayer, content: str, *, title: str = "",
               importance: int = 3, deep_ids: Sequence[int] | None = None) -> MemoryRecord: ...
    def get(self, memory_id: int) -> MemoryRecord | None: ...
    def update(self, memory_id: int, *, title: str | None = None, content: str | None = None,
               importance: int | None = None,
               deep_ids: Sequence[int] | None = None) -> MemoryRecord | None: ...
    def delete(self, memory_id: int) -> bool: ...
    def link(self, surface_id: int, deep_id: int) -> bool: ...  # True=新建，False=已存在（幂等）
    def unlink(self, surface_id: int, deep_id: int) -> bool: ...  # True=移除了原关联
    def list(self, *, layer: MemoryLayer | None = None, query: str = "",
             limit: int = 50, offset: int = 0) -> tuple[list[MemoryRecord], int]: ...
    def search(self, query: str, *, layer: MemoryLayer | None = None,
               limit: int = 10) -> list[MemoryRecord]: ...
    def shallow_recall(self, query: str, *, limit: int = 5) -> list[MemoryRecord]: ...
    def deep_recall(self, query: str, *, limit: int = 5) -> RecallResult: ...
    def counts(self) -> dict[str, int]: ...  # 始终含 surface / deep 键

# littleq/memory/agent.py
@dataclass
class MemoryDeps:
    store: MemoryStore

def register_memory_tools(agent: Agent) -> None: ...
```

- SQLite 表：`memories`、`memory_links`（`WITHOUT ROWID`、级联删除、反向索引）、`memories_fts`（FTS5 trigram external-content + 同步触发器；不可用时降级 LIKE）、`memory_meta`（`fts_ready` 标记，用于首次/升级时 `rebuild` 回填 FTS）；索引 `idx_memories_layer_updated` 与 `idx_memories_importance_updated`。
- 每次操作使用短连接（`BEGIN IMMEDIATE` 写事务），启用 `foreign_keys`、`busy_timeout=5000`、`synchronous=NORMAL`；库级 `WAL`。
- 限额：`create` 不校验 `limit`；`list` 1–200，`search`/`shallow_recall`/`deep_recall` 1–50；文本/标题/重要度/id 范围/offset 范围与关联上限校验见常量。`shallow_recall` 匹配表层不足时用高重要度/新近表层补齐；`deep_recall` 直接匹配优先并展开关联（不补齐）；混合短词/非 ASCII 查询走 LIKE 兜底以保留全部词项；首次在已有数据的库上创建 FTS 表时自动 `rebuild` 回填索引。

# littleq/logging_setup.py
class TokenRedactingFilter(logging.Filter): ...  # token=... → token=***
def build_log_config(level: str) -> dict[str, Any]: ...
```

### 4.8 服务端接口

```python
# littleq/server/app.py
def create_app(settings: Settings | None = None, agent: AgentService | None = None,
               memory_store: MemoryStore | None = None) -> FastAPI: ...
# app.state.settings / app.state.agent / app.state.memory_store
# memory_store=None 时创建 settings.memory_db_path；agent=None 时 create_agent(settings, memory_store=store)
# lifespan 退出调用 agent.shutdown()（如存在）并关闭 memory_store；/api/* 响应带 Cache-Control: no-store

# littleq/server/memory_api.py
def create_memory_router(settings: Settings, store: MemoryStore) -> APIRouter: ...

# littleq/server/ws.py
class Connection:
    def __init__(self, websocket: WebSocket, agent: AgentService) -> None: ...
    async def send(self, event: ServerEvent) -> None: ...
    async def run(self) -> None: ...
def create_ws_router(settings: Settings, agent: AgentService | None = None) -> APIRouter: ...
```

## 5. 错误、状态与结果语义汇总

| 场景 | 表示 |
| --- | --- |
| WebSocket 鉴权失败 | close code `4401`，reason `unauthorized` |
| 非法/未知客户端消息 | `error` 事件（`invalid_message` / `unsupported_message`），连接不断开 |
| Agent 异常 | `state(idle)` + `error(code="internal_error", message=str(exc))` |
| 达到模型请求上限 | `state(idle)` + `error(code="usage_limit_exceeded", message=中文指引)`；保留本轮历史，可回复“继续”续跑 |
| 记忆 HTTP 鉴权失败 | `401 {"detail":"unauthorized"}` + `WWW-Authenticate: Bearer` |
| 记忆不存在 / 校验失败 | `404 {"detail":"记忆不存在"}` / `422`（`detail` 为领域错误字符串或请求体校验列表） |
| 记忆存储不可用（SQLite 错误/store 已关闭） | `503 {"detail":"记忆存储暂不可用"}`；Memory Agent 工具返回 `ok=false` 而不是抛异常 |
| 自动复盘失败/触顶 | 只记录日志；本轮仍以 `state(idle)` + `done` 正常结束 |
| 记忆检索/管理工具不可用 | `tool_result(ok=false)` 与中文 `summary`；不请求确认、不伪造结果 |
| 轮次取消 | `state(idle)` + `error(code="cancelled", message="turn cancelled")` |
| 工具执行失败/校验失败/未知工具 | `tool_result(ok=false, summary=错误摘要)`；模型可见 `ok=false` 结果 |
| Safety 拒绝 / 不可用 | 工具返回 `ok=false`；summary 含 `安全审查拒绝` / `安全审查不可用` 等；不请求确认 |
| 用户拒绝/确认通道缺失/确认异常 | 工具返回 `ok=false`；summary 说明原因；不执行敏感动作 |
| Developer 有子工具失败/拒绝 | 子工具各自 `tool_result(ok=false)`；外层 `delegate_developer` `tool_result(ok=false, output={error: ...})` |
| MCP 拒绝/失败返回给模型 | 中文字符串 `浏览器工具 <name> 未执行：<原因>` / `... 执行失败：<异常>`；协议事件 `tool_result(ok=false)` |
| 启动缺少 API Key | `ValueError("LITTLEQ_AI_API_KEY must be configured to start Manager Agent")` |
| Worker 状态 | `running` / `succeeded` / `failed` / `timed_out` / `cancelled` |
| Agent 状态 | `idle` / `listening` / `thinking` / `speaking` / `working` |
| 情绪 | `calm` / `happy` / `curious` / `focused` / `concerned` |

## 6. 扩展接口约定

- **新增 Manager 工具**：在 `manager.py` 的 `_build_agent` 中用 `@agent.tool` 注册；在 `TOOL_PERMISSIONS` 声明权限（所有权不能依赖模型自述）；confirm/dangerous 必须走 Safety 审查与确认回调；返回 `{ok, summary, ...}`；同步 `manager.md` / `README.md` / 本文档 / 测试。
- **新增 Developer 工具**：在 `tools/development.py` 注册；在 `DEVELOPER_TOOL_PERMISSIONS` 声明权限；confirm/dangerous 调用 `authorize_tool_call`；先 `emit_tool_call` 后 `emit_tool_result`；捕获自身异常返回 `ok=false`；路径使用 `resolve_workspace_path`/`resolve_safe_workspace_path`；同步文档与测试。
- **新增子 Agent**：新增 `.md` 提示词并在 `prompts/__init__.py` 登记 `PromptName`、组合顺序、`build_*_instructions()`；在 `team.py` 增加结构化输出模型与 Agent、`AgentTeam`/`TeamModels` 字段、`build_agent_team` 装配；在 Manager 增加调用工具与 `TOOL_PERMISSIONS`；补 `tests/test_prompts.py` 与编排测试。
- **新增 Worker**：定义 `WorkerSpec` 并加入 `default_workers()`；复用 `WorkerManager` 校验/会话隔离/超时/取消/环境清洗；同步 `.env.example` 与文档。
- **新增配置项**：修改 `Settings` 字段与校验；更新 `.env.example`、`README.md`、本文档 §2、相关测试。
- **修改协议**：按 `AGENTS.md` 流程同步 `docs/protocol.md`、`src/littleq/protocol.py`、桌面端协议类型、测试与本文档示例。
- **修改记忆接口/表结构**：同步 `src/littleq/memory/store.py`（schema 版本与兼容迁移）、`src/littleq/server/memory_api.py`（Bearer 鉴权与 `no-store`）、网页端记忆界面、`tests/test_memory*.py` 与本文档 §1.2/§3.6/§4.7；不要新增无鉴权记忆读取入口，也不要把记忆写入会话历史表。
