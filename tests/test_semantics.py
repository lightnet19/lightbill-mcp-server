"""Kontrak MCP ↔ handler LightBill (lightbill-app/src/app/api/**/route.ts @ 6a77bc8, v5.28.0)."""
import importlib
import json

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from lightbill_mcp_server import core, server as s


def last(api):
    r = api.calls[-1]
    return r.method, r.url.path, (json.loads(r.content) if r.content else None)


# ── Method/route yang sebelumnya salah ──────────────────────────────────
async def test_router_sync_is_get_compare(api):
    await s.lb_router_sync("r1")
    assert last(api)[:2] == ("GET", "/api/routers/r1/sync")


async def test_router_sync_action_payload(api):
    await s.lb_router_sync_action("r1", "push", customer_id="c1")
    assert last(api) == ("POST", "/api/routers/r1/sync/actions", {"action": "push", "payload": {"customerId": "c1"}})
    await s.lb_router_sync_action("r1", "import", username="u", password="p", name="N", package_id="k")
    assert last(api)[2] == {"action": "import", "payload": {"username": "u", "password": "p", "name": "N", "packageId": "k"}}
    with pytest.raises(ToolError):
        await s.lb_router_sync_action("r1", "fix")


async def test_router_delete_secret(api):
    await s.lb_router_delete_pppoe_secret("r1", "budi")
    assert last(api)[2] == {"action": "delete_mk", "payload": {"username": "budi"}}


async def test_olt_discovery_is_get(api):
    await s.lb_olt_discovery("o1")
    assert last(api)[:2] == ("GET", "/api/olt/o1/discovery")


async def test_router_test_uses_saved_router(api):
    await s.lb_router_test("r1")
    r = api.calls[-1]
    assert (r.method, r.url.path, dict(r.url.params)) == ("GET", "/api/routers/test", {"id": "r1"})


# ── Nama field / nilai yang sebelumnya salah ───────────────────────────
async def test_chat_reply_uses_content(api):
    await s.lb_chat_reply("cv1", "Halo")
    assert last(api)[2] == {"content": "Halo", "contentType": "text"}


async def test_attendance_in_out(api):
    await s.lb_attendance_check_in("out", lat=-8.17, lng=113.7)
    assert last(api)[2] == {"type": "out", "lat": -8.17, "lng": 113.7}


async def test_consumable_adjust_fields(api):
    await s.lb_inventory_consumable_adjust("k1", -3, reason="pasang")
    assert last(api) == ("POST", "/api/inventory/consumables/k1/adjust",
                         {"quantityChange": -3, "action": "CONSUMED", "reason": "pasang"})
    await s.lb_inventory_consumable_adjust("k1", 10)
    assert last(api)[2]["action"] == "ADDED"


async def test_device_create_items_array(api):
    await s.lb_inventory_device_create("ONT", "ZTE", "F660", ["SN1", " SN2 ", ""])
    assert last(api)[2]["items"] == [{"sn": "SN1"}, {"sn": "SN2"}]


async def test_borrow_and_return(api):
    await s.lb_inventory_borrow(["d1", "d2"], "st1")
    assert last(api)[2] == {"deviceIds": ["d1", "d2"], "staffId": "st1"}
    await s.lb_inventory_return("d1")
    assert last(api)[2] == {"deviceId": "d1", "targetStatus": "AVAILABLE"}


async def test_install_requires_customer_and_parses_consumables(api):
    await s.lb_inventory_install("d1", "c1", '[{"consumableId": "k1", "quantity": 2}]')
    assert last(api)[2] == {"deviceId": "d1", "customerId": "c1", "consumables": [{"consumableId": "k1", "quantity": 2}]}
    with pytest.raises(ToolError):
        await s.lb_inventory_install("d1", "c1", '[{"quantity": 2}]')


async def test_invoice_generate_requires_due_date(api):
    await s.lb_invoice_generate("2026-12", "2026-12-10")
    assert last(api)[2] == {"action": "generate", "period": "2026-12", "dueDate": "2026-12-10", "enableProrata": False}


async def test_backup_modules_array(api):
    await s.lb_backup_export(["customers", "invoices"])
    assert last(api)[2] == {"modules": ["customers", "invoices"]}


async def test_ticket_create_and_action(api):
    await s.lb_ticket_create("c1", "Internet mati", "Sejak pagi", category="GANGGUAN", priority="HIGH")
    assert last(api)[2] == {"customerId": "c1", "subject": "Internet mati", "message": "Sejak pagi",
                            "category": "GANGGUAN", "priority": "HIGH"}
    with pytest.raises(ToolError):
        await s.lb_ticket_action("t1", "ASSIGN")
    await s.lb_ticket_action("t1", "RESOLVE", note="selesai")
    assert last(api)[2] == {"action": "RESOLVE", "note": "selesai"}


async def test_job_create_requires_staff(api):
    await s.lb_job_create("Pasang", "st1", "repair")
    assert last(api)[2] == {"action": "create", "title": "Pasang", "staffId": "st1", "type": "repair"}


async def test_hotspot_batch_fields(api):
    await s.lb_hotspot_create_batch("r1", "Batch A", "1jam", 10, user_length=8, char_type="num")
    b = last(api)[2]
    assert b["name"] == "Batch A" and b["profileName"] == "1jam" and b["userLength"] == 8 and b["charType"] == "num"
    assert "packageId" not in b


async def test_ztp_requires_vlan(api):
    await s.lb_olt_ztp_create("o1", "ALL", "r1", "p1", 100, omci_mode="bridge")
    assert last(api)[2] == {"ponPort": "ALL", "routerId": "r1", "packageId": "p1", "vlanId": 100,
                            "enableHotspot": False, "isEnabled": True, "omciMode": "bridge"}


async def test_list_filters(api):
    await s.lb_list_invoices(period="2026-11", status="jatuh_tempo")
    assert dict(api.calls[-1].url.params) == {"period": "2026-11", "status": "jatuh_tempo"}
    await s.lb_inventory_devices(status="BORROWED", staff_id="st1")
    assert dict(api.calls[-1].url.params) == {"status": "BORROWED", "staffId": "st1"}


async def test_customer_create_and_update(api):
    await s.lb_customer_create("Budi", "6281", "p1", "r1", billing_mode="CYCLE", billing_day=5)
    b = last(api)[2]
    assert b["billingMode"] == "CYCLE" and b["billingDayFixed"] == 5 and "lat" not in b
    await s.lb_customer_update("c1", notes="", status="nonaktif")
    assert last(api) == ("PUT", "/api/customers", {"id": "c1", "notes": "", "status": "nonaktif"})


async def test_tenant_update_has_no_payment_fields(api):
    await s.lb_tenant_update(address="", enable_ppn=True)
    assert last(api)[2] == {"address": "", "enablePPN": True}
    with pytest.raises(ToolError):
        await s.lb_tenant_update()


# ── Endpoint full-replace: nilai lama harus ikut terkirim ──────────────
ROUTER = {"id": "r1", "name": "R1", "host": "10.0.0.1", "port": 8728, "username": "admin", "version": "v6",
          "bridgeUrl": None, "publicHost": "pub.example", "publicPort": 8443, "vpnHost": "10.8.0.2",
          "vpnPort": 8728, "tunnelUrl": None, "connectionMode": "vpn", "location": "Jember", "notes": "x",
          "authMode": "local", "nasIpAddress": None, "coaPort": 3799, "_count": {"customers": 3}}


async def test_router_update_preserves_config(api):
    api.routes[("GET", "/api/routers")] = [ROUTER]
    await s.lb_router_update("r1", name="R1-baru")
    m, p, b = last(api)
    assert (m, p) == ("PUT", "/api/routers")
    assert b["name"] == "R1-baru" and b["connectionMode"] == "vpn" and b["vpnHost"] == "10.8.0.2"
    assert b["publicPort"] == 8443 and b["version"] == "v6" and "password" not in b and "_count" not in b


async def test_router_update_unreadable_radius_secret_is_left_to_backend(api):
    # Tanpa VIEW_DEVICE_CREDENTIALS secret tidak terbaca; LightBill >= 5.17.9 mempertahankannya bila tidak dikirim.
    api.routes[("GET", "/api/routers")] = [{**ROUTER, "authMode": "radius"}]
    await s.lb_router_update("r1", notes="y")
    assert "radiusSecret" not in last(api)[2] and last(api)[2]["authMode"] == "radius"
    await s.lb_router_update("r1", notes="y", radius_secret="s3cret")
    assert last(api)[2]["radiusSecret"] == "s3cret"


async def test_router_update_unknown_id(api):
    api.routes[("GET", "/api/routers")] = [ROUTER]
    with pytest.raises(ToolError, match="tidak ditemukan"):
        await s.lb_router_update("zz", name="x")


async def test_olt_update_preserves_config(api):
    api.routes[("GET", "/api/olt/o1")] = {"id": "o1", "name": "OLT", "vendor": "zte", "model": "C320", "host": "h",
                                          "port": 2323, "protocol": "ssh", "connectMode": "vpn", "vpnType": "L2TP",
                                          "vpnNotes": None, "agentUrl": None, "isActive": True, "username": "u"}
    await s.lb_olt_update("o1", name="OLT-2")
    b = last(api)[2]
    assert b["port"] == 2323 and b["protocol"] == "ssh" and b["connectMode"] == "vpn" and b["model"] == "C320"
    assert "username" not in b and "password" not in b


async def test_staff_update_fills_required_fields(api):
    api.routes[("GET", "/api/staff")] = {"success": True, "staff": [{"id": "s1", "name": "Ani", "username": "ani", "role": "kasir"}]}
    await s.lb_staff_update("s1", is_active=False)
    assert last(api)[2] == {"action": "update", "id": "s1", "name": "Ani", "username": "ani", "role": "kasir", "isActive": False}


async def test_template_update_fills_required_fields(api):
    api.routes[("GET", "/api/templates")] = [{"id": "t1", "title": "T", "content": "C", "type": "reminder"}]
    await s.lb_template_update("t1", content="Baru")
    assert last(api)[2] == {"id": "t1", "title": "T", "content": "Baru", "type": "reminder"}


async def test_expense_update_keeps_date(api):
    api.routes[("GET", "/api/expenses")] = {"success": True, "expenses": [
        {"id": "e1", "category": "listrik", "amount": 500000, "description": "PLN", "date": "2026-11-03T00:00:00.000Z"}]}
    await s.lb_expense_update("e1", amount=550000)
    assert last(api)[2] == {"action": "update", "id": "e1", "category": "listrik", "amount": 550000,
                            "description": "PLN", "date": "2026-11-03T00:00:00.000Z"}


async def test_mitra_edit_keeps_commission(api):
    api.routes[("GET", "/api/mitra")] = {"success": True, "mitras": [
        {"id": "m1", "name": "Toko A", "phone": "6281", "address": "Jl", "commissionRate": 0.2, "area": "X"}]}
    await s.lb_mitra_edit("m1", phone="6282")
    assert last(api)[2] == {"action": "edit", "id": "m1", "name": "Toko A", "phone": "6282", "address": "Jl",
                            "commissionRate": 0.2, "area": "X"}


async def test_odp_update_keeps_fields(api):
    api.routes[("GET", "/api/network/odp")] = {"success": True, "odps": [
        {"id": "p1", "odcId": "c1", "name": "ODP-1", "location": "L", "lat": -8.1, "lng": 113.7, "capacity": 16, "notes": None}]}
    await s.lb_odp_update("p1", notes="ok")
    assert last(api)[2] == {"action": "update", "id": "p1", "odcId": "c1", "name": "ODP-1", "location": "L",
                            "lat": -8.1, "lng": 113.7, "capacity": 16, "notes": "ok"}


async def test_package_update_keeps_fup(api):
    api.routes[("GET", "/api/packages")] = [{"id": "k1", "name": "10M", "fupLimit": 300}]
    await s.lb_package_update("k1", price=0)
    assert last(api)[2] == {"id": "k1", "price": 0, "fupLimit": 300}
    await s.lb_package_update("k1", clear_fup=True)
    assert last(api)[2] == {"id": "k1", "fupLimit": None}


async def test_merge_never_writes_redacted_values(api):
    # nilai rahasia dari GET dipakai mentah (bukan '***REDACTED***') bila memang ada
    api.routes[("GET", "/api/routers")] = [{**ROUTER, "authMode": "radius", "radiusSecret": "real"}]
    await s.lb_router_update("r1", notes="y")
    assert last(api)[2]["radiusSecret"] == "real"


# ── LightBill 5.8 – 5.17.18 ─────────────────────────────────────────────
async def test_grace_period_set_and_clear(api):
    await s.lb_customer_grace_period("c1", "2026-12-31", "gajian")
    assert last(api) == ("POST", "/api/customers", {"action": "set_grace_period", "customerId": "c1",
                                                    "gracePeriodUntil": "2026-12-31", "gracePeriodReason": "gajian"})
    await s.lb_customer_grace_period("c1", None)
    assert last(api)[2]["gracePeriodUntil"] is None


async def test_connection_and_ping_all(api):
    await s.lb_customer_connection("c1")
    assert last(api)[:2] == ("GET", "/api/customers/c1/connection")
    await s.lb_router_ping_all()
    assert last(api)[:2] == ("POST", "/api/routers/ping")


async def test_incident_bodies(api):
    path = ("POST", "/api/network/incidents")
    await s.lb_incident_create("odp", "p1", "Kabel putus", estimated_end="2026-12-29T18:00:00+07:00")
    assert last(api) == (*path, {"action": "create", "scope": "odp", "targetId": "p1", "title": "Kabel putus",
                                 "estimatedEnd": "2026-12-29T18:00:00+07:00"})
    await s.lb_incident_update("i1", description="")
    assert last(api) == (*path, {"action": "update", "id": "i1", "description": ""})
    with pytest.raises(ToolError):
        await s.lb_incident_update("i1")
    await s.lb_incident_resolve("i1")
    assert last(api)[2] == {"action": "resolve", "id": "i1"}
    await s.lb_incident_notice_preview("i1", "start")
    assert last(api)[2] == {"action": "notice_preview", "id": "i1", "kind": "start"}
    await s.lb_incident_notice_send("i1", "resolved")
    assert last(api)[2] == {"action": "notice_send", "id": "i1", "kind": "resolved"}


async def test_mitra_deposit_answers(api):
    await s.lb_mitra_deposit_approve("t1")
    assert last(api) == ("POST", "/api/mitra", {"action": "approve_deposit", "id": "t1"})
    await s.lb_mitra_deposit_reject("t1")
    assert last(api)[2] == {"action": "reject_deposit", "id": "t1"}


async def test_whatsapp_disconnect_and_ai_settings(api):
    await s.lb_whatsapp_disconnect()
    assert last(api)[2] == {"action": "disconnect_local"}
    await s.lb_whatsapp_ai_settings_set(enabled=False, persona_name="Lia", hourly_limit=10)
    assert last(api)[2] == {"action": "save_ai_settings", "ai": {"enabled": False, "personaName": "Lia", "hourlyLimit": 10}}


def test_risky_new_tools_are_admin():
    # kirim massal, uang, dan logout yang menghapus sesi tidak boleh aktif di tingkat write
    for n in ("lb_incident_notice_send", "lb_mitra_deposit_approve", "lb_whatsapp_stop", "lb_whatsapp_ai_settings_set"):
        assert s.TIERS[n] == "admin", n


async def test_package_fup_rate(api):
    await s.lb_package_create("P", 1, fup_limit=100, fup_rate_limit="2M/2M")
    assert last(api)[2]["fupRateLimit"] == "2M/2M"
    await s.lb_package_update("p1", price=5, fup_limit=9)
    assert "fupRateLimit" not in last(api)[2]          # tidak dikirim = tidak diubah
    await s.lb_package_update("p1", fup_limit=9, fup_rate_limit="")
    assert last(api)[2]["fupRateLimit"] == ""


async def test_tenant_billing_automation(api):
    await s.lb_tenant_update(bill_usage_on_stop=False, grace_reconnects=True)
    assert last(api)[2] == {"billUsageOnStop": False, "graceReconnects": True}


async def test_payroll_profile_keeps_other_amounts(api):
    api.routes[("GET", "/api/hr/payroll-profiles")] = [{"id": "s1", "payrollProfile": {
        "baseSalary": 1, "dailyAllowance": 20, "ticketIncentive": 30, "installIncentive": 40}}, {"id": "s2", "payrollProfile": None}]
    await s.lb_payroll_profile_create("s1", 500, ticket_incentive=0)
    assert last(api)[2] == {"staffId": "s1", "baseSalary": 500, "dailyAllowance": 20, "ticketIncentive": 0, "installIncentive": 40}
    await s.lb_payroll_profile_create("s2", 500)
    assert last(api)[2] == {"staffId": "s2", "baseSalary": 500}


async def test_report_and_log_params(api):
    await s.lb_finance_monthly("2026-11")
    assert dict(api.calls[-1].url.params) == {"month": "2026-11"}
    await s.lb_activity_logs(action="invoice_delete", page=2)
    assert dict(api.calls[-1].url.params) == {"action": "invoice_delete", "page": "2", "limit": "50"}


async def test_required_backend_fields_always_sent(api):
    await s.lb_inventory_consumable_create("kabel", "Dropcore", 5)
    assert last(api)[2]["unit"] == "pcs"
    await s.lb_field_registration_reject("r1", "data ganda")
    assert last(api)[2] == {"reason": "data ganda"}


async def test_booleans_are_not_redacted(api):
    api.state["json"] = {"ai": {"hasApiKey": True, "apiKey": "sk-1"}}
    assert json.loads(await s.lb_whatsapp_status()) == {"ai": {"hasApiKey": True, "apiKey": "***REDACTED***"}}


# ── LightBill 5.19 – 5.28 ──────────────────────────────────────────────
async def test_attendance_is_one_day(api):
    await s.lb_attendance_list("s1", "2026-12-30")
    assert dict(api.calls[-1].url.params) == {"staffId": "s1", "date": "2026-12-30"}
    await s.lb_attendance_list()
    assert not api.calls[-1].url.params


async def test_customer_counts(api):
    await s.lb_customer_counts()
    assert last(api)[1] == "/api/customers" and dict(api.calls[-1].url.params) == {"counts": "1"}


async def test_ont_delete_record_only_is_opt_in(api):
    await s.lb_olt_ont_delete("o1", "n1")
    assert last(api)[0] == "DELETE" and not api.calls[-1].url.params
    await s.lb_olt_ont_delete("o1", "n1", record_only=True)
    assert dict(api.calls[-1].url.params) == {"recordOnly": "1"}


async def test_staff_hold_zero_is_sent(api):
    await s.lb_whatsapp_staff_hold_set(0)
    assert last(api)[2] == {"action": "save_settings", "settings": {"staffHoldMinutes": 0}}


async def test_isolir_lookup_phone4(api):
    await s.lb_isolir_lookup("budi", "7890")
    assert dict(api.calls[-1].url.params) == {"query": "budi", "phone4": "7890"}


async def test_tenant_locale_and_commission(api):
    await s.lb_tenant_update(commission_basis="package", language="en", timezone="Asia/Makassar")
    assert last(api)[2] == {"commissionBasis": "package", "language": "en", "timezone": "Asia/Makassar"}


@pytest.mark.parametrize("tool,hint", [("lb_ticket_message", "pelanggan"), ("lb_package_update", "memutus sesi"),
                                       ("lb_attendance_list", "SATU HARI")])
async def test_side_effects_are_described(client, tool, hint):
    assert hint in {t.name: t.description for t in await client.list_tools()}[tool]


@pytest.mark.parametrize("phone", ["6281234567890", "+15551234567"])
async def test_whatsapp_accepts_international(client, api, phone):
    await client.call_tool("lb_whatsapp_send", {"phone": phone, "message": "x"})
    assert last(api)[2]["phone"] == phone


# ── Validasi skema sebelum request ─────────────────────────────────────
@pytest.fixture
async def client(monkeypatch):
    for k in ("LIGHTBILL_ENABLE_RAW_API",):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("LIGHTBILL_READ_ONLY", "0")
    monkeypatch.setenv("LIGHTBILL_ALLOW_ADMIN", "1")
    importlib.reload(core)
    mod = importlib.reload(s)
    async with Client(mod.mcp) as c:
        yield c
    monkeypatch.delenv("LIGHTBILL_READ_ONLY")
    monkeypatch.delenv("LIGHTBILL_ALLOW_ADMIN")
    importlib.reload(core)
    importlib.reload(s)


def enum_of(schema, param):
    p = schema["properties"][param]
    for part in [p, *p.get("anyOf", [])]:
        if "enum" in part:
            return set(part["enum"])
    raise AssertionError(f"{param} tanpa enum: {p}")


@pytest.mark.parametrize("tool,param,expected", [
    ("lb_router_create", "connection_mode", {"auto", "local", "public", "vpn", "tunnel", "simulation"}),
    ("lb_olt_create", "vendor", {"zte", "huawei", "vsol", "simulation"}),
    ("lb_olt_create", "connect_mode", {"direct", "vpn", "bridge"}),
    ("lb_attendance_check_in", "att_type", {"in", "out"}),
    ("lb_job_create", "job_type", {"install", "repair", "maintenance"}),
    ("lb_job_update_status", "status", {"pending", "in_progress", "completed", "cancelled"}),
    ("lb_inventory_return", "target_status", {"AVAILABLE", "DAMAGED", "IN_REPAIR"}),
    ("lb_template_create", "template_type", {"invoice", "reminder", "isolir", "aktivasi", "custom"}),
    ("lb_ticket_create", "priority", {"LOW", "NORMAL", "HIGH", "URGENT"}),
    ("lb_ticket_create", "category", {"GANGGUAN", "TAGIHAN", "MUTASI", "GANTI_PASSWORD", "LAINNYA"}),
    ("lb_customer_create", "status", {"active", "isolir", "nonaktif"}),
    ("lb_analytics_settings_set", "churn_algorithm_mode", {"HEURISTIC", "AI"}),
    ("lb_incident_create", "scope", {"router", "odc", "odp"}),
    ("lb_incident_notice_send", "kind", {"start", "resolved"}),
    ("lb_tenant_update", "commission_basis", {"bill", "full_month", "package"}),
    ("lb_tenant_update", "language", {"id", "en"}),
    ("lb_whatsapp_ai_settings_set", "provider", {"openai", "gemini"}),
])
async def test_enum_matches_backend(client, tool, param, expected):
    tools = {t.name: getattr(t, "input_schema", None) or t.inputSchema   # fastmcp 4 / 3
             for t in await client.list_tools()}
    assert enum_of(tools[tool], param) == expected


@pytest.mark.parametrize("tool,args", [
    ("lb_staff_create", {"name": "x", "username": "x", "password": "pendek", "role": "kasir"}),
    ("lb_staff_create", {"name": "x", "username": "x", "password": "panjang123", "role": "superuser"}),
    ("lb_payroll_generate", {"period": "2026-13"}),
    ("lb_invoice_generate", {"period": "2026-12", "due_date": "10-12-2026"}),
    ("lb_olt_ztp_create", {"olt_id": "o", "pon_port": "1/1/1", "router_id": "r", "package_id": "p", "vlan_id": 5000}),
    ("lb_hotspot_create_batch", {"router_id": "r", "name": "n", "profile_name": "p", "qty": 1001}),
    ("lb_mitra_edit", {"mitra_id": "m", "commission_rate": 10}),
    ("lb_whatsapp_send", {"phone": "+6281234", "message": "x"}),
    ("lb_backup_export", {"modules": ["semua"]}),
    ("lb_customer_grace_period", {"customer_id": "c"}),   # until wajib eksplisit (null = cabut)
    ("lb_field_registration_reject", {"registration_id": "r"}),
    ("lb_whatsapp_staff_hold_set", {"minutes": 1441}),
    ("lb_whatsapp_send", {"phone": "081234567890", "message": "x"}),
    ("lb_tenant_update", {"currency": "rupiah"}),
    ("lb_incident_create", {"scope": "odp", "target_id": "p", "title": "x", "estimated_end": "besok"}),
])
async def test_invalid_input_rejected_before_request(client, api, tool, args):
    with pytest.raises(ToolError):
        await client.call_tool(tool, args)
    assert not api.calls


async def test_hr_incentives_requires_period(api):
    await s.lb_hr_incentives("2026-11")
    assert dict(api.calls[-1].url.params) == {"period": "2026-11"}


async def test_ont_create_required_fields(api):
    await s.lb_olt_ont_create("o1", "ZTEG12345678", "1/1/1", 1, "ZTE-F660", 100)
    assert last(api)[2] == {"sn": "ZTEG12345678", "ponPort": "1/1/1", "onuId": 1, "onuType": "ZTE-F660", "vlan": 100}
