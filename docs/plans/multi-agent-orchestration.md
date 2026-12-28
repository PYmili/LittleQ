# 多 Agent 编排与基础工具 开发计划

> 分支：`feat/multi-agent-orchestration`
> 基线：`main @ c1d11a1`（85 passed）
> 状态：已合并（PR [#4](https://github.com/PYmili/LittleQ/pull/4)，merge commit `ec189b2`）
> 结果：[验收报告](../reports/multi-agent-orchestration.md)

## 1. 目标

把小Q 从单一 Manager 升级为**多 Agent 协作团队**：Manager 作为总指挥官，按需调度 Emotion / Identity / Safety / Plan / Developer 五个专职子 Agent；同时为 Developer Agent 提供基础的文件读写、命令行与 chrome-devtools MCP 工具，所有有副作用的操作仍然必须经过 Safety Agent 审查与用户确认。网页端同步呈现 Agent 团队与活动归属，并用浏览器实际调试。

## 2. 范围

### 本次实现

- **Agent 团队（`src/littleq/agent/team.py`）**
  - `Emotion Agent`：分析用户情绪并更新小Q 的情感状态（mood / energy / affinity），输出结构化 `EmotionAssessment`
  - `Identity Agent`：根据小Q 的数字生命身份给出行为与表达建议，输出 `IdentityGuidance`
  - `Safety Agent`：审查其他 Agent 的敏感操作，输出 `SafetyDecision`（allowed / risk / reason / conditions）
  - `Plan Agent`：为复杂任务生成步骤、风险与验收计划，输出 `TaskPlan`
  - `Developer Agent`：软件开发者身份，挂载文件工具、命令工具与 chrome-devtools MCP，返回工作总结
- **Manager 编排（`src/littleq/agent/manager.py`）**
  - 新增工具：`analyze_emotion`、`consult_identity`、`safety_review`、`create_plan`、`delegate_developer`（均为 safe；真正的风险在子工具与确认环节）
  - 保留现有 CLI Worker 工具（`list_workers` / `delegate_task` / `task_status` / `wait_task` / `cancel_task`）
  - 安全门：团队的 Safety Agent 对 Manager 的 `delegate_task` 及 Developer 的 confirm/dangerous 工具先行审查；拒绝则直接失败，不进入用户确认；Safety Agent 不可用按拒绝处理（fail-closed）；用户确认仍是 confirm/dangerous 工具的独立硬门槛
  - 会话级情感状态：`analyze_emotion` 更新状态并发出协议 `emotion` 事件；动态提示词注入当前情绪
  - 事件通道：Manager 与嵌套 Developer 工具事件经同一队列按序下发，嵌套 `call_id` 加前缀避免冲突；保持协议 v1 不变
- **基础工具（`src/littleq/tools/`）**
  - `development.py`：`list_directory`（safe）、`read_file`（safe）、`write_file`（confirm）、`run_command`（dangerous）；命令在受限环境执行、带超时与进程树终止、输出截断
  - `mcp.py`：chrome-devtools MCP（`MCPToolset` + stdio，`npx -y chrome-devtools-mcp@latest --headless --isolated`），按工具名划分权限；`process_tool_call` 统一执行 Safety 审查 → 用户确认 → 调用，并发出嵌套工具事件
- **提示词**：新增 `emotion-agent.md`、`identity-agent.md`、`safety-agent.md`、`plan-agent.md`、`developer-agent.md`；更新 `manager.md`；同步 `PromptName`、各 Agent 组合顺序、`docs/prompts.md`、`tests/test_prompts.py`
- **配置与依赖**：`pydantic-ai-slim[openai,mcp]`（MCP 客户端）；新增 `LITTLEQ_CHROME_DEVTOOLS_MCP_ENABLED`（默认 true）、`LITTLEQ_CHROME_DEVTOOLS_MCP_COMMAND`（默认 `npx`）、`LITTLEQ_CHROME_DEVTOOLS_MCP_ARGS`（默认 `-y chrome-devtools-mcp@latest --headless --isolated`）；同步 `.env.example`、`docs/tech-selection.md`、`README.md`、`AGENTS.md`
- **网页端 UI**：使用 `ui-ux-pro-max` 与 `design-taste-frontend` 设计 Agent 团队面板与活动归属（按工具名映射 Agent），用 chrome-devtools MCP 在真实浏览器中调试与截图验收
- **测试**：五个子 Agent 的编排与结构化输出（`FunctionModel`）、Safety 拦截与 fail-closed、确认门、Developer 文件/命令/MCP 权限与嵌套事件、情感状态更新与 `emotion` 事件、失败隔离、WS 端到端、网页端

### 不在本次范围

- 真实云端模型调用与真实 `npx chrome-devtools-mcp` 联网执行（使用 `FunctionModel`/注入假传输覆盖确定性路径；MCP 构造与回调单测覆盖配置与权限）
- 记忆系统（M2）、语音（M3）、主动触发
- 协议 v1 新增事件类型（保持向后兼容，桌面端无需改动）
- 桌面端仓库改动

## 3. 核心设计

### 3.1 Agent 角色与工具权限

| Agent | 职责 | 入口工具（Manager） | 输出类型 |
| --- | --- | --- | --- |
| Manager | 总指挥官：理解需求、调度、汇总 | `analyze_emotion` / `consult_identity` / `safety_review` / `create_plan` / `delegate_developer` + Worker 工具 | 文本流 |
| Emotion | 用户情绪 + 小Q 情绪状态更新 | `analyze_emotion`（safe） | `EmotionAssessment` |
| Identity | 身份认知与行为边界建议 | `consult_identity`（safe） | `IdentityGuidance` |
| Safety | 审查敏感操作 | `safety_review`（safe）+ 自动安全门 | `SafetyDecision` |
| Plan | 总体任务规划 | `create_plan`（safe） | `TaskPlan` |
| Developer | 软件开发与电脑操作 | `delegate_developer`（safe；内部工具各自声明权限） | 文本总结 |

Developer 工具权限：

| 工具 | 权限 | 说明 |
| --- | --- | --- |
| `list_directory` | safe | 列出目录项（上限截断） |
| `read_file` | safe | 读取 UTF-8 文本（上限截断） |
| `write_file` | confirm | 写入文件，需 Safety 审查 + 用户确认 |
| `run_command` | dangerous | 执行命令行，限时、剔除敏感环境变量、终止进程树，需 Safety 审查 + 用户确认 |
| chrome-devtools MCP 只读工具（列表/快照/截图/控制台/网络/CSS 等） | safe | 直接执行 |
| chrome-devtools MCP 交互工具（click/fill/navigate/new_page 等） | confirm | Safety 审查 + 用户确认 |
| `evaluate_script` / `upload_file` / 未知 MCP 工具 | dangerous/confirm | `evaluate_script`、`upload_file` 为 dangerous；未知工具默认 confirm |

### 3.2 安全链路

```
Manager / Developer 敏感工具调用
  → 发 tool_call(permission)
  → Safety Agent 审查（blocked / 不可用 → 直接失败，不执行、不请求确认）
  → confirm_request → 用户批准
  → 执行 → tool_result
```

- 权限表由代码声明，不信任模型自述；`safety_review` 工具与自动安全门共用同一 Safety Agent。
- 情感状态只影响表达与状态事件，不参与任何权限/安全判断。
- 用户拒绝或缺少确认通道时绝不执行，失败结果如实返回并允许模型解释。

### 3.3 事件与 UI

- 协议 v1 不变；嵌套 Developer/MCP 工具事件通过 Manager 事件通道实时下发，`call_id` 形如 `<父 call_id>:<子 call_id>`。
- 网页端新增 Agent 团队面板，用工具名 → Agent 映射展示各角色状态；活动时间线显示归属 Agent；保持现有连接、确认、取消与无障碍能力。

## 4. 任务拆分

| 编号 | 任务 | 负责人 | 交付物 |
| --- | --- | --- | --- |
| A-A | 计划、契约与接口定义 | 主代理 | 本计划 |
| A-B | 提示词文件 + 加载器 + 提示词测试 + `docs/prompts.md` | 子代理（提示词） | `prompts/*.md`、`prompts/__init__.py`、`tests/test_prompts.py`、`docs/prompts.md` |
| A-C | 文件/命令工具 + chrome-devtools MCP 模块 + 单测 | 子代理（工具） | `tools/development.py`、`tools/mcp.py`、`tests/test_development_tools.py`、`tests/test_mcp.py` |
| A-D | Agent 团队、Manager 编排、事件通道、工厂与配置接入 | 主代理 | `agent/team.py`、`agent/manager.py`、`agent/factory.py`、`config.py`、`emotion/state.py` |
| A-E | 编排集成测试 + WS 端到端测试 | 主代理 | `tests/test_agent_team.py`、`tests/test_manager_agent.py` 增补 |
| A-F | 网页端 Agent 团队 UI 设计与实现（UI skills）+ chrome-devtools 调试与截图 | 子代理（UI） | `web/**`、`docs/reports/assets/*` |
| A-G | 文档同步、独立审查（安全/正确性 + 契约/UI）、修复复核、验收报告、提交推送与合并 | 主代理 + 审查子代理 | 审查记录、`docs/reports/multi-agent-orchestration.md` |

## 5. 测试 / 审查 / 验收

- 基线：`main @ c1d11a1`，85 passed，ruff check / format 通过
- 单元：提示词加载与组合、工具权限映射与确认门、Safety 拦截/fail-closed、Developer 工具（读写/目录/命令成功、失败、超时、截断、路径校验）、MCP 构造与 `process_tool_call` 权限、情感状态更新与 clamp
- 集成：`FunctionModel` 驱动 Manager 调用五个子 Agent、结构化输出落地、`emotion` 事件、嵌套 Developer 工具事件顺序、Safety 阻止 `delegate_task` 不启动 Worker、确认拒绝不写文件/不执行命令、子 Agent 异常不破坏轮次
- WS：端到端编排事件流、嵌套确认、取消/断线清理
- 网页端：chrome-devtools MCP 打开页面，覆盖桌面/窄屏、真实交互、console 无错误、无横向溢出，截图落盘 `docs/reports/assets/`
- 独立审查：高风险（权限/安全/多 Agent 编排/协议事件流）2 个未参与实现的子代理，分别覆盖后端安全与正确性、UI/文档/契约；修复后由同一代理复核
- 压测：不适用（本地单用户编排，无吞吐指标）；以 WS 冒烟作为替代证据

## 6. 验收标准

- [x] 五个子 Agent + Manager 编排通过 `FunctionModel` 测试，各自提示词独立存放并注入
- [x] Safety Agent 自动审查 confirm/dangerous 工具，拒绝或不可用时绝不执行且不请求确认；用户确认仍是硬门槛
- [x] 文件读写、目录、命令行、chrome-devtools MCP 工具具备权限表与测试；命令超时/取消能终止进程树且不泄露敏感环境变量（审查后补充工作区限制、有界 IO、MCP 降级与引用计数）
- [x] `analyze_emotion` 更新会话情感状态并发出协议 `emotion` 事件，情感不影响权限判定
- [x] 协议 v1 不新增/破坏事件；嵌套工具事件与 `confirm_request` 顺序正确，`call_id` 不冲突
- [x] 工厂在 manager 模式构建多 Agent 团队，可用配置关闭 chrome-devtools MCP；无 Key 拒绝启动
- [x] 网页端展示 Agent 团队与活动归属，通过 chrome-devtools 实测与截图验收
- [x] `ruff check .`、`ruff format --check .`、`pytest -q`（211 passed）全部通过（因用户服务占用 `littleq.exe`，使用 `.venv` 直接执行，未杀用户进程）
- [x] 文档（README / AGENTS / tech-selection / prompts / protocol / .env.example）同步
- [x] 独立审查无遗留 blocker/major，验收报告完成

## 7. 风险与回滚

| 风险 | 处理 |
| --- | --- |
| 嵌套工具确认绕过或 `call_id` 冲突 | 统一 `prefix:tool_call_id`；所有 confirm/dangerous 工具共用门禁函数并补测试 |
| Safety Agent 不可用导致越权执行 | fail-closed：审查异常一律视为拒绝；用户确认仍独立校验 |
| 子 Agent 模型调用/解析失败拖垮整轮 | 每个子 Agent 工具捕获异常返回 `ok=false`；情感更新失败不改变原状态 |
| 事件队列与取消竞态 | 事件通道串行投递；取消/关闭时取消生产者并清理会话 Worker；保留既有取消/断线回归测试 |
| chrome-devtools MCP 启动失败或不可用 | 构造时检测命令；运行时异常转为工具失败，不影响其他工具；可配置关闭 |
| 命令执行安全 | dangerous 权限 + Safety 审查 + 用户确认；剔除 `LITTLEQ_*` 与 GitHub token；超时终止进程树；输出截断 |
| 回滚 | 新增模块为主，Manager/工厂/配置为最小接入改动；可 revert 对应提交恢复单 Manager 行为 |
