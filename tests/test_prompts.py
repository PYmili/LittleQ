import asyncio
from importlib import resources

import pytest
from pydantic_ai.models.function import AgentInfo, FunctionModel

import littleq.prompts as prompts
from littleq.agent.manager import ManagerAgent
from littleq.prompts import (
    MANAGER_PROMPT_ORDER,
    PromptName,
    build_manager_instructions,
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
        assert len(reads) == len(PromptName)

        clear_prompt_cache()
        load_prompt("identity")
        assert len(reads) == len(PromptName) + 1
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
