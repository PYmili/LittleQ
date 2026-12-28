import asyncio
import hmac
import json
import logging
from typing import Any

from fastapi import APIRouter, WebSocket
from pydantic import ValidationError

from littleq.agent.factory import create_agent
from littleq.agent.service import AgentService, ConfirmFn
from littleq.config import Settings
from littleq.protocol import (
    AgentState,
    Cancel,
    Chat,
    ClientMessage,
    ConfirmRequest,
    ConfirmResponse,
    Error,
    Ping,
    Pong,
    Ready,
    ServerEvent,
    State,
    dump_server_event,
    parse_client_message,
)

logger = logging.getLogger(__name__)

KNOWN_CLIENT_TYPES = frozenset({"ping", "chat", "confirm_response", "cancel"})


class Connection:
    def __init__(self, websocket: WebSocket, agent: AgentService) -> None:
        self.websocket = websocket
        self.agent = agent
        self._send_lock = asyncio.Lock()
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._pending: dict[tuple[str, str], asyncio.Future[bool]] = {}
        self._sessions: set[str] = set()

    async def send(self, event: ServerEvent) -> None:
        async with self._send_lock:
            await self.websocket.send_text(dump_server_event(event))

    async def run(self) -> None:
        await self.send(Ready())
        try:
            while True:
                message = await self.websocket.receive()
                if message["type"] == "websocket.disconnect":
                    break
                text = message.get("text")
                if text is None:
                    await self.send(Error(code="invalid_message", message="text frame required"))
                    continue
                await self._handle_raw(text)
        finally:
            await self._shutdown()

    async def _shutdown(self) -> None:
        tasks = list(self._tasks.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks.clear()
        self._clear_all_pending()
        close_sessions = getattr(self.agent, "close_sessions", None)
        if callable(close_sessions) and self._sessions:
            try:
                await close_sessions(set(self._sessions))
            except Exception:
                logger.exception("failed to close sessions on disconnect")
        self._sessions.clear()

    def _clear_all_pending(self) -> None:
        for future in self._pending.values():
            if not future.done():
                future.cancel()
        self._pending.clear()

    def _clear_pending(self, session_id: str) -> None:
        keys = [key for key in self._pending if key[0] == session_id]
        for key in keys:
            future = self._pending.pop(key)
            if not future.done():
                future.cancel()

    async def _handle_raw(self, raw: str) -> None:
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            await self.send(Error(code="invalid_message", message="invalid JSON"))
            return
        if not isinstance(payload, dict) or "type" not in payload:
            await self.send(Error(code="invalid_message", message="missing message type"))
            return
        session_id = payload.get("session_id")
        session = session_id if isinstance(session_id, str) else None
        msg_type = payload.get("type")
        if not isinstance(msg_type, str) or msg_type not in KNOWN_CLIENT_TYPES:
            label = msg_type if isinstance(msg_type, str) else type(msg_type).__name__
            await self.send(
                Error(
                    session_id=session,
                    code="unsupported_message",
                    message=f"unsupported message type: {label}",
                )
            )
            return
        try:
            message = parse_client_message(raw)
        except ValidationError as exc:
            await self.send(
                Error(session_id=session, code="invalid_message", message=_format_validation(exc))
            )
            return
        await self._dispatch(message)

    async def _dispatch(self, message: ClientMessage) -> None:
        if isinstance(message, (Chat, Cancel, ConfirmResponse)):
            self._sessions.add(message.session_id)
        match message:
            case Ping():
                await self.send(Pong())
            case Chat():
                await self._start_chat(message.session_id, message.text)
            case Cancel():
                await self._cancel(message.session_id)
            case ConfirmResponse():
                future = self._pending.get((message.session_id, message.call_id))
                if future is not None and not future.done():
                    future.set_result(message.approved)

    async def _start_chat(self, session_id: str, text: str) -> None:
        cancelled = await self._cancel_task(session_id, notify=True)
        if cancelled:
            await self._close_session_workers(session_id)
        task = asyncio.create_task(self._run_chat(session_id, text))
        self._tasks[session_id] = task
        task.add_done_callback(lambda finished: self._task_done(session_id, finished))

    def _task_done(self, session_id: str, task: asyncio.Task[None]) -> None:
        if self._tasks.get(session_id) is task:
            self._tasks.pop(session_id, None)
        if not task.cancelled():
            task.exception()

    def _confirm_callback(self, session_id: str) -> ConfirmFn:
        async def confirm(
            call_id: str,
            tool: str,
            description: str,
            arguments: dict[str, Any],
        ) -> bool:
            future: asyncio.Future[bool] = asyncio.get_running_loop().create_future()
            key = (session_id, call_id)
            self._pending[key] = future
            try:
                await self.send(
                    ConfirmRequest(
                        session_id=session_id,
                        call_id=call_id,
                        tool=tool,
                        description=description,
                        arguments=arguments,
                    )
                )
                return await future
            finally:
                if self._pending.get(key) is future:
                    self._pending.pop(key, None)

        return confirm

    async def _run_chat(self, session_id: str, text: str) -> None:
        confirm = self._confirm_callback(session_id)
        try:
            async for event in self.agent.chat(session_id, text, confirm):
                await self.send(event)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("agent chat failed session_id=%s", session_id)
            await self.send(State(session_id=session_id, state=AgentState.IDLE))
            await self.send(Error(session_id=session_id, code="internal_error", message=str(exc)))
        finally:
            self._clear_pending(session_id)

    async def _cancel_task(self, session_id: str, *, notify: bool) -> bool:
        task = self._tasks.pop(session_id, None)
        if task is None or task.done():
            return False
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        self._clear_pending(session_id)
        if notify:
            await self.send(State(session_id=session_id, state=AgentState.IDLE))
            await self.send(
                Error(session_id=session_id, code="cancelled", message="turn cancelled")
            )
        return True

    async def _cancel(self, session_id: str) -> None:
        cancelled = await self._cancel_task(session_id, notify=True)
        await self._close_session_workers(session_id)
        if not cancelled:
            await self.send(State(session_id=session_id, state=AgentState.IDLE))

    async def _close_session_workers(self, session_id: str) -> None:
        close_sessions = getattr(self.agent, "close_sessions", None)
        if callable(close_sessions):
            try:
                await close_sessions({session_id})
            except Exception:
                logger.exception("failed to close session workers session_id=%s", session_id)


def _format_validation(exc: ValidationError) -> str:
    parts = []
    for error in exc.errors()[:5]:
        location = ".".join(str(item) for item in error.get("loc", ()))
        parts.append(f"{location}: {error.get('msg', 'invalid')}")
    return "; ".join(parts)[:500]


def create_ws_router(settings: Settings, agent: AgentService | None = None) -> APIRouter:
    router = APIRouter()
    agent_service = agent or create_agent(settings)

    @router.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        token = websocket.query_params.get("token", "")
        if not hmac.compare_digest(token.encode("utf-8"), settings.token.encode("utf-8")):
            await websocket.accept()
            await websocket.close(code=4401, reason="unauthorized")
            return
        await websocket.accept()
        await Connection(websocket, agent_service).run()

    return router
