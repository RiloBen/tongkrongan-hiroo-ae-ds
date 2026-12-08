# Kamus data dan kontrak output

| Tabel | Field analitik minimum | Grain |
|---|---|---|
| menus | id, name, category, price | satu menu |
| orders | id, business_date, total, status, created_at | satu order |
| order_items | id, order_id, menu_id, quantity, unit_price, subtotal | satu baris item |
| payments | id, order_id, method, status, amount_paid, change_amount | satu payment/order |
| shifts | id, cashier_id, business_date, opening_cash, expected_cash, actual_cash, difference, status (+ field operasional) | satu shift sintetis |
| events (CSV tambahan) | business_date, is_live_music, event_start, event_end, data_source | satu hari simulasi |

CSV demo juga menyimpan field wajib lainnya agar dapat di-seed ke schema MySQL backup (tidak menyimpan pengguna atau hash password). Tanggal ISO YYYY-MM-DD. Nominal IDR. Status `completed`/`processing` plus `paid` dan rekonsiliasi lulus adalah aturan KPI sementara; FS harus mengonfirmasi.

| Output | Isi |
|---|---|
| transactions_clean.csv | order_id, date, revenue, method, status, data_source; satu order valid |
| order_items_clean.csv | item_id (`id`), order_id, menu_id, quantity, unit_price, subtotal, nama, kategori, derived calendar features; sumber demo menurut folder/metadata |
| menu_daily_reference.csv | date, menu_id, name, category, units_sold, revenue, data_source, is_live_music; 1 baris per tanggal/menu |
| daily_reference.csv | date, revenue, transactions, units_sold, data_source |
| menu_reference.csv | menu_id, name, category, units_sold, revenue, data_source |
| payment_reference.csv | method, revenue, transactions, data_source |
| kpi_reference.json | respons dashboard: kpi, daily, menus, payments, period, quality, data_source, is_synthetic, has_data |
| data_quality_report.csv | audit kolom input; duplikasi ditampilkan per tabel dan diulang per field |
| rejected_rows.csv | table, row_id, order_id, reason; satu baris per temuan, bukan per order unik |

API mengembalikan `data_source` = synthetic_csv / synthetic_db / hiroo_actual_db. `quality` mencakup dataset yang dimuat, bukan hanya range pilihan. `has_data` berarti terdapat order valid pada periode tersebut. `is_live_music=null` berarti tidak diketahui; jangan anggap 0. Jangan gunakan `revenue` hari target sebagai fitur prediksi hari itu. Nama menu bisa berubah; gunakan menu_id sebagai kunci stabil. Jangan bandingkan ID seed antar-database sebelum katalog disepakati.
