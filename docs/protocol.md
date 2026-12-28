# LittleQ 通信协议 v1

Python 后端（本仓库）与 Electron 桌面端（[LittleQ-Desktop](https://github.com/PYmili/LittleQ-Desktop)）之间通过本机 WebSocket 通信。所有消息均为 JSON 文本帧，字段使用 `snake_case`。

## 连接

```
ws://127.0.0.1:8765/ws?token=<auth_token>
```

- 服务只监听回环地址（`127.0.0.1` / `::1` / `localhost`）。
- `token` 取自服务端配置 `LITTLEQ_AUTH_TOKEN`；未配置时每次启动随机生成。
- token 校验失败：服务端接受连接后立即以关闭码 `4401`（reason `unauthorized`）断开。
- 启动就绪后，服务端向标准输出打印一行 `{"event":"ready","host":...,"port":...,"token":...}`。
- 校验通过后，服务端立即发送 `ready` 事件（注意：WS 的 `ready` 不包含 token，token 只出现在启动 stdout 的 ready JSON 行与 `.env` 配置中）。

```json
{ "type": "ready", "protocol": 1, "version": "0.1.0" }
```

健康检查：`GET /health` → `{"status":"ok","version":"0.1.0"}`。HTTP/CLI/配置接口详见 [interfaces.md](./interfaces.md) §1–§2。

## 客户端 → 服务端

| type | 字段 | 说明 |
|---|---|---|
| `ping` | — | 心跳探测，服务端回 `pong` |
| `chat` | `session_id`, `text` | 发起一轮对话（文本输入）；同会话已有进行中轮次时，旧轮次先被取消 |
| `confirm_response` | `session_id`, `call_id`, `approved` | 对 `confirm_request` 的授权结果，按 `(session_id, call_id)` 匹配；不存在或已过期时忽略 |
| `cancel` | `session_id` | 取消该会话当前进行中的轮次；若没有进行中轮次，仅返回 `state(idle)` |

```json
{ "type": "chat", "session_id": "s-1", "text": "帮我把桌面整理一下" }
{ "type": "confirm_response", "session_id": "s-1", "call_id": "c-1", "approved": true }
{ "type": "cancel", "session_id": "s-1" }
```

## 服务端 → 客户端

| type | 字段 | 说明 |
|---|---|---|
| `ready` | `protocol`, `version` | 握手完成 |
| `pong` | — | 心跳响应 |
| `state` | `session_id`, `state` | Agent 状态：`idle` / `listening` / `thinking` / `speaking` / `working` |
| `emotion` | `session_id`, `mood`, `energy`, `affinity` | 情感状态：`mood` 为 `calm` / `happy` / `curious` / `focused` / `concerned`；`energy`、`affinity` 取值 `0.0`–`1.0` |
| `asr_partial` | `session_id`, `text` | 语音识别中间结果（预留） |
| `asr_final` | `session_id`, `text` | 语音识别最终结果（预留） |
| `token` | `session_id`, `text` | 流式回复文本片段 |
| `tool_call` | `session_id`, `call_id`, `name`, `arguments`, `permission` | 开始调用工具；`permission` 为 `safe` / `confirm` / `dangerous` |
| `tool_result` | `session_id`, `call_id`, `ok`, `summary`, `output`（可选，无输出时省略） | 工具执行结果 |
| `confirm_request` | `session_id`, `call_id`, `tool`, `description`, `arguments` | 请求用户确认 `confirm` / `dangerous` 操作 |
| `done` | `session_id`, `message_id` | 本轮回复正常结束 |
| `error` | `session_id`（可选，无关联会话时省略）, `code`, `message` | 错误；带 `session_id` 时表示该轮次终止 |

错误码：

| code | 含义 |
|---|---|
| `invalid_message` | 非法 JSON、非文本帧、缺少/非法字段 |
| `unsupported_message` | 未知的客户端消息 `type`（含非字符串 `type`） |
| `internal_error` | Agent 执行异常，本轮终止 |
| `usage_limit_exceeded` | 本轮模型请求达到上限，任务暂停并保留进度（可回复“继续”），本轮终止 |
| `cancelled` | 本轮被 `cancel` 或同会话新 `chat` 取消，本轮终止 |

## 轮次语义

- 同一 `session_id` 同一时刻只处理一轮对话；同一连接上的不同 `session_id` 可并行。
- 每轮对话的模型请求上限为 `LITTLEQ_AGENT_MAX_REQUESTS`（默认 `120`），由 Manager 与所有子 Agent 共享；上限按轮次重新计数。
- `permission` 为 `confirm` 或 `dangerous` 的工具调用会先发送 `tool_call`，再发送与 `tool_call.call_id` 相同的 `confirm_request`；收到对应 `confirm_response` 之前该工具保持挂起。期间收到 `cancel` 会中止挂起并走取消终止流程。
- `confirm_request` 没有内置超时：客户端长时间不响应时该轮次保持等待，直到收到对应的 `confirm_response`、`cancel` 或连接断开。
- `cancel`、连接断开或服务关闭时，服务端会终止该会话由 Manager 派发的运行中本地 Worker 任务。
- 正常结束：`state(idle)` → `done`。
- 失败结束：`state(idle)` → `error(code="internal_error")`。
- 达到请求上限：`state(idle)` → `error(code="usage_limit_exceeded")`；服务端保存本轮已完成的消息（含工具结果），下一轮可回复“继续”接着做，并取消该会话运行中的 Worker 任务。
- 被取消：`state(idle)` → `error(code="cancelled")`。
- `done` 与带 `session_id` 的 `error` 互斥，每个已开始的轮次恰好以其中之一结束。
- `cancel` 或同会话新 `chat` 触发的取消等待旧任务结束后再发送终止事件，之后才发送新轮次的事件。
- 连接断开时服务端静默取消该连接所有任务，不再发送终止事件。

一轮典型对话的事件顺序：

```
state(thinking) → emotion(...) → [tool_call → (confirm_request → confirm_response) → tool_result]* → token* → state(idle) → done
```

## 字段约束与消息示例

- 所有消息为 JSON 对象，必填 `type` 为字符串；`session_id`、`call_id` 为字符串；`arguments` 为 JSON 对象，`output` 为任意 JSON 值；`text` 为字符串；字段缺失或类型不符合 `littleq.protocol` 模型时返回 `error(code="invalid_message")`。
- 服务端事件示例：

```json
{"type":"state","session_id":"s-1","state":"thinking"}
{"type":"emotion","session_id":"s-1","mood":"curious","energy":0.62,"affinity":0.58}
{"type":"token","session_id":"s-1","text":"已经帮你"}
{"type":"tool_call","session_id":"s-1","call_id":"call-0","name":"analyze_emotion","arguments":{"user_text":"帮我写个文件"},"permission":"safe"}
{"type":"tool_result","session_id":"s-1","call_id":"call-0","ok":true,"summary":"用户情绪：轻松期待；小Q 情绪更新为 happy","output":{"ok":true,"user_emotion":"轻松期待"}}
{"type":"tool_call","session_id":"s-1","call_id":"call-0:call-1","name":"write_file","arguments":{"path":"D:/demo/note.txt","content":"hello"},"permission":"confirm"}
{"type":"confirm_request","session_id":"s-1","call_id":"call-0:call-1","tool":"write_file","description":"写入文件 D:/demo/note.txt（共 5 个字符）","arguments":{"path":"D:/demo/note.txt","content":"hello"}}
{"type":"tool_result","session_id":"s-1","call_id":"call-0:call-1","ok":true,"summary":"已写入文件 D:/demo/note.txt（5 字节）","output":{"ok":true,"path":"D:/demo/note.txt","bytes_written":5}}
{"type":"state","session_id":"s-1","state":"idle"}
{"type":"done","session_id":"s-1","message_id":"9c0b6c5a-..."}
{"type":"error","session_id":"s-1","code":"internal_error","message":"model request failed"}
{"type":"error","session_id":"s-1","code":"usage_limit_exceeded","message":"已达到本轮模型请求上限（120 次），任务已暂停并保留当前进度。请回复“继续”接着做，或调大 LITTLEQ_AGENT_MAX_REQUESTS 并重启服务后重试。"}
{"type":"error","session_id":"s-1","code":"cancelled","message":"turn cancelled"}
```

- 典型轮次序列（带确认）：

```text
C→S chat
S→C state(thinking)
S→C tool_call(delegate_developer, safe, call-0)
S→C tool_call(write_file, confirm, call-0:call-1)
S→C confirm_request(call_id=call-0:call-1)
C→S confirm_response(call_id=call-0:call-1, approved=true)
S→C tool_result(call_id=call-0:call-1, ok=true)
S→C tool_result(call_id=call-0, ok=true)
S→C token*
S→C state(idle)
S→C done
```

- 错误终止：`state(idle)` → `error(code="internal_error" | "usage_limit_exceeded" | "cancelled")`；`done` 与带 `session_id` 的 `error` 互斥。
- 消息字段以 `src/littleq/protocol.py` 的 Pydantic 模型为准；新增/修改字段属于协议变更，按 `AGENTS.md` 的四步同步。

## 约定

- 服务端关闭 `uvicorn.access` 访问日志，并通过 `TokenRedactingFilter` 对所有日志中的 token 脱敏（WebSocket 握手行由 `uvicorn.error` 输出，日志中显示为 `token=***`）。
- 服务端未知 `type`、非法 JSON、二进制帧或字段校验失败时返回 `error`，不关闭连接。
- 子 Agent（如 Developer Agent）嵌套调用的工具同样以 `tool_call` / `tool_result` / `confirm_request` 事件呈现，`call_id` 形如 `<父工具 call_id>:<子工具 call_id>` 以避免冲突；事件顺序与 `tool_call → confirm_request → tool_result` 语义不变。
- 新增事件类型需同步更新本文件、Python `littleq.protocol` 与桌面端仓库的协议类型定义。
