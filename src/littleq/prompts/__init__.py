from enum import StrEnum
from functools import cache
from importlib import resources


class PromptName(StrEnum):
    IDENTITY = "identity"
    EMOTION = "emotion"
    MANAGER = "manager"
    STYLE = "style"
    SAFETY = "safety"


MANAGER_PROMPT_ORDER: tuple[PromptName, ...] = (
    PromptName.IDENTITY,
    PromptName.EMOTION,
    PromptName.MANAGER,
    PromptName.STYLE,
    PromptName.SAFETY,
)


def _coerce_prompt_name(name: PromptName | str) -> PromptName:
    try:
        return PromptName(name)
    except ValueError:
        raise ValueError(f"unknown prompt: {name}") from None


@cache
def load_prompt(name: PromptName | str) -> str:
    prompt_name = _coerce_prompt_name(name)
    resource = resources.files(__package__).joinpath(f"{prompt_name.value}.md")
    if not resource.is_file():
        raise FileNotFoundError(f"prompt file not found: {prompt_name.value}.md")
    text = resource.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"prompt file is empty: {prompt_name.value}.md")
    return text


def compose_prompt(*names: PromptName | str) -> str:
    if not names:
        raise ValueError("at least one prompt name is required")
    return "\n\n".join(load_prompt(name) for name in names)


@cache
def build_manager_instructions() -> str:
    return compose_prompt(*MANAGER_PROMPT_ORDER)


__all__ = [
    "MANAGER_PROMPT_ORDER",
    "PromptName",
    "build_manager_instructions",
    "compose_prompt",
    "load_prompt",
]
