# Hiroo POS — Data Science & Analytics API

Ruang lingkup: business understanding, data sintetis, data wrangling, EDA, validasi KPI, serah terima data AE, dan API analitik. Tidak berisi model ML/Gen AI atau frontend React. Semua transaksi bawaan **sintetis**, tidak mewakili pendapatan, permintaan, atau perilaku pelanggan Hiroo. Katalog 14 menu berasal dari backup MySQL FS `hiroo_pos_backup_2026-12-6.sql` (ID 1–13 tetap, ID 14 Dimsum Mentai Rp25.000); bukan verifikasi menu terkini. Tidak menyertakan backup pengguna/password hash. Sesuaikan katalog bersama FS jika skema berubah. Foto menu berbeda dengan seed database; ID, nama, harga mengikuti database supaya join konsisten.

## 1. Struktur

- `data/catalog/menus.csv`: seed katalog database.
- `data/demo/`: CSV menus, orders, order_items, payments, shifts, events, empat tabel reservasi, serta metadata generator.
- `src/generate_dummy.py`: generator reproducible, seed 42.
- `src/reservations.py`: analitik reservasi terpisah dari KPI POS.
- `src/generate_reservations.py`: fixture reservasi sintetis (RNG terpisah).
- `src/pipeline.py`: audit, cleaning, rekonsiliasi, fitur, agregasi, export CSV/JSON.
- `src/seed_demo_db.py`: seed opsional MySQL demo, dengan pemeriksaan katalog dan database kosong; tidak untuk produksi.
- `notebooks/`: 01 business understanding (Faiz), 02 wrangling dan EDA (Fawwaz), 03 validasi bersama.
- `ds_api/`: FastAPI, router, dan loader CSV/database. Memakai fungsi pipeline yang sama.
- `outputs/demo/`: output yang bisa diteruskan ke FS dan AE.
- `tests/`: tes lokal, `examples/`: contoh integrasi Express.
- `docs/`: metodologi, kamus data, dan deployment.

## 2. Run di Windows PowerShell / VS Code

Buka terminal di folder yang berisi `src`, `ds_api`, `requirements.txt`.
Gunakan Python 3.11 atau 3.12 (direkomendasikan untuk kompatibilitas library). Jangan mengganti interpreter di tengah proses.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.generate_dummy
.\.venv\Scripts\python.exe -m src.pipeline
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m jupyter lab
```

## 3. Jalankan FastAPI (CSV demo)

```powershell
Copy-Item .env.example .env
```

Edit `.env`: `DS_DATA_SOURCE=demo_csv` dan ganti `DS_API_KEY` dengan secret lokal. Jalankan:

```powershell
.\.venv\Scripts\python.exe -m uvicorn ds_api.main:app --host 127.0.0.1 --port 8000
```

Buka `http://127.0.0.1:8000/docs` → GET `/analytics/dashboard` → Try it out. Isi start_date `2026-08-01`, end_date `2026-11-29`, header `x-service-key` sesuai `.env`. Hasil mengandung `data_source=synthetic_csv`, `is_synthetic=true`. CSV demo tidak menerima input transaksi website; untuk demo end-to-end gunakan database demo (bagian 4).

## 4. Demonstrasi website end-to-end

FS menyiapkan database terpisah bernama misalnya `tongkrongan_hiroo_pos_demo`, dengan skema MySQL yang sesuai, katalog seed dan user kasir uji ID 3. Gunakan kredensial uji, bukan user operasional. Pastikan semua tabel transaksi kosong. FS dan DS mengarah ke database demo yang sama. Set `.env` `DS_DATA_SOURCE=demo_db`, `DB_ENGINE=mysql`, `DB_NAME=..._demo` dan isi parameter koneksi. Gunakan akun baca-saja untuk API. Seed opsional memerlukan akun write sementara `DEMO_SEED_USER` dan `DEMO_SEED_PASSWORD` di environment/.env. Jangan menjalankan seed pada database asli, atau ketika ada request kasir aktif.

```powershell
.\.venv\Scripts\python.exe -m src.seed_demo_db --confirm-demo-only
.\.venv\Scripts\python.exe -m uvicorn ds_api.main:app --host 127.0.0.1 --port 8000
```


## 5. Setelah demo (jika aplikasi diterapkan)

FS menyiapkan database operasional bersih yang tidak berisi dummy. Konfirmasi izin UMKM dan aturan keamanan. Ubah konfigurasi `DS_DATA_SOURCE=actual_db`, `DB_NAME` dan kredensial read-only ke database tersebut, restart layanan. Tidak ada migrasi/penyalinan dummy ke data nyata. Endpoint lama dan field JSON lama dipertahankan; dashboard mempunyai tambahan `sales_scope` dan `reservations`. Saat ada transaksi nyata, KPI dihitung ulang saat request berikutnya. Jika tidak ada transaksi, hasil nol dan `has_data=false`; jika koneksi gagal, API 503, bukan fallback ke dummy. `is_synthetic=false` adalah label berdasarkan konfigurasi sumber, bukan bukti autentisitas setiap baris. Pisahkan lingkungan secara administratif.

Jika FS migrasi ke Supabase, konversi database dan backend FS terlebih dahulu. Loader PostgreSQL opsional ada (`DB_ENGINE=postgres`, port, host, user, database, SSL mode sesuai provider); kontrak kolom harus tetap sama. Seeder hanya MySQL. Driver dan koneksi PostgreSQL/MySQL cloud belum diuji. Jangan upload dump MySQL langsung ke Supabase atau menganggap migrasi sudah selesai.

## 6. Integrasi dengan Fullstack

Integrasi FastAPI dengan backend Express dan dashboard React
pernah berhasil diuji secara lokal pada versi katalog 13 menu menggunakan repository
tongkrongan-hiroo-pos.

Alur integrasi:
CSV sintetis → Pipeline Python → FastAPI → Express → React.

Dashboard menampilkan:
- Total pemasukan
- Jumlah transaksi
- Rata-rata nilai transaksi
- Jumlah unit terjual
- Rincian pembayaran tunai dan QRIS
- Grafik tren penjualan harian
- Menu terlaris
- Filter rentang tanggal

Konfigurasi layanan lokal:
- React: localhost:3000
- Express: localhost:4000
- FastAPI: localhost:8000
- MySQL: localhost:3306

Integrasi masih menggunakan mode demo_csv.
Perubahan pada repository Fullstack dilakukan secara lokal
dan belum di-push ke GitHub.

## 7. Dataset untuk AI Engineering

### Predictive AI

File yang digunakan:
- outputs/demo/menu_daily_reference.csv
- data/demo/events.csv
- data/demo/metadata.json

Dataset menggunakan katalog menu dari database POS.
Fitur is_live_music tersedia berdasarkan skenario sintetis.

Preprocessing khusus model, feature selection, training,
dan evaluasi menjadi tanggung jawab AI Engineering.

### Generative AI

File yang digunakan:
- outputs/demo/kpi_reference.json
- outputs/demo/daily_reference.csv
- outputs/demo/menu_reference.csv
- outputs/demo/payment_reference.csv

Output tersebut digunakan sebagai konteks pengembangan
insight dan rekomendasi penjualan.

Seluruh hasil analisis masih berbasis data sintetis
dan tidak mewakili kondisi penjualan aktual UMKM.

## 8. Revisi skema 6 Desember 2026 (v2.1)

- Katalog mengikuti database, bukan foto. ID, kode, nama, harga, dan kategori 13 menu lama tidak berubah. Tambahan Dimsum Mentai ID 14.
- `orders` menyertakan `service_type` dan `table_number`, `order_items` menyertakan `menu_name`. `payments` pada fixture hanya dibuat untuk order lunas, sesuai contoh order batal tanpa pembayaran di backup. Loader analitik memakai proyeksi kolom yang diperlukan, bukan seluruh tabel.
- Empat tabel reservasi baru: `reservations`, `reservation_items`, `reservation_transactions`, `reservation_status_history`. Loader membutuhkan tabel ini dalam mode DB; mode CSV membutuhkan file sintetis baru.
- KPI lama tetap **POS saja**, tidak otomatis menggabungkan reservasi. `reservations` pada dashboard dan endpoint baru `/analytics/reservations` menyajikan jumlah reservasi, completed sales (berdasarkan `reservation_date` dan status/balance saat request), penerimaan pembayaran, refund, serta arus kas bersih (berdasarkan tanggal `transaction_at`). DP + settlement tidak dihitung sebagai dua penjualan. Tidak menjumlahkan completed sales dengan cash flow. Konfirmasi aturan tanggal bisnis, refund, dan apakah order reservasi juga dicatat sebagai POS dengan FS sebelum menggabungkan KPI.
- `menu_daily_reference.csv` tetap 8 kolom, 14 × 121 = 1.694 baris; khusus POS, belum memasukkan item reservasi. Semua 14 menu diasumsikan tersedia sepanjang periode simulasi, bukan fakta histori. Dataset diregenerasi: angka dan pola berubah dari versi 13 menu. AE harus menilai ulang model/kecocokan ID dan melakukan retraining bila diperlukan.
- File baru `reservation_daily_reference.csv` adalah agregasi reservasi terpisah. `kpi_reference.json` memuat bagian `reservations` selain field lama. `data_quality_report.csv` dan `rejected_rows.csv` tetap audit POS; kualitas reservasi ada di `reservations.quality`.
- TestClient dan proyeksi backup offline diuji; MySQL/MariaDB live, PostgreSQL, website revisi, integrasi AE, dan hosting belum diuji. Tidak menyertakan dump SQL, hash password, nomor pelanggan asli, `.env` atau `.venv`.

## 9. Integrasi AE / satu repository

Letakkan folder `DS_CAPSTONE/` sejajar `AE_CAPSTONE/`. Satu repository tidak mengharuskan satu proses Python. Jalankan DS dari `DS_CAPSTONE` agar import lama tetap bekerja. Untuk layanan terpisah, AE memasang `DS_API_URL` dan `DS_API_KEY` di environment backend, lalu memanggil endpoint berikut dengan header `x-service-key`.

| Endpoint GET | Parameter | Pengguna |
|---|---|---|
| `/analytics/dashboard` | start_date, end_date | FS, Rilo |
| `/analytics/menu-daily` | start_date, end_date | Ilham, field `rows` menjadi DataFrame |
| `/analytics/daily-report` | business_date | FS |
| `/analytics/reservations` | start_date, end_date | FS/Rilo, tambahan opsional |
| `/health` | — | health check |

`examples/ae_client.py` berisi contoh pengambilan data melalui API (install requests atau gunakan httpx bawaan requirements; contoh ini menggunakan httpx). Untuk deployment API saja, gunakan `requirements-api.txt`; notebook dan training di lingkungan tersendiri. Jika ingin satu aplikasi FastAPI gabungan, perlu menyesuaikan import path, dependency, dan router AE bersama tim.
