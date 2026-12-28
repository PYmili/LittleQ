import asyncio
import hmac
import json
import logging
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from littleq.agent.service import AgentService, PlaceholderAgent
from littleq.config import Settings
from littleq.protocol import (
    AgentState,
    Cancel,
    Chat,
    ClientMessage,
    ConfirmResponse,
    Done,
    Error,
    Ping,
    Pong,
    Ready,
    ServerEvent,
    State,
    parse_client_message,
)

logger = logging.getLogger(__name__)

KNOWN_CLIENT_TYPES = {"ping", "chat", "confirm_response", "cancel"}


class Connection:
    def __init__(self, websocket: WebSocket, agent: AgentService) -> None:
        self.websocket = websocket
        self.agent = agent
        self._send_lock = asyncio.Lock()
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._pending: dict[str, asyncio.Future[bool]] = {}

    async def send(self, event: ServerEvent) -> None:
        async with self._send_lock:
            await self.websocket.send_text(event.model_dump_json(exclude_none=True))

    async def run(self) -> None:
        await self.send(Ready())
        try:
            while True:
                raw = await self.websocket.receive_text()
                await self._handle_raw(raw)
        except WebSocketDisconnect:
            pass
        finally:
            await self._shutdown()

    async def _shutdown(self) -> None:
        tasks = list(self._tasks.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks.clear()
        for future in self._pending.values():
            if not future.done():
                future.cancel()
        self._pending.clear()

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
        if not isinstance(session_id, str):
            session_id = None
        msg_type = payload.get("type")
        if msg_type not in KNOWN_CLIENT_TYPES:
            await self.send(
                Error(
                    session_id=session_id,
                    code="unsupported_message",
                    message=f"unsupported message type: {msg_type}",
                )
            )
            return
        try:
            message = parse_client_message(raw)
        except ValidationError as exc:
            await self.send(Error(session_id=session_id, code="invalid_message", message=str(exc)))
            return
        await self._dispatch(message)

    async def _dispatch(self, message: ClientMessage) -> None:
        match message:
            case Ping():
                await self.send(Pong())
            case Chat():
                await self._start_chat(message.session_id, message.text)
            case Cancel():
                await self._cancel(message.session_id)
            case ConfirmResponse():
                future = self._pending.get(message.call_id)
                if future is not None and not future.done():
                    future.set_result(message.approved)

    async def _start_chat(self, session_id: str, text: str) -> None:
        await self._cancel_task(session_id)
        task = asyncio.create_task(self._run_chat(session_id, text))
        self._tasks[session_id] = task
        task.add_done_callback(lambda finished: self._task_done(session_id, finished))

    def _task_done(self, session_id: str, task: asyncio.Task[None]) -> None:
        if self._tasks.get(session_id) is task:
            self._tasks.pop(session_id, None)
        if not task.cancelled() and task.exception() is not None:
            logger.error("chat task failed session_id=%s", session_id, exc_info=task.exception())

    async def _run_chat(self, session_id: str, text: str) -> None:
        try:
            async for event in self.agent.chat(session_id, text):
                await self.send(event)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("agent chat failed session_id=%s", session_id)
            await self.send(Error(session_id=session_id, code="internal_error", message=str(exc)))

    async def _cancel_task(self, session_id: str) -> None:
        task = self._tasks.pop(session_id, None)
        if task is None or task.done():
            return
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    async def _cancel(self, session_id: str) -> None:
        await self._cancel_task(session_id)
        await self.send(State(session_id=session_id, state=AgentState.IDLE))
        await self.send(Done(session_id=session_id, message_id=str(uuid.uuid4())))


def create_ws_router(settings: Settings, agent: AgentService | None = None) -> APIRouter:
    router = APIRouter()
    agent_service = agent or PlaceholderAgent()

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
