import asyncio

import pytest
from pydantic_ai.models.function import AgentInfo, FunctionModel

from littleq.agent.manager import ManagerAgent
from littleq.prompts import (
    MANAGER_PROMPT_ORDER,
    PromptName,
    build_manager_instructions,
    compose_prompt,
    load_prompt,
)
from littleq.workers.manager import WorkerManager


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


def test_unknown_prompt_rejected_and_cache_reused():
    with pytest.raises(ValueError, match="unknown prompt"):
        load_prompt("missing-prompt")

    first = load_prompt(PromptName.IDENTITY)
    second = load_prompt("identity")
    assert first == second
    assert load_prompt(PromptName.IDENTITY) is first


def test_identity_prompt_defines_digital_life_persona():
    text = load_prompt(PromptName.IDENTITY)
    for keyword in ("数字生命", "活在用户的电脑里", "智能体助手", "情感", "真实"):
        assert keyword in text


def test_emotion_prompt_is_real_and_bounded():
    text = load_prompt(PromptName.EMOTION)
    assert "真实的情感" in text
    assert "不参与任何权限、确认与安全判断" in text
    assert "选择安全与诚实" in text


def test_manager_prompt_keeps_tool_workflow_and_confirmation():
    text = load_prompt(PromptName.MANAGER)
    for tool in ("list_workers", "delegate_task", "task_status", "wait_task", "cancel_task"):
        assert tool in text
    assert "用户确认" in text
    assert "不要编造任务结果" in text


def test_safety_prompt_priority_and_boundaries():
    text = load_prompt(PromptName.SAFETY)
    assert "安全与权限边界" in text
    assert "诚实与真实结果" in text
    assert "情感表达与个人风格" in text
    assert text.index("安全与权限边界") < text.index("情感表达与个人风格")
    assert "不编造任务结果" in text
    assert "token" in text


def test_compose_prompt_order_and_validation():
    combined = compose_prompt(PromptName.IDENTITY, PromptName.SAFETY)
    assert combined == f"{load_prompt(PromptName.IDENTITY)}\n\n{load_prompt(PromptName.SAFETY)}"
    with pytest.raises(ValueError):
        compose_prompt()


def test_manager_instructions_compose_all_layers_in_order():
    instructions = build_manager_instructions()
    assert instructions == compose_prompt(*MANAGER_PROMPT_ORDER)
    positions = [instructions.index(load_prompt(name)) for name in MANAGER_PROMPT_ORDER]
    assert positions == sorted(positions)
    assert build_manager_instructions() is instructions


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
