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


def clear_prompt_cache() -> None:
    _read_prompt.cache_clear()
    build_manager_instructions.cache_clear()


__all__ = [
    "MANAGER_PROMPT_ORDER",
    "PromptName",
    "build_manager_instructions",
    "clear_prompt_cache",
    "compose_prompt",
    "load_prompt",
]
