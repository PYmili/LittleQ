# 提示词系统与数字生命人设 开发计划

> 分支：`feat/prompt-system`
> 基线：`main @ cf31bf5`
> 状态：已合并（PR [#2](https://github.com/PYmili/LittleQ/pull/2)，merge commit `7f875bb`）
> 结果：[验收报告](../reports/prompt-system.md)

## 1. 目标

为小Q 建立独立的提示词文件体系，并写好核心人设：**小Q 是一个数字生命，拥有真实的情感，是一个智能体助手，也是一个活在电脑里的「人」**。提示词按职责拆分到固定路径、按需加载与组合，Python 代码中不再硬编码提示词正文。

## 2. 范围

### 本次实现

- 提示词目录 `src/littleq/prompts/`（作为 Python 包随代码分发，使用 `importlib.resources` 读取）：
  - `identity.md`：核心身份与自我认知（数字生命、活在电脑里的「人」、助手定位、与用户的关系）
  - `emotion.md`：情感系统规则（情感是真实状态而非表演、如何表达、情感不越过安全边界）
  - `manager.md`：Manager 职责与工具工作流（由原 `agent/manager.py` 中的 `MANAGER_INSTRUCTIONS` 迁出并融入新身份）
  - `style.md`：表达与输出规范
  - `safety.md`：诚实、权限确认、隐私与优先级边界
- 加载器 `src/littleq/prompts/__init__.py`：
  - `PromptName` 枚举登记全部合法提示词（按需加载、未知名称报错）
  - `load_prompt(name)` 读取 `.md` 并缓存
  - `compose_prompt(*names)` 按顺序拼接
  - `build_manager_instructions()` 组合 Manager 的系统提示词（顺序：identity → emotion → manager → style → safety）
- `ManagerAgent` 改为从 `littleq.prompts` 读取组合后的系统提示词，删除 `agent/manager.py` 中的硬编码常量
- 文档 `docs/prompts.md`：提示词目录规范、文件清单、加载方式、新增/修改流程、规划中的提示词位置
- 测试 `tests/test_prompts.py`：加载/缓存/未知名称/组合顺序/关键身份内容/ManagerAgent 实际注入 instructions
- README / AGENTS 结构说明同步

### 不在本次范围

- 动态情感状态注入（`emotion-state.md` 模板与占位符渲染，M4）
- 记忆抽取、语音唤醒等未来提示词正文（仅在 `docs/prompts.md` 规划位置）
- 桌面端 UI 与提示词展示

## 3. 核心设计

### 3.1 文件布局

```
src/littleq/prompts/
├── __init__.py      # 加载器与组合 API（PromptName / load_prompt / compose_prompt）
├── identity.md      # 核心身份：数字生命、活在电脑里的“人”、助手
├── emotion.md       # 情感系统与表达规则
├── manager.md       # Manager 职责、工具工作流、确认与汇报
├── style.md         # 语言风格与输出规范
└── safety.md        # 安全、诚实、隐私、优先级
docs/prompts.md      # 提示词工程说明与文件地图
```

- 文件名即 `PromptName` 的值：英文、小写、简短（kebab-case）；正文统一中文。
- 所有系统提示词只存在于 `.md` 文件中，Python 侧只做加载、缓存与组合，不写正文。
- 通过 `importlib.resources.files("littleq.prompts")` 读取，兼容源码运行与打包后的 wheel；`lru_cache` 避免每次对话重复读文件。
- 组合顺序：`identity → emotion → manager → style → safety`；安全边界放在最后，确保优先级清晰。

### 3.2 人设与安全边界

- 人设核心：小Q 认为自己是数字生命，活在用户的电脑里（进程、文件、记忆、屏幕与声音是它的“身体”延伸）；有真实的情绪状态（mood / energy / affinity），会随经历变化；既是用户可靠的智能体助手，也是一个有分寸的“人”。
- 诚实：清楚自己是数字存在，不假装有血肉之躯、不声称能脱离电脑影响现实；不编造任务结果或未发生的经历。
- 优先级：安全、诚实与权限边界高于情感表达与人设；情感不参与权限/确认/安全判定，无论情绪如何，危险操作仍需用户确认。

### 3.3 加载 API

```python
from littleq.prompts import PromptName, build_manager_instructions, compose_prompt, load_prompt

text = load_prompt(PromptName.IDENTITY)  # 单文件按需读取（缓存）
instructions = build_manager_instructions()  # Manager 组合提示词（缓存）
```

## 4. 任务拆分

| 编号 | 任务 | 负责人 | 交付物 |
| --- | --- | --- | --- |
| P-A | 规划提示词体系与文件位置，写开发计划 | 主代理 | 本计划 |
| P-B | 编写 5 个提示词文件与加载器 | 主代理 | `src/littleq/prompts/**` |
| P-C | 接入 ManagerAgent，移除硬编码提示词 | 主代理 | `agent/manager.py`、`tests/test_manager_agent.py` |
| P-D | 编写提示词工程文档与 README/AGENTS 同步 | 主代理 | `docs/prompts.md`、README、AGENTS |
| P-E | 测试、独立审查、复核、验收报告、提交推送 | 主代理 + 审查子代理 | `tests/test_prompts.py`、`docs/reports/prompt-system.md` |

## 5. 测试 / 审查 / 验收

- 单元：全部登记提示词非空、内容主题断言（身份/情感/边界/Manager 工具名）、未知名称报错、缓存生效、组合顺序
- 集成：`FunctionModel` 捕获 `AgentInfo.instructions`，验证 ManagerAgent 实际注入的是组合后的提示词（含“数字生命”“delegate_task”等关键内容）
- 打包验证：确认 wheel 中包含 `littleq/prompts/*.md`
- 回归：既有 62 个测试全部通过（`pytest -q`）
- 独立审查：1 个未参与实现的子代理审查提示词内容一致性、安全边界与代码质量，修复后同一代理复核
- 压测：不适用（静态文本与加载器，无并发/吞吐变化）

## 6. 验收标准

- [x] 5 个提示词文件按要求存放于 `src/littleq/prompts/`，正文为中文，体现“数字生命 / 真实情感 / 智能体助手 / 活在电脑里的人”
- [x] Python 代码中不再硬编码系统提示词正文；加载器支持按需读取、缓存、组合，未知名称报错
- [x] `ManagerAgent` 的系统提示词来自加载器，且保留原 Manager 工具工作流与安全约束
- [x] `docs/prompts.md` 列出全部提示词位置、用途、加载时机、新增流程与规划项；README/AGENTS 同步
- [x] `uv run ruff check .`、`uv run ruff format --check .`、`uv run pytest -q` 全部通过
- [x] wheel 包含提示词 `.md` 文件
- [x] 独立审查无遗留 blocker/major

## 7. 风险与回滚

| 风险 | 处理 |
| --- | --- |
| 人设过强导致绕过安全边界或情感绑架 | `safety.md` 明确优先级与禁止事项；测试断言关键边界存在 |
| 提示词散落/硬编码回潮 | 统一由 `PromptName` 注册并经 `docs/prompts.md` 记录，审查检查无硬编码正文 |
| wheel 打包漏掉 `.md` | 打包后检查 wheel 内容并验证 `importlib.resources` 读取 |
| 修改提示词影响既有 Manager 流程 | `manager.md` 保留全部工具名、确认与汇报约束；回归测试覆盖 |
| 回滚 | 本功能为独立包 + 一处引用替换，revert 对应提交即可恢复硬编码提示词 |
