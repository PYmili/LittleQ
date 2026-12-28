import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from pydantic_ai import (
    Agent,
    AgentRunResultEvent,
    FunctionToolCallEvent,
    FunctionToolResultEvent,
    ModelMessage,
    PartDeltaEvent,
    PartStartEvent,
    RunContext,
    TextPart,
    TextPartDelta,
)

from littleq.agent.service import ConfirmFn
from littleq.prompts import build_manager_instructions
from littleq.protocol import (
    AgentState,
    Done,
    Error,
    Permission,
    ServerEvent,
    State,
    Token,
    ToolCall,
    ToolResult,
)
from littleq.workers.manager import WorkerManager

logger = logging.getLogger(__name__)

TOOL_PERMISSIONS: dict[str, Permission] = {
    "list_workers": Permission.SAFE,
    "delegate_task": Permission.CONFIRM,
    "task_status": Permission.SAFE,
    "wait_task": Permission.SAFE,
    "cancel_task": Permission.SAFE,
}


@dataclass
class ManagerDeps:
    manager: WorkerManager
    confirm: ConfirmFn | None
    session_id: str


def _parse_arguments(part: Any) -> dict[str, Any]:
    args = part.args
    if isinstance(args, dict):
        return args
    if isinstance(args, str) and args.strip():
        try:
            parsed = json.loads(args)
        except json.JSONDecodeError:
            return {"raw": args}
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    return {}


def _format_tool_error(content: Any) -> str:
    if isinstance(content, list):
        parts = []
        for item in content[:5]:
            if isinstance(item, dict):
                loc = ".".join(str(part) for part in item.get("loc", ()))
                msg = item.get("msg") or item.get("type") or "invalid"
                parts.append(f"{loc}: {msg}" if loc else str(msg))
            else:
                parts.append(str(item))
        return "; ".join(parts)[:500] or "工具调用失败"
    if isinstance(content, str):
        return content[:500]
    return str(content)[:500]


def _summarize_tool_result(content: Any, outcome: str = "success") -> tuple[bool, str, Any]:
    if outcome != "success":
        return False, _format_tool_error(content), content
    data = content
    if isinstance(content, str):
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            data = content
    if isinstance(data, dict):
        ok = bool(data.get("ok", True))
        summary = str(data.get("summary") or data.get("error") or "已完成")
        return ok, summary[:500], data
    return True, str(content)[:500], content


def _build_agent(model: Any) -> Agent:
    agent: Agent = Agent(
        model,
        deps_type=ManagerDeps,
        instructions=build_manager_instructions(),
        name="littleq_manager",
    )

    @agent.tool
    async def list_workers(ctx: RunContext[ManagerDeps]) -> list[dict[str, object]]:
        """列出本机可用的 Agent CLI Worker 及其适用场景。"""
        return ctx.deps.manager.list_workers()

    @agent.tool
    async def delegate_task(
        ctx: RunContext[ManagerDeps],
        worker: str,
        task: str,
        cwd: str | None = None,
    ) -> dict[str, object]:
        """把一项具体任务派发给指定 CLI Worker 在子进程中执行；需要用户确认后才会启动。

        worker 是 Worker 名称（可用 list_workers 查询）；task 是自包含的任务说明；
        cwd 是可选工作目录，不传则使用用户主目录。
        """
        confirm = ctx.deps.confirm
        if confirm is None:
            return {
                "ok": False,
                "error": "confirmation unavailable",
                "summary": "未提供确认通道，任务未派发",
            }
        try:
            resolved_cwd = ctx.deps.manager.resolve_cwd(cwd)
        except ValueError as exc:
            return {"ok": False, "error": str(exc), "summary": str(exc)}
        preview = " ".join(task.split())[:120]
        description = f"启动 Worker「{worker}」在 {resolved_cwd} 执行任务：{preview}"
        approved = await confirm(
            ctx.tool_call_id,
            "delegate_task",
            description,
            {"worker": worker, "task": task, "cwd": resolved_cwd},
        )
        if not approved:
            return {"ok": False, "error": "user denied", "summary": "用户拒绝了任务派发"}
        try:
            record = await ctx.deps.manager.delegate(
                worker,
                task,
                resolved_cwd,
                session_id=ctx.deps.session_id,
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc), "summary": f"任务派发失败：{exc}"}
        return {
            "ok": True,
            "task_id": record["task_id"],
            "status": record["status"],
            "summary": f"已把任务 {record['task_id']} 派发给 {worker}",
        }

    @agent.tool
    async def task_status(ctx: RunContext[ManagerDeps], task_id: str) -> dict[str, object]:
        """查询指定任务的当前状态、退出码与输出尾部。"""
        try:
            record = ctx.deps.manager.status(task_id, session_id=ctx.deps.session_id)
        except Exception as exc:
            return {"ok": False, "error": str(exc), "summary": f"查询任务失败：{exc}"}
        summary = f"任务 {task_id} 当前状态：{record['status']}"
        return {"ok": True, **record, "summary": summary}

    @agent.tool
    async def wait_task(
        ctx: RunContext[ManagerDeps],
        task_id: str,
        timeout_seconds: float = 120,
    ) -> dict[str, object]:
        """等待指定任务结束或超时（默认 120 秒）；任务仍在运行时返回 running，可再次调用。"""
        try:
            record = await ctx.deps.manager.wait(
                task_id, timeout_seconds, session_id=ctx.deps.session_id
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc), "summary": f"等待任务失败：{exc}"}
        status = record["status"]
        if status == "running":
            return {
                "ok": False,
                **record,
                "summary": f"任务 {task_id} 仍在运行（等待超时），可再次调用 wait_task",
            }
        summary = f"任务 {task_id} 状态：{status}"
        if record.get("error"):
            summary += f"（{record['error']}）"
        return {"ok": status == "succeeded", **record, "summary": summary}

    @agent.tool
    async def cancel_task(ctx: RunContext[ManagerDeps], task_id: str) -> dict[str, object]:
        """终止指定任务的 Worker 子进程树并标记为 cancelled。"""
        try:
            record = await ctx.deps.manager.cancel(task_id, session_id=ctx.deps.session_id)
        except Exception as exc:
            return {"ok": False, "error": str(exc), "summary": f"取消任务失败：{exc}"}
        if record["status"] == "cancelled":
            summary = f"任务 {task_id} 已取消"
        else:
            summary = f"任务 {task_id} 当前状态：{record['status']}，无需取消"
        return {"ok": True, **record, "summary": summary}

    return agent


class ManagerAgent:
    def __init__(self, model: Any, worker_manager: WorkerManager) -> None:
        self._agent = _build_agent(model)
        self._worker_manager = worker_manager
        self._history: dict[str, list[ModelMessage]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def close_sessions(self, session_ids: set[str]) -> None:
        for session_id in session_ids:
            await self._worker_manager.cancel_session(session_id)

    async def shutdown(self) -> None:
        await self._worker_manager.cancel_all()

    async def chat(
        self,
        session_id: str,
        text: str,
        confirm: ConfirmFn | None = None,
    ) -> AsyncIterator[ServerEvent]:
        lock = self._locks.setdefault(session_id, asyncio.Lock())
        async with lock:
            deps = ManagerDeps(
                manager=self._worker_manager,
                confirm=confirm,
                session_id=session_id,
            )
            yield State(session_id=session_id, state=AgentState.THINKING)
            emitted_text = False
            completed = False
            try:
                async with self._agent.run_stream_events(
                    text,
                    deps=deps,
                    message_history=self._history.get(session_id),
                ) as events:
                    async for event in events:
                        if isinstance(event, PartStartEvent) and isinstance(event.part, TextPart):
                            if event.part.content:
                                emitted_text = True
                                yield Token(session_id=session_id, text=event.part.content)
                        elif isinstance(event, PartDeltaEvent) and isinstance(
                            event.delta, TextPartDelta
                        ):
                            if event.delta.content_delta:
                                emitted_text = True
                                yield Token(session_id=session_id, text=event.delta.content_delta)
                        elif isinstance(event, FunctionToolCallEvent):
                            part = event.part
                            yield ToolCall(
                                session_id=session_id,
                                call_id=part.tool_call_id,
                                name=part.tool_name,
                                arguments=_parse_arguments(part),
                                permission=TOOL_PERMISSIONS.get(
                                    part.tool_name, Permission.DANGEROUS
                                ),
                            )
                        elif isinstance(event, FunctionToolResultEvent):
                            outcome = getattr(event.part, "outcome", "success")
                            ok, summary, output = _summarize_tool_result(
                                event.part.content, outcome
                            )
                            yield ToolResult(
                                session_id=session_id,
                                call_id=event.tool_call_id,
                                ok=ok,
                                summary=summary,
                                output=output,
                            )
                        elif isinstance(event, AgentRunResultEvent):
                            self._history[session_id] = list(event.result.all_messages())
                            if not emitted_text:
                                output_text = str(event.result.output)
                                if output_text:
                                    emitted_text = True
                                    yield Token(session_id=session_id, text=output_text)
                completed = True
                yield State(session_id=session_id, state=AgentState.IDLE)
                yield Done(session_id=session_id, message_id=str(uuid.uuid4()))
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("manager agent failed session_id=%s", session_id)
                yield State(session_id=session_id, state=AgentState.IDLE)
                yield Error(session_id=session_id, code="internal_error", message=str(exc))
            finally:
                if not completed:
                    with suppress(Exception):
                        await self._worker_manager.cancel_session(session_id)
