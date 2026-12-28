from __future__ import annotations

import json
import logging
import os
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from littleq.protocol import Permission
from littleq.tools.development import (
    DeveloperDeps,
    authorize_tool_call,
    emit_tool_call,
    emit_tool_result,
    tool_call_id_for,
)
from littleq.workers.manager import worker_env

if TYPE_CHECKING:
    from pydantic_ai import RunContext
    from pydantic_ai.mcp import CallToolFunc, MCPToolset, ProcessToolCallback

logger = logging.getLogger(__name__)

DEFAULT_CHROME_DEVTOOLS_ARGS: tuple[str, ...] = (
    "-y",
    "chrome-devtools-mcp@latest",
    "--headless",
    "--isolated",
)
CHROME_DEVTOOLS_SAFE_TOOLS: frozenset[str] = frozenset(
    {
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
)
CHROME_DEVTOOLS_DANGEROUS_TOOLS: frozenset[str] = frozenset(
    {
        "evaluate_script",
        "upload_file",
    }
)
WINDOWS_SHELL_SUFFIXES = frozenset({".cmd", ".bat"})


def mcp_tool_permission(name: str) -> Permission:
    if name in CHROME_DEVTOOLS_SAFE_TOOLS:
        return Permission.SAFE
    if name in CHROME_DEVTOOLS_DANGEROUS_TOOLS:
        return Permission.DANGEROUS
    return Permission.CONFIRM


def build_chrome_devtools_toolset(
    *,
    process_tool_call: ProcessToolCallback | None = None,
    command: str = "npx",
    args: Sequence[str] = DEFAULT_CHROME_DEVTOOLS_ARGS,
    env: Mapping[str, str] | None = None,
    init_timeout: float = 30.0,
) -> MCPToolset | None:
    """构建 chrome-devtools MCP 工具集，命令不存在时返回 None 且不启动子进程。"""
    resolved = shutil.which(command)
    if resolved is None and Path(command).is_file():
        resolved = str(Path(command))
    if resolved is None:
        logger.warning("chrome-devtools MCP 命令不存在，已跳过：%s", command)
        return None
    argv = list(args)
    if os.name == "nt" and Path(resolved).suffix.lower() in WINDOWS_SHELL_SUFFIXES:
        final_command = "cmd.exe"
        final_args = ["/c", resolved, *argv]
    else:
        final_command = resolved
        final_args = argv
    from fastmcp.client.transports import StdioTransport
    from pydantic_ai.mcp import MCPToolset

    transport = StdioTransport(
        command=final_command,
        args=final_args,
        env=dict(env or worker_env()),
    )
    return MCPToolset(
        transport,
        id="chrome-devtools",
        process_tool_call=process_tool_call,
        init_timeout=init_timeout,
    )


def _preview_result(result: Any, max_chars: int) -> str:
    if isinstance(result, str):
        text = result
    else:
        try:
            text = json.dumps(result, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            text = str(result)
    if max_chars <= 0:
        return ""
    return text[:max_chars]


def make_mcp_process_tool_call() -> ProcessToolCallback:
    """返回 MCP 工具调用回调：统一执行事件、安全审查、用户确认与调用。"""

    async def process_tool_call(
        ctx: RunContext[Any],
        call_tool: CallToolFunc,
        name: str,
        args: dict[str, Any],
    ) -> Any:
        deps: DeveloperDeps = ctx.deps
        call_id = tool_call_id_for(deps, ctx.tool_call_id)
        permission = mcp_tool_permission(name)
        arguments = dict(args or {})
        await emit_tool_call(deps, call_id, name, arguments, permission)
        description = f"调用浏览器工具 {name}"
        allowed, reason = await authorize_tool_call(
            deps,
            call_id,
            name,
            permission,
            description,
            arguments,
        )
        if not allowed:
            await emit_tool_result(deps, call_id, False, reason)
            return f"浏览器工具 {name} 未执行：{reason}"
        try:
            result = await call_tool(name, args)
        except Exception as exc:
            logger.warning("chrome-devtools MCP tool failed tool=%s", name, exc_info=True)
            summary = f"浏览器工具 {name} 执行失败：{exc}"
            await emit_tool_result(deps, call_id, False, summary)
            return summary
        summary = f"浏览器工具 {name} 执行完成"
        preview = _preview_result(result, deps.max_output_chars)
        await emit_tool_result(deps, call_id, True, summary, preview)
        return result

    return process_tool_call
