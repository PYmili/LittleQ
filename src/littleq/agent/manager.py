import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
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
    UsageLimitExceeded,
    UsageLimits,
    capture_run_messages,
)

from littleq.agent.service import ConfirmFn
from littleq.agent.team import AgentTeam, SafetyDecision, build_safety_prompt
from littleq.emotion.state import EmotionState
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
from littleq.tools.development import DeveloperDeps
from littleq.workers.manager import WorkerManager

logger = logging.getLogger(__name__)

TOOL_PERMISSIONS: dict[str, Permission] = {
    "list_workers": Permission.SAFE,
    "delegate_task": Permission.CONFIRM,
    "task_status": Permission.SAFE,
    "wait_task": Permission.SAFE,
    "cancel_task": Permission.SAFE,
    "analyze_emotion": Permission.SAFE,
    "consult_identity": Permission.SAFE,
    "safety_review": Permission.SAFE,
    "create_plan": Permission.SAFE,
    "delegate_developer": Permission.SAFE,
}

DEFAULT_MAX_REQUESTS = 120
ERROR_USAGE_LIMIT_EXCEEDED = "usage_limit_exceeded"


def _usage_limit_message(limit: int | None) -> str:
    limit_text = str(limit) if limit is not None else "未知"
    return (
        f"已达到本轮模型请求上限（{limit_text} 次），任务已暂停并保留当前进度。"
        "请回复“继续”接着做，或调大 LITTLEQ_AGENT_MAX_REQUESTS 后重试。"
    )


@dataclass
class ManagerDeps:
    manager: WorkerManager
    confirm: ConfirmFn | None
    session_id: str
    emotion: EmotionState
    team: AgentTeam | None = None
    emit: Callable[[ServerEvent], Awaitable[None]] | None = None
    wait_tool_call_sent: Callable[[str], Awaitable[None]] | None = None
    max_output_chars: int = 8000


def _ctx_request_limit(ctx: RunContext[ManagerDeps]) -> int | None:
    limits = ctx.usage_limits
    return limits.request_limit if limits is not None else None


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


async def _review_safety(
    team: AgentTeam,
    action: str,
    description: str,
    arguments: dict[str, Any],
    *,
    usage: Any = None,
    usage_limits: Any = None,
) -> SafetyDecision:
    prompt = build_safety_prompt(action, description, arguments)
    try:
        if usage is None:
            result = await team.safety.run(prompt, usage_limits=usage_limits)
        else:
            result = await team.safety.run(prompt, usage=usage, usage_limits=usage_limits)
    except UsageLimitExceeded:
        logger.warning("safety agent reached request limit action=%s", action)
        return SafetyDecision(
            allowed=False,
            risk="high",
            reason="安全审查不可用：已达到本轮模型请求上限",
        )
    except Exception as exc:
        logger.exception("safety agent failed action=%s", action)
        return SafetyDecision(
            allowed=False,
            risk="high",
            reason=f"安全审查不可用：{exc}",
        )
    return result.output


class _EventChannel:
    """按序把 Agent 产出的协议事件投递给 chat 消费者，并支持嵌套工具实时发送事件。"""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[tuple[str, Any, asyncio.Event | None]] = asyncio.Queue()
        self._sent_lock = asyncio.Condition()
        self._sent_tool_calls: set[str] = set()

    async def emit(self, event: ServerEvent) -> None:
        delivered = asyncio.Event()
        self._queue.put_nowait(("event", event, delivered))
        await delivered.wait()
        if isinstance(event, ToolCall):
            async with self._sent_lock:
                self._sent_tool_calls.add(event.call_id)
                self._sent_lock.notify_all()

    async def wait_tool_call_sent(self, call_id: str) -> None:
        async with self._sent_lock:
            await self._sent_lock.wait_for(lambda: call_id in self._sent_tool_calls)

    def finish(self) -> None:
        self._queue.put_nowait(("done", None, None))

    def fail(self, code: str, message: str) -> None:
        self._queue.put_nowait(("error", (code, message), None))

    async def get(self) -> tuple[str, Any, asyncio.Event | None]:
        return await self._queue.get()


def _build_agent(model: Any) -> Agent:
    agent: Agent = Agent(
        model,
        deps_type=ManagerDeps,
        instructions=build_manager_instructions(),
        name="littleq_manager",
    )

    @agent.instructions
    def _emotion_state(ctx: RunContext[ManagerDeps]) -> str:
        return (
            f"当前小Q 的情绪状态：{ctx.deps.emotion.describe()}。"
            "这是此刻真实的状态，会影响表达，但不参与权限、确认与安全判断。"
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
        arguments = {"worker": worker, "task": task, "cwd": resolved_cwd}
        if ctx.deps.team is not None:
            decision = await _review_safety(
                ctx.deps.team,
                "delegate_task",
                description,
                arguments,
                usage=ctx.usage,
                usage_limits=ctx.usage_limits,
            )
            if not decision.allowed:
                return {
                    "ok": False,
                    "error": f"safety blocked: {decision.reason}",
                    "summary": f"安全审查拒绝：{decision.reason}",
                }
        approved = await confirm(ctx.tool_call_id, "delegate_task", description, arguments)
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

    @agent.tool
    async def analyze_emotion(
        ctx: RunContext[ManagerDeps],
        user_text: str,
    ) -> dict[str, object]:
        """分析用户消息中的情绪，更新小Q 的情感状态（mood / energy / affinity）并返回回应建议。"""
        team = ctx.deps.team
        if team is None:
            return {
                "ok": False,
                "error": "emotion agent unavailable",
                "summary": "情感分析 Agent 未启用",
            }
        state = ctx.deps.emotion
        prompt = f"用户消息：{user_text}\n小Q 当前情绪状态：{state.describe()}"
        try:
            result = await team.emotion.run(prompt, usage=ctx.usage, usage_limits=ctx.usage_limits)
        except UsageLimitExceeded:
            message = _usage_limit_message(_ctx_request_limit(ctx))
            return {"ok": False, "error": "usage_limit_exceeded", "summary": message}
        except Exception as exc:
            logger.exception("emotion agent failed session_id=%s", ctx.deps.session_id)
            return {"ok": False, "error": str(exc), "summary": f"情感分析失败：{exc}"}
        assessment = result.output
        state.apply(
            assessment.littleq_mood,
            assessment.energy_delta,
            assessment.affinity_delta,
        )
        if ctx.deps.emit is not None:
            if ctx.deps.wait_tool_call_sent is not None:
                await ctx.deps.wait_tool_call_sent(ctx.tool_call_id)
            await ctx.deps.emit(state.to_event(ctx.deps.session_id))
        return {
            "ok": True,
            "user_emotion": assessment.user_emotion,
            "littleq_mood": assessment.littleq_mood.value,
            "energy_delta": assessment.energy_delta,
            "affinity_delta": assessment.affinity_delta,
            "guidance": assessment.guidance,
            "mood": state.mood.value,
            "energy": state.energy,
            "affinity": state.affinity,
            "summary": f"用户情绪：{assessment.user_emotion}；小Q 情绪更新为 {state.mood.value}",
        }

    @agent.tool
    async def consult_identity(
        ctx: RunContext[ManagerDeps],
        situation: str,
    ) -> dict[str, object]:
        """在需要对齐小Q 的身份认知、立场或行为边界时，向 Identity Agent 咨询建议。"""
        team = ctx.deps.team
        if team is None:
            return {
                "ok": False,
                "error": "identity agent unavailable",
                "summary": "身份认知 Agent 未启用",
            }
        try:
            result = await team.identity.run(
                f"当前情境：{situation}",
                usage=ctx.usage,
                usage_limits=ctx.usage_limits,
            )
        except UsageLimitExceeded:
            message = _usage_limit_message(_ctx_request_limit(ctx))
            return {"ok": False, "error": "usage_limit_exceeded", "summary": message}
        except Exception as exc:
            logger.exception("identity agent failed session_id=%s", ctx.deps.session_id)
            return {"ok": False, "error": str(exc), "summary": f"身份咨询失败：{exc}"}
        guidance = result.output
        return {
            "ok": True,
            "stance": guidance.stance,
            "behavior": guidance.behavior,
            "boundaries": guidance.boundaries,
            "summary": guidance.behavior[:500] or guidance.stance[:500],
        }

    @agent.tool
    async def safety_review(
        ctx: RunContext[ManagerDeps],
        action: str,
        details: str = "",
    ) -> dict[str, object]:
        """在执行敏感操作前请 Safety Agent 预审，返回是否允许、风险等级、理由与条件。"""
        team = ctx.deps.team
        if team is None:
            return {
                "ok": False,
                "error": "safety agent unavailable",
                "summary": "安全审查 Agent 未启用",
            }
        decision = await _review_safety(
            team,
            action,
            details,
            {},
            usage=ctx.usage,
            usage_limits=ctx.usage_limits,
        )
        verdict = "允许" if decision.allowed else "拒绝"
        conditions = f"；条件：{'；'.join(decision.conditions)}" if decision.conditions else ""
        return {
            "ok": decision.allowed,
            "allowed": decision.allowed,
            "risk": decision.risk,
            "reason": decision.reason,
            "conditions": decision.conditions,
            "summary": f"{verdict}（风险 {decision.risk}）：{decision.reason}{conditions}"[:500],
        }

    @agent.tool
    async def create_plan(
        ctx: RunContext[ManagerDeps],
        goal: str,
        context: str = "",
    ) -> dict[str, object]:
        """为复杂或多步骤任务制定计划，返回目标、步骤、负责角色、风险与验收标准。"""
        team = ctx.deps.team
        if team is None:
            return {"ok": False, "error": "plan agent unavailable", "summary": "规划 Agent 未启用"}
        prompt = f"任务目标：{goal}"
        if context.strip():
            prompt += f"\n补充背景：{context}"
        try:
            result = await team.plan.run(prompt, usage=ctx.usage, usage_limits=ctx.usage_limits)
        except UsageLimitExceeded:
            message = _usage_limit_message(_ctx_request_limit(ctx))
            return {"ok": False, "error": "usage_limit_exceeded", "summary": message}
        except Exception as exc:
            logger.exception("plan agent failed session_id=%s", ctx.deps.session_id)
            return {"ok": False, "error": str(exc), "summary": f"任务规划失败：{exc}"}
        plan = result.output
        return {
            "ok": True,
            "goal": plan.goal,
            "steps": [step.model_dump() for step in plan.steps],
            "risks": plan.risks,
            "verification": plan.verification,
            "summary": f"已生成 {len(plan.steps)} 步计划：{plan.goal}"[:500],
        }

    @agent.tool
    async def delegate_developer(
        ctx: RunContext[ManagerDeps],
        task: str,
        cwd: str | None = None,
    ) -> dict[str, object]:
        """把文件读写、命令行、浏览器调试或软件开发任务交给 Developer Agent；
        内部风险操作仍会在执行前请求用户确认。"""
        team = ctx.deps.team
        if team is None:
            return {
                "ok": False,
                "error": "developer agent unavailable",
                "summary": "Developer Agent 未启用",
            }
        task_text = task.strip()
        if not task_text:
            return {"ok": False, "error": "task must not be empty", "summary": "任务说明不能为空"}
        try:
            resolved_cwd = ctx.deps.manager.resolve_cwd(cwd)
        except ValueError as exc:
            return {"ok": False, "error": str(exc), "summary": str(exc)}

        async def review(
            action: str, description: str, arguments: dict[str, Any]
        ) -> SafetyDecision:
            return await _review_safety(
                team,
                action,
                description,
                arguments,
                usage=ctx.usage,
                usage_limits=ctx.usage_limits,
            )

        if ctx.deps.wait_tool_call_sent is not None:
            await ctx.deps.wait_tool_call_sent(ctx.tool_call_id)
        developer_deps = DeveloperDeps(
            session_id=ctx.deps.session_id,
            workspace=resolved_cwd,
            confirm=ctx.deps.confirm,
            emit=ctx.deps.emit,
            safety=review,
            call_prefix=ctx.tool_call_id,
            max_output_chars=ctx.deps.max_output_chars,
        )
        try:
            result = await team.developer.run(
                task_text,
                deps=developer_deps,
                usage=ctx.usage,
                usage_limits=ctx.usage_limits,
            )
        except UsageLimitExceeded:
            message = _usage_limit_message(_ctx_request_limit(ctx))
            return {"ok": False, "error": "usage_limit_exceeded", "summary": message}
        except Exception as exc:
            logger.exception("developer agent failed session_id=%s", ctx.deps.session_id)
            return {"ok": False, "error": str(exc), "summary": f"Developer Agent 执行失败：{exc}"}
        output = str(result.output or "").strip()
        if developer_deps.had_failures:
            return {
                "ok": False,
                "error": "developer tool call failed or denied",
                "output": output,
                "cwd": resolved_cwd,
                "summary": output[:500] or "Developer Agent 有操作未完成",
            }
        return {
            "ok": True,
            "output": output,
            "cwd": resolved_cwd,
            "summary": output[:500] or "Developer Agent 已完成",
        }

    return agent


class ManagerAgent:
    def __init__(
        self,
        model: Any,
        worker_manager: WorkerManager,
        *,
        team: AgentTeam | None = None,
        max_output_chars: int = 8000,
        max_requests: int = DEFAULT_MAX_REQUESTS,
    ) -> None:
        if max_requests <= 0:
            raise ValueError("max_requests must be > 0")
        self._agent = _build_agent(model)
        self._worker_manager = worker_manager
        self._team = team
        self._max_output_chars = max_output_chars
        self._max_requests = max_requests
        self._history: dict[str, list[ModelMessage]] = {}
        self._emotions: dict[str, EmotionState] = {}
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
            channel = _EventChannel()
            confirm_cb: ConfirmFn | None = None
            if confirm is not None:
                raw_confirm = confirm

                async def ordered_confirm(
                    call_id: str,
                    tool: str,
                    description: str,
                    arguments: dict[str, Any],
                ) -> bool:
                    await channel.wait_tool_call_sent(call_id)
                    return await raw_confirm(call_id, tool, description, arguments)

                confirm_cb = ordered_confirm

            deps = ManagerDeps(
                manager=self._worker_manager,
                confirm=confirm_cb,
                session_id=session_id,
                emotion=self._emotions.setdefault(session_id, EmotionState()),
                team=self._team,
                emit=channel.emit,
                wait_tool_call_sent=channel.wait_tool_call_sent,
                max_output_chars=self._max_output_chars,
            )
            yield State(session_id=session_id, state=AgentState.THINKING)
            emitted_text = False

            async def produce() -> None:
                nonlocal emitted_text
                captured: list[ModelMessage] = []
                try:
                    with capture_run_messages() as captured:
                        async with self._agent.run_stream_events(
                            text,
                            deps=deps,
                            message_history=self._history.get(session_id),
                            usage_limits=UsageLimits(request_limit=self._max_requests),
                        ) as events:
                            async for event in events:
                                if isinstance(event, PartStartEvent) and isinstance(
                                    event.part, TextPart
                                ):
                                    if event.part.content:
                                        emitted_text = True
                                        await channel.emit(
                                            Token(session_id=session_id, text=event.part.content)
                                        )
                                elif isinstance(event, PartDeltaEvent) and isinstance(
                                    event.delta, TextPartDelta
                                ):
                                    if event.delta.content_delta:
                                        emitted_text = True
                                        await channel.emit(
                                            Token(
                                                session_id=session_id,
                                                text=event.delta.content_delta,
                                            )
                                        )
                                elif isinstance(event, FunctionToolCallEvent):
                                    part = event.part
                                    await channel.emit(
                                        ToolCall(
                                            session_id=session_id,
                                            call_id=part.tool_call_id,
                                            name=part.tool_name,
                                            arguments=_parse_arguments(part),
                                            permission=TOOL_PERMISSIONS.get(
                                                part.tool_name, Permission.DANGEROUS
                                            ),
                                        )
                                    )
                                elif isinstance(event, FunctionToolResultEvent):
                                    outcome = getattr(event.part, "outcome", "success")
                                    ok, summary, output = _summarize_tool_result(
                                        event.part.content, outcome
                                    )
                                    await channel.emit(
                                        ToolResult(
                                            session_id=session_id,
                                            call_id=event.tool_call_id,
                                            ok=ok,
                                            summary=summary,
                                            output=output,
                                        )
                                    )
                                elif isinstance(event, AgentRunResultEvent):
                                    self._history[session_id] = list(event.result.all_messages())
                                    if not emitted_text:
                                        output_text = str(event.result.output)
                                        if output_text:
                                            emitted_text = True
                                            await channel.emit(
                                                Token(session_id=session_id, text=output_text)
                                            )
                    channel.finish()
                except asyncio.CancelledError:
                    raise
                except UsageLimitExceeded:
                    if captured:
                        self._history[session_id] = list(captured)
                    logger.warning(
                        "manager agent reached request limit session_id=%s limit=%s",
                        session_id,
                        self._max_requests,
                    )
                    channel.fail(
                        ERROR_USAGE_LIMIT_EXCEEDED,
                        _usage_limit_message(self._max_requests),
                    )
                except Exception as exc:
                    logger.exception("manager agent failed session_id=%s", session_id)
                    channel.fail("internal_error", str(exc))

            producer = asyncio.create_task(produce())
            completed = False
            try:
                failed = False
                while True:
                    kind, payload, delivered = await channel.get()
                    if kind == "done":
                        break
                    if kind == "error":
                        failed = True
                        code, message = payload
                        yield State(session_id=session_id, state=AgentState.IDLE)
                        yield Error(
                            session_id=session_id,
                            code=code,
                            message=message,
                        )
                        break
                    yield payload
                    if delivered is not None:
                        delivered.set()
                if not failed:
                    completed = True
                    yield State(session_id=session_id, state=AgentState.IDLE)
                    yield Done(session_id=session_id, message_id=str(uuid.uuid4()))
            except asyncio.CancelledError:
                raise
            finally:
                if not producer.done():
                    producer.cancel()
                with suppress(Exception, asyncio.CancelledError):
                    await producer
                if not completed:
                    with suppress(Exception):
                        await self._worker_manager.cancel_session(session_id)
