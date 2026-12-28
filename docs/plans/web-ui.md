# 网页端（Web UI）开发计划

> 分支：`feat/web-ui`
> 基线：`main @ 8c42dda`
> 状态：已合并（PR [#3](https://github.com/PYmili/LittleQ/pull/3)，merge commit `c50f474`）
> 结果：[验收报告](../reports/web-ui.md)

## 1. 目标

为 LittleQ Python Agent 后端提供一个**轻量网页端**，用于查看效果与简单对话：浏览器打开即可连接本机 WebSocket，实时看到小Q 的状态、情感、流式回复、工具调用时间线与确认弹窗。不做复杂产品化设计，不引入前端构建链。

## 2. 范围

### 本次实现

- 后端静态资源托管：
  - `src/littleq/web/`：`index.html`、`styles.css`、`app.js`（原生 HTML/CSS/JS，无构建步骤）
  - `GET /` 重定向到 `/ui/`；`/ui/` 挂载 FastAPI `StaticFiles(html=True)`
  - `tests/test_web.py`：`/`、`/ui/`、静态资源可访问且不破坏既有接口；wheel 包含 web 文件
- 网页端功能（单页，桌面优先，兼顾窄屏）：
  - 连接栏：同源 WebSocket 自动推导地址，支持 URL `?token=` 或输入框填写 token（`sessionStorage` 记忆），连接/断开与状态徽标；支持 `?ws=` 覆盖地址便于调试
  - 状态与情感：展示 `state`（idle / listening / thinking / speaking / working）与 `emotion`（mood、energy、affinity），有文本标签，不仅靠颜色
  - 对话区：发送文本 `chat`、流式 `token` 渲染、用户/小Q 消息气泡、错误提示、正在思考/工作中状态、`cancel` 取消按钮
  - 工具时间线：`tool_call`（名称、参数、权限级别）与 `tool_result`（ok/失败、摘要、输出）
  - 确认弹窗：收到 `confirm_request` 时弹出（工具名、描述、参数 JSON），支持批准/拒绝并发送 `confirm_response`，键盘可操作（Esc 拒绝），有焦点样式
  - 响应式与可访问性：1440 桌面为主，768/390 窄屏不横向溢出；对比度、focus 可见、prefers-reduced-motion
  - 使用 `ui-ux-pro-max` + `design-taste-frontend` 技能确定视觉方向（app screen 规则：克制、平面色块、单一强调色、不用渐变/毛玻璃/发光堆砌），并用 chrome-devtools MCP 在真实截图上调试
- 文档：README 增加网页端访问说明、AGENTS 同步结构、`docs/reports/web-ui.md` 验收报告（含截图/审查记录）

### 不在本次范围

- 用户账号体系、历史会话持久化、多标签页同步
- 语音录制/播放、记忆管理界面、设置页
- 前端框架/打包构建（Vue/Vite 等）；不涉及 Electron 桌面端仓库
- 生产级鉴权（仅本机回环使用；token 仍由后端校验）

## 3. 核心设计

### 3.1 页面与交互

```
┌──────────────────────────────────────────────────────────┐
│ 小Q  [数字生命 · 活在电脑里]         ● 已连接   [连接/token] │
├──────────────────────────────────────────────────────────┤
│ 状态: 思考中   情绪: 平静 · energy ▓▓▓░ · affinity ▓▓░░  │  [取消]
├──────────────────────────────────┬───────────────────────┤
│ 对话区（流式消息 / 错误提示）      │ 活动（工具调用/结果）   │
│                                  │                       │
├──────────────────────────────────┴───────────────────────┤
│ [ 输入消息…                                   ] [发送]    │
└──────────────────────────────────────────────────────────┘
```

- 单页两栏（桌面）：左侧对话，右侧活动/状态；窄屏上下堆叠。
- `confirm_request` 使用 `<dialog>` 或等效模态，显示工具、描述、参数；批准发送 `approved: true`，拒绝发送 `false`。
- 协议事件全部按 `docs/protocol.md` 处理：`ready` / `pong` / `state` / `emotion` / `asr_*` / `token` / `tool_call` / `tool_result` / `confirm_request` / `done` / `error`。

### 3.2 静态资源托管

- `src/littleq/server/app.py`：`WEB_DIR = Path(__file__).resolve().parent.parent / "web"`；`app.mount("/ui", StaticFiles(directory=WEB_DIR, html=True), name="ui")`；`GET /` 返回 `RedirectResponse("/ui/")`。
- 静态资源不包含任何 token 或敏感配置；WS 鉴权仍由 `/ws?token=` 完成。
- 资源随 wheel 分发（`src/littleq/web/*`），验证打包内容。

### 3.3 分工与技能

| 角色 | 任务 | 交付物 |
| --- | --- | --- |
| 主代理 | 规划、后端静态托管与测试、文档、集成验证、git/PR/合并 | `app.py`、`tests/test_web.py`、计划/报告 |
| 子代理（后端集成） | FastAPI StaticFiles/路由实现与测试、wheel 校验（可选并行） | 后端改动与测试结果 |
| 子代理（UI 实现） | 调用 `ui-ux-pro-max`、`design-taste-frontend` 设计并实现 `src/littleq/web/**`；用 chrome-devtools MCP 截图调试与交互验证 | 网页文件、截图、调试记录 |
| 子代理（独立审查） | 只读审查 diff：静态托管安全、WebSocket 状态机、可访问性、规范 | 审查报告与复核 |

- 技术文档核对：Context7 查 FastAPI `StaticFiles`/`FileResponse`/`RedirectResponse` 用法；Tavily 查轻量原生 WebSocket 页面实践/无障碍要点（非必要不引入依赖）。
- 子代理通过 ToolSearch 加载 chrome-devtools MCP 工具；预览服务使用独立端口（18773，避免触碰用户在 8765 的运行中服务）。

## 4. 测试 / 审查 / 验收

- 单元/集成（pytest）：`GET /` 重定向；`GET /ui/` 200 且为 HTML；`styles.css`/`app.js` 200 且类型正确；`/health`、`/ws` 既有测试不回归
- 打包：wheel 包含 `littleq/web/{index.html,styles.css,app.js}`
- 浏览器验证（chrome-devtools MCP）：桌面 1440 + 窄屏（390/768 或 resize 实际值）；连接占位 Agent 并发送消息看到流式 token/state/emotion；验证连接失败提示、token 缺失/错误、重连；用临时假 WS 服务验证 tool_call/tool_result 时间线与 confirm_request 弹窗批准/拒绝；检查 console 无错误
- 设计质量：按 `ui-ux-pro-max` Quick Reference 与 `design-taste-frontend` app-screen 规则检查对比度、focus、reduced-motion、无 emoji 图标（SVG 图标）
- 独立审查：1 个未参与实现的子代理审查 `main..HEAD`，修复后同一代理复核
- 回归基线：当前 74 passed；改后全部通过
- 压测：不适用（静态页面，无吞吐路径；复用既有 20 并发 WS 冒烟结论）

## 5. 验收标准

- [x] `GET /` → `/ui/`，`/ui/` 可加载网页，`/health` 与 `/ws` 行为不变
- [x] 网页可连接本机 WebSocket（token 输入/URL 参数），展示连接状态与错误
- [x] 可发送消息并流式显示 token、state、emotion，可取消进行中的轮次
- [x] 可展示 tool_call/tool_result 时间线，confirm_request 弹窗可批准/拒绝并回发 confirm_response
- [x] 使用两项 UI 技能并沉淀设计方向；chrome-devtools 实际截图与交互验证通过、console 无错误
- [x] 1440 / 768 / 390 无横向溢出，焦点与对比度达标，reduced-motion 生效
- [x] `ruff check`、`ruff format --check`、`pytest -q` 全部通过；wheel 包含 web 文件
- [x] 独立审查无遗留 blocker/major；文档与验收报告更新
- [x] 提交推送并合并 PR（按用户授权直接合并）

## 6. 风险与回滚

| 风险 | 处理 |
| --- | --- |
| 占用用户在 8765 端口的服务 | 预览只用 18773 等独立端口，结束后按 PID 清理，不触碰 8765 |
| `uv run` 无法替换被占用的 `littleq.exe` | 使用 `.venv/Scripts/python.exe` 直接运行测试/服务 |
| WebSocket 状态机遗漏协议事件 | UI 逐事件处理；独立审查 + 假 WS 服务覆盖 tool/confirm 路径 |
| 样式过度设计或模板化 | 遵守技能规则：简洁单页、平面色块、单一强调色、无渐变/毛玻璃堆砌；只做两轮以内视觉修正 |
| 静态资源安全 | 只托管 web 目录静态文件；不注入 token、不暴露其他路径；token 仍由 WS 鉴权 |
| 回滚 | 独立 web 目录 + 少量路由与测试，revert 对应提交即可恢复 |
