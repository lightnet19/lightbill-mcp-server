#!/usr/bin/env python3
"""Uji semua tool MCP terhadap instans LightBill UJI (seed demo: `npx prisma db seed`).

PERINGATAN: skrip ini MEMBUAT, MENGUBAH, dan MENGHAPUS data. Jangan jalankan ke produksi.
LightBill uji: AI_API_KEY diisi, AI_API_PERMISSIONS="*", MIKROTIK_SIMULATION="true".

    LIGHTBILL_API_KEY=... python scripts/live_check.py http://localhost:3000

Hanya menerima URL localhost/127.0.0.1 kecuali diberi --bukan-produksi.
Kegagalan yang wajar: ID palsu (404/409), WhatsApp tak terhubung, sesi RADIUS kosong.
"""
import asyncio
import json
import os
import sys
from urllib.parse import urlparse

if len(sys.argv) < 2:
    sys.exit(__doc__)
_url = sys.argv[1]
if urlparse(_url).hostname not in ("localhost", "127.0.0.1") and "--bukan-produksi" not in sys.argv:
    sys.exit("Menolak: URL bukan localhost. Tambahkan --bukan-produksi bila yakin ini instans uji.")
# Tool owner ikut diuji hanya bila LIGHTBILL_OWNER_TOKEN diisi (JWT owner instans uji).
if os.environ.get("LIGHTBILL_OWNER_TOKEN"):
    os.environ["LIGHTBILL_ENABLE_OWNER_TOOLS"] = "1"
os.environ.update(LIGHTBILL_READ_ONLY="0", LIGHTBILL_ALLOW_ADMIN="1", LIGHTBILL_ENABLE_RAW_API="1",
                  LIGHTBILL_BASE_URL=_url)
import httpx  # noqa: E402
from fastmcp import Client  # noqa: E402
from lightbill_mcp_server import core  # noqa: E402
from lightbill_mcp_server import server as s  # noqa: E402

core._client = httpx.AsyncClient(timeout=httpx.Timeout(180, connect=10))
R = {}          # name -> (ok, text)
c: Client


async def call(_tool, **args):
    name = _tool
    try:
        r = await c.call_tool(name, args, raise_on_error=False)
        text = r.content[0].text if r.content else ""
        ok = not r.is_error
    except Exception as e:  # noqa: BLE001
        ok, text = False, f"{type(e).__name__}: {e}"
    R.setdefault(name, []).append((ok, text[:300].replace("\n", " ")))
    try:
        return ok, json.loads(text)
    except Exception:  # noqa: BLE001
        return ok, text


def items(d, key=None):
    if isinstance(d, dict):
        if key and key in d:
            return d[key]
        for v in d.values():
            if isinstance(v, list):
                return v
    return d if isinstance(d, list) else []


async def raw(path):
    return await core._call("GET", path)


async def main():
    global c
    async with Client(s.mcp) as client:
        c = client
        tools = {t.name for t in await c.list_tools()}
        print("tools:", len(tools))

        # ── baca ──
        for n in ["lb_dashboard", "lb_list_packages", "lb_list_templates", "lb_list_routers", "lb_olt_health",
                  "lb_list_olts", "lb_whatsapp_status", "lb_finance_overview", "lb_finance_daily",
                  "lb_finance_monthly", "lb_finance_yearly", "lb_expense_list", "lb_attendance_list",
                  "lb_hotspot_list", "lb_mitra_list", "lb_odc_list", "lb_odp_list", "lb_network_topology",
                  "lb_ticket_list", "lb_chat_list", "lb_chat_unread", "lb_job_list", "lb_activity_logs",
                  "lb_backup_logs", "lb_analytics_churn", "lb_analytics_forecasting", "lb_analytics_settings",
                  "lb_payroll_profiles", "lb_hr_settings", "lb_inventory_devices",
                  "lb_inventory_consumables", "lb_inventory_logs", "lb_field_registrations", "lb_radius_sessions",
                  "lb_tenant_settings", "lb_tenant_subscription", "lb_changelog", "lb_payment_verification_list",
                  "lb_staff_list"]:
            await call(n)
        await call("lb_hr_incentives", period="2026-11")
        await call("lb_list_customers", search="Ahmad")
        await call("lb_list_customers", status="active")
        await call("lb_list_invoices", status="lunas")
        await call("lb_api_get", path="/api/dashboard")
        await call("lb_isolir_lookup", query="Ahmad")
        cust = items(await raw("/api/customers"))[0]["id"]
        await call("lb_customer_sessions", customer_id=cust)
        await call("lb_customer_usage", customer_id=cust)
        await call("lb_finance_monthly", month="2026-11")
        await call("lb_activity_logs", limit=5, start_date="2026-01-01")
        await call("lb_router_ping_all")
        await call("lb_customer_counts")
        n = await raw("/api/customers?counts=1")
        R["lb_customer_counts"].append((n["all"] == len(items(await raw("/api/customers"))), f"verifikasi {n}"))
        await call("lb_attendance_list", date="2020-01-01")
        R["lb_attendance_list"].append(((await raw("/api/attendance?date=2020-01-01"))["attendances"] == [], "verifikasi satu hari"))

        routers = items(await raw("/api/routers"))
        rid = routers[0]["id"]
        for n in ["lb_router_test", "lb_router_sync", "lb_router_traffic", "lb_router_pppoe_traffic",
                  "lb_router_resource", "lb_router_syslog", "lb_router_ip_pools", "lb_router_ping_stats",
                  "lb_router_top_consumers", "lb_router_active_sessions"]:
            await call(n, router_id=rid)

        pkgs = items(await raw("/api/packages"))
        pkg = next(p for p in pkgs if p.get("type") == "pppoe")["id"]

        # ── pelanggan ──
        ok, d = await call("lb_customer_create", name="MCP Test", phone="6281200001111", package_id=pkg,
                           router_id=rid, pppoe_user="mcptest01", pppoe_pass="Rahasia123", address="Jl. Uji",
                           billing_mode="FIXED_DATE", billing_day=5, lat=-8.17, lng=113.7, notes="awal")
        new_cust = (d.get("customer") or d).get("id") if isinstance(d, dict) else None
        if new_cust:
            await call("lb_customer_update", customer_id=new_cust, notes="", status="active")
            cur = next(x for x in items(await raw("/api/customers")) if x["id"] == new_cust)
            R["lb_customer_update"].append((cur.get("notes") in ("", None) and cur.get("address") == "Jl. Uji",
                                           f"verifikasi notes={cur.get('notes')!r} address={cur.get('address')!r}"))
            await call("lb_customer_suspend", customer_id=new_cust, reason="uji")
            await call("lb_customer_reactivate", customer_id=new_cust)
            await call("lb_customer_connection", customer_id=new_cust)
            await call("lb_customer_update", customer_id=new_cust, status="isolir")
            await call("lb_customer_grace_period", customer_id=new_cust, until="2099-12-31", reason="uji")
            cur = next(x for x in items(await raw("/api/customers")) if x["id"] == new_cust)
            R["lb_customer_grace_period"].append((cur["status"] == "active" and bool(cur.get("gracePeriodUntil")),
                                                 f"verifikasi status={cur['status']} until={cur.get('gracePeriodUntil')}"))
            await call("lb_customer_grace_period", customer_id=new_cust, until=None)
            await call("lb_router_sync_action", router_id=rid, action="push", customer_id=new_cust)

        # ── staf ──
        ok, d = await call("lb_staff_create", name="Teknisi MCP", username="tek_mcp", password="Rahasia123", role="teknisi")
        staff_id = (d.get("staff") or {}).get("id") if isinstance(d, dict) else None
        if staff_id:
            await call("lb_staff_update", staff_id=staff_id, name="Teknisi MCP 2")
            st = next(x for x in items(await raw("/api/staff"), "staff") if x["id"] == staff_id)
            R["lb_staff_update"].append((st["name"] == "Teknisi MCP 2" and st["role"] == "teknisi", f"verifikasi {st}"))

        # ── tagihan ──
        await call("lb_invoice_generate", period="2026-12", due_date="2026-12-10")
        inv = next((i for i in items(await raw("/api/invoices")) if i.get("status") != "lunas"), None)
        if inv:
            await call("lb_invoice_mark_paid", invoice_id=inv["id"], method="tunai")

        # ── paket ──
        ok, d = await call("lb_package_create", name="MCP 20M", price=150000, speed="20M/20M", profile_name="20M",
                           fup_limit=300, fup_rate_limit="2 Mbps")
        new_pkg = d.get("id") if isinstance(d, dict) else None
        if new_pkg:
            await call("lb_package_update", package_id=new_pkg, price=0)
            p = next(x for x in items(await raw("/api/packages")) if x["id"] == new_pkg)
            R["lb_package_update"].append((p["price"] == 0 and p.get("fupLimit") == 300 and p.get("fupRateLimit") == "2M/2M",
                                            f"verifikasi price={p['price']} fup={p.get('fupLimit')} rate={p.get('fupRateLimit')}"))

        # ── template ──
        ok, d = await call("lb_template_create", title="MCP T", content="Halo {nama}", template_type="custom")
        tpl = d.get("id") if isinstance(d, dict) else None
        if tpl:
            await call("lb_template_update", template_id=tpl, content="Halo lagi {nama}")
            t = next(x for x in items(await raw("/api/templates")) if x["id"] == tpl)
            R["lb_template_update"].append((t["title"] == "MCP T" and t["type"] == "custom", f"verifikasi {t['title']}/{t['type']}"))

        # ── router CRUD (konfigurasi VPN harus bertahan) ──
        ok, d = await call("lb_router_create", name="MCP Router", host="10.9.9.9", username="admin", password="x",
                           port=8728, version="v6", connection_mode="vpn", vpn_host="10.8.0.9", vpn_port=8728)
        new_r = d.get("id") if isinstance(d, dict) else None
        if new_r:
            await call("lb_router_update", router_id=new_r, notes="diubah")
            r = next(x for x in items(await raw("/api/routers")) if x["id"] == new_r)
            R["lb_router_update"].append((r["connectionMode"] == "vpn" and r["vpnHost"] == "10.8.0.9" and r["version"] == "v6",
                                         f"verifikasi mode={r['connectionMode']} vpn={r['vpnHost']} ver={r['version']}"))

        # ── OLT ──
        ok, d = await call("lb_olt_create", name="MCP OLT", vendor="simulation", host="10.7.7.7", username="u",
                           password="p", model="SIM", port=2323, protocol="ssh", connect_mode="vpn")
        olt = d.get("id") if isinstance(d, dict) else None
        if olt:
            await call("lb_olt_update", olt_id=olt, name="MCP OLT 2")
            o = await raw(f"/api/olt/{olt}")
            R["lb_olt_update"].append((o["port"] == 2323 and o["protocol"] == "ssh" and o["connectMode"] == "vpn" and o["model"] == "SIM",
                                      f"verifikasi port={o['port']} proto={o['protocol']} mode={o['connectMode']} model={o['model']}"))
            await call("lb_olt_test", olt_id=olt)
            await call("lb_olt_discovery", olt_id=olt)
            await call("lb_olt_ont_list", olt_id=olt)
            ok, d = await call("lb_olt_ont_create", olt_id=olt, sn="ZTEG12345678", pon_port="1/1/1", onu_id=1, onu_type="ZTE-F660", vlan=100)
            onts = items(await raw(f"/api/olt/{olt}/ont"))
            if onts:
                ont = onts[0]["id"]
                await call("lb_olt_ont_history", olt_id=olt, ont_id=ont)
                await call("lb_olt_ont_reboot", olt_id=olt, ont_id=ont)
                await call("lb_olt_ont_delete", olt_id=olt, ont_id=ont)
            await call("lb_olt_ont_create", olt_id=olt, sn="ZTEG87654321", pon_port="1/1/1", onu_id=2, onu_type="ZTE-F660", vlan=100)
            for o in items(await raw(f"/api/olt/{olt}/ont")):
                await call("lb_olt_ont_delete", olt_id=olt, ont_id=o["id"], record_only=True)
            await call("lb_olt_ztp_list", olt_id=olt)
            await call("lb_olt_ztp_create", olt_id=olt, pon_port="1/1/2", router_id=rid, package_id=pkg, vlan_id=100,
                       omci_mode="bridge")

        # ── keuangan ──
        ok, d = await call("lb_expense_create", category="listrik", amount=500000, description="PLN", expense_date="2026-11-03")
        exp = (d.get("expense") or {}).get("id") if isinstance(d, dict) else None
        exp = exp or next((x["id"] for x in items(await raw("/api/expenses"), "expenses")), None)
        if exp:
            await call("lb_expense_update", expense_id=exp, amount=550000)
            e = next(x for x in items(await raw("/api/expenses"), "expenses") if x["id"] == exp)
            R["lb_expense_update"].append((e["amount"] == 550000 and e["description"] == "PLN" and str(e["date"]).startswith("2026-11-03"),
                                          f"verifikasi amount={e['amount']} desc={e['description']} date={e['date']}"))

        await call("lb_attendance_check_in", att_type="in", lat=-8.17, lng=113.7)

        # ── hotspot & mitra ──
        ok, d = await call("lb_mitra_create", name="Toko MCP", phone="6281299990000", commission_rate=0.2, password="Rahasia123")
        mitra = next((x["id"] for x in items(await raw("/api/mitra"), "mitras")), None)
        if mitra:
            await call("lb_mitra_deposit", mitra_id=mitra, amount=100000)
            await call("lb_mitra_edit", mitra_id=mitra, phone="6281299990001")
            m = next(x for x in items(await raw("/api/mitra"), "mitras") if x["id"] == mitra)
            R["lb_mitra_edit"].append((m["commissionRate"] == 0.2 and m["phone"] == "6281299990001", f"verifikasi komisi={m['commissionRate']}"))
        hs_pkg = next((p for p in pkgs if p.get("type") == "hotspot"), pkgs[0])
        await call("lb_hotspot_create_batch", router_id=rid, name="MCP Batch", profile_name=hs_pkg.get("profileName") or "default",
                   qty=3, package_id=hs_pkg["id"], price=5000)
        batch = next((b["id"] for b in items(await raw("/api/hotspot"))), None)
        if batch:
            await call("lb_hotspot_batch_detail", batch_id=batch)

        # ── ODC/ODP ──
        await call("lb_odc_create", name="ODC-MCP", lat=-8.1, lng=113.7, capacity=24)
        odc = next(x["id"] for x in items(await raw("/api/network/odc"), "odcs") if x["name"] == "ODC-MCP")
        await call("lb_odc_update", odc_id=odc, notes="ok")
        o = next(x for x in items(await raw("/api/network/odc"), "odcs") if x["id"] == odc)
        R["lb_odc_update"].append((o["capacity"] == 24 and o["lat"] == -8.1, f"verifikasi cap={o['capacity']} lat={o['lat']}"))
        await call("lb_odp_create", name="ODP-MCP", odc_id=odc, capacity=16)
        odp = next(x["id"] for x in items(await raw("/api/network/odp"), "odps") if x["name"] == "ODP-MCP")
        await call("lb_odp_update", odp_id=odp, notes="ok")
        p = next(x for x in items(await raw("/api/network/odp"), "odps") if x["id"] == odp)
        R["lb_odp_update"].append((p["capacity"] == 16 and p["odcId"] == odc, f"verifikasi cap={p['capacity']} odc={p['odcId']}"))

        # ── gangguan jaringan ──
        await call("lb_incident_list")
        ok, d = await call("lb_incident_create", scope="odp", target_id=odp, title="Kabel putus (uji)",
                           estimated_end="2099-01-01T18:00:00+07:00")
        inc = next((i["id"] for i in (await raw("/api/network/incidents"))["active"] if i.get("odpId") == odp), "tidak-ada")
        await call("lb_incident_update", incident_id=inc, title="Kabel putus 2", estimated_end="")
        i = next(x for x in (await raw("/api/network/incidents"))["active"] if x["id"] == inc)
        R["lb_incident_update"].append((i["title"] == "Kabel putus 2" and i["estimatedEnd"] is None, f"verifikasi {i['title']}/{i['estimatedEnd']}"))
        await call("lb_incident_notice_preview", incident_id=inc, kind="start")
        await call("lb_incident_notice_send", incident_id=inc, kind="start")
        await call("lb_incident_resolve", incident_id=inc)

        # ── tiket & chat ──
        ok, d = await call("lb_ticket_create", customer_id=cust, subject="Internet mati", message="Sejak pagi",
                           category="GANGGUAN", priority="HIGH")
        tickets = items(await raw("/api/tickets"))
        if tickets:
            tid = tickets[0]["id"]
            await call("lb_ticket_message", ticket_id=tid, message="Sedang dicek")
            await call("lb_ticket_action", ticket_id=tid, action="CLAIM")
        ok, d = await core._call("POST", "/api/chat", {"customerId": cust}), None
        convs = items(await raw("/api/chat"))
        if convs:
            cid = convs[0]["id"]
            await call("lb_chat_reply", conversation_id=cid, message="Halo, ada yang bisa dibantu?")
            await call("lb_chat_resolve", conversation_id=cid)

        # ── job ──
        if staff_id:
            await call("lb_job_create", title="Pasang baru", staff_id=staff_id, job_type="install")
            jobs = items(await raw("/api/jobs"))
            if jobs:
                await call("lb_job_update_status", job_id=jobs[0]["id"], status="in_progress")
                await call("lb_job_delete", job_id=jobs[0]["id"])

        # ── backup, analitik, HR ──
        await call("lb_backup_export", modules=["packages"])
        await call("lb_analytics_settings_set", churn_algorithm_mode="HEURISTIC")
        if staff_id:
            await call("lb_payroll_profile_create", staff_id=staff_id, base_salary=2500000, daily_allowance=50000)
            await call("lb_payroll_profile_create", staff_id=staff_id, base_salary=2600000)
            pr = next(x for x in items(await raw("/api/hr/payroll-profiles")) if x["id"] == staff_id)["payrollProfile"]
            R["lb_payroll_profile_create"].append((pr["dailyAllowance"] == 50000 and pr["baseSalary"] == 2600000, f"verifikasi {pr}"))
        await call("lb_payroll_generate", period="2026-11")

        # ── inventaris ──
        await call("lb_inventory_device_create", category="ONT", brand="ZTE", model="F660", serial_numbers=["SNMCP0001", "SNMCP0002"])
        devs = [d for d in items(await raw("/api/inventory/devices")) if str(d.get("sn", "")).startswith("SNMCP")]
        await call("lb_inventory_consumable_create", category="kabel", name="Dropcore", quantity=100, unit="m")
        cons = items(await raw("/api/inventory/consumables"))
        if cons:
            await call("lb_inventory_consumable_adjust", consumable_id=cons[0]["id"], quantity_change=-5, reason="uji")
        if devs and staff_id:
            await call("lb_inventory_device_update", device_id=devs[0]["id"], notes="catatan")
            await call("lb_inventory_borrow", device_ids=[devs[0]["id"]], staff_id=staff_id)
            await call("lb_inventory_return", device_id=devs[0]["id"], target_status="AVAILABLE")
            await call("lb_inventory_install", device_id=devs[0]["id"], customer_id=cust,
                       consumables=json.dumps([{"consumableId": cons[0]["id"], "quantity": 2}]) if cons else "")
            await call("lb_inventory_device_delete", device_id=devs[1]["id"])

        # ── WhatsApp (engine lokal mungkin tak tersedia) ──
        await call("lb_whatsapp_send", phone="6281200001111", message="uji")
        await call("lb_whatsapp_start")
        await call("lb_whatsapp_disconnect")
        await call("lb_whatsapp_stop")
        await call("lb_whatsapp_ai_settings_set", persona_name="Lia", hourly_limit=15)
        await call("lb_whatsapp_staff_hold_set", minutes=45)
        wa = await raw("/api/whatsapp")
        R["lb_whatsapp_staff_hold_set"].append((wa["settings"]["staffHoldMinutes"] == 45, "verifikasi jeda bot"))
        ai = wa["ai"]
        R["lb_whatsapp_ai_settings_set"].append((ai["personaName"] == "Lia" and ai["hourlyLimit"] == 15, f"verifikasi {ai}"))

        # ── tenant ──
        await call("lb_tenant_update", address="Jl. Raya Jember", enable_ppn=False, bill_usage_on_stop=False)
        t = await raw("/api/tenant")
        R["lb_tenant_update"].append((t["billUsageOnStop"] is False and t["graceReconnects"] is True, "verifikasi otomatisasi penagihan"))
        before = {k: t[k] for k in ("timezone", "language", "commissionBasis")}
        await call("lb_tenant_update", timezone="Asia/Makassar", language="en", commission_basis="package")
        t = await raw("/api/tenant")
        R["lb_tenant_update"].append(((t["timezone"], t["language"], t["commissionBasis"]) == ("Asia/Makassar", "en", "package"), "verifikasi lokal"))
        await call("lb_tenant_update", timezone=before["timezone"], language=before["language"], commission_basis=before["commissionBasis"])
        if "lb_payment_gateway_set" in tools:
            await call("lb_payment_gateway_set", payment_gateway="simulator", manual_transfer_info="BCA 000 (uji)")
            R["lb_payment_gateway_set"].append(((await raw("/api/tenant"))["paymentGateway"] == "simulator", "verifikasi gateway"))
        await call("lb_api_post", path="/api/customers", body=json.dumps({"action": "set_grace_period", "customerId": cust}))

        # ── registrasi lapangan (buat 2 via API teknisi tak tersedia; panggil dengan id palsu → 404 diharapkan) ──
        await call("lb_field_registration_approve", registration_id="tidak-ada")
        await call("lb_field_registration_reject", registration_id="tidak-ada", reason="uji")

        await call("lb_mitra_deposit_approve", request_id="tidak-ada")
        await call("lb_mitra_deposit_reject", request_id="tidak-ada")

        # ── radius (tanpa sesi → error diharapkan dari backend, bukan dari bentuk request) ──
        await call("lb_radius_kick", session_id="tidak-ada")
        await call("lb_radius_enforce_fup", session_id="tidak-ada")
        await call("lb_radius_reset_fup", session_id="tidak-ada")
        await call("lb_payment_verification_approve", verification_id="tidak-ada")
        await call("lb_payment_verification_reject", verification_id="tidak-ada")
        await call("lb_router_delete_pppoe_secret", router_id=rid, username="tidak-ada-secret")
        await call("lb_router_sync_action", router_id=rid, action="import", username="impmcp", password="x",
                   name="Import MCP", package_id=pkg)

        # ── hapus ──
        if olt: await call("lb_olt_delete", olt_id=olt)
        if new_r: await call("lb_router_delete", router_id=new_r)
        if tpl: await call("lb_template_delete", template_id=tpl)
        if exp: await call("lb_expense_delete", expense_id=exp)
        await call("lb_odp_delete", odp_id=odp)
        await call("lb_odc_delete", odc_id=odc)
        if new_cust: await call("lb_customer_delete", customer_id=new_cust)
        if new_pkg: await call("lb_package_delete", package_id=new_pkg)
        if staff_id: await call("lb_staff_delete", staff_id=staff_id)

    missing = sorted(tools - set(R))
    bad = {n: v for n, v in R.items() if not all(ok for ok, _ in v)}
    print(f"dipanggil: {len(R)}/{len(tools)}; belum dipanggil: {missing}")
    print(f"lulus: {len(R) - len(bad)}; gagal: {len(bad)}")
    for n, v in sorted(bad.items()):
        for ok, t in v:
            if not ok:
                print(f"  ✗ {n}: {t}")
    return bool(missing)


sys.exit(1 if asyncio.run(main()) else 0)
