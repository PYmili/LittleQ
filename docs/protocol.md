# LittleQ 通信协议 v1

Python 后端（本仓库）与 Electron 桌面端（[LittleQ-Desktop](https://github.com/PYmili/LittleQ-Desktop)）之间通过本机 WebSocket 通信。所有消息均为 JSON 文本帧，字段使用 `snake_case`。

## 连接

```
ws://127.0.0.1:8765/ws?token=<auth_token>
```

- 服务只监听 `127.0.0.1`。
- `token` 取自服务端配置 `LITTLEQ_AUTH_TOKEN`；未配置时每次启动随机生成。
- token 校验失败：服务端以关闭码 `4401` 断开连接。
- 校验通过后，服务端立即发送 `ready` 事件。

```json
{ "type": "ready", "protocol": 1, "version": "0.1.0" }
```

健康检查：`GET /health` → `{"status":"ok","version":"0.1.0"}`。

## 客户端 → 服务端

| type | 字段 | 说明 |
|---|---|---|
| `ping` | — | 心跳探测，服务端回 `pong` |
| `chat` | `session_id`, `text` | 发起一轮对话（文本输入） |
| `confirm_response` | `session_id`, `call_id`, `approved` | 对 `confirm_request` 的授权结果 |
| `cancel` | `session_id` | 取消该会话当前进行中的任务 |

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
| `tool_result` | `session_id`, `call_id`, `ok`, `summary`, `output` | 工具执行结果 |
| `confirm_request` | `session_id`, `call_id`, `tool`, `description`, `arguments` | 请求用户确认危险操作 |
| `done` | `session_id`, `message_id` | 本轮回复结束 |
| `error` | `session_id`, `code`, `message` | 错误 |

一轮典型对话的事件顺序：

```
state(thinking) → emotion(...) → [tool_call → (confirm_request → confirm_response) → tool_result]* → token* → state(idle) → done
```

## 约定

- 同一 `session_id` 的对话按到达顺序串行处理。
- 服务端未知 `type` 时返回 `error`（`code: "unsupported_message"`），不关闭连接。
- 新增事件类型需同步更新本文件、Python `littleq.protocol` 与桌面端仓库的协议类型定义。
