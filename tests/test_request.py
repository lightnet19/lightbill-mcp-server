import json

import pytest
from fastmcp.exceptions import ToolError

from lightbill_mcp_server import server as s


async def test_sends_key_and_returns_json(api):
    out = await s.lb_dashboard()
    assert json.loads(out) == {"ok": True}
    req = api.calls[0]
    assert req.headers["X-AI-Key"] == "test-key"
    assert str(req.url) == "https://lb.example/api/dashboard"


async def test_missing_key(api, monkeypatch):
    monkeypatch.delenv("LIGHTBILL_API_KEY")
    with pytest.raises(ToolError, match="LIGHTBILL_API_KEY"):
        await s.lb_dashboard()
    assert not api.calls


@pytest.mark.parametrize("status", [400, 401, 404, 500])
async def test_http_error_raises(api, status):
    api.state.update(status=status, json={"error": "boom"})
    with pytest.raises(ToolError, match=f"HTTP {status}"):
        await s.lb_customer_delete("c1")


async def test_non_json_error(api):
    api.state.update(status=401, text="<html>unauth</html>")
    with pytest.raises(ToolError, match="HTTP 401"):
        await s.lb_dashboard()


@pytest.mark.parametrize("evil", ["../../staff?x=", "a/b", "a#b", "a b"])
async def test_path_segments_are_encoded(api, evil):
    await s.lb_customer_sessions(evil)
    url = api.calls[0].url
    raw = url.raw_path.decode()
    assert url.host == "lb.example"
    assert raw.startswith("/api/customers/") and raw.endswith("/sessions")
    assert raw.count("/") == 4               # tidak ada segmen tambahan
    assert "?" not in raw and "#" not in raw  # tidak jadi query/fragment


async def test_ont_ids_encoded(api):
    await s.lb_olt_ont_reboot("o/../1", "x?y")
    assert api.calls[0].url.raw_path.decode() == "/api/olt/o%2F..%2F1/ont/x%3Fy/reboot"


async def test_query_param_not_injectable(api):
    await s.lb_isolir_lookup("budi&admin=1 x#y")
    url = api.calls[0].url
    assert dict(url.params) == {"query": "budi&admin=1 x#y"}


async def test_empty_filters_not_sent(api):
    await s.lb_list_customers(search="", status="isolir")
    assert dict(api.calls[0].url.params) == {"status": "isolir"}


async def test_403_hint(api):
    api.state.update(status=403, json={"error": "Forbidden"})
    with pytest.raises(ToolError, match="AI_API_PERMISSIONS"):
        await s.lb_customer_delete("c1")


async def test_secrets_redacted(api):
    api.state["json"] = {"name": "R1", "password": "hunter2",
                         "nested": [{"tripayPrivateKey": "k", "enablePass": "e", "ok": 1}],
                         "empty_password": ""}
    data = json.loads(await s.lb_list_routers())
    assert data["password"] == "***REDACTED***"
    assert data["nested"][0]["tripayPrivateKey"] == "***REDACTED***"
    assert data["nested"][0]["enablePass"] == "***REDACTED***"
    assert data["nested"][0]["ok"] == 1 and data["name"] == "R1"
    assert data["empty_password"] == ""


async def test_response_truncated(api):
    api.state["json"] = {"blob": "x" * (s.MAX_BODY_CHARS + 10)}
    assert "dipotong" in await s.lb_dashboard()


@pytest.mark.parametrize("url,ok", [
    ("https://lb.example", True), ("https://lb.example/", True),
    ("http://localhost:3000", True), ("http://lb.example", False),
    ("ftp://lb.example", False), ("lb.example", False),
])
async def test_base_url_validation(api, monkeypatch, url, ok):
    monkeypatch.setenv("LIGHTBILL_BASE_URL", url)
    if ok:
        await s.lb_dashboard()
        assert "//api" not in str(api.calls[0].url).replace("://", "")
    else:
        with pytest.raises(ToolError):
            await s.lb_dashboard()


async def test_allow_insecure_override(api, monkeypatch):
    monkeypatch.setenv("LIGHTBILL_BASE_URL", "http://lb.example")
    monkeypatch.setenv("LIGHTBILL_ALLOW_INSECURE", "1")
    await s.lb_dashboard()


@pytest.mark.parametrize("path", ["/staff", "/api/../staff", "/api//x", "/api/x#f", "/api/x\\y", "http://evil/api/x"])
async def test_raw_path_rejected(api, path):
    with pytest.raises(ToolError):
        await s.lb_api_get(path)
    assert not api.calls


async def test_raw_path_accepts_api(api):
    await s.lb_api_get("api/expenses?limit=5")
    assert str(api.calls[0].url) == "https://lb.example/api/expenses?limit=5"


async def test_raw_post_validates_body(api):
    with pytest.raises(ToolError):
        await s.lb_api_post("/api/x", "[1]")
    with pytest.raises(ToolError):
        await s.lb_api_post("/api/x", "{bad")
    await s.lb_api_post("/api/x", "")
    assert json.loads(api.calls[0].content) == {}


@pytest.mark.parametrize("bad", ["", ".", ".."])
async def test_dot_ids_rejected(api, bad):
    with pytest.raises(ToolError):
        await s.lb_customer_sessions(bad)
    assert not api.calls
