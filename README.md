# LittleQ

> 基于 Spring Boot 3 + Spring AI 的智能助手后端服务

[![Java](https://img.shields.io/badge/Java-21-orange)](https://www.oracle.com/java/)
[![Spring Boot](https://img.shields.io/badge/Spring%20Boot-3.5.12-green)](https://spring.io/projects/spring-boot)
[![Spring AI](https://img.shields.io/badge/Spring%20AI-1.1.3-blue)](https://spring.io/projects/spring-ai)
[![License](https://img.shields.io/badge/License-MIT-gray)](LICENSE)

## 简介

LittleQ（小Q）是一个 AI 智能助手后端服务，支持流式对话、多会话管理、用户认证等功能。采用 SSE（Server-Sent Events）技术实现实时对话响应，适配移动端和桌面端应用。

## 技术栈

| 技术 | 版本 | 说明 |
|------|------|------|
| Java | 21 | LTS 版本 |
| Spring Boot | 3.5.12 | 应用框架 |
| Spring AI | 1.1.3 | AI 集成框架 |
| MyBatis Plus | 3.5.15 | ORM 框架 |
| Sa-Token | 1.44.0 | 认证授权框架 |
| OkHttp | 4.12.0 | HTTP 客户端 |
| MySQL | 8.x | 数据库 |
| Lombok | 1.18.44 | 代码简化 |

## 功能特性

- **用户模块**：注册、登录、登出，JWT Token 认证
- **会话模块**：会话 CRUD、消息历史管理、清除消息
- **AI 聊天模块**：SSE 流式响应、多轮对话上下文保持、工具调用
- **AI 工具**：文件操作、命令执行、HTTP 请求
- **安全配置**：CORS 跨域、环境变量隔离、敏感文件忽略

## 项目结构

```
LittleQ/
├── docs/                          # API 文档
│   ├── README.md                  # API 总览
│   ├── user/API.md                # 用户模块 API
│   ├── session/API.md             # 会话模块 API
│   └── ai/API.md                  # AI 聊天模块 API
├── sql/                           # 数据库脚本
│   ├── users.sql                  # 用户表
│   └── sessions.sql               # 会话表
├── src/main/java/io/github/pymili/littleq/
│   ├── ai/                         # AI 工具模块
│   │   ├── ToolRegister.java       # 工具注册中心
│   │   └── tool/                   # 工具实现
│   │       ├── FileTool.java       # 文件操作工具
│   │       ├── CommandTool.java    # 命令执行工具
│   │       └── HttpTool.java       # HTTP 请求工具
│   ├── config/                    # 配置类
│   │   ├── ai/                    # AI 配置
│   │   ├── CorsConfig.java        # 跨域配置
│   │   └── security/              # 安全配置
│   ├── controller/                # REST 控制器
│   ├── service/                   # 业务服务层
│   ├── mapper/                    # MyBatis Mapper
│   ├── entity/                    # 实体类
│   ├── dto/                       # 数据传输对象
│   └── common/                    # 公共类
├── src/main/resources/
│   ├── application.yaml           # 主配置
│   ├── application-local.yaml     # 本地配置（需创建）
│   └── prompts/system.md          # AI 系统提示词
├── .env.example                   # 环境变量示例
├── AGENTS.md                      # AI 开发指南
└── pom.xml                        # Maven 配置
```

## 快速开始

### 环境要求

- JDK 21+
- Maven 3.8+
- MySQL 8.0+
- 支持 OpenAI API 的 AI 服务（如 OpenAI、通义千问、DeepSeek 等）

### 安装步骤

1. **克隆项目**

   ```bash
   git clone https://github.com/PYmili/LittleQ.git
   cd LittleQ
   ```

2. **创建数据库**

   ```sql
   CREATE DATABASE little_q;
   ```

   执行 `sql/` 目录下的 SQL 脚本创建表结构。

3. **配置环境变量**

   ```bash
   cp .env.example .env
   ```

   编辑 `.env` 文件，填入真实配置：

   ```properties
   # -- AI --
   AI_API_KEY=your-api-key
   AI_BASE_URL=https://api.openai.com/
   AI_MODEL=gpt-4

   # -- DataBase --
   DB_USER=root
   DB_PASSWORD=your-password
   DB_URL=jdbc:mysql://localhost:3306/little_q

   # -- jwt --
   JWT_SECRET_KEY=your-secret-key
   ```

4. **创建本地配置**

   创建 `src/main/resources/application-local.yaml`：

   ```yaml
   server:
     port: ${SERVER_PORT}

   spring:
     ai:
       openai:
         api-key: ${AI_API_KEY}
         base-url: ${AI_BASE_URL}
         chat:
           options:
             model: ${AI_MODEL}
     datasource:
       username: ${DB_USER}
       password: ${DB_PASSWORD}
       url: ${DB_URL}
       driver-class-name: ${DB_DRIVER}

   sa-token:
     token-name: ${SA_TOKEN_NAME}
     timeout: ${SA_TOKEN_TIMEOUT}
     is-share: ${SA_IS_SHARE}
     token-style: ${SA_TOKEN_STYLE}
     token-prefix: ${SA_TOKEN_PREFIX}
     jwt-secret-key: ${JWT_SECRET_KEY}
     is-read-cookie: false
     is-read-header: true
   ```

5. **运行项目**

   ```bash
   # Windows
   mvnw.cmd spring-boot:run

   # Linux/Mac
   ./mvnw spring-boot:run
   ```

   服务启动后访问 `http://localhost:8080`

## API 文档

详细 API 文档请参阅 [docs/README.md](docs/README.md)

### 接口概览

| 模块 | 基础路径 | 说明 |
|------|----------|------|
| 用户 | `/user` | 注册、登录、登出 |
| 会话 | `/session` | 会话管理、消息历史 |
| AI 聊天 | `/ai/chat` | SSE 流式对话 |

### 认证方式

登录成功后获取 Token，后续请求需携带：

```
Authorization: Bearer <token>
```

## 开发指南

详细的开发规范请参阅 [AGENTS.md](AGENTS.md)，包括：

- 代码风格与命名约定
- 项目分层架构
- Spring AI 使用模式
- 测试规范
- 日志规范

## 构建

```bash
# 编译
./mvnw clean compile

# 打包（跳过测试）
./mvnw clean package -DskipTests

# 运行测试
./mvnw test
```

## 配置说明

| 配置项 | 说明 | 必填 |
|--------|------|------|
| `AI_API_KEY` | AI 服务 API Key | 是 |
| `AI_BASE_URL` | AI 服务地址 | 是 |
| `AI_MODEL` | 模型名称 | 是 |
| `DB_USER` | 数据库用户名 | 是 |
| `DB_PASSWORD` | 数据库密码 | 是 |
| `DB_URL` | 数据库连接 URL | 是 |
| `JWT_SECRET_KEY` | JWT 签名密钥 | 是 |
| `SA_TOKEN_TIMEOUT` | Token 有效期（秒） | 否，默认 86400 |

## 许可证

[MIT License](LICENSE)

## 作者

PYmili - [GitHub](https://github.com/PYmili)