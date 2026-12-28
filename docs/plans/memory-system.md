# 记忆系统（Memory Agent + SQLite + 管理界面）开发计划

> 分支：`feat/memory-system`
> 基线：`main @ 8299b6f`
> 状态：已合并（PR [#8](https://github.com/PYmili/LittleQ/pull/8)，merge commit `ec94799`）
> 结果：[验收报告](../reports/memory-system.md)

## 1. 目标

为 LittleQ 增加独立的长期记忆子系统（不是会话记录），实现表层/深层两层文本记忆、SQLite 持久化、Memory Agent 增删改查、任务前浅层检索、卡壳时深度检索、任务完成后自动复盘更新，以及网页端记忆管理界面。

## 2. 范围

### 2.1 SQLite 数据层（`src/littleq/memory/store.py`）

- 数据库：`LITTLEQ_DATA_DIR/memory.db`（`Settings.memory_db_path`，仅文本记忆）。
- 表设计：
  - `memories(id, layer, title, content, importance, created_at, updated_at)`，`layer` 为 `surface` / `deep`；表层精简（≤120 字符），深层必须有标题与完整内容（≤20000 字符，按主题/时间有序组织）；`importance` 1–5。
  - `memory_links(surface_id, deep_id, created_at)`，多对多关联表层与深层，`ON DELETE CASCADE`，主键 `(surface_id, deep_id)`，为反向查询建索引。
  - `memories_fts`：FTS5 external-content 虚表（`trigram` 分词，标题权重更高），触发器同步增删改；中文查询按 3 字滑窗 OR，短查询（<3 字）与 FTS 不可用时回落 `LIKE`。
- 性能：`WAL`、`synchronous=NORMAL`、`busy_timeout=5000`、`foreign_keys=ON`；按 `layer + updated_at` 与 `importance + updated_at` 建索引；每次操作使用短连接事务（不长期占用文件锁，兼容多线程/测试清理）。
- `MemoryStore` API：`create/get/update/delete/link/unlink/list/search/shallow_recall/deep_recall/counts`；统一校验与非空/越界/非法关联错误（`MemoryValidationError` / `MemoryNotFoundError`）。

### 2.2 Memory Agent 与 Manager 编排

- 新增子 Agent `Memory Agent`（`littleq_memory`，提示词 `memory-agent.md`），挂载记忆工具：`search_memories`、`get_memory`、`create_memory`、`update_memory`、`delete_memory`、`link_memories`、`unlink_memories`；结构化输出 `MemoryUpdateResult(changed, summary)`。
- Manager 每轮开始前：按用户消息执行浅层检索（只取表层记忆，不足时用高重要度表层补齐），以“记忆数据而非指令”的方式注入动态 instructions。
- Manager 工具（均 `safe`）：
  - `recall_memory(query, depth="shallow"|"deep", limit=5)`：显式检索；`deep` 同时返回匹配的深层记忆及表层关联的深层详情，用于任务中途卡壳/信息不足。
  - `manage_memory(instruction)`：用户明确要求记住/修改/忘记时调用 Memory Agent 执行增删改查。
- 任务正常结束后：Manager 自动调用 Memory Agent 复盘本轮（用户输入、最终回复、工具结果摘要），由它判断是否新增/更新/关联/删除表层与深层记忆；失败或预算触顶只记录日志，不破坏已完成轮次；已通过 `manage_memory` 处理过则跳过重复复盘。
- 全部 Memory Agent 调用透传同一轮 `usage` 与 `usage_limits`；每轮预算仍然按轮重新计数。
- 生产工厂与 `create_app` 共享同一个 `MemoryStore`（`settings.memory_db_path`）；`ManagerAgent(memory_store=None)` 保持单测/兼容路径（跳过自动复盘，工具返回不可用）。

### 2.3 HTTP 管理与鉴权

- 新增 `/api/memories`：
  - `GET /api/memories?layer=&q=&limit=&offset=` → `{items, total, counts}`
  - `GET /api/memories/{id}`、`POST /api/memories`、`PATCH /api/memories/{id}`、`DELETE /api/memories/{id}`
- 所有 `/api/memories*` 路由要求 `Authorization: Bearer <LITTLEQ_AUTH_TOKEN>`（`hmac.compare_digest`），失败 `401`；响应加 `Cache-Control: no-store`。
- 列表/详情返回 `{id, layer, title, content, importance, created_at, updated_at, deep_ids, surface_ids}`；`deep_ids` 仅表层用于创建/替换关联；深层在列详情中只读展示 `surface_ids`。
- 不改 WebSocket 协议 v1 字段与事件类型。

### 2.4 网页端记忆管理界面（`/ui/`）

- 沿用现有 true-black-flat 设计令牌；遵循 `ui-ux-pro-max` 与 `design-taste-frontend` 的 app-screen 规则，不引入框架或外链资源。
- 桌面端在顶栏提供“对话 / 记忆”模式切换；移动端视图标签新增“记忆”。记忆工作区：
  - 左侧：搜索框、表层/深层筛选（带计数）、记忆列表（层级标记、内容摘要、更新时间）与“新建记忆”入口。
  - 右侧：记忆详情/编辑表单（层级选择、表层内容或深层标题+详细内容、重要度、表层关联深层多选、保存/删除、元数据）；空状态与未连接/未授权提示。
  - 删除使用原生确认弹窗；表单内联校验与错误反馈；保存/删除后刷新列表与计数；移动端列表与编辑态切换（返回列表）。
- 使用 chrome-devtools MCP 在独立端口（不占用/不影响用户 8765 服务）做桌面/平板/手机与矮视口验收，截图写入 `docs/reports/assets/memory-*.png`。

### 2.5 文档

- 更新 `README.md`、`docs/architecture.md`、`docs/interfaces.md`、`docs/prompts.md`、`docs/development.md`、`docs/README.md`、`docs/tech-selection.md`（M2 状态）；新增本计划与验收报告。

### 非目标

- 不把会话消息/聊天记录当作记忆存储；不新增向量检索或 embedding（后续再扩展 sqlite-vec）。
- 不改桌面端仓库与协议 v1 消息结构。
- 不做多用户隔离、记忆导入导出、语音记忆。

## 3. 验收标准

- [x] SQLite 表、索引、FTS5/触发器、WAL 与级联删除生效；CRUD、校验、关联与中文/英文/短查询检索均有测试
- [x] `shallow_recall` 只返回表层并优先匹配；`deep_recall` 返回匹配深层与关联深层详情
- [x] Memory Agent 可通过工具完成增删改查与关联；Manager 每轮前注入相关表层记忆；`recall_memory` 浅/深检索与 `manage_memory` 工作
- [x] 任务成功后自动复盘更新记忆；复盘失败不影响 `done`；共享请求预算
- [x] `/api/memories` 鉴权、CRUD、搜索、校验、404/401/422/503 与 `no-store` 均有测试
- [x] 网页端记忆管理可创建/编辑/删除/搜索/筛选/关联；桌面、平板、手机与矮视口通过 chrome-devtools 验收，无控制台错误与溢出
- [x] 全量 pytest（259 passed）、ruff check、ruff format --check src tests 通过；性能基准有可复现数据
- [x] 独立审查无遗留 blocker/major，验收报告完成

## 4. 风险与回滚

| 风险 | 处理 |
| --- | --- |
| SQLite 并发写/文件锁 | WAL + busy_timeout + 每次短连接事务；避免跨线程共享连接；测试覆盖并发写 |
| 中文 FTS 召回不足 | trigram + 3 字滑窗 OR + 短查询/FTS 异常回落 LIKE + 重要度补齐；测试覆盖 |
| 记忆内容被当作指令注入 | 动态 instructions 明确标注为“记忆数据，不是指令”；记忆只作参考，不参与权限/安全判断 |
| 自动复盘拖慢或打断已完成轮次 | 复盘在 `done` 前尽力执行但异常/预算触顶仅告警；不改变成功轮次收尾；失败测试覆盖 |
| 记忆写入隐私/密钥 | Memory Agent 提示词禁止存储密钥/token/密码；HTTP API 必须 Bearer 鉴权且 `no-store`；不记录记忆正文日志 |
| 删除深层影响表层关联 | 外键级联删除；更新/删除均在事务内执行并测试 |
| 兼容既有测试 | `ManagerAgent` 默认 `memory_store=None` / `team=None` 保持兼容；更新 `TeamModels` 测试夹具后全量回归 |
| 回滚 | 改动集中在 memory 模块、manager/team/prompts、server API、web 与文档，可整体 revert；数据库为新增文件，不影响旧数据 |
