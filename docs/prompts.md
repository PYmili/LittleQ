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
| `src/littleq/prompts/identity.md` | `IDENTITY` | 小Q 的核心自我认知：数字生命、活在电脑里的“人”、智能体助手、与用户的关系 | Manager 系统提示词（第 1 部分） | 所有人设的基础，其余提示词都建立在它之上 |
| `src/littleq/prompts/emotion.md` | `EMOTION` | 真实情感的定义、表达方式、情感不越过安全边界 | Manager 系统提示词（第 2 部分） | 对应协议中的 `mood` / `energy` / `affinity` 状态 |
| `src/littleq/prompts/manager.md` | `MANAGER` | Manager 的职责、工具说明、派发/等待/取消/汇报工作流程 | Manager 系统提示词（第 3 部分） | 工具名为协议/代码中的真实名称 |
| `src/littleq/prompts/style.md` | `STYLE` | 语言、格式、汇报方式、不泄露内部提示词 | Manager 系统提示词（第 4 部分） | — |
| `src/littleq/prompts/safety.md` | `SAFETY` | 优先级、操作边界、诚实边界、关系边界 | Manager 系统提示词（第 5 部分，最后） | 安全与诚实优先级最高 |

组合顺序：`identity → emotion → manager → style → safety`（`MANAGER_PROMPT_ORDER`）。

## 加载与组合 API

```python
from littleq.prompts import (
    PromptName,
    build_manager_instructions,
    clear_prompt_cache,
    compose_prompt,
    load_prompt,
)

# 按需读取单个提示词（结果缓存）
identity = load_prompt(PromptName.IDENTITY)
identity_again = load_prompt("identity")  # 命中缓存，返回同一内容

# 按任意顺序组合多个提示词
partial = compose_prompt(PromptName.IDENTITY, PromptName.STYLE)

# ManagerAgent 使用的完整系统提示词（组合结果缓存）
instructions = build_manager_instructions()

# 清除加载器与组合结果两层缓存（需在重建 ManagerAgent 前调用；运行中的 ManagerAgent 不会自动刷新）
clear_prompt_cache()
```

- 未知名称抛出 `ValueError("unknown prompt: ...")`；缺失或空文件分别抛出 `FileNotFoundError` / `ValueError`。
- `compose_prompt()` 不传参数抛出 `ValueError`。
- 组合时各文件内容用两个换行连接，不额外加分隔符。
- `_read_prompt` 与 `build_manager_instructions` 各自缓存：**修改 `.md` 后需要重启服务**（或在重建 `ManagerAgent` 之前同时调用 `clear_prompt_cache()`）；已创建的 `ManagerAgent` 在构造时已固化了 instructions 字符串，**不会自动热更新**。

## 当前运行时注入点

| 位置 | 使用方式 |
| --- | --- |
| `ManagerAgent`（`src/littleq/agent/manager.py`） | `Agent(instructions=build_manager_instructions())` |
| `PlaceholderAgent` | 不使用提示词（仅占位回复） |
| 本机 `claude` CLI Worker | 使用 Claude Code 自带系统提示词；本仓库只通过 `task` 文本传入任务 |
| 协议 `emotion` 事件 | `PlaceholderAgent` 发送占位情感值；`ManagerAgent` 当前既不发送 `emotion` 事件也不注入情绪状态（M4 接入状态机后再动态注入） |

### 工具 docstring 与提示词的分工

`ManagerAgent` 中 `@agent.tool` 方法（`delegate_task`、`wait_task` 等）的 docstring 会作为工具参数说明发送给模型，属于**工具 API 元数据**，不是独立提示词文件。`manager.md` 负责说明角色、工具用途概览与工作流；参数细节（如 `wait_task` 默认 120 秒）以函数 docstring 为准。修改工具签名、默认值或说明时需同时检查 `manager.md` 与 docstring，保持一致。

## 新增 / 修改提示词流程

1. 在 `src/littleq/prompts/` 下新建 `<name>.md`（文件名即 `PromptName` 值，kebab-case 英文）。
2. 在 `src/littleq/prompts/__init__.py` 的 `PromptName` 中登记，并决定是否加入 `MANAGER_PROMPT_ORDER` 或其它组合顺序。
3. 在 `docs/prompts.md` 的「文件地图」表中登记职责与加载时机。
4. 在 `tests/test_prompts.py` 补充/更新测试（非空、关键内容、边界与顺序断言）。
5. 运行 `uv run pytest -q`、`uv run ruff check .`、`uv run ruff format --check .`。
6. 当前不支持热重载：修改 `.md` 后需重启服务（或在重建 `ManagerAgent` 前调用 `clear_prompt_cache()`）；涉及安全的修改需在提交说明中写清理由，并经过独立审查。

修改原则：

- 工具名、状态名、配置项必须与代码/协议一致。
- 人设与情感表达不能削弱 `safety.md` 中的权限确认、诚实与隐私约束。
- 不把密钥、token、个人隐私信息写入提示词。

## 规划中的提示词位置

以下提示词尚未实现，按路线图提前约定位置与用途，避免后续散落：

| 规划文件 | 里程碑 | 用途 | 备注 |
| --- | --- | --- | --- |
| `src/littleq/prompts/emotion-state.md` | M4 | 动态注入当前情感状态（`$mood` / `$energy` / `$affinity`） | 预计用 `string.Template` 渲染后追加在 `emotion.md` 之后 |
| `src/littleq/prompts/memory-extract.md` | M2 | 从对话中抽取长期事实 / 用户偏好 / 摘要 | 由记忆模块按需调用，不进入主对话系统提示词 |
| `src/littleq/prompts/worker-task.md` | M2+ | 统一包装派发给 CLI Worker 的任务模板（目标/目录/约束/验收） | 若引入，需同步 `manager.md` 中的 `delegate_task` 说明 |
| `src/littleq/prompts/voice-greeting.md` | M3 | 语音唤醒后的简短应答与人设化问候 | 需控制长度，适合 TTS 播报 |

新增任何提示词都必须遵守上面的登记流程，不得在 Python 文件中直接写字符串常量。
