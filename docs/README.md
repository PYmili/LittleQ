# LittleQ API 接口文档

> AI 助手后端服务 API 文档
>
> Version: 1.0.0
>
> Base URL: `http://localhost:8080`

---

## 模块索引

| 模块 | 文档 | 说明 |
|------|------|------|
| 用户模块 | [user/API.md](user/API.md) | 注册、登录、登出、用户信息 |
| 会话模块 | [session/API.md](session/API.md) | 会话 CRUD 操作 |
| AI 聊天模块 | [ai/API.md](ai/API.md) | AI 对话（SSE 流式响应） |

---

## 通用说明

### 响应格式

所有接口统一返回 JSON 格式：

```json
{
  "code": 200,
  "msg": "success",
  "data": { ... }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| code | Integer | 状态码，200 表示成功 |
| msg | String | 响应消息 |
| data | Object | 响应数据，可能为 null |

### 认证方式

使用 Sa-Token + JWT 认证。登录成功后返回 `token`，后续请求需在请求头中携带：

```
Authorization: Bearer <token>
```

或通过 Cookie 发送。

### 错误码说明

| 错误码 | 说明 |
|--------|------|
| 200 | 成功 |
| 400 | 请求参数错误 |
| 401 | 未登录 |
| 403 | 无权限 |
| 404 | 资源不存在 |
| 405 | 请求方法不支持 |
| 409 | 资源冲突 |
| 500 | 服务器内部错误 |

---

## 数据结构

### UserInfoDTO 用户信息

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Long | 用户ID |
| username | String | 用户名 |
| token | String | Sa-Token 令牌（登录/注册时返回） |

### SessionEntity 会话信息

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Long | 会话主键ID |
| sessionId | String | 会话唯一标识（UUID） |
| userId | Long | 所属用户ID |
| title | String | 会话标题 |
| messages | Array | 历史消息列表 |
| createdAt | DateTime | 创建时间 |
| updatedAt | DateTime | 最后活跃时间 |

### MessageItem 消息项

| 字段 | 类型 | 说明 |
|------|------|------|
| messageType | String | 消息类型：USER / ASSISTANT / SYSTEM |
| text | String | 消息内容 |
| metadata | Object | 元数据 |

---

## 更新日志

### v1.0.0 (2024-01-01)

- 初始版本
- 实现用户注册、登录、登出功能
- 实现会话 CRUD 功能
- 实现 AI 对话功能（SSE 流式响应）