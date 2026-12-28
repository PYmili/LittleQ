"""HTTP management API for LittleQ memories."""

import hmac
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from littleq.config import Settings
from littleq.memory.store import (
    DEFAULT_IMPORTANCE,
    MemoryLayer,
    MemoryNotFoundError,
    MemoryStore,
    MemoryValidationError,
)


class MemoryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    layer: MemoryLayer
    content: str
    title: str = ""
    importance: int = DEFAULT_IMPORTANCE
    deep_ids: list[int] = Field(default_factory=list)


class MemoryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    content: str | None = None
    importance: int | None = None
    deep_ids: list[int] | None = None


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="unauthorized",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _store_error(exc: MemoryValidationError | MemoryNotFoundError) -> HTTPException:
    if isinstance(exc, MemoryNotFoundError):
        return HTTPException(status_code=404, detail=str(exc) or "记忆不存在")
    return HTTPException(status_code=422, detail=str(exc))


def create_memory_router(settings: Settings, store: MemoryStore) -> APIRouter:
    expected_token = settings.token.encode("utf-8")

    def require_auth(
        authorization: Annotated[str | None, Header()] = None,
    ) -> None:
        if authorization is None:
            raise _unauthorized()
        parts = authorization.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise _unauthorized()
        if not hmac.compare_digest(parts[1].encode("utf-8"), expected_token):
            raise _unauthorized()

    router = APIRouter(
        prefix="/api/memories",
        tags=["memory"],
        dependencies=[Depends(require_auth)],
    )

    @router.get("")
    def list_memories(
        response: Response,
        layer: Annotated[Literal["surface", "deep"] | None, Query()] = None,
        q: Annotated[str, Query(max_length=200)] = "",
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> dict[str, object]:
        try:
            items, total = store.list(layer=layer, query=q, limit=limit, offset=offset)
        except (MemoryValidationError, MemoryNotFoundError) as exc:
            raise _store_error(exc) from exc
        response.headers["Cache-Control"] = "no-store"
        return {
            "items": [item.model_dump() for item in items],
            "total": total,
            "counts": store.counts(),
        }

    @router.get("/{memory_id}")
    def get_memory(memory_id: int, response: Response) -> dict[str, object]:
        try:
            record = store.get(memory_id)
        except (MemoryValidationError, MemoryNotFoundError) as exc:
            raise _store_error(exc) from exc
        if record is None:
            raise HTTPException(status_code=404, detail="记忆不存在")
        response.headers["Cache-Control"] = "no-store"
        return record.model_dump()

    @router.post("", status_code=201)
    def create_memory(payload: MemoryCreateRequest, response: Response) -> dict[str, object]:
        try:
            record = store.create(
                payload.layer,
                payload.content,
                title=payload.title,
                importance=payload.importance,
                deep_ids=payload.deep_ids,
            )
        except (MemoryValidationError, MemoryNotFoundError) as exc:
            raise _store_error(exc) from exc
        response.headers["Cache-Control"] = "no-store"
        return record.model_dump()

    @router.patch("/{memory_id}")
    def update_memory(
        memory_id: int, payload: MemoryUpdateRequest, response: Response
    ) -> dict[str, object]:
        try:
            record = store.update(
                memory_id,
                title=payload.title,
                content=payload.content,
                importance=payload.importance,
                deep_ids=payload.deep_ids,
            )
        except (MemoryValidationError, MemoryNotFoundError) as exc:
            raise _store_error(exc) from exc
        if record is None:
            raise HTTPException(status_code=404, detail="记忆不存在")
        response.headers["Cache-Control"] = "no-store"
        return record.model_dump()

    @router.delete("/{memory_id}", status_code=204)
    def delete_memory(memory_id: int) -> Response:
        try:
            deleted = store.delete(memory_id)
        except (MemoryValidationError, MemoryNotFoundError) as exc:
            raise _store_error(exc) from exc
        if not deleted:
            raise HTTPException(status_code=404, detail="记忆不存在")
        return Response(status_code=204, headers={"Cache-Control": "no-store"})

    return router
