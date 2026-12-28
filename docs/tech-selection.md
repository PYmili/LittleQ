# LittleQ 技术选型文档

> 适用仓库：`PYmili/LittleQ`（Python 后端 Agent）
> 状态：M0 基线 + M1 Manager Agent 核心 + 多 Agent 团队与基础工具 · 关键信息核实日期：2026-12-28
> 标注约定：**已核实** = 第 7 节列出可查来源；**待安装时确认** = 版本或行为需在 `uv sync` / 本机实测后固化；**待实测** = 有目标值但尚无本机数据。

## 1. 背景与项目边界

LittleQ 的目标是一个可语音唤醒、能调用工具完成任务、拥有长期记忆与模拟情感状态的个人 AI Agent：

- 语音唤醒：说出「小Q」即可唤醒并下达任务。
- 任务执行：通过工具调用（tool calling）完成本机/网络操作，危险操作需用户确认。
- 长期记忆：记住用户事实、画像与对话摘要，支持语义检索。
- 模拟情感：维护 mood / energy / affinity 状态，并影响回复语气（不参与安全决策）。

仓库边界（2026-12 调整后）：

| 仓库 | 职责 | 不负责 |
|---|---|---|
| `PYmili/LittleQ`（本仓库） | Python 后端 Agent：协议服务、LLM 编排、工具、记忆、语音、情感 | 界面渲染、窗口/托盘 |
| `PYmili/LittleQ-Desktop` | Electron + Vue 3 + TypeScript 桌面端，纯 UI | 业务逻辑、持有 LLM Key、工具执行 |

通信契约以 [`docs/protocol.md`](./protocol.md) 为唯一事实来源（protocol v1）：本机 WebSocket `ws://127.0.0.1:8765/ws?token=<auth_token>`，JSON 文本帧，`snake_case` 字段。本文不复述协议细节；新增事件类型必须同步更新 `docs/protocol.md`、Python `littleq.protocol` 与桌面端仓库的协议类型定义。

v1 非目标：多用户、云部署、账号体系、远程访问、移动端。

本机环境基线（已核实）：

- Windows 11；Node `v24.22.1`、pnpm `12.21.0`（桌面端用）。
- 系统默认 Python 3.14.10，本项目不用；项目锁定 uv 管理的 Python 3.12.16，uv `0.13.6`。

## 2. 总体架构

```text
┌────────────────────────────────────────────────────────────────────────────┐
│                Electron Desktop (LittleQ-Desktop) - UI only                │
│ Renderer: Vue 3 + TypeScript  |  Main: window, tray, backend, token        │
│ No business logic, no LLM keys; renders events from protocol v1            │
└────────────────────────────────────────────────────────────────────────────┘
                │ ws://127.0.0.1:8765/ws?token=...  (JSON text frames)
                v
┌────────────────────────────────────────────────────────────────────────────┐
│               Python Backend (this repo) - FastAPI + Uvicorn               │
│ GET /health        WS /ws?token=...  (auth fail -> close 4401)             │
│         |                                                                  │
│         v                                                                  │
│ SessionDispatcher  (serial per session_id, cancel, confirm tracking)       │
│         |                                                                  │
│         v                                                                  │
│ ManagerAgent  (pydantic-ai Agent: deps + tools + stream events)            │
│   ├─ AgentTeam      Emotion / Identity / Safety / Plan / Developer         │
│   │    ├─ Safety    auto-reviews confirm/dangerous tools (fail-closed)     │
│   │    └─ Developer file tools + run_command + chrome-devtools MCP         │
│   ├─ WorkerManager  CLI worker subprocess lifecycle (psutil kill tree)     │
│   │    └─ claude -p --output-format text --permission-mode acceptEdits     │
│   ├─ Tools          workers + analyze_emotion / consult_identity /         │
│   │                 safety_review / create_plan / delegate_developer       │
│   ├─ MemoryStore    SQLite WAL + sqlite-vec (facts/profile/summary)        │
│   ├─ EmotionEngine  mood / energy / affinity state machine -> prompt       │
│   └─ VoicePipeline  sounddevice -> silero-vad -> KWS -> ASR -> TTS         │
└────────────────────────────────────────────────────────────────────────────┘
                │
                v
┌────────────────────────────────────────────────────────────────────────────┐
│             Local data: LITTLEQ_DATA_DIR (default ~/.littleq)              │
│ littleq.db (WAL)  |  models/ (on-demand download)  |  logs/                │
└────────────────────────────────────────────────────────────────────────────┘
```

数据流：

- 文本链路：`chat` → SessionDispatcher（同 `session_id` 串行）→ Agent Loop → LLM 流式输出 → `token` / `emotion` / `tool_call` / `tool_result` / `done`。
- 工具链路：Agent Loop 解析 tool calls → 按权限执行 `safe`；`confirm` / `dangerous` 先发 `confirm_request`，收到 `confirm_response` 后决定执行或拒绝；全程以 `call_id` 关联。
- 语音链路（M3）：麦克风 → KWS 检测「小Q」→ `state(listening)` → VAD 切句 → SenseVoice ASR（`asr_partial` / `asr_final`）→ 复用同一 Agent Loop → TTS → 本机播放，期间 `state(speaking)`。
- LLM 为 OpenAI 兼容接口，`LITTLEQ_AI_BASE_URL` 可指向云端（如 `.env.example` 中的 DeepSeek）或本地 Ollama，切换不改业务代码。

## 3. 选型总表

表中版本为 2026-12-28 查询 PyPI / 本机工具所得的基线值。标注「规划」的组件尚未加入 `pyproject.toml`，将在对应里程碑引入；当前已安装依赖（fastapi、uvicorn、pydantic、pydantic-settings、pytest、httpx、ruff）的实际版本以 `uv.lock` 为准；未列出的子依赖以安装时解析为准（待安装时确认）。

| 层 | 选型 | 版本 / 来源 | 选择理由 |
|---|---|---|---|
| 语言与包管理 | Python 3.12 + uv | python 3.12.16、uv 0.13.6（本机已核实） | 音频/ML 与打包生态最稳；uv 管理解释器与锁文件，`requires-python` 锁 3.12 |
| Web 框架 | FastAPI + Uvicorn（standard 含 WebSocket） | fastapi 0.169.1、uvicorn 0.58.0（PyPI；Context7 已核实 WS/close/lifespan） | 原生 WebSocket、`close(code, reason)` 可发 4401、`Depends` 校验 query token、lifespan 管理模型/DB |
| 配置 | pydantic-settings | 2.16.4（Context7 + PyPI 已核实） | `SettingsConfigDict(env_prefix="LITTLEQ_", env_file=".env")`，类型校验，敏感值只走环境变量 |
| 协议校验 | Pydantic v2 | 2.14.4（PyPI 已核实） | 每个 `type` 一个模型；未知 `type` 回 `error`（`unsupported_message`），不关闭连接 |
| LLM 接入 | `openai` 官方 Python SDK（由 pydantic-ai 的 `openai` extra 引入；自定义 `base_url` 兼容云端/Ollama/vLLM） | openai 3.76.1（已安装，由 pydantic-ai-slim[openai] 引入） | 一套客户端覆盖云端与本地兼容接口；pydantic-ai 通过 `OpenAICompatibleProvider` 复用 |
| Agent 循环 | `pydantic-ai`（`pydantic-ai-slim[openai,mcp]`）：Agent、RunContext 依赖注入、流式事件、MCPToolset、FunctionModel 测试 | pydantic-ai-slim 2.84.0（已安装；Context7 核实 v2 API 与 MCP 客户端）；`[mcp]` 引入 fastmcp-slim 4.2.11 与 mcp 2.4.1（锁文件解析） | 轻量、类型化工具与参数校验、OpenAI 兼容 provider；协议事件映射、确认流与取消仍在 `ManagerAgent` 自研层精确控制 |
| 多 Agent 团队 | 自研 `AgentTeam`（pydantic-ai Agent + 结构化输出）：Manager 通过工具调度 Emotion / Identity / Safety / Plan / Developer | 与 prompt 系统、协议 v1 对齐 | 职责隔离、可测试（`FunctionModel` 驱动）、Safety 审查与用户确认双层门槛；避免引入额外编排框架 |
| Worker 编排 | 自研 `WorkerManager` + 本机 CLI 子进程（当前接入 `claude -p` 非交互模式） | psutil 7.2.2（已安装） | 小Q 是 Manager，只负责拆解/派发/等待/取消/汇总；Worker 在独立子进程运行，psutil 负责终止进程树与回收 |
| 工具系统 | pydantic-ai 工具 + 权限表（safe / confirm / dangerous）+ `call_id` 确认流 + Developer 文件/命令工具 + chrome-devtools MCP | 与 protocol v1 对齐；chrome-devtools-mcp 通过 `npx` stdio 启动（Context7 核实命令行参数） | 最小权限、可审计；Safety 审查在前、用户确认在后，权限由代码声明，不信任 LLM 自述；MCP 工具按只读/交互/危险分类 |
| 记忆 | SQLite（WAL）+ FTS5 trigram 文本检索（远期可加 sqlite-vec 向量检索） | sqlite3 标准库 + FTS5（本机 SQLite 3.53.1 已确认 `ENABLE_FTS5` 与 trigram 可用）；sqlite-vec 0.1.9 为后续规划 | 单文件、零服务；表层/深层/关联同库事务；中文 3 字滑窗 OR + 短查询 LIKE 回落；向量 KNN 留待后续 |
| 语音输入 | sherpa-onnx（KWS + SenseVoice ASR ONNX）、silero-vad、sounddevice | sherpa-onnx 2.0.4、silero-vad 6.3、sounddevice 0.5.6（PyPI；Tavily 已核实方案现状；规划，M3 加入依赖） | 纯 CPU/ONNX 本地实时；KWS 开放词表可自定义「小Q」；VAD 判断句尾；模型按需下载 |
| TTS | MVP：edge-tts；后续可选 CosyVoice / GPT-SoVITS | edge-tts 7.4.3（PyPI；Tavily 已核实；规划，M3 加入依赖） | MVP 免本地模型下载（需联网）；edge-tts 为非官方在线接口，抽象 `TTSEngine` 便于替换 |
| 情感 | 确定性状态机：`mood`（calm/happy/curious/focused/concerned）、`energy`、`affinity` ∈ [0,1] | 与 protocol v1 的 `emotion` 事件对齐 | 可测试、可解释；注入 system prompt，不参与任何权限或安全判定 |
| 日志 | stdlib `logging`（当前 stderr StreamHandler + 格式化器；`TokenRedactingFilter` 脱敏 token；滚动文件/结构化 kv 为后续规划） | 设计决策 | 零额外依赖，与 Uvicorn 日志衔接；token/密钥脱敏 |
| 测试与质量 | pytest + httpx、ruff、可选 pyright | pytest 9.2.0、httpx 0.29.0、ruff 0.17.8、pyright 1.1.414（PyPI 已核实；pyright 为可选，当前未安装） | 协议层与 Agent 循环单测；TestClient 做 WS 端到端；ruff 统一格式与 lint |
| 打包 | PyInstaller（后期，`--onedir`） | pyinstaller 6.22.3（PyPI 已核实；规划，发行期） | 免装 Python；排除 torch/CUDA，模型外置按需下载 |

## 4. 关键决策与放弃的备选

### 4.1 为什么不继续 Java / Spring AI

原仓库基于 Spring Boot 3.5 + Spring AI 1.1，已整体清空。转向 Python 的原因是目标形态变化：本项目的难点从「调用云端大模型」变成了本地语音（KWS / VAD / ASR / TTS）、ONNX 推理、向量检索与 Agent 工具循环，这些能力的一手生态都在 Python。Java 做本地音频 ML 要么依赖 JNI/子进程，要么额外维护一套 Python 服务；桌面端已经是 Electron + TypeScript，后端用 WebSocket 解耦后，Java 只剩历史包袱。Spring AI 的强项是云端模型统一抽象，对本地语音与协议级流式控制帮助有限。

### 4.2 为什么选 pydantic-ai 而不是 LangChain / LangGraph

小Q 的定位是 Manager：自己不直接做复杂任务，而是通过工具管理本机 CLI Agent Worker 完成任务。需要的是「类型化工具 + 依赖注入 + 流式事件 + 可测试」，不需要 LangChain/LangGraph 那样完整的工作流图、记忆/检索链与大量传递依赖。

- **选 `pydantic-ai-slim[openai]`**：轻量（slim 包 + openai extra）、工具参数由类型/Pydantic 校验、`RunContext` 注入 `WorkerManager` 与确认回调、`run_stream_events` 提供文本增量与工具调用/结果事件、`FunctionModel` 可在不访问真实模型的情况下做确定性测试；通过 `OpenAICompatibleProvider` 复用现有 `LITTLEQ_AI_BASE_URL` / `LITTLEQ_AI_MODEL` 配置。
- **编排仍自研**：`WorkerManager`（子进程生命周期、超时、取消、并发上限、输出截断）、工具权限表、`confirm_request` 挂起与 `cancel` 中断、协议事件映射都在本仓库 `agent/manager.py` 与 `workers/manager.py` 中实现，保持对协议事件时序的完全控制。
- **放弃 LangChain/LangGraph 起步**：重依赖、抽象层让「挂起等待用户确认」「单会话取消」与协议事件精确映射变别扭；当未来出现多 Worker 复杂分支工作流或评测需求时再评估 LangGraph。
- **放弃纯手写循环**：模型流式事件、工具调用参数增量解析、多轮 tool-return 循环由 pydantic-ai 承担更稳妥，业务侧只保留薄映射层。
- **多 Agent 采用 pydantic-ai 嵌套 `Agent`**：Manager 的工具直接调用子 Agent（结构化输出用 Pydantic 模型约束），不引入 LangGraph 等额外编排依赖；需要安全审查的动作统一走 `authorize_tool_call` 门禁（Safety 审查 → 用户确认）。嵌套工具事件通过 `ManagerAgent` 事件通道实时映射为协议 v1 事件，`call_id` 加 `<父>:<子>` 前缀。
- **chrome-devtools MCP 用 `pydantic-ai` 的 `MCPToolset` + FastMCP stdio 传输**：随 `[mcp]` extra 引入轻量客户端，默认通过 `npx -y chrome-devtools-mcp@latest --headless --isolated` 启动，可由 `LITTLEQ_CHROME_DEVTOOLS_MCP_*` 关闭或改命令/参数；启动失败不影响其他工具。

### 4.3 为什么用 SQLite + sqlite-vec，而不是 Chroma / Qdrant

单用户、本机、记忆条数在万级以内。SQLite 的 WAL 模式满足读写并发，事实/画像/摘要/会话与向量在同一文件里，备份就是拷一个文件，不需要额外进程、端口和运维。sqlite-vec 以 `vec0` 虚表提供 KNN（支持 `distance_metric=cosine`），Python 侧 `sqlite_vec.load(db)` 即可加载（已核实）。Chroma、Qdrant 更适合多用户、大规模或千万级向量，MVP 阶段只会增加启动与打包复杂度。MemoryStore 保留接口边界，数据量增长后可迁移。

### 4.4 为什么语音不用 torch 重型模型，也不用 Java

- KWS：sherpa-onnx 的 Zipformer 3.3M 中文 KWS 模型仅约数 MB 到十几 MB，开放词表，运行时传拼音 token 序列即可检测「小Q」（Tavily 调研已核实）。
- ASR：SenseVoice-Small ONNX 支持中英日韩粤，int8 约 234MB、可 CPU 推理（第三方实测数据，待本机实测）；Whisper 等更大且首字延迟高。
- VAD：silero-vad 轻量，判断「说完没有」比静音计时可靠。
- 重型 torch 方案（CosyVoice、GPT-SoVITS）动辄数 GB 依赖并常需 GPU，放到后续作为可选 TTS；Java 侧接入同一套 ONNX 语音模型需要 JNI 或子进程桥接，成本不划算。

### 4.5 为什么锁 Python 3.12

系统默认的 3.14.10 过新。锁定 uv 管理的 3.12.16（`requires-python = ">=3.12,<3.13"`）是保守选择：音频与打包周边（numpy、sounddevice、silero-vad、PyInstaller hook，以及后续可能接入的 torch 系 TTS）在 3.12 上最成熟。需要如实说明：截至 2026-12-28，onnxruntime 1.32.0 与 sherpa-onnx 2.0.4 均已发布 Windows `cp314-win_amd64` wheel（已核实），因此 3.12 是降低整体风险的默认值而非硬性阻塞；后续若全链路依赖就绪，可在 M4 之后统一评估升级，期间不切换。

## 5. 风险与对策

| 风险 | 对策 |
|---|---|
| Python 打包体积与冷启动 | 发行阶段用 PyInstaller `--onedir`；排除 torch/CUDA 等未用模块；KWS/ASR/VAD/TTS 与 sqlite-vec 懒加载；模型不进安装包；无语音模式下后端可独立启动 |
| 端到端语音延迟 | 见下方延迟预算；音频分帧流式处理，ASR 最终结果一确定立即请求 LLM，回复按句切分流式送 TTS；M3 记录实测分布并校准 |
| 工具执行安全 | 仅监听回环地址（`LITTLEQ_HOST` 仅允许 `127.0.0.1` / `::1` / `localhost`）；`LITTLEQ_AUTH_TOKEN` 未配置时每次启动随机生成，校验失败以 `4401` 断开；关闭 `uvicorn.access` 访问日志并用过滤器对所有日志脱敏；`confirm` / `dangerous` 必须经 Safety Agent 审查（未注入、拒绝或异常均 fail-closed）与 `confirm_response` 批准；`delegate_task` 未确认不启动 Worker，任务绑定 `session_id`，`cancel`/断线/应用关闭会终止该会话运行中的 Worker 进程树；Worker 与 `run_command` 子进程剔除 `LITTLEQ_*` 与 GitHub token 环境变量（大小写不敏感），命令流式有界输出、带超时与进程树终止；Developer 的 `read_file` / `list_directory` 仅限当前工作区并有界读取/截断，`write_file` 确认中展示绝对路径（写/命令暂无目录白名单）；chrome-devtools MCP 交互工具默认 confirm、未知工具默认 confirm、`evaluate_script`/`upload_file` 为 dangerous，启动失败降级隐藏浏览器工具不影响本地工具；工具参数经 Pydantic 校验；Claude Worker 默认 `--permission-mode acceptEdits`、`--permission-prompts none`（硬编码）、`--max-budget-usd 5`（权限模式与预算可配置）；情感状态不参与权限与安全判定 |
| 云端 LLM 成本 | 聊天历史按窗口裁剪 + 摘要压缩（当前会话历史暂存内存且未裁剪，长期记忆独立持久化）；子 Agent 仅在 Manager 调用对应工具时发起模型请求，Safety 审查仅针对敏感操作；每轮自动复盘调用一次 Memory Agent（共享请求上限，预算不足时跳过）；浅层检索只注入 top-k 表层记忆；记录 token 用量并设上限；Claude Worker 默认 `--max-budget-usd 5`；`LITTLEQ_AI_BASE_URL` 可切到本地 Ollama 作为离线/省钱备选 |
| 模型文件体积与分发 | 模型清单（名称、大小、SHA256）写入配置，首次启用语音时下载到 `LITTLEQ_DATA_DIR/models/`；不提交 git，CI 不下载大模型；缺失时自动退回纯文本模式 |
| edge-tts 非官方接口可能失效 | 仅作 MVP；定义 `TTSEngine` 接口，失效时降级为本地 CosyVoice/GPT-SoVITS 或仅文本输出 |
| 语音通道与协议 v1 的空白 | protocol v1 只定义了 `asr_partial` / `asr_final` / `state` 等事件，未定义音频帧。倾向由 Python 侧用 sounddevice 直接采集与播放，协议只传事件与文本（与 v1 现状一致）；若改由 Electron 采集/播放，须先在 `docs/protocol.md` 新增事件并三处同步（待确认） |
| 模型工具调用兼容性 | `.env.example` 默认指向 DeepSeek；目标模型流式 tool_calls 的字段兼容性在 M1 用真实请求验证（待安装时确认） |

端到端语音延迟预算（目标值，M3 实测校准）：

| 环节 | 预算 | 说明 |
|---|---|---|
| 唤醒（KWS 命中到反馈） | <300ms | Zipformer 3.3M KWS，CPU 推理；第三方实测为百毫秒级，待本机实测 |
| 句尾判定（VAD） | 300–500ms 静音 | silero-vad，阈值可调 |
| ASR 出最终文本 | <500ms | SenseVoice-Small ONNX int8，待本机实测 |
| LLM 首个 token | 0.5–1.5s | 取决于云端网络与模型；本地 Ollama 取决于显卡 |
| TTS 首包 | <300ms（本地）/ 网络往返（edge-tts） | MVP 用 edge-tts，M3 记录实测 |
| 用户说完到首包音频 | <2s | 以上预算需通过流式与按句切分达成；云端首 token 是最大不确定项 |

## 6. 分阶段路线图

| 阶段 | 内容 | 验收标准（一句话） |
|---|---|---|
| M0 骨架 [已完成] | FastAPI + Uvicorn、WS 握手与 `ready`、`ping`/`pong`、token 校验 `4401`、`GET /health`、配置加载、SQLite 占位、工具权限枚举与情感模型占位、协议 Pydantic 模型 | 正确 token 连接即收到 `ready` 且 `ping` 得 `pong`，错误 token 被 `4401` 关闭，未知 `type` 回 `unsupported_message` 且连接不断 |
| M1 Agent 内核与权限 [已完成] | ManagerAgent（pydantic-ai）、本机 `claude` CLI Worker 子进程编排（派发/等待/查询/取消/超时）、`delegate_task` 确认流、`cancel` | 一次文本对话流式结束于 `done`，未确认的 `delegate_task` 绝不启动 Worker，`cancel` 能中断挂起或运行中的轮次并回到 `idle` |
| M1.5 多 Agent 团队与基础工具 [已完成] | Emotion / Identity / Safety / Plan / Developer 子 Agent、Safety 审查 + 用户确认双层门槛、Developer 文件/命令工具、chrome-devtools MCP、网页端 Agent 团队面板 | Manager 通过工具调度子 Agent，敏感操作在 Safety 审查与用户确认后才执行，嵌套工具事件按序送达且不破坏协议 v1 |
| M2 记忆 [文本部分已完成；向量检索后续] | 独立 SQLite 长期记忆库（表层/深层/关联、FTS5 检索）、Memory Agent 增删改查、任务前浅层检索、卡壳深度检索、任务后自动复盘、网页端管理界面与 Bearer 鉴权 HTTP API | 重启后仍能检索到已存记忆并注入下一轮提示词；记忆管理界面可增删改查与关联；自动复盘不破坏已完成轮次 |
| M3 语音 | KWS「小Q」、silero-vad、SenseVoice ASR、edge-tts 播放、`asr_partial` / `asr_final` 与状态流转 | 语音说「小Q」唤醒后完成一次任务并语音回放，本机实测唤醒 <300ms、首包音频 <2s 并留档数据 |
| M4 情感与主动性 | 情感状态机随事件更新并注入提示词；可选主动提醒/空闲问候（可配置关闭） | `emotion` 事件随交互变化并改变回复语气，主动行为可关闭且不影响任何权限判定 |

## 7. 参考来源

Context7 查到的库 ID（均已核实对应 API）：

- `/websites/fastapi_tiangolo` — WebSocket query token 校验（`Query` + `WebSocketException`）、`WebSocket.close(code, reason)`、`lifespan` 异步上下文管理。
  <https://fastapi.tiangolo.com/advanced/websockets/> · <https://fastapi.tiangolo.com/reference/websockets/> · <https://fastapi.tiangolo.com/advanced/lifespan/>
- `/pydantic/pydantic-settings` — `BaseSettings` + `SettingsConfigDict(env_prefix=..., env_file=...)` 与配置源优先级。
  <https://github.com/pydantic/pydantic-settings>
- `/openai/openai-python` — `AsyncOpenAI` 自定义 `base_url`、流式 chat completions、`chat.completions.stream()` 的 `content.delta` / `tool_calls.function.arguments.*` 事件与 `pydantic_function_tool`。
  <https://github.com/openai/openai-python/blob/main/helpers.md>
- `/asg017/sqlite-vec` — `sqlite_vec.load(db)`、`vec0` 虚表、KNN `match ... and k = 10`、`distance_metric=cosine`（后续向量检索规划）。
  <https://github.com/asg017/sqlite-vec/blob/main/site/using/python.md> · <https://github.com/asg017/sqlite-vec/blob/main/site/features/knn.md>
- `/pydantic/pydantic-ai` — v2 `MCPToolset`（stdio 传输、`process_tool_call` 钩子、`async with agent` 生命周期、`[mcp]` extra）、多 Agent 委托（`Agent.run` 子 Agent、`usage=ctx.usage`、结构化 `output_type`、`FunctionModel` 测试）。
  <https://github.com/pydantic/pydantic-ai/blob/main/docs/mcp/client.md> · <https://github.com/pydantic/pydantic-ai/blob/main/docs/multi-agent-applications.md> · <https://github.com/pydantic/pydantic-ai/blob/main/docs/testing.md>
- `/chromedevtools/chrome-devtools-mcp` — 通过 `npx chrome-devtools-mcp@latest` 启动，`--headless`、`--isolated`、`--channel` 等 CLI 参数。
  <https://github.com/chromedevtools/chrome-devtools-mcp/blob/main/docs/configuration.md>

Tavily 调研（2026-12-28）：

- sherpa-onnx KWS / SenseVoice 现状：KWS 为开放词表、中文拼音 token，3.3M Zipformer；SenseVoice-Small 覆盖中英日韩粤、可 int8 ONNX CPU 推理。
  <https://www.specenvoy.com/blog/whats-inside-starlingtype/under-the-hood> · <https://juejin.cn/post/7699673660089434152> · <https://xuqi2024.github.io/2026/10/05/2026-10-05-audio-07-sherpa-kws> · <https://xuqi2024.github.io/2026/10/06/2026-10-06-audio-09-sensevoice>
- 本地 TTS 对比：CosyVoice 流式与指令控制（第三方实测首包约 150ms）、GPT-SoVITS 少样本克隆，推理通常需 4–6GB 显存；edge-tts 免 Key 但为非官方在线接口，存在失效风险。
  <https://zhchxiao123.github.io/posts/cosyvoice3-deployment-guide> · <https://biegao.ai/cosyvoice-vs-gpt-sovits-chinese-voice-cloning-license-vram> · <https://www.hcit.com.cn/guides/local-tts-guide> · <https://freeapihub.com/blog/best-free-text-to-speech-apis>
- wheel 兼容性：onnxruntime 1.32.0 与 sherpa-onnx 2.0.4 均提供 Windows x64 CPython 3.12 与 3.14 wheel。
  <https://pypi.org/project/onnxruntime> · <https://pypi.org/project/sherpa-onnx> · <https://wheelcompat.fyi/package/sherpa-onnx>

版本查询：PyPI JSON API（`https://pypi.org/pypi/<package>/json`，查询日期 2026-12-28）与本机 `uv` / `node` / `pnpm` 命令输出。

未核实 / 待确认项汇总：第三方实测的模型体积与延迟数字（SenseVoice 约 234MB、CosyVoice 首包约 150ms、KWS 百毫秒级）为待本机实测；DeepSeek 等目标模型流式 tool_calls 兼容性待 M1 实测；语音音频通道归属（Python 直接声卡 vs Electron 音频帧）待确认。
