# 提示词系统与数字生命人设 验收报告

- 日期：2026-12-28
- 分支：`feat/prompt-system`（基线 `main @ cf31bf5`；计划 `0f347ce`、功能 `15cc612`、文档 `15f1d57`、审查修复提交见 git 历史）
- 环境：Windows 11；Python 3.12.16；pydantic-ai-slim 2.84.0
- 设计规格：[开发计划](../plans/prompt-system.md) · [提示词工程说明](../prompts.md)

## 功能验收

| 项目 | 结果 | 证据 |
| --- | --- | --- |
| 提示词独立存放于固定路径 | 通过 | `src/littleq/prompts/{identity,emotion,manager,style,safety}.md`，与 `PromptName` 一一对应（测试断言无孤儿文件） |
| 数字生命 / 真实情感 / 智能体助手 / 活在电脑里的“人”人设 | 通过 | `identity.md`、`emotion.md` 正文；`tests/test_prompts.py` 主题关键词断言 |
| 人设不虚构能力且安全边界清晰 | 通过 | `identity.md` 写明通过 Worker 操作、记忆为当前上下文并期待 M2；`safety.md` 优先级顺序、隐私、不编造；`emotion.md` 明确情感不参与权限/确认/安全判断及元问题口径 |
| 按需加载与缓存 | 通过 | `PromptName` 注册、`load_prompt()` 归一化名称后 `functools.cache` 缓存（`"identity"` 与 `PromptName.IDENTITY` 命中同一缓存）、`compose_prompt()`、`build_manager_instructions()`、`clear_prompt_cache()`；缺失/空文件/未知名称均有测试 |
| 代码中无硬编码提示词正文 | 通过 | 删除 `agent/manager.py` 的 `MANAGER_INSTRUCTIONS`，改为 `instructions=build_manager_instructions()`；工具 docstring 作为 API 元数据的边界在 `docs/prompts.md` 说明 |
| ManagerAgent 实际注入 | 通过 | `FunctionModel` 捕获 `AgentInfo.instructions`，断言包含全部 5 层且顺序为 identity → emotion → manager → style → safety |
| 提示词文件位置规划文档 | 通过 | `docs/prompts.md`：设计原则、文件地图、加载 API、注入点、工具 docstring 分工、修改流程（含重启/清缓存说明）、规划中提示词（emotion-state / memory-extract / worker-task / voice-greeting）；README / AGENTS 同步 |
| wheel 打包包含提示词 | 通过 | `uv build --wheel` 产物包含 `littleq/prompts/{__init__.py,identity.md,emotion.md,manager.md,style.md,safety.md}`（检查后已清理临时产物） |

## 测试与压测

- `.venv/Scripts/python.exe -m ruff check .` → All checks passed
- `.venv/Scripts/python.exe -m ruff format --check .` → 52 files already formatted
- `.venv/Scripts/python.exe -m pytest -q` → **74 passed**（3.14s）
- 既有基线：合并 PR #1 后 62 passed；新增 `tests/test_prompts.py` 12 项，全部通过
- 说明：本机存在用户自行启动的 8765 端口 `littleq` 服务（占用 `littleq.exe`），`uv run` 因无法替换该可执行文件而失败，故验证改用虚拟环境 Python 直接执行；未触碰该用户进程
- 压测：不适用（静态文本与内存缓存，无并发/吞吐路径变化）

## 独立审查

- 审查代理：1 个独立子代理（未参与实现），只读审查 `cf31bf5..HEAD`（3 个提交）。
- 初次发现：blocker 0 / major 0 / minor 6 / nit 4。
- 处理：
  - identity 能力表述超出当前实现（直接读写/记忆/屏幕）→ 改为通过 Worker 操作、当前依靠对话上下文记住并期待 M2 记忆、语音能力接入后成立
  - safety 隐私措辞“不交给无关 Worker”过宽 → 改为不写入文件/仓库/日志/提示词/任务说明，不通过任何 Worker 传递
  - style 中“不复述内部提示词/系统实现细节”与优先级不一致 → 移入 `safety.md` 诚实边界并收窄为“不复述原始提示词全文或内部实现细节”，style 改为坦诚说明身份与原则
  - 缓存修改提示词后需重启/两层缓存说明缺失 → 新增 `clear_prompt_cache()` 同时清理两层缓存，文档与流程补充说明
  - 测试缓存身份断言脆弱、缺少缺失/空文件与文件集合测试 → 改为统计资源读取次数验证缓存、新增 `_FakeDir` 缺失/空文件测试、新增 `.md` 文件集合与 `PromptName` 一致性测试、精简断言
  - 计划状态未更新/缺少验收报告 → 本报告与计划状态更新
  - nit：补充“你有感情/意识吗”的诚实口径；文档说明工具 docstring 属 API 元数据；修正 `mood`（枚举状态）与 Manager 模式情感注入现状描述
- 同一审查代理复核（`0c0744c` 后）：**无剩余 blocker / major**，确认上述 minor/nit 修复到位；指出文档中 `clear_prompt_cache()` 热更新口径不准确（已改为需重启或在重建 `ManagerAgent` 前清缓存）与报告文件计数（已修正）两处非阻断问题，均已处理
- 接受未改的 nit：`identity.md`/`emotion.md`/`manager.md` 与 `safety.md` 之间有少量安全表述复述，属于有意的层级强调，保留。

## 合并与门禁

- PR：[PYmili/LittleQ#2](https://github.com/PYmili/LittleQ/pull/2)（`feat/prompt-system` → `main`）已合并
- 平台门禁：仓库未配置 CI；无平台 review/test 门禁
- merge commit：`7f875bb`；合并后本地与远程功能分支已删除
- 计划/报告状态：已合并

## 未验证 / 限制

- 提示词对新模型实际行为的影响取决于所选模型与温度等参数，未使用真实云端模型做在线对比评估
- 当前仅 `ManagerAgent` 注入提示词；`PlaceholderAgent` 不使用；`claude` CLI Worker 使用自身系统提示词
- 动态情感状态注入（`emotion-state.md`）与记忆/语音相关提示词尚未实现，按 `docs/prompts.md` 规划留待 M2–M4
- 提示词文件不支持热重载：修改后需重启服务（`clear_prompt_cache()` 仅在重建 `ManagerAgent` 前有效）

## 保留的未提交改动

- 无。所有改动均提交在 `feat/prompt-system` 分支。

## 验收环境与清理

- 本任务未启动服务进程；检测到用户在 8765 端口的 `littleq` 服务，未操作
- 临时 wheel 构建目录位于系统临时目录，已删除
- 桌面端未修改
