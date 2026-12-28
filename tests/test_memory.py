from littleq.memory.store import MemoryStore


def test_memory_store_roundtrip(workdir):
    db_path = workdir / "nested" / "memory.db"
    store = MemoryStore(db_path)
    try:
        assert db_path.parent.exists()
        store.append("s-1", "user", "你好")
        store.append("s-1", "assistant", "你好呀")
        store.append("s-2", "user", "其他会话")

        messages = store.list_messages("s-1")
        assert [message["role"] for message in messages] == ["user", "assistant"]
        assert [message["content"] for message in messages] == ["你好", "你好呀"]
        assert all(message["session_id"] == "s-1" for message in messages)
        assert all(message["created_at"] for message in messages)
        assert [message["id"] for message in messages] == sorted(
            message["id"] for message in messages
        )

        assert [message["content"] for message in store.list_messages("s-1", limit=1)] == ["你好呀"]
        assert store.list_messages("missing") == []

        for index in range(60):
            store.append("s-many", "user", f"m{index}")
        latest = store.list_messages("s-many", limit=50)
        assert len(latest) == 50
        assert [message["content"] for message in latest] == [f"m{i}" for i in range(10, 60)]
    finally:
        store.close()
