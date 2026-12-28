import asyncio
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import psutil
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from littleq.protocol import Permission, ServerEvent, ToolCall, ToolResult
from littleq.tools.development import (
    DEFAULT_COMMAND_TIMEOUT_SECONDS,
    DEVELOPER_TOOL_PERMISSIONS,
    MAX_COMMAND_TIMEOUT_SECONDS,
    MAX_DIRECTORY_ENTRIES,
    MIN_COMMAND_TIMEOUT_SECONDS,
    DeveloperDeps,
    authorize_tool_call,
    emit_tool_call,
    emit_tool_result,
    register_developer_tools,
    resolve_workspace_path,
    tool_call_id_for,
)


async def _allow_safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
    return SimpleNamespace(allowed=True, reason="")


def _deps(workdir: Path, **overrides: Any) -> DeveloperDeps:
    overrides.setdefault("safety", _allow_safety)
    return DeveloperDeps(session_id="s-1", workspace=str(workdir), **overrides)


def _tool_model(
    name: str,
    arguments: dict[str, Any] | None = None,
    call_id: str = "call-1",
) -> FunctionModel:
    def function(messages: Any, info: AgentInfo) -> ModelResponse:
        for message in messages:
            for part in getattr(message, "parts", []):
                if getattr(part, "part_kind", "") == "tool-return":
                    return ModelResponse(parts=[TextPart("done")])
        return ModelResponse(parts=[ToolCallPart(name, arguments or {}, tool_call_id=call_id)])

    return FunctionModel(function=function)


def _tool_return(result: Any) -> dict[str, object]:
    for message in result.all_messages():
        for part in getattr(message, "parts", []):
            if getattr(part, "part_kind", "") == "tool-return":
                content = part.content
                if isinstance(content, dict):
                    return content
                if isinstance(content, str):
                    return json.loads(content)
    raise AssertionError("工具没有返回结果")


def _run_tool(
    name: str,
    deps: DeveloperDeps,
    arguments: dict[str, Any] | None = None,
    call_id: str = "call-1",
) -> tuple[dict[str, object], list[ServerEvent]]:
    events: list[ServerEvent] = []

    async def emit(event: ServerEvent) -> None:
        events.append(event)

    deps.emit = emit
    agent = Agent(_tool_model(name, arguments, call_id), deps_type=DeveloperDeps)
    register_developer_tools(agent)
    result = asyncio.run(agent.run("执行测试工具", deps=deps))
    return _tool_return(result), events


def _script(workdir: Path, name: str, body: str) -> Path:
    path = workdir / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def _python_command(script: Path, *args: str) -> str:
    parts = [f'"{sys.executable}"', f'"{script}"']
    parts.extend(f'"{arg}"' for arg in args)
    return " ".join(parts)


def test_should_declare_developer_tool_permissions():
    assert DEVELOPER_TOOL_PERMISSIONS == {
        "list_directory": Permission.SAFE,
        "read_file": Permission.SAFE,
        "write_file": Permission.CONFIRM,
        "run_command": Permission.DANGEROUS,
    }


def test_should_register_four_developer_tools(workdir):
    seen: list[list[str]] = []

    def function(messages: Any, info: AgentInfo) -> ModelResponse:
        seen.append(sorted(tool.name for tool in info.function_tools))
        return ModelResponse(parts=[TextPart("ok")])

    agent = Agent(FunctionModel(function=function), deps_type=DeveloperDeps)
    register_developer_tools(agent)
    asyncio.run(agent.run("hi", deps=_deps(workdir)))
    assert seen == [["list_directory", "read_file", "run_command", "write_file"]]


def test_should_prefix_tool_call_id_when_prefix_is_set():
    prefixed = DeveloperDeps(session_id="s", workspace=".", call_prefix="parent")
    assert tool_call_id_for(prefixed, "raw") == "parent:raw"
    plain = DeveloperDeps(session_id="s", workspace=".")
    assert tool_call_id_for(plain, "raw") == "raw"


def test_should_resolve_relative_and_absolute_paths(workdir):
    relative = resolve_workspace_path(str(workdir), "a/b.txt")
    assert relative == (workdir / "a" / "b.txt").resolve()
    absolute = workdir / "abs.txt"
    assert resolve_workspace_path(str(workdir), str(absolute)) == absolute.resolve()


def test_should_allow_safe_tool_without_authorization():
    calls: list[str] = []

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        calls.append("safety")
        return SimpleNamespace(allowed=False, reason="不应调用")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        calls.append("confirm")
        return False

    deps = DeveloperDeps(session_id="s", workspace=".", confirm=confirm, safety=safety)
    allowed, reason = asyncio.run(
        authorize_tool_call(deps, "c1", "read_file", Permission.SAFE, "读取文件", {})
    )
    assert (allowed, reason) == (True, "")
    assert calls == []


def test_should_run_safety_review_before_confirmation():
    order: list[str] = []

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        order.append(f"safety:{tool}")
        return SimpleNamespace(allowed=True, reason="")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        order.append(f"confirm:{call_id}:{tool}")
        return True

    deps = DeveloperDeps(session_id="s", workspace=".", confirm=confirm, safety=safety)
    allowed, reason = asyncio.run(
        authorize_tool_call(
            deps,
            "c1",
            "write_file",
            Permission.CONFIRM,
            "写入文件",
            {"path": "x"},
        )
    )
    assert (allowed, reason) == (True, "")
    assert order == ["safety:write_file", "confirm:c1:write_file"]


def test_should_skip_confirmation_when_safety_rejects():
    confirmed = False

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        return SimpleNamespace(allowed=False, reason="越权写入")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        nonlocal confirmed
        confirmed = True
        return True

    deps = DeveloperDeps(session_id="s", workspace=".", confirm=confirm, safety=safety)
    allowed, reason = asyncio.run(
        authorize_tool_call(deps, "c1", "run_command", Permission.DANGEROUS, "执行", {})
    )
    assert allowed is False
    assert reason == "安全审查拒绝：越权写入"
    assert confirmed is False


def test_should_fail_closed_when_safety_review_raises():
    async def allow(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        raise RuntimeError("安全代理离线")

    deps = DeveloperDeps(session_id="s", workspace=".", confirm=allow, safety=safety)
    allowed, reason = asyncio.run(
        authorize_tool_call(deps, "c1", "write_file", Permission.CONFIRM, "写入", {})
    )
    assert allowed is False
    assert reason == "安全审查不可用，操作已阻止"


def test_should_fail_closed_when_safety_reviewer_missing():
    async def allow(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    deps = DeveloperDeps(session_id="s", workspace=".", confirm=allow)
    allowed, reason = asyncio.run(
        authorize_tool_call(deps, "c1", "write_file", Permission.CONFIRM, "写入", {})
    )
    assert (allowed, reason) == (False, "安全审查不可用，操作已阻止")


def test_should_deny_when_confirm_channel_missing_or_denied():
    deps = DeveloperDeps(session_id="s", workspace=".", safety=_allow_safety)
    allowed, reason = asyncio.run(
        authorize_tool_call(deps, "c1", "write_file", Permission.CONFIRM, "写入", {})
    )
    assert (allowed, reason) == (False, "未提供确认通道，操作未执行")

    async def deny(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return False

    denied = DeveloperDeps(session_id="s", workspace=".", confirm=deny, safety=_allow_safety)
    allowed, reason = asyncio.run(
        authorize_tool_call(denied, "c1", "write_file", Permission.CONFIRM, "写入", {})
    )
    assert (allowed, reason) == (False, "用户拒绝了该操作")


def test_should_not_emit_events_when_emit_is_missing():
    deps = DeveloperDeps(session_id="s", workspace=".")
    asyncio.run(emit_tool_call(deps, "c1", "read_file", {}, Permission.SAFE))
    asyncio.run(emit_tool_result(deps, "c1", True, "已完成"))


def test_should_list_directory_and_emit_safe_events(workdir):
    (workdir / "b.txt").write_text("hello", encoding="utf-8")
    (workdir / "sub").mkdir()
    result, events = _run_tool("list_directory", _deps(workdir))
    assert result["ok"] is True
    assert result["path"] == str(workdir.resolve())
    assert result["truncated"] is False
    entries = result["entries"]
    assert isinstance(entries, list)
    assert [entry["name"] for entry in entries] == ["b.txt", "sub"]
    by_name = {entry["name"]: entry for entry in entries}
    assert by_name["b.txt"] == {"name": "b.txt", "type": "file", "size": 5}
    assert by_name["sub"] == {"name": "sub", "type": "dir", "size": None}
    assert isinstance(result["summary"], str) and result["summary"]
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    call, tool_result = events
    assert isinstance(call, ToolCall)
    assert call.call_id == "call-1"
    assert call.name == "list_directory"
    assert call.permission == Permission.SAFE
    assert call.arguments == {"path": "."}
    assert call.session_id == "s-1"
    assert isinstance(tool_result, ToolResult)
    assert tool_result.call_id == "call-1"
    assert tool_result.ok is True
    assert tool_result.summary == result["summary"]
    assert tool_result.output == result


def test_should_not_request_authorization_when_listing_or_reading(workdir):
    (workdir / "a.txt").write_text("hi", encoding="utf-8")

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        raise AssertionError("安全审查不应被调用")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        raise AssertionError("确认不应被调用")

    for tool, arguments in (("list_directory", {}), ("read_file", {"path": "a.txt"})):
        deps = _deps(workdir, confirm=confirm, safety=safety)
        result, events = _run_tool(tool, deps, arguments)
        assert result["ok"] is True
        assert events[0].permission == Permission.SAFE


def test_should_fail_when_listing_missing_path_or_file(workdir):
    (workdir / "a.txt").write_text("x", encoding="utf-8")
    missing, events = _run_tool("list_directory", _deps(workdir), {"path": "missing"})
    assert missing["ok"] is False
    assert "不存在" in str(missing["summary"])
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[1].ok is False
    not_dir, _ = _run_tool("list_directory", _deps(workdir), {"path": "a.txt"})
    assert not_dir["ok"] is False
    assert "不是目录" in str(not_dir["summary"])


def test_should_truncate_directory_entries_when_exceeding_limit(workdir):
    total = MAX_DIRECTORY_ENTRIES + 3
    for index in range(total):
        (workdir / f"f{index:03d}.txt").write_text("", encoding="utf-8")
    result, _ = _run_tool("list_directory", _deps(workdir))
    assert result["ok"] is True
    assert result["truncated"] is True
    entries = result["entries"]
    assert isinstance(entries, list)
    assert len(entries) == MAX_DIRECTORY_ENTRIES
    assert entries[0]["name"] == "f000.txt"
    assert "仅显示" in str(result["summary"])


def test_should_read_file_and_emit_safe_events(workdir):
    path = workdir / "note.txt"
    path.write_text("你好 LittleQ", encoding="utf-8")
    result, events = _run_tool("read_file", _deps(workdir), {"path": "note.txt"})
    assert result["ok"] is True
    assert result["path"] == str(path.resolve())
    assert result["content"] == "你好 LittleQ"
    assert result["truncated"] is False
    call, tool_result = events
    assert isinstance(call, ToolCall)
    assert call.permission == Permission.SAFE
    assert call.name == "read_file"
    assert call.arguments == {"path": "note.txt"}
    assert isinstance(tool_result, ToolResult)
    assert tool_result.ok is True
    assert tool_result.output == result


def test_should_truncate_file_content_when_exceeding_max_output_chars(workdir):
    (workdir / "big.txt").write_text("abcdefghij", encoding="utf-8")
    result, _ = _run_tool(
        "read_file",
        _deps(workdir, max_output_chars=4),
        {"path": "big.txt"},
    )
    assert result["ok"] is True
    assert result["content"] == "abcd"
    assert result["truncated"] is True
    assert "截断" in str(result["summary"])


def test_should_replace_invalid_utf8_when_reading_binary_like_file(workdir):
    (workdir / "bin.dat").write_bytes(b"ok\xff\xfe")
    result, _ = _run_tool("read_file", _deps(workdir), {"path": "bin.dat"})
    assert result["ok"] is True
    assert str(result["content"]).startswith("ok")
    assert "\ufffd" in str(result["content"])


def test_should_fail_when_reading_missing_file_or_directory(workdir):
    (workdir / "dir").mkdir()
    missing, events = _run_tool("read_file", _deps(workdir), {"path": "missing.txt"})
    assert missing["ok"] is False
    assert "不存在" in str(missing["summary"])
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[1].ok is False
    directory, _ = _run_tool("read_file", _deps(workdir), {"path": "dir"})
    assert directory["ok"] is False
    assert "目录" in str(directory["summary"])


def test_should_write_file_after_confirmation_when_approved(workdir):
    confirmations: list[tuple[str, str, str, dict[str, Any]]] = []

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        confirmations.append((call_id, tool, description, arguments))
        return True

    deps = _deps(workdir, confirm=confirm, call_prefix="parent")
    target = (workdir / "nested" / "out.txt").resolve()
    result, events = _run_tool(
        "write_file",
        deps,
        {"path": "nested/out.txt", "content": "你好"},
        call_id="child-1",
    )
    assert result["ok"] is True
    assert result["path"] == str(target)
    assert result["bytes_written"] == len("你好".encode())
    assert target.read_bytes() == "你好".encode()
    assert isinstance(result["summary"], str) and result["summary"]
    assert len(confirmations) == 1
    call_id, tool, description, arguments = confirmations[0]
    assert call_id == "parent:child-1"
    assert tool == "write_file"
    assert str(target) in description
    assert "共 2 个字符" in description
    assert arguments == {"path": str(target), "content": "你好"}
    call, tool_result = events
    assert isinstance(call, ToolCall)
    assert call.call_id == "parent:child-1"
    assert call.name == "write_file"
    assert call.permission == Permission.CONFIRM
    assert call.arguments == arguments
    assert isinstance(tool_result, ToolResult)
    assert tool_result.call_id == "parent:child-1"
    assert tool_result.ok is True


def test_should_accept_absolute_path_when_writing_file(workdir):
    target = (workdir / "other" / "abs.txt").resolve()

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return arguments["path"] == str(target)

    deps = _deps(workdir, confirm=confirm)
    result, _ = _run_tool(
        "write_file",
        deps,
        {"path": str(target), "content": "abs"},
    )
    assert result["ok"] is True
    assert target.read_text(encoding="utf-8") == "abs"


def test_should_not_write_when_confirmation_denied(workdir):
    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return False

    result, events = _run_tool(
        "write_file",
        _deps(workdir, confirm=confirm),
        {"path": "out.txt", "content": "x"},
    )
    assert result["ok"] is False
    assert "拒绝" in str(result["summary"])
    assert not (workdir / "out.txt").exists()
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[1].ok is False


def test_should_not_write_when_confirm_channel_missing(workdir):
    result, events = _run_tool(
        "write_file",
        _deps(workdir),
        {"path": "out.txt", "content": "x"},
    )
    assert result["ok"] is False
    assert "未提供确认通道" in str(result["summary"])
    assert not (workdir / "out.txt").exists()
    assert events[1].ok is False


def test_should_not_write_or_confirm_when_safety_rejects(workdir):
    safety_calls: list[str] = []
    confirm_calls: list[str] = []

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        safety_calls.append(tool)
        return SimpleNamespace(allowed=False, reason="禁止覆盖敏感文件")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        confirm_calls.append(call_id)
        return True

    result, events = _run_tool(
        "write_file",
        _deps(workdir, confirm=confirm, safety=safety),
        {"path": "out.txt", "content": "x"},
    )
    assert result["ok"] is False
    assert result["summary"] == "安全审查拒绝：禁止覆盖敏感文件"
    assert not (workdir / "out.txt").exists()
    assert safety_calls == ["write_file"]
    assert confirm_calls == []
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[1].ok is False


def test_should_fail_closed_when_safety_raises_in_write_file(workdir):
    confirm_calls: list[str] = []

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        raise RuntimeError("安全代理离线")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        confirm_calls.append(call_id)
        return True

    result, events = _run_tool(
        "write_file",
        _deps(workdir, confirm=confirm, safety=safety),
        {"path": "out.txt", "content": "x"},
    )
    assert result["ok"] is False
    assert result["summary"] == "安全审查不可用，操作已阻止"
    assert not (workdir / "out.txt").exists()
    assert confirm_calls == []
    assert events[1].ok is False


def test_should_review_with_safety_before_confirmation_in_write_file(workdir):
    order: list[str] = []

    async def safety(tool: str, description: str, arguments: dict[str, Any]) -> Any:
        order.append("safety")
        return SimpleNamespace(allowed=True, reason="")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        order.append("confirm")
        return True

    result, _ = _run_tool(
        "write_file",
        _deps(workdir, safety=safety, confirm=confirm),
        {"path": "x.txt", "content": "x"},
    )
    assert result["ok"] is True
    assert order == ["safety", "confirm"]


def test_should_fail_when_write_target_is_directory(workdir):
    (workdir / "dir").mkdir()

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    result, events = _run_tool(
        "write_file",
        _deps(workdir, confirm=confirm),
        {"path": "dir", "content": "x"},
    )
    assert result["ok"] is False
    assert "目录" in str(result["summary"])
    assert events[1].ok is False


def test_should_run_command_after_confirmation_when_approved(workdir):
    script = _script(workdir, "ok.py", "print('hello-command')\n")
    confirmations: list[tuple[str, str, str, dict[str, Any]]] = []

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        confirmations.append((call_id, tool, description, arguments))
        return True

    deps = _deps(workdir, confirm=confirm)
    command = _python_command(script)
    result, events = _run_tool("run_command", deps, {"command": command})
    assert result["ok"] is True
    assert result["exit_code"] == 0
    assert "hello-command" in str(result["stdout"])
    assert result["stderr"] == ""
    call, tool_result = events
    assert isinstance(call, ToolCall)
    assert call.permission == Permission.DANGEROUS
    assert call.name == "run_command"
    assert call.arguments["command"] == command
    assert call.arguments["cwd"] == str(workdir.resolve())
    assert call.arguments["timeout_seconds"] == DEFAULT_COMMAND_TIMEOUT_SECONDS
    assert isinstance(tool_result, ToolResult)
    assert tool_result.ok is True
    assert len(confirmations) == 1
    assert confirmations[0][1] == "run_command"
    assert str(workdir.resolve()) in confirmations[0][2]
    assert command[:40] in confirmations[0][2]
    assert confirmations[0][3] == call.arguments


def test_should_report_failure_when_command_exits_nonzero(workdir):
    script = _script(
        workdir,
        "fail.py",
        "import sys\nprint('bad', file=sys.stderr)\nsys.exit(3)\n",
    )

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    result, events = _run_tool(
        "run_command",
        _deps(workdir, confirm=confirm),
        {"command": _python_command(script)},
    )
    assert result["ok"] is False
    assert result["exit_code"] == 3
    assert "bad" in str(result["stderr"])
    assert "3" in str(result["summary"])
    assert events[1].ok is False


def test_should_terminate_and_fail_when_command_times_out(workdir):
    pid_file = workdir / "sleep.pid"
    script = _script(
        workdir,
        "sleep.py",
        (
            "import os, time\n"
            "from pathlib import Path\n"
            f"Path({str(pid_file)!r}).write_text(str(os.getpid()), encoding='utf-8')\n"
            "time.sleep(10)\n"
        ),
    )

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    started = time.perf_counter()
    result, events = _run_tool(
        "run_command",
        _deps(workdir, confirm=confirm),
        {"command": _python_command(script), "timeout_seconds": 0.2},
        call_id="call-timeout",
    )
    elapsed = time.perf_counter() - started
    assert result["ok"] is False
    assert "timeout" in str(result["error"]).lower()
    assert "超时" in str(result["summary"])
    assert isinstance(events[1], ToolResult)
    assert events[1].ok is False
    assert elapsed < 8
    assert pid_file.exists()
    pid = int(pid_file.read_text(encoding="utf-8").strip())
    assert not psutil.pid_exists(pid)


def test_should_reject_read_and_list_outside_workspace(workdir):
    outside_dir = workdir.parent / f"{workdir.name}-outside"
    outside_dir.mkdir()
    outside_file = outside_dir / "secret.txt"
    outside_file.write_text("top-secret", encoding="utf-8")
    try:
        escape, _ = _run_tool(
            "read_file",
            _deps(workdir),
            {"path": f"../{outside_dir.name}/secret.txt"},
        )
        assert escape["ok"] is False
        assert "超出工作区" in str(escape["summary"])
        assert "top-secret" not in str(escape.get("content", ""))

        absolute, _ = _run_tool("read_file", _deps(workdir), {"path": str(outside_file)})
        assert absolute["ok"] is False
        assert "超出工作区" in str(absolute["summary"])

        listing, _ = _run_tool("list_directory", _deps(workdir), {"path": ".."})
        assert listing["ok"] is False
        assert "超出工作区" in str(listing["summary"])

        inside = workdir / "inside.txt"
        inside.write_text("ok", encoding="utf-8")
        allowed, _ = _run_tool("read_file", _deps(workdir), {"path": str(inside)})
        assert allowed["ok"] is True
        assert allowed["content"] == "ok"
    finally:
        outside_file.unlink(missing_ok=True)
        outside_dir.rmdir()


def test_should_validate_cwd_before_confirming_command(workdir):
    script = _script(workdir, "cwd.py", "print('cwd-ok')\n")
    confirmations: list[dict[str, Any]] = []

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        confirmations.append(arguments)
        return True

    deps = _deps(workdir, confirm=confirm)
    missing, events = _run_tool(
        "run_command",
        deps,
        {"command": _python_command(script), "cwd": "missing"},
    )
    assert missing["ok"] is False
    assert "工作目录" in str(missing["summary"])
    assert confirmations == []
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[1].ok is False

    (workdir / "plain.txt").write_text("x", encoding="utf-8")
    not_dir, _ = _run_tool(
        "run_command",
        deps,
        {"command": _python_command(script), "cwd": "plain.txt"},
    )
    assert not_dir["ok"] is False
    assert confirmations == []


def test_should_resolve_relative_cwd_from_workspace(workdir):
    sub = workdir / "sub"
    sub.mkdir()
    script = _script(workdir, "where.py", "import os\nprint(os.getcwd())\n")

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    result, _ = _run_tool(
        "run_command",
        _deps(workdir, confirm=confirm),
        {"command": _python_command(script), "cwd": "sub"},
    )
    assert result["ok"] is True
    assert str(sub.resolve()).lower() in str(result["stdout"]).strip().lower()


def test_should_reject_empty_command_without_confirmation(workdir):
    confirmations: list[str] = []

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        confirmations.append(call_id)
        return True

    result, events = _run_tool(
        "run_command",
        _deps(workdir, confirm=confirm),
        {"command": "   "},
    )
    assert result["ok"] is False
    assert "命令不能为空" in str(result["summary"])
    assert confirmations == []
    assert [type(event) for event in events] == [ToolCall, ToolResult]
    assert events[1].ok is False


def test_should_return_failure_when_command_not_found(workdir):
    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    result, events = _run_tool(
        "run_command",
        _deps(workdir, confirm=confirm),
        {"command": "definitely-not-a-real-command-xyz-123"},
    )
    assert result["ok"] is False
    assert result["exit_code"] != 0
    assert isinstance(events[1], ToolResult)
    assert events[1].ok is False


def test_should_clamp_command_timeout_to_allowed_range(workdir):
    script = _script(workdir, "clamp.py", "print('ok')\n")
    captured: list[float] = []

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        captured.append(arguments["timeout_seconds"])
        return True

    deps = _deps(workdir, confirm=confirm)
    high, _ = _run_tool(
        "run_command",
        deps,
        {"command": _python_command(script), "timeout_seconds": 9999},
    )
    low, _ = _run_tool(
        "run_command",
        deps,
        {"command": _python_command(script), "timeout_seconds": 0.0},
    )
    assert high["ok"] is True
    assert low["ok"] is True
    assert captured == [MAX_COMMAND_TIMEOUT_SECONDS, MIN_COMMAND_TIMEOUT_SECONDS]


def test_should_strip_sensitive_environment_when_running_command(workdir, monkeypatch):
    monkeypatch.setenv("LITTLEQ_AUTH_TOKEN", "secret-lq")
    monkeypatch.setenv("LITTLEQ_TEST_FLAG", "1")
    monkeypatch.setenv("GITHUB_TOKEN", "secret-gh")
    monkeypatch.setenv("GH_TOKEN", "secret-gh2")
    monkeypatch.setenv("OTHER_ENV_FLAG", "visible")
    script = _script(
        workdir,
        "env.py",
        "import os\n"
        "names = ['LITTLEQ_AUTH_TOKEN', 'LITTLEQ_TEST_FLAG', 'GITHUB_TOKEN', 'GH_TOKEN']\n"
        "flags = ','.join('yes' if os.environ.get(n) else 'no' for n in names)\n"
        "print(flags + '|' + str(os.environ.get('LITTLEQ_TEST_FLAG')))\n"
        "print(str(os.environ.get('OTHER_ENV_FLAG')))\n",
    )

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    result, _ = _run_tool(
        "run_command",
        _deps(workdir, confirm=confirm),
        {"command": _python_command(script)},
    )
    assert result["ok"] is True
    lines = str(result["stdout"]).strip().splitlines()
    assert lines[0] == "no,no,no,no|None"
    assert lines[1] == "visible"


def test_should_truncate_command_output_tail_when_exceeding_max_output_chars(workdir):
    script = _script(
        workdir,
        "out.py",
        "import sys\n"
        "sys.stdout.write('0123456789ABCDEFGHIJ')\n"
        "sys.stderr.write('0123456789abcdefghij')\n",
    )

    async def confirm(
        call_id: str,
        tool: str,
        description: str,
        arguments: dict[str, Any],
    ) -> bool:
        return True

    result, _ = _run_tool(
        "run_command",
        _deps(workdir, confirm=confirm, max_output_chars=10),
        {"command": _python_command(script)},
    )
    assert result["ok"] is True
    assert result["stdout"] == "ABCDEFGHIJ"
    assert result["stderr"] == "abcdefghij"
