# 多 Agent 编排与基础工具 验收报告

- 日期：2026-12-28
- 分支：`feat/multi-agent-orchestration`（基线 `main @ c1d11a1`，提交 `c24861f`、`8212893`、`139b533`、`0a01084`、`474df57`，审查修复 `1a8ae5d`、`4ff1e8b`、`48971a9`；状态：已合并，PR [#4](https://github.com/PYmili/LittleQ/pull/4)，merge commit `ec189b2`）
- 环境：Windows 11；Python 3.12.16（uv 管理）；uv 0.13.6；pydantic-ai-slim 2.84.0；fastmcp-slim 4.2.11；mcp 2.4.1；psutil 7.2.2；预览端口 18765（临时，已停止）
- 设计规格：[开发计划](../plans/multi-agent-orchestration.md) · [技术选型](../tech-selection.md) · [协议 v1](../protocol.md) · [提示词说明](../prompts.md)

## 功能验收

| 项目 | 结果 | 证据 |
| --- | --- | --- |
| Agent 团队与提示词 | 通过 | 新增 Emotion / Identity / Safety / Plan / Developer 五个子 Agent 与 5 个提示词文件；`PromptName`、各 `*_PROMPT_ORDER` 与 `build_*_instructions()` 独立注入；`tests/test_prompts.py` 21 passed |
| Manager 编排 | 通过 | `analyze_emotion` / `consult_identity` / `safety_review` / `create_plan` / `delegate_developer` + 原 Worker 工具；`FunctionModel` 覆盖结构化输出、情绪状态按会话更新与 `emotion` 事件、动态 instructions 注入、工具失败不中断轮次 |
| Safety 审查 + 用户确认 | 通过 | Manager `delegate_task` 与 Developer `write_file` / `run_command` / MCP 工具统一门禁：Safety 先审 → 用户确认后执行；Safety 拒绝、异常（fail-closed）、确认通道缺失、用户拒绝、确认异常均不执行；拒绝时不再调用 confirm；测试覆盖安全拦截不启动 Worker、不写文件 |
| Developer 文件/命令工具 | 通过 | `list_directory` / `read_file`（safe，仅限工作区、目录扫描与文件读取有界、异常/截断处理）、`write_file`（confirm，自动建父目录）、`run_command`（dangerous，流式有界输出、超时终止进程树、大小写不敏感剔除敏感环境变量、尾部截断）；`tests/test_development_tools.py` 38 tests |
| chrome-devtools MCP | 通过 | `MCPToolset` + FastMCP stdio 构造（Windows `.cmd/.bat` 包装、`worker_env()` 脱敏、命令缺失返回 None）；权限分类 14 个只读 safe、`evaluate_script`/`upload_file` dangerous、其余与未知 confirm；`process_tool_call` 事件 + 审查 + 确认 + 失败/拒绝处理；`ResilientMCPToolset` 在启动/列工具失败时降级隐藏浏览器工具，不阻断本地工具（含启动失败集成测试，引用计数支持并发 run）；`tests/test_mcp.py` 59 tests（含参数化） |
| 事件顺序与嵌套调用 | 通过 | `_EventChannel` 实时投递嵌套事件；`ordered_confirm` 等待对应 `tool_call` 送达后发送 `confirm_request`；嵌套 `call_id` 为 `<父>:<子>` 且与 `confirm_request.call_id` 一致；WS 端到端确认流测试断言 `delegate_developer → write_file → confirm_request → tool_result` 顺序；嵌套确认挂起时 `cancel` 终止且不写文件；嵌套工具失败/拒绝后 `delegate_developer` 返回 `ok=false`，Developer 显示失败 |
| 协议与桌面端兼容 | 通过 | 未新增/修改协议 v1 事件字段；`docs/protocol.md` 补充嵌套 `call_id` 约定；桌面端无需改动 |
| 配置与工厂 | 通过 | 新增 `LITTLEQ_CHROME_DEVTOOLS_MCP_ENABLED/COMMAND/ARGS`，默认启用 `npx -y chrome-devtools-mcp@latest --headless --isolated`；`manager` 模式构建完整团队，可关闭 MCP；占位 Key 仍拒绝启动 |
| 网页端 Agent 团队 UI | 通过 | 6 角色面板（图标+文字状态）、活动归属标签、确认弹窗「归属 Agent」；`node --check` 通过；chrome-devtools MCP 实测见下方 |
| 文档同步 | 通过 | README / AGENTS / tech-selection / prompts / protocol / .env.example 已同步 |

## 测试结果

- `.venv/Scripts/python.exe -m pytest -q` → **211 passed**（基线 85 passed；新增 126 tests）
- `.venv/Scripts/ruff.exe check .` → All checks passed
- `.venv/Scripts/ruff.exe format --check .` → 68 files already formatted
- `uv lock --check` → 解析 77 packages 一致
- 提示词测试：21 passed；Developer 工具测试：38 passed；MCP 测试：59 passed（含参数化）；编排/WS 集成测试：17 passed
- 未访问真实 LLM、真实 `claude` CLI、真实 `npx chrome-devtools-mcp` 子进程：全部以 `FunctionModel`、伪造 `call_tool` 与临时目录覆盖
- 依赖安装说明：`uv sync` 在安装项目本身时因 `.venv/Scripts/littleq.exe` 被用户正在运行的服务占用而无法覆盖该文件（未杀用户进程）；依赖已通过 `uv pip install --python .venv/Scripts/python.exe "pydantic-ai-slim[mcp]>=2.84.0"` 安装到同一虚拟环境，`uv.lock` 已由 `uv lock` 更新并通过 `uv lock --check`
- 压测：未运行（本地单用户编排，无吞吐 SLA）；替代证据为 `tests/test_ws.py` / 编排 WS 端到端与取消/断线清理测试

## 网页端浏览器验收（chrome-devtools MCP）

- 预览方式：临时 FastAPI 预览服务（端口 18765，演示 Agent 模拟多 Agent 事件流），使用 chrome-devtools MCP 打开 `http://127.0.0.1:18765/ui/?token=...`，结束后停止服务并清理临时目录（端口已确认释放）
- 桌面视口（窗口实际 1443×900）：自动连接、token 从地址栏剥离、6 个角色首屏可见且单行 6 列；发送消息后依次经过 Emotion / Plan / Developer 活动与 `write_file` 确认弹窗；弹窗显示「归属 Agent：Developer」、权限 `confirm`、参数完整；批准后活动 4 条均显示归属标签，Team 状态为 Emotion/Plan/Developer「完成」、Manager 完成后回到「空闲」；回复流式输出并结束；`scrollWidth === innerWidth`（无横向溢出），console 0 消息
- 移动模拟（emulate 390×844，DPR 3，mobile+touch）：Agent 团队 2 列 3 行，触控按钮高度 44px，无横向溢出；断开后手动连接可继续对话；确认弹窗正常显示并可批准/拒绝
- 矮视口（emulate 393×420，DPR 2，mobile+touch，prefers-reduced-motion: reduce）：页面纵向可滚动，无横向溢出；确认弹窗高度 361px 位于视口内（top 29 / bottom 391），内部 `scrollHeight 477 > clientHeight 360` 可滚动，「批准」按钮可见；减少动态效果偏好生效；console 0 消息
- 截图证据：
  - `docs/reports/assets/multi-agent-desktop.png`（初始桌面与 Agent 团队面板）
  - `docs/reports/assets/multi-agent-confirm-dialog.png`（嵌套 `write_file` 确认弹窗与活动归属）
  - `docs/reports/assets/multi-agent-desktop-chat.png`（完成后团队状态、活动与回复）
  - `docs/reports/assets/multi-agent-mobile.png`（390×844 全页布局）
- 设计技能检查（UI 子代理）：`node .../design-taste-frontend/scripts/lint.mjs --app src/littleq/web/{index.html,styles.css,app.js}` → `0 FAIL, 6 WARN`（均为既有等宽字体/弹窗投影/时间补零/em dash 告警，不阻塞）
- 说明：预览服务使用协议级演示 Agent（真实事件形状），未接真实 LLM 做浏览器端到端；后端事件流由 `FunctionModel` + TestClient 覆盖

## 独立审查

- 审查方式：2 个未参与实现的独立子代理，只读审查 diff `e388b11..474df57`；修复后由同一代理复核修复提交。
- **后端安全/正确性审查**（`a385c6dbd6d23a048`）：
  - 初次发现：blocker 0；major 4（MCP 启动失败拖垮 Developer 全部工具、`delegate_developer` 嵌套失败仍报 `ok=true`、safe `read_file`/`list_directory` 可越界读取、`read_file` 同步全量读取与 `run_command` 无界缓冲）；minor 若干（`safety is None` fail-open、Safety 参数截断隐藏尾部、MCP env 语义、`worker_env` 大小写敏感、MCP emit 异常、会话清理、测试缺口）。
  - 修复提交 `1a8ae5d`：`ResilientMCPToolset` 降级、`had_failures` 外层 `ok=false`、safe 文件工具工作区限制、有界读取/目录扫描/流式有界命令输出并 `to_thread`、`authorize_tool_call` 在 `safety is None` 时 fail-closed、Safety 参数头尾截断、`env={}` 保留与显式 env 脱敏、`worker_env` 大小写不敏感、MCP emit 异常保护、补越界/降级/超时 PID 终止/安全缺失/WS call_id 等测试。
  - 第一次复核发现 1 个新引入 major：`ResilientMCPToolset` 用布尔 `_entered` 在并发 run 下会中途隐藏 MCP 工具并泄漏 inner session。修复提交 `4ff1e8b` 改为 `_entries` 引用计数并补并发进入/退出与失败释放测试；`48971a9` 补 `get_instructions` 转发。
  - 最终复核：**无剩余 blocker / major，可合并**。
- **UI/契约/文档审查**（`aab9ebd41baa7d586`）：
  - 初次发现：blocker 0；major 1（同 MCP 启动失败）；minor 8（嵌套失败后 Developer 仍显示完成、tool 缺失归属不一致、协议文档写死 `confirm` 忽略 `dangerous`、确认无超时未说明、Developer Safety 审查未计入 usage、Windows `shlex` 吞反斜杠、Agent 团队状态无 live region、迟到 `tool_result` 不更新状态）。
  - 修复：`1a8ae5d` / `48971a9` 已全部处理（MCP 降级、外层 `ok=false` 与前端失败状态、空/未知工具默认 Manager 且不覆盖已有归属、protocol.md 更新 `confirm`/`dangerous` 与无超时说明、usage 传递、`parse_mcp_args` 平台解析、`#agent-live` 播报与空闲复位、非 pending 结果更新 `lastResult`）。
  - 复核结论：并入 `4ff1e8b` 引用计数修复后**可合并**，无剩余 blocker / major。
- **非阻断 caveat（记录，不阻止合并）**：
  - `ResilientMCPToolset` 首次失败后在进程内永久降级（不自动重试，需重启恢复）；`team.chrome_devtools_enabled` 仅表示配置启用与否。
  - `write_file` 与 `run_command` 的 cwd 无目录白名单：工作区外绝对路径/cwd 经 Safety 审查 + 用户确认后仍可访问（确认中展示绝对路径）；`read_file`/`list_directory` 已封闭在工作区内。
  - `had_failures` 对可恢复的嵌套失败也偏保守地把外层标为失败（真实反映本轮有操作未成功）。
  - `confirm_request` 无内置超时；会话历史/情感状态不随断线清理（内存，重启丢失）。
  - `_directory_entries` 不跟随符号链接（链接项记为 `other`），超大目录先扫描上限 1000 项再排序；`ManagerAgent(team=None)` 为测试/兼容路径（仍要求用户确认，但跳过 Safety）。

## 未验证 / 限制

- 真实 LLM 在线对话、真实 `claude` CLI 任务、真实 `npx chrome-devtools-mcp` 浏览器工具未在本机联调；`pydantic-ai` 子 Agent 嵌套调用与 MCP `StdioTransport` 的真实子进程行为需配置真实模型/网络后验证
- `run_command` 在 Windows 经由系统 shell 测试通过；POSIX shell 路径未在本机实测
- safe 文件工具（`read_file`/`list_directory`）限制在当前工作区内；`write_file` 与 `run_command` 的 cwd 暂无目录白名单，但绝对路径/目录会展示在用户确认请求中，且必须经过 Safety 审查 + 用户确认
- `read_file` / `list_directory` 有界读取并在 `to_thread` 执行；`run_command` 流式有界保留输出尾部；`write_file` 仍为同步写入（内容已在确认中完整展示）
- 会话历史与情感状态未在断线/关闭时清理（仅内存，重启丢失；按路线图归入 M2 记忆）
- 安全审查器未注入（`safety is None`）时 confirm/dangerous 工具 fail-closed 拒绝；`ManagerAgent(team=None)` 为单 Agent 测试/兼容路径，仍保留用户确认门槛但跳过 Safety Agent（生产工厂始终构建完整团队）
- Safety 审查与子 Agent 调用会额外消耗模型请求；每次敏感操作都会审查，无缓存
- 会话历史与情感状态保存在内存中，重启丢失（按路线图归入 M2 记忆）
- 浏览器实测使用协议级演示 Agent；真实后端的 WS 嵌套确认流由 TestClient 覆盖
- 未用真实 NVDA/VoiceOver 人工测试；未运行 `inspect.mjs --app` 全量检查

## 验收环境与清理

- 启动的服务 / 端口：临时预览服务 `127.0.0.1:18765`（由主代理启动，验证后通过后台任务停止并用 `netstat` 确认端口无 LISTENING 残留）
- 临时脚本/数据：`%TEMP%/lq-ui-preview`、`lq-ui-preview-data-*`、`lq-debug-*` 已删除
- 未触碰用户正在运行的服务进程与 8765 端口；桌面端仓库未修改
