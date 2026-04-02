# 会话模块 API

> 聊天会话管理接口

> ⚠️ 所有接口需要在请求头中携带有效的 token

---

## 接口列表

| 接口 | 方法 | 说明 |
|------|------|------|
| [获取会话消息列表](#获取会话消息列表) | GET | 获取会话历史消息 |
| [获取用户会话列表](#获取用户会话列表) | GET | 获取当前用户所有会话 |
| [创建会话](#创建会话) | POST | 创建新会话 |
| [更新会话标题](#更新会话标题) | PUT | 更新会话标题 |
| [删除会话](#删除会话) | DELETE | 删除指定会话 |
| [清除会话消息](#清除会话消息) | DELETE | 清除会话所有消息 |

---

## 获取会话消息列表

获取指定会话的所有历史消息。

- **URL**: `GET /session/{sessionId}`
- **认证**: 需要

### 路径参数

| 参数 | 类型 | 说明 |
|------|------|------|
| sessionId | String | 会话唯一标识（UUID），最长64字符 |

### 响应示例

**成功 (200)**:

```json
{
  "code": 200,
  "msg": "success",
  "data": [
    {
      "messageType": "USER",
      "text": "你好",
      "metadata": {}
    },
    {
      "messageType": "ASSISTANT",
      "text": "你好！有什么可以帮助你的吗？",
      "metadata": {}
    }
  ]
}
```

**失败 (404)**:

```json
{
  "code": 404,
  "msg": "会话不存在",
  "data": null
}
```

---

## 获取用户会话列表

获取当前用户的所有会话列表，按最后活跃时间倒序排列。

- **URL**: `GET /session/list`
- **认证**: 需要

### 响应示例

```json
{
  "code": 200,
  "msg": "success",
  "data": [
    {
      "id": 1,
      "sessionId": "550e8400-e29b-41d4-a716-446655440000",
      "userId": 1,
      "title": "关于编程的对话",
      "messages": null,
      "createdAt": "2024-01-01T10:00:00",
      "updatedAt": "2024-01-01T12:00:00"
    },
    {
      "id": 2,
      "sessionId": "550e8400-e29b-41d4-a716-446655440001",
      "userId": 1,
      "title": null,
      "messages": null,
      "createdAt": "2024-01-02T09:00:00",
      "updatedAt": "2024-01-02T09:30:00"
    }
  ]
}
```

---

## 创建会话

创建新的聊天会话。

- **URL**: `POST /session`
- **认证**: 需要

### 请求体

```json
{
  "sessionId": "string",
  "title": "string"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| sessionId | String | 是 | 会话唯一标识（UUID格式），最长64字符 |
| title | String | 否 | 会话标题，最长255字符 |

### 响应示例

**成功 (200)**:

```json
{
  "code": 200,
  "msg": "success",
  "data": null
}
```

**失败 (409)**:

```json
{
  "code": 409,
  "msg": "会话已存在",
  "data": null
}
```

---

## 更新会话标题

更新指定会话的标题。只能更新自己创建的会话。

- **URL**: `PUT /session/{sessionId}`
- **认证**: 需要

### 路径参数

| 参数 | 类型 | 说明 |
|------|------|------|
| sessionId | String | 会话唯一标识（UUID），最长64字符 |

### 请求体

```json
{
  "title": "string"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| title | String | 否 | 会话标题，最长255字符 |

### 响应示例

**成功 (200)**:

```json
{
  "code": 200,
  "msg": "success",
  "data": null
}
```

**失败 (404)**:

```json
{
  "code": 404,
  "msg": "会话不存在或无权限",
  "data": null
}
```

---

## 删除会话

删除指定的会话。只能删除自己创建的会话。

- **URL**: `DELETE /session/{sessionId}`
- **认证**: 需要

### 路径参数

| 参数 | 类型 | 说明 |
|------|------|------|
| sessionId | String | 会话唯一标识（UUID），最长64字符 |

### 响应示例

**成功 (200)**:

```json
{
  "code": 200,
  "msg": "success",
  "data": null
}
```

**失败 (404)**:

```json
{
  "code": 404,
  "msg": "会话不存在或无权限",
  "data": null
}
```

---

## 清除会话消息

清除指定会话的所有历史消息，保留会话本身。只能清除自己创建的会话。

- **URL**: `DELETE /session/{sessionId}/messages`
- **认证**: 需要

### 路径参数

| 参数 | 类型 | 说明 |
|------|------|------|
| sessionId | String | 会话唯一标识（UUID），最长64字符 |

### 响应示例

**成功 (200)**:

```json
{
  "code": 200,
  "msg": "success",
  "data": null
}
```

**失败 (404)**:

```json
{
  "code": 404,
  "msg": "会话不存在或无权限",
  "data": null
}
```