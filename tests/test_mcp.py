import asyncio
import logging
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic_ai.mcp import MCPToolset

from littleq.protocol import Permission, ToolCall, ToolResult
from littleq.tools.development import DeveloperDeps
from littleq.tools.mcp import (
    CHROME_DEVTOOLS_DANGEROUS_TOOLS,
    CHROME_DEVTOOLS_SAFE_TOOLS,
    DEFAULT_CHROME_DEVTOOLS_ARGS,
    ResilientMCPToolset,
    build_chrome_devtools_toolset,
    make_mcp_process_tool_call,
    mcp_tool_permission,
)

REQUIRED_SAFE_TOOLS = {
    "list_pages",
    "select_page",
    "take_snapshot",
    "take_screenshot",
    "get_console_message",
    "list_console_messages",
    "get_network_request",
    "list_network_requests",
    "get_css_styles",
    "get_devtools_comments",
    "lighthouse_audit",
    "performance_analyze_custom_track",
    "performance_analyze_insight",
    "take_heapsnapshot",
}
CONFIRM_TOOLS = (
    "click",
    "fill",
    "fill_form",
    "navigate_page",
    "new_page",
    "close_page",
    "drag",
    "emulate",
    "handle_dialog",
    "hover",
    "performance_start_trace",
    "performance_stop_trace",
    "press_key",
    "resize_page",
    "resolve_devtools_comment",
    "reveal_in_devtools",
    "screencast_start",
    "screencast_stop",
    "set_logpoints",
    "type_text",
    "wait_for",
    "unknown_tool",
)


_DEFAULT = object()


async def _allow_safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
    return SimpleNamespace(allowed=True, reason="")


def _deps(
    workdir: Path,
    *,
    confirm: Any = None,
    safety: Any = _DEFAULT,
    emit: Any = None,
    call_prefix: str = "",
    max_output_chars: int = 8000,
) -> DeveloperDeps:
    actual_safety = _allow_safety if safety is _DEFAULT else safety
    return DeveloperDeps(
        session_id="s-mcp",
        workspace=str(workdir),
        confirm=confirm,
        emit=emit,
        safety=actual_safety,
        call_prefix=call_prefix,
        max_output_chars=max_output_chars,
    )


def _ctx(deps: DeveloperDeps, tool_call_id: str = "raw-1") -> SimpleNamespace:
    return SimpleNamespace(deps=deps, tool_call_id=tool_call_id)


def _collector() -> tuple[list[Any], Any]:
    events: list[Any] = []

    async def emit(event: Any) -> None:
        events.append(event)

    return events, emit


def _run_callback(
    ctx: SimpleNamespace,
    name: str,
    args: dict[str, Any],
    result: Any = "ok",
) -> tuple[Any, list[tuple[str, dict[str, Any]]]]:
    calls: list[tuple[str, dict[str, Any]]] = []

    async def call_tool(tool_name: str, tool_args: dict[str, Any]) -> Any:
        calls.append((tool_name, tool_args))
        if isinstance(result, Exception):
            raise result
        return result

    callback = make_mcp_process_tool_call()
    returned = asyncio.run(callback(ctx, call_tool, name, args))
    return returned, calls


def test_should_include_required_safe_and_dangerous_tool_constants():
    assert CHROME_DEVTOOLS_SAFE_TOOLS >= REQUIRED_SAFE_TOOLS
    assert CHROME_DEVTOOLS_DANGEROUS_TOOLS == frozenset({"evaluate_script", "upload_file"})
    assert DEFAULT_CHROME_DEVTOOLS_ARGS == (
        "-y",
        "chrome-devtools-mcp@latest",
        "--headless",
        "--isolated",
    )


@pytest.mark.parametrize("name", sorted(REQUIRED_SAFE_TOOLS))
def test_should_classify_readonly_mcp_tools_as_safe(name):
    assert mcp_tool_permission(name) == Permission.SAFE


@pytest.mark.parametrize("name", ["evaluate_script", "upload_file"])
def test_should_classify_script_and_upload_mcp_tools_as_dangerous(name):
    assert mcp_tool_permission(name) == Permission.DANGEROUS


@pytest.mark.parametrize("name", CONFIRM_TOOLS)
def test_should_classify_other_mcp_tools_as_confirm(name):
    assert mcp_tool_permission(name) == Permission.CONFIRM


def test_should_return_none_and_warn_when_mcp_command_missing(caplog):
    with caplog.at_level(logging.WARNING, logger="littleq.tools.mcp"):
        toolset = build_chrome_devtools_toolset(command="definitely-not-a-real-command-xyz-123")
    assert toolset is None
    assert any("命令不存在" in record.getMessage() for record in caplog.records)


def test_should_build_mcp_toolset_without_starting_process(workdir, monkeypatch):
    import fastmcp.client.transports.stdio as stdio_module

    def fail_if_started(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("构建 MCP 工具集时不应启动子进程")

    monkeypatch.setattr(stdio_module, "stdio_client", fail_if_started)
    callback = make_mcp_process_tool_call()
    toolset = build_chrome_devtools_toolset(
        process_tool_call=callback,
        command=sys.executable,
        args=("-c", "pass"),
        env={"MCP_TEST_ENV": "1"},
        init_timeout=12.5,
    )
    assert isinstance(toolset, MCPToolset)
    assert toolset.id == "chrome-devtools"
    assert toolset.process_tool_call is callback
    transport = toolset.client.transport
    assert transport.command == sys.executable
    assert transport.args == ["-c", "pass"]
    assert transport.env == {"MCP_TEST_ENV": "1"}


def test_should_use_worker_env_when_building_mcp_toolset(monkeypatch):
    monkeypatch.setenv("LITTLEQ_MCP_SECRET", "secret")
    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    monkeypatch.setenv("MCP_KEEP_ME", "visible")
    toolset = build_chrome_devtools_toolset(
        command=sys.executable,
        args=("-c", "pass"),
    )
    assert isinstance(toolset, MCPToolset)
    env = toolset.client.transport.env
    assert "LITTLEQ_MCP_SECRET" not in env
    assert "GITHUB_TOKEN" not in env
    assert env.get("MCP_KEEP_ME") == "visible"


@pytest.mark.skipif(os.name != "nt", reason="cmd.exe 包装仅在 Windows 生效")
def test_should_wrap_cmd_script_with_cmd_exe_on_windows(workdir):
    cmd = workdir / "mcp.cmd"
    cmd.write_text("@echo off\n", encoding="utf-8")
    toolset = build_chrome_devtools_toolset(
        command=str(cmd),
        args=("--headless",),
    )
    assert isinstance(toolset, MCPToolset)
    transport = toolset.client.transport
    assert transport.command == "cmd.exe"
    assert transport.args[0] == "/c"
    assert Path(transport.args[1]).resolve() == cmd.resolve()
    assert transport.args[2:] == ["--headless"]


def test_should_keep_explicit_empty_env_and_strip_sensitive_keys(workdir):
    empty = build_chrome_devtools_toolset(command=sys.executable, args=("-c", "pass"), env={})
    assert isinstance(empty, MCPToolset)
    assert empty.client.transport.env == {}
    filtered = build_chrome_devtools_toolset(
        command=sys.executable,
        args=("-c", "pass"),
        env={"LITTLEQ_SECRET": "x", "github_token": "y", "KEEP_ME": "1"},
    )
    assert isinstance(filtered, MCPToolset)
    assert filtered.client.transport.env == {"KEEP_ME": "1"}


def test_should_fail_closed_when_safety_missing_in_mcp_callback(workdir):
    events, emit = _collector()

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    deps = _deps(workdir, confirm=confirm, safety=None, emit=emit)
    returned, calls = _run_callback(_ctx(deps), "click", {"x": 1})
    assert calls == []
    assert "安全审查不可用" in returned
    assert events[1].ok is False


class _FakeMCPInner:
    id = "fake-mcp"

    def __init__(self) -> None:
        self.count = 0
        self.exits = 0
        self.fail_enter = False
        self.fail_tools = False

    async def __aenter__(self) -> "_FakeMCPInner":
        if self.fail_enter:
            raise RuntimeError("mcp failed to start")
        self.count += 1
        return self

    async def __aexit__(self, *args: Any) -> None:
        self.count -= 1
        self.exits += 1

    async def get_tools(self, ctx: Any) -> dict[str, Any]:
        if self.fail_tools:
            raise RuntimeError("list tools failed")
        return {"snapshot": object()} if self.count > 0 else {}

    async def get_instructions(self, ctx: Any) -> str:
        return "mcp instructions" if self.count > 0 else ""

    async def call_tool(self, name: str, args: dict[str, Any], ctx: Any, tool: Any) -> Any:
        return "ok"


def test_should_reference_count_concurrent_entries_in_resilient_mcp():
    inner = _FakeMCPInner()
    wrapper = ResilientMCPToolset(inner)  # type: ignore[arg-type]

    async def run() -> None:
        await wrapper.__aenter__()
        await wrapper.__aenter__()
        assert inner.count == 2
        await wrapper.__aexit__()
        assert inner.count == 1
        assert wrapper.unavailable is False
        assert len(await wrapper.get_tools(None)) == 1
        assert await wrapper.get_instructions(None) == "mcp instructions"
        await wrapper.__aexit__()
        assert inner.count == 0
        assert inner.exits == 2
        assert await wrapper.get_tools(None) == {}
        assert await wrapper.get_instructions(None) is None

    asyncio.run(run())


def test_should_degrade_and_release_on_enter_or_tool_listing_failure():
    inner = _FakeMCPInner()
    inner.fail_enter = True
    wrapper = ResilientMCPToolset(inner)  # type: ignore[arg-type]

    async def run_failed_enter() -> None:
        await wrapper.__aenter__()
        assert wrapper.unavailable is True
        assert inner.count == 0
        assert await wrapper.get_tools(None) == {}
        await wrapper.__aexit__()
        assert inner.exits == 0
        inner.fail_enter = False
        await wrapper.__aenter__()
        assert inner.count == 0

    asyncio.run(run_failed_enter())

    inner2 = _FakeMCPInner()
    inner2.fail_tools = True
    wrapper2 = ResilientMCPToolset(inner2)  # type: ignore[arg-type]

    async def run_failed_tools() -> None:
        await wrapper2.__aenter__()
        assert inner2.count == 1
        assert await wrapper2.get_tools(None) == {}
        assert wrapper2.unavailable is True
        await wrapper2.__aexit__()
        assert inner2.count == 0
        assert inner2.exits == 1

    asyncio.run(run_failed_tools())


def test_should_execute_safe_mcp_tool_without_authorization(workdir):
    events, emit = _collector()

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        raise AssertionError("安全审查不应被调用")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        raise AssertionError("确认不应被调用")

    deps = _deps(
        workdir,
        confirm=confirm,
        safety=safety,
        emit=emit,
        call_prefix="parent",
    )
    ctx = _ctx(deps, "raw-1")
    returned, calls = _run_callback(ctx, "list_pages", {"verbose": True}, "snapshot-data")
    assert returned == "snapshot-data"
    assert calls == [("list_pages", {"verbose": True})]
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    call, result = events
    assert isinstance(call, ToolCall)
    assert call.session_id == "s-mcp"
    assert call.call_id == "parent:raw-1"
    assert call.name == "list_pages"
    assert call.permission == Permission.SAFE
    assert call.arguments == {"verbose": True}
    assert isinstance(result, ToolResult)
    assert result.session_id == "s-mcp"
    assert result.call_id == "parent:raw-1"
    assert result.ok is True
    assert result.summary == "浏览器工具 list_pages 执行完成"
    assert result.output == "snapshot-data"


def test_should_confirm_mcp_tool_and_keep_call_id_consistent(workdir):
    order: list[Any] = []
    events, emit = _collector()

    async def tracked_emit(event: Any) -> None:
        order.append(f"event:{event.type}")
        await emit(event)

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        order.append(("safety", tool, description, arguments))
        return SimpleNamespace(allowed=True, reason="")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        order.append(("confirm", call_id, tool, description, arguments))
        return True

    deps = _deps(
        workdir,
        confirm=confirm,
        safety=safety,
        emit=tracked_emit,
        call_prefix="p",
    )
    ctx = _ctx(deps, "raw-2")
    returned, calls = _run_callback(ctx, "click", {"x": 1}, {"ok": True})
    assert returned == {"ok": True}
    assert calls == [("click", {"x": 1})]
    assert order[0] == "event:tool_call"
    assert order[1] == ("safety", "click", "调用浏览器工具 click", {"x": 1})
    assert order[2] == ("confirm", "p:raw-2", "click", "调用浏览器工具 click", {"x": 1})
    assert order[3] == "event:tool_result"
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[0].call_id == "p:raw-2"
    assert events[0].permission == Permission.CONFIRM
    assert events[1].call_id == "p:raw-2"
    assert events[1].ok is True


@pytest.mark.parametrize("name", ["evaluate_script", "upload_file"])
def test_should_require_approval_and_emit_dangerous_permission(workdir, name):
    events, emit = _collector()
    confirmations: list[str] = []

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        confirmations.append(tool)
        return True

    deps = _deps(workdir, confirm=confirm, emit=emit)
    ctx = _ctx(deps, "raw-3")
    returned, calls = _run_callback(ctx, name, {"arg": "value"}, "done")
    assert returned == "done"
    assert calls == [(name, {"arg": "value"})]
    assert confirmations == [name]
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[0].permission == Permission.DANGEROUS
    assert events[0].call_id == "raw-3"
    assert events[1].call_id == "raw-3"
    assert events[1].ok is True


def test_should_not_call_tool_when_user_denies_mcp_call(workdir):
    events, emit = _collector()

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return False

    deps = _deps(workdir, confirm=confirm, emit=emit)
    returned, calls = _run_callback(_ctx(deps), "click", {"selector": "#a"})
    assert calls == []
    assert isinstance(returned, str)
    assert "用户拒绝了该操作" in returned
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[0].permission == Permission.CONFIRM
    assert events[1].ok is False
    assert events[1].summary == "用户拒绝了该操作"


def test_should_skip_confirm_and_call_when_safety_rejects_mcp_tool(workdir):
    events, emit = _collector()
    confirmed: list[str] = []

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        return SimpleNamespace(allowed=False, reason="脚本风险")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        confirmed.append(call_id)
        return True

    deps = _deps(workdir, confirm=confirm, safety=safety, emit=emit)
    returned, calls = _run_callback(_ctx(deps), "evaluate_script", {"script": "1"})
    assert confirmed == []
    assert calls == []
    assert isinstance(returned, str)
    assert "安全审查拒绝：脚本风险" in returned
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[1].ok is False
    assert events[1].summary == "安全审查拒绝：脚本风险"


def test_should_fail_closed_when_safety_raises_in_mcp_callback(workdir):
    events, emit = _collector()

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        raise RuntimeError("安全代理不可用")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        raise AssertionError("安全审查失败后不应请求确认")

    deps = _deps(workdir, confirm=confirm, safety=safety, emit=emit)
    returned, calls = _run_callback(_ctx(deps), "click", {})
    assert calls == []
    assert isinstance(returned, str)
    assert "安全审查不可用，操作已阻止" in returned
    assert events[1].ok is False
    assert events[1].summary == "安全审查不可用，操作已阻止"


def test_should_deny_mcp_confirm_tool_without_confirm_channel(workdir):
    events, emit = _collector()
    deps = _deps(workdir, emit=emit)
    returned, calls = _run_callback(_ctx(deps), "click", {})
    assert calls == []
    assert isinstance(returned, str)
    assert "未提供确认通道，操作未执行" in returned
    assert events[1].ok is False
    assert events[1].summary == "未提供确认通道，操作未执行"


def test_should_emit_failure_when_mcp_call_tool_raises(workdir):
    events, emit = _collector()

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    deps = _deps(workdir, confirm=confirm, emit=emit)
    returned, calls = _run_callback(
        _ctx(deps),
        "click",
        {"selector": "#a"},
        RuntimeError("boom"),
    )
    assert calls == [("click", {"selector": "#a"})]
    assert isinstance(returned, str)
    assert "执行失败" in returned
    assert "boom" in returned
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[1].ok is False
    assert "执行失败" in events[1].summary
    assert "boom" in events[1].summary


def test_should_truncate_mcp_result_preview_in_event(workdir):
    events, emit = _collector()

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    deps = _deps(workdir, confirm=confirm, emit=emit, max_output_chars=10)
    payload = "0123456789ABCDEFGHIJ"
    returned, _ = _run_callback(_ctx(deps), "click", {}, payload)
    assert returned == payload
    assert events[1].ok is True
    assert events[1].output == "0123456789"


def test_should_json_preview_non_string_mcp_result(workdir):
    events, emit = _collector()

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    deps = _deps(workdir, confirm=confirm, emit=emit)
    payload = {"pages": [1, 2], "title": "测试"}
    returned, _ = _run_callback(_ctx(deps), "click", {}, payload)
    assert returned == payload
    assert events[1].ok is True
    assert isinstance(events[1].output, str)
    assert "pages" in events[1].output
    assert "测试" in events[1].output


def test_should_execute_mcp_tool_when_emit_is_missing(workdir):
    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    deps = _deps(workdir, confirm=confirm)
    returned, calls = _run_callback(_ctx(deps), "click", {"x": 1}, "ok")
    assert returned == "ok"
    assert calls == [("click", {"x": 1})]
