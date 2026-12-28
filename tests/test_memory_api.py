from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from littleq.config import Settings
from littleq.memory.store import MemoryStore
from littleq.server.app import create_app
from littleq.server.memory_api import create_memory_router

TOKEN = "test-token"
AUTH_HEADERS = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def api(workdir: Path) -> Iterator[tuple[TestClient, MemoryStore]]:
    settings = Settings(_env_file=None, auth_token=TOKEN, data_dir=workdir)
    store = MemoryStore(workdir / "memory.db")
    app = FastAPI()
    app.include_router(create_memory_router(settings, store))
    try:
        with TestClient(app) as client:
            yield client, store
    finally:
        store.close()


def test_should_require_bearer_auth_on_all_routes(api: tuple[TestClient, MemoryStore]):
    client, store = api
    deep = store.create("deep", "记忆内容", title="标题")
    surface = store.create("surface", "表层内容")

    requests = [
        ("get", "/api/memories", None),
        ("get", f"/api/memories/{deep.id}", None),
        ("post", "/api/memories", {"layer": "surface", "content": "新记忆"}),
        ("patch", f"/api/memories/{deep.id}", {"content": "更新"}),
        ("delete", f"/api/memories/{surface.id}", None),
    ]
    for method, url, payload in requests:
        kwargs = {"json": payload} if payload is not None else {}
        response = getattr(client, method)(url, **kwargs)
        assert response.status_code == 401
        assert response.json() == {"detail": "unauthorized"}
        assert response.headers["www-authenticate"] == "Bearer"

    for headers in (
        {"Authorization": "Bearer wrong-token"},
        {"Authorization": f"Basic {TOKEN}"},
        {"Authorization": "Bearer"},
        {"Authorization": ""},
    ):
        response = client.get("/api/memories", headers=headers)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"


def test_should_return_no_store_header_on_success(api: tuple[TestClient, MemoryStore]):
    client, _ = api
    response = client.get("/api/memories", headers=AUTH_HEADERS)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "items": [],
        "total": 0,
        "counts": {"surface": 0, "deep": 0},
    }


def test_should_create_list_get_patch_and_delete_memories(
    api: tuple[TestClient, MemoryStore],
):
    client, _ = api
    deep_response = client.post(
        "/api/memories",
        json={
            "layer": "deep",
            "title": "咖啡偏好",
            "content": "用户喜欢拿铁咖啡，偏好燕麦奶。",
            "importance": 4,
        },
        headers=AUTH_HEADERS,
    )
    assert deep_response.status_code == 201
    assert deep_response.headers["cache-control"] == "no-store"
    deep = deep_response.json()
    assert deep["layer"] == "deep"
    assert deep["title"] == "咖啡偏好"
    assert deep["importance"] == 4
    assert deep["deep_ids"] == []
    assert deep["surface_ids"] == []
    assert deep["created_at"]
    assert deep["updated_at"]

    surface_response = client.post(
        "/api/memories",
        json={
            "layer": "surface",
            "content": "喜欢拿铁",
            "importance": 5,
            "deep_ids": [deep["id"]],
        },
        headers=AUTH_HEADERS,
    )
    assert surface_response.status_code == 201
    surface = surface_response.json()
    assert surface["deep_ids"] == [deep["id"]]
    assert surface["surface_ids"] == []

    deep_detail = client.get(f"/api/memories/{deep['id']}", headers=AUTH_HEADERS)
    assert deep_detail.status_code == 200
    assert deep_detail.headers["cache-control"] == "no-store"
    assert deep_detail.json()["surface_ids"] == [surface["id"]]
    surface_detail = client.get(f"/api/memories/{surface['id']}", headers=AUTH_HEADERS)
    assert surface_detail.status_code == 200
    assert surface_detail.json()["deep_ids"] == [deep["id"]]

    listing = client.get("/api/memories", headers=AUTH_HEADERS)
    assert listing.status_code == 200
    assert listing.headers["cache-control"] == "no-store"
    body = listing.json()
    assert body["total"] == 2
    assert body["counts"] == {"surface": 1, "deep": 1}
    assert [item["id"] for item in body["items"]] == [surface["id"], deep["id"]]

    surface_list = client.get("/api/memories", params={"layer": "surface"}, headers=AUTH_HEADERS)
    assert surface_list.status_code == 200
    assert surface_list.json()["total"] == 1
    assert surface_list.json()["items"][0]["id"] == surface["id"]
    assert surface_list.json()["counts"] == {"surface": 1, "deep": 1}

    search = client.get("/api/memories", params={"q": "拿铁"}, headers=AUTH_HEADERS)
    assert search.status_code == 200
    assert search.json()["total"] == 2
    search_deep = client.get(
        "/api/memories",
        params={"q": "拿铁", "layer": "deep"},
        headers=AUTH_HEADERS,
    )
    assert search_deep.status_code == 200
    assert search_deep.json()["total"] == 1
    assert search_deep.json()["items"][0]["id"] == deep["id"]

    second_deep_response = client.post(
        "/api/memories",
        json={"layer": "deep", "title": "口味", "content": "不加糖"},
        headers=AUTH_HEADERS,
    )
    assert second_deep_response.status_code == 201
    second_deep = second_deep_response.json()

    patch_response = client.patch(
        f"/api/memories/{surface['id']}",
        json={
            "content": "喜欢美式",
            "importance": 3,
            "deep_ids": [second_deep["id"]],
        },
        headers=AUTH_HEADERS,
    )
    assert patch_response.status_code == 200
    assert patch_response.headers["cache-control"] == "no-store"
    patched = patch_response.json()
    assert patched["content"] == "喜欢美式"
    assert patched["importance"] == 3
    assert patched["deep_ids"] == [second_deep["id"]]
    old_deep_detail = client.get(f"/api/memories/{deep['id']}", headers=AUTH_HEADERS)
    assert old_deep_detail.json()["surface_ids"] == []
    new_deep_detail = client.get(f"/api/memories/{second_deep['id']}", headers=AUTH_HEADERS)
    assert new_deep_detail.json()["surface_ids"] == [surface["id"]]

    delete_response = client.delete(f"/api/memories/{surface['id']}", headers=AUTH_HEADERS)
    assert delete_response.status_code == 204
    assert delete_response.content == b""
    assert delete_response.headers["cache-control"] == "no-store"
    missing = client.get(f"/api/memories/{surface['id']}", headers=AUTH_HEADERS)
    assert missing.status_code == 404
    assert missing.json() == {"detail": "记忆不存在"}
    remaining = client.get(f"/api/memories/{second_deep['id']}", headers=AUTH_HEADERS)
    assert remaining.status_code == 200
    assert remaining.json()["surface_ids"] == []


def test_should_return_404_for_missing_memories(api: tuple[TestClient, MemoryStore]):
    client, _ = api
    for method, kwargs in (
        ("get", {}),
        ("patch", {"json": {"content": "x"}}),
        ("delete", {}),
    ):
        response = getattr(client, method)("/api/memories/999", headers=AUTH_HEADERS, **kwargs)
        assert response.status_code == 404
        assert response.json() == {"detail": "记忆不存在"}


def test_should_reject_invalid_requests_with_422(api: tuple[TestClient, MemoryStore]):
    client, store = api
    deep = store.create("deep", "深层内容", title="深层")
    surface = store.create("surface", "表层内容")

    bad_requests = [
        ("post", "/api/memories", {"layer": "invalid", "content": "x"}),
        ("post", "/api/memories", {"layer": "surface", "content": "   "}),
        ("post", "/api/memories", {"layer": "surface", "content": "x", "extra": 1}),
        ("post", "/api/memories", {"layer": "surface"}),
        ("post", "/api/memories", {"layer": "deep", "content": "x", "title": ""}),
        (
            "post",
            "/api/memories",
            {"layer": "deep", "content": "x", "title": "t", "deep_ids": [deep.id]},
        ),
        (
            "post",
            "/api/memories",
            {"layer": "surface", "content": "x", "deep_ids": [surface.id]},
        ),
        (
            "post",
            "/api/memories",
            {"layer": "surface", "content": "x", "importance": 9},
        ),
        (
            "patch",
            f"/api/memories/{surface.id}",
            {"content": "x", "extra": 1},
        ),
        ("patch", f"/api/memories/{surface.id}", {"layer": "deep"}),
        ("patch", f"/api/memories/{deep.id}", {"deep_ids": [deep.id]}),
        ("patch", f"/api/memories/{surface.id}", {"content": "   "}),
    ]
    for method, url, payload in bad_requests:
        response = getattr(client, method)(url, json=payload, headers=AUTH_HEADERS)
        assert response.status_code == 422, (method, url, payload, response.text)
        assert response.json()["detail"]
    assert store.counts() == {"surface": 1, "deep": 1}


def test_should_paginate_with_limit_and_offset(api: tuple[TestClient, MemoryStore]):
    client, _ = api
    created = [
        client.post(
            "/api/memories",
            json={"layer": "surface", "content": f"记忆 {index}"},
            headers=AUTH_HEADERS,
        ).json()
        for index in range(3)
    ]
    first_page = client.get("/api/memories", params={"limit": 2}, headers=AUTH_HEADERS)
    assert first_page.status_code == 200
    first_body = first_page.json()
    assert first_body["total"] == 3
    assert [item["id"] for item in first_body["items"]] == [
        created[2]["id"],
        created[1]["id"],
    ]

    second_page = client.get(
        "/api/memories", params={"limit": 2, "offset": 2}, headers=AUTH_HEADERS
    )
    assert second_page.status_code == 200
    assert second_page.json()["total"] == 3
    assert [item["id"] for item in second_page.json()["items"]] == [created[0]["id"]]

    for params in (
        {"limit": 0},
        {"limit": 201},
        {"offset": -1},
        {"layer": "other"},
        {"q": "x" * 201},
    ):
        response = client.get("/api/memories", params=params, headers=AUTH_HEADERS)
        assert response.status_code == 422


def test_should_return_422_for_out_of_range_params_and_503_for_storage_errors(
    api: tuple[TestClient, MemoryStore],
):
    client, store = api
    huge = 10**30
    bad_requests = [
        ("get", f"/api/memories?offset={huge}", None),
        ("get", f"/api/memories/{huge}", None),
        ("post", "/api/memories", {"layer": "surface", "content": "x", "deep_ids": [10**100]}),
        (
            "post",
            "/api/memories",
            {"layer": "surface", "content": "x", "deep_ids": list(range(1, 102))},
        ),
    ]
    for method, url, payload in bad_requests:
        kwargs = {"json": payload} if payload is not None else {}
        response = getattr(client, method)(url, headers=AUTH_HEADERS, **kwargs)
        assert response.status_code == 422, (method, url, response.text)
        assert response.headers["cache-control"] == "no-store"

    store.close()
    response = client.get("/api/memories", headers=AUTH_HEADERS)
    assert response.status_code == 503
    assert response.json() == {"detail": "记忆存储暂不可用"}
    assert response.headers["cache-control"] == "no-store"


def test_should_wire_memory_api_into_app_with_auth_and_no_store(settings, workdir):
    store = MemoryStore(workdir / "memory.db")
    app = create_app(settings, agent=object(), memory_store=store)
    with TestClient(app) as client:
        unauthorized = client.get("/api/memories")
        assert unauthorized.status_code == 401
        assert unauthorized.headers["cache-control"] == "no-store"

        created = client.post(
            "/api/memories",
            json={"layer": "surface", "content": "应用级集成记忆"},
            headers=AUTH_HEADERS,
        )
        assert created.status_code == 201
        assert created.headers["cache-control"] == "no-store"
        listed = client.get("/api/memories", headers=AUTH_HEADERS)
        assert listed.status_code == 200
        assert listed.json()["total"] == 1
        assert app.state.memory_store is store
