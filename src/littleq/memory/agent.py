"""Memory Agent 的依赖、输出模型与长期记忆管理工具。"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext

from littleq.memory.store import (
    MemoryRecord,
    MemoryStore,
    MemoryStoreError,
)

MEMORY_PREVIEW_CHARS = 800
MAX_SEARCH_LIMIT = 50
_STORAGE_ERRORS = (MemoryStoreError, sqlite3.Error, RuntimeError, OverflowError)


class MemoryUpdateResult(BaseModel):
    changed: bool = Field(description="本次复盘是否实际新增、修改、关联或删除了记忆")
    summary: str = Field(description="用中文简短说明本次记忆处理结果，或未修改的原因")


@dataclass
class MemoryDeps:
    store: MemoryStore


def _truncate_content(text: str, limit: int = MEMORY_PREVIEW_CHARS) -> str:
    if len(text) <= limit:
        return text
    return f"{text[:limit]}…[已截断]"


def _preview_payload(record: MemoryRecord) -> dict[str, object]:
    return {
        "id": record.id,
        "layer": record.layer,
        "title": record.title,
        "content": _truncate_content(record.content),
        "importance": record.importance,
        "deep_ids": record.deep_ids,
        "surface_ids": record.surface_ids,
    }


def _layer_label(layer: str) -> str:
    return "表层" if layer == "surface" else "深层"


def _store_error(exc: Exception) -> dict[str, object]:
    if isinstance(exc, MemoryStoreError):
        detail = str(exc)
    else:
        detail = "记忆存储暂不可用"
    return {"ok": False, "error": detail, "summary": f"记忆操作失败：{detail}"}


def _not_found(memory_id: int) -> dict[str, object]:
    return {
        "ok": False,
        "error": f"记忆不存在: {memory_id}",
        "summary": "记忆不存在",
    }


def register_memory_tools(agent: Agent) -> None:
    """向 Memory Agent 注册长期记忆的检索、增删改查与关联工具。"""

    @agent.tool
    async def search_memories(
        ctx: RunContext[MemoryDeps],
        query: str,
        layer: Literal["surface", "deep"] | None = None,
        limit: int = 10,
    ) -> dict[str, object]:
        """检索长期记忆；创建新记忆前先调用它查重，避免重复记录。"""
        clamped = max(1, min(limit, MAX_SEARCH_LIMIT))
        try:
            records = ctx.deps.store.search(query, layer=layer, limit=clamped)
        except _STORAGE_ERRORS as exc:
            return _store_error(exc)
        items = [_preview_payload(record) for record in records]
        return {
            "ok": True,
            "items": items,
            "summary": f"找到 {len(items)} 条记忆",
        }

    @agent.tool
    async def get_memory(ctx: RunContext[MemoryDeps], memory_id: int) -> dict[str, object]:
        """按 id 读取一条记忆的完整内容；修改或删除前可先用它确认目标。"""
        try:
            record = ctx.deps.store.get(memory_id)
        except _STORAGE_ERRORS as exc:
            return _store_error(exc)
        if record is None:
            return _not_found(memory_id)
        return {
            "ok": True,
            "memory": record.model_dump(),
            "summary": f"已读取{_layer_label(record.layer)}记忆 {record.id}",
        }

    @agent.tool
    async def create_memory(
        ctx: RunContext[MemoryDeps],
        layer: Literal["surface", "deep"],
        content: str,
        title: str = "",
        importance: int = 3,
        deep_ids: list[int] | None = None,
    ) -> dict[str, object]:
        """创建一条长期记忆；表层记忆精简（≤120 字符），深层记忆需要标题与完整内容。

        可在创建表层记忆时通过 deep_ids 关联已有深层记忆。
        """
        try:
            record = ctx.deps.store.create(
                layer=layer,
                content=content,
                title=title,
                importance=importance,
                deep_ids=tuple(deep_ids or ()),
            )
        except _STORAGE_ERRORS as exc:
            return _store_error(exc)
        return {
            "ok": True,
            "memory": record.model_dump(),
            "summary": f"已创建{_layer_label(record.layer)}记忆 {record.id}",
        }

    @agent.tool
    async def update_memory(
        ctx: RunContext[MemoryDeps],
        memory_id: int,
        title: str | None = None,
        content: str | None = None,
        importance: int | None = None,
        deep_ids: list[int] | None = None,
    ) -> dict[str, object]:
        """修改已有记忆的标题、内容、重要度或表层记忆关联的深层记忆（deep_ids 会替换原关联）。"""
        try:
            record = ctx.deps.store.update(
                memory_id,
                title=title,
                content=content,
                importance=importance,
                deep_ids=None if deep_ids is None else tuple(deep_ids),
            )
        except _STORAGE_ERRORS as exc:
            return _store_error(exc)
        if record is None:
            return _not_found(memory_id)
        return {
            "ok": True,
            "memory": record.model_dump(),
            "summary": f"已更新{_layer_label(record.layer)}记忆 {record.id}",
        }

    @agent.tool
    async def delete_memory(ctx: RunContext[MemoryDeps], memory_id: int) -> dict[str, object]:
        """删除一条记忆；只用于清理重复、过期或用户明确要求忘记的内容。"""
        try:
            deleted = ctx.deps.store.delete(memory_id)
        except _STORAGE_ERRORS as exc:
            return _store_error(exc)
        if not deleted:
            return _not_found(memory_id)
        return {
            "ok": True,
            "deleted": memory_id,
            "summary": f"已删除记忆 {memory_id}",
        }

    @agent.tool
    async def link_memories(
        ctx: RunContext[MemoryDeps],
        surface_id: int,
        deep_id: int,
    ) -> dict[str, object]:
        """把一条表层记忆关联到一条深层记忆，便于从精简总结追溯完整细节。"""
        try:
            created = ctx.deps.store.link(surface_id, deep_id)
        except _STORAGE_ERRORS as exc:
            return _store_error(exc)
        return {
            "ok": True,
            "created": created,
            "summary": (
                f"已关联表层记忆 {surface_id} 与深层记忆 {deep_id}"
                if created
                else "这两条记忆已经关联"
            ),
        }

    @agent.tool
    async def unlink_memories(
        ctx: RunContext[MemoryDeps],
        surface_id: int,
        deep_id: int,
    ) -> dict[str, object]:
        """取消一条表层记忆与一条深层记忆之间的关联。"""
        try:
            removed = ctx.deps.store.unlink(surface_id, deep_id)
        except _STORAGE_ERRORS as exc:
            return _store_error(exc)
        summary = (
            f"已取消表层记忆 {surface_id} 与深层记忆 {deep_id} 的关联"
            if removed
            else "这两条记忆之间没有关联"
        )
        return {"ok": True, "removed": removed, "summary": summary}
