from enum import StrEnum
from functools import cache
from importlib import resources


class PromptName(StrEnum):
    IDENTITY = "identity"
    EMOTION = "emotion"
    MANAGER = "manager"
    STYLE = "style"
    SAFETY = "safety"
    EMOTION_AGENT = "emotion-agent"
    IDENTITY_AGENT = "identity-agent"
    SAFETY_AGENT = "safety-agent"
    PLAN_AGENT = "plan-agent"
    DEVELOPER_AGENT = "developer-agent"
    MEMORY_AGENT = "memory-agent"


MANAGER_PROMPT_ORDER: tuple[PromptName, ...] = (
    PromptName.IDENTITY,
    PromptName.EMOTION,
    PromptName.MANAGER,
    PromptName.STYLE,
    PromptName.SAFETY,
)
EMOTION_AGENT_PROMPT_ORDER: tuple[PromptName, ...] = (
    PromptName.EMOTION,
    PromptName.EMOTION_AGENT,
    PromptName.SAFETY,
)
IDENTITY_AGENT_PROMPT_ORDER: tuple[PromptName, ...] = (
    PromptName.IDENTITY,
    PromptName.IDENTITY_AGENT,
    PromptName.SAFETY,
)
SAFETY_AGENT_PROMPT_ORDER: tuple[PromptName, ...] = (
    PromptName.SAFETY_AGENT,
    PromptName.SAFETY,
)
PLAN_AGENT_PROMPT_ORDER: tuple[PromptName, ...] = (
    PromptName.IDENTITY,
    PromptName.PLAN_AGENT,
    PromptName.STYLE,
    PromptName.SAFETY,
)
DEVELOPER_AGENT_PROMPT_ORDER: tuple[PromptName, ...] = (
    PromptName.IDENTITY,
    PromptName.DEVELOPER_AGENT,
    PromptName.STYLE,
    PromptName.SAFETY,
)
MEMORY_AGENT_PROMPT_ORDER: tuple[PromptName, ...] = (
    PromptName.MEMORY_AGENT,
    PromptName.SAFETY,
)


def _coerce_prompt_name(name: PromptName | str) -> PromptName:
    try:
        return PromptName(name)
    except ValueError:
        raise ValueError(f"unknown prompt: {name}") from None


@cache
def _read_prompt(prompt_name: PromptName) -> str:
    resource = resources.files(__package__).joinpath(f"{prompt_name.value}.md")
    if not resource.is_file():
        raise FileNotFoundError(f"prompt file not found: {prompt_name.value}.md")
    text = resource.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"prompt file is empty: {prompt_name.value}.md")
    return text


def load_prompt(name: PromptName | str) -> str:
    return _read_prompt(_coerce_prompt_name(name))


def compose_prompt(*names: PromptName | str) -> str:
    if not names:
        raise ValueError("at least one prompt name is required")
    return "\n\n".join(load_prompt(name) for name in names)


@cache
def build_manager_instructions() -> str:
    return compose_prompt(*MANAGER_PROMPT_ORDER)


@cache
def build_emotion_agent_instructions() -> str:
    return compose_prompt(*EMOTION_AGENT_PROMPT_ORDER)


@cache
def build_identity_agent_instructions() -> str:
    return compose_prompt(*IDENTITY_AGENT_PROMPT_ORDER)


@cache
def build_safety_agent_instructions() -> str:
    return compose_prompt(*SAFETY_AGENT_PROMPT_ORDER)


@cache
def build_plan_agent_instructions() -> str:
    return compose_prompt(*PLAN_AGENT_PROMPT_ORDER)


@cache
def build_developer_agent_instructions() -> str:
    return compose_prompt(*DEVELOPER_AGENT_PROMPT_ORDER)


@cache
def build_memory_agent_instructions() -> str:
    return compose_prompt(*MEMORY_AGENT_PROMPT_ORDER)


def clear_prompt_cache() -> None:
    _read_prompt.cache_clear()
    build_manager_instructions.cache_clear()
    build_emotion_agent_instructions.cache_clear()
    build_identity_agent_instructions.cache_clear()
    build_safety_agent_instructions.cache_clear()
    build_plan_agent_instructions.cache_clear()
    build_developer_agent_instructions.cache_clear()
    build_memory_agent_instructions.cache_clear()


__all__ = [
    "DEVELOPER_AGENT_PROMPT_ORDER",
    "EMOTION_AGENT_PROMPT_ORDER",
    "IDENTITY_AGENT_PROMPT_ORDER",
    "MANAGER_PROMPT_ORDER",
    "MEMORY_AGENT_PROMPT_ORDER",
    "PLAN_AGENT_PROMPT_ORDER",
    "SAFETY_AGENT_PROMPT_ORDER",
    "PromptName",
    "build_developer_agent_instructions",
    "build_emotion_agent_instructions",
    "build_identity_agent_instructions",
    "build_manager_instructions",
    "build_memory_agent_instructions",
    "build_plan_agent_instructions",
    "build_safety_agent_instructions",
    "clear_prompt_cache",
    "compose_prompt",
    "load_prompt",
]
