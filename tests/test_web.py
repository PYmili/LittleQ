def test_should_redirect_to_ui_when_requesting_root(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/ui/"


def test_should_serve_ui_index_when_requesting_ui(client):
    response = client.get("/ui/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    body = response.text.lower()
    assert "<!doctype html>" in body or "<html" in body
    assert "app.js" in body
    assert "styles.css" in body


def test_should_serve_ui_index_when_requesting_index_html(client):
    response = client.get("/ui/index.html")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")


def test_should_serve_styles_css_when_requesting_ui_styles(client):
    response = client.get("/ui/styles.css")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/css")


def test_should_serve_app_js_when_requesting_ui_app(client):
    response = client.get("/ui/app.js")
    assert response.status_code == 200
    content_type = response.headers["content-type"]
    assert "javascript" in content_type


def test_should_return_not_found_when_requesting_missing_ui_file(client):
    response = client.get("/ui/missing.txt")
    assert response.status_code == 404


def test_should_not_serve_files_outside_web_dir_when_requesting_traversal(client):
    for path in (
        "/ui/../config.py",
        "/ui/%2e%2e/config.py",
        "/ui/..%2f..%2fconfig.py",
        "/ui/%2e%2e%5cconfig.py",
        "/ui/..%5c..%5c.env",
        "/ui/..%2f..%2f.env",
    ):
        response = client.get(path)
        assert response.status_code == 404
        assert "LITTLEQ_" not in response.text


def test_should_redirect_ui_without_trailing_slash(client):
    response = client.get("/ui", follow_redirects=False)
    assert response.status_code in (307, 308)
    assert response.headers["location"].endswith("/ui/")


def test_should_set_security_headers(client):
    response = client.get("/ui/")
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_should_set_cache_validators_for_static_assets(client):
    response = client.get("/ui/styles.css")
    assert response.headers.get("etag") or response.headers.get("last-modified")


def test_should_serve_health_when_ui_mounted(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_should_include_memory_workspace_in_ui(client):
    body = client.get("/ui/").text
    assert 'id="memory-workspace"' in body
    assert 'data-view="memory"' in body
    assert 'data-agent="memory"' in body
    assert 'id="memory-dialog"' in body


def test_should_use_memory_api_in_ui_app(client):
    body = client.get("/ui/app.js").text
    assert "/api/memories" in body
    assert "Authorization" in body
    assert "Bearer" in body
