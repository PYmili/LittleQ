# 会话记录子系统（SQLite + 冷热分离 + 管理界面）开发计划

> 分支：`feat/conversation-records`
> 基线：`main @ 68dfa54`
> 状态：开发中
> 结果：[验收报告](../reports/conversation-records.md)（待完成）

## 1. 目标

为 LittleQ 增加独立的会话记录子系统：把 WebSocket 对话按 `session_id` 记录为可查询、可管理的历史；热数据以追加式 JSONL 中间文件承载，长时间未使用后归档写入 SQLite（冷数据），冷数据可供其他系统读取与总结；网页端增加会话记录管理界面。

## 2. 范围

### 2.1 冷热模型

- **热数据（hot）**：最近仍有活动的会话。每次记录直接追加到 `LITTLEQ_DATA_DIR/conversations-hot/<hash>.jsonl`（JSON Lines，追加式中间文件，O(1) 写入；首行 header，`message` 行保存消息/工具事件，`rename` 行保存改名）。服务重启时从 JSONL 恢复热会话。
- **冷数据（cold）**：热会话最后一次活动时间超过 `LITTLEQ_CONVERSATION_COLD_AFTER_MINUTES`（默认 1440 分钟 = 24 小时）后，由后台清理任务（每 60 秒检查一次；启动时先检查一次）将其归档到 SQLite 并删除 JSONL。归档后会话从热文件移入 SQLite，供列表、搜索、其他系统总结使用。
- **重新活跃**：对已冷会话追加新事件时，自动从 SQLite 提升回热会话（完整内容写回 JSONL、删除 SQLite 行），继续追加；再次闲置后重新归档。
- **崩溃恢复**：
  - 归档（hot → cold）先把 `.jsonl` 重命名为 `.jsonl.flushing`，SQLite 事务提交后删除；若启动时发现 `.flushing` 且 SQLite 已有该会话，删除残留文件；若 SQLite 没有，恢复为 `.jsonl`。
  - 提升（cold → hot）先写出完整 `.jsonl.promoting`，删除 SQLite 行，再重命名为 `.jsonl`；启动时发现 `.promoting` 直接补完提升（替换为 `.jsonl` 并确保 SQLite 行已删除）。
  - JSONL 末尾损坏/截断行在读取时忽略并告警；记录正文不写日志。
- 配置：`Settings.conversation_db_path = data_dir / "conversations.db"`、`Settings.conversation_hot_dir = data_dir / "conversations-hot"`、`conversation_cold_after_minutes`（>0，默认 1440）。

### 2.2 SQLite 冷数据层（`src/littleq/conversations/store.py`）

- 表设计：
  - `conversations(session_id TEXT PRIMARY KEY, title TEXT, created_at TEXT, updated_at TEXT, archived_at TEXT, message_count INTEGER, turn_count INTEGER, preview TEXT)`，`WITHOUT ROWID`；索引 `(updated_at DESC, session_id DESC)` 与 `(archived_at DESC, session_id DESC)`。
  - `conversation_messages(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT REFERENCES conversations ON DELETE CASCADE, seq INTEGER, turn_id TEXT, role TEXT, kind TEXT, content TEXT, meta TEXT, created_at TEXT, UNIQUE(session_id, seq))`；`role ∈ user/assistant/tool/system`，`kind ∈ text/tool_call/tool_result/error`；`meta` 为 JSON 对象（工具调用参数/结果、错误码等）。
  - `conversation_messages_fts`：FTS5 external-content（`content='conversation_messages'`，`content_rowid='id'`，`tokenize='trigram'`）+ INSERT/DELETE/UPDATE 触发器；`conversation_meta('fts_ready')` 标记首次/升级时 `rebuild` 回填。
  - `PRAGMA journal_mode=WAL`、每连接 `foreign_keys=ON`、`busy_timeout=5000`、`synchronous=NORMAL`；写操作短连接 `BEGIN IMMEDIATE`；与 `MemoryStore` 相同不长期持锁。
- 性能与约束：
  - 会话内容/标题/tool meta 均有长度上限（消息正文 50,000 字符、标题 80 字符、工具 meta JSON 16,000 字符，超出截断并标记）；`session_id` ≤256 字符。
  - 热文件名为 `sha256(session_id)[:32].jsonl`，避免路径穿越；单进程内用 `threading.RLock` 串行化热缓存/文件/归档操作。
  - SQLite 只存冷会话；列表合并热/冷并用 `(updated_at DESC, session_id DESC)` 排序，支持分页且热冷交错时不重不漏。
  - 搜索：标题 LIKE + 消息 FTS5 trigram（中文 3 字滑窗 OR，短词/混合短词回落转义 LIKE）；热会话在内存缓存中做等价匹配。
- API（Python）：
  - 数据：`ConversationSummary`、`ConversationMessage`、`ConversationDetail`。
  - `ConversationStore(db_path, hot_dir, cold_after_seconds=86400)`：`append_entry(session_id, *, turn_id, role, kind, content, meta=None, now=None)`、`set_title(session_id, title)`、`list_sessions(query="", state=None, limit=50, offset=0) -> (items, total, counts)`、`get_session(session_id)`、`delete_session(session_id)`、`sweep_idle(now=None) -> int`、`counts() -> {hot, cold}`、`close()`；异常 `ConversationStoreError/NotFoundError/ValidationError`。
  - 标题：首条用户消息自动生成（折叠空白，最多 40 字符），改名后覆盖；`title` 为空时返回自动标题/“新会话”。

### 2.3 记录管线与 WebSocket 集成

- 新增 `src/littleq/conversations/recorder.py`：`ConversationTurnRecorder` 负责把一轮对话转为存储条目。
  - `chat` 开始记录用户消息（`role=user, kind=text`）；工具事件记录 `tool_call` / `tool_result`（`role=tool`，meta 保存 call_id/name/permission/arguments 或 call_id/ok/output）；流式 `token` 在内存聚合，结束/出错/取消时写成单条 `assistant` 消息（有文本时）；`done` 正常结束；带 `session_id` 的 `error` 记录 `role=system, kind=error`（meta 含 code）；取消/异常也记录终止错误条目。
  - 每一轮生成一个 `turn_id`；所有记录失败只写告警日志（不输出正文、不打印 token），绝不影响对话/协议事件；记录调用在事件发送前完成，保证顺序与对话一致。
- `ws.py`：`Connection` 接收可选 `ConversationStore`，在 `_run_chat` 中创建/驱动 recorder；覆盖正常 `done`、agent 抛错、`Error` 事件、`cancel`、同会话新 `chat` 替换、连接断开取消等终止路径。
- `app.py`：`create_app(..., conversation_store=None)` 创建/共享 `ConversationStore`，传给 `create_ws_router` 与 `/api/conversations`，挂到 `app.state.conversation_store`；lifespan 启动时执行一次 `sweep_idle` 并启动后台定时清理协程，退出时取消协程并关闭 store。
- 不改 WebSocket 协议 v1 字段/事件类型。

### 2.4 HTTP 管理接口（`src/littleq/server/conversation_api.py`）

- 前缀 `/api/conversations`，全部要求 `Authorization: Bearer <token>`（`hmac.compare_digest`），失败 401 + `WWW-Authenticate: Bearer`；所有响应 `Cache-Control: no-store`。
- `GET /api/conversations?q=&state=hot|cold&limit=&offset=` → `{items, total, counts: {"hot": n, "cold": n}}`；`items` 为会话摘要。
- `GET /api/conversations/{session_id}` → 会话详情 `{..., messages: [...]}`（热/冷均可读）。
- `PATCH /api/conversations/{session_id}` body `{"title": "..."}` → 更新标题（1–80 字符，去首尾空白）；`DELETE /api/conversations/{session_id}` → 204。
- 校验 422、缺失 404、存储不可用 503；错误详情中文；仅只读/改名/删除，不提供人工新建消息接口。

### 2.5 网页端会话记录界面（`/ui/`）

- 沿用 true-black-flat 设计令牌/字体/品牌，遵循 `ui-ux-pro-max` 与 `design-taste-frontend` 的 app-screen 规则；不引入框架/外链。
- 顶栏模式切换变为“对话 / 会话 / 记忆”；移动端视图标签新增“会话”（对话、团队、轨迹、会话、记忆）。
- 会话工作区（与记忆工作区一致的列表 + 详情双栏，移动端单栏切换）：
  - 左侧：标题/说明（热/冷语义与计数）、刷新、搜索（防抖）、全部/热/冷筛选（带计数）、会话列表（标题、状态徽标、末条消息预览、消息/轮次数、更新时间），支持“加载更多”（limit 50），骨架/空/错误/未授权状态。
  - 右侧：会话阅读视图（标题、状态、时间/消息数/轮次/ID 元数据、操作：重命名、删除）；消息时间线区分用户、小Q、工具调用/结果（可展开查看参数/输出）与错误；空状态提示从左侧选择。
  - 重命名：原生 `<dialog>` 表单，校验 1–80 字符，保存后更新列表/详情并保留焦点；删除：原生确认弹窗展示标题，确认/取消，删除后选中相邻项或空态并处理焦点；未保存/进行中请求防重复；过期请求结果忽略。
  - 响应式：桌面、平板、手机、矮视口无横向溢出；手机列表↔详情切换与返回；长内容换行、内部滚动可达；支持键盘与读屏状态播报。
- 会话模式下的刷新：进入模式、WS `done`/带 session 的 `error`、手动刷新；不改变现有对话行为。

### 非目标

- 不把旧会话记录回灌为 Manager 的模型上下文（不做“继续旧会话”）；不修改桌面端、协议 v1 或聊天页会话生成逻辑。
- 不自动调用模型总结会话；只提供冷数据读取/导出基础（API 与 SQLite），供其他系统总结。
- 不做向量检索、全文附件/语音转写、多用户隔离或云端同步。
- 不改动记忆系统数据与接口。

### 2.6 文档

- 更新 `README.md`、`AGENTS.md`、`docs/architecture.md`、`docs/interfaces.md`、`docs/development.md`、`docs/tech-selection.md`、`docs/README.md`、`docs/protocol.md`（说明记录行为，不变更消息结构）、`.env.example`；新增本计划与验收报告、界面截图。

## 3. 任务拆分（子代理）

- 后端存储/API：新模块 `conversations/store.py`、`conversations/recorder.py`、`conversations/__init__.py`、`server/conversation_api.py`，以及 `tests/test_conversations.py`、`tests/test_conversation_api.py`。
- 网页端：`web/index.html`、`web/styles.css`、`web/app.js`、`tests/test_web.py`，设计说明与截图供主代理浏览器验收。
- 主代理：config/app/ws 集成、记录管线测试、文档、性能基准、chrome-devtools UI 验收、PR/合并/收尾。
- 独立审查：后端/存储/并发/安全 1 位，网页端/可访问性/契约 1 位；修复后同一审查代理复核增量。

## 4. 验收标准

- [ ] 热会话仅落 JSONL（SQLite 无行），冷会话仅落 SQLite（JSONL 已删除）；空闲阈值后自动归档；冷会话新消息可提升回热并再次归档；重启可恢复热数据；`.flushing`/`.promoting`/损坏尾行恢复测试通过
- [ ] 会话与消息表、索引、级联删除、FTS5/触发器/回填、WAL 生效；中文/英文/短查询/混合查询、热冷合并搜索与分页、标题搜索、排序与计数测试通过
- [ ] WebSocket 记录正常回复、工具调用/结果、`Error`、取消、同会话替换、连接断开；记录失败不影响对话；取消/异常部分回复不丢失
- [ ] `/api/conversations` 鉴权、列表/详情/改名/删除、校验、404/422/503、`no-store` 测试通过
- [ ] 网页端在桌面/平板/手机/矮视口通过 chrome-devtools 验收：列表、搜索、筛选、详情、工具事件展开、重命名、删除确认/取消、空/错误/401 态、移动端返回、无横向溢出、正常流程 0 console error
- [ ] 全量 pytest、ruff check、ruff format --check src tests 通过；性能基准有可复现数据；设计 lint 记录结果
- [ ] 独立审查无遗留 blocker/major，验收报告完成

## 5. 风险与回滚

| 风险 | 处理 |
| --- | --- |
| 冷热迁移崩溃导致数据丢失/重复 | `.flushing`/`.promoting` 两阶段文件 + 启动恢复；SQLite 删除后插入幂等；专门恢复测试 |
| 热文件并发/记录阻塞对话 | Store 全局 `RLock` 串行化；记录失败只告警不抛出；JSONL append O(1)；后台归档放线程执行 |
| 会话搜索/列表退化为全表扫描 | FTS5 trigram + 提取短词回落 LIKE；`updated_at` 索引；热缓存内存匹配；基准测试覆盖冷数据量 |
| 长内容/恶意 session_id 路径穿越 | session_id 哈希文件名、长度校验、正文/meta 截断；API 仅改名/删除且 Bearer 鉴权 |
| 隐私/日志泄露 | 记录正文不写日志；401/503 不泄露内部错误；HTTP `no-store`；本地 SQLite/JSONL 未加密，依赖回环与鉴权 |
| 内存增长（热会话缓存） | 热会话受空闲阈值与定时归档约束；仅保留热会话 |
| 兼容既有测试/行为 | `Connection`/router 记录组件可选；默认不改协议；全量回归 259 基线 |
| 回滚 | 新增 `conversations/`、`conversation_api.py` 与前端工作区，可 revert/移除；不迁移旧数据；删除新增数据文件即可 |
