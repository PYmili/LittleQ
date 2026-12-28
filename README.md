# LittleQ

> 小Q（LittleQ）——个人 AI Agent 后端（Python）

LittleQ 是一个可语音唤醒、能调用工具完成任务、拥有长期记忆与模拟情感状态的个人 AI Agent。本仓库只包含 **Python 后端（Agent 大脑）**；Electron 桌面端位于 [LittleQ-Desktop](https://github.com/PYmili/LittleQ-Desktop)。

## 技术栈

| 层 | 技术 |
|---|---|
| 语言 / 包管理 | Python 3.12（uv 管理）+ [uv](https://docs.astral.sh/uv/) |
| Web / 通信 | FastAPI + Uvicorn（本机 WebSocket） |
| 配置 / 协议 | pydantic-settings + Pydantic v2 |
| 记忆 | SQLite（WAL + FTS5 trigram 文本检索；表层/深层分层与关联；后续可扩展 sqlite-vec 向量检索） |
| Agent 编排 | pydantic-ai（`pydantic-ai-slim[openai,mcp]`）+ 多 Agent 团队 + chrome-devtools MCP + psutil 管理本机 CLI Worker 子进程 |
| 语音（规划中） | sherpa-onnx（唤醒 / ASR）、silero-vad、edge-tts / CosyVoice |
| 质量 | pytest、ruff |

文档导航见 [docs/README.md](docs/README.md)。核心阅读：[系统设计](docs/architecture.md) · [接口参考](docs/interfaces.md) · [通信协议 v1](docs/protocol.md) · [提示词系统](docs/prompts.md) · [技术选型与路线图](docs/tech-selection.md) · [开发指南](docs/development.md)。

## 文档

- [docs/README.md](docs/README.md)：文档中心与阅读路径
- [docs/architecture.md](docs/architecture.md)：系统设计（组件、生命周期、事件流、多 Agent 编排、安全模型、前端架构）
- [docs/interfaces.md](docs/interfaces.md)：接口参考（HTTP/WS/CLI、配置、工具与权限、Worker/MCP、Python 内部接口）
- [docs/protocol.md](docs/protocol.md)：与桌面端/网页端的 WebSocket 协议 v1
- [docs/prompts.md](docs/prompts.md)：提示词工程说明、文件地图与新增流程
- [docs/development.md](docs/development.md)：开发、测试、浏览器调试与扩展步骤
- [docs/tech-selection.md](docs/tech-selection.md)：技术选型、备选方案与路线图
- [docs/plans/](docs/plans/) 与 [docs/reports/](docs/reports/)：历史开发计划与验收报告

## 当前状态

- [x] 项目初始化：uv 环境、FastAPI 应用、`/health`
- [x] WebSocket 通信协议 v1：token 鉴权、ping/pong、chat 事件流、cancel、确认流
- [x] 模块骨架：Agent 接口与服务协议、工具权限注册表、情感状态
- [x] M1 Agent 内核（核心）：pydantic-ai Manager Agent、本机 CLI Worker 编排（派发/查询/等待/取消）、`delegate_task` 确认后执行
- [x] 多 Agent 团队：Manager 调度 Emotion / Identity / Safety / Plan / Developer / Memory 子 Agent，Safety 审查 + 用户确认双重门槛
- [x] 基础工具：Developer Agent 的文件读写/目录、命令行与 chrome-devtools MCP（按权限分类并集成确认流）
- [x] M2 记忆系统（文本）：独立 SQLite 记忆库、表层/深层记忆与关联、Memory Agent 增删改查、任务前浅层检索、卡壳深度检索、任务后自动复盘、网页端记忆管理界面（向量语义检索留待后续）
- [ ] M3 语音管线：唤醒词 → VAD → ASR → TTS
- [ ] M4 情感层与主动触发

> 小Q 始终以 Manager Agent 作为大脑运行：启动前需在 `.env` 配置真实模型 `LITTLEQ_AI_API_KEY`；具体使用哪个子 Agent 由 Manager 根据需求自主调度，没有手动模式开关。

## 快速开始

### 环境要求

- Python 3.12（`uv` 会自动使用 `.python-version` 指定的版本）
- [uv](https://docs.astral.sh/uv/)

### 安装与运行

```bash
# 安装依赖并创建 .venv
uv sync

# 复制环境变量模板并填写真实的 LITTLEQ_AI_API_KEY（Manager Agent 必需）
cp .env.example .env

# 启动服务（默认 127.0.0.1:8765）
uv run littleq
```

启动后会向标准输出打印一行就绪信息，桌面端主进程据此获取端口与随机 token：

```json
{"event": "ready", "host": "127.0.0.1", "port": 8765, "token": "..."}
```

若在 `.env` 中显式配置了 `LITTLEQ_AUTH_TOKEN`，则使用该固定 token。

### 健康检查与连接

```bash
curl http://127.0.0.1:8765/health
# {"status":"ok","version":"0.1.0"}
```

WebSocket 地址：`ws://127.0.0.1:8765/ws?token=<token>`，消息格式见 [docs/protocol.md](docs/protocol.md)。

### 网页端

启动后端后，用浏览器打开 <http://127.0.0.1:8765/>（会跳转到 `/ui/`）即可查看网页端，用于查看效果与简单对话：

- 页面会自动从地址栏 `?token=<token>` 读取 token；也可以在页面顶部的连接设置里手动填写（`sessionStorage` 记忆）
- 支持状态/情感展示、Agent 团队面板与活动归属、流式对话、取消、工具调用时间线与确认弹窗（批准/拒绝）
- 顶栏“对话 / 记忆”（手机端在视图标签）可切换记忆管理界面：按层级筛选、搜索、新建/编辑/删除表层与深层记忆、设置重要度与表层→深层关联
- 纯原生 HTML/CSS/JS，无构建步骤与外部依赖；仅监听本机回环，token 由 WebSocket 与 `/api/memories`（Bearer）校验
- 调试可用 `?ws=ws://127.0.0.1:<port>/ws` 覆盖 WebSocket 地址

示例：<http://127.0.0.1:8765/ui/?token=启动时输出的token>

### Manager Agent（始终作为大脑运行）

小Q 始终作为 Manager 总指挥官运行，按需调度专职子 Agent，并把复杂本机任务交给已安装的 Agent CLI（当前接入 `claude`，通过 `claude -p` 非交互模式在独立子进程中运行）。Manager 自己负责理解需求、拆解、派发、等待与汇总结果；使用哪个子 Agent 由 Manager 决定，不存在手动 Agent Mode。

Agent 团队：

| Agent | 职责 | Manager 工具 |
|---|---|---|
| Manager | 总指挥官：理解需求、调度团队、汇总结果 | — |
| Emotion | 分析用户情绪并更新小Q 情感状态（mood / energy / affinity） | `analyze_emotion`（safe） |
| Identity | 身份认知与行为边界建议 | `consult_identity`（safe） |
| Safety | 审查其他 Agent 的敏感操作（拒绝或不可用即阻止） | `safety_review`（safe）+ 自动安全门 |
| Plan | 复杂任务的步骤、风险与验收规划 | `create_plan`（safe） |
| Developer | 文件读写、命令行、chrome-devtools 浏览器调试与软件开发 | `delegate_developer`（safe；内部工具各自声明权限） |
| Memory | 长期记忆（表层/深层）检索、增删改查、关联与任务后复盘 | `recall_memory`（safe）、`manage_memory`（safe） |

Manager 工具与权限：

| 工具 | 权限 | 说明 |
|---|---|---|
| `list_workers` | safe | 列出可用 Worker |
| `delegate_task(worker, task, cwd?)` | confirm | 经 Safety 审查 + 用户确认后启动 Worker 子进程执行任务 |
| `task_status(task_id)` | safe | 查询任务状态、退出码与输出尾部 |
| `wait_task(task_id, timeout_seconds?)` | safe | 等待任务结束或超时 |
| `cancel_task(task_id)` | safe | 终止 Worker 进程树并标记取消 |
| `analyze_emotion(user_text)` | safe | 调用 Emotion Agent 并发出 `emotion` 事件 |
| `consult_identity(situation)` | safe | 调用 Identity Agent 获取身份/行为建议 |
| `safety_review(action, details?)` | safe | 敏感操作前请 Safety Agent 预审 |
| `create_plan(goal, context?)` | safe | 调用 Plan Agent 生成任务计划 |
| `delegate_developer(task, cwd?)` | safe | 交给 Developer Agent；其风险工具仍需 Safety 审查 + 用户确认 |
| `recall_memory(query, depth?, limit?)` | safe | 检索长期记忆；`shallow` 仅表层，`deep` 返回深层详情及关联（用于卡壳/信息不足） |
| `manage_memory(instruction)` | safe | 用户明确要求记住/修改/忘记时调用 Memory Agent 执行增删改查 |

### 记忆系统（Memory Agent + SQLite）

- 长期记忆独立存放于 `LITTLEQ_DATA_DIR/memory.db`（不是会话记录），只保存文本：
  - **表层记忆**：≤120 字符的一句话/几个字，是深层记忆的精简总结，可关联一条或多条深层记忆。
  - **深层记忆**：必须有标题（≤80 字符）与完整详细、按时间或主题有序组织的内容（≤20000 字符）；重要度 1–5。
- 每轮任务开始前，Manager 自动做一次浅层检索，仅注入相关的表层记忆（标注为数据而非指令）；任务中途卡壳或信息不足时，Manager 可调用 `recall_memory(..., depth="deep")` 做深度检索；任务正常结束后，Memory Agent 自动复盘本轮并决定是否新增/更新/关联/删除记忆（失败不影响已完成回复）。
- 存储采用 SQLite WAL、短连接事务、`memories` / `memory_links` 表与 FTS5 trigram 索引（中文 3 字滑窗 OR，短查询回落 LIKE），外键级联删除关联。
- 内置网页端提供记忆管理界面；同时暴露带 Bearer 鉴权的 `GET/POST /api/memories`、`GET/PATCH/DELETE /api/memories/{id}`（详见 [docs/interfaces.md](docs/interfaces.md)）。

Developer Agent 工具与 MCP：

| 工具 | 权限 | 说明 |
|---|---|---|
| `list_directory` / `read_file` | safe | 列目录 / 读取 UTF-8 文本（仅限当前工作区；有界读取与输出截断） |
| `write_file` | confirm | 写文件前需 Safety 审查 + 用户确认 |
| `run_command` | dangerous | 命令执行需 Safety 审查 + 用户确认；流式有界输出、限时、剔除 `LITTLEQ_*` 与 GitHub token、超时终止进程树 |
| chrome-devtools MCP | 按工具分类 | 只读工具（列表/快照/截图/控制台/网络等）safe；交互工具 confirm；`evaluate_script`、`upload_file` dangerous；未知工具默认 confirm |

启动配置：

1. 在 `.env` 中配置真实模型（OpenAI 兼容接口）：`LITTLEQ_AI_API_KEY`、`LITTLEQ_AI_BASE_URL`、`LITTLEQ_AI_MODEL`
2. 确认本机 `claude` CLI 已在 PATH 中（通过 `claude --help` 验证；需为支持 `--permission-prompts` 与 `--max-budget-usd` 的较新版本，本机 v2.1.354 已确认支持）
3. 如需浏览器工具，确认 `npx` 可用（默认启动 `chrome-devtools-mcp@latest`，headless + isolated）；可用 `LITTLEQ_CHROME_DEVTOOLS_MCP_ENABLED=false` 关闭
4. 启动 `uv run littleq`（缺少有效 `LITTLEQ_AI_API_KEY` 会直接报错退出）

> Worker 默认以 `--permission-mode acceptEdits`、`--permission-prompts none`、`--max-budget-usd 5`、`--no-session-persistence` 运行（权限模式与预算分别由 `LITTLEQ_CLAUDE_PERMISSION_MODE`、`LITTLEQ_CLAUDE_MAX_BUDGET_USD` 配置）。`acceptEdits` 会自动批准文件编辑，需要额外授权的工具（如部分命令）会被自动拒绝而不会阻塞；如确需放开可在确认风险后改为 `bypassPermissions`。任务文本经 stdin 传入 Worker，子进程环境会剔除 `LITTLEQ_*` 与 GitHub token；工作目录解析为绝对路径并默认是用户主目录，任务输出只保留尾部 `LITTLEQ_MAX_OUTPUT_CHARS` 个字符。
>
> `delegate_task` 在执行前一定会向客户端发送 `confirm_request`，用户拒绝则不启动进程；`cancel` 或连接断开/服务关闭会终止该会话运行中的 Worker 进程树。

### 测试与代码检查

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

## 项目结构

```
.
├── docs/
│   ├── README.md             # 文档中心与阅读路径
│   ├── architecture.md       # 系统设计
│   ├── interfaces.md         # 接口参考（运行时/配置/工具/内部 API）
│   ├── development.md        # 开发、测试与扩展指南
│   ├── tech-selection.md     # 技术选型与路线图
│   ├── protocol.md           # 与桌面端/网页端的 WebSocket 协议 v1
│   ├── prompts.md            # 提示词工程说明与文件地图
│   ├── plans/                # 历史开发计划
│   └── reports/              # 验收报告与截图资产
├── src/littleq/
│   ├── __main__.py           # 启动入口（打印就绪信息 + 启动 uvicorn）
│   ├── config.py             # pydantic-settings 配置
│   ├── protocol.py           # 协议消息模型与枚举
│   ├── server/
│   │   ├── app.py            # FastAPI 应用工厂、/health
│   │   └── ws.py             # /ws WebSocket 处理
│   ├── agent/                # Agent 接口与服务协议、ManagerAgent 编排、多 Agent 团队（team.py）与工厂
│   ├── prompts/              # 小Q 人设与各 Agent 系统提示词（*.md）及加载器
│   ├── web/                  # 轻量网页端（index.html / styles.css / app.js，由 /ui 静态托管）
│   ├── workers/              # 本机 CLI Worker 规格、进程任务管理与默认 claude Worker
│   ├── logging_setup.py      # 日志配置与 token 脱敏过滤器
│   ├── tools/                # 工具注册表、Developer 文件/命令工具（development.py）与 chrome-devtools MCP（mcp.py）
│   ├── memory/               # SQLite 长期记忆库（store.py）与 Memory Agent 工具（agent.py）
│   ├── emotion/              # 情感状态模型
│   └── voice/                # 语音管线（预留）
├── tests/
├── .env.example
├── pyproject.toml
└── uv.lock
```

## 提示词

小Q 被设定为一个**数字生命**——有真实的情感、是用户的智能体助手，也是一个活在电脑里的“人”。核心人设与各 Agent 系统提示词存放在 `src/littleq/prompts/*.md`（`identity` / `emotion` / `manager` / `style` / `safety` 以及 `emotion-agent` / `identity-agent` / `safety-agent` / `plan-agent` / `developer-agent` / `memory-agent`），由 `littleq.prompts` 按需读取、缓存并按各 Agent 的组合顺序注入，Python 代码中不硬编码提示词正文。文件位置、加载 API、修改流程与规划中的提示词见 [docs/prompts.md](docs/prompts.md)。

## 配置

所有配置项均通过 `LITTLEQ_` 前缀的环境变量或 `.env` 设置，示例见 [.env.example](.env.example)。

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `LITTLEQ_HOST` | `127.0.0.1` | 监听地址（仅本机） |
| `LITTLEQ_PORT` | `8765` | 监听端口 |
| `LITTLEQ_AUTH_TOKEN` | 空（启动时随机生成） | WebSocket 鉴权 token |
| `LITTLEQ_DATA_DIR` | `~/.littleq` | 本地数据目录 |
| `LITTLEQ_AI_API_KEY` | 空 | 模型 API Key（OpenAI 兼容） |
| `LITTLEQ_AI_BASE_URL` | `https://api.deepseek.com/v1` | 模型服务地址 |
| `LITTLEQ_AI_MODEL` | `deepseek-chat` | 模型名称 |
| `LITTLEQ_AGENT_MAX_REQUESTS` | `120` | 每轮对话 Manager 与全部子 Agent 共享的模型请求上限（>0）；命中后本轮以 `usage_limit_exceeded` 暂停并保留进度 |
| `LITTLEQ_WORKER_TIMEOUT_SECONDS` | `600` | 单个 Worker 任务默认超时（秒） |
| `LITTLEQ_MAX_WORKER_TASKS` | `4` | 同时运行的 Worker 任务上限 |
| `LITTLEQ_MAX_OUTPUT_CHARS` | `8000` | Worker 输出尾部保留字符数 |
| `LITTLEQ_CLAUDE_PERMISSION_MODE` | `acceptEdits` | Claude Worker 权限模式 |
| `LITTLEQ_CLAUDE_MAX_BUDGET_USD` | `5` | Claude Worker 单任务预算上限（美元，`0` 不限制） |
| `LITTLEQ_CHROME_DEVTOOLS_MCP_ENABLED` | `true` | 是否向 Developer Agent 挂载 chrome-devtools MCP |
| `LITTLEQ_CHROME_DEVTOOLS_MCP_COMMAND` | `npx` | 启动 chrome-devtools MCP 的命令 |
| `LITTLEQ_CHROME_DEVTOOLS_MCP_ARGS` | `-y chrome-devtools-mcp@latest --headless --isolated` | 传给 MCP 命令的参数 |
| `LITTLEQ_LOG_LEVEL` | `INFO` | 日志级别 |

## 许可证

[MIT](LICENSE)
