# LightBill MCP Server

> mcp-name: io.github.lightnet19/lightbill-mcp-server

[![MCP Registry](https://img.shields.io/static/v1?label=MCP%20Registry&message=io.github.lightnet19%2Flightbill-mcp-server&color=blue)](https://registry.modelcontextprotocol.io/v0/servers/io.github.lightnet19%2Flightbill-mcp-server/versions)
[![PyPI version](https://img.shields.io/pypi/v/lightbill-mcp-server.svg)](https://pypi.org/project/lightbill-mcp-server/)
[![GitHub](https://img.shields.io/static/v1?label=GitHub&message=lightnet19%2Flightbill-mcp-server&color=181717&logo=github)](https://github.com/lightnet19/lightbill-mcp-server)

MCP (Model Context Protocol) server untuk mengelola **LightBill** — ISP billing & client management platform — melalui AI agents (Hermes, Claude, n8n, dll).

Membungkus API LightBill menjadi **152 tools** dengan autentikasi AI API key (`X-AI-Key`) — tanpa flow login JWT manual. Setiap tool diverifikasi terhadap handler & `route-policy.ts` LightBill (lihat [Sinkronisasi dengan LightBill](#-sinkronisasi-dengan-lightbill)).

- **Aman secara default:** hanya tool baca yang aktif; tool tulis dan destruktif harus diaktifkan eksplisit.
- **Kompatibilitas:** diverifikasi terhadap LightBill [`6a77bc8`](https://github.com/lightnet19/LightBill/commit/6a77bc8) (**v5.28.0**, 2027-01-01). Minimal yang dianjurkan **5.17.17**; sebelum 5.17.9, `lb_router_update` dengan AI key tanpa `VIEW_DEVICE_CREDENTIALS` menghapus secret RADIUS router. Parameter yang lebih baru diabaikan atau ditolak oleh LightBill lama; versi minimalnya ada di [CHANGELOG.md](CHANGELOG.md).
- **Riwayat perubahan:** lihat [CHANGELOG.md](CHANGELOG.md).

## ✨ Fitur

- **👥 Pelanggan** — CRUD penuh + berhenti sementara/reaktivasi + penangguhan pembayaran + status koneksi langsung + pemakaian
- **👷 Karyawan** — CRUD (owner/admin/noc/kasir/teknisi/reseller)
- **🔧 Router MikroTik** — CRUD + sinkronisasi (bandingkan, push/fix/import, hapus secret) + monitoring (traffic, resource, syslog, ip-pools, ping, top-consumers, active sessions)
- **⚡ OLT & ONT** — daftar + CRUD + ONT (create/delete/reboot/history) + ZTP + discovery + health
- **💵 Tagihan & Pembayaran** — konfirmasi lunas (auto-reaktivasi), generate, verifikasi bukti transfer approve/reject
- **📦 Paket & Template** — CRUD paket layanan + template pesan WhatsApp
- **💸 Keuangan** — pengeluaran CRUD, laporan daily/monthly/yearly
- **🎫 Hotspot, Mitra, ODC/ODP** — batch voucher, deposit reseller, topologi jaringan
- **🚨 Gangguan jaringan** — catat/ubah/selesaikan, pratinjau & kirim kabar WhatsApp ke pelanggan terdampak
- **🎟️ Helpdesk & Chat** — tiket (CLAIM/ASSIGN/RESOLVE/CLOSE), live chat
- **📋 Job & Backup** — tugas lapangan, ekspor data & riwayat backup (restore khusus owner, tidak lewat AI)
- **📊 Analitik & Payroll** — churn prediction, forecasting, generate gaji
- **📦 Inventaris** — perangkat, bahan habis pakai, movement (borrow/return/install)
- **📡 Radius & Isolir** — kick sesi, enforce/reset FUP, lookup
- **⚙️ Pengaturan** — lihat pengaturan tenant & gateway aktif, ubah profil ISP/PPN (payment gateway khusus owner)

## 🚀 Instalasi

### Prasyarat

- LightBill berjalan dengan `AI_API_KEY` di `.env` (lihat [API-AI-AGENT.md](https://github.com/lightnet19/LightBill/blob/main/lightbill-app/API-AI-AGENT.md)). Tanpa `AI_API_PERMISSIONS`, key itu **hanya bisa membaca** (lihat [Dua lapis izin](#dua-lapis-izin)).
- Python 3.10+

### Pemasangan

```bash
# Dari PyPI (disarankan)
uvx lightbill-mcp-server            # atau: pip install lightbill-mcp-server

# Dari source
git clone https://github.com/lightnet19/lightbill-mcp-server.git
cd lightbill-mcp-server
python3 -m venv venv
venv/bin/pip install -e .
cp run.sh.example run.sh            # lalu isi LIGHTBILL_API_KEY
chmod +x run.sh
```

### Registrasi ke client MCP

```json
{
  "mcpServers": {
    "lightbill": {
      "command": "uvx",
      "args": ["lightbill-mcp-server"],
      "env": {
        "LIGHTBILL_BASE_URL": "https://your-lightbill-domain.com",
        "LIGHTBILL_API_KEY": "your-ai-api-key"
      }
    }
  }
}
```

Hermes: `hermes mcp add lightbill --command "$(pwd)/run.sh"`

## 🔑 Konfigurasi & tingkat akses

| Variabel | Default | Fungsi |
|---|---|---|
| `LIGHTBILL_API_KEY` | — (wajib) | Dikirim sebagai header `X-AI-Key` |
| `LIGHTBILL_BASE_URL` | `https://your-lightbill-domain.com` | Harus `https://` (kecuali localhost atau `LIGHTBILL_ALLOW_INSECURE=1`) |
| `LIGHTBILL_READ_ONLY` | `1` | `0` = aktifkan tool **write** (47 tool: ubah data operasional) |
| `LIGHTBILL_ALLOW_ADMIN` | `0` | `1` (dan `READ_ONLY=0`) = aktifkan tool **admin** (36 tool: hapus, uang, kredensial, hak akses, aksi massal) |
| `LIGHTBILL_ENABLE_OWNER_TOOLS` | `0` | `1` + `LIGHTBILL_OWNER_TOKEN` (dan `READ_ONLY=0`, `ALLOW_ADMIN=1`) = aktifkan tool **owner** (1 tool: aksi khusus owner, `lb_payment_gateway_set`) |
| `LIGHTBILL_OWNER_TOKEN` | — | JWT owner (header `Authorization: Bearer`). **Hanya** dipakai tool tier owner; tidak pernah dipakai sebagai cadangan saat AI key ditolak |
| `LIGHTBILL_ENABLE_RAW_API` | `0` | `1` = aktifkan `lb_api_get` / `lb_api_post` (hanya path `/api/...`) |

> Secara default hanya **66 tool baca** yang aktif. Semua tool: `LIGHTBILL_READ_ONLY=0 LIGHTBILL_ALLOW_ADMIN=1 LIGHTBILL_ENABLE_RAW_API=1`. Sebaiknya jangan; aktifkan seperlunya.

### Dua lapis izin

Tingkat di MCP hanya menentukan tool mana yang **terlihat** oleh agent. Yang **diizinkan** ditentukan LightBill lewat `AI_API_PERMISSIONS` di `.env` LightBill (lihat `API-AI-AGENT.md`):

| LightBill `AI_API_PERMISSIONS` | Efek |
|---|---|
| kosong (default) | read-only: semua `VIEW_*` + `MONITOR_NETWORK`, tanpa `VIEW_CUSTOMER_SECRETS` / `VIEW_DEVICE_CREDENTIALS` |
| `"VIEW_CUSTOMERS,MANAGE_CUSTOMERS,..."` | hanya izin yang disebut |
| `"*"` | semua izin admin |

Key AI bertindak sebagai **admin**; aksi khusus owner (`MANAGE_PAYMENT_SETTINGS`, `RESTORE_BACKUP`) selalu ditolak untuknya. Satu-satunya jalan di MCP adalah tool tier **owner** (`lb_payment_gateway_set`), yang nonaktif kecuali empat syarat terpenuhi (`READ_ONLY=0`, `ALLOW_ADMIN=1`, `ENABLE_OWNER_TOOLS=1`, `OWNER_TOKEN`). Token owner tidak dipakai untuk tool lain dan tidak ada retry otomatis saat 403, sehingga `AI_API_PERMISSIONS` tetap mengikat semua tool lainnya. Restore backup tidak disediakan: endpoint-nya menerima unggahan file multipart dan menimpa data, jadi lakukan dari dashboard LightBill. Beberapa tool baca butuh izin non-`VIEW` (mis. `lb_router_sync`, `lb_router_test`, `lb_olt_discovery`, `lb_olt_test` butuh `MANAGE_NETWORK`); HTTP 403 berarti izinnya belum diberikan. Kolom *Izin LightBill* pada tabel di bawah (juga tertulis di deskripsi tiap tool) menyebut izin yang diperlukan.

Pada tool *update*, parameter yang tidak diisi tidak diubah. Banyak endpoint update LightBill bersifat *full-replace* (router, OLT, staf, template, pengeluaran, mitra, ODC/ODP, FUP paket); untuk endpoint itu MCP mengambil data saat ini lebih dulu lalu mengirim ulang nilai lama bersama perubahan, agar konfigurasi lain (mis. VPN router, komisi mitra, tanggal pengeluaran) tidak terhapus. Parameter enum (role, status, prioritas, dll.) dan periode (`YYYY-MM`) divalidasi sebelum request dikirim.

Setiap tool membawa MCP annotations (`readOnlyHint`, `destructiveHint`) agar client dapat meminta konfirmasi otomatis.

## 🛠️ Daftar Tools (152)

Tingkat: **R** = read (default aktif), **W** = write, **A** = admin, **O** = owner (butuh `LIGHTBILL_ENABLE_OWNER_TOOLS=1` + `LIGHTBILL_OWNER_TOKEN`), **raw** = butuh `LIGHTBILL_ENABLE_RAW_API=1`. 
Kolom izin = permission LightBill yang harus ada di `AI_API_PERMISSIONS` (dari `src/lib/route-policy.ts`).

| Bagian | Tool | Tingkat | Izin LightBill |
|---|---|---|---|
| Dashboard & Pelanggan | `lb_dashboard` | R | staf mana pun |
|  | `lb_list_customers` | R | VIEW_CUSTOMERS |
|  | `lb_customer_counts` | R | VIEW_CUSTOMERS |
|  | `lb_customer_sessions` | R | VIEW_CUSTOMERS |
|  | `lb_customer_usage` | R | VIEW_CUSTOMERS |
|  | `lb_customer_connection` | R | VIEW_CUSTOMERS |
|  | `lb_customer_create` | W | MANAGE_CUSTOMERS |
|  | `lb_customer_update` | W | MANAGE_CUSTOMERS |
|  | `lb_customer_delete` | A | MANAGE_CUSTOMERS |
|  | `lb_customer_suspend` | W | MANAGE_CUSTOMERS |
|  | `lb_customer_reactivate` | W | MANAGE_CUSTOMERS |
|  | `lb_customer_grace_period` | W | MANAGE_CUSTOMERS |
| Karyawan | `lb_staff_list` | R | VIEW_STAFF |
|  | `lb_staff_create` | A | MANAGE_STAFF |
|  | `lb_staff_update` | A | MANAGE_STAFF + VIEW_STAFF |
|  | `lb_staff_delete` | A | MANAGE_STAFF |
| Tagihan & Pembayaran | `lb_list_invoices` | R | VIEW_BILLING |
|  | `lb_invoice_mark_paid` | A | MANAGE_BILLING + VERIFY_PAYMENTS |
|  | `lb_invoice_generate` | A | MANAGE_BILLING |
|  | `lb_payment_verification_list` | R | VERIFY_PAYMENTS |
|  | `lb_payment_verification_approve` | A | VERIFY_PAYMENTS |
|  | `lb_payment_verification_reject` | W | VERIFY_PAYMENTS |
| Paket & Template | `lb_list_packages` | R | staf mana pun |
|  | `lb_package_create` | W | MANAGE_BILLING |
|  | `lb_package_update` | W | MANAGE_BILLING |
|  | `lb_package_delete` | A | MANAGE_BILLING |
|  | `lb_list_templates` | R | SEND_MESSAGES |
|  | `lb_template_create` | W | MANAGE_MESSAGING |
|  | `lb_template_update` | W | MANAGE_MESSAGING + SEND_MESSAGES |
|  | `lb_template_delete` | A | MANAGE_MESSAGING |
| Router MikroTik | `lb_list_routers` | R | VIEW_NETWORK atau VIEW_CUSTOMERS |
|  | `lb_router_create` | A | MANAGE_NETWORK |
|  | `lb_router_update` | A | MANAGE_NETWORK + VIEW_NETWORK atau VIEW_CUSTOMERS |
|  | `lb_router_delete` | A | MANAGE_NETWORK |
|  | `lb_router_test` | R | MANAGE_NETWORK |
|  | `lb_router_ping_all` | R | MONITOR_NETWORK |
|  | `lb_router_sync` | R | MANAGE_NETWORK |
|  | `lb_router_sync_action` | W | MANAGE_NETWORK |
|  | `lb_router_delete_pppoe_secret` | A | MANAGE_NETWORK |
|  | `lb_router_traffic` | R | MONITOR_NETWORK |
|  | `lb_router_pppoe_traffic` | R | MONITOR_NETWORK |
|  | `lb_router_resource` | R | MONITOR_NETWORK |
|  | `lb_router_syslog` | R | VIEW_LOGS |
|  | `lb_router_ip_pools` | R | VIEW_NETWORK |
|  | `lb_router_ping_stats` | R | MONITOR_NETWORK |
|  | `lb_router_top_consumers` | R | MONITOR_NETWORK |
|  | `lb_router_active_sessions` | R | MONITOR_NETWORK |
| OLT & ONT | `lb_list_olts` | R | VIEW_NETWORK |
|  | `lb_olt_health` | R | MONITOR_NETWORK |
|  | `lb_olt_create` | A | MANAGE_NETWORK |
|  | `lb_olt_update` | A | VIEW_NETWORK + MANAGE_NETWORK |
|  | `lb_olt_delete` | A | MANAGE_NETWORK |
|  | `lb_olt_test` | R | MANAGE_NETWORK |
|  | `lb_olt_discovery` | R | MANAGE_NETWORK |
|  | `lb_olt_ont_list` | R | VIEW_NETWORK |
|  | `lb_olt_ont_create` | W | MANAGE_NETWORK |
|  | `lb_olt_ont_delete` | A | MANAGE_NETWORK |
|  | `lb_olt_ont_reboot` | A | MANAGE_NETWORK |
|  | `lb_olt_ont_history` | R | MONITOR_NETWORK |
|  | `lb_olt_ztp_list` | R | VIEW_NETWORK |
|  | `lb_olt_ztp_create` | W | MANAGE_NETWORK |
| WhatsApp | `lb_whatsapp_status` | R | SEND_MESSAGES |
|  | `lb_whatsapp_start` | W | SEND_MESSAGES + MANAGE_MESSAGING |
|  | `lb_whatsapp_disconnect` | W | SEND_MESSAGES + MANAGE_MESSAGING |
|  | `lb_whatsapp_stop` | A | SEND_MESSAGES + MANAGE_MESSAGING |
|  | `lb_whatsapp_send` | W | SEND_MESSAGES |
|  | `lb_whatsapp_ai_settings_set` | A | SEND_MESSAGES + MANAGE_MESSAGING |
|  | `lb_whatsapp_staff_hold_set` | A | SEND_MESSAGES + MANAGE_MESSAGING |
| Keuangan | `lb_finance_overview` | R | VIEW_FINANCIALS |
|  | `lb_finance_daily` | R | VIEW_FINANCIALS |
|  | `lb_finance_monthly` | R | VIEW_FINANCIALS |
|  | `lb_finance_yearly` | R | VIEW_FINANCIALS |
|  | `lb_expense_list` | R | VIEW_FINANCIALS |
|  | `lb_expense_create` | W | MANAGE_EXPENSES |
|  | `lb_expense_update` | W | MANAGE_EXPENSES + VIEW_FINANCIALS |
|  | `lb_expense_delete` | A | MANAGE_EXPENSES |
| Absensi | `lb_attendance_list` | R | RECORD_ATTENDANCE |
|  | `lb_attendance_check_in` | W | RECORD_ATTENDANCE |
| Hotspot & Voucher | `lb_hotspot_list` | R | MANAGE_HOTSPOT |
|  | `lb_hotspot_batch_detail` | R | MANAGE_HOTSPOT |
|  | `lb_hotspot_create_batch` | W | MANAGE_HOTSPOT |
| Mitra / Reseller | `lb_mitra_list` | R | MANAGE_MITRA |
|  | `lb_mitra_create` | A | MANAGE_MITRA |
|  | `lb_mitra_deposit` | A | MANAGE_MITRA |
|  | `lb_mitra_deposit_approve` | A | MANAGE_MITRA |
|  | `lb_mitra_deposit_reject` | W | MANAGE_MITRA |
|  | `lb_mitra_edit` | W | MANAGE_MITRA |
| Jaringan ODC/ODP | `lb_odc_list` | R | VIEW_NETWORK |
|  | `lb_odc_create` | W | MANAGE_NETWORK |
|  | `lb_odc_update` | W | MANAGE_NETWORK + VIEW_NETWORK |
|  | `lb_odc_delete` | A | MANAGE_NETWORK |
|  | `lb_odp_list` | R | VIEW_NETWORK |
|  | `lb_odp_create` | W | MANAGE_NETWORK |
|  | `lb_odp_update` | W | MANAGE_NETWORK + VIEW_NETWORK |
|  | `lb_odp_delete` | A | MANAGE_NETWORK |
|  | `lb_network_topology` | R | VIEW_NETWORK |
|Gangguan Jaringan| `lb_incident_list` | R | VIEW_NETWORK |
|  | `lb_incident_create` | W | MANAGE_NETWORK |
|  | `lb_incident_update` | W | MANAGE_NETWORK |
|  | `lb_incident_resolve` | W | MANAGE_NETWORK |
|  | `lb_incident_notice_preview` | R | MANAGE_NETWORK |
|  | `lb_incident_notice_send` | A | MANAGE_NETWORK |
| Helpdesk & Live Chat | `lb_ticket_list` | R | VIEW_TICKETS |
|  | `lb_ticket_create` | W | MANAGE_TICKETS |
|  | `lb_ticket_action` | W | MANAGE_TICKETS |
|  | `lb_ticket_message` | W | MANAGE_TICKETS |
|  | `lb_chat_list` | R | USE_LIVECHAT |
|  | `lb_chat_unread` | R | USE_LIVECHAT |
|  | `lb_chat_reply` | W | USE_LIVECHAT |
|  | `lb_chat_resolve` | W | USE_LIVECHAT |
| Job Lapangan & Log | `lb_job_list` | R | VIEW_JOBS |
|  | `lb_job_create` | W | VIEW_JOBS + MANAGE_JOBS |
|  | `lb_job_update_status` | W | VIEW_JOBS |
|  | `lb_job_delete` | A | VIEW_JOBS + MANAGE_JOBS |
|  | `lb_activity_logs` | R | VIEW_LOGS |
| Backup | `lb_backup_export` | A | EXPORT_BACKUP |
|  | `lb_backup_logs` | R | EXPORT_BACKUP |
| Analitik & HR | `lb_analytics_churn` | R | VIEW_ANALYTICS |
|  | `lb_analytics_forecasting` | R | VIEW_ANALYTICS |
|  | `lb_analytics_settings` | R | MANAGE_SETTINGS |
|  | `lb_analytics_settings_set` | A | MANAGE_SETTINGS |
|  | `lb_hr_incentives` | R | staf mana pun |
|  | `lb_payroll_profiles` | R | MANAGE_PAYROLL |
|  | `lb_payroll_profile_create` | A | MANAGE_PAYROLL |
|  | `lb_payroll_generate` | A | MANAGE_PAYROLL |
|  | `lb_hr_settings` | R | MANAGE_PAYROLL |
| Inventaris | `lb_inventory_devices` | R | VIEW_INVENTORY |
|  | `lb_inventory_device_create` | W | MANAGE_INVENTORY |
|  | `lb_inventory_device_update` | W | MANAGE_INVENTORY |
|  | `lb_inventory_device_delete` | A | MANAGE_INVENTORY |
|  | `lb_inventory_consumables` | R | VIEW_INVENTORY |
|  | `lb_inventory_consumable_create` | W | MANAGE_INVENTORY |
|  | `lb_inventory_consumable_adjust` | W | MANAGE_INVENTORY |
|  | `lb_inventory_logs` | R | VIEW_INVENTORY |
|  | `lb_inventory_borrow` | W | MANAGE_INVENTORY |
|  | `lb_inventory_return` | W | USE_INVENTORY |
|  | `lb_inventory_install` | W | USE_INVENTORY |
| Registrasi Lapangan, Isolir, Radius | `lb_field_registrations` | R | staf mana pun |
|  | `lb_field_registration_approve` | W | APPROVE_REGISTRATION |
|  | `lb_field_registration_reject` | W | APPROVE_REGISTRATION |
|  | `lb_isolir_lookup` | R | publik (tanpa izin) |
|  | `lb_radius_sessions` | R | MONITOR_NETWORK |
|  | `lb_radius_kick` | A | MANAGE_NETWORK |
|  | `lb_radius_enforce_fup` | W | MANAGE_NETWORK |
|  | `lb_radius_reset_fup` | W | MANAGE_NETWORK |
| Tenant & Sistem | `lb_tenant_settings` | R | MANAGE_SETTINGS |
|  | `lb_tenant_update` | A | MANAGE_SETTINGS |
|  | `lb_payment_gateway_set` | O | MANAGE_SETTINGS + MANAGE_PAYMENT_SETTINGS (khusus owner) |
|  | `lb_tenant_subscription` | R | staf mana pun |
|  | `lb_changelog` | R | publik (tanpa izin) |
| Generic | `lb_api_get` | R raw | sesuai endpoint yang dipanggil (lihat src/lib/route-policy.ts) |
|  | `lb_api_post` | A raw | sesuai endpoint yang dipanggil (lihat src/lib/route-policy.ts) |

## ⚠️ Catatan Keamanan

- **Prompt injection.** Isi chat, tiket, nama, dan catatan pelanggan bisa ditulis pihak luar dan akan dibaca LLM. Jangan aktifkan tingkat `admin` pada agent yang otomatis memproses konten tersebut tanpa persetujuan manusia.
- **Data pribadi.** Hasil tool dikirim ke penyedia LLM. Pertimbangkan UU No. 27/2022 (PDP) sebelum memakai model pihak ketiga. Field bernama password/secret/token/API key pada respons disamarkan (`***REDACTED***`), tetapi data pelanggan lain tidak.
- **Kredensial** (password router/OLT/staf/mitra) yang dikirim sebagai argumen tool tercatat di riwayat percakapan; tool-nya hanya aktif di tingkat `admin`.
- Gunakan API key khusus agent dan batasi izinnya lewat `AI_API_PERMISSIONS` di LightBill (beri hanya izin yang dibutuhkan, hindari `"*"`).
- Tool owner (`lb_payment_gateway_set`) nonaktif secara default. Bila diaktifkan: pakai `LIGHTBILL_OWNER_TOKEN` berumur pendek (bukan password), pasang hanya pada sesi yang memang perlu, dan lepas setelah selesai. Aksi tercatat di audit LightBill sebagai aksi owner, bukan AI. Restore backup tidak tersedia.
- **Kirim massal.** `lb_incident_notice_send` mengirim WhatsApp ke semua pelanggan terdampak dan tidak bisa ditarik; jalankan `lb_incident_notice_preview` dulu.
- ID dan query di-encode otomatis sehingga argumen tidak dapat keluar dari rute `/api/...`.
- Jangan commit `AI_API_KEY`; simpan di `run.sh` lokal (di-gitignore).
- Versi 0.1.0 dan 0.1.1 memuat domain default pribadi lama; gunakan ≥ 0.1.2.

## ⬆️ Migrasi dari 0.1.x

0.2.0 memutus kompatibilitas. Ringkasnya (rincian lengkap di [CHANGELOG.md](CHANGELOG.md)):

1. **Tool tulis tidak aktif lagi secara default.** Set `LIGHTBILL_READ_ONLY=0` (dan `LIGHTBILL_ALLOW_ADMIN=1` untuk tool admin) di konfigurasi client.
2. **Izin LightBill.** Tambahkan `AI_API_PERMISSIONS` di `.env` LightBill untuk aksi tulis; tanpanya tool tulis memberi HTTP 403.
3. **Tool hilang/berganti:** `lb_backup_restore` dihapus; `lb_payment_gateway_set` pindah ke tingkat *owner* (opt-in, lihat di atas); `lb_payment_gateway_settings` → `lb_tenant_settings`.
4. **Parameter berubah:** antara lain `lb_invoice_generate` (wajib `due_date`), `lb_backup_export` (`modules` array), `lb_inventory_device_create` (`serial_numbers`), `lb_inventory_borrow` (`device_ids` array), `lb_router_test` (`router_id`), dan nilai enum absensi (`in`/`out`) serta job (`install`/`repair`/`maintenance`).

## 🔄 Sinkronisasi dengan LightBill

`scripts/sync_lightbill.py` membaca repo LightBill dan memastikan setiap panggilan method + path di `server.py` ada di `src/app/api/**/route.ts` serta punya entri di `src/lib/route-policy.ts`, lalu membangkitkan `lightbill_mcp_server/permissions.py`.

```bash
git clone --depth 1 https://github.com/lightnet19/LightBill /tmp/LightBill
python scripts/sync_lightbill.py /tmp/LightBill --check   # verifikasi saja
python scripts/sync_lightbill.py /tmp/LightBill           # tulis ulang permissions.py
```

Jalankan setiap kali LightBill mengubah API. Nama field body dan nilai enum diverifikasi terhadap handler (lihat `tests/test_semantics.py`).

Uji menyeluruh terhadap LightBill yang berjalan (instans **uji** dengan seed demo, `AI_API_PERMISSIONS="*"`, `MIKROTIK_SIMULATION="true"`; skrip ini membuat & menghapus data):

```bash
LIGHTBILL_API_KEY=... python scripts/live_check.py http://localhost:3000
```

Hasil terhadap LightBill `6a77bc8` (v5.28.0): 152/152 tool terpanggil, 139 lulus; 13 sisanya ditolak backend karena kondisi uji (ID fiktif → 404/409, WhatsApp tak terhubung, sesi RADIUS kosong, secret tidak ada di router simulasi, karyawan punya riwayat). Tool owner hanya ikut diuji bila `LIGHTBILL_OWNER_TOKEN` diisi.

## 🧪 Pengembangan

```bash
pip install -e ".[test]"
pytest                                   # tes tanpa jaringan (httpx.MockTransport)
```

Kontrak MCP ↔ LightBill diuji di `tests/test_semantics.py`; tingkat akses di `tests/test_tiers.py`; HTTP/keamanan di `tests/test_request.py`.

## 📦 Struktur

```
lightbill-mcp-server/
├── README.md
├── CHANGELOG.md
├── LICENSE
├── pyproject.toml
├── server.json              # MCP Registry manifest
├── run.sh.example           # template wrapper (salin ke run.sh, di-gitignore)
├── scripts/
│   ├── sync_lightbill.py    # verifikasi route/izin terhadap repo LightBill
│   └── live_check.py        # panggil semua tool ke LightBill uji yang berjalan
├── tests/                   # pytest (request, tingkat akses, kontrak API)
└── lightbill_mcp_server/
    ├── __init__.py
    ├── __main__.py
    ├── core.py              # HTTP, redaksi, tingkat akses, registrasi tool
    ├── permissions.py       # izin LightBill per tool (dibangkitkan)
    └── server.py            # 152 tools
```

## 🤝 Kontribusi

Silakan buat issue/PR. Semua endpoint API LightBill baru bisa dibungkus dengan mudah — tambahkan fungsi dengan `@tool("read"|"write"|"admin")` di `server.py`, cocokkan body dengan handler LightBill, lalu jalankan `scripts/sync_lightbill.py` (server menolak start bila tool belum punya entri izin).

## 📄 Lisensi

MIT — lihat [LICENSE](LICENSE).
