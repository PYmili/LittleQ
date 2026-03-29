# LittleQ

基于 uni-app (Vue 3) 的 AI 助手应用，支持鸿蒙 (HarmonyOS) 和 Android 平台。

## 特性

- 🤖 AI 聊天对话
- 📝 Markdown 富文本渲染
- 🌊 SSE 流式响应
- 📱 鸿蒙 / Android 双平台支持

## 技术栈

- **框架**: uni-app + Vue 3 (Composition API)
- **状态管理**: Pinia
- **Markdown 解析**: kux-marked
- **目标平台**: HarmonyOS > Android > H5

## 项目结构

```
LittleQ/
├── pages/              # 页面目录
│   └── index/          # 聊天主页
├── api/                # API 请求模块
│   ├── chat.js         # 聊天 API (SSE 流式)
│   └── request.js      # 通用请求封装
├── utils/              # 工具函数
│   └── markdown.js     # Markdown 解析
├── config/             # 配置文件
│   └── api.config.json # API 地址配置
├── uni_modules/        # uni-app 插件
│   └── kux-marked/     # Markdown 解析插件
├── docs/               # 文档
├── App.vue             # 应用入口
├── main.js             # Vue 入口
├── pages.json          # 页面路由配置
└── manifest.json       # 应用配置
```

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

## 文档

- [SSE 解析与 Markdown 渲染](docs/SSE_MARKDOWN.md)

## License

MIT