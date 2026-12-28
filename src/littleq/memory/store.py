"""SQLite-backed two-layer long-term memory store for LittleQ."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, cast

from pydantic import BaseModel, Field

MemoryLayer = Literal["surface", "deep"]

MAX_SURFACE_CHARS = 120
MAX_DEEP_CHARS = 20000
MAX_TITLE_CHARS = 80
MIN_IMPORTANCE = 1
MAX_IMPORTANCE = 5
DEFAULT_IMPORTANCE = 3
MAX_LINKS_PER_MEMORY = 100

_MAX_LIST_LIMIT = 200
_MAX_SEARCH_LIMIT = 50
_MAX_FTS_TERMS = 24
_MAX_SQLITE_INT = 2**63 - 1
_CHUNK_PATTERN = re.compile(r"[^\s\W]+", re.UNICODE)
_MEMORY_COLUMNS = "id, layer, title, content, importance, created_at, updated_at"

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    layer TEXT NOT NULL CHECK(layer IN ('surface', 'deep')),
    title TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL CHECK(length(trim(content)) > 0),
    importance INTEGER NOT NULL DEFAULT 3 CHECK(importance BETWEEN 1 AND 5),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_memories_layer_updated
    ON memories(layer, updated_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_memories_importance_updated
    ON memories(importance DESC, updated_at DESC, id DESC);

CREATE TABLE IF NOT EXISTS memory_links (
    surface_id INTEGER NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
    deep_id INTEGER NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (surface_id, deep_id),
    CHECK(surface_id <> deep_id)
) WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS idx_memory_links_deep
    ON memory_links(deep_id, surface_id);

CREATE TABLE IF NOT EXISTS memory_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
    title,
    content,
    content='memories',
    content_rowid='id',
    tokenize='trigram'
);

CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
    INSERT INTO memories_fts(rowid, title, content)
    VALUES (new.id, new.title, new.content);
END;

CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
    INSERT INTO memories_fts(memories_fts, rowid, title, content)
    VALUES ('delete', old.id, old.title, old.content);
END;

CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE OF title, content ON memories BEGIN
    INSERT INTO memories_fts(memories_fts, rowid, title, content)
    VALUES ('delete', old.id, old.title, old.content);
    INSERT INTO memories_fts(rowid, title, content)
    VALUES (new.id, new.title, new.content);
END;
"""


class MemoryStoreError(Exception):
    """Base class for memory store errors."""


class MemoryNotFoundError(MemoryStoreError):
    """Raised when a referenced memory does not exist."""


class MemoryValidationError(MemoryStoreError):
    """Raised when memory input violates validation rules."""


class MemoryRecord(BaseModel):
    id: int
    layer: MemoryLayer
    title: str
    content: str
    importance: int
    created_at: str
    updated_at: str
    deep_ids: list[int] = Field(default_factory=list)
    surface_ids: list[int] = Field(default_factory=list)


@dataclass(frozen=True)
class RecallResult:
    surface: list[MemoryRecord]
    deep: list[MemoryRecord]


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _placeholders(count: int) -> str:
    return ",".join("?" for _ in range(count))


def _validate_layer(layer: object) -> MemoryLayer:
    if layer not in ("surface", "deep"):
        raise MemoryValidationError("layer 必须是 surface 或 deep")
    return cast(MemoryLayer, layer)


def _validate_content(content: object, layer: MemoryLayer) -> str:
    if not isinstance(content, str):
        raise MemoryValidationError("content 必须是字符串")
    stripped = content.strip()
    if not stripped:
        raise MemoryValidationError("content 不能为空")
    max_chars = MAX_SURFACE_CHARS if layer == "surface" else MAX_DEEP_CHARS
    if len(stripped) > max_chars:
        raise MemoryValidationError(f"{layer} 记忆 content 不能超过 {max_chars} 字符")
    return stripped


def _validate_title(title: object, layer: MemoryLayer) -> str:
    if not isinstance(title, str):
        raise MemoryValidationError("title 必须是字符串")
    stripped = title.strip()
    if len(stripped) > MAX_TITLE_CHARS:
        raise MemoryValidationError(f"title 不能超过 {MAX_TITLE_CHARS} 字符")
    if layer == "deep" and not stripped:
        raise MemoryValidationError("深层记忆必须有 title")
    return stripped


def _validate_importance(importance: object) -> int:
    if isinstance(importance, bool) or not isinstance(importance, int):
        raise MemoryValidationError("importance 必须是整数")
    if not MIN_IMPORTANCE <= importance <= MAX_IMPORTANCE:
        raise MemoryValidationError(f"importance 必须在 {MIN_IMPORTANCE}..{MAX_IMPORTANCE} 之间")
    return importance


def _validate_limit(limit: object, max_value: int) -> int:
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise MemoryValidationError("limit 必须是整数")
    if not 1 <= limit <= max_value:
        raise MemoryValidationError(f"limit 必须在 1..{max_value} 之间")
    return limit


def _validate_offset(offset: object) -> int:
    if isinstance(offset, bool) or not isinstance(offset, int):
        raise MemoryValidationError("offset 必须是整数")
    if offset < 0 or offset > _MAX_SQLITE_INT:
        raise MemoryValidationError(f"offset 必须在 0..{_MAX_SQLITE_INT} 之间")
    return offset


def _validate_memory_id(memory_id: object) -> int:
    if isinstance(memory_id, bool) or not isinstance(memory_id, int):
        raise MemoryValidationError("memory id 必须是整数")
    if memory_id < 1 or memory_id > _MAX_SQLITE_INT:
        raise MemoryValidationError(f"memory id 必须在 1..{_MAX_SQLITE_INT} 之间")
    return memory_id


def _validate_query(query: object) -> str:
    if not isinstance(query, str):
        raise MemoryValidationError("query 必须是字符串")
    return query.strip()


def _normalize_deep_ids(deep_ids: object) -> list[int]:
    if deep_ids is None:
        return []
    if isinstance(deep_ids, (str, bytes)) or not isinstance(deep_ids, Sequence):
        raise MemoryValidationError("deep_ids 必须是整数列表")
    normalized: list[int] = []
    seen: set[int] = set()
    for item in deep_ids:
        if isinstance(item, bool) or not isinstance(item, int):
            raise MemoryValidationError("deep_ids 只能包含整数")
        if item < 1 or item > _MAX_SQLITE_INT:
            raise MemoryValidationError(f"deep_ids 中的 id 必须在 1..{_MAX_SQLITE_INT} 之间")
        if item not in seen:
            seen.add(item)
            normalized.append(item)
            if len(normalized) > MAX_LINKS_PER_MEMORY:
                raise MemoryValidationError(
                    f"单条表层记忆最多关联 {MAX_LINKS_PER_MEMORY} 条深层记忆"
                )
    return normalized


def _extract_chunks(query: str) -> list[str]:
    return _CHUNK_PATTERN.findall(query)


def _build_fts_query(query: str) -> tuple[str | None, bool]:
    """Build an OR'd FTS5 MATCH string and report whether short chunks exist."""
    chunks = _extract_chunks(query)
    terms: list[str] = []
    seen: set[str] = set()
    has_short_terms = False
    for chunk in chunks:
        if len(chunk) < 3:
            has_short_terms = True
            continue
        if chunk.isascii():
            candidates = [chunk]
        else:
            candidates = [chunk[index : index + 3] for index in range(len(chunk) - 2)]
        for candidate in candidates:
            if candidate not in seen:
                seen.add(candidate)
                terms.append(candidate)
                if len(terms) >= _MAX_FTS_TERMS:
                    break
        if len(terms) >= _MAX_FTS_TERMS:
            break
    if not terms:
        return None, True
    quoted_terms = ['"' + term.replace('"', '""') + '"' for term in terms]
    return " OR ".join(quoted_terms), has_short_terms


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class MemoryStore:
    """SQLite-backed two-layer text memory store.

    Every operation opens a short-lived connection and commits/rolls back inside
    that scope. ``close()`` is idempotent and only marks the store closed because
    no connection is kept alive; operations after close raise ``RuntimeError``.
    """

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._closed = False
        self._fts_available = False
        self._init_db()

    def _init_db(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=5.0, isolation_level=None)
        try:
            conn.execute("PRAGMA busy_timeout=5000")
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.executescript(SCHEMA)
            conn.execute("PRAGMA user_version = 1")
            self._init_fts(conn)
        finally:
            conn.close()

    def _init_fts(self, conn: sqlite3.Connection) -> None:
        try:
            conn.executescript(FTS_SCHEMA)
        except sqlite3.OperationalError:
            self._fts_available = False
            return
        marker = conn.execute("SELECT value FROM memory_meta WHERE key = 'fts_ready'").fetchone()
        if marker is None:
            conn.execute("INSERT INTO memories_fts(memories_fts) VALUES('rebuild')")
            conn.execute(
                "INSERT OR REPLACE INTO memory_meta (key, value) VALUES ('fts_ready', '1')"
            )
        self._fts_available = True

    def _check_open(self) -> None:
        if self._closed:
            raise RuntimeError("MemoryStore is closed")

    def _open(self) -> sqlite3.Connection:
        self._check_open()
        conn = sqlite3.connect(self.db_path, timeout=5.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA busy_timeout=5000")
            conn.execute("PRAGMA synchronous=NORMAL")
        except BaseException:
            conn.close()
            raise
        return conn

    @contextmanager
    def _read_connection(self) -> Iterator[sqlite3.Connection]:
        conn = self._open()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def _write_connection(self) -> Iterator[sqlite3.Connection]:
        conn = self._open()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            with suppress(sqlite3.Error):
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def close(self) -> None:
        """Mark the store closed; idempotent because no connection persists."""
        self._closed = True

    def create(
        self,
        layer: MemoryLayer,
        content: str,
        *,
        title: str = "",
        importance: int = DEFAULT_IMPORTANCE,
        deep_ids: Sequence[int] | None = None,
    ) -> MemoryRecord:
        self._check_open()
        normalized_layer = _validate_layer(layer)
        normalized_content = _validate_content(content, normalized_layer)
        normalized_title = _validate_title(title, normalized_layer)
        normalized_importance = _validate_importance(importance)
        target_ids = _normalize_deep_ids(deep_ids)
        if normalized_layer == "deep" and target_ids:
            raise MemoryValidationError("深层记忆不支持 deep_ids")
        now = _now()
        with self._write_connection() as conn:
            if target_ids:
                self._validate_deep_targets(conn, target_ids)
            cursor = conn.execute(
                "INSERT INTO memories "
                "(layer, title, content, importance, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    normalized_layer,
                    normalized_title,
                    normalized_content,
                    normalized_importance,
                    now,
                    now,
                ),
            )
            memory_id = cursor.lastrowid
            if memory_id is None:
                raise MemoryStoreError("insert returned no id")
            if target_ids:
                conn.executemany(
                    "INSERT INTO memory_links (surface_id, deep_id, created_at) VALUES (?, ?, ?)",
                    [(memory_id, deep_id, now) for deep_id in target_ids],
                )
            record = self._fetch_record(conn, memory_id)
        if record is None:
            raise MemoryStoreError("created memory could not be read back")
        return record

    def get(self, memory_id: int) -> MemoryRecord | None:
        self._check_open()
        target_id = _validate_memory_id(memory_id)
        with self._read_connection() as conn:
            return self._fetch_record(conn, target_id)

    def update(
        self,
        memory_id: int,
        *,
        title: str | None = None,
        content: str | None = None,
        importance: int | None = None,
        deep_ids: Sequence[int] | None = None,
    ) -> MemoryRecord | None:
        self._check_open()
        target_id = _validate_memory_id(memory_id)
        with self._write_connection() as conn:
            row = conn.execute(
                "SELECT layer, title, content, importance FROM memories WHERE id = ?",
                (target_id,),
            ).fetchone()
            if row is None:
                return None
            layer = _validate_layer(row["layer"])
            if layer == "deep" and deep_ids is not None:
                raise MemoryValidationError("深层记忆不支持 deep_ids")
            new_title = None if title is None else _validate_title(title, layer)
            new_content = None if content is None else _validate_content(content, layer)
            new_importance = None if importance is None else _validate_importance(importance)
            target_ids: list[int] | None = None
            links_changed = False
            if deep_ids is not None:
                target_ids = _normalize_deep_ids(deep_ids)
                self._validate_deep_targets(conn, target_ids)
                current_ids = [
                    link["deep_id"]
                    for link in conn.execute(
                        "SELECT deep_id FROM memory_links WHERE surface_id = ? ORDER BY deep_id",
                        (target_id,),
                    ).fetchall()
                ]
                links_changed = sorted(current_ids) != sorted(target_ids)
            field_changes: list[str] = []
            params: list[object] = []
            for column, value, current in (
                ("title", new_title, row["title"]),
                ("content", new_content, row["content"]),
                ("importance", new_importance, row["importance"]),
            ):
                if value is not None and value != current:
                    field_changes.append(f"{column} = ?")
                    params.append(value)
            if not field_changes and not links_changed:
                return self._fetch_record(conn, target_id)
            now = _now()
            updates = ["updated_at = ?", *field_changes]
            conn.execute(
                f"UPDATE memories SET {', '.join(updates)} WHERE id = ?",
                [now, *params, target_id],
            )
            if links_changed and target_ids is not None:
                conn.execute("DELETE FROM memory_links WHERE surface_id = ?", (target_id,))
                conn.executemany(
                    "INSERT INTO memory_links (surface_id, deep_id, created_at) VALUES (?, ?, ?)",
                    [(target_id, deep_id, now) for deep_id in target_ids],
                )
            return self._fetch_record(conn, target_id)

    def delete(self, memory_id: int) -> bool:
        self._check_open()
        target_id = _validate_memory_id(memory_id)
        with self._write_connection() as conn:
            cursor = conn.execute("DELETE FROM memories WHERE id = ?", (target_id,))
            return cursor.rowcount > 0

    def link(self, surface_id: int, deep_id: int) -> bool:
        self._check_open()
        source_id = _validate_memory_id(surface_id)
        target_id = _validate_memory_id(deep_id)
        with self._write_connection() as conn:
            self._validate_link_layers(conn, source_id, target_id)
            existing = conn.execute(
                "SELECT 1 FROM memory_links WHERE surface_id = ? AND deep_id = ?",
                (source_id, target_id),
            ).fetchone()
            if existing is not None:
                return False
            count = conn.execute(
                "SELECT COUNT(*) FROM memory_links WHERE surface_id = ?",
                (source_id,),
            ).fetchone()[0]
            if int(count) >= MAX_LINKS_PER_MEMORY:
                raise MemoryValidationError(
                    f"单条表层记忆最多关联 {MAX_LINKS_PER_MEMORY} 条深层记忆"
                )
            now = _now()
            conn.execute(
                "INSERT INTO memory_links (surface_id, deep_id, created_at) VALUES (?, ?, ?)",
                (source_id, target_id, now),
            )
            conn.execute("UPDATE memories SET updated_at = ? WHERE id = ?", (now, source_id))
            return True

    def unlink(self, surface_id: int, deep_id: int) -> bool:
        self._check_open()
        source_id = _validate_memory_id(surface_id)
        target_id = _validate_memory_id(deep_id)
        with self._write_connection() as conn:
            self._validate_link_layers(conn, source_id, target_id)
            cursor = conn.execute(
                "DELETE FROM memory_links WHERE surface_id = ? AND deep_id = ?",
                (source_id, target_id),
            )
            removed = cursor.rowcount > 0
            if removed:
                conn.execute(
                    "UPDATE memories SET updated_at = ? WHERE id = ?",
                    (_now(), source_id),
                )
            return removed

    def list(
        self,
        *,
        layer: MemoryLayer | None = None,
        query: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MemoryRecord], int]:
        self._check_open()
        normalized_layer = None if layer is None else _validate_layer(layer)
        normalized_limit = _validate_limit(limit, _MAX_LIST_LIMIT)
        normalized_offset = _validate_offset(offset)
        normalized_query = _validate_query(query)
        with self._read_connection() as conn:
            if not normalized_query:
                rows, total = self._select_all_rows(
                    conn,
                    layer=normalized_layer,
                    limit=normalized_limit,
                    offset=normalized_offset,
                )
            else:
                rows, total = self._select_matching_rows(
                    conn,
                    query=normalized_query,
                    layer=normalized_layer,
                    limit=normalized_limit,
                    offset=normalized_offset,
                )
            return self._rows_to_records(conn, rows), total

    def search(
        self,
        query: str,
        *,
        layer: MemoryLayer | None = None,
        limit: int = 10,
    ) -> list[MemoryRecord]:
        self._check_open()
        normalized_layer = None if layer is None else _validate_layer(layer)
        normalized_limit = _validate_limit(limit, _MAX_SEARCH_LIMIT)
        normalized_query = _validate_query(query)
        if not normalized_query:
            return []
        with self._read_connection() as conn:
            rows, _ = self._select_matching_rows(
                conn,
                query=normalized_query,
                layer=normalized_layer,
                limit=normalized_limit,
                offset=0,
            )
            return self._rows_to_records(conn, rows)

    def shallow_recall(self, query: str, *, limit: int = 5) -> list[MemoryRecord]:
        self._check_open()
        normalized_limit = _validate_limit(limit, _MAX_SEARCH_LIMIT)
        normalized_query = _validate_query(query)
        with self._read_connection() as conn:
            rows: list[sqlite3.Row] = []
            if normalized_query:
                matched, _ = self._select_matching_rows(
                    conn,
                    query=normalized_query,
                    layer="surface",
                    limit=normalized_limit,
                    offset=0,
                )
                rows = list(matched)
            remaining = normalized_limit - len(rows)
            if remaining > 0:
                if rows:
                    exclude_ids = [row["id"] for row in rows]
                    fill = conn.execute(
                        f"SELECT {_MEMORY_COLUMNS} FROM memories "
                        "WHERE layer = 'surface' "
                        f"AND id NOT IN ({_placeholders(len(exclude_ids))}) "
                        "ORDER BY importance DESC, updated_at DESC, id DESC LIMIT ?",
                        [*exclude_ids, remaining],
                    ).fetchall()
                else:
                    fill = conn.execute(
                        f"SELECT {_MEMORY_COLUMNS} FROM memories "
                        "WHERE layer = 'surface' "
                        "ORDER BY importance DESC, updated_at DESC, id DESC LIMIT ?",
                        (remaining,),
                    ).fetchall()
                rows.extend(fill)
            return self._rows_to_records(conn, rows)

    def deep_recall(self, query: str, *, limit: int = 5) -> RecallResult:
        self._check_open()
        normalized_limit = _validate_limit(limit, _MAX_SEARCH_LIMIT)
        normalized_query = _validate_query(query)
        with self._read_connection() as conn:
            surface_rows: list[sqlite3.Row] = []
            deep_rows: list[sqlite3.Row] = []
            if normalized_query:
                surface_rows, _ = self._select_matching_rows(
                    conn,
                    query=normalized_query,
                    layer="surface",
                    limit=normalized_limit,
                    offset=0,
                )
                deep_rows, _ = self._select_matching_rows(
                    conn,
                    query=normalized_query,
                    layer="deep",
                    limit=normalized_limit,
                    offset=0,
                )
            if not surface_rows and not deep_rows:
                return RecallResult(surface=[], deep=[])
            surfaces = self._rows_to_records(conn, surface_rows)
            deeps = self._rows_to_records(conn, deep_rows)
            direct_surface_ids = [record.id for record in surfaces]
            direct_deep_ids = [record.id for record in deeps]
            if len(deeps) < normalized_limit and direct_surface_ids:
                linked_deep_ids = self._collect_linked_ids(
                    conn,
                    source_ids=direct_surface_ids,
                    source_column="surface_id",
                    target_column="deep_id",
                )
                existing = {record.id for record in deeps}
                extra_ids = [deep_id for deep_id in linked_deep_ids if deep_id not in existing][
                    : normalized_limit - len(deeps)
                ]
                deeps.extend(self._fetch_records_by_ids(conn, extra_ids))
            if len(surfaces) < normalized_limit and direct_deep_ids:
                linked_surface_ids = self._collect_linked_ids(
                    conn,
                    source_ids=direct_deep_ids,
                    source_column="deep_id",
                    target_column="surface_id",
                )
                existing = {record.id for record in surfaces}
                extra_ids = [
                    surface_id for surface_id in linked_surface_ids if surface_id not in existing
                ][: normalized_limit - len(surfaces)]
                surfaces.extend(self._fetch_records_by_ids(conn, extra_ids))
            return RecallResult(surface=surfaces, deep=deeps)

    def counts(self) -> dict[str, int]:
        self._check_open()
        with self._read_connection() as conn:
            rows = conn.execute("SELECT layer, COUNT(*) AS total FROM memories GROUP BY layer")
            result = {"surface": 0, "deep": 0}
            for row in rows:
                result[row["layer"]] = int(row["total"])
            return result

    @staticmethod
    def _select_row(conn: sqlite3.Connection, memory_id: int) -> sqlite3.Row | None:
        return conn.execute(
            f"SELECT {_MEMORY_COLUMNS} FROM memories WHERE id = ?", (memory_id,)
        ).fetchone()

    def _fetch_record(self, conn: sqlite3.Connection, memory_id: int) -> MemoryRecord | None:
        row = self._select_row(conn, memory_id)
        if row is None:
            return None
        return self._rows_to_records(conn, [row])[0]

    def _fetch_records_by_ids(self, conn: sqlite3.Connection, ids: list[int]) -> list[MemoryRecord]:
        if not ids:
            return []
        rows = conn.execute(
            f"SELECT {_MEMORY_COLUMNS} FROM memories WHERE id IN ({_placeholders(len(ids))})",
            ids,
        ).fetchall()
        by_id = {row["id"]: row for row in rows}
        ordered = [by_id[memory_id] for memory_id in ids if memory_id in by_id]
        return self._rows_to_records(conn, ordered)

    @staticmethod
    def _rows_to_records(conn: sqlite3.Connection, rows: list[sqlite3.Row]) -> list[MemoryRecord]:
        if not rows:
            return []
        surface_ids = [row["id"] for row in rows if row["layer"] == "surface"]
        deep_ids = [row["id"] for row in rows if row["layer"] == "deep"]
        deep_links: dict[int, list[int]] = {}
        surface_links: dict[int, list[int]] = {}
        if surface_ids:
            for link in conn.execute(
                "SELECT surface_id, deep_id FROM memory_links "
                f"WHERE surface_id IN ({_placeholders(len(surface_ids))}) "
                "ORDER BY surface_id, deep_id",
                surface_ids,
            ):
                deep_links.setdefault(link["surface_id"], []).append(link["deep_id"])
        if deep_ids:
            for link in conn.execute(
                "SELECT deep_id, surface_id FROM memory_links "
                f"WHERE deep_id IN ({_placeholders(len(deep_ids))}) "
                "ORDER BY deep_id, surface_id",
                deep_ids,
            ):
                surface_links.setdefault(link["deep_id"], []).append(link["surface_id"])
        return [
            MemoryRecord(
                id=row["id"],
                layer=row["layer"],
                title=row["title"],
                content=row["content"],
                importance=row["importance"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                deep_ids=deep_links.get(row["id"], []),
                surface_ids=surface_links.get(row["id"], []),
            )
            for row in rows
        ]

    @staticmethod
    def _validate_link_layers(conn: sqlite3.Connection, surface_id: int, deep_id: int) -> None:
        surface_row = conn.execute(
            "SELECT layer FROM memories WHERE id = ?", (surface_id,)
        ).fetchone()
        if surface_row is None:
            raise MemoryNotFoundError(f"表层记忆不存在: {surface_id}")
        deep_row = conn.execute("SELECT layer FROM memories WHERE id = ?", (deep_id,)).fetchone()
        if deep_row is None:
            raise MemoryNotFoundError(f"深层记忆不存在: {deep_id}")
        if surface_row["layer"] != "surface":
            raise MemoryValidationError(f"记忆 {surface_id} 不是表层记忆")
        if deep_row["layer"] != "deep":
            raise MemoryValidationError(f"记忆 {deep_id} 不是深层记忆")

    @staticmethod
    def _validate_deep_targets(conn: sqlite3.Connection, target_ids: list[int]) -> None:
        if not target_ids:
            return
        rows = conn.execute(
            f"SELECT id, layer FROM memories WHERE id IN ({_placeholders(len(target_ids))})",
            target_ids,
        ).fetchall()
        found = {row["id"]: row["layer"] for row in rows}
        for target_id in target_ids:
            layer = found.get(target_id)
            if layer is None:
                raise MemoryValidationError(f"关联的深层记忆不存在: {target_id}")
            if layer != "deep":
                raise MemoryValidationError(f"只能关联深层记忆: {target_id}")

    @staticmethod
    def _collect_linked_ids(
        conn: sqlite3.Connection,
        *,
        source_ids: list[int],
        source_column: str,
        target_column: str,
    ) -> list[int]:
        if not source_ids:
            return []
        rows = conn.execute(
            f"SELECT {source_column}, {target_column} FROM memory_links "
            f"WHERE {source_column} IN ({_placeholders(len(source_ids))}) "
            f"ORDER BY {source_column}, {target_column}",
            source_ids,
        ).fetchall()
        mapping: dict[int, list[int]] = {}
        for row in rows:
            mapping.setdefault(row[0], []).append(row[1])
        ordered: list[int] = []
        seen: set[int] = set()
        for source_id in source_ids:
            for target_id in mapping.get(source_id, []):
                if target_id not in seen:
                    seen.add(target_id)
                    ordered.append(target_id)
        return ordered

    @staticmethod
    def _select_all_rows(
        conn: sqlite3.Connection,
        *,
        layer: MemoryLayer | None,
        limit: int,
        offset: int,
    ) -> tuple[list[sqlite3.Row], int]:
        where = ""
        params: list[object] = []
        if layer is not None:
            where = " WHERE layer = ?"
            params.append(layer)
        total = conn.execute(f"SELECT COUNT(*) FROM memories{where}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT {_MEMORY_COLUMNS} FROM memories{where} "
            "ORDER BY updated_at DESC, id DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        return rows, int(total)

    def _select_matching_rows(
        self,
        conn: sqlite3.Connection,
        *,
        query: str,
        layer: MemoryLayer | None,
        limit: int,
        offset: int,
    ) -> tuple[list[sqlite3.Row], int]:
        fts_query, has_short_terms = _build_fts_query(query)
        if self._fts_available and fts_query is not None and not has_short_terms:
            try:
                total = self._count_fts_matches(conn, fts_query, layer)
                if total > 0:
                    rows = self._select_fts_matches(conn, fts_query, layer, limit, offset)
                    return rows, total
            except sqlite3.OperationalError:
                pass
        return self._select_like_matches(conn, query=query, layer=layer, limit=limit, offset=offset)

    @staticmethod
    def _count_fts_matches(
        conn: sqlite3.Connection, fts_query: str, layer: MemoryLayer | None
    ) -> int:
        sql = (
            "SELECT COUNT(*) FROM memories_fts "
            "JOIN memories m ON m.id = memories_fts.rowid "
            "WHERE memories_fts MATCH ?"
        )
        params: list[object] = [fts_query]
        if layer is not None:
            sql += " AND m.layer = ?"
            params.append(layer)
        return int(conn.execute(sql, params).fetchone()[0])

    @staticmethod
    def _select_fts_matches(
        conn: sqlite3.Connection,
        fts_query: str,
        layer: MemoryLayer | None,
        limit: int,
        offset: int,
    ) -> list[sqlite3.Row]:
        sql = (
            "SELECT m.id, m.layer, m.title, m.content, m.importance, m.created_at, "
            "m.updated_at, bm25(memories_fts, 3.0, 1.0) AS score "
            "FROM memories_fts JOIN memories m ON m.id = memories_fts.rowid "
            "WHERE memories_fts MATCH ?"
        )
        params: list[object] = [fts_query]
        if layer is not None:
            sql += " AND m.layer = ?"
            params.append(layer)
        sql += (
            " ORDER BY score ASC, m.importance DESC, m.updated_at DESC, m.id DESC LIMIT ? OFFSET ?"
        )
        params.extend([limit, offset])
        return conn.execute(sql, params).fetchall()

    @staticmethod
    def _select_like_matches(
        conn: sqlite3.Connection,
        *,
        query: str,
        layer: MemoryLayer | None,
        limit: int,
        offset: int,
    ) -> tuple[list[sqlite3.Row], int]:
        chunks = list(dict.fromkeys(_extract_chunks(query)))[:_MAX_FTS_TERMS]
        patterns = chunks or [query]
        clauses: list[str] = []
        params: list[object] = []
        for pattern in patterns:
            like = f"%{_escape_like(pattern)}%"
            clauses.append("(title LIKE ? ESCAPE '\\' OR content LIKE ? ESCAPE '\\')")
            params.extend([like, like])
        where = "(" + " OR ".join(clauses) + ")"
        if layer is not None:
            where += " AND layer = ?"
            params.append(layer)
        total = conn.execute(f"SELECT COUNT(*) FROM memories WHERE {where}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT {_MEMORY_COLUMNS} FROM memories WHERE {where} "
            "ORDER BY importance DESC, updated_at DESC, id DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        return rows, int(total)
