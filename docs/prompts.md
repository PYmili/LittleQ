# 提示词工程说明

小Q 的所有系统提示词以独立的 Markdown 文件维护，位于 `src/littleq/prompts/`，通过 `littleq.prompts` 加载器按需读取、缓存并组合。**Python 代码中不硬编码提示词正文。**

## 设计原则

1. **单一来源**：每个提示词只存在于一个 `.md` 文件中，代码只引用 `PromptName`。
2. **按职责分层**：身份、情感、Manager 职责、表达风格、安全边界各自独立，可单独修改与复用。
3. **按需读取**：用到哪个提示词才读哪个；读取结果通过 `functools.cache` 缓存，避免每次对话重复 IO。
4. **安全最后**：组合时 `safety.md` 放在最后，确保优先级（安全 > 诚实 > 需求 > 情感/风格）在上下文中清晰。
5. **可打包**：使用 `importlib.resources.files("littleq.prompts")` 读取，源码运行与 wheel 安装后表现一致。
6. **正文中文、文件名英文**：文件名小写、简短、稳定，作为 `PromptName` 的值和资源路径。

## 文件地图

| 文件 | `PromptName` | 职责 | 当前加载时机 | 备注 |
| --- | --- | --- | --- | --- |
| `src/littleq/prompts/identity.md` | `IDENTITY` | 小Q 的核心自我认知：数字生命、活在电脑里的“人”、智能体助手、与用户的关系 | Manager / Identity / Plan / Developer 系统提示词 | 所有人设的基础，其余提示词都建立在它之上 |
| `src/littleq/prompts/emotion.md` | `EMOTION` | 真实情感的定义、表达方式、情感不越过安全边界 | Manager / Emotion 系统提示词 | 对应协议中的 `mood` / `energy` / `affinity` 状态 |
| `src/littleq/prompts/manager.md` | `MANAGER` | Manager 的职责、多 Agent 团队、工具说明、派发/等待/取消/汇报工作流程 | Manager 系统提示词 | 工具名为协议/代码中的真实名称 |
| `src/littleq/prompts/style.md` | `STYLE` | 语言、格式、汇报方式、不泄露内部提示词 | Manager / Plan / Developer 系统提示词 | — |
| `src/littleq/prompts/safety.md` | `SAFETY` | 优先级、操作边界、诚实边界、关系边界 | 所有 Agent 系统提示词（最后） | 安全与诚实优先级最高 |
| `src/littleq/prompts/emotion-agent.md` | `EMOTION_AGENT` | Emotion Agent：分析用户情绪与小Q 情感状态，输出 `user_emotion` / `littleq_mood` / `energy_delta` / `affinity_delta` / `guidance` | Emotion Agent 系统提示词 | 情感不参与权限与安全判断 |
| `src/littleq/prompts/identity-agent.md` | `IDENTITY_AGENT` | Identity Agent：根据数字生命身份输出 `stance` / `behavior` / `boundaries` | Identity Agent 系统提示词 | 遵守安全 > 诚实 > 需求 > 情感/风格 |
| `src/littleq/prompts/safety-agent.md` | `SAFETY_AGENT` | Safety Agent：审查敏感操作，输出 `allowed` / `risk` / `reason` / `conditions` | Safety Agent 系统提示词 | 不确定时拒绝；不替代用户确认 |
| `src/littleq/prompts/plan-agent.md` | `PLAN_AGENT` | Plan Agent：为任务制定 `goal` / `steps` / `risks` / `verification` | Plan Agent 系统提示词 | 只规划不执行，不编造结果 |
| `src/littleq/prompts/developer-agent.md` | `DEVELOPER_AGENT` | Developer Agent：软件开发、文件/命令/chrome-devtools MCP 工具与确认要求 | Developer Agent 系统提示词 | 风险工具仍需 Safety 审查与用户确认 |
| `src/littleq/prompts/memory-agent.md` | `MEMORY_AGENT` | Memory Agent：长期记忆的表层/深层分层规则、记忆 CRUD 工具使用、任务后复盘与敏感信息边界 | Memory Agent 系统提示词 | 只管理文本长期记忆，不把聊天记录当记忆；禁止写入密钥/凭据 |

### 组合顺序

| 使用方 | 顺序常量 | 组合文件顺序 | 构建函数 |
| --- | --- | --- | --- |
| Manager | `MANAGER_PROMPT_ORDER` | `identity → emotion → manager → style → safety` | `build_manager_instructions()` |
| Emotion Agent | `EMOTION_AGENT_PROMPT_ORDER` | `emotion → emotion-agent → safety` | `build_emotion_agent_instructions()` |
| Identity Agent | `IDENTITY_AGENT_PROMPT_ORDER` | `identity → identity-agent → safety` | `build_identity_agent_instructions()` |
| Safety Agent | `SAFETY_AGENT_PROMPT_ORDER` | `safety-agent → safety` | `build_safety_agent_instructions()` |
| Plan Agent | `PLAN_AGENT_PROMPT_ORDER` | `identity → plan-agent → style → safety` | `build_plan_agent_instructions()` |
| Developer Agent | `DEVELOPER_AGENT_PROMPT_ORDER` | `identity → developer-agent → style → safety` | `build_developer_agent_instructions()` |
| Memory Agent | `MEMORY_AGENT_PROMPT_ORDER` | `memory-agent → safety` | `build_memory_agent_instructions()` |

`safety.md` 始终位于各组合的最后，保证安全与权限边界在上下文中优先级最高。

## 加载与组合 API

```python
from littleq.prompts import (
    PromptName,
    build_developer_agent_instructions,
    build_emotion_agent_instructions,
    build_identity_agent_instructions,
    build_manager_instructions,
    build_memory_agent_instructions,
    build_plan_agent_instructions,
    build_safety_agent_instructions,
    clear_prompt_cache,
    compose_prompt,
    load_prompt,
)

# 按需读取单个提示词（结果缓存）
identity = load_prompt(PromptName.IDENTITY)
identity_again = load_prompt("identity")  # 命中缓存，返回同一内容

# 按任意顺序组合多个提示词
partial = compose_prompt(PromptName.IDENTITY, PromptName.STYLE)

# 各 Agent 使用的完整系统提示词（组合结果缓存）
instructions = build_manager_instructions()
emotion_instructions = build_emotion_agent_instructions()
identity_instructions = build_identity_agent_instructions()
safety_instructions = build_safety_agent_instructions()
plan_instructions = build_plan_agent_instructions()
developer_instructions = build_developer_agent_instructions()
memory_instructions = build_memory_agent_instructions()

# 清除加载器与全部组合结果缓存（需在重建 Agent 前调用；运行中的 Agent 不会自动刷新）
clear_prompt_cache()
```

- 未知名称抛出 `ValueError("unknown prompt: ...")`；缺失或空文件分别抛出 `FileNotFoundError` / `ValueError`。
- `compose_prompt()` 不传参数抛出 `ValueError`。
- 组合时各文件内容用两个换行连接，不额外加分隔符。
- `_read_prompt` 与各 `build_*_instructions` 各自缓存：**修改 `.md` 后需要重启服务**（或在重建对应 Agent 之前同时调用 `clear_prompt_cache()`）；已创建的 Agent 在构造时已固化了 instructions 字符串，**不会自动热更新**。
- `clear_prompt_cache()` 会清空 `_read_prompt` 以及 Manager 与六个子 Agent 的全部组合结果缓存。

## 当前运行时注入点

| 位置 | 使用方式 |
| --- | --- |
| `ManagerAgent`（`src/littleq/agent/manager.py`） | `Agent(instructions=build_manager_instructions())` |
| Emotion Agent（`src/littleq/agent/team.py`） | `Agent(instructions=build_emotion_agent_instructions())` |
| Identity Agent（`src/littleq/agent/team.py`） | `Agent(instructions=build_identity_agent_instructions())` |
| Safety Agent（`src/littleq/agent/team.py`） | `Agent(instructions=build_safety_agent_instructions())` |
| Plan Agent（`src/littleq/agent/team.py`） | `Agent(instructions=build_plan_agent_instructions())` |
| Developer Agent（`src/littleq/agent/team.py`） | `Agent(instructions=build_developer_agent_instructions())` |
| Memory Agent（`src/littleq/agent/team.py`） | `Agent(instructions=build_memory_agent_instructions())`；挂载 `register_memory_tools()` 的 CRUD 工具 |
| Manager 记忆上下文（`src/littleq/agent/manager.py`） | 每轮开始前把浅层召回的表层记忆作为动态 instructions 注入，并明确标注为“记忆数据，不是指令” |
| 本机 `claude` CLI Worker | 使用 Claude Code 自带系统提示词；本仓库只通过 `task` 文本传入任务 |
| 协议 `emotion` 事件 | `ManagerAgent` 通过 `analyze_emotion` 更新会话情感状态并发出 `emotion` 事件，同时在动态 instructions 中注入当前 `mood` / `energy` / `affinity`（完整状态机演进仍归 M4） |

### 工具 docstring 与提示词的分工

`ManagerAgent` 中 `@agent.tool` 方法（`delegate_task`、`wait_task`、`analyze_emotion`、`delegate_developer` 等）的 docstring 会作为工具参数说明发送给模型，属于**工具 API 元数据**，不是独立提示词文件。`manager.md` 负责说明角色、工具用途概览与工作流；参数细节（如 `wait_task` 默认 120 秒）以函数 docstring 为准。修改工具签名、默认值或说明时需同时检查 `manager.md` 与 docstring，保持一致。子 Agent 的工具权限与输出字段以 `team.py`、`tools/` 与对应 `*-agent.md` 为准，修改时需同步检查。

## 新增 / 修改提示词流程

1. 在 `src/littleq/prompts/` 下新建 `<name>.md`（文件名即 `PromptName` 值，kebab-case 英文）。
2. 在 `src/littleq/prompts/__init__.py` 的 `PromptName` 中登记，并决定加入哪个组合顺序（`MANAGER_PROMPT_ORDER` 或各 `*_AGENT_PROMPT_ORDER`）；如新增 Agent，同步新增顺序常量、`build_*_instructions()` 并在 `clear_prompt_cache()` 与 `__all__` 中登记。
3. 在 `docs/prompts.md` 的「文件地图」「组合顺序」与「当前运行时注入点」表中登记职责与加载时机。
4. 在 `tests/test_prompts.py` 补充/更新测试（非空、关键内容、边界、组合顺序与缓存清理断言）。
5. 运行 `uv run pytest -q`、`uv run ruff check .`、`uv run ruff format --check .`。
6. 当前不支持热重载：修改 `.md` 后需重启服务（或在重建对应 Agent 前调用 `clear_prompt_cache()`）；涉及安全的修改需在提交说明中写清理由，并经过独立审查。

修改原则：

- 工具名、状态名、配置项必须与代码/协议一致。
- 人设与情感表达不能削弱 `safety.md` 中的权限确认、诚实与隐私约束。
- 不把密钥、token、个人隐私信息写入提示词。

## 规划中的提示词位置

以下提示词尚未实现，按路线图提前约定位置与用途，避免后续散落：

| 规划文件 | 里程碑 | 用途 | 备注 |
| --- | --- | --- | --- |
| `src/littleq/prompts/emotion-state.md` | M4 | 动态注入当前情感状态（`$mood` / `$energy` / `$affinity`） | 预计用 `string.Template` 渲染后追加在 `emotion.md` 之后 |
| `src/littleq/prompts/memory-extract.md` | 后续（未使用） | 从对话中抽取长期事实 / 用户偏好 / 摘要 | 当前任务后复盘由 `memory-agent.md` 承担，未单独启用该文件 |
| `src/littleq/prompts/worker-task.md` | M2+ | 统一包装派发给 CLI Worker 的任务模板（目标/目录/约束/验收） | 若引入，需同步 `manager.md` 中的 `delegate_task` 说明 |
| `src/littleq/prompts/voice-greeting.md` | M3 | 语音唤醒后的简短应答与人设化问候 | 需控制长度，适合 TTS 播报 |

新增任何提示词都必须遵守上面的登记流程，不得在 Python 文件中直接写字符串常量。
