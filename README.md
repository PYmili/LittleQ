# LittleQ

基于 uni-app (Vue 3) 的 AI 助手应用，支持鸿蒙 (HarmonyOS) 和 Android 平台。

## 特性

- 🤖 AI 聊天对话（SSE 流式响应）
- 📝 Markdown 富文本渲染
- 💬 多会话管理（创建、切换、删除）
- 📱 鸿蒙 / Android 双平台支持
- 💾 本地会话持久化

## 技术栈

- **框架**: uni-app + Vue 3 (Composition API)
- **状态管理**: Pinia
- **Markdown 解析**: 自定义解析器 + 内联样式
- **目标平台**: HarmonyOS > Android > H5

## 项目结构

```
LittleQ/
├── pages/              # 页面目录
│   └── index/          # 聊天主页
├── components/         # 组件目录
│   └── sidebar.vue     # 会话列表侧边栏
├── stores/             # Pinia 状态管理
│   └── chat.js         # 会话与消息管理
├── api/                # API 请求模块
│   ├── chat.js         # 聊天 API (SSE 流式)
│   └── request.js      # 通用请求封装
├── utils/              # 工具函数
│   └── markdown.js     # Markdown 解析
├── config/             # 配置文件
│   └── api.config.json # API 地址配置
├── docs/               # 文档
├── App.vue             # 应用入口
├── main.js             # Vue 入口
├── pages.json          # 页面路由配置
└── manifest.json       # 应用配置
```

## TODO

- [ ] 与后端 session 会话对接
- [ ] 与后端聊天接口连通
- [ ] 编写前端用户界面
- [ ] 与后端用户接口对接

## 开发

### 环境要求

- HBuilderX (推荐最新版)
- Node.js 18+

### 运行

1. 使用 HBuilderX 打开项目
2. 运行到模拟器或真机

```bash
# 或使用 CLI
pnpm install
npx uni -p app
```

### 配置

修改 `config/api.config.json` 设置后端 API 地址：

```json
{
  "baseUrl": "http://your-server:8080",
  "chatEndpoint": "/ai/chat"
}
```

## API 接口

### 聊天接口

**POST** `/ai/chat`

请求参数：
```json
{
  "message": "用户消息",
  "session": "会话ID",
  "userId": "用户ID"
}
```

响应：SSE 流式响应，格式为 `data: 内容`

## 文档

- [SSE 解析与 Markdown 渲染](docs/SSE_MARKDOWN.md)

## License

MIT