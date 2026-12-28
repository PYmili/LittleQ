import sqlite3
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from littleq.memory import (
    DEFAULT_IMPORTANCE,
    MAX_DEEP_CHARS,
    MAX_IMPORTANCE,
    MAX_LINKS_PER_MEMORY,
    MAX_SURFACE_CHARS,
    MAX_TITLE_CHARS,
    MIN_IMPORTANCE,
    MemoryNotFoundError,
    MemoryRecord,
    MemoryStore,
    MemoryValidationError,
    RecallResult,
)
from littleq.memory.store import FTS_SCHEMA, SCHEMA


@pytest.fixture
def store(workdir: Path) -> Iterator[MemoryStore]:
    memory_store = MemoryStore(workdir / "nested" / "memory.db")
    try:
        yield memory_store
    finally:
        memory_store.close()


def _fts_ids(store: MemoryStore, match: str) -> set[int]:
    conn = sqlite3.connect(store.db_path)
    try:
        rows = conn.execute(
            "SELECT rowid FROM memories_fts WHERE memories_fts MATCH ?", (match,)
        ).fetchall()
        return {row[0] for row in rows}
    finally:
        conn.close()


def test_should_create_schema_indexes_wal_and_triggers(store: MemoryStore):
    assert store.db_path.exists()
    conn = sqlite3.connect(store.db_path)
    try:
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert {"memories", "memory_links", "memories_fts"} <= tables
        assert "messages" not in tables
        indexes = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
        }
        assert {
            "idx_memories_layer_updated",
            "idx_memories_importance_updated",
            "idx_memory_links_deep",
        } <= indexes
        triggers = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")
        }
        assert {"memories_ai", "memories_ad", "memories_au"} <= triggers
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
        assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    finally:
        conn.close()


def test_should_sync_fts_on_create_update_and_delete(store: MemoryStore):
    surface = store.create("surface", "每天早上喝拿铁咖啡")
    assert _fts_ids(store, '"拿铁咖"') == {surface.id}
    assert _fts_ids(store, '"喝拿铁"') == {surface.id}

    deep = store.create("deep", "用户喜欢拿铁咖啡，也喜欢手冲。", title="饮品偏好")
    assert _fts_ids(store, '"拿铁咖"') == {surface.id, deep.id}

    updated = store.update(surface.id, content="改喝美式咖啡")
    assert updated is not None
    assert _fts_ids(store, '"拿铁咖"') == {deep.id}
    assert _fts_ids(store, '"美式咖"') == {surface.id}

    assert store.delete(deep.id) is True
    assert _fts_ids(store, '"拿铁咖"') == set()


def test_should_cascade_delete_links(store: MemoryStore):
    surface = store.create("surface", "表层")
    deep_one = store.create("deep", "深层一", title="深一")
    deep_two = store.create("deep", "深层二", title="深二")
    store.link(surface.id, deep_one.id)
    store.link(surface.id, deep_two.id)

    assert store.delete(deep_one.id) is True
    remaining = store.get(surface.id)
    assert remaining is not None
    assert remaining.deep_ids == [deep_two.id]
    assert store.get(deep_two.id).surface_ids == [surface.id]

    assert store.delete(surface.id) is True
    assert store.get(deep_two.id).surface_ids == []

    conn = sqlite3.connect(store.db_path)
    try:
        assert conn.execute("SELECT COUNT(*) FROM memory_links").fetchone()[0] == 0
    finally:
        conn.close()


def test_should_create_get_update_and_delete_records(store: MemoryStore):
    surface = store.create(
        "surface",
        "  用户喜欢拿铁  ",
        title="  饮品偏好  ",
        importance=4,
    )
    assert isinstance(surface, MemoryRecord)
    assert surface.layer == "surface"
    assert surface.title == "饮品偏好"
    assert surface.content == "用户喜欢拿铁"
    assert surface.importance == 4
    assert surface.deep_ids == []
    assert surface.surface_ids == []
    assert surface.created_at
    assert surface.updated_at == surface.created_at

    deep = store.create(
        "deep",
        "用户每天早上喝一杯拿铁。\n\n2026-12-01: 开始手冲。",
        title="饮品偏好",
    )
    assert deep.layer == "deep"
    assert deep.title == "饮品偏好"
    assert deep.importance == DEFAULT_IMPORTANCE
    assert deep.deep_ids == []
    assert deep.surface_ids == []

    linked = store.update(surface.id, deep_ids=[deep.id, deep.id])
    assert linked is not None
    assert linked.deep_ids == [deep.id]
    assert linked.surface_ids == []
    assert store.get(surface.id).deep_ids == [deep.id]
    deep_after = store.get(deep.id)
    assert deep_after is not None
    assert deep_after.surface_ids == [surface.id]
    assert deep_after.deep_ids == []

    time.sleep(0.02)
    updated = store.update(surface.id, content=" 改为喝美式 ", importance=5, deep_ids=[])
    assert updated is not None
    assert updated.content == "改为喝美式"
    assert updated.importance == 5
    assert updated.deep_ids == []
    assert updated.updated_at > surface.updated_at
    assert store.get(deep.id).surface_ids == []

    renamed = store.update(deep.id, title="新标题")
    assert renamed is not None
    assert renamed.title == "新标题"

    assert store.update(99999, content="x") is None
    assert store.get(99999) is None
    assert store.delete(surface.id) is True
    assert store.get(surface.id) is None
    assert store.delete(surface.id) is False


def test_should_link_and_unlink_surface_and_deep(store: MemoryStore):
    surface = store.create("surface", "喜欢拿铁")
    other_surface = store.create("surface", "其他")
    deep = store.create("deep", "拿铁详情", title="拿铁")
    other_deep = store.create("deep", "美式详情", title="美式")

    before_link = store.get(surface.id).updated_at
    time.sleep(0.02)
    assert store.link(surface.id, deep.id) is True
    assert store.get(surface.id).updated_at > before_link
    assert store.link(surface.id, deep.id) is False
    assert store.link(surface.id, other_deep.id) is True
    assert store.link(other_surface.id, other_deep.id) is True

    assert store.get(surface.id).deep_ids == [deep.id, other_deep.id]
    assert store.get(deep.id).surface_ids == [surface.id]
    assert store.get(other_deep.id).surface_ids == [surface.id, other_surface.id]

    with pytest.raises(MemoryNotFoundError):
        store.link(surface.id, 99999)
    with pytest.raises(MemoryNotFoundError):
        store.link(99999, deep.id)
    with pytest.raises(MemoryValidationError):
        store.link(other_surface.id, other_surface.id)
    with pytest.raises(MemoryValidationError):
        store.link(deep.id, other_deep.id)
    with pytest.raises(MemoryValidationError):
        store.link(other_surface.id, surface.id)
    with pytest.raises(MemoryValidationError):
        store.link(deep.id, other_surface.id)

    assert store.unlink(surface.id, deep.id) is True
    assert store.unlink(surface.id, deep.id) is False
    assert store.get(surface.id).deep_ids == [other_deep.id]
    assert store.get(deep.id).surface_ids == []
    with pytest.raises(MemoryNotFoundError):
        store.unlink(surface.id, 99999)
    with pytest.raises(MemoryNotFoundError):
        store.unlink(99999, deep.id)
    with pytest.raises(MemoryValidationError):
        store.unlink(deep.id, other_deep.id)
    with pytest.raises(MemoryValidationError):
        store.unlink(other_surface.id, surface.id)


def test_should_validate_content_and_title(store: MemoryStore):
    with pytest.raises(MemoryValidationError):
        store.create("surface", "   ")
    max_surface = store.create("surface", "a" * MAX_SURFACE_CHARS)
    assert len(max_surface.content) == MAX_SURFACE_CHARS
    with pytest.raises(MemoryValidationError):
        store.create("surface", "a" * (MAX_SURFACE_CHARS + 1))
    max_deep = store.create("deep", "a" * MAX_DEEP_CHARS, title="长记忆")
    assert len(max_deep.content) == MAX_DEEP_CHARS
    with pytest.raises(MemoryValidationError):
        store.create("deep", "a" * (MAX_DEEP_CHARS + 1), title="太长")

    with pytest.raises(MemoryValidationError):
        store.create("deep", "内容", title="  ")
    with pytest.raises(MemoryValidationError):
        store.create("deep", "内容")
    assert store.create("surface", "内容", title="").title == ""
    max_title = store.create("deep", "内容", title="t" * MAX_TITLE_CHARS)
    assert len(max_title.title) == MAX_TITLE_CHARS
    with pytest.raises(MemoryValidationError):
        store.create("surface", "内容", title="t" * (MAX_TITLE_CHARS + 1))

    with pytest.raises(MemoryValidationError):
        store.create("surface", "内容", importance=MIN_IMPORTANCE - 1)
    with pytest.raises(MemoryValidationError):
        store.create("surface", "内容", importance=MAX_IMPORTANCE + 1)
    with pytest.raises(MemoryValidationError):
        store.create("surface", "内容", importance=True)
    assert store.create("surface", "内容", importance=MIN_IMPORTANCE).importance == 1
    assert store.create("surface", "内容", importance=MAX_IMPORTANCE).importance == 5

    with pytest.raises(MemoryValidationError):
        store.create("other", "内容")
    with pytest.raises(MemoryValidationError):
        store.update(max_surface.id, content="  ")
    with pytest.raises(MemoryValidationError):
        store.update(max_surface.id, importance=0)
    with pytest.raises(MemoryValidationError):
        store.update(max_deep.id, title="  ")


def test_should_validate_deep_ids_targets(store: MemoryStore):
    surface = store.create("surface", "表层")
    other_surface = store.create("surface", "另一表层")
    deep = store.create("deep", "深层内容", title="深层")

    with pytest.raises(MemoryValidationError):
        store.create("deep", "深层", title="t", deep_ids=[deep.id])
    with pytest.raises(MemoryValidationError):
        store.create("surface", "表层", deep_ids=[surface.id])
    with pytest.raises(MemoryValidationError):
        store.create("surface", "表层", deep_ids=[99999])
    with pytest.raises(MemoryValidationError):
        store.create("surface", "表层", deep_ids=[deep.id, 99999])
    with pytest.raises(MemoryValidationError):
        store.create("surface", "表层", deep_ids=["x"])
    assert store.counts() == {"surface": 2, "deep": 1}

    created = store.create("surface", "关联", deep_ids=[deep.id, deep.id])
    assert created.deep_ids == [deep.id]
    with pytest.raises(MemoryValidationError):
        store.update(created.id, deep_ids=[other_surface.id])
    assert store.get(created.id).deep_ids == [deep.id]
    with pytest.raises(MemoryValidationError):
        store.update(deep.id, deep_ids=[deep.id])
    with pytest.raises(MemoryValidationError):
        store.update(deep.id, deep_ids=[])
    assert store.get(deep.id).surface_ids == [created.id]


def test_should_list_with_layer_filter_ordering_and_pagination(store: MemoryStore):
    s1 = store.create("surface", "第一")
    s2 = store.create("surface", "第二")
    d1 = store.create("deep", "深层一", title="深一")
    s3 = store.create("surface", "第三")
    d2 = store.create("deep", "深层二", title="深二")

    items, total = store.list(layer="surface")
    assert total == 3
    assert [item.id for item in items] == [s3.id, s2.id, s1.id]
    assert all(item.layer == "surface" for item in items)

    all_items, all_total = store.list()
    assert all_total == 5
    assert [item.id for item in all_items] == [d2.id, s3.id, d1.id, s2.id, s1.id]

    page, total = store.list(layer="surface", limit=2, offset=1)
    assert total == 3
    assert [item.id for item in page] == [s2.id, s1.id]

    deep_items, deep_total = store.list(layer="deep", limit=1)
    assert deep_total == 2
    assert [item.id for item in deep_items] == [d2.id]

    time.sleep(0.02)
    updated = store.update(s1.id, content="第一更新")
    assert updated is not None
    refreshed, _ = store.list(layer="surface")
    assert [item.id for item in refreshed] == [s1.id, s3.id, s2.id]

    with pytest.raises(MemoryValidationError):
        store.list(layer="invalid")
    with pytest.raises(MemoryValidationError):
        store.list(limit=0)
    with pytest.raises(MemoryValidationError):
        store.list(limit=201)
    with pytest.raises(MemoryValidationError):
        store.list(offset=-1)


def test_should_search_chinese_english_short_and_layer(store: MemoryStore):
    coffee = store.create("surface", "用户喜欢拿铁咖啡")
    tea = store.create("surface", "用户喜欢绿茶")
    deep_coffee = store.create("deep", "用户每天早上喝拿铁咖啡，偏好燕麦奶。", title="饮品偏好")
    cat = store.create("surface", "家里养了一只猫，名叫年糕")
    english = store.create("deep", "The user likes latte every morning.", title="Latte")
    python_tut = store.create("surface", "Python 教程")
    shop = store.create("surface", "周末去咖啡店")
    kana = store.create("surface", "ユーザーはコーヒーが好き")
    accent = store.create("surface", "User prefers café au lait")

    results = store.search("拿铁")
    assert {item.id for item in results} == {coffee.id, deep_coffee.id}
    assert tea.id not in {item.id for item in results}
    assert {item.id for item in store.search("拿铁咖啡")} == {
        coffee.id,
        deep_coffee.id,
    }
    assert [item.id for item in store.search("拿铁咖啡", layer="surface")] == [coffee.id]
    assert [item.id for item in store.search("拿铁咖啡", layer="deep")] == [deep_coffee.id]
    assert [item.id for item in store.search("猫")] == [cat.id]
    assert [item.id for item in store.search("latte")] == [english.id]
    assert [item.id for item in store.search("LATTE")] == [english.id]
    mixed = store.search("Python 咖啡")
    assert {item.id for item in mixed} >= {python_tut.id, coffee.id, deep_coffee.id}
    mixed_short = store.search("咖啡店 猫")
    assert {item.id for item in mixed_short} == {shop.id, cat.id}
    assert [item.id for item in store.search("コーヒー")] == [kana.id]
    assert [item.id for item in store.search("café")] == [accent.id]
    assert store.search("   ") == []

    with pytest.raises(MemoryValidationError):
        store.search("拿铁", limit=0)
    with pytest.raises(MemoryValidationError):
        store.search("拿铁", limit=51)
    with pytest.raises(MemoryValidationError):
        store.search("拿铁", layer="invalid")


def test_should_rank_title_matches_above_content_matches(store: MemoryStore):
    content_match = store.create(
        "deep", "The user drinks latte with oat milk.", title="Morning routine"
    )
    title_match = store.create(
        "deep", "The user drinks coffee with oat milk.", title="Latte preference"
    )
    results = store.search("latte")
    assert [item.id for item in results] == [title_match.id, content_match.id]


def test_should_shallow_recall_surface_matches_then_importance_fill(store: MemoryStore):
    matched = store.create("surface", "喜欢拿铁", importance=1)
    high = store.create("surface", "喜欢手冲咖啡", importance=5)
    medium = store.create("surface", "喜欢绿茶", importance=4)
    low = store.create("surface", "喜欢白开水", importance=2)
    deep_match = store.create("deep", "拿铁详细做法", title="拿铁")

    recalled = store.shallow_recall("拿铁", limit=3)
    assert [item.id for item in recalled] == [matched.id, high.id, medium.id]
    assert all(item.layer == "surface" for item in recalled)
    assert deep_match.id not in {item.id for item in recalled}
    assert low.id not in {item.id for item in recalled}

    top = store.shallow_recall("不存在的内容", limit=2)
    assert [item.id for item in top] == [high.id, medium.id]

    blank = store.shallow_recall("   ", limit=3)
    assert [item.id for item in blank] == [high.id, medium.id, low.id]

    with pytest.raises(MemoryValidationError):
        store.shallow_recall("拿铁", limit=0)


def test_should_deep_recall_direct_matches_and_expand_links(store: MemoryStore):
    surface_match = store.create("surface", "用户提到拿铁咖啡")
    linked_deep = store.create("deep", "用户偏好燕麦奶拿铁。", title="拿铁细节")
    direct_deep = store.create("deep", "用户每天喝拿铁咖啡。", title="日常饮品")
    other_surface = store.create("surface", "无关表层")
    store.link(surface_match.id, linked_deep.id)
    store.link(other_surface.id, direct_deep.id)

    result = store.deep_recall("拿铁咖啡", limit=5)
    assert isinstance(result, RecallResult)
    assert [item.id for item in result.deep] == [direct_deep.id, linked_deep.id]
    assert [item.id for item in result.surface] == [
        surface_match.id,
        other_surface.id,
    ]
    assert result.surface[0].deep_ids == [linked_deep.id]
    assert result.deep[0].surface_ids == [other_surface.id]
    assert result.deep[1].surface_ids == [surface_match.id]

    capped = store.deep_recall("拿铁咖啡", limit=1)
    assert [item.id for item in capped.deep] == [direct_deep.id]
    assert [item.id for item in capped.surface] == [surface_match.id]

    with pytest.raises(MemoryValidationError):
        store.deep_recall("拿铁", limit=51)


def test_should_deep_recall_return_empty_when_no_matches(store: MemoryStore):
    store.create("surface", "重要记忆", importance=5)
    store.create("deep", "重要深层", title="重要", importance=5)
    result = store.deep_recall("完全不存在的内容")
    assert result.surface == []
    assert result.deep == []
    blank = store.deep_recall("   ")
    assert blank.surface == []
    assert blank.deep == []


def test_should_handle_concurrent_writes(store: MemoryStore):
    def create_batch(worker: int) -> list[int]:
        return [store.create("surface", f"并发记忆 {worker}-{index}").id for index in range(10)]

    with ThreadPoolExecutor(max_workers=8) as pool:
        batches = list(pool.map(create_batch, range(8)))
    ids = [memory_id for batch in batches for memory_id in batch]
    assert len(set(ids)) == 80
    assert store.counts() == {"surface": 80, "deep": 0}


def test_should_use_layer_updated_index_for_filtered_ordering(store: MemoryStore):
    for index in range(3):
        store.create("surface", f"记忆 {index}")
    conn = sqlite3.connect(store.db_path)
    try:
        plan_rows = conn.execute(
            "EXPLAIN QUERY PLAN SELECT id, updated_at FROM memories "
            "WHERE layer = ? ORDER BY updated_at DESC, id DESC LIMIT ?",
            ("surface", 10),
        ).fetchall()
    finally:
        conn.close()
    plan = " ".join(str(row[3]) for row in plan_rows)
    assert "idx_memories_layer_updated" in plan
    assert "TEMP B-TREE" not in plan.upper()


def test_should_persist_across_reopen(workdir: Path):
    db_path = workdir / "memory.db"
    first = MemoryStore(db_path)
    try:
        record = first.create("deep", "持久内容", title="持久")
    finally:
        first.close()
    second = MemoryStore(db_path)
    try:
        loaded = second.get(record.id)
        assert loaded is not None
        assert loaded.content == "持久内容"
        assert second.counts() == {"surface": 0, "deep": 1}
        assert [item.id for item in second.search("持久内")] == [record.id]
    finally:
        second.close()


def test_should_backfill_fts_when_opening_legacy_rows_without_index(workdir: Path):
    now = "2026-12-28T00:00:00+00:00"
    for name, precreate_fts in (("legacy.db", False), ("stale-fts.db", True)):
        db_path = workdir / name
        conn = sqlite3.connect(db_path)
        try:
            conn.executescript(SCHEMA)
            conn.execute(
                "INSERT INTO memories (layer, title, content, importance, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                ("surface", "", "用户喜欢拿铁咖啡", 3, now, now),
            )
            if precreate_fts:
                # Simulate a stale existing FTS table/triggers created after the row.
                conn.executescript(FTS_SCHEMA)
            conn.commit()
        finally:
            conn.close()
        store = MemoryStore(db_path)
        try:
            found = store.search("拿铁咖啡")
            assert len(found) == 1, name
            assert found[0].content == "用户喜欢拿铁咖啡"
            store.create("surface", "新增拿铁咖啡记录")
            assert len(store.search("拿铁咖啡")) == 2, name
        finally:
            store.close()


def test_should_reject_link_beyond_max_links(store: MemoryStore):
    surface = store.create("surface", "表层")
    now = "2026-12-28T00:00:00+00:00"
    conn = sqlite3.connect(store.db_path)
    try:
        conn.executemany(
            "INSERT INTO memories (layer, title, content, importance, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [("deep", f"深层{i}", "内容", 3, now, now) for i in range(MAX_LINKS_PER_MEMORY + 1)],
        )
        conn.commit()
        deep_ids = [
            row[0]
            for row in conn.execute("SELECT id FROM memories WHERE layer = 'deep' ORDER BY id")
        ]
        conn.executemany(
            "INSERT INTO memory_links (surface_id, deep_id, created_at) VALUES (?, ?, ?)",
            [(surface.id, deep_id, now) for deep_id in deep_ids[:MAX_LINKS_PER_MEMORY]],
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(MemoryValidationError, match=str(MAX_LINKS_PER_MEMORY)):
        store.link(surface.id, deep_ids[MAX_LINKS_PER_MEMORY])
    assert store.link(surface.id, deep_ids[0]) is False


def test_should_reject_out_of_range_ids_offsets_and_excessive_links(store: MemoryStore):
    deep = store.create("deep", "深层", title="深层")
    with pytest.raises(MemoryValidationError):
        store.get(2**63)
    with pytest.raises(MemoryValidationError):
        store.get(0)
    with pytest.raises(MemoryValidationError):
        store.list(offset=2**63)
    with pytest.raises(MemoryValidationError):
        store.create("surface", "表层", deep_ids=[10**100])
    with pytest.raises(MemoryValidationError):
        store.create("surface", "表层", deep_ids=list(range(1, MAX_LINKS_PER_MEMORY + 2)))
    with pytest.raises(MemoryValidationError):
        store.update(deep.id, deep_ids=[deep.id])


def test_should_not_bump_timestamp_on_noop_update_or_duplicate_link(store: MemoryStore):
    surface = store.create("surface", "表层内容")
    deep = store.create("deep", "深层内容", title="深层")

    assert store.link(surface.id, deep.id) is True
    linked = store.get(surface.id)
    assert linked is not None
    assert store.link(surface.id, deep.id) is False
    duplicate = store.get(surface.id)
    assert duplicate is not None
    assert duplicate.updated_at == linked.updated_at

    no_fields = store.update(surface.id)
    assert no_fields is not None
    assert no_fields.updated_at == linked.updated_at
    same_content = store.update(surface.id, content="表层内容")
    assert same_content is not None
    assert same_content.updated_at == linked.updated_at
    same_links = store.update(surface.id, deep_ids=[deep.id])
    assert same_links is not None
    assert same_links.updated_at == linked.updated_at


def test_should_close_idempotently_and_guard_later_operations(store: MemoryStore):
    store.create("surface", "记忆")
    store.close()
    store.close()
    with pytest.raises(RuntimeError):
        store.counts()
    with pytest.raises(RuntimeError):
        store.create("surface", "关闭后")
