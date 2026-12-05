import json

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from lightbill_mcp_server import server as s


def body(api):
    return json.loads(api.calls[-1].content)


# ── Poin 13: None = tidak diubah; 0 / "" = nilai sah ──────────────────────
async def test_package_update_can_set_zero_and_clear(api):
    await s.lb_package_update("p1", price=0, valid_days=0, description="")
    assert body(api) == {"id": "p1", "price": 0, "validDays": 0, "description": ""}


async def test_update_omits_unset_fields(api):
    await s.lb_package_update("p1", name="Baru")
    assert body(api) == {"id": "p1", "name": "Baru"}
    await s.lb_customer_update("c1")
    assert body(api) == {"id": "c1"}


async def test_customer_clear_notes(api):
    await s.lb_customer_update("c1", notes="", address="")
    assert body(api) == {"id": "c1", "notes": "", "address": ""}


async def test_mitra_zero_commission(api):
    await s.lb_mitra_edit("m1", commission_rate=0)
    assert body(api) == {"action": "edit", "id": "m1", "commissionRate": 0}


async def test_expense_zero_amount(api):
    await s.lb_expense_update("e1", amount=0)
    assert body(api) == {"action": "update", "id": "e1", "amount": 0}


async def test_odc_odp_zero_coordinates_and_capacity(api):
    await s.lb_odc_create("ODC-1", lat=0, lng=0)
    assert body(api) == {"action": "create", "name": "ODC-1", "lat": 0, "lng": 0}
    await s.lb_odp_update("o1", capacity=0)
    assert body(api) == {"action": "update", "id": "o1", "capacity": 0}
    await s.lb_odp_create("ODP-1")
    assert body(api) == {"action": "create", "name": "ODP-1"}


async def test_attendance_equator_coordinates(api):
    await s.lb_attendance_check_in(lat=0, lng=0)
    assert body(api) == {"type": "masuk", "lat": 0, "lng": 0}


# ── Poin 17: enum & pola periode di JSON Schema ─────────────────────────
@pytest.fixture
async def schemas(monkeypatch):
    for k in ("LIGHTBILL_READ_ONLY", "LIGHTBILL_ALLOW_ADMIN", "LIGHTBILL_ENABLE_RAW_API"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("LIGHTBILL_READ_ONLY", "0")
    monkeypatch.setenv("LIGHTBILL_ALLOW_ADMIN", "1")
    import importlib
    mod = importlib.reload(s)
    async with Client(mod.mcp) as c:
        yield {t.name: t.input_schema for t in await c.list_tools()}, c
    monkeypatch.delenv("LIGHTBILL_READ_ONLY"); monkeypatch.delenv("LIGHTBILL_ALLOW_ADMIN")
    importlib.reload(s)


def enum_of(schema, param):
    p = schema["properties"][param]
    for part in [p, *p.get("anyOf", [])]:
        if "enum" in part:
            return set(part["enum"])
    raise AssertionError(f"{param} tanpa enum: {p}")


@pytest.mark.parametrize("tool,param,expected", [
    ("lb_staff_create", "role", {"owner", "admin", "noc", "kasir", "teknisi", "reseller"}),
    ("lb_staff_update", "role", {"owner", "admin", "noc", "kasir", "teknisi", "reseller"}),
    ("lb_invoice_mark_paid", "method", {"tunai", "transfer", "qris"}),
    ("lb_router_create", "version", {"v6", "v7"}),
    ("lb_router_update", "version", {"v6", "v7"}),
    ("lb_router_create", "connection_mode", {"auto", "ssh", "api", "webfig"}),
    ("lb_olt_create", "protocol", {"telnet", "ssh"}),
    ("lb_olt_update", "protocol", {"telnet", "ssh"}),
    ("lb_package_create", "pkg_type", {"pppoe", "hotspot"}),
    ("lb_package_update", "pkg_type", {"pppoe", "hotspot"}),
    ("lb_template_create", "template_type", {"reminder", "isolir", "aktivasi"}),
    ("lb_template_update", "template_type", {"reminder", "isolir", "aktivasi"}),
    ("lb_attendance_check_in", "att_type", {"masuk", "pulang"}),
    ("lb_hotspot_create_batch", "user_mode", {"vc", "up"}),
    ("lb_ticket_create", "priority", {"low", "normal", "high", "urgent"}),
    ("lb_ticket_action", "action", {"CLAIM", "ASSIGN", "RESOLVE", "PENDING", "CLOSE"}),
    ("lb_job_create", "job_type", {"instalasi", "perbaikan", "survey"}),
    ("lb_job_update_status", "status", {"open", "in_progress", "done", "cancelled"}),
    ("lb_inventory_return", "target_status", {"ready", "repair", "retired"}),
    ("lb_payment_gateway_set", "gateway", {"tripay", "duitku", "midtrans", "xendit"}),
])
async def test_enum_in_schema(schemas, tool, param, expected):
    assert enum_of(schemas[0][tool], param) == expected


async def test_invalid_enum_rejected_before_request(schemas, api):
    _, c = schemas
    with pytest.raises(ToolError):
        await c.call_tool("lb_staff_create", {"name": "x", "username": "x", "password": "x", "role": "superuser"})
    assert not api.calls


@pytest.mark.parametrize("tool,value,ok", [
    ("lb_payroll_generate", "2026-08", True), ("lb_payroll_generate", "2026-13", False),
    ("lb_payroll_generate", "08-2026", False), ("lb_payroll_generate", "", False),
    ("lb_invoice_generate", "", True), ("lb_invoice_generate", "2026-12", True),
    ("lb_invoice_generate", "desember", False),
])
async def test_period_pattern(schemas, api, tool, value, ok):
    _, c = schemas
    if ok:
        await c.call_tool(tool, {"period": value})
        assert api.calls
    else:
        with pytest.raises(ToolError):
            await c.call_tool(tool, {"period": value})
        assert not api.calls
