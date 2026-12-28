# LittleQ 开发指南

> 相关文档：[文档中心](./README.md) · [系统设计](./architecture.md) · [接口参考](./interfaces.md) · [AGENTS.md](../AGENTS.md)

## 1. 环境与常用命令

- Python 固定 3.12（见 `.python-version`），依赖由 [uv](https://docs.astral.sh/uv/) 管理；不要用系统默认 Python 3.14。
- 依赖：`fastapi`、`uvicorn[standard]`、`pydantic`、`pydantic-settings`、`pydantic-ai-slim[openai,mcp]`、`psutil`；开发依赖 `pytest`、`httpx`、`ruff`。

```bash
uv sync                            # 安装依赖（首次/依赖变更后）
uv run littleq                     # 启动后端（默认 127.0.0.1:8765）
uv run pytest -q                   # 全部测试
uv run pytest tests/test_health.py::test_health   # 单测
uv run pytest -k ws                # 按名称筛选
uv run ruff check .                # 静态检查
uv run ruff format .               # 格式化
uv run ruff format --check .       # 格式检查
```

> **本机服务占用提示**：如果用户已有 `littleq.exe` 在运行，Windows 可能锁定 `.venv/Scripts/littleq.exe` 导致 `uv sync` 无法覆盖该文件。不要终止用户进程；可仅安装依赖（如 `uv pip install --python .venv/Scripts/python.exe "..."`）并使用 `.venv/Scripts/python.exe -m pytest` / `.venv/Scripts/ruff.exe` 直接运行检查。确认虚拟环境与 `uv.lock` 一致（`uv lock --check`）。

## 2. 仓库结构

```text
src/littleq/
├── __main__.py         # 启动入口：Settings → create_app → uvicorn + ready JSON
├── config.py           # Settings（LITTLEQ_ 环境变量/.env）与 parse_mcp_args
├── protocol.py         # 协议 v1 Pydantic 模型与枚举
├── server/             # FastAPI 应用（app.py）与 WebSocket 连接处理（ws.py）
├── agent/              # AgentService 协议、ManagerAgent、多 Agent 团队（team.py）、工厂
├── prompts/            # 人设与各 Agent 系统提示词 .md + 加载器
├── tools/              # 工具注册表、Developer 工具（development.py）、chrome-devtools MCP（mcp.py）
├── workers/            # WorkerSpec / claude 规格 / WorkerManager 子进程管理
├── emotion/            # EmotionState 状态模型
├── memory/             # 长期记忆 SQLite 存储（store.py）与 Memory Agent 工具（agent.py）
├── web/                # 内置网页端（原生 HTML/CSS/JS）
├── logging_setup.py    # 日志配置与 token 脱敏
└── voice/              # 语音模块占位（M3）
tests/                  # pytest 扁平测试目录
docs/                   # 文档中心、系统设计、接口、协议、提示词、选型、计划与报告
```

## 3. 测试规范与工具

- 框架：pytest + FastAPI `TestClient`（含 WebSocket 测试）。
- 命名：`test_should_<expected>_when_<condition>`（英文可读）；`tests/test_agent_team.py` 与部分新增测试采用该风格，历史测试保留原名。
- 禁止真实模型请求：`tests/conftest.py` 的 autouse fixture 设置 `pydantic_ai.models.ALLOW_MODEL_REQUESTS = False`。
- 测试替身：
  - `StubAgent`（`tests/conftest.py`）：仅用于协议/连接/静态资源测试的客户端 `client` fixture；不进入运行时代码。
  - `FunctionModel`：驱动 Manager 与子 Agent 的工具调用、结构化输出（`output_tools[0].name` + JSON 参数）、流式输出、异常等确定性路径。
  - 伪造 `call_tool` / `SimpleNamespace` ctx：测试 MCP 回调与权限门禁，不真实启动 `npx chrome-devtools-mcp`。
- 子进程测试：使用临时目录里的 Python 假 Worker/假命令（`sys.executable`），覆盖成功、非零退出、超时、取消、环境剔除、输出截断；测试结束断言进程已退出。
- 覆盖重点：协议解析与事件序列、安全审查/确认拒绝/无确认通道/fail-closed、工作区越界、取消/断线清理、MCP 降级与引用计数、提示词加载与注入。
- 修改后至少运行相关测试；合并前运行全量 `pytest -q`、`ruff check .`、`ruff format --check .`，并复跑子代理声称的测试。

## 4. 网页端开发与调试

- 位置：`src/littleq/web/index.html`、`styles.css`、`app.js`；由 FastAPI `/ui/` 静态托管，无构建步骤、无外部依赖。
- 设计规范（PR #6）：`docs/plans/web-layout-redesign.md` / `docs/reports/web-layout-redesign.md`；CSS tokens 在 `styles.css` 顶部 `:root`；布局断点：桌面 ≥1280px 三栏、平板 768–1279px 两栏 + 轨迹抽屉、手机 <768px 单列 + 对话/团队/轨迹/记忆视图切换。
- 记忆管理界面：桌面/平板顶栏“对话 / 记忆”模式切换，手机端视图标签含“记忆”；数据走 `/api/memories`（`Authorization: Bearer <token>`），不把 token 放入 URL 或日志；错误/空/未授权/加载状态需单独处理。
- 保持以下行为不回归：连接/token 自动剥离、状态与情绪、Agent 状态与活动归属、流式对话与取消/错误卡、确认弹窗队列/焦点/Esc/批准拒绝、`#relay-status`、`#agent-live`/`#sr-announcer`、手机滚动位置恢复与 skip-link。
- 修改 DOM 时保留接口文档 §1.4 列出的关键 ID 与图标模板；动态内容一律用 `textContent`，不要使用 `innerHTML`。
- 浏览器调试：
  - 不要占用/重启用户正在运行的 8765 服务；用独立端口（如 18765）短时启动测试服务或临时演示 Agent，测试后停止并确认端口释放、清理临时脚本/数据目录。
  - 使用 chrome-devtools MCP 验证真实交互、console、视口（1440×900 / 768×1024 / 390×844 / 393×420）。若共享 Chrome profile 被其他会话占用，可启动隔离实例（`--headless --isolated`）避免干扰他人进程；不要杀未知进程。
  - 可运行 `design-taste-frontend` 的 `lint.mjs --app` 与 `inspect.mjs --app`（`--app` 启用 app-screen 规则）；如果检查产生 `.taste-skill/` 工作目录，结束后清理不要提交。
  - 截图按需要落盘到 `docs/reports/assets/` 并在验收报告引用。

## 5. 常见扩展步骤

### 5.1 新增 / 修改提示词

1. 新建/编辑 `src/littleq/prompts/<name>.md`（英文 kebab-case 文件名，中文正文）。
2. 在 `src/littleq/prompts/__init__.py` 登记 `PromptName`、组合顺序 `*_PROMPT_ORDER`、`build_*_instructions()` 与 `clear_prompt_cache()`、`__all__`。
3. 更新 `docs/prompts.md` 文件地图/组合顺序/注入点与 `tests/test_prompts.py`。
4. 若修改提示词正文，需重启服务或调用 `clear_prompt_cache()` 后重建 Agent（已构造 Agent 不会热更新）。

详细原则见 [prompts.md](./prompts.md)。

### 5.2 新增子 Agent

1. 提示词文件 + 加载器（见 5.1）。
2. `src/littleq/agent/team.py`：新增结构化输出模型（Pydantic `BaseModel`），在 `AgentTeam`/`TeamModels` 增加字段，在 `build_agent_team()` 创建 Agent（`name="littleq_<role>"`、instructions）。
3. `src/littleq/agent/manager.py`：新增 Manager 工具调用该子 Agent（通常 `safe`，捕获异常返回 `ok=false`）；在 `TOOL_PERMISSIONS` 声明权限；必要时更新 `manager.md` 工具说明。
4. 补测试：`tests/test_prompts.py`（组合/关键字）、`tests/test_agent_team.py`（`FunctionModel` 驱动结构化输出/失败隔离/事件顺序）。
5. 更新 `README.md`、`docs/architecture.md`、`docs/interfaces.md`。

### 5.2.1 记忆子系统维护要点

- 数据位置：`settings.memory_db_path`（`LITTLEQ_DATA_DIR/memory.db`）；表 `memories`、`memory_links`、`memories_fts` 与同步触发器由 `MemoryStore.__init__` 幂等初始化，`PRAGMA user_version=1`。
- `MemoryStore` 每次操作使用短连接事务（WAL、busy_timeout、外键开启），不要改为进程级长连接；不要与会话历史混表。
- 记忆写入入口：网页/API → `MemoryStore`；Manager 明确记忆管理 → `manage_memory` → Memory Agent CRUD 工具 → `MemoryStore`；任务后自动复盘 → Memory Agent → `MemoryStore`。所有入口共用同一校验（表层 ≤120、深层标题 ≤80 且内容 ≤20000、重要度 1–5、关联仅 surface→deep）。
- 修改检索/索引设计时同步测试：中文 3 字滑窗 FTS、1–2 字短查询 LIKE、FTS 不可用降级、索引使用计划与并发写。
- `/api/memories*` 必须保持 Bearer token 校验（`hmac.compare_digest`）与 `Cache-Control: no-store`；不要新增无鉴权读取记忆的接口或日志输出记忆正文。

### 5.3 新增工具

1. 确定权限等级并加入对应权限表（Manager：`TOOL_PERMISSIONS`；Developer：`DEVELOPER_TOOL_PERMISSIONS`；MCP：`mcp_tool_permission`）。
2. confirm/dangerous 工具必须经过 `authorize_tool_call`（或 Manager 的 `_review_safety` + confirm）；不得绕过 Safety 审查与用户确认。
3. 工具实现：路径解析、超时/输出上限、异常捕获返回 `{ok:false, summary, error}`；需确认的操作在确认描述/参数中展示真实解析后的路径/命令；发 `tool_call`/`tool_result` 事件（Developer 内用 `emit_tool_call/emit_tool_result`，失败也要发结果）。
4. 补安全负例测试（拒绝、无通道、Safety 拒绝/异常、越界、超时等）与正常路径测试。
5. 更新 `README.md` 工具表、`docs/interfaces.md` §3、相关 Agent 提示词与 `docs/architecture.md` 必要时。

### 5.4 新增配置项

1. 修改 `src/littleq/config.py` 字段/默认值/校验。
2. 同步 `.env.example`（注释与示例值）、`README.md` 配置表、`docs/interfaces.md` §2。
3. 补/更新 `tests/test_config.py` 与使用该配置的测试。
4. 若影响依赖或选型，更新 `docs/tech-selection.md` 与 `pyproject.toml` / `uv.lock`。

### 5.5 协议变更

协议是 Python 后端与桌面端的契约，**必须同步四处**：

1. `docs/protocol.md`（字段、语义、示例）
2. `src/littleq/protocol.py`（Pydantic 模型、`ServerEvent`/`ClientMessage` 联合、枚举）
3. 桌面端仓库 `LittleQ-Desktop` 的协议类型定义
4. 相关测试（`tests/test_protocol.py`、`tests/test_ws.py`、`tests/test_agent_team.py` 等）与 `docs/interfaces.md` 示例

新增事件/字段优先保持向后兼容：桌面端未更新前，可选字段缺省不应破坏旧客户端；但正式契约变更仍需三端同步完成才能合并。

### 5.6 新增 Worker

1. 定义 `WorkerSpec`（命令、参数模板、是否 stdin 传递 prompt、超时）并在 `workers/cli.py::default_workers()` 中按可用性注册。
2. 复用 `WorkerManager` 的会话绑定、并发上限、超时、取消/进程树终止、敏感环境变量剔除与输出截断；不要绕过 `WorkerManager` 直接开子进程。
3. 补 `tests/test_workers.py`（命令构造/假 Worker 生命周期/环境/取消/超时）。
4. 更新 `docs/interfaces.md` §3.5、`README.md` 与 `docs/architecture.md`。

### 5.7 新增 MCP Server

1. 在 `docs/tech-selection.md` 记录选型与用途；配置项加入 `Settings`/`.env.example`。
2. 用 `MCPToolset`/`FastMCP` stdio 构造，明确工具名 → 权限分类（未知默认 confirm），复用或实现 `process_tool_call` 门禁与事件。
3. 包装降级逻辑（启动/列工具失败不应拖垮同 Agent 本地工具），处理并发生命周期与外部命令环境脱敏。
4. 用伪造 `call_tool`/`ctx` 做权限、拒绝、异常、降级、并发测试；真实子进程启动作为人工验证项说明。

## 6. 变更流程约定

- **小改动（仅文档/许可证/README/注释/格式/CI/依赖补丁/单文件低风险修复）**：可直接在当前分支修改、运行最小检查、提交推送，不强制建分支/PR。
- **标准/高风险变更**：新建功能分支 → 写 `docs/plans/<feature>.md` → 提交计划并创建 PR → 开发/测试（必要时压测、浏览器 UI 验收）→ 1 个（高风险 2–3 个）独立审查代理复核 → 修复并同一代理复核 → 更新验收报告 `docs/reports/<feature>.md` → 合并、同步主分支、清理分支。
- 合并后把计划/报告状态更新为“已合并 + merge commit”并推送（docs-only 收尾）。
- 并行开发时用子代理分工并明确文件所有权；主代理负责共享文件集成与独立复跑测试；审查代理只读、不参与实现。
- 验收报告只写实际运行的命令与结果；未运行项注明原因与替代证据。

## 7. 常见问题与排障

| 现象 | 排查 / 处理 |
| --- | --- |
| `uv sync` 报 `littleq.exe` 被占用 | 用户已有服务在运行；不要杀进程。改用 `.venv/Scripts/python.exe` / `.venv/Scripts/ruff.exe` 运行测试与检查，或用 `uv pip install` 仅更新依赖；重启服务由用户决定 |
| 启动报 `LITTLEQ_AI_API_KEY must be configured...` | `.env` 未配置有效 `LITTLEQ_AI_API_KEY`（或仍是模板 `your-api-key`）；Manager 始终需要模型 Key |
| 提示词/配置改了但服务没变化 | 配置与提示词在启动/Agent 构造时固化，不支持热加载；重启服务（或在代码中重建 Agent 前调用 `clear_prompt_cache()`） |
| MCP 浏览器工具不可用但文件/命令工具正常 | chrome-devtools MCP 启动失败已降级；检查 `npx`、网络/包缓存、Chrome 是否可用与 `LITTLEQ_CHROME_DEVTOOLS_MCP_*` 配置；降级后需重启进程恢复 |
| 确认弹窗一直挂起 | `confirm_request` 无内置超时；点击拒绝/批准、发 `cancel` 或断开连接结束等待 |
| WebSocket 4401 | token 不匹配或已变化；从启动 stdout 的 ready JSON 或 `.env` 获取当前 token，网页端可在连接设置中粘贴 |
| 网页端 8765 仍是旧界面 | 静态资源由源码目录提供，刷新页面；若运行的是旧进程/旧安装副本，由用户决定重启服务 |
| 子进程残留 | 取消/超时/断线/服务关闭会终止进程树；若测试异常中断，检查临时 Python 假 Worker 是否退出，不要杀用户其他进程 |
| 读屏/触控验收 | 无真实读屏器自动化时，至少做语义/aria/focus 脚本检查与 44px 触控/对比度核对，并在报告注明未做真实读屏走查 |

## 8. 当前测试基线

截至记忆系统交付（PR #8）：`pytest -q` → **259 passed**（本机若 `tmp_path` 根目录无权限，使用 `--basetemp=.pytest-tmp` 并清理）；`ruff check .` 与 `ruff format --check src tests` 通过（全仓 format 检查会扫描 `docs/*.md` 中的 Python 代码块，`docs/interfaces.md` 存在基线遗留的代码块排版差异）。提交前请以本地实际输出为准更新验收报告，不要在文档中复制未经验证的数字。
