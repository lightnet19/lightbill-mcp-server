# Changelog

Semua perubahan penting pada proyek ini dicatat di sini. Format mengikuti
[Keep a Changelog](https://keepachangelog.com/id-ID/1.1.0/) dan penomoran versi mengikuti
[Semantic Versioning](https://semver.org/lang/id/) (selama 0.x, perubahan minor dapat memutus kompatibilitas).

Kompatibilitas backend dicatat per commit LightBill
([`lightnet19/LightBill`](https://github.com/lightnet19/LightBill)) yang dipakai sebagai acuan verifikasi.

## [0.2.0] — belum dirilis

Acuan: LightBill `74af96e` (2026-12-02). Versi 0.1.3 tidak pernah dirilis; isinya digabung ke sini.

### ✨ Ditambahkan

- **Sesi owner opsional.** `LIGHTBILL_OWNER_USERNAME` + `LIGHTBILL_OWNER_PASSWORD` (atau `LIGHTBILL_OWNER_TOKEN`)
  membuat server login sebagai akun ber-role `owner` dan mengulang sekali permintaan yang ditolak `403`
  (AI key selalu berperan admin), sehingga aksi khusus owner tetap bisa dipanggil agent.
  `LIGHTBILL_OWNER_ALWAYS=1` memakai sesi owner untuk semua panggilan. JWT di-cache dan diperbarui
  mengikuti klaim `exp`.
- **`lb_payment_gateway_set`** (tier admin) — ubah gateway Midtrans/Xendit/Tripay/Duitku beserta kuncinya.
- **`lb_backup_restore`** (tier admin) — pulihkan data dari backup; kini berfungsi melalui sesi owner.
- Total tool: **136 → 138**.

### ⚠ Perubahan yang memutus kompatibilitas

- **Default read-only.** Hanya 61 tool baca yang aktif. Tool tulis butuh `LIGHTBILL_READ_ONLY=0`; tool tingkat *admin*
  (hapus, uang, kredensial, hak akses, aksi massal) butuh tambahan `LIGHTBILL_ALLOW_ADMIN=1`; `lb_api_get`/`lb_api_post`
  butuh `LIGHTBILL_ENABLE_RAW_API=1`. Untuk perilaku lama: set ketiganya.
- **Tool dihapus** (aksi khusus owner; `lib/auth.ts` menolaknya untuk AI key):
  `lb_payment_gateway_set`, `lb_backup_restore`.
- **Tool diganti nama:** `lb_payment_gateway_settings` → `lb_tenant_settings`.
- **`lb_router_test`:** parameter `host`/`port` diganti `router_id` (menguji router tersimpan lewat `GET /api/routers/test?id=`).
- **Nilai enum berubah:**

  | Parameter | Sebelumnya | Sekarang |
  |---|---|---|
  | `lb_attendance_check_in.att_type` | `masuk` / `pulang` | `in` / `out` |
  | `lb_job_create.job_type` | `instalasi` / `perbaikan` / `survey` | `install` / `repair` / `maintenance` |
  | `lb_job_update_status.status` | `open` / `in_progress` / `done` / `cancelled` | `pending` / `in_progress` / `completed` / `cancelled` |
  | `lb_inventory_return.target_status` | `ready` / `repair` / `retired` | `AVAILABLE` / `DAMAGED` / `IN_REPAIR` |
  | `lb_ticket_*.priority` | `low` … `urgent` | `LOW` / `NORMAL` / `HIGH` / `URGENT` |
  | `lb_router_create.connection_mode` | `auto` / `ssh` / `api` / `webfig` | `auto` / `local` / `public` / `vpn` / `tunnel` / `simulation` |
  | `lb_template_*.template_type` | `reminder` / `isolir` / `aktivasi` | + `invoice`, `custom` |

- **Parameter berubah bentuk atau wajib diisi:**

  | Tool | Perubahan |
  |---|---|
  | `lb_invoice_generate` | `period` (YYYY-MM) dan `due_date` (YYYY-MM-DD) wajib |
  | `lb_backup_export` | `modules` berupa array, wajib; tambah `start_date`/`end_date` |
  | `lb_inventory_device_create` | `items: int` → `serial_numbers: list[str]` |
  | `lb_inventory_borrow` | `device_ids` berupa `list[str]` (bukan string JSON) |
  | `lb_inventory_consumable_adjust` | `quantity` → `quantity_change` (+ `action`, `reason`) |
  | `lb_inventory_install` | `customer_id` wajib; `consumables` opsional (JSON array) |
  | `lb_hotspot_create_batch` | `name` dan `profile_name` wajib |
  | `lb_olt_ztp_create` | `vlan_id` wajib (1–4094) |
  | `lb_olt_ont_create` | `onu_id`, `onu_type`, `vlan` wajib |
  | `lb_hr_incentives` | `period` (YYYY-MM) wajib |
  | `lb_ticket_create` | `message` wajib |
  | `lb_job_create` | `staff_id` wajib |
  | `lb_tenant_update` | `charge_fee_to_customer` dihapus (khusus owner); tambah `ppn_rate` |

- **Nilai default** `lb_job_create.job_type` kini `install`, `lb_attendance_check_in.att_type` kini `in`.

### Diperbaiki

Panggilan yang sebelumnya selalu ditolak backend (HTTP 400/404/405) atau hasilnya salah:

- `lb_router_sync` dan `lb_olt_discovery` memakai method POST; backend hanya menyediakan GET.
  `lb_router_sync` kini hanya *membandingkan* secret PPPoE; tindak lanjutnya lewat tool baru (lihat *Ditambahkan*).
- `lb_chat_reply` mengirim `message`; backend membaca `content`.
- `lb_isolir_lookup` mengirim `q`; backend membaca `query`.
- `lb_staff_update` dan `lb_template_update` tidak mengirim field yang diwajibkan backend, sehingga update parsial selalu gagal.
- `lb_invoice_generate` tidak mengirim `dueDate`.
- `lb_whatsapp_send` kini memvalidasi format nomor `62xxxxxxxx` sebelum dikirim.

Update yang diam-diam **menghapus data** karena endpoint LightBill menimpa seluruh record
(tool kini mengambil data saat ini lalu mengirim ulang nilai lama bersama perubahan):

- `lb_router_update`: VPN, tunnel, RADIUS, dan `connectionMode` ter-reset. Bila router memakai RADIUS dan
  `radiusSecret` tidak terbaca (butuh `VIEW_DEVICE_CREDENTIALS`), update ditolak agar secret tidak terhapus.
- `lb_olt_update`: `model`, `port`, `protocol`, `connectMode`, VPN, `agentUrl` ter-reset.
- `lb_expense_update`: tanggal berganti ke hari ini, deskripsi kosong.
- `lb_mitra_edit`: komisi kembali ke 10%.
- `lb_package_update`: batas FUP terhapus (kini ada `fup_limit` dan `clear_fup`).
- `lb_odc_update`, `lb_odp_update`: lokasi, koordinat, kapasitas, dan catatan ter-null.

Nilai `0`, `""`, dan `0.0` kini dapat disimpan pada tool update (harga paket `0`, komisi `0`, koordinat `0`,
mengosongkan catatan). Parameter yang tidak diisi (`None`) tidak dikirim.

### Keamanan

- Tingkat akses `read` / `write` / `admin` per tool, plus annotations MCP (`readOnlyHint`, `destructiveHint`)
  agar client dapat meminta konfirmasi otomatis.
- Setiap argumen yang menjadi segmen path di-encode (`../`, `?`, `#` tidak lagi bisa keluar dari rute `/api/...`);
  query dikirim sebagai parameter, bukan digabung ke string.
- `lb_api_get`/`lb_api_post` nonaktif secara default dan hanya menerima path `/api/...` tanpa `..`, `//`, `#`.
- Status HTTP ≥ 400 dan kegagalan jaringan menjadi error MCP (`isError`); sebelumnya error JSON tampak seperti sukses.
  HTTP 403 menyertakan petunjuk `AI_API_PERMISSIONS`.
- Field bernama password / secret / token / API key pada respons disamarkan (`***REDACTED***`); respons dipotong pada 200.000 karakter.
- `LIGHTBILL_BASE_URL` wajib `https://` (kecuali localhost atau `LIGHTBILL_ALLOW_INSECURE=1`); tanpa traceback ke stderr.
- `instructions` server menandai isi chat, tiket, dan nama pelanggan sebagai data tak tepercaya (mitigasi prompt injection, bukan jaminan).

### Ditambahkan

- Tool baru: `lb_list_olts`, `lb_router_pppoe_traffic`, `lb_router_sync_action` (push / fix / import),
  `lb_router_delete_pppoe_secret`, `lb_tenant_settings`.
- Filter pada tool daftar: pelanggan, tagihan, staf, tiket, job, chat, absensi, pengeluaran, perangkat dan bahan inventaris.
- Parameter baru yang didukung backend, antara lain: pelanggan (`billing_mode`, `billing_day`, `lat`, `lng`),
  router (`auth_mode`, VPN, tunnel, RADIUS), OLT (`connect_mode`, `agent_url`), paket (`shared_users`, `mac_lock`, `fup_limit`, `is_active`),
  mitra (`username`, `password`), ZTP hotspot, `lb_customer_suspend.reason`, `lb_field_registration_reject.reason`.
- Izin LightBill (`route-policy.ts`) per tool, dicantumkan pada deskripsi tool dan tabel README.
- `scripts/sync_lightbill.py`: memverifikasi method + path tiap tool terhadap repo LightBill dan membangkitkan `permissions.py`.
- `scripts/live_check.py`: memanggil seluruh tool terhadap LightBill yang berjalan (instans uji).
- Validasi skema sebelum request: `Literal` untuk enum, pola `YYYY-MM` / `YYYY-MM-DD`, rentang VLAN, panjang password.
- Console script `lightbill-mcp-server` (diperlukan oleh `uvx` / MCP Registry); suite tes `pytest` (103 tes, termasuk pemeriksaan README dan CHANGELOG).

### Diverifikasi

- `scripts/sync_lightbill.py`: 136/136 tool cocok dengan route dan policy LightBill `74af96e`.
- `scripts/live_check.py` terhadap LightBill lokal (seed demo, MikroTik simulasi): 136/136 tool terpanggil, 126 lulus.
  10 lainnya gagal karena kondisi uji (ID fiktif → 404/409, WhatsApp tak terhubung, sesi RADIUS kosong, secret sudah ada)
  dan satu bug backend: `DELETE /api/customers` → HTTP 500 bila pelanggan masih punya tagihan (error foreign key tidak ditangani).

### Diketahui

- `PUT /api/olt/[id]` pada LightBill mengembalikan password OLT dalam bentuk terbaca walau pemanggil tidak punya
  `VIEW_DEVICE_CREDENTIALS`; MCP menyamarkannya, tetapi perbaikan sebenarnya ada di backend.
- Tool daftar pelanggan, tagihan, dan sesi RADIUS belum berpaginasi (backend tidak menyediakannya); gunakan filter.

### Catatan

Versi 0.1.0–0.1.2 di PyPI berisi 134 tool yang belum diverifikasi terhadap backend; lebih dari 25 di antaranya gagal atau
merusak data seperti diuraikan di atas. Gunakan 0.2.0 setelah dirilis.

## [0.1.2] — 2026-08-07

### Keamanan
- Domain pribadi dihapus dari kode dan dokumentasi; `LIGHTBILL_BASE_URL` default kini placeholder
  (`https://your-lightbill-domain.com`). Versi 0.1.0 dan 0.1.1 di PyPI masih memuat domain lama.

## [0.1.1] — 2026-08-07

### Diperbaiki
- Namespace `mcp-name` lengkap (`io.github.lightnet19/lightbill-mcp-server`) agar diterima MCP Registry.

## [0.1.0] — 2026-08-07

### Ditambahkan
- Rilis pertama: 134 tool (CRUD pelanggan, karyawan, router MikroTik, OLT/ONT, tagihan, payment gateway,
  paket, template, keuangan, hotspot, mitra, ODC/ODP, helpdesk, chat, job, backup, analitik, payroll, inventaris,
  radius, WhatsApp) dengan autentikasi `X-AI-Key`.
