# Python Agent 后端初始化 验收报告

- 日期：2026-12-28
- 分支：`feat/python-backend-init`（基线 `main @ 14b013c`，后续修复提交 `ebc509c` 及文档提交）
- 环境：Windows 11；Python 3.12.16（uv 管理）；uv 0.13.6；Node 24 / pnpm 12（仅用于确认桌面端未改动）；本地服务端口 18767 / 18768（冒烟）
- 设计规格：[技术选型](../tech-selection.md) · [通信协议 v1](../protocol.md) · [开发计划](../plans/python-agent-init.md)
- 压测报告：不适用（见“测试与压测”）

## 功能验收

| 项目 | 结果 | 证据 |
| --- | --- | --- |
| 旧 Java 代码/构建文件/SQL/旧文档已移除，仅保留 LICENSE | 通过 | `git show --stat 8a51884`；工作树仅含 Python 项目文件 |
| 技术选型文档完成，关键信息有来源 | 通过 | `docs/tech-selection.md`（Context7 4 个库、Tavily 5 组查询、PyPI 版本查询；未核实项明确标注） |
| 协议 v1 文档与实现一致 | 通过 | `docs/protocol.md` 与 `src/littleq/protocol.py`、`server/ws.py`；审查复核 |
| uv 项目与 Python 3.12 环境 | 通过 | `.python-version`、`pyproject.toml`、`uv.lock`、`uv sync` 成功 |
| `GET /health` | 通过 | `{"status":"ok","version":"0.1.0"}`（TestClient + 真实服务冒烟） |
| WS 鉴权：错误/缺失 token | 通过 | 真实服务：`wrong_token_close: 4401 unauthorized`；pytest `test_ws_rejects_*` |
| WS 握手与心跳 | 通过 | `ready` / `ping` → `pong` |
| 文本 `chat` 事件流 | 通过 | `state(thinking) → emotion → token* → state(idle) → done`，真实服务冒烟与 pytest |
| 取消进行中的轮次 | 通过 | pytest `test_ws_cancel_interrupts_active_chat`：`state(idle)` + `error(cancelled)`，之后无旧 token |
| 同会话新 `chat` 替换旧轮次 | 通过 | pytest `test_ws_new_chat_replaces_active_turn` |
| Agent 异常不中断连接 | 通过 | pytest `test_ws_agent_failure_sends_idle_and_error_without_closing` |
| 未知类型 / 非法 JSON / 非文本帧 / 字段缺失 | 通过 | 返回 `error`，连接保持可用（pytest + 真实服务冒烟） |
| 日志不泄露 token | 通过 | `logging_setup.TokenRedactingFilter`；真实服务日志为 `WebSocket /ws?token=***`；标准输出仅保留供父进程解析的 ready 行 |
| ready 晚于端口监听 | 通过 | 真实启动日志顺序：`Uvicorn running` 之后输出 ready；端口被占用时退出码 3 且无 ready 行 |
| 只允许回环监听 | 通过 | `test_settings_rejects_non_loopback_host` |
| 项目文档 | 通过 | `README.md`、`AGENTS.md`、`.env.example`、`.gitignore` |

## UI 验收

不适用：本次明确不修改 `LittleQ-Desktop`，桌面端仓库未被改动。

## 独立审查

- 审查代理：1 个独立子代理（未参与实现），只读审查 `14b013c..HEAD`；修复后由同一代理复核。
- diff 范围：`main..feat/python-backend-init`
- 初次发现：blocker 0 / major 7 / minor 7 / nit 5。
- 处理：
  - major 1 日志 token 泄露 → 修复：`access_log=False` + 全量日志 `TokenRedactingFilter`，补测试 3 个
  - major 2 非法 `type`（list/dict）与二进制帧导致连接异常断开 → 修复：类型守卫 + `websocket.receive()` 区分帧类型，返回 `error` 不断连，补测试
  - major 3 `ready` 早于端口绑定 → 修复：`uvicorn.Server` 启动完成后输出；端口占用退出不输出 ready，已冒烟验证
  - major 4 协议“串行”描述与实现不一致、空闲 `cancel` 产生多余 `done` → 修复：明确“同会话新 chat 替换旧轮次 + cancel”终止语义并同步协议文档与测试
  - major 5 Agent 异常缺少终止状态、重复日志 → 修复：发送 `state(idle)` + `error(internal_error)`，去除重复日志，补测试
  - major 6 pending future 无会话隔离/不清理 → 修复：按 `(session_id, call_id)` 索引，轮次结束/取消/断线清理
  - major 7 缺少并发路径测试与 Agent 注入点 → 修复：`create_app(..., agent=...)`，新增取消、替换、异常、空闲取消测试（24 → 31）
  - minor 8–14 已修复：回环地址校验、协议可选字段/错误码说明、测试隔离 `.env`、`MemoryStore` 返回最近 N 条、AGENTS 命令修正、选型表规划标注与显式 `pydantic` 依赖、本验收报告
  - nit：统一 `dump_server_event` 序列化；`PlaceholderAgent` 复用 `EmotionState`；移除重复 `TEST_TOKEN`；`KNOWN_CLIENT_TYPES` 仍为手工常量（已加非字符串 type 测试，非阻断）
- 同一审查代理复核（提交 `ebc509c` 后）：**无剩余 blocker / major**，确认 7 条 major 修复到位且未引入新阻断问题。
- 复核非阻断 caveat（已记录，不阻塞合并）：
  - 端口被占用时退出码为 3 且无 ready 行，但 uvicorn 内部 `sys.exit(3)` 可能打印 `Task exception was never retrieved` 堆栈，后续可优化为干净退出
  - `_pending` 会话隔离/清理逻辑已实现，但 M0 还没有真实 `confirm_request` 写入路径，端到端确认流在 M1 补测试
  - 轮次终止依赖 Agent 自身不再在 `Done` 后继续产出；M1 接入真实 Agent 循环时用显式 turn 结束状态约束
  - WS 测试的 `_receive_until` 无超时，回归缺失事件时会挂起（测试辅助限制）

## 测试与压测

- `uv run ruff check .` → All checks passed
- `uv run ruff format --check .` → 31 files already formatted
- `uv run pytest -q` → **31 passed**, 1 warning（FastAPI TestClient 的 `StarletteDeprecationWarning: httpx … httpx2`，非阻断）
- 真实服务端到端冒烟（端口 18767）：
  - `/health` → `{"status":"ok","version":"0.1.0"}`
  - WS `ready` → `{"type":"ready","protocol":1,"version":"0.1.0"}`；`ping` → `pong`
  - `chat` → `['state','emotion','token'×6,'state','done']`，拼接文本 44 字
  - 空闲 `cancel` → 仅 `state(idle)`
  - `{"type": []}` → `unsupported_message`；二进制帧 → `invalid_message`；随后 `ping` → `pong`
  - 错误 token → `ConnectionClosed` code `4401`，reason `unauthorized`
  - 占用端口启动第二个实例 → exit 3，无 ready 行；结束后端口已释放
- 既有失败基线：无（原 Java 测试随代码移除；本次改动前无失败用例）
- 新增回归：`tests/test_ws.py` 取消/替换/异常/非法帧负例；`tests/test_logging_setup.py` token 脱敏
- 压测：未运行完整压测（M0 骨架无吞吐/SLA 指标）。替代证据：20 个并发 WS 连接各自 `ready → ping → chat → done`，**20/20 完成，0 错误**，总耗时 0.05s，p50 24ms，p95 25ms，max 47ms（端口 18768）
- 构建/安装：`uv sync` 成功；`.venv` 已创建

## 发现的问题

| 问题 | 处理 | Issue |
| --- | --- | --- |
| 日志打印 query 中的 token | 已修复并验证 | 无（初始化阶段未建 Issue） |
| 非字符串 type / 二进制帧崩溃断连 | 已修复并补测试 | 无 |
| ready 早于监听 | 已修复并冒烟验证 | 无 |
| 取消/替换/异常协议语义不清且缺测试 | 已修复并同步文档 | 无 |
| pending future 无会话隔离/清理 | 已修复 | 无 |
| 监听地址可被配置为非回环 | 已修复（仅回环校验） | 无 |
| 记忆查询返回最早而非最近消息 | 已修复并补测试 | 无 |

## 合并与门禁

- PR：<https://github.com/PYmili/LittleQ/pull/1>（`feat/python-backend-init` → `main`）
- 平台门禁：仓库未配置 CI 检查；无平台 review/test 门禁
- merge commit：`beb84c0`（用户确认后合并）
- 计划/报告状态：已合并；远程功能分支 `feat/python-backend-init` 已删除

## 未验证 / 限制

- 真实 LLM 调用、多步 Agent 循环、真实工具执行器（M1）尚未实现；当前回复来自 `PlaceholderAgent`
- 语音管线（M3）、长期记忆向量检索（M2）、情感更新逻辑（M4）仅留模块边界
- 语音音频通道归属（Python 直接声卡 vs Electron）待后续确认
- `confirm_response` 的 pending future 结构已按 `(session_id, call_id)` 隔离，但 M0 没有真实工具发起 `confirm_request`，端到端确认流在 M1 覆盖
- `TestClient` 的 httpx 弃用 warning 非阻断，M1 评估升级
- 选型文档中第三方延迟/体积数字待本机实测

## 保留的未提交改动

- 无。所有改动均已提交到 `feat/python-backend-init`。

## 验收环境与清理

- 启动的服务 / 端口：`littleq` 冒烟实例 18767、18768；均由主代理启动并在测试后按 PID 终止
- 已停止的进程与端口复核：`netstat` 确认 18767/18768 无 LISTENING 残留
- 测试数据：冒烟数据位于系统临时目录（`%TEMP%/littleq-*`），未写入仓库；`.venv` 与 `__pycache__` 已 gitignore
- 桌面端：`LittleQ-Desktop` 仅作为只读参考克隆在本地，已还原为 `main` 原始提交且未推送任何改动（无分支/文件变更）
