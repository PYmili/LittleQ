# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

LittleQ 是一个基于 uni-app (Vue 3) 的 AI 助手应用，目标平台为鸿蒙 (HarmonyOS) 和 Android。

## 平台适配优先级铁律

**适配优先级：鸿蒙 > Android > H5/Web**

1. **鸿蒙优先**：所有功能开发首先确保在鸿蒙平台正常工作
2. **条件编译原则**：
   - 使用 `#ifdef APP-PLUS` 包裹 App 端（鸿蒙+Android）特有代码
   - 使用 `#ifndef H5` 排除 H5 平台
   - H5 作为调试和预览平台，功能可以简化
3. **API 兼容性**：
   - 优先使用跨平台 API
   - 平台特有 API 必须使用条件编译包裹
   - 鸿蒙特有功能需要单独测试验证
4. **键盘交互**：
   - App 端必须正确处理键盘弹出遮挡问题
   - 使用 `adjust-position` 让系统自动调整
   - 监听 `onKeyboardHeightChange` 处理额外布局调整

## 开发命令

uni-app 项目主要通过 HBuilderX IDE 进行开发、编译和发布：

- **开发调试**: 使用 HBuilderX 运行到模拟器或真机
- **构建 Android**: HBuilderX → 发行 → 原生App-云打包
- **构建鸿蒙**: HBuilderX → 发行 → App-鸿蒙

如需使用 CLI 开发，需安装 `@dcloudio/uni-cli`：

```bash
# 安装依赖
pnpm install

# 运行到各平台（需要额外配置）
npx uni -p app  # App平台
npx uni -p h5   # H5平台
```

## 项目结构

```
LittleQ/
├── App.vue          # 应用入口组件（生命周期：onLaunch/onShow/onHide）
├── main.js         # 入口文件，创建 Vue 3 SSR 应用
├── manifest.json   # 应用配置（appid、版本、平台权限、SDK配置）
├── pages.json      # 页面路由配置
├── uni.scss        # 全局 SCSS 变量（颜色、字体、间距等）
├── pages/          # 页面目录
│   └── index/      # 首页
└── static/         # 静态资源
```

## 架构要点

### 平台条件编译

uni-app 使用条件编译适配不同平台：

```js
// #ifdef APP-PLUS
// 仅在 App 端执行的代码
// #endif

// #ifdef VUE3
// Vue 3 特定代码
// #endif
```

### 页面配置

`pages.json` 定义页面路由，第一项为启动页。每个页面可独立配置导航栏样式。

### 状态管理

项目已集成 Pinia，用于全局状态管理。

### 鸿蒙适配注意事项

- 鸿蒙平台使用方舟开发框架，部分原生 API 可能与 Android 不同
- 需在 `manifest.json` 的 `app-plus` 中配置鸿蒙特定设置
- 部分第三方插件可能不支持鸿蒙

### Android 权限配置

Android 权限已在 `manifest.json` → `app-plus.distribute.android.permissions` 中预配置常用权限。