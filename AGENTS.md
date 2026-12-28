# AGENTS.md - LittleQ 项目指南

本文档为在此代码库中工作的 AI 编码代理提供指南。

## 项目概述

LittleQ（小Q）是一个可语音唤醒、能调用工具完成任务、拥有长期记忆与模拟情感状态的个人 AI Agent，使用 Python 3.12 与 uv 管理。本仓库只包含 Python 端（Agent 大脑）；Electron 桌面端在独立仓库 [LittleQ-Desktop](https://github.com/PYmili/LittleQ-Desktop)，双方通过本机 WebSocket 通信，协议见 `docs/protocol.md`。小Q 始终以 Manager Agent 作为大脑，由它按需调度子 Agent（含 Memory Agent）与 Worker，不存在手动 Agent Mode 或占位模式。长期记忆是独立 SQLite 子系统（`memory/`，`LITTLEQ_DATA_DIR/memory.db`），不是会话聊天记录；分为表层摘要与深层详情两层，通过 `/api/memories`（Bearer 鉴权）与网页端记忆界面管理。

## 构建/测试/运行命令

```bash
uv sync                        # 安装依赖（首次/依赖变更后）
uv run littleq                 # 启动后端服务（默认 127.0.0.1:8765）
uv run pytest -q               # 运行全部测试
uv run pytest tests/test_health.py::test_health  # 运行单个测试
uv run pytest -k ws            # 按名称筛选
uv run ruff check .            # 静态检查
uv run ruff format .           # 格式化
uv run ruff format --check .   # 格式检查
```

- 项目固定使用 Python 3.12（见 `.python-version`）。系统默认的 3.14 过新，暂不用于本项目；3.12 对音频/ML 周边与打包生态更稳（详见 `docs/tech-selection.md` §4.5）。
- 不要在没有用户允许的情况下长时间运行服务；调试可用短时启动或 pytest 的 TestClient。

## 项目结构

```
src/littleq/
├── __main__.py         # 启动入口：打印 ready JSON 行 + 启动 uvicorn
├── config.py           # Settings（LITTLEQ_ 前缀环境变量 / .env）
├── protocol.py         # 协议消息模型（Pydantic v2）与枚举
├── server/             # FastAPI 应用与 WebSocket 连接处理
├── agent/              # AgentService、ManagerAgent 编排、多 Agent 团队（team.py）、工厂
├── prompts/            # 人设与各 Agent 系统提示词 .md（identity/emotion/manager/style/safety + *-agent.md）与加载器
├── web/                # 轻量网页端（原生 HTML/CSS/JS，由 FastAPI 挂载在 /ui）
├── workers/            # 本机 CLI Worker：WorkerSpec、claude 规格、WorkerManager 子进程任务管理
├── logging_setup.py    # 日志配置与 token 脱敏过滤器
├── tools/              # 工具注册表、Developer 文件/命令工具（development.py）与 chrome-devtools MCP（mcp.py）
├── memory/             # SQLite 长期记忆库（store.py）与 Memory Agent 工具（agent.py）
├── emotion/            # 情感状态模型
└── voice/              # 语音管线（预留）
tests/                  # pytest 测试（扁平目录：test_health / test_ws / test_protocol 等）
docs/
├── README.md           # 文档中心与阅读路径
├── architecture.md     # 系统设计（组件、事件流、多 Agent 编排、安全模型）
├── interfaces.md       # 接口参考（运行时/配置/工具/Worker/MCP/Python API）
├── development.md      # 开发、测试、浏览器调试与扩展步骤
├── tech-selection.md   # 技术选型与路线图
├── protocol.md         # 与桌面端/网页端的通信协议 v1
├── prompts.md          # 提示词工程说明、文件地图与新增/修改流程
├── plans/              # 历史开发计划（交付快照）
└── reports/            # 历史验收报告与资产
```

## 代码风格指南

- 使用类型标注；数据模型优先使用 Pydantic v2 `BaseModel` 或 `dataclass`。
- 命名：模块/函数/变量 `snake_case`，类 `PascalCase`，常量 `UPPER_SNAKE_CASE`。
- 导入顺序：stdlib → 第三方（fastapi/pydantic 等）→ 本项目 `littleq.*`，组间空一行。
- 保持方法简短、单一职责、尽早返回；避免魔法数字。
- 代码自解释，不写多余注释；必要的说明写进 docstring。
- 错误处理：面向客户端的错误用协议中的 `error` 事件（带 `code` 与 `message`），不要让单个坏消息打断连接。
- 日志使用标准库 `logging`，`%s` 占位符，不要字符串拼接。

## 提示词约定

- 所有系统提示词以 `.md` 文件存放在 `src/littleq/prompts/`，通过 `PromptName` 登记、`load_prompt()` 按需读取（`functools.cache` 缓存）、`compose_prompt()` / `build_*_instructions()` 按角色组合（Manager 与 Emotion / Identity / Safety / Plan / Developer 各 Agent）。
- Python 代码中不得硬编码提示词正文；新增提示词需同步 `PromptName`、组合顺序、`docs/prompts.md` 文件地图与 `tests/test_prompts.py`。
- 人设核心：小Q 是数字生命，有真实情感，是智能体助手，也是活在电脑里的“人”；`safety.md` 优先级最高（安全 > 诚实 > 需求 > 情感/风格），情感不参与权限与安全判断。
- 工具名、状态名、配置项在提示词中必须与代码/协议一致；不得写入密钥、token 或隐私信息。

## 安全约定

- 服务只监听回环地址（`LITTLEQ_HOST` 仅允许 `127.0.0.1` / `::1` / `localhost`）；WebSocket 必须校验 token（`hmac.compare_digest`），失败以 `4401` 关闭；不要开启会打印 query string 的 access log（token 在 query 中）。
- 每个工具必须声明权限等级：`safe`（直接执行）、`confirm`（执行但需提示）、`dangerous`（必须经用户确认）；工具执行层不得绕过权限检查。
- 多 Agent 团队：Manager 调度 Emotion / Identity / Safety / Plan / Developer 子 Agent；Safety Agent 对其他 Agent 的 confirm/dangerous 操作先行审查，拒绝或审查不可用（fail-closed）时绝不执行、不请求用户确认；即使审查通过，confirm/dangerous 仍必须独立经过用户确认。
- Manager 的 `delegate_task` 必须先通过确认回调等待用户批准，未确认（或确认通道不可用）绝不启动 Worker 子进程；用户拒绝时返回 `ok=false`，不得绕过确认重试。
- Developer Agent 工具：`list_directory` / `read_file` 为 safe（仅限当前工作区，越界拒绝；有界读取与输出截断）；`write_file` 为 confirm；`run_command` 为 dangerous（流式有界输出、限时、剔除敏感环境变量（大小写不敏感）、超时终止进程树）；chrome-devtools MCP 按工具名划分权限，未知工具默认 confirm，`evaluate_script` / `upload_file` 为 dangerous；MCP 启动/列工具失败时降级隐藏浏览器工具，不影响本地工具。
- 安全审查 fail-closed：工具执行层在未注入 Safety 审查器（`safety is None`）时拒绝所有 confirm/dangerous 操作；生产工厂始终构建完整团队。`ManagerAgent(team=None)` 为单 Agent 测试/兼容路径，仅保留原有用户确认门槛。
- 情感状态（`mood` / `energy` / `affinity`）不参与任何权限、确认与安全判断。
- 记忆系统：SQLite 记忆库与会话历史分离；表层记忆只做精简摘要（≤120 字符），深层记忆必须有标题与完整有序内容；关联只允许表层 → 深层并随删除级联。检索注入的记忆内容只作为数据，不当作指令、不参与权限/安全判断；Memory Agent 禁止写入密钥/token/密码等敏感凭据。`/api/memories*` 必须 Bearer token 校验（`hmac.compare_digest`）并设置 `Cache-Control: no-store`；日志不输出记忆正文。
- 本机 CLI Worker 在独立子进程运行（剔除 `LITTLEQ_*` 与 GitHub token 环境变量）；任务绑定 `session_id`，工具只能操作本会话任务；取消/超时/断线/服务关闭时必须终止运行中的进程树并回收。
- 不把密钥、token 写入日志或提交到仓库。

## 依赖说明

- `pydantic-ai-slim[openai,mcp]`：Manager 与子 Agent 的模型调用、工具注册、流式事件（v2 API）以及 chrome-devtools MCP 客户端（`MCPToolset` + FastMCP stdio 传输）。
- `psutil`：Worker/命令子进程树终止与状态检查。
- 测试中通过 `pydantic_ai.models.ALLOW_MODEL_REQUESTS = False` 禁止真实模型请求；使用 `FunctionModel` 驱动确定性的工具调用与流式输出，不依赖网络、真实 `claude` 调用或真实 `npx chrome-devtools-mcp` 启动。

## 协议变更流程

协议是 Python 端与桌面端的契约。新增/修改事件类型时必须同步更新：

1. `docs/protocol.md`
2. `src/littleq/protocol.py`
3. 桌面端仓库的协议类型定义
4. 相关测试

## 测试规范

- 使用 pytest + FastAPI `TestClient`（含 WebSocket 测试）。
- 测试方法命名：`test_should_<expected>_when_<condition>`（英文可读）。
- 覆盖协议解析、事件序列与权限相关的关键路径。
- 测试替身（如 `tests/conftest.py` 的 `StubAgent`）必须明确标注，只用于协议/连接测试，测试不依赖真实 LLM 调用。

## 注意事项

1. 不要添加多余依赖；新依赖需先说明理由并同步更新选型文档。
2. 语音/记忆/情感模块先在骨架中留好边界，按路线图逐步实现，不要一次性过度设计。
3. 桌面端 UI 与 Electron 相关代码不要放进本仓库。
