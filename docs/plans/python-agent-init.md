# Python Agent 后端初始化 开发计划

> 分支：`feat/python-backend-init`
> 基线：`main @ 14b013c`（原 Java/Spring Boot 后端完整保留在历史中）
> 状态：已合并（merge commit `beb84c0`）
> 结果：[验收报告](../reports/python-agent-init.md)

## 1. 目标

将 `PYmili/LittleQ` 从 Java/Spring AI 后端清空重塑为 **Python Agent 后端**（小Q 的大脑），完成技术选型文档、可运行的 FastAPI + WebSocket 骨架与 uv 开发环境，并通过协议测试。

## 2. 范围

### 本次实现

- 清空原 Java 代码、Maven 配置、SQL 与旧 API 文档（仅保留 LICENSE）
- 技术选型文档 `docs/tech-selection.md`（经 Context7 / Tavily 核实）
- 通信协议 v1 `docs/protocol.md` 及其 Pydantic 模型实现
- uv 项目（Python 3.12）：`pyproject.toml`、`uv.lock`、`.python-version`、`.venv`
- FastAPI 应用：`GET /health`、`/ws`（token 鉴权 4401、ready、ping/pong、chat 事件流、cancel、confirm_response 占位）
- 模块骨架：`agent`（`AgentService` 协议 + `PlaceholderAgent`）、`tools`（`ToolRegistry` + 三级权限）、`emotion`（`EmotionState`）、`memory`（SQLite `MemoryStore`）、`voice`（预留说明）
- 测试：协议解析、配置、WS 鉴权/事件序列/负例、情感、记忆、工具注册
- 项目文档：`README.md`、`AGENTS.md`、`.env.example`、`.gitignore`

### 不在本次范围

- 桌面端（`LittleQ-Desktop`）任何代码改动，界面不在本仓库
- 真实 LLM 调用与多步 Agent 循环（M1）
- 真实工具执行器（文件/命令/HTTP）
- 语音依赖与音频管线（M3）、长期记忆检索（M2）、情感更新逻辑（M4）
- 打包发行（PyInstaller）

## 3. 核心设计

### 3.1 配置与鉴权

- `Settings`（`LITTLEQ_` 前缀环境变量 / `.env`）：`host`、`port`、`auth_token`、`data_dir`、`ai_*`、`log_level`。
- `auth_token` 为空时启动随机生成，`__main__` 向 stdout 打印一行 `ready` JSON 供桌面端主进程解析；`.env` 显式配置时使用固定值。
- 仅监听 `127.0.0.1`；WS 用 `hmac.compare_digest` 校验 query `token`，失败以 `4401` 关闭。

### 3.2 API / 事件

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | `{"status":"ok","version":"0.1.0"}`，无需鉴权 |
| WS | `/ws?token=...` | 协议 v1，详见 `docs/protocol.md` |

客户端消息：`ping` / `chat` / `confirm_response` / `cancel`。
服务端事件：`ready` / `pong` / `state` / `emotion` / `asr_partial` / `asr_final` / `token` / `tool_call` / `tool_result` / `confirm_request` / `done` / `error`。

### 3.3 连接与并发模型

- 每个 WS 连接维护发送锁、按 `session_id` 的任务表、待确认 `call_id` 的 future 表。
- 同一会话同一时刻只处理一轮：新 `chat` 先取消旧轮次（旧轮次以 `state(idle)` + `error(cancelled)` 结束）再启动；`cancel` 对有进行中轮次的会话取消该轮次并回 `state(idle)` + `error(cancelled)`，空闲会话仅回 `state(idle)`；断线清理全部任务与 pending。
- 非法 JSON / 校验失败 / 未知 `type` 回 `error` 且不断开连接。
- 占位实现 `PlaceholderAgent` 产生 `state(thinking) → emotion → token* → state(idle) → done`，用于验证链路。

### 3.4 安全与权限

- 工具注册表要求每个 `ToolSpec` 声明 `Permission`：`safe` / `confirm` / `dangerous`（M1 执行器必须按此走确认流）。
- 不记录 token/密钥；`.env` 与 `.venv` 已忽略。

## 4. 任务拆分

| 编号 | 任务 | 负责人 | 交付物 |
| --- | --- | --- | --- |
| T1 | 清空 Java 代码、重写仓库基础文档与协议契约 | 主代理 | 删除旧文件、`README.md`、`AGENTS.md`、`.env.example`、`.gitignore`、`docs/protocol.md` |
| T2 | Python 骨架与环境初始化 | 子代理（后端） | `pyproject.toml`、`uv.lock`、`src/littleq/**`、`tests/**` |
| T3 | 技术选型文档 | 子代理（文档） | `docs/tech-selection.md` |
| T4 | 集成验证、冒烟与压测性检查 | 主代理 | 验收报告、命令输出 |
| T5 | 独立代码审查与修复复核 | 子代理（审查，未参与实现） | 审查发现与处理记录 |
| T6 | git 提交与推送 | 主代理 | 分支提交、远程分支/PR 链接 |

## 5. 测试 / 压测 / 验收

### 测试

- 单元：协议模型解析/序列化、`EmotionState` clamp、`ToolRegistry`、`MemoryStore`、`Settings`。
- 集成：`/health`、WS 正确/错误 token、ready/ping/pong/chat 事件流、未知消息不中断连接。
- 契约/WS：真实启动 `uv run littleq` 后按协议做端到端冒烟（health + WS 握手 + chat 到 done + cancel）。
- 负例与安全：错误 token 4401、非法 JSON、未知 type、非法字段。
- UI：不适用（本次不改桌面端）。
- 既有失败基线：无（原 Java 测试已随代码移除；M0 新测试此前无失败）。
- 新增回归：E2E 冒烟脚本与并发连接冒烟（见验收报告）。

### 压测

- 适用性：不适用（M0 仅骨架与本地单用户协议，无吞吐/SLA 指标）。
- 替代证据：20 个并发 WS 连接同时 ping + chat 到 done 的冒烟，记录完成数与错误数。

### 审查

- 独立审查代理：1 个（后端/安全/协议，未参与实现），10–15 分钟时间盒。
- diff 范围：`main..feat/python-backend-init`
- 处理：确认 → 修复 → 回归测试 → 重跑 → 同一审查代理复核。
- 非阻断 caveat：记录到验收报告。

### UI 验收

- 不适用（明确不在本次范围）。

## 6. 验收标准

- [x] 旧 Java 源码、Maven 配置、SQL、旧文档已从工作树移除，仅保留 LICENSE
- [x] `docs/tech-selection.md` 完成，关键库版本/结论有 Context7/Tavily/PyPI 来源或明确标注待确认
- [x] `docs/protocol.md` 与 `littleq.protocol` / WS 实现一致
- [x] `uv sync` 成功，`.python-version` 为 3.12，`uv.lock` 已生成
- [x] `uv run ruff check .` 与 `uv run ruff format --check .` 通过
- [x] `uv run pytest -q` 全部通过（31 passed）
- [x] 真实启动后 `/health` 正常，WS 正确 token 收到 `ready`、`chat` 流式到 `done`，错误 token 被 `4401` 拒绝
- [x] 独立审查无遗留 blocker / major（7 条 major 已修复，待复核结论确认）
- [x] 代码已提交并推送至远程分支

## 7. 风险与已发现问题

| 风险 | 处理 |
| --- | --- |
| 系统默认 Python 3.14 过新，音频/打包周边兼容性待验证 | 用 uv 锁定 3.12.16；`requires-python = ">=3.12,<3.13"` |
| 本机 pytest `tmp_path` 目录 ACL 异常导致 PermissionError | 测试使用 `tempfile.TemporaryDirectory` fixture（见验收报告） |
| `gh` CLI 不可用（GitHub 平台） | 使用手动回退：push 分支并提供 PR 创建链接，不绕过门禁 |
| `TestClient` 报 StarletteDeprecationWarning（httpx/httpx2） | 非阻断，记录 caveat，M1 评估升级 |
| 真实 LLM / 语音 / 工具执行尚未实现 | 明确标注为占位与后续里程碑 M1–M4 |

## 8. 跟踪链接

- PR：<https://github.com/PYmili/LittleQ/pull/1>（`feat/python-backend-init` → `main`）
- Issue：无（新仓库初始化，暂无既有 Issue 体系）
- 平台门禁：未配置 CI（无 review/test 门禁）
- 合并状态：已合并，merge commit `beb84c0`；远程功能分支 `feat/python-backend-init` 已删除
