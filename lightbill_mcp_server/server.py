"""
LightBill MCP Server — akses API LightBill (ISP billing) untuk AI agents.

Autentikasi via header X-AI-Key (AI_API_KEY di .env LightBill); izin efektif key
ditentukan AI_API_PERMISSIONS di LightBill (default read-only).
Setiap tool diselaraskan dengan handler di lightbill-app/src/app/api/**/route.ts.
"""
import json
from typing import Annotated, Literal

from fastmcp.exceptions import ToolError
from pydantic import Field

from .core import (  # noqa: F401  (diekspor ulang untuk tes & kompatibilitas)
    MAX_BODY_CHARS, RAW_TOOLS, TIERS, _call, _carry, _find, _put, _q, _request, mcp, tool,
)

# ── Enum sesuai backend (prisma/schema.prisma & validasi handler) ──
Role = Literal["owner", "admin", "noc", "kasir", "teknisi", "reseller"]        # lib/permissions.ts ALL_ROLES
CustomerStatus = Literal["active", "isolir", "nonaktif"]
PaymentType = Literal["pascabayar", "prabayar"]
BillingMode = Literal["FIXED_DATE", "CYCLE"]
InvoiceStatus = Literal["draft", "terbit", "jatuh_tempo", "isolir", "lunas", "batal"]
PayMethod = Literal["tunai", "transfer", "qris"]
RouterVersion = Literal["v6", "v7"]
ConnMode = Literal["auto", "local", "public", "vpn", "tunnel", "simulation"]   # Router.connectionMode
AuthMode = Literal["local", "radius"]
OltVendor = Literal["zte", "huawei", "vsol", "simulation"]                    # OltClientFactory
OltProtocol = Literal["telnet", "ssh"]
OltConnectMode = Literal["direct", "vpn", "bridge"]
OmciMode = Literal["router", "bridge"]
PackageType = Literal["pppoe", "hotspot"]
TemplateType = Literal["invoice", "reminder", "isolir", "aktivasi", "custom"]
AttendanceType = Literal["in", "out"]                                          # in = masuk, out = pulang
VoucherMode = Literal["vc", "up"]
VoucherChars = Literal["lower", "upper", "upplow", "num", "mix", "mix1", "mix2"]
PaymentGateway = Literal["none", "midtrans", "xendit", "tripay", "duitku", "sumopod", "simulator"]  # Tenant.paymentGateway
Priority = Literal["LOW", "NORMAL", "HIGH", "URGENT"]
TicketCategory = Literal["GANGGUAN", "TAGIHAN", "MUTASI", "GANTI_PASSWORD", "LAINNYA"]
TicketStatus = Literal["OPEN", "IN_PROGRESS", "PENDING", "RESOLVED", "CLOSED"]
TicketAction = Literal["CLAIM", "ASSIGN", "RESOLVE", "PENDING", "CLOSE"]
JobType = Literal["install", "repair", "maintenance"]
JobStatus = Literal["pending", "in_progress", "completed", "cancelled"]
DeviceStatus = Literal["AVAILABLE", "PENDING_HANDOVER", "BORROWED", "INSTALLED", "DAMAGED", "IN_REPAIR", "RETIRED"]
ReturnStatus = Literal["AVAILABLE", "DAMAGED", "IN_REPAIR"]
StockAction = Literal["ADDED", "CONSUMED", "DAMAGED"]
BackupModule = Literal["customers", "invoices", "packages", "routers", "staff", "expenses"]
ChurnMode = Literal["HEURISTIC", "AI"]
SyncAction = Literal["push", "fix", "import"]
CommissionBasis = Literal["bill", "full_month", "package"]                      # lib/commission.ts
Language = Literal["id", "en"]                                                 # lib/i18n.ts
IncidentScope = Literal["router", "odc", "odp"]                                # lib/network-incidents.ts
NoticeKind = Literal["start", "resolved"]                                      # lib/incident-notices.ts
AiProvider = Literal["openai", "gemini"]                                       # lib/ai/provider.ts
Period = Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="Format YYYY-MM")]
Year = Annotated[str, Field(pattern=r"^\d{4}$", description="Format YYYY")]
DateTimeStr = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(Z|[+-]\d{2}:\d{2})$",
                                   description="ISO 8601 dengan zona waktu, mis. 2026-12-29T18:00:00+07:00")]
Date = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="Format YYYY-MM-DD")]
Vlan = Annotated[int, Field(ge=1, le=4094)]
Salary = Annotated[int, Field(ge=0, le=1_000_000_000)]
Password8 = Annotated[str, Field(min_length=8)]
Commission = Annotated[float, Field(ge=0, le=1, description="Pecahan 0–1 (0.1 = 10%)")]


# ── Dashboard & Pelanggan ──────────────────────────────

@tool("read")
async def lb_dashboard() -> str:
    """Statistik dashboard LightBill: total pelanggan, pendapatan bulan ini, tunggakan, router online."""
    return await _request("GET", "/api/dashboard")


@tool("read")
async def lb_list_customers(
    search: str = "", status: CustomerStatus | None = None, router_id: str = "", package_id: str = "",
) -> str:
    """Daftar pelanggan. Filter opsional: search (nama/PPPoE/telepon/alamat), status, router_id, package_id.
    Gunakan filter: tanpa filter seluruh pelanggan dikembalikan."""
    return await _request("GET", "/api/customers", params={
        "search": search, "status": status, "routerId": router_id, "packageId": package_id})


@tool("read")
async def lb_customer_counts() -> str:
    """Jumlah pelanggan per status (all, active, isolir, nonaktif). Pakai ini untuk pertanyaan jumlah, bukan lb_list_customers.
    LightBill sebelum 5.26 mengabaikan parameternya dan mengembalikan seluruh daftar."""
    return await _request("GET", "/api/customers", params={"counts": "1"})


@tool("read")
async def lb_customer_sessions(customer_id: str) -> str:
    """Sesi PPPoE/aktif pelanggan tertentu di router."""
    return await _request("GET", f"/api/customers/{_q(customer_id)}/sessions")


@tool("read")
async def lb_customer_usage(customer_id: str) -> str:
    """Pemakaian bandwidth pelanggan tertentu (12 bulan terakhir)."""
    return await _request("GET", f"/api/customers/{_q(customer_id)}/usage")


@tool("read")
async def lb_customer_connection(customer_id: str) -> str:
    """Cek LANGSUNG ke router apakah sesi PPPoE pelanggan sedang tersambung (IP, MAC, uptime)."""
    return await _request("GET", f"/api/customers/{_q(customer_id)}/connection")


@tool("write")
async def lb_customer_create(
    name: str,
    phone: str,
    package_id: str,
    router_id: str,
    address: str = "",
    pppoe_user: str = "",
    pppoe_pass: str = "",
    ip_address: str = "",
    status: CustomerStatus = "active",
    payment_type: PaymentType = "pascabayar",
    billing_mode: BillingMode = "FIXED_DATE",
    billing_day: Annotated[int, Field(ge=1, le=31)] = 1,
    lat: float | None = None,
    lng: float | None = None,
    notes: str = "",
) -> str:
    """TAMBAH pelanggan baru (router_id & package_id dari lb_list_routers / lb_list_packages).
    pppoe_user harus unik per ISP. Akun langsung dibuat di router; bila gagal, respons memuat routerError
    dan kredensial tidak dikirim ke pelanggan. Bila berhasil, kredensial dikirim otomatis ke nomor pelanggan."""
    body = {
        "name": name, "phone": phone, "routerId": router_id, "packageId": package_id,
        "address": address or None, "pppoeUser": pppoe_user or None, "pppoePass": pppoe_pass or None,
        "ipAddress": ip_address or None, "status": status, "paymentType": payment_type,
        "billingMode": billing_mode, "billingDayFixed": billing_day, "notes": notes or None,
    }
    _put(body, lat=lat, lng=lng)
    return await _request("POST", "/api/customers", body)


@tool("write")
async def lb_customer_update(
    customer_id: str,
    name: str = "",
    phone: str = "",
    package_id: str = "",
    router_id: str = "",
    address: str | None = None,
    status: CustomerStatus | None = None,
    payment_type: PaymentType | None = None,
    billing_mode: BillingMode | None = None,
    billing_day: Annotated[int, Field(ge=1, le=31)] | None = None,
    pppoe_user: str = "",
    ip_address: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    notes: str | None = None,
) -> str:
    """EDIT data pelanggan (PUT parsial: field yang tidak diisi tidak diubah).
    address/notes/ip_address = "" untuk mengosongkan. Router ikut diperbarui; periksa routerError pada respons.
    PERHATIAN, dapat menerbitkan tagihan: status 'nonaktif' menagih hari terpakai (finalBills, bila
    bill_usage_on_stop aktif); mengubah payment_type/billing_mode/billing_day menagih bulan yang terlewat (billedNow)."""
    body: dict = {"id": customer_id}
    if name: body["name"] = name
    if phone: body["phone"] = phone
    if package_id: body["packageId"] = package_id
    if router_id: body["routerId"] = router_id
    if pppoe_user: body["pppoeUser"] = pppoe_user
    _put(body, address=address, status=status, paymentType=payment_type, billingMode=billing_mode,
         billingDayFixed=billing_day, ipAddress=ip_address, lat=lat, lng=lng, notes=notes)
    return await _request("PUT", "/api/customers", body)


@tool("admin")
async def lb_customer_delete(customer_id: str) -> str:
    """HAPUS pelanggan beserta akun PPPoE-nya di router. Tidak bisa dibatalkan! Ditolak (HTTP 409) bila pelanggan
    punya riwayat tagihan/tiket; gunakan status 'nonaktif' lewat lb_customer_update."""
    return await _request("DELETE", "/api/customers", {"id": customer_id})


@tool("write")
async def lb_customer_suspend(customer_id: str, reason: str = "") -> str:
    """BERHENTI SEMENTARA: status → isolir, profil PPPoE → isolir, sesi aktif diputus. Hari berhenti tidak ditagih.
    Bila router gagal dihubungi, respons memuat routerError."""
    return await _request("POST", "/api/customers", _put(
        {"action": "suspend_temporary", "customerId": customer_id}, reason=reason or None))


@tool("write")
async def lb_customer_reactivate(customer_id: str) -> str:
    """AKTIFKAN kembali pelanggan dari berhenti sementara (tagihannya disesuaikan otomatis)."""
    return await _request("POST", "/api/customers", {"action": "reactivate_from_suspend", "customerId": customer_id})


@tool("write")
async def lb_customer_grace_period(customer_id: str, until: Date | None, reason: str = "") -> str:
    """PENANGGUHAN pembayaran sampai akhir hari `until` (YYYY-MM-DD); until=null mencabut penangguhan.
    Pelanggan yang terisolir karena tagihan langsung dinyalakan kembali (bila grace_reconnects aktif),
    lalu diisolir lagi otomatis bila tanggalnya lewat tanpa pembayaran."""
    return await _request("POST", "/api/customers", {
        "action": "set_grace_period", "customerId": customer_id, "gracePeriodUntil": until,
        "gracePeriodReason": reason or None})


# ── Karyawan (Staff) ───────────────────────────────────

@tool("read")
async def lb_staff_list(role: Role | None = None) -> str:
    """Daftar karyawan (tanpa rahasia). Filter opsional role."""
    return await _request("GET", "/api/staff", params={"role": role})


@tool("admin")
async def lb_staff_create(name: str, username: str, password: Password8, role: Role) -> str:
    """TAMBAH karyawan. Key AI bertindak sebagai admin: hanya boleh memberi role di bawah admin
    (noc/kasir/teknisi/reseller) kecuali belum ada owner aktif."""
    return await _request("POST", "/api/staff", {
        "action": "create", "name": name, "username": username, "password": password, "role": role})


@tool("admin")
async def lb_staff_update(
    staff_id: str, name: str = "", username: str = "", role: Role | None = None,
    password: Password8 | None = None, is_active: bool | None = None,
) -> str:
    """EDIT karyawan. Isi hanya yang diubah; nilai lain diambil dari data saat ini
    (backend mewajibkan name, username, role pada setiap update)."""
    cur = await _find("/api/staff", "staff", staff_id)
    body = {"action": "update", "id": staff_id, "name": name or cur.get("name"),
            "username": username or cur.get("username"), "role": role or cur.get("role")}
    _put(body, password=password, isActive=is_active)
    return await _request("POST", "/api/staff", body)


@tool("admin")
async def lb_staff_delete(staff_id: str) -> str:
    """HAPUS karyawan. Tidak bisa dibatalkan! Ditolak (HTTP 409) bila punya riwayat gaji/absensi/insentif/inventaris/
    pekerjaan; nonaktifkan lewat lb_staff_update(is_active=false)."""
    return await _request("POST", "/api/staff", {"action": "delete", "id": staff_id})


# ── Tagihan & Pembayaran ───────────────────────────────

@tool("read")
async def lb_list_invoices(period: Period | None = None, status: InvoiceStatus | None = None, search: str = "") -> str:
    """Daftar tagihan. Filter opsional: period (YYYY-MM), status, search."""
    return await _request("GET", "/api/invoices", params={"period": period, "status": status, "search": search})


@tool("admin")
async def lb_invoice_mark_paid(invoice_id: str, method: PayMethod = "tunai", notes: str = "Pembayaran diterima") -> str:
    """KONFIRMASI tagihan LUNAS. Otomatis mereaktivasi pelanggan yang diisolir."""
    return await _request("PUT", "/api/invoices", {"id": invoice_id, "status": "lunas", "method": method, "notes": notes})


@tool("admin")
async def lb_invoice_generate(
    period: Period, due_date: Date, enable_prorata: bool = False, enable_tax: bool | None = None,
) -> str:
    """GENERATE tagihan bulanan semua pelanggan aktif untuk period (YYYY-MM) dengan jatuh tempo due_date.
    enable_tax kosong = ikut pengaturan PPN tenant."""
    body = {"action": "generate", "period": period, "dueDate": due_date, "enableProrata": enable_prorata}
    _put(body, enableTax=enable_tax)
    return await _request("POST", "/api/invoices", body)


@tool("read")
async def lb_payment_verification_list() -> str:
    """Daftar bukti bayar transfer yang menunggu verifikasi (billTotal = total tagihan yang harus tertutup)."""
    return await _request("GET", "/api/finance/verifikasi")


@tool("admin")
async def lb_payment_verification_approve(verification_id: str, notes: str = "") -> str:
    """SETUJUI bukti bayar transfer → semua tagihan pada bukti itu lunas (nilai penuh; bandingkan dulu nominal transfer
    dengan billTotal di lb_payment_verification_list). Bukti tanpa tagihan melunasi tagihan tertua."""
    return await _request("POST", "/api/finance/verifikasi", {"action": "approve", "verificationId": verification_id, "notes": notes})


@tool("write")
async def lb_payment_verification_reject(verification_id: str, notes: str = "Bukti bayar ditolak") -> str:
    """TOLAK bukti bayar transfer."""
    return await _request("POST", "/api/finance/verifikasi", {"action": "reject", "verificationId": verification_id, "notes": notes})


# ── Paket & Template ───────────────────────────────────

@tool("read")
async def lb_list_packages() -> str:
    """Daftar paket layanan (kecepatan, harga, profil PPPoE/hotspot)."""
    return await _request("GET", "/api/packages")


@tool("write")
async def lb_package_create(
    name: str, price: Annotated[int, Field(ge=0)], speed: str = "", profile_name: str = "",
    pkg_type: PackageType = "pppoe", valid_days: Annotated[int, Field(ge=1)] = 30,
    shared_users: Annotated[int, Field(ge=1)] = 1, mac_lock: bool = False,
    fup_limit: Annotated[int, Field(ge=0)] | None = None, fup_rate_limit: str = "", description: str = "",
) -> str:
    """TAMBAH paket layanan. speed contoh 10M/10M; fup_limit kosong = tanpa FUP;
    fup_rate_limit = kecepatan setelah FUP, contoh 2M/2M atau 2 Mbps."""
    body = {"name": name, "price": price, "speed": speed, "profileName": profile_name, "type": pkg_type,
            "validDays": valid_days, "sharedUsers": shared_users, "macLock": mac_lock,
            "description": description or None}
    _put(body, fupLimit=fup_limit, fupRateLimit=fup_rate_limit or None)
    return await _request("POST", "/api/packages", body)


@tool("write")
async def lb_package_update(
    package_id: str, name: str = "", price: Annotated[int, Field(ge=0)] | None = None, speed: str = "",
    profile_name: str = "", pkg_type: PackageType | None = None,
    valid_days: Annotated[int, Field(ge=1)] | None = None, shared_users: Annotated[int, Field(ge=1)] | None = None,
    mac_lock: bool | None = None, fup_limit: Annotated[int, Field(ge=0)] | None = None, clear_fup: bool = False,
    fup_rate_limit: str | None = None, is_active: bool | None = None, description: str | None = None,
) -> str:
    """EDIT paket. Isi hanya yang diubah. FUP lama dipertahankan kecuali fup_limit diisi atau clear_fup=true
    (backend menghapus FUP bila fupLimit tidak dikirim). fup_rate_limit = kecepatan setelah FUP ("" = kosongkan).
    PERHATIAN: mengubah profile_name (atau speed pada router RADIUS) memutus sesi semua pelanggan aktif paket ini secara
    bertahap agar berlaku; jumlahnya ada di customersToSync. Beri tahu pengguna sebelum mengubahnya."""
    body: dict = {"id": package_id}
    if name: body["name"] = name
    if speed: body["speed"] = speed
    if profile_name: body["profileName"] = profile_name
    _put(body, price=price, type=pkg_type, validDays=valid_days, sharedUsers=shared_users, macLock=mac_lock,
         fupRateLimit=fup_rate_limit, isActive=is_active, description=description)
    if clear_fup:
        body["fupLimit"] = None
    elif fup_limit is not None:
        body["fupLimit"] = fup_limit
    else:
        body["fupLimit"] = (await _find("/api/packages", None, package_id)).get("fupLimit")
    return await _request("PUT", "/api/packages", body)


@tool("admin")
async def lb_package_delete(package_id: str) -> str:
    """HAPUS paket layanan. Tidak bisa dibatalkan! Ditolak (HTTP 409) bila masih dipakai; pakai is_active=false."""
    return await _request("DELETE", "/api/packages", {"id": package_id})


@tool("read")
async def lb_list_templates() -> str:
    """Daftar template pesan WhatsApp."""
    return await _request("GET", "/api/templates")


@tool("write")
async def lb_template_create(title: str, content: str, template_type: TemplateType) -> str:
    """TAMBAH template pesan WhatsApp. Variabel: {nama} {id} {tagihan} {jatuh_tempo} {periode} {paket} {speed}
    {link_bayar} {link_portal} {isp_name} {isp_phone} {admin_phone}."""
    return await _request("POST", "/api/templates", {"title": title, "content": content, "type": template_type})


@tool("write")
async def lb_template_update(template_id: str, title: str = "", content: str = "", template_type: TemplateType | None = None) -> str:
    """EDIT template pesan. Isi hanya yang diubah; sisanya diambil dari data saat ini."""
    cur = await _find("/api/templates", None, template_id)
    return await _request("PUT", "/api/templates", {
        "id": template_id, "title": title or cur.get("title"), "content": content or cur.get("content"),
        "type": template_type or cur.get("type")})


@tool("admin")
async def lb_template_delete(template_id: str) -> str:
    """HAPUS template pesan."""
    return await _request("DELETE", "/api/templates", {"id": template_id})


# ── Router MikroTik ────────────────────────────────────

_ROUTER_FIELDS = ("name", "host", "port", "username", "version", "bridgeUrl", "publicHost", "publicPort",
                  "vpnHost", "vpnPort", "tunnelUrl", "connectionMode", "location", "notes", "authMode",
                  "nasIpAddress", "coaPort")


@tool("read")
async def lb_list_routers() -> str:
    """Daftar router MikroTik + status online (kredensial hanya tampil dengan izin VIEW_DEVICE_CREDENTIALS)."""
    return await _request("GET", "/api/routers")


@tool("admin")
async def lb_router_create(
    name: str, host: str, username: str, password: str,
    port: int = 443, version: RouterVersion = "v7", connection_mode: ConnMode = "auto",
    auth_mode: AuthMode = "local", location: str = "", bridge_url: str = "",
    public_host: str = "", public_port: int | None = None, vpn_host: str = "", vpn_port: int | None = None,
    tunnel_url: str = "", radius_secret: str = "", nas_ip_address: str = "", notes: str = "",
) -> str:
    """TAMBAH router MikroTik. auth_mode=radius butuh radius_secret & nas_ip_address
    (NAS-IP harus unik di antara semua router RADIUS)."""
    body = {"name": name, "host": host, "username": username, "password": password, "port": port,
            "version": version, "connectionMode": connection_mode, "authMode": auth_mode,
            "location": location or None, "bridgeUrl": bridge_url or None, "publicHost": public_host or None,
            "vpnHost": vpn_host or None, "tunnelUrl": tunnel_url or None, "radiusSecret": radius_secret or None,
            "nasIpAddress": nas_ip_address or None, "notes": notes or None}
    _put(body, publicPort=public_port, vpnPort=vpn_port)
    return await _request("POST", "/api/routers", body)


@tool("admin")
async def lb_router_update(
    router_id: str, name: str = "", host: str = "", port: int | None = None, username: str = "",
    password: str = "", version: RouterVersion | None = None, connection_mode: ConnMode | None = None,
    auth_mode: AuthMode | None = None, location: str | None = None, bridge_url: str | None = None,
    public_host: str | None = None, public_port: int | None = None, vpn_host: str | None = None,
    vpn_port: int | None = None, tunnel_url: str | None = None, radius_secret: str = "",
    nas_ip_address: str | None = None, notes: str | None = None,
) -> str:
    """EDIT router. Isi hanya yang diubah: konfigurasi lain disalin dari data saat ini, karena backend
    mengosongkan VPN/tunnel/RADIUS dan mereset connectionMode bila tidak dikirim."""
    cur = await _find("/api/routers", None, router_id)
    body = {"id": router_id, **_carry(cur, *_ROUTER_FIELDS)}
    if name: body["name"] = name
    if host: body["host"] = host
    if username: body["username"] = username
    if password: body["password"] = password
    _put(body, port=port, version=version, connectionMode=connection_mode, authMode=auth_mode, location=location,
         bridgeUrl=bridge_url, publicHost=public_host, publicPort=public_port, vpnHost=vpn_host, vpnPort=vpn_port,
         tunnelUrl=tunnel_url, nasIpAddress=nas_ip_address, notes=notes)
    if radius_secret:
        body["radiusSecret"] = radius_secret
    elif cur.get("radiusSecret"):
        body["radiusSecret"] = cur["radiusSecret"]
    # Tidak terbaca (tanpa VIEW_DEVICE_CREDENTIALS): backend >= 5.17.9 mempertahankan secret yang tersimpan.
    return await _request("PUT", "/api/routers", body)


@tool("admin")
async def lb_router_delete(router_id: str) -> str:
    """HAPUS router MikroTik. Tidak bisa dibatalkan! Ditolak (HTTP 409) bila masih dipakai pelanggan/voucher."""
    return await _request("DELETE", "/api/routers", {"id": router_id})


@tool("read")
async def lb_router_test(router_id: str) -> str:
    """Tes koneksi router tersimpan (memperbarui status online-nya)."""
    return await _request("GET", "/api/routers/test", params={"id": router_id})


@tool("read")
async def lb_router_ping_all() -> str:
    """Periksa SEMUA router sekarang (online/offline; memperbarui status online-nya)."""
    return await _request("POST", "/api/routers/ping")


@tool("read")
async def lb_router_sync(router_id: str) -> str:
    """BANDINGKAN PPPoE secret di MikroTik dengan pelanggan di LightBill (tidak mengubah data).
    Tindak lanjuti dengan lb_router_sync_action / lb_router_delete_pppoe_secret."""
    return await _request("GET", f"/api/routers/{_q(router_id)}/sync")


@tool("write")
async def lb_router_sync_action(
    router_id: str, action: SyncAction, customer_id: str = "", username: str = "", password: str = "",
    name: str = "", package_id: str = "",
) -> str:
    """Tindak lanjut hasil sinkronisasi. push: buat secret pelanggan (customer_id) yang belum ada di MikroTik;
    fix: perbaiki secret yang sudah ada.
    import: buat pelanggan dari secret MikroTik (username, password, name, package_id)."""
    if action in ("push", "fix"):
        if not customer_id:
            raise ToolError("customer_id wajib untuk push/fix")
        payload = {"customerId": customer_id}
    else:
        if not (username and name and package_id):
            raise ToolError("username, name, dan package_id wajib untuk import")
        payload = {"username": username, "password": password, "name": name, "packageId": package_id}
    return await _request("POST", f"/api/routers/{_q(router_id)}/sync/actions", {"action": action, "payload": payload})


@tool("admin")
async def lb_router_delete_pppoe_secret(router_id: str, username: str) -> str:
    """HAPUS PPPoE secret dari MikroTik (secret yatim tanpa pelanggan)."""
    return await _request("POST", f"/api/routers/{_q(router_id)}/sync/actions",
                          {"action": "delete_mk", "payload": {"username": username}})


@tool("read")
async def lb_router_traffic(router_id: str) -> str:
    """Traffic real-time interface router."""
    return await _request("GET", f"/api/routers/{_q(router_id)}/traffic")


@tool("read")
async def lb_router_pppoe_traffic(router_id: str) -> str:
    """Traffic per sesi PPPoE di router."""
    return await _request("GET", f"/api/routers/{_q(router_id)}/pppoe-traffic")


@tool("read")
async def lb_router_resource(router_id: str) -> str:
    """Resource router (CPU, RAM, disk, uptime)."""
    return await _request("GET", f"/api/routers/{_q(router_id)}/resource")


@tool("read")
async def lb_router_syslog(router_id: str, limit: Annotated[int, Field(ge=1, le=1000)] = 100) -> str:
    """Log sistem router (limit baris terbaru)."""
    return await _request("GET", f"/api/routers/{_q(router_id)}/syslog", params={"limit": limit})


@tool("read")
async def lb_router_ip_pools(router_id: str) -> str:
    """Daftar IP pool router."""
    return await _request("GET", f"/api/routers/{_q(router_id)}/ip-pools")


@tool("read")
async def lb_router_ping_stats(router_id: str) -> str:
    """Statistik ping router."""
    return await _request("GET", f"/api/routers/{_q(router_id)}/ping-stats")


@tool("read")
async def lb_router_top_consumers(router_id: str) -> str:
    """Top konsumen bandwidth router."""
    return await _request("GET", f"/api/routers/{_q(router_id)}/top-consumers")


@tool("read")
async def lb_router_active_sessions(router_id: str) -> str:
    """Sesi PPPoE aktif di router."""
    return await _request("GET", f"/api/routers/{_q(router_id)}/active")


# ── OLT & ONT ──────────────────────────────────────────

_OLT_FIELDS = ("name", "vendor", "model", "host", "port", "protocol", "connectMode", "vpnType", "vpnNotes",
               "agentUrl", "isActive")


@tool("read")
async def lb_list_olts() -> str:
    """Daftar perangkat OLT (id untuk tool OLT lain)."""
    return await _request("GET", "/api/olt")


@tool("read")
async def lb_olt_health() -> str:
    """Status kesehatan semua perangkat OLT."""
    return await _request("GET", "/api/olt/health")


@tool("admin")
async def lb_olt_create(
    name: str, vendor: OltVendor, host: str, username: str, password: str,
    model: str = "", port: int = 23, protocol: OltProtocol = "telnet", connect_mode: OltConnectMode = "direct",
    enable_pass: str = "", agent_url: str = "", is_active: bool = True,
) -> str:
    """TAMBAH perangkat OLT."""
    body = {"name": name, "vendor": vendor, "host": host, "username": username, "password": password,
            "model": model or None, "port": port, "protocol": protocol, "connectMode": connect_mode,
            "enablePass": enable_pass or None, "agentUrl": agent_url or None, "isActive": is_active}
    return await _request("POST", "/api/olt", body)


@tool("admin")
async def lb_olt_update(
    olt_id: str, name: str = "", vendor: OltVendor | None = None, model: str | None = None, host: str = "",
    port: int | None = None, protocol: OltProtocol | None = None, connect_mode: OltConnectMode | None = None,
    agent_url: str | None = None, username: str = "", password: str = "", is_active: bool | None = None,
) -> str:
    """EDIT OLT. Isi hanya yang diubah: nilai lain disalin dari data saat ini, karena backend mereset
    model/port/protocol/connectMode/VPN bila tidak dikirim."""
    cur = await _call("GET", f"/api/olt/{_q(olt_id)}")
    body = _carry(cur if isinstance(cur, dict) else {}, *_OLT_FIELDS)
    if name: body["name"] = name
    if host: body["host"] = host
    if username: body["username"] = username
    if password: body["password"] = password
    _put(body, vendor=vendor, model=model, port=port, protocol=protocol, connectMode=connect_mode,
         agentUrl=agent_url, isActive=is_active)
    return await _request("PUT", f"/api/olt/{_q(olt_id)}", body)


@tool("admin")
async def lb_olt_delete(olt_id: str) -> str:
    """HAPUS perangkat OLT. Tidak bisa dibatalkan!"""
    return await _request("DELETE", f"/api/olt/{_q(olt_id)}")


@tool("read")
async def lb_olt_test(olt_id: str) -> str:
    """Tes koneksi OLT + info sistem."""
    return await _request("POST", f"/api/olt/{_q(olt_id)}/test")


@tool("read")
async def lb_olt_discovery(olt_id: str) -> str:
    """Pindai ONT yang belum terkonfigurasi di OLT (tidak mengubah data)."""
    return await _request("GET", f"/api/olt/{_q(olt_id)}/discovery")


@tool("read")
async def lb_olt_ont_list(olt_id: str) -> str:
    """Daftar ONT/ONU pada satu OLT."""
    return await _request("GET", f"/api/olt/{_q(olt_id)}/ont")


@tool("write")
async def lb_olt_ont_create(
    olt_id: str, sn: Annotated[str, Field(pattern=r"^[A-Za-z0-9-]{8,20}$")],
    pon_port: Annotated[str, Field(pattern=r"^\d{1,2}(/\d{1,2})?/\d{1,3}$", description="mis. 1/1/1")],
    onu_id: Annotated[int, Field(ge=0, le=255)], onu_type: str, vlan: Vlan,
    line_profile: str = "", srv_profile: str = "", customer_id: str = "",
) -> str:
    """REGISTRASI ONT/ONU ke OLT (sn, pon_port, onu_id, onu_type, vlan wajib)."""
    body: dict = {"sn": sn, "ponPort": pon_port, "onuId": onu_id, "onuType": onu_type, "vlan": vlan}
    if line_profile: body["lineProfile"] = line_profile
    if srv_profile: body["srvProfile"] = srv_profile
    if customer_id: body["customerId"] = customer_id
    return await _request("POST", f"/api/olt/{_q(olt_id)}/ont", body)


@tool("admin")
async def lb_olt_ont_delete(olt_id: str, ont_id: str, record_only: bool = False) -> str:
    """HAPUS ONT dari OLT (layanan pelanggan terputus). record_only=true hanya menghapus catatan di LightBill tanpa
    menyentuh OLT; pakai bila OLT sudah tidak ada dan respons memuat canRemoveRecord."""
    return await _request("DELETE", f"/api/olt/{_q(olt_id)}/ont/{_q(ont_id)}",
                          params={"recordOnly": "1" if record_only else None})


@tool("admin")
async def lb_olt_ont_reboot(olt_id: str, ont_id: str) -> str:
    """REBOOT ONT/ONU pelanggan jarak jauh (layanan terputus sementara)."""
    return await _request("POST", f"/api/olt/{_q(olt_id)}/ont/{_q(ont_id)}/reboot")


@tool("read")
async def lb_olt_ont_history(olt_id: str, ont_id: str) -> str:
    """Riwayat status/redaman ONT."""
    return await _request("GET", f"/api/olt/{_q(olt_id)}/ont/{_q(ont_id)}/history")


@tool("read")
async def lb_olt_ztp_list(olt_id: str) -> str:
    """Daftar profil ZTP (zero-touch provisioning) OLT."""
    return await _request("GET", f"/api/olt/{_q(olt_id)}/ztp")


@tool("write")
async def lb_olt_ztp_create(
    olt_id: str, pon_port: Annotated[str, Field(pattern=r"^(ALL|\d{1,2}(/\d{1,2})?/\d{1,3})$")],
    router_id: str, package_id: str, vlan_id: Vlan,
    line_profile: str = "", srv_profile: str = "", omci_mode: OmciMode | None = None,
    enable_hotspot: bool = False, hotspot_vlan_id: Vlan | None = None, hotspot_ssid: str = "",
    is_enabled: bool = True,
) -> str:
    """TAMBAH/UBAH profil ZTP untuk satu PON port (pon_port 'ALL' = semua port)."""
    body: dict = {"ponPort": pon_port, "routerId": router_id, "packageId": package_id, "vlanId": vlan_id,
                  "enableHotspot": enable_hotspot, "isEnabled": is_enabled}
    if line_profile: body["lineProfile"] = line_profile
    if srv_profile: body["srvProfile"] = srv_profile
    if hotspot_ssid: body["hotspotSsid"] = hotspot_ssid
    _put(body, omciMode=omci_mode, hotspotVlanId=hotspot_vlan_id)
    return await _request("POST", f"/api/olt/{_q(olt_id)}/ztp", body)


# ── WhatsApp ───────────────────────────────────────────

@tool("read")
async def lb_whatsapp_status() -> str:
    """Status engine WhatsApp: connected/disconnected, nomor bot, log."""
    return await _request("GET", "/api/whatsapp")


@tool("write")
async def lb_whatsapp_start() -> str:
    """Mulai engine WhatsApp lokal (tanpa scan ulang bila login masih tersimpan)."""
    return await _request("POST", "/api/whatsapp", {"action": "start_local"})


@tool("write")
async def lb_whatsapp_disconnect() -> str:
    """Putuskan koneksi WhatsApp sementara; login tetap tersimpan (sambung lagi dengan lb_whatsapp_start)."""
    return await _request("POST", "/api/whatsapp", {"action": "disconnect_local"})


@tool("admin")
async def lb_whatsapp_stop() -> str:
    """LOGOUT WhatsApp: engine berhenti dan sesi login DIHAPUS, sehingga harus scan QR lagi.
    Untuk jeda sementara gunakan lb_whatsapp_disconnect."""
    return await _request("POST", "/api/whatsapp", {"action": "stop_local"})


@tool("write")
async def lb_whatsapp_send(phone: Annotated[str, Field(pattern=r"^\+?[1-9]\d{8,14}$")], message: str) -> str:
    """Kirim pesan WhatsApp kustom ke satu nomor, format internasional: 62812xxx, atau +kodenegara untuk nomor luar negeri."""
    return await _request("POST", "/api/whatsapp", {"action": "send_custom", "phone": phone, "message": message})


@tool("admin")
async def lb_whatsapp_ai_settings_set(
    enabled: bool | None = None, provider: AiProvider | None = None,
    model: Annotated[str, Field(max_length=100)] | None = None,
    persona_name: Annotated[str, Field(max_length=40)] | None = None,
    info: Annotated[str, Field(max_length=2000)] | None = None,
    hourly_limit: Annotated[int, Field(ge=1, le=200)] | None = None,
    daily_limit: Annotated[int, Field(ge=10, le=100000)] | None = None,
) -> str:
    """ATUR agen AI WhatsApp yang membalas pelanggan. info = info umum ISP yang boleh dijawab agen;
    hourly_limit per pelanggan, daily_limit per ISP. Nilai saat ini ada di lb_whatsapp_status (ai).
    API key penyedia AI diisi di dashboard LightBill, tidak lewat tool ini."""
    ai = _put({}, enabled=enabled, provider=provider, model=model, personaName=persona_name, info=info,
              hourlyLimit=hourly_limit, dailyLimit=daily_limit)
    if not ai:
        raise ToolError("tidak ada yang diubah")
    return await _request("POST", "/api/whatsapp", {"action": "save_ai_settings", "ai": ai})


@tool("admin")
async def lb_whatsapp_staff_hold_set(minutes: Annotated[int, Field(ge=0, le=1440)]) -> str:
    """ATUR berapa menit bot WhatsApp diam setelah balasan staf terakhir di sebuah chat; 0 = diam sampai chat ditutup.
    Nilai saat ini: settings.staffHoldMinutes di lb_whatsapp_status."""
    return await _request("POST", "/api/whatsapp", {"action": "save_settings", "settings": {"staffHoldMinutes": minutes}})


# ── Keuangan ───────────────────────────────────────────

@tool("read")
async def lb_finance_overview() -> str:
    """Ringkasan pembukuan kas (pemasukan vs pengeluaran)."""
    return await _request("GET", "/api/finance")


@tool("read")
async def lb_finance_daily(date: Date | None = None) -> str:
    """Laporan keuangan harian. date kosong = hari ini."""
    return await _request("GET", "/api/finance/report/daily", params={"date": date})


@tool("read")
async def lb_finance_monthly(month: Period | None = None) -> str:
    """Laporan keuangan bulanan. month kosong = bulan berjalan."""
    return await _request("GET", "/api/finance/report/monthly", params={"month": month})


@tool("read")
async def lb_finance_yearly(year: Year | None = None) -> str:
    """Laporan keuangan tahunan. year kosong = tahun berjalan."""
    return await _request("GET", "/api/finance/report/yearly", params={"year": year})


@tool("read")
async def lb_expense_list(category: str = "") -> str:
    """Daftar pengeluaran operasional. Filter opsional category."""
    return await _request("GET", "/api/expenses", params={"category": category})


@tool("write")
async def lb_expense_create(category: str, amount: Annotated[int, Field(gt=0)], description: str = "",
                            expense_date: Date | None = None) -> str:
    """CATAT pengeluaran. expense_date kosong = hari ini."""
    body: dict = {"action": "create", "category": category, "amount": amount}
    if description: body["description"] = description
    _put(body, date=expense_date)
    return await _request("POST", "/api/expenses", body)


@tool("write")
async def lb_expense_update(
    expense_id: str, category: str = "", amount: Annotated[int, Field(gt=0)] | None = None,
    description: str | None = None, expense_date: Date | None = None,
) -> str:
    """EDIT pengeluaran. Isi hanya yang diubah; sisanya disalin dari data saat ini,
    karena backend mewajibkan kategori & nominal dan mengosongkan deskripsi bila tidak dikirim."""
    cur = await _find("/api/expenses", "expenses", expense_id)
    body = {"action": "update", "id": expense_id, "category": category or cur.get("category"),
            "amount": amount if amount is not None else cur.get("amount"),
            "description": description if description is not None else cur.get("description"),
            "date": expense_date or cur.get("date")}
    return await _request("POST", "/api/expenses", body)


@tool("admin")
async def lb_expense_delete(expense_id: str) -> str:
    """HAPUS pengeluaran."""
    return await _request("POST", "/api/expenses", {"action": "delete", "id": expense_id})


# ── Absensi ────────────────────────────────────────────

@tool("read")
async def lb_attendance_list(staff_id: str = "", date: Date | None = None) -> str:
    """Absensi SATU HARI (bukan seluruh riwayat); date kosong = hari ini menurut zona waktu ISP.
    staff_id hanya berlaku dengan izin VIEW_ALL_ATTENDANCE."""
    return await _request("GET", "/api/attendance", params={"staffId": staff_id, "date": date})


@tool("write")
async def lb_attendance_check_in(att_type: AttendanceType = "in", lat: float | None = None,
                                 lng: float | None = None, address: str = "") -> str:
    """Catat absensi atas nama akun AI (in = masuk, out = pulang)."""
    body: dict = {"type": att_type}
    _put(body, lat=lat, lng=lng)
    if address: body["address"] = address
    return await _request("POST", "/api/attendance", body)


# ── Hotspot & Voucher ──────────────────────────────────

@tool("read")
async def lb_hotspot_list() -> str:
    """Daftar batch voucher hotspot."""
    return await _request("GET", "/api/hotspot")


@tool("read")
async def lb_hotspot_batch_detail(batch_id: str) -> str:
    """Detail satu batch voucher."""
    return await _request("GET", f"/api/hotspot/{_q(batch_id)}")


@tool("write")
async def lb_hotspot_create_batch(
    router_id: str, name: str, profile_name: str, qty: Annotated[int, Field(ge=1, le=1000)],
    package_id: str = "", price: Annotated[int, Field(ge=0)] = 0, user_mode: VoucherMode = "vc",
    user_length: Annotated[int, Field(ge=4, le=16)] = 6, char_type: VoucherChars = "mix",
    prefix: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{0,10}$")] = "",
    time_limit: str = "", data_limit: str = "", comment: str = "", mitra_id: str = "",
) -> str:
    """BUAT batch voucher hotspot. user_mode vc = user sama dengan password. time_limit contoh 3h;
    data_limit contoh 500MB/2GB. mitra_id = voucher dibeli mitra (memotong saldonya;
    ditolak bila saldo kurang). Periksa message: voucher yang gagal dibuat di router disebutkan di sana."""
    body: dict = {"routerId": router_id, "name": name, "profileName": profile_name, "qty": qty, "price": price,
                  "userMode": user_mode, "userLength": user_length, "charType": char_type, "prefix": prefix,
                  "timeLimit": time_limit, "dataLimit": data_limit, "comment": comment}
    if package_id: body["packageId"] = package_id
    if mitra_id: body["mitraId"] = mitra_id
    return await _request("POST", "/api/hotspot", body)


# ── Mitra / Reseller ───────────────────────────────────

@tool("read")
async def lb_mitra_list() -> str:
    """Daftar mitra/reseller voucher + depositRequests (konfirmasi transfer mitra yang menunggu jawaban)."""
    return await _request("GET", "/api/mitra")


@tool("admin")
async def lb_mitra_create(
    name: str, phone: str = "", address: str = "", commission_rate: Commission = 0.10, area: str = "",
    username: str = "", password: Password8 | None = None,
) -> str:
    """TAMBAH mitra beserta akun login reseller. Bila password kosong, backend membuat password acak
    (disamarkan di respons MCP); isi password sendiri bila perlu diketahui."""
    body: dict = {"action": "create", "name": name, "commissionRate": commission_rate}
    if phone: body["phone"] = phone
    if address: body["address"] = address
    if area: body["area"] = area
    if username: body["username"] = username
    _put(body, password=password)
    return await _request("POST", "/api/mitra", body)


@tool("admin")
async def lb_mitra_deposit(mitra_id: str, amount: Annotated[int, Field(gt=0)], description: str = "") -> str:
    """DEPOSIT saldo mitra (menambah saldo untuk beli voucher)."""
    body: dict = {"action": "deposit", "id": mitra_id, "amount": amount}
    if description: body["description"] = description
    return await _request("POST", "/api/mitra", body)


@tool("admin")
async def lb_mitra_deposit_approve(request_id: str) -> str:
    """SETUJUI konfirmasi deposit mitra → saldo bertambah sebesar nominal yang dilaporkan. Pastikan transfer benar masuk.
    request_id dari depositRequests di lb_mitra_list."""
    return await _request("POST", "/api/mitra", {"action": "approve_deposit", "id": request_id})


@tool("write")
async def lb_mitra_deposit_reject(request_id: str) -> str:
    """TOLAK konfirmasi deposit mitra (saldo tidak berubah). request_id dari depositRequests di lb_mitra_list."""
    return await _request("POST", "/api/mitra", {"action": "reject_deposit", "id": request_id})


@tool("write")
async def lb_mitra_edit(
    mitra_id: str, name: str = "", phone: str | None = None, address: str | None = None,
    commission_rate: Commission | None = None, area: str | None = None,
) -> str:
    """EDIT mitra. Isi hanya yang diubah; komisi lama dipertahankan (backend meresetnya ke 10% bila tidak dikirim)."""
    cur = await _find("/api/mitra", "mitras", mitra_id)
    body = {"action": "edit", "id": mitra_id, **_carry(cur, "name", "phone", "address", "commissionRate", "area")}
    if name: body["name"] = name
    _put(body, phone=phone, address=address, commissionRate=commission_rate, area=area)
    return await _request("POST", "/api/mitra", body)


# ── Jaringan ODC/ODP ───────────────────────────────────

_NODE_FIELDS = ("name", "location", "lat", "lng", "capacity", "notes")


@tool("read")
async def lb_odc_list() -> str:
    """Daftar ODC (Optical Distribution Cabinet)."""
    return await _request("GET", "/api/network/odc")


@tool("write")
async def lb_odc_create(name: str, location: str = "", lat: float | None = None, lng: float | None = None,
                        capacity: Annotated[int, Field(ge=1)] = 48, notes: str = "") -> str:
    """TAMBAH ODC."""
    body: dict = {"action": "create", "name": name, "capacity": capacity}
    if location: body["location"] = location
    if notes: body["notes"] = notes
    _put(body, lat=lat, lng=lng)
    return await _request("POST", "/api/network/odc", body)


@tool("write")
async def lb_odc_update(odc_id: str, name: str = "", location: str | None = None, lat: float | None = None,
                        lng: float | None = None, capacity: Annotated[int, Field(ge=1)] | None = None,
                        notes: str | None = None) -> str:
    """EDIT ODC. Isi hanya yang diubah; sisanya disalin dari data saat ini (backend full-replace)."""
    cur = await _find("/api/network/odc", "odcs", odc_id)
    body = {"action": "update", "id": odc_id, **_carry(cur, *_NODE_FIELDS)}
    if name: body["name"] = name
    _put(body, location=location, lat=lat, lng=lng, capacity=capacity, notes=notes)
    return await _request("POST", "/api/network/odc", body)


@tool("admin")
async def lb_odc_delete(odc_id: str) -> str:
    """HAPUS ODC."""
    return await _request("POST", "/api/network/odc", {"action": "delete", "id": odc_id})


@tool("read")
async def lb_odp_list() -> str:
    """Daftar ODP (Optical Distribution Point)."""
    return await _request("GET", "/api/network/odp")


@tool("write")
async def lb_odp_create(name: str, odc_id: str = "", location: str = "", lat: float | None = None,
                        lng: float | None = None, capacity: Annotated[int, Field(ge=1)] = 8, notes: str = "") -> str:
    """TAMBAH ODP. odc_id = ODC induk."""
    body: dict = {"action": "create", "name": name, "capacity": capacity}
    if odc_id: body["odcId"] = odc_id
    if location: body["location"] = location
    if notes: body["notes"] = notes
    _put(body, lat=lat, lng=lng)
    return await _request("POST", "/api/network/odp", body)


@tool("write")
async def lb_odp_update(odp_id: str, name: str = "", odc_id: str | None = None, location: str | None = None,
                        lat: float | None = None, lng: float | None = None,
                        capacity: Annotated[int, Field(ge=1)] | None = None, notes: str | None = None) -> str:
    """EDIT ODP. Isi hanya yang diubah; sisanya disalin dari data saat ini (backend full-replace)."""
    cur = await _find("/api/network/odp", "odps", odp_id)
    body = {"action": "update", "id": odp_id, **_carry(cur, "odcId", *_NODE_FIELDS)}
    if name: body["name"] = name
    _put(body, odcId=odc_id, location=location, lat=lat, lng=lng, capacity=capacity, notes=notes)
    return await _request("POST", "/api/network/odp", body)


@tool("admin")
async def lb_odp_delete(odp_id: str) -> str:
    """HAPUS ODP."""
    return await _request("POST", "/api/network/odp", {"action": "delete", "id": odp_id})


@tool("read")
async def lb_network_topology() -> str:
    """Topologi jaringan (ODC–ODP–pelanggan)."""
    return await _request("GET", "/api/network/topology")


# ── Gangguan jaringan ──────────────────────────────────

@tool("read")
async def lb_incident_list() -> str:
    """Gangguan jaringan: aktif (dengan jumlah pelanggan terdampak), 20 terakhir selesai, saran, dan target
    (router/ODC/ODP) yang bisa dipilih."""
    return await _request("GET", "/api/network/incidents")


@tool("write")
async def lb_incident_create(scope: IncidentScope, target_id: str,
                             title: Annotated[str, Field(min_length=1, max_length=120)],
                             description: Annotated[str, Field(max_length=500)] = "",
                             estimated_end: DateTimeStr | None = None) -> str:
    """CATAT gangguan untuk satu router/ODC/ODP (target_id dari targets di lb_incident_list). Agen WhatsApp akan
    menjawab pelanggan terdampak dengan judul ini, tetapi tidak ada pesan yang dikirim otomatis."""
    return await _request("POST", "/api/network/incidents", _put(
        {"action": "create", "scope": scope, "targetId": target_id, "title": title},
        description=description or None, estimatedEnd=estimated_end))


@tool("write")
async def lb_incident_update(incident_id: str, title: Annotated[str, Field(max_length=120)] = "",
                             description: Annotated[str, Field(max_length=500)] | None = None,
                             estimated_end: DateTimeStr | Literal[""] | None = None) -> str:
    """EDIT gangguan yang masih aktif. Isi hanya yang diubah; description/estimated_end = "" untuk mengosongkan."""
    body = _put({}, title=title or None, description=description, estimatedEnd=estimated_end)
    if not body:
        raise ToolError("tidak ada yang diubah")
    return await _request("POST", "/api/network/incidents", {"action": "update", "id": incident_id, **body})


@tool("write")
async def lb_incident_resolve(incident_id: str) -> str:
    """TANDAI gangguan selesai (tidak bisa diaktifkan lagi). Kabar pulih dikirim terpisah lewat lb_incident_notice_send."""
    return await _request("POST", "/api/network/incidents", {"action": "resolve", "id": incident_id})


@tool("read")
async def lb_incident_notice_preview(incident_id: str, kind: NoticeKind) -> str:
    """PRATINJAU kabar WhatsApp gangguan (tidak mengirim): jumlah penerima, contoh pesan, sisa kuota, status WhatsApp.
    kind: start = kabar gangguan, resolved = kabar pulih."""
    return await _request("POST", "/api/network/incidents", {"action": "notice_preview", "id": incident_id, "kind": kind})


@tool("admin")
async def lb_incident_notice_send(incident_id: str, kind: NoticeKind) -> str:
    """KIRIM kabar WhatsApp MASSAL ke semua pelanggan aktif yang terdampak; tidak bisa ditarik dan hanya sekali per jenis.
    WAJIB jalankan lb_incident_notice_preview dan minta konfirmasi pengguna atas jumlah penerima lebih dulu."""
    return await _request("POST", "/api/network/incidents", {"action": "notice_send", "id": incident_id, "kind": kind})


# ── Helpdesk & Live Chat ───────────────────────────────

@tool("read")
async def lb_ticket_list(status: TicketStatus | None = None, category: TicketCategory | None = None,
                         priority: Priority | None = None) -> str:
    """Daftar tiket helpdesk. Filter opsional status, category, priority."""
    return await _request("GET", "/api/tickets", params={"status": status, "category": category, "priority": priority})


@tool("write")
async def lb_ticket_create(customer_id: str, subject: str, message: str,
                           category: TicketCategory = "LAINNYA", priority: Priority = "NORMAL") -> str:
    """BUAT tiket helpdesk (message = pesan pertama, wajib)."""
    return await _request("POST", "/api/tickets", {"customerId": customer_id, "subject": subject, "message": message,
                                                    "category": category, "priority": priority})


@tool("write")
async def lb_ticket_action(ticket_id: str, action: TicketAction, staff_id: str = "", note: str = "") -> str:
    """TINDAKAN tiket: CLAIM/ASSIGN/RESOLVE/PENDING/CLOSE. ASSIGN butuh staff_id. CLAIM ditolak (HTTP 409) bila tiket
    sudah ditutup atau ditangani teknisi lain (pakai ASSIGN). note terbaca pelanggan."""
    if action == "ASSIGN" and not staff_id:
        raise ToolError("staff_id wajib untuk ASSIGN")
    body: dict = {"action": action}
    if staff_id: body["staffId"] = staff_id
    if note: body["note"] = note
    return await _request("POST", f"/api/tickets/{_q(ticket_id)}/action", body)


@tool("write")
async def lb_ticket_message(ticket_id: str, message: str) -> str:
    """Balas tiket. Balasan LANGSUNG dikirim ke pelanggan (WhatsApp/kanal lain) dan terbaca di portalnya; bukan catatan
    internal. notified pada respons = terkirim atau tidak."""
    return await _request("POST", f"/api/tickets/{_q(ticket_id)}/messages", {"message": message})


@tool("read")
async def lb_chat_list(status: str = "") -> str:
    """Daftar percakapan live chat. Filter opsional status."""
    return await _request("GET", "/api/chat", params={"status": status})


@tool("read")
async def lb_chat_unread() -> str:
    """Jumlah chat belum dibaca."""
    return await _request("GET", "/api/chat/unread")


@tool("write")
async def lb_chat_reply(conversation_id: str, message: str) -> str:
    """Balas chat pelanggan."""
    return await _request("POST", f"/api/chat/{_q(conversation_id)}", {"content": message, "contentType": "text"})


@tool("write")
async def lb_chat_resolve(conversation_id: str) -> str:
    """Tandai percakapan selesai."""
    return await _request("PUT", f"/api/chat/{_q(conversation_id)}", {"action": "resolve"})


# ── Job Lapangan & Log ─────────────────────────────────

@tool("read")
async def lb_job_list(staff_id: str = "", status: JobStatus | None = None) -> str:
    """Daftar tugas teknisi. Tanpa izin MANAGE_JOBS hanya tugas milik akun sendiri."""
    return await _request("GET", "/api/jobs", params={"staffId": staff_id, "status": status})


@tool("write")
async def lb_job_create(title: str, staff_id: str, job_type: JobType = "install", description: str = "",
                        address: str = "", lat: float | None = None, lng: float | None = None, notes: str = "") -> str:
    """BUAT tugas untuk teknisi (staff_id wajib)."""
    body: dict = {"action": "create", "title": title, "staffId": staff_id, "type": job_type}
    if description: body["description"] = description
    if address: body["address"] = address
    if notes: body["notes"] = notes
    _put(body, lat=lat, lng=lng)
    return await _request("POST", "/api/jobs", body)


@tool("write")
async def lb_job_update_status(job_id: str, status: JobStatus) -> str:
    """Ubah status tugas."""
    return await _request("POST", "/api/jobs", {"action": "update_status", "id": job_id, "status": status})


@tool("admin")
async def lb_job_delete(job_id: str) -> str:
    """HAPUS tugas."""
    return await _request("POST", "/api/jobs", {"action": "delete", "id": job_id})


@tool("read")
async def lb_activity_logs(search: str = "", action: str = "", staff_id: str = "", start_date: Date | None = None,
                           end_date: Date | None = None, page: Annotated[int, Field(ge=1)] = 1,
                           limit: Annotated[int, Field(ge=1, le=200)] = 50) -> str:
    """Log aktivitas sistem, berhalaman. action = salah satu nilai `actions` pada respons."""
    return await _request("GET", "/api/logs", params={
        "search": search, "action": action, "staffId": staff_id, "startDate": start_date, "endDate": end_date,
        "page": page, "limit": limit})


# ── Backup ─────────────────────────────────────────────

@tool("admin")
async def lb_backup_export(modules: list[BackupModule], start_date: Date | None = None,
                           end_date: Date | None = None) -> str:
    """EKSPOR data (berisi data pribadi pelanggan!). modules contoh ["customers","invoices"].
    Hash password staf tidak pernah diminta oleh tool ini."""
    if not modules:
        raise ToolError("modules minimal satu")
    return await _request("POST", "/api/backup/export", _put({"modules": modules}, startDate=start_date, endDate=end_date))


@tool("read")
async def lb_backup_logs() -> str:
    """Riwayat backup."""
    return await _request("GET", "/api/backup/logs")


# ── Analitik & HR ──────────────────────────────────────

@tool("read")
async def lb_analytics_churn() -> str:
    """Prediksi churn pelanggan."""
    return await _request("GET", "/api/analytics/churn")


@tool("read")
async def lb_analytics_forecasting() -> str:
    """Forecasting pendapatan."""
    return await _request("GET", "/api/analytics/forecasting")


@tool("read")
async def lb_analytics_settings() -> str:
    """Pengaturan analitik churn."""
    return await _request("GET", "/api/analytics/settings")


@tool("admin")
async def lb_analytics_settings_set(churn_algorithm_mode: ChurnMode | None = None, churn_ai_api_key: str = "") -> str:
    """SET pengaturan analitik churn (HEURISTIC/AI). API key yang dikirim tercatat di riwayat percakapan."""
    body: dict = {}
    _put(body, churnAlgorithmMode=churn_algorithm_mode)
    if churn_ai_api_key: body["churnAiApiKey"] = churn_ai_api_key
    if not body:
        raise ToolError("tidak ada yang diubah")
    return await _request("PUT", "/api/analytics/settings", body)


@tool("read")
async def lb_hr_incentives(period: Period, staff_id: str = "") -> str:
    """Rekap insentif karyawan (tiket, instalasi, kehadiran) untuk period (YYYY-MM)."""
    return await _request("GET", "/api/hr/incentives", params={"period": period, "staffId": staff_id})


@tool("read")
async def lb_payroll_profiles() -> str:
    """Profil gaji karyawan."""
    return await _request("GET", "/api/hr/payroll-profiles")


@tool("admin")
async def lb_payroll_profile_create(staff_id: str, base_salary: Salary, daily_allowance: Salary | None = None,
                                    ticket_incentive: Salary | None = None,
                                    install_incentive: Salary | None = None) -> str:
    """BUAT/PERBARUI profil gaji karyawan aktif. Tunjangan/insentif yang tidak diisi disalin dari profil saat ini
    (backend menjadikannya 0 bila tidak dikirim)."""
    staff = await _find("/api/hr/payroll-profiles", None, staff_id)
    body = {"staffId": staff_id,
            **_carry(staff.get("payrollProfile") or {}, "dailyAllowance", "ticketIncentive", "installIncentive"),
            "baseSalary": base_salary}
    return await _request("POST", "/api/hr/payroll-profiles", _put(
        body, dailyAllowance=daily_allowance, ticketIncentive=ticket_incentive, installIncentive=install_incentive))


@tool("admin")
async def lb_payroll_generate(period: Period) -> str:
    """GENERATE payroll untuk period (YYYY-MM). Draf dihitung ulang (potongan manual dipertahankan);
    yang sudah dibayar tidak berubah."""
    return await _request("POST", "/api/hr/payrolls/generate", {"period": period})


@tool("read")
async def lb_hr_settings() -> str:
    """Pengaturan HR (SLA tiket, mode absensi, potongan pajak)."""
    return await _request("GET", "/api/hr/settings")


# ── Inventaris ─────────────────────────────────────────

@tool("read")
async def lb_inventory_devices(category: str = "", q: str = "", status: DeviceStatus | None = None,
                               staff_id: str = "", customer_id: str = "") -> str:
    """Daftar perangkat inventaris. Filter opsional category, q (cari), status, staff_id, customer_id."""
    return await _request("GET", "/api/inventory/devices", params={
        "category": category, "q": q, "status": status, "staffId": staff_id, "customerId": customer_id})


@tool("write")
async def lb_inventory_device_create(category: str, brand: str, model: str, serial_numbers: list[str],
                                     supplier: str = "", purchase_date: Date | None = None,
                                     warranty_expiry: Date | None = None, notes: str = "") -> str:
    """DAFTARKAN perangkat (satu per serial number). category contoh ONT/ROUTER."""
    sns = [s.strip() for s in serial_numbers if s and s.strip()]
    if not sns:
        raise ToolError("serial_numbers minimal satu")
    body: dict = {"category": category, "brand": brand, "model": model, "items": [{"sn": s} for s in sns]}
    if supplier: body["supplier"] = supplier
    if notes: body["notes"] = notes
    _put(body, purchaseDate=purchase_date, warrantyExpiry=warranty_expiry)
    return await _request("POST", "/api/inventory/devices", body)


@tool("write")
async def lb_inventory_device_update(device_id: str, category: str | None = None, brand: str | None = None,
                                     model: str | None = None, sn: str | None = None, mac_address: str | None = None,
                                     status: DeviceStatus | None = None, supplier: str | None = None,
                                     notes: str | None = None) -> str:
    """EDIT perangkat (PUT parsial). Gunakan tool movement untuk pinjam/kembali/pasang."""
    return await _request("PUT", f"/api/inventory/devices/{_q(device_id)}", _put(
        {}, category=category, brand=brand, model=model, sn=sn, macAddress=mac_address, status=status,
        supplier=supplier, notes=notes))


@tool("admin")
async def lb_inventory_device_delete(device_id: str) -> str:
    """HAPUS perangkat inventaris."""
    return await _request("DELETE", f"/api/inventory/devices/{_q(device_id)}")


@tool("read")
async def lb_inventory_consumables(category: str = "", q: str = "") -> str:
    """Daftar bahan habis pakai. Filter opsional category, q."""
    return await _request("GET", "/api/inventory/consumables", params={"category": category, "q": q})


@tool("write")
async def lb_inventory_consumable_create(category: str, name: str, quantity: Annotated[float, Field(ge=0)],
                                         unit: Annotated[str, Field(min_length=1)] = "pcs",
                                         min_stock_level: Annotated[int, Field(ge=0)] | None = None) -> str:
    """TAMBAH jenis bahan habis pakai (unit contoh pcs, m, roll)."""
    body: dict = {"category": category, "name": name, "quantity": quantity, "unit": unit}
    _put(body, minStockLevel=min_stock_level)
    return await _request("POST", "/api/inventory/consumables", body)


@tool("write")
async def lb_inventory_consumable_adjust(consumable_id: str, quantity_change: float,
                                         action: StockAction | None = None, reason: str = "") -> str:
    """SESUAIKAN stok: quantity_change positif = tambah, negatif = kurangi.
    action default ADDED (positif) / CONSUMED (negatif)."""
    if quantity_change == 0:
        raise ToolError("quantity_change tidak boleh 0")
    body: dict = {"quantityChange": quantity_change,
                  "action": action or ("ADDED" if quantity_change > 0 else "CONSUMED")}
    if reason: body["reason"] = reason
    return await _request("POST", f"/api/inventory/consumables/{_q(consumable_id)}/adjust", body)


@tool("read")
async def lb_inventory_logs() -> str:
    """Log pergerakan inventaris."""
    return await _request("GET", "/api/inventory/logs")


@tool("write")
async def lb_inventory_borrow(device_ids: list[str], staff_id: str, description: str = "") -> str:
    """PINJAMKAN perangkat ke teknisi."""
    if not device_ids:
        raise ToolError("device_ids minimal satu")
    body: dict = {"deviceIds": device_ids, "staffId": staff_id}
    if description: body["description"] = description
    return await _request("POST", "/api/inventory/movement/borrow", body)


@tool("write")
async def lb_inventory_return(device_id: str, target_status: ReturnStatus = "AVAILABLE", description: str = "") -> str:
    """KEMBALIKAN perangkat ke gudang (AVAILABLE/DAMAGED/IN_REPAIR)."""
    body: dict = {"deviceId": device_id, "targetStatus": target_status}
    if description: body["description"] = description
    return await _request("POST", "/api/inventory/movement/return", body)


@tool("write")
async def lb_inventory_install(device_id: str, customer_id: str, consumables: str = "", description: str = "") -> str:
    """PASANG perangkat ke pelanggan. consumables opsional: JSON array
    [{"consumableId": "...", "quantity": 2}] untuk mencatat pemakaian bahan."""
    body: dict = {"deviceId": device_id, "customerId": customer_id}
    if consumables.strip():
        try:
            items = json.loads(consumables)
        except json.JSONDecodeError:
            raise ToolError("consumables bukan JSON valid") from None
        if not isinstance(items, list) or not all(isinstance(i, dict) and i.get("consumableId") for i in items):
            raise ToolError('consumables harus array [{"consumableId": ..., "quantity": ...}]')
        body["consumables"] = items
    if description: body["description"] = description
    return await _request("POST", "/api/inventory/movement/install", body)


# ── Registrasi Lapangan, Isolir, Radius ────────────────

@tool("read")
async def lb_field_registrations() -> str:
    """Daftar registrasi calon pelanggan dari teknisi."""
    return await _request("GET", "/api/field-registration")


@tool("write")
async def lb_field_registration_approve(registration_id: str) -> str:
    """SETUJUI registrasi lapangan → menjadi pelanggan."""
    return await _request("POST", f"/api/field-registration/{_q(registration_id)}/approve")


@tool("write")
async def lb_field_registration_reject(registration_id: str, reason: Annotated[str, Field(min_length=1)]) -> str:
    """TOLAK registrasi lapangan (alasan wajib)."""
    return await _request("POST", f"/api/field-registration/{_q(registration_id)}/reject",
                          {"reason": reason})


@tool("read")
async def lb_isolir_lookup(query: str, phone4: Annotated[str, Field(pattern=r"^(\d{4})?$")] = "") -> str:
    """Cari pelanggan terisolir lewat endpoint publik halaman isolir. query = username PPPoE atau ID pelanggan (persis), dengan
    phone4 = 4 digit terakhir nomor HP-nya. Tanpa phone4 biasanya tidak ditemukan; untuk pencarian bebas pakai
    lb_list_customers(status="isolir")."""
    return await _request("GET", "/api/isolir/lookup", params={"query": query, "phone4": phone4})


@tool("read")
async def lb_radius_sessions() -> str:
    """Daftar sesi RADIUS aktif."""
    return await _request("GET", "/api/radius/sessions")


@tool("admin")
async def lb_radius_kick(session_id: str) -> str:
    """PUTUS sesi RADIUS pelanggan."""
    return await _request("POST", "/api/radius/sessions", {"action": "kick", "sessionId": session_id})


@tool("write")
async def lb_radius_enforce_fup(session_id: str) -> str:
    """Terapkan FUP ke sesi."""
    return await _request("POST", "/api/radius/sessions", {"action": "enforce-fup", "sessionId": session_id})


@tool("write")
async def lb_radius_reset_fup(session_id: str) -> str:
    """Reset pemakaian FUP sesi."""
    return await _request("POST", "/api/radius/sessions", {"action": "reset-fup", "sessionId": session_id})


# ── Tenant & Sistem ────────────────────────────────────

@tool("read")
async def lb_tenant_settings() -> str:
    """Pengaturan ISP/tenant, termasuk gateway pembayaran aktif (kunci rahasia tampil sebagai 'DIISI')."""
    return await _request("GET", "/api/tenant")


@tool("admin")
async def lb_tenant_update(name: str = "", address: str | None = None, phone: str | None = None,
                           enable_ppn: bool | None = None,
                           ppn_rate: Annotated[float, Field(ge=0, le=100)] | None = None,
                           bill_usage_on_stop: bool | None = None, grace_reconnects: bool | None = None,
                           commission_basis: CommissionBasis | None = None, language: Language | None = None,
                           timezone: Annotated[str, Field(pattern=r"^[A-Za-z_]+(/[A-Za-z0-9_+-]+)*$")] | None = None,
                           country: Annotated[str, Field(pattern=r"^[A-Z]{2}$")] | None = None,
                           currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")] | None = None) -> str:
    """EDIT profil ISP (nama, alamat, telepon, PPN) dan otomatisasi penagihan: bill_usage_on_stop = tagih hari
    terpakai saat pelanggan berhenti; grace_reconnects = penangguhan langsung menyalakan pelanggan terisolir.
    commission_basis = dasar komisi mitra: bill (tagihan pertama), full_month (tagihan sebulan penuh pertama), package (harga paket).
    language = bahasa halaman & pesan pelanggan; country = ISO 2 huruf (cara membaca nomor HP), mis. ID.
    timezone = nama IANA, mis. Asia/Makassar; menggeser tanggal jatuh tempo & aktivasi yang tersimpan ke zona baru.
    currency = ISO 3 huruf; ditolak bila sudah ada paket/transaksi, dan me-nol-kan biaya admin & hadiah referral bernominal tetap.
    WAJIB minta konfirmasi pengguna sebelum mengubah timezone, country, atau currency.
    Payment gateway, biaya gateway, dan rekening transfer hanya bisa diubah owner, tidak lewat key AI."""
    body: dict = {}
    if name: body["name"] = name
    _put(body, address=address, phone=phone, enablePPN=enable_ppn, ppnRate=ppn_rate,
         billUsageOnStop=bill_usage_on_stop, graceReconnects=grace_reconnects,
         commissionBasis=commission_basis, language=language, timezone=timezone, country=country, currency=currency)
    if not body:
        raise ToolError("tidak ada yang diubah")
    return await _request("PUT", "/api/tenant", body)


@tool("read")
async def lb_tenant_subscription() -> str:
    """Status langganan tenant."""
    return await _request("GET", "/api/tenant/subscription")


@tool("owner")
async def lb_payment_gateway_set(payment_gateway: PaymentGateway | None = None,
                                 midtrans_client_key: str | None = None,
                                 midtrans_server_key: str | None = None,
                                 midtrans_is_production: bool | None = None,
                                 xendit_api_key: str | None = None,
                                 xendit_callback_token: str | None = None,
                                 tripay_api_key: str | None = None,
                                 tripay_private_key: str | None = None,
                                 tripay_merchant_code: str | None = None,
                                 tripay_is_production: bool | None = None,
                                 duitku_api_key: str | None = None,
                                 duitku_merchant_code: str | None = None,
                                 duitku_is_production: bool | None = None,
                                 sumopod_api_key: str | None = None,
                                 sumopod_webhook_secret: str | None = None,
                                 sumopod_is_production: bool | None = None,
                                 manual_transfer_info: Annotated[str, Field(max_length=500)] | None = None) -> str:
    """UBAH pengaturan payment gateway — menentukan ke mana uang pelanggan masuk. Khusus owner:
    memakai LIGHTBILL_OWNER_TOKEN, bukan AI key. WAJIB minta konfirmasi pengguna dan sebutkan
    perubahannya. Isi hanya field yang mau diubah (kosong = tidak diubah). manual_transfer_info = rekening transfer
    manual yang dilihat pelanggan ("" = hapus)."""
    body = _put({},
                paymentGateway=payment_gateway,
                midtransClientKey=midtrans_client_key,
                midtransServerKey=midtrans_server_key,
                midtransIsProduction=midtrans_is_production,
                xenditApiKey=xendit_api_key,
                xenditCallbackToken=xendit_callback_token,
                tripayApiKey=tripay_api_key,
                tripayPrivateKey=tripay_private_key,
                tripayMerchantCode=tripay_merchant_code,
                tripayIsProduction=tripay_is_production,
                duitkuApiKey=duitku_api_key,
                duitkuMerchantCode=duitku_merchant_code,
                duitkuIsProduction=duitku_is_production,
                sumopodApiKey=sumopod_api_key,
                sumopodWebhookSecret=sumopod_webhook_secret,
                sumopodIsProduction=sumopod_is_production,
                manualTransferInfo=manual_transfer_info)
    if not body:
        raise ToolError("Tidak ada field yang diubah.")
    return await _request("PUT", "/api/tenant", body, owner=True)


@tool("read")
async def lb_changelog() -> str:
    """Riwayat perubahan sistem LightBill."""
    return await _request("GET", "/api/changelog")


# ── Generic (hanya bila LIGHTBILL_ENABLE_RAW_API=1) ────

def _raw_path(path: str) -> str:
    """Validasi path untuk tool generik: hanya /api/..., tanpa traversal/skema/fragment."""
    if not path.startswith("/"):
        path = "/" + path
    if (not path.startswith("/api/") or ".." in path or "#" in path or "//" in path
            or "\\" in path or any(ord(c) < 32 for c in path)):
        raise ToolError("path harus berawalan /api/ dan tidak boleh memuat '..', '//', '#', atau '\\'.")
    return path


@tool("read", raw=True)
async def lb_api_get(path: str) -> str:
    """Panggil endpoint GET API LightBill apa pun (path /api/...)."""
    return await _request("GET", _raw_path(path))


@tool("admin", raw=True)
async def lb_api_post(path: str, body: str) -> str:
    """Panggil endpoint POST API LightBill dengan body objek JSON (path /api/...)."""
    try:
        data = json.loads(body) if body.strip() else {}
    except json.JSONDecodeError:
        raise ToolError("body bukan JSON valid") from None
    if not isinstance(data, dict):
        raise ToolError("body harus berupa objek JSON")
    return await _request("POST", _raw_path(path), data)


def main():
    mcp.run(transport="stdio")  # WAJIB explicit untuk Hermes


if __name__ == "__main__":
    main()
