from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from pydantic_ai import Agent, RunContext

from littleq.protocol import Permission, ServerEvent, ToolCall, ToolResult
from littleq.workers.manager import terminate_process_tree, worker_env

logger = logging.getLogger(__name__)

ConfirmFn = Callable[[str, str, str, dict[str, Any]], Awaitable[bool]]
EmitFn = Callable[[ServerEvent], Awaitable[None]]


class SafetyVerdict(Protocol):
    allowed: bool
    reason: str


SafetyReviewFn = Callable[[str, str, dict[str, Any]], Awaitable[SafetyVerdict]]

DEVELOPER_TOOL_PERMISSIONS: dict[str, Permission] = {
    "list_directory": Permission.SAFE,
    "read_file": Permission.SAFE,
    "write_file": Permission.CONFIRM,
    "run_command": Permission.DANGEROUS,
}
DEFAULT_COMMAND_TIMEOUT_SECONDS = 30.0
MIN_COMMAND_TIMEOUT_SECONDS = 0.1
MAX_COMMAND_TIMEOUT_SECONDS = 120.0
MAX_DIRECTORY_ENTRIES = 200
COMMAND_PREVIEW_CHARS = 120


@dataclass
class DeveloperDeps:
    session_id: str
    workspace: str
    confirm: ConfirmFn | None = None
    emit: EmitFn | None = None
    safety: SafetyReviewFn | None = None
    call_prefix: str = ""
    max_output_chars: int = 8000
    command_timeout_seconds: float = DEFAULT_COMMAND_TIMEOUT_SECONDS
    had_failures: bool = False


def tool_call_id_for(deps: DeveloperDeps, raw_call_id: str) -> str:
    if not deps.call_prefix:
        return raw_call_id
    return f"{deps.call_prefix}:{raw_call_id}"


def resolve_workspace_path(workspace: str, path: str) -> Path:
    base = Path(workspace).expanduser().resolve()
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = base / candidate
    return candidate.resolve()


def resolve_safe_workspace_path(workspace: str, path: str) -> Path:
    base = Path(workspace).expanduser().resolve()
    target = resolve_workspace_path(workspace, path)
    if not target.is_relative_to(base):
        raise ValueError(f"路径超出工作区：{target}")
    return target


async def emit_tool_call(
    deps: DeveloperDeps,
    call_id: str,
    tool: str,
    arguments: dict[str, Any],
    permission: Permission,
) -> None:
    if deps.emit is None:
        return
    await deps.emit(
        ToolCall(
            session_id=deps.session_id,
            call_id=call_id,
            name=tool,
            arguments=arguments,
            permission=permission,
        )
    )


async def emit_tool_result(
    deps: DeveloperDeps,
    call_id: str,
    ok: bool,
    summary: str,
    output: Any = None,
) -> None:
    if deps.emit is None:
        return
    await deps.emit(
        ToolResult(
            session_id=deps.session_id,
            call_id=call_id,
            ok=ok,
            summary=summary,
            output=output,
        )
    )


async def authorize_tool_call(
    deps: DeveloperDeps,
    call_id: str,
    tool: str,
    permission: Permission,
    description: str,
    arguments: dict[str, Any],
) -> tuple[bool, str]:
    if permission == Permission.SAFE:
        return True, ""
    if deps.confirm is None:
        return False, "未提供确认通道，操作未执行"
    if deps.safety is None:
        return False, "安全审查不可用，操作已阻止"
    try:
        decision = await deps.safety(tool, description, arguments)
    except Exception:
        logger.warning("safety review failed tool=%s", tool, exc_info=True)
        return False, "安全审查不可用，操作已阻止"
    if not decision.allowed:
        return False, f"安全审查拒绝：{decision.reason}"
    try:
        approved = await deps.confirm(call_id, tool, description, arguments)
    except Exception:
        logger.warning("confirmation failed tool=%s", tool, exc_info=True)
        return False, "确认通道异常，操作未执行"
    if not approved:
        return False, "用户拒绝了该操作"
    return True, ""


def _failure(message: str, **extra: object) -> dict[str, object]:
    return {"ok": False, "error": message, "summary": message, **extra}


def _head(text: str, limit: int) -> tuple[str, bool]:
    if limit <= 0:
        return "", bool(text)
    if len(text) <= limit:
        return text, False
    return text[:limit], True


def _tail(text: str, limit: int) -> str:
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    return text[-limit:]


def _clamp_timeout(value: float) -> float:
    return max(MIN_COMMAND_TIMEOUT_SECONDS, min(float(value), MAX_COMMAND_TIMEOUT_SECONDS))


def _command_preview(command: str) -> str:
    preview = " ".join(command.split())
    if len(preview) > COMMAND_PREVIEW_CHARS:
        return preview[:COMMAND_PREVIEW_CHARS] + "…"
    return preview


async def _emit_call(
    deps: DeveloperDeps,
    call_id: str,
    tool: str,
    arguments: dict[str, Any],
    permission: Permission,
) -> None:
    try:
        await emit_tool_call(deps, call_id, tool, arguments, permission)
    except Exception:
        logger.warning("failed to emit tool_call tool=%s call_id=%s", tool, call_id, exc_info=True)


async def _emit_result(
    deps: DeveloperDeps,
    call_id: str,
    result: dict[str, object],
) -> dict[str, object]:
    if not bool(result.get("ok")):
        deps.had_failures = True
    try:
        await emit_tool_result(
            deps,
            call_id,
            bool(result.get("ok")),
            str(result.get("summary", "")),
            result,
        )
    except Exception:
        logger.warning("failed to emit tool_result call_id=%s", call_id, exc_info=True)
    return result


DIRECTORY_SCAN_LIMIT = MAX_DIRECTORY_ENTRIES * 5


def _directory_entries(target: Path) -> tuple[list[dict[str, object]], bool]:
    entries: list[dict[str, object]] = []
    truncated = False
    with os.scandir(target) as iterator:
        for entry in iterator:
            if len(entries) >= DIRECTORY_SCAN_LIMIT:
                truncated = True
                break
            try:
                if entry.is_dir(follow_symlinks=False):
                    entries.append({"name": entry.name, "type": "dir", "size": None})
                elif entry.is_file(follow_symlinks=False):
                    entries.append(
                        {
                            "name": entry.name,
                            "type": "file",
                            "size": entry.stat(follow_symlinks=False).st_size,
                        }
                    )
                else:
                    entries.append({"name": entry.name, "type": "other", "size": None})
            except OSError:
                entries.append({"name": entry.name, "type": "other", "size": None})
    entries.sort(key=lambda item: str(item["name"]).lower())
    if len(entries) > MAX_DIRECTORY_ENTRIES:
        truncated = True
        entries = entries[:MAX_DIRECTORY_ENTRIES]
    return entries, truncated


def _list_directory_result(target: Path) -> dict[str, object]:
    if not target.exists():
        return _failure(f"目录不存在：{target}", path=str(target))
    if not target.is_dir():
        return _failure(f"路径不是目录：{target}", path=str(target))
    entries, truncated = _directory_entries(target)
    summary = f"已列出目录 {target}，共 {len(entries)} 项"
    if truncated:
        summary += f"（仅显示前 {MAX_DIRECTORY_ENTRIES} 项）"
    return {
        "ok": True,
        "path": str(target),
        "entries": entries,
        "truncated": truncated,
        "summary": summary,
    }


def _read_file_result(target: Path, max_chars: int) -> dict[str, object]:
    if not target.exists():
        return _failure(f"文件不存在：{target}", path=str(target))
    if target.is_dir():
        return _failure(f"路径是目录，无法读取：{target}", path=str(target))
    max_bytes = max(max_chars * 4, 4096)
    with target.open("rb") as handle:
        data = handle.read(max_bytes + 1)
    size = target.stat().st_size
    truncated = size > max_bytes or len(data) > max_bytes
    text = data[:max_bytes].decode("utf-8", errors="replace")
    content, text_truncated = _head(text, max_chars)
    truncated = truncated or text_truncated
    summary = f"已读取文件 {target}，共 {len(content)} 个字符"
    if truncated:
        summary += "（内容已截断）"
    return {
        "ok": True,
        "path": str(target),
        "content": content,
        "truncated": truncated,
        "summary": summary,
    }


async def _read_stream_tail(
    stream: asyncio.StreamReader,
    limit_bytes: int,
) -> bytes:
    buffer = bytearray()
    while True:
        chunk = await stream.read(8192)
        if not chunk:
            break
        buffer.extend(chunk)
        if len(buffer) > limit_bytes:
            del buffer[: len(buffer) - limit_bytes]
    return bytes(buffer)


async def _execute_command(
    command: str,
    cwd: Path,
    timeout: float,
    max_output_chars: int,
) -> dict[str, object]:
    proc = await asyncio.create_subprocess_shell(
        command,
        cwd=str(cwd),
        env=worker_env(),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    limit_bytes = max(max_output_chars * 4, 4096)
    stdout_task = asyncio.create_task(_read_stream_tail(proc.stdout, limit_bytes))
    stderr_task = asyncio.create_task(_read_stream_tail(proc.stderr, limit_bytes))
    wait_task = asyncio.create_task(proc.wait())
    tasks = (stdout_task, stderr_task, wait_task)

    async def cleanup() -> None:
        await terminate_process_tree(proc)
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    try:
        stdout_bytes, stderr_bytes, exit_code = await asyncio.wait_for(
            asyncio.gather(*tasks), timeout=timeout
        )
    except TimeoutError:
        await cleanup()
        return {
            "ok": False,
            "error": f"command timeout after {timeout} seconds",
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "summary": f"命令执行超时（{timeout:g} 秒），已终止进程",
        }
    except asyncio.CancelledError:
        await cleanup()
        raise
    except Exception:
        await cleanup()
        raise
    stdout = _tail(
        stdout_bytes.decode("utf-8", errors="replace").replace("\r\n", "\n"),
        max_output_chars,
    )
    stderr = _tail(
        stderr_bytes.decode("utf-8", errors="replace").replace("\r\n", "\n"),
        max_output_chars,
    )
    code = exit_code if exit_code is not None else -1
    ok = code == 0
    summary = "命令执行成功（退出码 0）" if ok else f"命令执行失败（退出码 {code}）"
    return {
        "ok": ok,
        "exit_code": code,
        "stdout": stdout,
        "stderr": stderr,
        "summary": summary,
    }


def register_developer_tools(agent: Agent) -> None:
    """向 Developer Agent 注册文件、目录与命令工具。"""

    @agent.tool
    async def list_directory(
        ctx: RunContext[DeveloperDeps],
        path: str = ".",
    ) -> dict[str, object]:
        """列出工作区目录中的文件与子目录（最多 200 项）。"""
        deps = ctx.deps
        call_id = tool_call_id_for(deps, ctx.tool_call_id)
        permission = DEVELOPER_TOOL_PERMISSIONS["list_directory"]
        await _emit_call(deps, call_id, "list_directory", {"path": path}, permission)
        try:
            target = resolve_safe_workspace_path(deps.workspace, path)
            result = await asyncio.to_thread(_list_directory_result, target)
        except Exception as exc:
            result = _failure(f"列出目录失败：{exc}")
        return await _emit_result(deps, call_id, result)

    @agent.tool
    async def read_file(ctx: RunContext[DeveloperDeps], path: str) -> dict[str, object]:
        """读取工作区中的 UTF-8 文本文件（超过上限会截断）。"""
        deps = ctx.deps
        call_id = tool_call_id_for(deps, ctx.tool_call_id)
        permission = DEVELOPER_TOOL_PERMISSIONS["read_file"]
        await _emit_call(deps, call_id, "read_file", {"path": path}, permission)
        try:
            target = resolve_safe_workspace_path(deps.workspace, path)
            result = await asyncio.to_thread(_read_file_result, target, deps.max_output_chars)
        except Exception as exc:
            result = _failure(f"读取文件失败：{exc}")
        return await _emit_result(deps, call_id, result)

    @agent.tool
    async def write_file(
        ctx: RunContext[DeveloperDeps],
        path: str,
        content: str,
    ) -> dict[str, object]:
        """写入文本文件（自动创建父目录）；需要安全审查与用户确认。"""
        deps = ctx.deps
        call_id = tool_call_id_for(deps, ctx.tool_call_id)
        permission = DEVELOPER_TOOL_PERMISSIONS["write_file"]
        try:
            target = resolve_workspace_path(deps.workspace, path)
        except Exception as exc:
            await _emit_call(
                deps,
                call_id,
                "write_file",
                {"path": path, "content": content},
                permission,
            )
            return await _emit_result(deps, call_id, _failure(f"路径解析失败：{exc}"))
        arguments: dict[str, Any] = {"path": str(target), "content": content}
        await _emit_call(deps, call_id, "write_file", arguments, permission)
        description = f"写入文件 {target}（共 {len(content)} 个字符）"
        allowed, reason = await authorize_tool_call(
            deps,
            call_id,
            "write_file",
            permission,
            description,
            arguments,
        )
        if not allowed:
            return await _emit_result(
                deps,
                call_id,
                _failure(reason, path=str(target)),
            )
        try:
            if target.is_dir():
                result = _failure(f"路径是目录，无法写入：{target}", path=str(target))
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                data = content.encode("utf-8")
                target.write_bytes(data)
                result = {
                    "ok": True,
                    "path": str(target),
                    "bytes_written": len(data),
                    "summary": f"已写入文件 {target}（{len(data)} 字节）",
                }
        except Exception as exc:
            result = _failure(f"写入文件失败：{exc}", path=str(target))
        return await _emit_result(deps, call_id, result)

    @agent.tool
    async def run_command(
        ctx: RunContext[DeveloperDeps],
        command: str,
        cwd: str | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, object]:
        """在工作区目录执行命令行；需要安全审查与用户确认，带超时与输出截断。"""
        deps = ctx.deps
        call_id = tool_call_id_for(deps, ctx.tool_call_id)
        permission = DEVELOPER_TOOL_PERMISSIONS["run_command"]
        raw_timeout = deps.command_timeout_seconds if timeout_seconds is None else timeout_seconds
        timeout = _clamp_timeout(raw_timeout)
        cwd_value = cwd if cwd is not None else "."
        cwd_path: Path | None = None
        cwd_error: str | None = None
        try:
            cwd_path = resolve_workspace_path(deps.workspace, cwd_value)
            cwd_display = str(cwd_path)
            if not cwd_path.is_dir():
                cwd_error = f"工作目录不存在或不是目录：{cwd_path}"
        except Exception as exc:
            cwd_display = cwd if cwd is not None else deps.workspace
            cwd_error = f"工作目录解析失败：{exc}"
        arguments: dict[str, Any] = {
            "command": command,
            "cwd": cwd_display,
            "timeout_seconds": timeout,
        }
        await _emit_call(deps, call_id, "run_command", arguments, permission)
        if not command.strip():
            return await _emit_result(deps, call_id, _failure("命令不能为空"))
        if cwd_error is not None or cwd_path is None:
            return await _emit_result(deps, call_id, _failure(cwd_error or "工作目录无效"))
        preview = _command_preview(command)
        description = f"在目录 {cwd_path} 执行命令（超时 {timeout:g} 秒）：{preview}"
        allowed, reason = await authorize_tool_call(
            deps,
            call_id,
            "run_command",
            permission,
            description,
            arguments,
        )
        if not allowed:
            return await _emit_result(deps, call_id, _failure(reason))
        try:
            result = await _execute_command(command, cwd_path, timeout, deps.max_output_chars)
        except Exception as exc:
            result = _failure(f"命令执行失败：{exc}")
        return await _emit_result(deps, call_id, result)
