# 网页端排版重设计 验收报告

- 日期：2026-12-28
- 分支：`feat/web-layout-redesign`（基线 `main @ 6ffe272`，提交 `8fa346f`、`b60d804`、`6972f89`、`ba39066`；状态：已合并，PR [#6](https://github.com/PYmili/LittleQ/pull/6)，merge commit `e0df023`）
- 设计规格：[开发计划](../plans/web-layout-redesign.md)

## 设计方向与取舍

- **风格**：`design-taste-frontend` app-screens 抽签得到 `true-black-flat`（seed `1550253125`），`--keep palette,type` 保留小Q 暖黑/琥珀品牌与中文字体栈；无重绘。
- **核心动作**：共享深色底，用明度台阶区分表面而非边框/阴影；强调色只用于品牌标记、状态与数据（精力/亲密条、接力状态等）；主操作使用反色（白底深字）按钮。
- **屏幕问题**：小Q 现在是什么状态、由谁在处理、我可以立刻说什么。
- **签名元素**：对话标题栏的 `接力中 · Developer` 实时提示，来自 Agent 事件状态机，切到手机对话视图也能看到当前由谁在处理。
- **ui-ux-pro-max 冲突取舍**：其推荐 glassmorphism/绿色体系与 app-screens 的「无玻璃/渐变/发光、克制用色」冲突，不采用其视觉风格；采用其无障碍与交互规则（4.5:1 对比、focus-visible、44px 触控目标、可见标签、`prefers-reduced-motion`、375/768/1440 响应式、aria-live/status）。
- **布局**：
  - 桌面（≥1280px）：`224px | minmax(0,1fr) | 320px`，间距 20px，内容最大宽 1440px；三栏各自内部滚动，对话输入区固定在对话底部。
  - 平板（768–1279px）：`208px | minmax(0,1fr)`；执行轨迹变右侧抽屉（标题栏「轨迹」按钮开合，支持关闭按钮、遮罩、Esc）。
  - 手机（<768px）：单列 + 顶部视图标签（对话/团队/轨迹），默认对话；所有主要按钮/示例提问 ≥44px。
- **对比度实测**：正文/表面 16.4:1、muted 10.4:1、faint/surface 6.9:1、faint/surface-2 6.5:1、accent/surface 9.9:1、状态徽章 8.4–9.6:1、skip-link 17.4:1。

## 改动内容（仅 `src/littleq/web/**` 与文档/截图）

- `index.html`
  - 顶栏整合品牌、当前状态（状态图标+文字）、连接状态/连接/连接设置；`#conn-settings` 改为顶栏下拉面板；新增手机视图标签与 `#relay-status`、`#activity-toggle`、`#activity-close`、`#drawer-backdrop`。
  - Agent 团队由卡片网格改为 6 行列表；情绪/精力/亲密收进侧栏底部「小Q 此刻」。
  - 对话空态增加 3 条示例提问（真实按钮，点击填入输入框并聚焦）。
  - 执行轨迹标题改为「执行轨迹」；所有既有元素 ID 保留（token/settings/chat/confirm/activity/agent/vitals 等）。
- `styles.css`
  - 以 true-black-flat 令牌重写：暖黑底 `#0d0c0b`、表面 `#151412/#1b1917/#24211d`，中性近白文字，琥珀强调仅用于品牌/状态/数据；面板无边框无静止阴影，仅浮层（下拉/对话框/抽屉）允许阴影。
  - 三栏/平板抽屉/手机视图的响应式布局；触控目标与 focus-visible；`prefers-reduced-motion` 关闭动画与平滑滚动。
  - 活动参数/输出放入可滚动代码块；确认弹窗统一新视觉，手机单列元信息、可滚动。
- `app.js`
  - 保留全部协议处理；新增手机视图切换、平板抽屉开关/Esc/遮罩/窗口尺寸收尾、连接设置点击外部与 Esc 关闭、`#relay-status` 接力提示、示例提问填充。
  - 活动条目改为「摘要 + `<details>` 参数/输出」，通过 `updateActivityDetails` 控制显示；移除非代码元素的等宽字体类。
  - 弹窗关闭焦点回退在输入框不可见时改为回到「对话」标签；全部文案继续使用 `textContent`（无 innerHTML 注入）。

## 浏览器验收（chrome-devtools MCP）

- 使用隔离的 `chrome-devtools-mcp`（headless + isolated 临时 profile）通过 MCP 驱动临时预览服务（端口 18765，演示 Agent 走真实事件形状；结束后停止服务并清理临时目录，端口已确认释放）。
- 自动化断言全部通过（ALL PASS）：
  - **桌面 1440×900**：三栏宽 224 / 808 / 320，对话日志 808×640；已连接；无横向溢出；示例提问可填充并启用发送；真实事件流中 `confirm_request` 弹窗显示工具 `write_file`、归属 Developer、权限 confirm、`接力中 · Developer`；批准后 5 条活动均有可展开 details，Agent 状态为 manager idle、emotion/safety/plan/developer done；console 0 消息。
  - **平板 768×1024**：网格 208px + 512px；`轨迹` 按钮可见；打开抽屉后 `is-open`、遮罩、`aria-expanded=true`；关闭后复位；无横向溢出。
  - **手机 390×844**：三视图标签生效（对话/团队/轨迹显隐正确），全部可见按钮高度 ≥44px，无横向溢出；确认弹窗宽 352、批准按钮在视口内；console 0 消息。
  - **矮视口 393×420（mobile + prefers-reduced-motion: reduce）**：无横向溢出，输入区底边 408 ≤ 420；确认弹窗 top 12 / bottom 408，`scrollHeight 547 > clientHeight 396` 可滚动且批准按钮可见；reduced motion 生效。
  - **连接设置弹层**：打开/关闭不改变对话列宽（808px 不变）；点击外部与 Esc 关闭，Esc 后焦点回到 `settings-toggle`。
- 截图证据：
  - `docs/reports/assets/web-layout-desktop.png`（1440 初始三栏与空态示例）
  - `docs/reports/assets/web-layout-confirm-dialog.png`（嵌套确认弹窗 + 接力状态 + 轨迹）
  - `docs/reports/assets/web-layout-desktop-chat.png`（完成后对话、Agent 状态与展开的轨迹详情）
  - `docs/reports/assets/web-layout-tablet-drawer.png`（768 平板轨迹抽屉）
  - `docs/reports/assets/web-layout-mobile.png`（390 手机对话视图）

## 技能检查结果

- `node --check src/littleq/web/app.js` → 通过
- `design-taste-frontend` `lint.mjs --app` → **0 FAIL, 9 WARN**：monospace（真实代码块字体令牌）、阴影（4 处均为允许的浮层：设置菜单/对话框/抽屉）、时间补零（真实时钟）、activity-section-label 误判为 eyebrow、文案 em dash 既有；均可辩护。
- `design-taste-frontend` `inspect.mjs --app` → **0 FAIL, 1 WARN**：`panel-void` 320px 为对话空画布（尚未产生消息时的留白，非拉伸卡片空洞）；1440/768/390 均无溢出，hero/字号/颜色/面板测量通过。
- 审查修复后复跑 `lint.mjs --app` / `inspect.mjs --app` 保持 0 FAIL（1 WARN 同上）。
- 对比度脚本校验全部关键文本/状态组合 ≥ 4.5:1。
- 既有测试：`node --check` 通过；`.venv/Scripts/python.exe -m pytest -q` → **211 passed**；`ruff check/format --check` 通过。

## 独立审查

- 审查代理：1 个未参与实现的独立子代理，只读审查 `6ffe272..b60d804`；初判「需修复后合并」，无 blocker、2 个 major（无障碍/触控）与若干 minor。
- 已处理（修复提交见后续提交记录）：
  1. [major] 手机端连接设置按钮无无障碍名称且宽度仅 36px → 添加 `aria-label="连接设置"`，手机端 `.btn-icon-compact` 固定 44×44px。
  2. [major] 新交互控件触控目标 <44px → 活动 `<details> summary` 全局 44px；平板 `轨迹` 按钮与关闭按钮 44px；`≤767px` 确认弹窗按钮 44px；手机端所有按钮/示例提问均 ≥44px（chrome-devtools 复测 44/44/44 与 summary 44px）。
  3. [minor] 无 tool_call 的 tool_result 导致「参数」标签悬空 → `argsLabel` 随 args 一起隐藏（`updateActivityDetails`）。
  4. [minor] 平板抽屉焦点约束 → 打开时背景 `.topbar / #agent-team / .chat-panel` 设置 `inert`，面板临时 `role=dialog aria-modal=true`，下一帧聚焦关闭按钮；关闭（含遮罩/Esc）统一恢复焦点到 `轨迹` 按钮并移除 inert；修正 `visibility` 过渡使打开时可聚焦。
  5. [minor] 手机视图切换丢失对话滚动位置 → 切走前保存 `scrollTop` 与贴底状态，切回恢复或滚到底部（chrome-devtools 实测 500 → 切团队 → 切回仍为 500）。
  6. [minor] 视图切换语义与 skip-link → 视图按钮补 `aria-controls`，`chat-panel` 补 id；skip-link 先切回对话视图并聚焦 `#chat-log`（实测生效）。
  7. [minor] 计划/验收报告收尾 → 本报告入库并更新计划状态与勾选项。
- 复核说明：全部修复均在 `src/littleq/web/**`；全量 211 passed、`node --check` 通过、chrome-devtools MCP 定向复测 `FOCUS RECHECK PASS`；设计检查 0 FAIL（1 WARN 同上）。
- 最终复核结论：**可合并**（无剩余 blocker / major，未发现修复引入的新问题）。
- 非阻断 caveat（保留记录，不阻止合并）：平板（768–1279）在粗指针触控设备上的通用按钮仍为 36px（本次按手机 <768 保证 44px）；抽屉打开时 `inert` 覆盖 `.topbar / #agent-team / .chat-panel`，未覆盖 skip-link 与断线时弹出的连接设置组合路径；活动详情 summary 的 44px 触控高度在桌面也生效，略微降低轨迹纵向密度；浏览器验收使用演示 Agent 事件流，未做真实 LLM/读屏器人工走查。

## 未验证 / 限制

- 浏览器交互验收使用临时演示 Agent 输出协议事件；真实 LLM 长对话/流式类型/多 Agent 渲染由现有后端测试与手动演示覆盖，未连接真实模型做在线联调
- 未做真实屏幕阅读器（NVDA/VoiceOver）人工走查；仅按语义/aria/focus 代码检查与键盘脚本验证
- 极旧浏览器不支持 `100dvh` / `<dialog>` / `text-wrap` 时可能退化为不同表现
- 公共 Chrome Profile 被其他会话占用，本次改用隔离 `chrome-devtools-mcp` 实例执行测试；未终止任何其他进程

## 验收环境与清理

- 临时预览服务端口 18765 已停止并确认无 LISTENING；临时脚本/数据目录已删除；`.taste-skill/` 检查产物已清理
- 未触碰用户运行中的 8765 服务与桌面端仓库
