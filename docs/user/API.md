# 用户模块 API

> 用户注册、登录、认证相关接口

---

## 接口列表

| 接口 | 方法 | 认证 | 说明 |
|------|------|------|------|
| [用户注册](#用户注册) | POST | ❌ | 注册新用户 |
| [用户登录](#用户登录) | POST | ❌ | 用户登录获取 token |
| [用户登出](#用户登出) | POST | ✅ | 退出登录 |
| [获取用户信息](#获取用户信息) | GET | ✅ | 获取当前用户信息 |
| [检查登录状态](#检查登录状态) | GET | ❌ | 检查是否已登录 |

---

## 用户注册

注册新用户，注册成功后自动登录并返回 token。

- **URL**: `POST /user/register`
- **认证**: 不需要

### 请求体

```json
{
  "username": "string",
  "password": "string"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | String | 是 | 用户名，2-50个字符 |
| password | String | 是 | 密码，6-100个字符 |

### 响应示例

**成功 (200)**:

```json
{
  "code": 200,
  "msg": "注册成功",
  "data": {
    "id": 1,
    "username": "test",
    "token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
  }
}
```

**失败 (400)**:

```json
{
  "code": 400,
  "msg": "用户名已存在",
  "data": null
}
```

---

## 用户登录

用户登录，验证成功后返回用户信息和 token。

- **URL**: `POST /user/login`
- **认证**: 不需要

### 请求体

```json
{
  "username": "string",
  "password": "string"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | String | 是 | 用户名 |
| password | String | 是 | 密码 |

### 响应示例

**成功 (200)**:

```json
{
  "code": 200,
  "msg": "登录成功",
  "data": {
    "id": 1,
    "username": "test",
    "token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
  }
}
```

**失败 (400)**:

```json
{
  "code": 400,
  "msg": "用户不存在",
  "data": null
}
```

```json
{
  "code": 400,
  "msg": "密码错误",
  "data": null
}
```

---

## 用户登出

退出当前登录状态，使 token 失效。

- **URL**: `POST /user/logout`
- **认证**: 需要

### 响应示例

```json
{
  "code": 200,
  "msg": "登出成功",
  "data": null
}
```

---

## 获取用户信息

获取当前登录用户的基本信息。

- **URL**: `GET /user/info`
- **认证**: 需要

### 响应示例

```json
{
  "code": 200,
  "msg": "success",
  "data": {
    "id": 1,
    "username": "test",
    "token": null
  }
}
```

---

## 检查登录状态

检查当前会话是否已登录。

- **URL**: `GET /user/isLogin`
- **认证**: 不需要

### 响应示例

```json
{
  "code": 200,
  "msg": "success",
  "data": true
}
```

```json
{
  "code": 200,
  "msg": "success",
  "data": false
}
```