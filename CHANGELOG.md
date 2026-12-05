# Changelog

## 0.2.0 — diselaraskan dengan LightBill `74af96e` (2026-12-02)

Diverifikasi terhadap `lightbill-app/src/app/api/**/route.ts` dan `src/lib/route-policy.ts`
(`scripts/sync_lightbill.py`). Perubahan yang memutus kompatibilitas ditandai **⚠**.

### Diperbaiki (sebelumnya gagal atau merusak data)
- `lb_router_sync`: POST → **GET** (bandingkan secret; tidak mengubah data). Tindak lanjut: `lb_router_sync_action`, `lb_router_delete_pppoe_secret` (baru).
- `lb_olt_discovery`: POST → **GET**.
- `lb_router_test`: kini `router_id` → `GET /api/routers/test?id=` (POST butuh host+username, sebelumnya selalu 400). ⚠
- `lb_router_update`, `lb_olt_update`: backend full-replace — sebelumnya mengosongkan VPN/tunnel/RADIUS, mereset `connectionMode`/`port`/`protocol`. Kini nilai lama disalin; update router RADIUS ditolak bila `radiusSecret` tak terbaca.
- `lb_staff_update`, `lb_template_update`: backend mewajibkan semua field — update parsial dulu selalu 400.
- `lb_expense_update` (tanggal ter-reset ke hari ini), `lb_mitra_edit` (komisi ter-reset 10%), `lb_odc_update`/`lb_odp_update` (field ter-null), `lb_package_update` (FUP terhapus): nilai lama disalin.
- `lb_invoice_generate`: `due_date` wajib (dulu selalu 400). ⚠
- `lb_chat_reply`: kirim `content`, bukan `message` (dulu selalu gagal).
- `lb_attendance_check_in`: `in`/`out`, bukan `masuk`/`pulang`. ⚠
- `lb_inventory_consumable_adjust`: `quantity_change` + `action` (dulu `quantity`, ditolak). ⚠
- `lb_inventory_device_create`: `serial_numbers: list[str]` (dulu `items: int`, selalu 400). ⚠
- `lb_inventory_return`: status `AVAILABLE`/`DAMAGED`/`IN_REPAIR`. ⚠
- `lb_inventory_install`: `customer_id` wajib, dukung `consumables`.
- `lb_inventory_borrow`: `device_ids: list[str]`. ⚠
- `lb_isolir_lookup`: parameter `query` (dulu `q`, diabaikan backend).
- `lb_backup_export`: `modules` berupa array (dulu string, selalu 400). ⚠
- `lb_hotspot_create_batch`: `name` & `profile_name` wajib; tambah `user_length`, `char_type`, `comment`, `mitra_id`. ⚠
- `lb_olt_ztp_create`: `vlan_id` wajib (1–4094); tambah `hotspot_vlan_id`, `hotspot_ssid`, `is_enabled`. ⚠
- `lb_ticket_create`: `message` wajib; kategori & prioritas sesuai backend. `lb_ticket_action`: tambah `note`.
- `lb_job_create`: `staff_id` wajib; tipe `install`/`repair`/`maintenance`; status `pending`/`in_progress`/`completed`/`cancelled`. ⚠
- `lb_hr_incentives`: `period` wajib (dulu selalu 400). ⚠
- `lb_olt_ont_create`: `onu_id`, `onu_type`, `vlan` wajib (dulu bisa terkirim tanpa itu → 400). ⚠
- Enum lain disesuaikan: `connection_mode` router, `vendor`/`connect_mode` OLT, tipe template, status pelanggan/tagihan, mode churn.

### Verifikasi
- `scripts/sync_lightbill.py`: method + path setiap tool ada di backend dan punya entri `route-policy.ts`.
- `scripts/live_check.py` terhadap LightBill lokal (seed demo): 136/136 tool terpanggil, 126 lulus; sisanya akibat kondisi uji
  dan satu bug backend (`DELETE /api/customers` → 500 karena foreign key bila pelanggan punya tagihan).

### Dihapus ⚠
- `lb_payment_gateway_set`, `lb_backup_restore`: aksi khusus owner, tidak pernah tersedia untuk key AI (`lib/auth.ts`).
- Parameter `charge_fee_to_customer` di `lb_tenant_update` (field payment, khusus owner).

### Diganti nama ⚠
- `lb_payment_gateway_settings` → `lb_tenant_settings`.

### Baru
- `lb_list_olts`, `lb_router_pppoe_traffic`, `lb_router_sync_action`, `lb_router_delete_pppoe_secret`.
- Filter pada daftar: pelanggan, tagihan, staf, tiket, job, inventaris, bahan, pengeluaran, absensi, chat.
- Izin LightBill (`route-policy.ts`) tertulis di deskripsi tiap tool; HTTP 403 memberi petunjuk `AI_API_PERMISSIONS`.

## 0.1.3
- Console script, read-only default + tingkat akses, annotations MCP, `_request` diperkeras (encode path, error HTTP, redaksi, https).
