# LittleQ 文档中心

本文档中心整理 LittleQ Python 后端（Agent 大脑）的**当前有效文档**，区分系统设计、接口契约、开发指南与历史计划/验收记录。

> 仓库边界：本仓库只包含 Python 后端与内置轻量网页端（`/ui/`）；Electron 桌面端在独立的 [LittleQ-Desktop](https://github.com/PYmili/LittleQ-Desktop) 仓库，通过本机 WebSocket 协议 v1 通信。桌面端 UI/Electron 代码不进入本仓库。

## 按角色阅读

| 读者 / 目标 | 建议阅读顺序 |
| --- | --- |
| 第一次了解项目 | [README.md](../README.md) → [architecture.md](./architecture.md) → [tech-selection.md](./tech-selection.md) |
| 对接后端 / 桌面端 / 客户端 | [protocol.md](./protocol.md) → [interfaces.md](./interfaces.md)（运行时、配置、工具权限） |
| 扩展 Agent / 工具 / Worker / 提示词 | [architecture.md](./architecture.md) → [interfaces.md](./interfaces.md) → [development.md](./development.md) → [prompts.md](./prompts.md) |
| 跑测试、排查问题、提交变更 | [development.md](./development.md) · [AGENTS.md](../AGENTS.md) |
| 查看历史决策与验收证据 | [plans/](./plans/) 与 [reports/](./reports/)（历史快照，按提交时点阅读） |

## 当前有效文档

| 文档 | 内容 | 何时需要更新 |
| --- | --- | --- |
| [README.md](../README.md) | 项目简介、快速开始、运行与配置摘要、目录结构 | 启动方式、依赖、对外能力变化时 |
| [AGENTS.md](../AGENTS.md) | 给 AI 编码代理的项目约定、安全红线、测试规范 | 协作约定、安全边界变化时 |
| [architecture.md](./architecture.md) | **系统设计**：组件职责、生命周期、对话/事件流、多 Agent 编排、安全模型、数据与前端架构、已知限制 | 组件边界、并发/事件模型、安全设计变化时 |
| [interfaces.md](./interfaces.md) | **接口参考**：HTTP/WS/CLI 运行时接口、配置项、工具与权限契约、内部 Python 接口、Worker/MCP 接口、错误与状态 | 新增/修改工具、配置、公开类/函数签名、事件映射时 |
| [protocol.md](./protocol.md) | WebSocket 通信协议 v1（与桌面端的唯一契约） | 任何协议消息/字段/时序变化时（必须同步 `protocol.py`、桌面端类型、测试） |
| [prompts.md](./prompts.md) | 提示词文件地图、加载/组合 API、各 Agent 注入点与新增流程 | 新增/修改 `.md` 提示词或 Agent 组合顺序时 |
| [tech-selection.md](./tech-selection.md) | 技术选型理由、备选方案、风险与路线图（M0–M4） | 引入/替换依赖、架构选型变化时 |
| [development.md](./development.md) | 本地开发、测试、浏览器调试、扩展步骤与提交流程 | 开发命令、测试约定、工具链变化时 |
| `docs/reports/assets/` | 验收截图资产（网页端桌面/移动/确认弹窗等） | 对应 UI 验收更新时 |
| [.env.example](../.env.example) | 环境变量模板 | 新增/删除配置项时 |

## 历史计划与验收记录

`docs/plans/` 与 `docs/reports/` 保留每次功能交付的计划与验收证据。它们描述**当时版本**，可能与当前实现存在差异（例如早期计划中的 `LITTLEQ_AGENT_MODE` 已在 PR #5 移除，网页端初版排版已被 PR #6 重设计）；当前行为以本页列出的有效文档与代码为准。

| 计划 / 报告 | 状态 | 摘要 |
| --- | --- | --- |
| [python-agent-init](plans/python-agent-init.md) / [报告](reports/python-agent-init.md) | 已合并 | 项目初始化：FastAPI、WS 协议 v1、模块骨架 |
| [manager-agent](plans/manager-agent.md) / [报告](reports/manager-agent.md) | 已合并（PR #1） | ManagerAgent（pydantic-ai）与本地 CLI Worker 编排、确认流 |
| [prompt-system](plans/prompt-system.md) / [报告](reports/prompt-system.md) | 已合并（PR #2） | 独立提示词文件体系与数字生命人设 |
| [web-ui](plans/web-ui.md) / [报告](reports/web-ui.md) | 已合并（PR #3） | 轻量网页端初版 |
| [multi-agent-orchestration](plans/multi-agent-orchestration.md) / [报告](reports/multi-agent-orchestration.md) | 已合并（PR #4） | 多 Agent 团队、Safety 审查 + 用户确认、文件/命令工具、chrome-devtools MCP |
| [remove-agent-mode](plans/remove-agent-mode.md) / [报告](reports/remove-agent-mode.md) | 已合并（PR #5） | 移除 Agent Mode / 占位模式；Manager 始终作为大脑 |
| [web-layout-redesign](plans/web-layout-redesign.md) / [报告](reports/web-layout-redesign.md) | 已合并（PR #6） | 网页端三栏工作台、平板抽屉、手机视图切换 |
| [agent-usage-limits](plans/agent-usage-limits.md) / [报告](reports/agent-usage-limits.md) | 已合并（PR #7） | 配置 Agent 模型请求上限（默认 120）与命中兜底：共享预算、保留历史续跑、Safety fail-closed |
| [memory-system](plans/memory-system.md) / [报告](reports/memory-system.md) | 已合并（PR #8，merge `ec94799`） | 独立 SQLite 长期记忆子系统：表层/深层分层、Memory Agent 增删改查、浅/深检索、任务后自动复盘、记忆管理界面 |

## 文档维护约定

- **单一事实来源**：协议以 `docs/protocol.md` + `src/littleq/protocol.py` 为准；配置以 `src/littleq/config.py` + `docs/interfaces.md` + `.env.example` 为准；提示词以 `src/littleq/prompts/*.md` + `docs/prompts.md` 为准。
- **变更同步**：
  - 协议事件/字段变化 → `docs/protocol.md`、`src/littleq/protocol.py`、桌面端协议类型、相关测试，并检查 `interfaces.md` 示例。
  - 配置项变化 → `src/littleq/config.py`、`.env.example`、`README.md`、`docs/interfaces.md`、相关测试。
  - 工具/权限变化 → 代码权限表、`README.md`、`docs/interfaces.md`、安全相关测试、必要时 `docs/architecture.md`。
  - 提示词/Agent 组合变化 → `docs/prompts.md`、`src/littleq/prompts/__init__.py`、`tests/test_prompts.py`。
  - 依赖/选型变化 → `docs/tech-selection.md`、`pyproject.toml`、`uv.lock`。
- **不伪造验证**：文档中的数字（测试数、视口、性能）必须来自实际命令或验收报告；未验证项明确写“未验证/限制”。
- **历史不改写**：计划/报告作为交付快照保留原貌；新决策写入新的计划/报告并更新本页状态。
