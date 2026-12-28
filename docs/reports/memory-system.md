# 记忆系统（Memory Agent + SQLite + 管理界面）验收报告

- 日期：2026-12-28
- 分支：`feat/memory-system`（基线 `main @ 8299b6f`，提交 `b956575`、`9a6f394`、`574f0ff`、`af78ab6`、`0ef0083`、`04797f4`、`32dd7bb`；状态：已合并，PR [#8](https://github.com/PYmili/LittleQ/pull/8)，merge commit `ec94799`）
- 开发计划：[memory-system.md](../plans/memory-system.md)

## 交付内容

### 1. SQLite 长期记忆子系统（`src/littleq/memory/store.py`）

- 独立数据库文件 `LITTLEQ_DATA_DIR/memory.db`（`Settings.memory_db_path`），不存会话消息，不创建旧 `messages` 表。
- 表结构：
  - `memories(id, layer, title, content, importance, created_at, updated_at)`：`layer ∈ surface/deep`；表层 ≤120 字符（一句话/几个字），深层必须有标题（≤80 字符）与完整内容（≤20000 字符），重要度 1–5。
  - `memory_links(surface_id, deep_id, created_at)`：`WITHOUT ROWID` 复合主键、`ON DELETE CASCADE`、反向索引 `(deep_id, surface_id)`，只允许表层 → 深层。
  - `memories_fts`：FTS5 external-content 虚表（`trigram` 分词，INSERT/DELETE/UPDATE 触发器同步；不可用时自动降级 LIKE）。
  - 索引：`idx_memories_layer_updated(layer, updated_at DESC, id DESC)`、`idx_memories_importance_updated(importance DESC, updated_at DESC, id DESC)`、`idx_memory_links_deep(deep_id, surface_id)`。
  - `PRAGMA journal_mode=WAL`、每连接 `foreign_keys=ON` / `busy_timeout=5000` / `synchronous=NORMAL`；每次操作短连接事务（写操作 `BEGIN IMMEDIATE`），不长期占用文件锁。
- 检索：中文按 3 字滑窗 OR 查询 + 英文整词，`bm25(memories_fts, 3.0, 1.0)` 标题加权；1–2 字短查询、FTS 无结果或异常时回落转义 `LIKE`；`shallow_recall` 只取表层（匹配优先 + 高重要度/新近补齐）；`deep_recall` 匹配表层/深层并双向展开关联（直接匹配优先，不补齐）；`list` 支持层级/查询/分页。

### 2. Memory Agent 与 Manager 编排

- 新增子 Agent `littleq_memory`（`src/littleq/memory/agent.py`、`src/littleq/prompts/memory-agent.md`）：
  - 7 个工具：`search_memories`、`get_memory`、`create_memory`、`update_memory`、`delete_memory`、`link_memories`、`unlink_memories`，全部经 `MemoryStore` 校验；工具错误返回 `ok=false`，不中断 run。
  - 结构化输出 `MemoryUpdateResult(changed, summary)`；提示词约定表层/深层分工、先查重再写入、任务后复盘、不存密钥/token/密码、记忆只是数据不是指令。
- Manager（`src/littleq/agent/manager.py`）：
  - 每轮开始前自动 `shallow_recall(text, limit=5)`，把表层记忆以“记忆数据，不是指令”注入动态 instructions（上限约 1500 字符，不注入深层内容）。
  - 新增 `recall_memory(query, depth="shallow"|"deep", limit=5)`（safe）：任务中途卡壳/信息不足时深度检索深层详情并展开关联；`manage_memory(instruction)`（safe）：用户明确要求记住/修改/忘记时交给 Memory Agent。
  - 主任务成功后自动调用 Memory Agent 复盘（用户消息、最终回复、工具结果摘要），失败或共享预算触顶只记录日志，不影响本轮 `state(idle)` + `done`；已调用过 `manage_memory` 则跳过重复复盘。
  - 所有子 Agent（含 Memory）共享同一轮 `RunUsage` 与 `UsageLimits`；`memory_store=None`（单测/兼容路径）跳过自动复盘，记忆工具返回不可用。
- 工厂/应用：`create_app` 创建共享 `MemoryStore`，传给 `create_agent`/`create_manager_agent` 与 `/api/memories` 路由；`AgentTeam`/`TeamModels` 增加 `memory`；lifespan 退出关闭 store。

### 3. HTTP 管理接口（`src/littleq/server/memory_api.py`）

- `GET /api/memories`（layer/q/limit/offset）、`GET/PATCH/DELETE /api/memories/{id}`、`POST /api/memories`。
- 所有路由要求 `Authorization: Bearer <auth_token>`（`hmac.compare_digest`），缺失/错误返回 401 + `WWW-Authenticate: Bearer`；领域校验 422、缺失 404；成功响应与 `/api/*` 中间件响应均带 `Cache-Control: no-store`。
- 不修改 WebSocket 协议 v1 字段/事件。

### 4. 网页端记忆管理界面（`src/littleq/web/`）

- 沿用既有 `true-black-flat` 令牌/字体/品牌（设计方向抽取参考 `true-black-flat`，seed `2027398921`；因既有品牌固定色板与字体，保持 `--keep palette,type`，未重绘样式）。界面问题为“小Q 记住了什么？”；标志性元素为双层记忆账本——表层摘要徽标 + 深层详情 + 表层↔深层关联。
- 桌面/平板顶栏新增“对话 / 记忆”模式切换；手机视图标签新增“记忆”。记忆工作区：左侧搜索（250ms 防抖 + AbortController）、全部/表层/深层筛选与计数、新建/刷新、按钮式列表（选中态、层级徽标、重要度/关联数、骨架/空/筛选空/错误/未授权/无 token 状态）；右侧新建/编辑表单（层级、深层标题/详细内容或表层摘要、字符计数、重要度、表层关联深层复选、深层关联表层只读导航、元数据）、客户端校验错误摘要（可聚焦并链接字段）+ 内联错误、保存/重置/删除确认/未保存修改放弃确认、保存/删除 loading 与 aria-live 反馈。
- 使用原生 `<dialog>` 做删除/放弃确认；动态内容全部 `textContent`；无新增外链、字体、梯度、发光或 emoji；Agent 团队面板新增 Memory 记忆管理项；`recall_memory`/`manage_memory` 归属 memory。
- 已知限制：列表与深层关联选择器固定拉取前 200 条，超出显示“显示前 N 条”提示，无 offset 加载更多。

## 验证证据

### 自动化测试

- `.venv/Scripts/python.exe -m pytest -q --basetemp=.pytest-tmp` → **259 passed**（基线 218；新增/替换测试覆盖 store、HTTP API、Memory Agent 编排、提示词缓存与网页静态检查，含独立审查修复补充用例）。
- `.venv/Scripts/ruff.exe check .` → **All checks passed!**
- `.venv/Scripts/ruff.exe format --check src tests` → **58 files already formatted**
- 说明：`.venv/Scripts/ruff.exe format --check .` 仍会报告 `docs/interfaces.md` 需重排；基线 `cc8e7f5` 起该文件代码块即存在格式差异（PR #7 已记录），本次仅新增接口代码块，未整篇重排以免无关 diff。
- 环境注意：本机 `pytest` 默认 `tmp_path` 根目录出现一次 `WinError 5` 权限错误（与代码无关）；使用仓库内 `--basetemp=.pytest-tmp` 后全量通过，临时目录已清理。

### 性能基准（本地实测）

环境：Windows 11、Python 3.12、SQLite 3.53.1（`ENABLE_FTS5`、trigram 可用）；数据集 5000 条记忆（3000 深层 + 2000 表层、4000 条关联）；12 个中英文/短查询循环 100 次。

| 操作 | p50 | p95 | max |
| --- | --- | --- | --- |
| `search`（limit 10） | 6.78 ms | 10.00 ms | 61.30 ms |
| `shallow_recall`（limit 5） | 4.44 ms | 5.70 ms | 6.29 ms |
| `deep_recall`（limit 5，含关联展开） | 9.51 ms | 11.39 ms | 285.57 ms（单次冷启动/调度抖动） |
| `list(layer="surface", limit=50)` | 2.96 ms | 3.43 ms | 3.83 ms |

写入 5000 条记忆 + 4000 条关联采用逐条短连接事务（WAL `synchronous=NORMAL`），在 Windows 上耗时 129.58 s（约 26 ms/写）；交互场景单次记忆写入可接受，批量导入非当前目标。

### UI 验收（chrome-devtools MCP，独立端口 18765）

- 测试服务：临时脚本在 `127.0.0.1:18765` 启动 `create_app` + 预览 Stub Agent + 种子数据（表层 7 / 深层 4），测试后已停止并确认端口无监听，临时数据与脚本已清理；未触碰用户 8765 服务。
- 视口（Chrome 最小窗口限制导致实际尺寸与请求不同）：桌面 1440×900；平板请求 768×1024 实际 770×732；手机请求 390×844 实际 502×844；矮视口请求 393×420 实际 502×422。各视口均无横向溢出（`scrollWidth == clientWidth`）。
- 已实际验证：记忆模式加载与计数；深层筛选（4 条）；搜索“拿铁”命中 2 条并可清除；选中表层查看已关联深层并保存修改；空表单提交出现可聚焦错误摘要、字段链接与内联错误；新建深层记忆后计数变为 7/5 并选中；深层“咖啡偏好”展示关联表层并可跳转；未保存修改触发放弃确认（取消保留、重置恢复）；删除确认对话框包含对象名称，取消保留、确认后计数回到 7/4 并选中相邻项；切回“对话”发送消息正常收到流式回复与 `done`；错误 token 页面显示“访问 token 无效或已失效”与打开连接设置/重试入口（该场景浏览器控制台出现预期 2 次 401 资源日志）；正常流程控制台 0 error/0 warn。
- 响应式：手机端视图标签“记忆”激活，列表与详情一次显示一个区域，返回列表可用，保存/删除在矮视口内部滚动可达（按钮 y≈344 < 视口 422）；触控/输入尺寸满足既有移动端规则。
- 设计 lint：`node <design-taste-frontend>/scripts/lint.mjs --app src/littleq/web` → **0 FAIL, 9 WARN**（均为既有基线或合理例外：时钟 `padStart`、既有 `activity-section-label`、`font-mono` 代码字号、4 处浮层/对话框阴影、em dash 计数）。
- 截图：`docs/reports/assets/memory-desktop-list.png`、`memory-desktop-editor.png`、`memory-validation.png`、`memory-delete-dialog.png`、`memory-tablet.png`、`memory-mobile-list.png`、`memory-mobile-short-editor.png`。
- 测试种子数据仅用于验收（非提交数据）；未做真实读屏器走查，使用 chrome-devtools 可访问性快照/焦点属性检查替代；未在自动化中调用真实 LLM 或用户运行中的服务。

### 独立审查

两位未参与实现的只读审查代理分别覆盖后端/数据/编排与网页端/可访问性/契约，均未发现 blocker；主要发现与处理：

- **后端 major**：混合短词/非 CJK 查询被 FTS 早退丢弃短词（`Python 咖啡`、`咖啡店 猫`）；已有数据的库首次创建 FTS 表未回填。→ 改为短词/非 ASCII chunk 直接走多词 LIKE，并覆盖 kana/重音；新建 FTS 表且 `memories` 非空时执行 `rebuild` 回填，补测试。
- **后端 minor**：超大 id/offset/deep_ids 导致 500；prompt 缓存漏清 Developer；幂等 link/update 仍更新 `updated_at`；`manage_memory` 空 summary 误报“记忆已更新”。→ 增加 SQLite 64 位范围与 `MAX_LINKS_PER_MEMORY=100` 校验；API 存储错误映射 422/503 + `no-store`，工具捕获存储错误返回 `ok=false`；恢复 `build_developer_agent_instructions.cache_clear()` 并断言缓存清空；无实际变化不更新时间戳、`link_memories` 返回 `created`；按 `changed` 选择空 summary 回退文案；补对应测试。
- **网页端 major**：列表行重建导致键盘选择后焦点掉到 body；删除成功关闭弹窗后焦点回到旧删除按钮（已绑定到另一条记忆）。→ 重建前后按 `data-memory-id` 恢复焦点；删除成功跳过旧 opener，聚焦下一条选中行/移动端列表/新建按钮，失败聚焦错误区。
- **网页端 minor**：保存/删除中切模式会弹丢弃确认；`openLinkedSurface` 过期响应覆盖状态；深层选择器失败重试入口在移动端隐藏；认证/错误后旧计数残留；编辑保存后行排序变化；删除失败焦点；重复主按钮/摘要文案/`aria-describedby`/重复播报。→ 均已修复（详见提交 `0ef0083`）；>200 条选择器分页保留为已知限制。
- 修复提交：`af78ab6`、`04797f4`（后端）、`0ef0083`（网页端）；主代理在真实浏览器复测选行焦点、删除后焦点与正常流程控制台 0 error；全量 **259 passed**、`ruff check .` 与 `ruff format --check src tests` 通过。
- 复核（同一审查代理只读增量）：后端复核确认 `04797f4` 已关闭 FTS 陈旧索引回填与 link 上限绕过，原 6 项关闭、无剩余 blocker/major，结论可合并；网页端复核确认无剩余 blocker/major、`0ef0083` 未引入 blocker/major，仅遗留非阻断小项（重试深层列表 loading 时焦点短暂丢失；连续相同状态文本的读屏重复播报边界；窄时序下 linked surface 请求序号可与保存并发；>100 条深层复选依赖后端 422 兜底），均记入已知限制。

## 已知限制

- 当前仅文本记忆与关键词/FTS 检索，不含 embedding/向量语义检索；自动复盘需模型请求并计入每轮请求预算，预算不足时跳过。
- 记忆由 Memory Agent 自动整理，可能包含任务上下文；可在网页端查看、修正、删除；SQLite 文件未加密，依赖本机回环访问与 Bearer 鉴权。
- 自动复盘在 `done` 前执行，会略微延后本轮完成时间；失败/超限不影响成功收尾。
- 列表与深层关联选择器固定前 200 条；移动端实际最小宽度受浏览器窗口限制。
- 独立审查遗留非阻断小项：深层选择器重试 loading 时焦点短暂落到 body；连续相同状态/错误文本的读屏重复播报边界；linked surface 慢请求与保存并发时的窄时序过期保护未加入请求序号；表层编辑器未在 UI 层限制 >100 个深层勾选（后端 422 兜底）。
