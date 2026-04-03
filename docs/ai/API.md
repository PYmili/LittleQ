# AI 聊天模块 API

> AI 对话接口，支持 SSE 流式响应和普通响应

> ⚠️ 需要在请求头中携带有效的 token

---

## 接口列表

| 接口 | 方法 | 说明 |
|------|------|------|
| [AI 流式对话](#ai-流式对话) | POST | SSE 流式响应对话 |
| [AI 普通对话](#ai-普通对话) | POST | 同步获取完整响应 |

---

## AI 流式对话

发送消息与 AI 进行对话，返回 SSE 流式响应。

- **URL**: `POST /ai/chat`
- **认证**: 需要
- **Content-Type**: `application/json`
- **Accept**: `text/event-stream`

### 请求体

```json
{
  "message": "string",
  "sessionId": "string",
  "userId": "string"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| message | String | 是 | 用户消息内容 |
| sessionId | String | 是 | 会话唯一标识（UUID），最长64字符 |
| userId | String | 是 | 用户ID |

### 响应

Server-Sent Events (SSE) 流式响应：

```
data: 你好

data: ！

data: 有什么

data: 可以

data: 帮助

data: 你的

data: 吗？

```

### 说明

- 响应为 SSE 流式数据，每次返回一个文本片段
- **会话必须已存在**：调用此接口前，需先通过 `POST /session` 创建会话
- 如果会话不存在，将返回错误响应
- 历史消息会作为上下文传入 AI 模型，实现多轮对话
- 用户消息和 AI 回复会自动保存到会话中
- AI 可调用已注册的工具（文件操作、命令执行、HTTP请求等）

### 客户端示例

**JavaScript (fetch)**:

```javascript
async function chat(message, sessionId, userId) {
  const response = await fetch('/ai/chat', {
    method: 'POST',
    headers: {
      'Authorization': 'Bearer <token>',
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ message, sessionId, userId })
  });

  const reader = response.body.getReader();
  const decoder = new TextDecoder();

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    const chunk = decoder.decode(value);
    console.log(chunk); // 处理流式数据
  }
}
```

**Python (requests)**:

```python
import requests

def chat(message, session_id, user_id, token):
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }
    data = {
        'message': message,
        'sessionId': session_id,
        'userId': user_id
    }

    with requests.post('/ai/chat', headers=headers, json=data, stream=True) as response:
        for line in response.iter_lines():
            if line:
                print(line.decode('utf-8'))
```

---

## AI 普通对话

发送消息与 AI 进行对话，同步返回完整响应。

- **URL**: `POST /ai/chat/context`
- **认证**: 需要
- **Content-Type**: `application/json`

### 请求体

```json
{
  "message": "string",
  "sessionId": "string",
  "userId": "string"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| message | String | 是 | 用户消息内容 |
| sessionId | String | 是 | 会话唯一标识（UUID），最长64字符 |
| userId | String | 是 | 用户ID |

### 响应示例

**成功 (200)**:

```json
{
  "code": 200,
  "msg": "success",
  "data": "你好！有什么可以帮助你的吗？"
}
```

### 说明

- 同步等待 AI 生成完整回复后一次性返回
- 适用于需要一次性获取完整响应的场景
- 用户消息和 AI 回复会自动保存到会话中

---

## 错误响应

**未登录 (401)**:

```json
{
  "code": 401,
  "msg": "请先登录",
  "data": null
}
```

**会话不存在 (400)**:

```json
{
  "code": 400,
  "msg": "会话不存在，请先创建会话",
  "data": null
}
```

**参数错误 (400)**:

```json
{
  "code": 400,
  "msg": "message: 不能为空",
  "data": null
}
```

---

## AI 工具调用

AI 在对话过程中可自动调用以下工具：

### 文件操作工具 (FileTool)

| 工具名 | 说明 |
|--------|------|
| `read_file` | 读取指定路径的文件内容 |
| `list_directory` | 列出目录下的文件和子目录 |
| `create_file` | 创建新文件并写入内容 |
| `delete_file` | 删除指定的文件 |

### 命令执行工具 (CommandTool)

| 工具名 | 说明 |
|--------|------|
| `powershell_execute` | 执行 Windows PowerShell 命令 |
| `cmd_execute` | 执行 Windows CMD 命令 |

### HTTP 请求工具 (HttpTool)

| 工具名 | 说明 |
|--------|------|
| `http_get` | 发送 HTTP GET 请求 |
| `http_post` | 发送 HTTP POST 请求 |
| `http_put` | 发送 HTTP PUT 请求 |
| `http_delete` | 发送 HTTP DELETE 请求 |