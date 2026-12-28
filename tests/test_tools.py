import pytest

from littleq.protocol import Permission
from littleq.tools.registry import ToolRegistry, ToolSpec


def echo_handler(text: str) -> str:
    return text


def test_tool_registry_register_and_lookup():
    registry = ToolRegistry()
    spec = ToolSpec(
        name="echo",
        description="echo text",
        permission=Permission.SAFE,
        handler=echo_handler,
    )
    registry.register(spec)

    assert registry.get("echo") is spec
    assert registry.names() == ["echo"]
    assert registry.list() == [spec]


def test_tool_registry_rejects_duplicate_name():
    registry = ToolRegistry()
    registry.register(
        ToolSpec(name="echo", description="a", permission=Permission.SAFE, handler=echo_handler)
    )
    duplicate = ToolSpec(
        name="echo", description="b", permission=Permission.CONFIRM, handler=echo_handler
    )
    with pytest.raises(ValueError):
        registry.register(duplicate)


def test_tool_registry_missing_tool():
    registry = ToolRegistry()
    with pytest.raises(KeyError):
        registry.get("missing")
