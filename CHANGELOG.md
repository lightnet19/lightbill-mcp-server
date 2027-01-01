# Changelog

Semua perubahan penting pada proyek ini dicatat di sini. Format mengikuti
[Keep a Changelog](https://keepachangelog.com/id-ID/1.1.0/) dan penomoran versi mengikuti
[Semantic Versioning](https://semver.org/lang/id/) (selama 0.x, perubahan minor dapat memutus kompatibilitas).

Kompatibilitas backend dicatat per commit LightBill
([`lightnet19/LightBill`](https://github.com/lightnet19/LightBill)) yang dipakai sebagai acuan verifikasi.

## [0.3.0] — belum dirilis

Acuan: LightBill `6a77bc8` (v5.28.0, 2027-01-01). Anjuran minimal tetap 5.17.17; versi LightBill yang dibutuhkan tiap
tambahan dicantumkan dalam kurung.

### Diperbaiki
- `lb_attendance_list`: LightBill kini hanya mengembalikan absensi satu hari. Ditambah parameter `date` (5.20.11), dan
  deskripsinya menyatakan hasilnya bukan seluruh riwayat.
- `lb_isolir_lookup`: endpoint-nya mewajibkan 4 digit terakhir nomor HP. Ditambah parameter `phone4`.
- `lb_whatsapp_send` menerima nomor luar negeri (`+kodenegara`), tidak lagi hanya `62`.
- Deskripsi tool kini memperingatkan efek yang sampai ke pelanggan: `lb_ticket_message` langsung mengirim balasan ke
  pelanggan (5.20.4), dan `lb_package_update` memutus sesi pelanggan paket bila profil/kecepatannya berubah (5.20.2).

### Ditambahkan
- `lb_customer_counts` (read, 5.26): jumlah pelanggan per status tanpa memuat seluruh daftar.
- `lb_whatsapp_staff_hold_set` (admin, 5.20): lama bot diam setelah staf membalas chat.
- `lb_tenant_update`: `timezone` (5.21), `country` dan `currency` (5.22), `language` (5.23), `commission_basis` (5.28).
- `lb_payment_gateway_set` (owner): `manual_transfer_info`, rekening transfer yang dilihat pelanggan (5.19).
- `lb_olt_ont_delete`: `record_only` untuk menghapus catatan ONT bila OLT-nya sudah tidak ada (5.20.5).

### Diverifikasi
- `scripts/sync_lightbill.py`: 152/152 tool cocok dengan route dan policy LightBill `6a77bc8`.
- `scripts/live_check.py` terhadap LightBill lokal v5.28.0: 152/152 tool terpanggil, 139 lulus; 13 lainnya ditolak backend
  karena kondisi uji (ID fiktif → 404/409, WhatsApp tak terhubung, sesi RADIUS kosong, secret tidak ada di router simulasi, karyawan punya riwayat).
- `lb_mitra_deposit_approve` / `lb_mitra_deposit_reject` diuji terpisah dengan konfirmasi deposit sungguhan di instans uji.
- Belum teruji sampai berhasil: `lb_incident_notice_send` dan `lb_whatsapp_send` (butuh WhatsApp terhubung).

## [0.2.0] — 2026-12-29

Acuan: LightBill `d2494fe` (v5.17.18 + perubahan yang belum dirilis, 2026-12-29). **Anjuran: LightBill ≥ 5.17.17** (sebelum 5.17.9, `lb_router_update` tanpa izin `VIEW_DEVICE_CREDENTIALS` menghapus secret RADIUS). Versi 0.1.3 tidak pernah dirilis; isinya digabung ke sini.

### ⚠ Perubahan yang memutus kompatibilitas

- **Default read-only.** Hanya 65 tool baca yang aktif. Tool tulis butuh `LIGHTBILL_READ_ONLY=0`; tool tingkat *admin*
  (hapus, uang, kredensial, hak akses, aksi massal) butuh tambahan `LIGHTBILL_ALLOW_ADMIN=1`; `lb_api_get`/`lb_api_post`
  butuh `LIGHTBILL_ENABLE_RAW_API=1`. Untuk perilaku lama: set ketiganya.
- **Tool dihapus:** `lb_backup_restore` (endpoint-nya menerima unggahan file multipart dan khusus owner).
- **`lb_payment_gateway_set` pindah ke tingkat *owner*** (opt-in; `lib/auth.ts` menolaknya untuk AI key):
  butuh `LIGHTBILL_READ_ONLY=0`, `LIGHTBILL_ALLOW_ADMIN=1`, `LIGHTBILL_ENABLE_OWNER_TOOLS=1`, dan `LIGHTBILL_OWNER_TOKEN`.
  `payment_gateway` kini `none` / `midtrans` / `xendit` / `tripay` / `duitku` / `sumopod` / `simulator`.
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
  | `lb_field_registration_reject` | `reason` wajib (backend selalu menolak tanpa alasan) |
  | `lb_tenant_update` | `charge_fee_to_customer` dihapus (khusus owner); tambah `ppn_rate` |

- **`lb_whatsapp_stop` pindah ke tingkat *admin*:** tool ini logout dan menghapus sesi login (harus scan QR lagi).
  Untuk jeda sementara gunakan `lb_whatsapp_disconnect`.
- **Nilai default** `lb_job_create.job_type` kini `install`, `lb_attendance_check_in.att_type` kini `in`.

### Diperbaiki

Panggilan yang sebelumnya selalu ditolak backend (HTTP 400/404/405) atau hasilnya salah:

- `lb_router_sync` dan `lb_olt_discovery` memakai method POST; backend hanya menyediakan GET.
  `lb_router_sync` kini hanya *membandingkan* secret PPPoE; tindak lanjutnya lewat tool baru (lihat *Ditambahkan*).
- `lb_chat_reply` mengirim `message`; backend membaca `content`.
- `lb_isolir_lookup` mengirim `q`; backend membaca `query`.
- `lb_staff_update` dan `lb_template_update` tidak mengirim field yang diwajibkan backend, sehingga update parsial selalu gagal.
- `lb_invoice_generate` tidak mengirim `dueDate`.
- `lb_inventory_consumable_create` tanpa `unit` selalu ditolak; kini default `pcs`.
- Izin pada deskripsi tool WhatsApp, job, dan `lb_invoice_mark_paid` kini menyebut izin tambahan yang diperiksa handler.
- Nilai boolean (mis. `hasApiKey`) tidak lagi ikut disamarkan.
- `lb_whatsapp_send` kini memvalidasi format nomor `62xxxxxxxx` sebelum dikirim.

Update yang diam-diam **menghapus data** karena endpoint LightBill menimpa seluruh record
(tool kini mengambil data saat ini lalu mengirim ulang nilai lama bersama perubahan):

- `lb_router_update`: VPN, tunnel, RADIUS, dan `connectionMode` ter-reset. Secret RADIUS yang tidak terbaca
  (tanpa `VIEW_DEVICE_CREDENTIALS`) tidak dikirim; LightBill ≥ 5.17.9 mempertahankannya.
- `lb_olt_update`: `model`, `port`, `protocol`, `connectMode`, VPN, `agentUrl` ter-reset.
- `lb_expense_update`: tanggal berganti ke hari ini, deskripsi kosong.
- `lb_payroll_profile_create`: tunjangan dan insentif yang tidak diisi menjadi 0.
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

- Tingkat akses **owner**: token owner (`LIGHTBILL_OWNER_TOKEN`) hanya dikirim oleh tool tier owner, sebagai
  `Authorization: Bearer`; tidak pernah dipakai sebagai cadangan saat AI key mendapat 403, sehingga `AI_API_PERMISSIONS`
  tetap mengikat tool lain. Tidak ada login username/password (menghindari password di environment, 2FA, dan login berulang).
- Tool baru: `lb_list_olts`, `lb_router_pppoe_traffic`, `lb_router_sync_action` (push / fix / import),
  `lb_router_delete_pppoe_secret`, `lb_tenant_settings`.
- Tool untuk fitur LightBill 5.8 – 5.17:
  - gangguan jaringan: `lb_incident_list`, `lb_incident_create`, `lb_incident_update`, `lb_incident_resolve`,
    `lb_incident_notice_preview`, `lb_incident_notice_send` (admin: WhatsApp massal);
  - pelanggan: `lb_customer_connection`, `lb_customer_grace_period`; router: `lb_router_ping_all`;
  - deposit mitra: `lb_mitra_deposit_approve` (admin), `lb_mitra_deposit_reject`;
  - WhatsApp: `lb_whatsapp_disconnect`, `lb_whatsapp_ai_settings_set` (admin; API key AI tetap diisi di dashboard).
- Parameter baru: `fup_rate_limit` (paket), `bill_usage_on_stop` / `grace_reconnects` (`lb_tenant_update`; butuh LightBill setelah 5.17.18),
  `sumopod_*` (`lb_payment_gateway_set`), `date` / `month` / `year` (laporan keuangan), `limit` (syslog),
  filter dan halaman pada `lb_activity_logs`.
- Deskripsi tool memperingatkan efek baru backend: tagihan akhir saat pelanggan dinonaktifkan, tagihan bulan terlewat saat
  jadwal tagih diubah, `routerError`, dan penolakan hapus (HTTP 409) bila data masih punya riwayat.
- Filter pada tool daftar: pelanggan, tagihan, staf, tiket, job, chat, absensi, pengeluaran, perangkat dan bahan inventaris.
- Parameter baru yang didukung backend, antara lain: pelanggan (`billing_mode`, `billing_day`, `lat`, `lng`),
  router (`auth_mode`, VPN, tunnel, RADIUS), OLT (`connect_mode`, `agent_url`), paket (`shared_users`, `mac_lock`, `fup_limit`, `is_active`),
  mitra (`username`, `password`), ZTP hotspot, `lb_customer_suspend.reason`, `lb_field_registration_reject.reason`.
- Izin LightBill (`route-policy.ts`) per tool, dicantumkan pada deskripsi tool dan tabel README.
- `scripts/sync_lightbill.py`: memverifikasi method + path tiap tool terhadap repo LightBill dan membangkitkan `permissions.py`.
- `scripts/live_check.py`: memanggil seluruh tool terhadap LightBill yang berjalan (instans uji).
- Validasi skema sebelum request: `Literal` untuk enum, pola `YYYY-MM` / `YYYY-MM-DD`, rentang VLAN, panjang password.
- Console script `lightbill-mcp-server` (diperlukan oleh `uvx` / MCP Registry); suite tes `pytest` (130 tes, termasuk pemeriksaan README dan CHANGELOG).

### Diverifikasi

- `scripts/sync_lightbill.py`: 150/150 tool cocok dengan route dan policy LightBill `d2494fe`.
- `scripts/live_check.py` terhadap LightBill lokal (seed demo, MikroTik simulasi): 150/150 tool terpanggil, 136 lulus.
  14 lainnya ditolak backend karena kondisi uji (ID fiktif → 404/409, WhatsApp tak terhubung, sesi RADIUS kosong, secret
  sudah ada, pelanggan/karyawan punya riwayat).
- `lb_router_update` dengan AI key tanpa `VIEW_DEVICE_CREDENTIALS`: secret RADIUS tetap tersimpan.

### Diketahui

- Blast WhatsApp, tagihan manual, dan hapus tagihan tidak punya tool khusus.
- Tool daftar pelanggan, tagihan, dan sesi RADIUS belum berpaginasi (backend tidak menyediakannya); gunakan filter.

### Catatan

Versi 0.1.0–0.1.2 di PyPI berisi 134 tool yang belum diverifikasi terhadap backend; lebih dari 25 di antaranya gagal atau
merusak data seperti diuraikan di atas. Gunakan 0.2.0.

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
