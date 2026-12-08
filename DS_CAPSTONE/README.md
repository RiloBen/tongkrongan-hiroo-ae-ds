# Hiroo POS — Data Science & Analytics API

Ruang lingkup: business understanding, data sintetis, data wrangling, EDA, validasi KPI, serah terima data AE, dan API analitik. Tidak berisi model ML/Gen AI atau frontend React. Semua transaksi bawaan **sintetis**, tidak mewakili pendapatan, permintaan, atau perilaku pelanggan Hiroo. Katalog 13 menu berasal dari seed backup MySQL `hiroo_pos_backup_2026-11-21.sql`; bukan verifikasi menu terkini. Tidak menyertakan backup pengguna/password hash. Sesuaikan katalog bersama FS jika skema berubah. Foto menu berbeda dengan seed database; ID, nama, harga mengikuti database supaya join konsisten.

## 1. Struktur

- `data/catalog/menus.csv`: seed katalog database.
- `data/demo/`: CSV menus, orders, order_items, payments, shifts, events, serta metadata generator.
- `src/generate_dummy.py`: generator reproducible, seed 42.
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

FS menyiapkan database operasional bersih yang tidak berisi dummy. Konfirmasi izin UMKM dan aturan keamanan. Ubah konfigurasi `DS_DATA_SOURCE=actual_db`, `DB_NAME` dan kredensial read-only ke database tersebut, restart layanan. Tidak ada migrasi/penyalinan dummy ke data nyata. Endpoint Express dan format JSON tetap sama. Saat ada transaksi nyata, KPI dihitung ulang saat request berikutnya. Jika tidak ada transaksi, hasil nol dan `has_data=false`; jika koneksi gagal, API 503, bukan fallback ke dummy. `is_synthetic=false` adalah label berdasarkan konfigurasi sumber, bukan bukti autentisitas setiap baris. Pisahkan lingkungan secara administratif.

Jika FS migrasi ke Supabase, konversi database dan backend FS terlebih dahulu. Loader PostgreSQL opsional ada (`DB_ENGINE=postgres`, port, host, user, database, SSL mode sesuai provider); kontrak kolom harus tetap sama. Seeder hanya MySQL. Driver dan koneksi PostgreSQL/MySQL cloud belum diuji. Jangan upload dump MySQL langsung ke Supabase atau menganggap migrasi sudah selesai.

## 6. Integrasi dengan Fullstack

Integrasi FastAPI dengan backend Express dan dashboard React
telah berhasil diuji secara lokal menggunakan repository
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