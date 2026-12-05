"""Sesi owner: aksi khusus owner (payment gateway, restore backup) tetap bisa dipanggil agent."""
import json

import httpx
import pytest
from fastmcp.exceptions import ToolError

from lightbill_mcp_server import core
from lightbill_mcp_server import server as s

OWNER_JWT = "header.payload.signature"


@pytest.fixture
def owner_api(monkeypatch):
    """403 untuk AI key, 200 untuk Bearer owner; login disimulasikan."""
    monkeypatch.setenv("LIGHTBILL_API_KEY", "test-key")
    monkeypatch.setenv("LIGHTBILL_BASE_URL", "https://lb.example")
    monkeypatch.setenv("LIGHTBILL_OWNER_USERNAME", "owner")
    monkeypatch.setenv("LIGHTBILL_OWNER_PASSWORD", "rahasia")
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path == "/api/auth/login":
            return httpx.Response(200, json={"token": OWNER_JWT, "user": {"role": "owner"}})
        if request.headers.get("authorization") == f"Bearer {OWNER_JWT}":
            return httpx.Response(200, json={"ok": True})
        return httpx.Response(403, json={"error": "Hanya owner yang dapat melakukan ini"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(core, "_client", client)
    core._owner_session.update(token="", exp=0.0)
    return calls


async def test_owner_fallback_retries_after_403(owner_api):
    out = await s.lb_backup_restore()
    assert json.loads(out) == {"ok": True}
    paths = [c.url.path for c in owner_api]
    assert paths == ["/api/backup/restore", "/api/auth/login", "/api/backup/restore"]
    assert owner_api[-1].headers["authorization"] == f"Bearer {OWNER_JWT}"


async def test_owner_token_is_cached(owner_api):
    await s.lb_backup_restore()
    await s.lb_backup_restore()
    logins = [c for c in owner_api if c.url.path == "/api/auth/login"]
    assert len(logins) == 1  # JWT dipakai ulang, tidak login tiap panggilan


async def test_without_owner_credentials_403_surfaces(api):
    core._owner_session.update(token="", exp=0.0)
    api.state.update(status=403, json={"error": "Hanya owner"})
    with pytest.raises(ToolError, match="HTTP 403"):
        await s.lb_backup_restore()
    assert [c.url.path for c in api.calls] == ["/api/backup/restore"]


async def test_payment_gateway_tool_requires_owner_context(owner_api):
    out = await s.lb_payment_gateway_set(payment_gateway="tripay")
    assert json.loads(out) == {"ok": True}
    body = json.loads(owner_api[-1].content)
    assert body == {"paymentGateway": "tripay"}
