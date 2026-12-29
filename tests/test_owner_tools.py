"""Sesi owner hanya untuk tool tier "owner"; tidak pernah menjadi cadangan saat AI key ditolak."""
import json

import httpx
import pytest
from fastmcp.exceptions import ToolError

from lightbill_mcp_server import core
from lightbill_mcp_server import server as s


@pytest.fixture
def seen(monkeypatch):
    monkeypatch.setenv("LIGHTBILL_API_KEY", "ai-key")
    monkeypatch.setenv("LIGHTBILL_BASE_URL", "https://lb.example")
    monkeypatch.setenv("LIGHTBILL_OWNER_TOKEN", "owner-jwt")
    monkeypatch.setenv("LIGHTBILL_OWNER_USERNAME", "owner")      # diabaikan sepenuhnya
    monkeypatch.setenv("LIGHTBILL_OWNER_PASSWORD", "rahasia")
    calls: list[httpx.Request] = []

    def handler(req):
        calls.append(req)
        if req.headers.get("authorization") == "Bearer owner-jwt":
            return httpx.Response(200, json={"ok": True})
        return httpx.Response(403, json={"error": "Forbidden"})

    monkeypatch.setattr(core, "_client", httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    return calls


async def test_regular_tool_never_escalates_on_403(seen):
    with pytest.raises(ToolError, match="HTTP 403.*AI_API_PERMISSIONS"):
        await s.lb_customer_delete("c1")
    assert len(seen) == 1                                  # tanpa retry, tanpa login
    assert seen[0].headers["x-ai-key"] == "ai-key" and "authorization" not in seen[0].headers


async def test_no_login_is_ever_attempted(seen):
    for call in (s.lb_customer_delete("c1"), s.lb_payment_gateway_set(payment_gateway="tripay")):
        try:
            await call
        except ToolError:
            pass
    assert all(c.url.path != "/api/auth/login" for c in seen)


async def test_owner_tool_uses_only_owner_token(seen):
    out = await s.lb_payment_gateway_set(payment_gateway="tripay", tripay_is_production=False)
    assert json.loads(out) == {"ok": True}
    req = seen[0]
    assert (req.method, req.url.path) == ("PUT", "/api/tenant")
    assert req.headers["authorization"] == "Bearer owner-jwt" and "x-ai-key" not in req.headers
    assert json.loads(req.content) == {"paymentGateway": "tripay", "tripayIsProduction": False}


async def test_owner_tool_without_token_fails_before_request(seen, monkeypatch):
    monkeypatch.delenv("LIGHTBILL_OWNER_TOKEN")
    with pytest.raises(ToolError, match="LIGHTBILL_OWNER_TOKEN"):
        await s.lb_payment_gateway_set(payment_gateway="none")
    assert seen == []


async def test_owner_tool_rejected_token_hint(monkeypatch, seen):
    monkeypatch.setenv("LIGHTBILL_OWNER_TOKEN", "expired")
    with pytest.raises(ToolError, match="token owner"):
        await s.lb_payment_gateway_set(payment_gateway="none")


async def test_empty_change_rejected(seen):
    with pytest.raises(ToolError, match="Tidak ada field"):
        await s.lb_payment_gateway_set()
    assert seen == []


def test_gateway_values_match_backend_schema():
    # prisma/schema.prisma: paymentGateway @default("none") // none, midtrans, xendit, tripay, duitku, sumopod, simulator
    from typing import get_args
    assert set(get_args(s.PaymentGateway)) == {"none", "midtrans", "xendit", "tripay", "duitku", "sumopod", "simulator"}
