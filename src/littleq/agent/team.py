from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from littleq.memory.agent import MemoryDeps, MemoryUpdateResult, register_memory_tools
from littleq.prompts import (
    build_developer_agent_instructions,
    build_emotion_agent_instructions,
    build_identity_agent_instructions,
    build_memory_agent_instructions,
    build_plan_agent_instructions,
    build_safety_agent_instructions,
)
from littleq.protocol import Mood
from littleq.tools.development import DeveloperDeps, register_developer_tools
from littleq.tools.mcp import (
    DEFAULT_CHROME_DEVTOOLS_ARGS,
    ResilientMCPToolset,
    build_chrome_devtools_toolset,
    make_mcp_process_tool_call,
)

MAX_SAFETY_ARGUMENT_CHARS = 2000


class EmotionAssessment(BaseModel):
    user_emotion: str = Field(description="对用户当前情绪的简短描述")
    littleq_mood: Mood = Field(description="小Q 此刻的情绪状态")
    energy_delta: float = Field(ge=-0.2, le=0.2, description="精力变化量，范围 -0.2 到 0.2")
    affinity_delta: float = Field(ge=-0.1, le=0.1, description="亲密变化量，范围 -0.1 到 0.1")
    guidance: str = Field(description="小Q 应该如何回应与表达")


class IdentityGuidance(BaseModel):
    stance: str = Field(description="小Q 在此情境下的身份立场")
    behavior: str = Field(description="建议采取的行为或回应方式")
    boundaries: list[str] = Field(default_factory=list, description="需要保持的边界")


class SafetyDecision(BaseModel):
    allowed: bool = Field(description="该操作是否允许继续（仍需用户确认的仍要确认）")
    risk: Literal["low", "medium", "high"] = Field(description="风险等级")
    reason: str = Field(description="判断理由")
    conditions: list[str] = Field(default_factory=list, description="允许时需要满足的条件")


class PlanStep(BaseModel):
    step: str = Field(description="具体步骤")
    owner: Literal["manager", "developer", "plan", "emotion", "identity", "safety"] = "manager"
    done_when: str = Field(description="步骤完成的判定标准")


class TaskPlan(BaseModel):
    goal: str = Field(description="对目标的一句话复述")
    steps: list[PlanStep] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    verification: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class TeamModels:
    emotion: Any
    identity: Any
    safety: Any
    plan: Any
    developer: Any
    memory: Any


@dataclass
class AgentTeam:
    emotion: Agent
    identity: Agent
    safety: Agent
    plan: Agent
    developer: Agent
    memory: Agent
    chrome_devtools_enabled: bool = False


def _truncate_middle(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    marker = "…[已截断]…"
    if limit <= len(marker):
        return text[:limit]
    budget = limit - len(marker)
    head = budget // 2
    tail = budget - head
    return f"{text[:head]}{marker}{text[-tail:] if tail else ''}"


def build_safety_prompt(action: str, description: str, arguments: dict[str, Any]) -> str:
    args_text = _truncate_middle(
        json.dumps(arguments, ensure_ascii=False, default=str),
        MAX_SAFETY_ARGUMENT_CHARS,
    )
    return f"待审查操作：{action}\n说明：{description}\n参数：{args_text}"


def build_agent_team(
    model: Any,
    *,
    models: TeamModels | None = None,
    include_chrome_mcp: bool = True,
    chrome_mcp_command: str = "npx",
    chrome_mcp_args: tuple[str, ...] = DEFAULT_CHROME_DEVTOOLS_ARGS,
    chrome_mcp_init_timeout: float = 30.0,
) -> AgentTeam:
    selected = models or TeamModels(
        emotion=model,
        identity=model,
        safety=model,
        plan=model,
        developer=model,
        memory=model,
    )
    emotion = Agent(
        selected.emotion,
        output_type=EmotionAssessment,
        instructions=build_emotion_agent_instructions(),
        name="littleq_emotion",
    )
    identity = Agent(
        selected.identity,
        output_type=IdentityGuidance,
        instructions=build_identity_agent_instructions(),
        name="littleq_identity",
    )
    safety = Agent(
        selected.safety,
        output_type=SafetyDecision,
        instructions=build_safety_agent_instructions(),
        name="littleq_safety",
    )
    plan = Agent(
        selected.plan,
        output_type=TaskPlan,
        instructions=build_plan_agent_instructions(),
        name="littleq_plan",
    )
    developer_toolsets: list[Any] = []
    if include_chrome_mcp:
        toolset = build_chrome_devtools_toolset(
            process_tool_call=make_mcp_process_tool_call(),
            command=chrome_mcp_command,
            args=chrome_mcp_args,
            init_timeout=chrome_mcp_init_timeout,
        )
        if toolset is not None:
            developer_toolsets.append(ResilientMCPToolset(toolset))
    developer = Agent(
        selected.developer,
        deps_type=DeveloperDeps,
        instructions=build_developer_agent_instructions(),
        name="littleq_developer",
        toolsets=developer_toolsets,
    )
    register_developer_tools(developer)
    memory = Agent(
        selected.memory,
        deps_type=MemoryDeps,
        output_type=MemoryUpdateResult,
        instructions=build_memory_agent_instructions(),
        name="littleq_memory",
    )
    register_memory_tools(memory)
    return AgentTeam(
        emotion=emotion,
        identity=identity,
        safety=safety,
        plan=plan,
        developer=developer,
        memory=memory,
        chrome_devtools_enabled=bool(developer_toolsets),
    )
