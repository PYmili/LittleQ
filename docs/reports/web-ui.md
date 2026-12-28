# 网页端（Web UI）验收报告

- 日期：2026-12-28
- 分支：`feat/web-ui`（基线 `main @ 8c42dda`；计划 `f95c46a`、后端托管 `d873247`、文档 `6bc2232`、UI 实现 `1abaafc`、审查修复 `548cc49`）
- 环境：Windows 11；Python 3.12.16；Chrome（chrome-devtools MCP）；预览端口 18773（真实占位后端）与 18774（临时假 WS）
- 设计规格：[开发计划](../plans/web-ui.md) · [协议 v1](../protocol.md)

## 功能验收

| 项目 | 结果 | 证据 |
| --- | --- | --- |
| `GET /` 跳转 `/ui/` | 通过 | `tests/test_web.py`（307 + Location），真实浏览器访问 |
| 静态资源托管 | 通过 | FastAPI `StaticFiles(html=True)` 挂载在 `/ui`；HTML/CSS/JS 200 与正确 Content-Type；缺失文件与路径穿越非 200 |
| 网页端访问与连接 | 通过 | 浏览器打开 `/ui/?token=dev-token` 自动连接；无 token 时显示连接设置且禁用发送；错误 token 提示 4401；手动断开/重连、服务端断开 1006 提示与重连 |
| 状态与情感展示 | 通过 | `state`（5 态中文标签 + 线性图标 + 说明）、`emotion`（mood + 精力/亲密数值条）随事件更新；初始空闲/平静 |
| 流式对话与取消 | 通过 | 真实占位后端发送「你好」完整渲染；假 WS 采样到 `好的，` → `好的，已把演示任务` → 完成增量；进行中取消发送 `cancel` 并收到 `state(idle)+error(cancelled)`，挂起弹窗关闭 |
| 工具时间线 | 通过 | `tool_call`（名称、权限 `safe/confirm/dangerous` 中文标签、参数 JSON）与 `tool_result` 按 `call_id` 关联更新；ok/fail 样式；缺失结果/长输出尾部展示正常 |
| 确认弹窗 | 通过 | 原生 `<dialog>` modal：显示工具/描述/参数；批准与拒绝两条路径均回发 `confirm_response` 并正确更新时间线；Esc 触发拒绝；焦点归还；弹窗内「取消本轮」可中止整轮；多个请求排队、`done`/取消/断线时全部标记 `ended` 终态并自动关闭 |
| 404/未连接/错误处理 | 通过 | 无 token、空 token、错误 token、断线、`error`（含 cancelled 中性样式）、未知事件忽略均验证 |
| 响应式 | 通过 | 1440×900、1024（实际 1026）、768（实际 770）、390×844（emulate 移动视口）均无横向溢出；长无空格字符串/URL 换行正常 |
| 可访问性 | 通过 | 对比度计算结果全部 ≥4.5:1；Tab 顺序与 `:focus-visible` 可见；弹窗焦点陷阱与归还；`role="log"` + `aria-live` 流式期间 off 完成恢复 polite；`#sr-announcer` 完整播报；`prefers-reduced-motion` 关闭动画；触控目标 44px（390 实测） |
| 视觉设计（两项 UI 技能） | 通过 | `design-taste-frontend` app-screen 流程 `draw.mjs --app` 选中 `data-terminal`（seed 525586089）：深墨底 + 暖白正文 + 单一琥珀强调色 + 生命体征条；无渐变/毛玻璃/发光/emoji/外部字体/CDN；`ui-ux-pro-max` 无障碍/对比度检查项已应用 |
| 测试 | 通过 | `.venv/Scripts/python.exe -m pytest -q` → **85 passed**（含 `tests/test_web.py` 11 项）；`ruff check`、`ruff format --check` 通过 |
| wheel 打包 | 通过 | `uv build --wheel` 含 `littleq/web/{index.html,styles.css,app.js}` |
| 文档 | 通过 | README 增加网页端访问说明与结构；AGENTS 结构同步；[docs/prompts.md](../prompts.md) 等未受影响 |

## UI 验收（chrome-devtools MCP）

| 视口 | 场景 | 结果 | 截图 |
| --- | --- | --- | --- |
| 1440×900 | 真实后端空状态 / 连接成功 | 通过 | `docs/reports/assets/web-ui-desktop.png` |
| 1440×900 | 真实后端发送「你好」流式完成 | 通过 | `docs/reports/assets/web-ui-desktop-chat.png` |
| 1440×900 | 假 WS 确认弹窗（焦点在“拒绝”，显示工具/描述/参数） | 通过 | `docs/reports/assets/web-ui-confirm-dialog.png` |
| 390×844（emulate 移动视口） | 窄屏单栏布局、无横向溢出、44px 触控 | 通过 | `docs/reports/assets/web-ui-390.png` |
| 1024×732（实际 1026×732） | 两栏 642+320，无溢出 | 通过 | 仅 MCP 验证（未入库） |
| 768×732（实际 770×732） | 单栏堆叠，无溢出 | 通过 | 仅 MCP 验证（未入库） |

- Console：最终真实后端、假 WS、无 token 场景均 **0 条 console 消息**；网络仅同源 3 个请求（HTML/CSS/JS），无外部请求。
- 假 WS 覆盖场景：批准链路、拒绝路径、Esc 拒绝、取消按钮、弹窗未关闭时收到 `done`、双确认排队、长输出尾部、长内容换行。
- 审查修复后复测（chrome-devtools MCP，主代理执行）：
  - 真实后端 `?token=dev-token&x=1`：token 从地址栏移除且 `x=1` 保留、`sessionStorage` 保存 token、自动连接成功、发送「你好，小Q」完整流式渲染、console 0 消息
  - 假 WS 场景：`pending` 工具调用中点击取消 → 活动项 `pending` 变为 `ended` +「本轮已取消，未完成」；确认弹窗内出现「取消本轮」，「取消本轮」后弹窗关闭、活动项「本轮已取消，未确认」、焦点回输入框；`queue` 双确认在 `done` 后全部 `ended` +「本轮已结束，未确认」；批准链路正常 `ok` 并输出结果；连接中按钮显示「取消连接」且点击后回到未连接；确认弹窗截图已更新（含「取消本轮」按钮）
- 设计检查脚本：`lint.mjs --app` 0 FAIL / 6 WARN（等宽字体仅用于代码/ID、dialog 投影、时间格式、注释 em dash 等合理项）；`inspect.mjs --app` 1 FAIL（`font-not-dealt`：用户要求无外部字体/CDN，保留系统中文字体栈，有意接受）/ 3 WARN（暖白正文、工作台空状态、12px 元信息标签，为有意取舍）。
- 已知未验证：未用真实屏幕阅读器（NVDA/VoiceOver）人工测试；真实占位后端响应过快，流式/思考/取消中间态由延迟假 WS 验证；未测旧浏览器。

## 独立审查

- 审查代理：1 个独立子代理（未参与实现），只读审查 `main..HEAD`。
- 初次发现：blocker 0 / major 1 / minor 7 / nit 5。
- 处理（提交 `548cc49`）：
  - major 1 轮次终止（取消/断线/error/done）后挂起活动项与排队确认项永久停留 pending → `finishTurn` / `closeConfirmForTermination` 统一将未完成项标记为 `ended` 终态（图标 + 文案随取消/出错/断线/正常结束区分），并清理排队项
  - minor：弹窗增加「取消本轮」按钮；连接中按钮可取消连接 + 10s 连接超时；读取 URL token 后用 `history.replaceState` 移除并加 `Referrer-Policy: no-referrer` / `X-Content-Type-Options: nosniff`；`--control` 提亮至 `#6c6c75`（对比度 3.3–3.59:1）；取消完成后焦点归还输入框；工具结果通过 announcer 播报且 `aria-relevant="additions text"`；活动条目按 `turn + call_id` 作用域；空字符串 `call_id` 确认兼容
  - nit：加强 `tests/test_web.py`（路径穿越断言 404 + `%5c`/`.env`、`/ui` 无斜杠重定向、安全头、缓存验证器）；未重构的规模建议记为非阻断（无死代码）
- 同一审查代理复核（`548cc49` 后）：**无剩余 blocker / major**，确认 major 1 与多数 minor 修复到位；指出输入框/图标按钮边框仍为低对比硬编码色与非会话级 `error` 会误清弹窗两处细节，已追加修复（3 处边框统一为 `var(--control)` 达到 ≥3:1；非会话级 `error` 不再触碰弹窗/队列/pending）。
- 复核留存的非阻断 caveat：空字符串 `call_id` 时时间线联动不完整（协议模型允许但属异常输入）；弹窗「取消中…」等待服务端终止事件期间按钮全部禁用、焦点暂落 dialog（短暂窗口）；`inspect.mjs` 的 `font-not-dealt` 为有意保留。

## 测试与压测

- `.venv/Scripts/python.exe -m ruff check .` → All checks passed
- `.venv/Scripts/python.exe -m ruff format --check .` → 55 files already formatted
- `.venv/Scripts/python.exe -m pytest -q` → **85 passed**（4.02s）
- 既有基线：74 passed；新增 `tests/test_web.py` 11 项
- 压测：不适用（静态页面无吞吐路径；沿用 20 并发 WS 冒烟结论）

## 合并与门禁

- PR：[PYmili/LittleQ#3](https://github.com/PYmili/LittleQ/pull/3)（`feat/web-ui` → `main`）已合并
- 平台门禁：仓库未配置 CI；无平台 review/test 门禁
- merge commit：`c50f474`；合并后本地与远程功能分支已删除
- 计划/报告状态：已合并

## 未验证 / 限制

- 未使用真实模型在线验证（placeholder 后端覆盖连接与基础对话；manager 确认流由临时假 WS 服务验证）
- 未做真实屏幕阅读器人工测试；现代浏览器（原生 `<dialog>`、`100dvh`）
- `inspect.mjs` 的 `font-not-dealt` 因不加载外部字体而有意保留
- 页面仅本机回环使用，已加 `Referrer-Policy: no-referrer` 与 `X-Content-Type-Options: nosniff`；尚未配置 CSP（后续可评估；token 仍由 WebSocket 校验，静态资源不含敏感信息）

## 验收环境与清理

- 启动服务：18773 真实占位后端、18774 临时假 WS；均由 UI 子代理启动并按 PID 终止，`netstat` 确认端口释放
- 未触碰用户自行启动的 8765 端口进程
- 临时 `.taste-skill/`、`$TEMP` 脚本/日志/数据已删除；仓库仅保留四张最终截图 `docs/reports/assets/web-ui-*.png`
- 桌面端 `LittleQ-Desktop` 未修改
