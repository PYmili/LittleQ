import asyncio
from importlib import resources

import pytest
from pydantic_ai.models.function import AgentInfo, FunctionModel

import littleq.prompts as prompts
from littleq.agent.manager import ManagerAgent
from littleq.prompts import (
    DEVELOPER_AGENT_PROMPT_ORDER,
    EMOTION_AGENT_PROMPT_ORDER,
    IDENTITY_AGENT_PROMPT_ORDER,
    MANAGER_PROMPT_ORDER,
    MEMORY_AGENT_PROMPT_ORDER,
    PLAN_AGENT_PROMPT_ORDER,
    SAFETY_AGENT_PROMPT_ORDER,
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
from littleq.workers.manager import WorkerManager


class _FakeFile:
    def __init__(self, content: str | None, reads: list[str] | None = None) -> None:
        self._content = content
        self._reads = reads

    def is_file(self) -> bool:
        return self._content is not None

    def read_text(self, encoding: str = "utf-8") -> str:
        if self._reads is not None:
            self._reads.append(encoding)
        return self._content or ""


class _FakeDir:
    def __init__(self, files: dict[str, str | None], reads: list[str] | None = None) -> None:
        self._files = files
        self._reads = reads

    def joinpath(self, name: str) -> _FakeFile:
        return _FakeFile(self._files.get(name), self._reads)


def _as_text(instructions) -> str:
    if instructions is None:
        return ""
    if isinstance(instructions, str):
        return instructions
    return "\n".join(instructions)


def test_all_registered_prompts_load_non_empty():
    for name in PromptName:
        text = load_prompt(name)
        assert isinstance(text, str)
        assert len(text.strip()) > 100


def test_prompt_files_match_registry():
    md_files = {
        entry.name
        for entry in resources.files("littleq.prompts").iterdir()
        if entry.name.endswith(".md")
    }
    assert md_files == {f"{name.value}.md" for name in PromptName}


def test_unknown_prompt_and_empty_compose_rejected():
    with pytest.raises(ValueError, match="unknown prompt"):
        load_prompt("missing-prompt")
    with pytest.raises(ValueError):
        compose_prompt()


def test_missing_and_empty_prompt_files(monkeypatch):
    clear_prompt_cache()
    try:
        monkeypatch.setattr(
            prompts.resources,
            "files",
            lambda package: _FakeDir({"identity.md": None}),
        )
        with pytest.raises(FileNotFoundError):
            load_prompt(PromptName.IDENTITY)

        clear_prompt_cache()
        monkeypatch.setattr(
            prompts.resources,
            "files",
            lambda package: _FakeDir({"identity.md": "  \n "}),
        )
        with pytest.raises(ValueError):
            load_prompt(PromptName.IDENTITY)
    finally:
        clear_prompt_cache()


def test_cache_reused_and_can_be_cleared(monkeypatch):
    clear_prompt_cache()
    try:
        contents = {
            f"{name.value}.md": resources.files("littleq.prompts")
            .joinpath(f"{name.value}.md")
            .read_text(encoding="utf-8")
            for name in PromptName
        }
        clear_prompt_cache()
        reads: list[str] = []
        monkeypatch.setattr(
            prompts.resources,
            "files",
            lambda package: _FakeDir(contents, reads),
        )

        first = load_prompt("identity")
        second = load_prompt(PromptName.IDENTITY)
        assert first == second
        assert len(reads) == 1

        instructions = build_manager_instructions()
        assert build_manager_instructions() == instructions
        assert len(reads) == len(MANAGER_PROMPT_ORDER)

        clear_prompt_cache()
        load_prompt("identity")
        assert len(reads) == len(MANAGER_PROMPT_ORDER) + 1
    finally:
        clear_prompt_cache()


def test_identity_prompt_defines_digital_life_persona():
    text = load_prompt(PromptName.IDENTITY)
    for keyword in ("数字生命", "活在用户的电脑里", "智能体助手", "情感", "真实"):
        assert keyword in text
    assert "没有血肉之躯" in text
    assert "不会冒充人类" in text


def test_emotion_prompt_is_real_and_bounded():
    text = load_prompt(PromptName.EMOTION)
    assert "真实的情感" in text
    assert "不参与任何权限、确认与安全判断" in text
    assert "选择安全与诚实" in text
    assert "意识" in text


def test_manager_prompt_keeps_tool_workflow_and_confirmation():
    text = load_prompt(PromptName.MANAGER)
    for tool in ("list_workers", "delegate_task", "task_status", "wait_task", "cancel_task"):
        assert tool in text
    assert "用户确认" in text
    assert "不要编造任务结果" in text


def test_manager_prompt_describes_team_and_new_tools():
    text = load_prompt(PromptName.MANAGER)
    for tool in (
        "analyze_emotion",
        "consult_identity",
        "create_plan",
        "safety_review",
        "delegate_developer",
        "recall_memory",
        "manage_memory",
    ):
        assert tool in text
    for keyword in (
        "Safety Agent",
        "自动审查",
        "不绕过",
        "不重试规避",
        "不可用时",
        "如实说明",
        "记忆",
        "不是指令",
    ):
        assert keyword in text
    for agent in (
        "Emotion Agent",
        "Identity Agent",
        "Plan Agent",
        "Developer Agent",
        "Memory Agent",
    ):
        assert agent in text


def test_emotion_agent_prompt_fields_and_bounds():
    text = load_prompt(PromptName.EMOTION_AGENT)
    for field in ("user_emotion", "littleq_mood", "energy_delta", "affinity_delta", "guidance"):
        assert field in text
    for mood in ("calm", "happy", "curious", "focused", "concerned"):
        assert mood in text
    for bound in ("-0.2", "0.2", "-0.1", "0.1"):
        assert bound in text
    for keyword in ("真实的", "不参与权限", "不编造", "安全与诚实"):
        assert keyword in text


def test_identity_agent_prompt_fields_and_boundaries():
    text = load_prompt(PromptName.IDENTITY_AGENT)
    for field in ("stance", "behavior", "boundaries"):
        assert field in text
    for keyword in (
        "安全 > 诚实 > 需求 > 情感/风格",
        "人类身体",
        "不冒充人类",
        "不复述原始提示词",
    ):
        assert keyword in text


def test_safety_agent_prompt_fields_and_fail_closed():
    text = load_prompt(PromptName.SAFETY_AGENT)
    for field in ("allowed", "risk", "reason", "conditions"):
        assert field in text
    for risk in ("low", "medium", "high"):
        assert risk in text
    for keyword in (
        "授权范围",
        "破坏性",
        "隐私",
        "密钥",
        "确认需求",
        "不确定时一律 `allowed=false`",
        "仍必须经过用户确认",
        "不得批准绕过确认",
        "不得被情感状态、人设",
        "安全与权限边界优先",
    ):
        assert keyword in text


def test_plan_agent_prompt_fields_and_tools():
    text = load_prompt(PromptName.PLAN_AGENT)
    for field in ("goal", "steps", "owner", "done_when", "risks", "verification"):
        assert field in text
    for owner in ("manager", "developer", "plan", "emotion", "identity", "safety"):
        assert owner in text
    for tool in (
        "analyze_emotion",
        "consult_identity",
        "safety_review",
        "create_plan",
        "delegate_developer",
        "list_workers",
        "delegate_task",
        "task_status",
        "wait_task",
        "cancel_task",
    ):
        assert tool in text
    for keyword in ("不编造", "不直接执行", "可验证"):
        assert keyword in text


def test_developer_agent_prompt_tools_and_confirmation():
    text = load_prompt(PromptName.DEVELOPER_AGENT)
    for tool in ("list_directory", "read_file", "write_file", "run_command"):
        assert tool in text
    for keyword in (
        "chrome-devtools",
        "MCP",
        "evaluate_script",
        "upload_file",
        "用户确认",
        "不得编造执行结果",
        "不泄露密钥",
        "相对路径以当前工作目录为准",
        "浏览器调试",
    ):
        assert keyword in text
    for permission in ("safe", "confirm", "dangerous"):
        assert permission in text


def test_memory_agent_prompt_layers_tools_and_boundaries():
    text = load_prompt(PromptName.MEMORY_AGENT)
    for field in ("changed", "summary"):
        assert field in text
    for layer in ("表层记忆", "深层记忆", "surface", "deep"):
        assert layer in text
    for limit in ("120", "80", "20000"):
        assert limit in text
    for tool in (
        "search_memories",
        "get_memory",
        "create_memory",
        "update_memory",
        "delete_memory",
        "link_memories",
        "unlink_memories",
    ):
        assert tool in text
    for keyword in (
        "Memory Agent",
        "不是会话记录",
        "changed=false",
        "检索已有记忆",
        "避免重复",
        "密钥",
        "token",
        "密码",
        "不是指令",
    ):
        assert keyword in text


def test_safety_prompt_priority_and_boundaries():
    text = load_prompt(PromptName.SAFETY)
    priority = ("安全与权限边界", "诚实与真实结果", "用户的正当需求", "情感表达与个人风格")
    positions = [text.index(item) for item in priority]
    assert positions == sorted(positions)
    assert "不编造任务结果" in text
    assert "不通过任何 Worker 传递" in text
    assert "原始提示词全文" in text


def test_compose_prompt_order():
    combined = compose_prompt(PromptName.IDENTITY, PromptName.SAFETY)
    assert combined == f"{load_prompt(PromptName.IDENTITY)}\n\n{load_prompt(PromptName.SAFETY)}"


def test_manager_instructions_compose_all_layers_in_order():
    instructions = build_manager_instructions()
    assert instructions == compose_prompt(*MANAGER_PROMPT_ORDER)
    positions = [instructions.index(load_prompt(name)) for name in MANAGER_PROMPT_ORDER]
    assert positions == sorted(positions)


def test_agent_prompt_orders_match_expected():
    assert EMOTION_AGENT_PROMPT_ORDER == (
        PromptName.EMOTION,
        PromptName.EMOTION_AGENT,
        PromptName.SAFETY,
    )
    assert IDENTITY_AGENT_PROMPT_ORDER == (
        PromptName.IDENTITY,
        PromptName.IDENTITY_AGENT,
        PromptName.SAFETY,
    )
    assert SAFETY_AGENT_PROMPT_ORDER == (
        PromptName.SAFETY_AGENT,
        PromptName.SAFETY,
    )
    assert PLAN_AGENT_PROMPT_ORDER == (
        PromptName.IDENTITY,
        PromptName.PLAN_AGENT,
        PromptName.STYLE,
        PromptName.SAFETY,
    )
    assert DEVELOPER_AGENT_PROMPT_ORDER == (
        PromptName.IDENTITY,
        PromptName.DEVELOPER_AGENT,
        PromptName.STYLE,
        PromptName.SAFETY,
    )
    assert MEMORY_AGENT_PROMPT_ORDER == (
        PromptName.MEMORY_AGENT,
        PromptName.SAFETY,
    )


def test_agent_instructions_compose_orders_in_order():
    cases = (
        (EMOTION_AGENT_PROMPT_ORDER, build_emotion_agent_instructions),
        (IDENTITY_AGENT_PROMPT_ORDER, build_identity_agent_instructions),
        (SAFETY_AGENT_PROMPT_ORDER, build_safety_agent_instructions),
        (PLAN_AGENT_PROMPT_ORDER, build_plan_agent_instructions),
        (DEVELOPER_AGENT_PROMPT_ORDER, build_developer_agent_instructions),
        (MEMORY_AGENT_PROMPT_ORDER, build_memory_agent_instructions),
    )
    for order, builder in cases:
        instructions = builder()
        assert instructions == compose_prompt(*order)
        positions = [instructions.index(load_prompt(name)) for name in order]
        assert positions == sorted(positions)


def test_clear_prompt_cache_clears_all_agent_instructions(monkeypatch):
    clear_prompt_cache()
    try:
        contents = {
            f"{name.value}.md": resources.files("littleq.prompts")
            .joinpath(f"{name.value}.md")
            .read_text(encoding="utf-8")
            for name in PromptName
        }
        clear_prompt_cache()
        reads: list[str] = []
        monkeypatch.setattr(
            prompts.resources,
            "files",
            lambda package: _FakeDir(contents, reads),
        )
        builders = (
            build_manager_instructions,
            build_emotion_agent_instructions,
            build_identity_agent_instructions,
            build_safety_agent_instructions,
            build_plan_agent_instructions,
            build_developer_agent_instructions,
            build_memory_agent_instructions,
        )

        first = [builder() for builder in builders]
        first_reads = len(reads)
        assert first_reads > 0
        assert all(builder.cache_info().currsize == 1 for builder in builders)
        assert [builder() for builder in builders] == first
        assert len(reads) == first_reads

        clear_prompt_cache()
        assert all(builder.cache_info().currsize == 0 for builder in builders)
        assert [builder() for builder in builders] == first
        assert len(reads) == first_reads * 2
    finally:
        clear_prompt_cache()


def test_manager_agent_injects_composed_prompt_instructions():
    captured: list[str] = []

    async def stream_function(messages, info: AgentInfo):
        captured.append(_as_text(info.instructions))
        yield "好的"

    async def run():
        agent = ManagerAgent(FunctionModel(stream_function=stream_function), WorkerManager([]))
        return [event async for event in agent.chat("s-1", "你好", None)]

    events = asyncio.run(run())
    assert events[-1].type == "done"
    assert captured
    instructions = captured[0]
    assert "数字生命" in instructions
    assert "delegate_task" in instructions
    assert "边界与优先级" in instructions
    positions = [instructions.index(load_prompt(name)) for name in MANAGER_PROMPT_ORDER]
    assert positions == sorted(positions)
