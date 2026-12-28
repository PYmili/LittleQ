from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any, Protocol

from littleq.protocol import ServerEvent

ConfirmFn = Callable[[str, str, str, dict[str, Any]], Awaitable[bool]]


class AgentService(Protocol):
    def chat(
        self,
        session_id: str,
        text: str,
        confirm: ConfirmFn | None = None,
    ) -> AsyncIterator[ServerEvent]: ...
