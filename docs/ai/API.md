# AI 聊天模块 API

> AI 对话接口，支持 SSE 流式响应

> ⚠️ 需要在请求头中携带有效的 token

---

## 接口列表

| 接口 | 方法 | 说明 |
|------|------|------|
| [AI 对话](#ai-对话) | POST | 与 AI 进行对话 |

---

## AI 对话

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

### 客户端示例

**JavaScript (EventSource)**:

```javascript
const eventSource = new EventSource('/ai/chat', {
  headers: {
    'Authorization': 'Bearer <token>',
    'Content-Type': 'application/json'
  }
});

// 注意：EventSource 不支持 POST 请求，需使用 fetch API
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

### 错误响应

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