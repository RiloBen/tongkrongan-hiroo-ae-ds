# Product Requirements Document (PRD) — AI Engineering (`PRD_AE.md`)

**ID Tim Capstone:** A26-CS011 (Asah 2026 led by Dicoding supported by GoTo)  
**Mitra UMKM:** Tongkrongan Hiroo (Kuliner F&B — Owner: Faiz)  
**Dokumen Acuan Tim:** [team_project_plan.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/context/team_project_plan.md) & [checklist_tech_stack_worksheet_capstone.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/context/checklist_tech_stack_worksheet_capstone.md)  
**Versi:** 1.0 (Selaras Serah Terima Data `DS_CAPSTONE` & Codebase `tongkrongan-hiroo-pos`)  
**Tanggal:** 30 November 2026  

---

## 1. Ringkasan Eksekutif & Batasan Ruang Lingkup

Dokumen ini adalah **Product Requirements Document (PRD) khusus jalur AI Engineering (AE)** untuk proyek *Sistem Manajemen Pesanan, Keuangan, dan Stok Barang Berbasis Web pada Tongkrongan Hiroo*. Sesuai instruksi pada [team_project_plan.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/context/team_project_plan.md), dokumen ini hanya mengatur **fitur yang dibangun oleh AI Engineer** — mencakup pengembangan **Model Prediksi ML (Predictive AI)**, **Fitur Generative AI (Insight & Rekomendasi Bundling)**, **REST API Serving (FastAPI)**, serta **kontrak integrasinya ke Backend Express & Dashboard Owner**.

### 1.1 Masalah yang Diselesaikan oleh Fitur AI
Berdasarkan wawancara pemilik UMKM, pencatatan transaksi manual Tongkrongan Hiroo rawan tercecer pada jam ramai (terutama malam minggu *live music*, dengan selisih kas lisan sekitar Rp600.000/malam yang belum terverifikasi data). Setelah transaksi mulai tercatat rapi oleh sistem POS dan diolah oleh Data Science (DS), Owner membutuhkan dukungan keputusan cepat di luar jam operasional kasir untuk:
1. Memperkirakan kebutuhan porsi per menu pada hari-hari berikutnya (*demand forecasting* / tren menu populer) guna membantu persiapan stok.
2. Membaca ringkasan kondisi penjualan tanpa harus menganalisis tabel mentah secara manual.
3. Mendapatkan ide promo *bundling* terukur untuk menggerakkan menu yang lambat laku (*slow-moving*) bersama menu populer (*hero*), tanpa mengarang angka atau melanggar batasan data usaha.

### 1.2 Pembagian Peran AI Engineer (Kerja Paralel)
| Sub-Role | Fokus Tanggung Jawab | Keluaran Utama |
|---|---|---|
| **AE-1: Predictive AI (ML Engineer)** | *Preprocessing*, *feature engineering* anti-leakage, pelatihan & komparasi minimal 2 model vs *baseline*, evaluasi metrik uji, ekspor artefak model & modul inferensi terstruktur. | Model terlatih (`.joblib`/modul prediksi) + JSON prediksi porsi per menu (`menu_forecasts`) + tabel perbandingan model untuk `README.md`. |
| **AE-2: Generative AI & Integration Lead** | Integrasi API LLM *proprietary* (Gemini API + fallback), *prompt engineering*, *guardrails* angka & non-HPP, layanan REST API **FastAPI** gabungan AE (`ae_api`) yang *stateless*, serta integrasi ke Express & React Dashboard Owner. | Endpoint FastAPI (`/ai/forecast`, `/ai/insights`, `/ai/bundling`, `/ai/ask`), dokumentasi Swagger/OpenAPI, kontrak JSON, dan konektor ke `tongkrongan-hiroo-pos`. |

### 1.3 Batasan Keras & Hal di Luar Ruang Lingkup (*Out of Scope*)
1. **Isolasi dari Jalur Kasir:** Fitur ML dan Gen AI **bukan** fitur kasir, **hanya** untuk peran `owner`, dan kegagalan/latensi layanan AI **dilarang keras** memengaruhi transaksi kasir (`orders`, `payments`, `shifts`).
2. **Status *Read-Only* Direktori DS:** Folder `DS_CAPSTONE/` dan `hiroo_ds_capstone/` berstatus *read-only* bagi AE. Seluruh kode ML, Gen AI, dan `ae_api` ditempatkan di folder kerja AE terpisah.
3. **Kejujuran Sumber Data:** Data bawaan dari `DS_CAPSTONE` saat ini berstatus sintetis (`data_source = "synthetic_csv"` atau `"synthetic_db"`, `is_synthetic = true`). AI dilarang mengklaim hasil analisis/prediksi sebagai kinerja bisnis nyata Hiroo.
4. **Larangan Klaim HPP / Margin / Laba Bersih:** Database `tongkrongan_hiroo_pos` tidak memiliki tabel bahan baku, resep (BOM), maupun HPP/COGS. Semua rekomendasi promo dan bundling **hanya** menggunakan harga jual resmi (`menus.price` dalam IDR) dan volume penjualan (`units_sold`).
5. **Di Luar Lingkup Proyek Tim:** Pemantauan stok bahan baku jarak jauh, manajemen stok/rekap gudang bulanan, sistem antrean otomatis, manajemen meja, pencatatan pengeluaran operasional, integrasi pembayaran QRIS otomatis, integrasi POS pihak ketiga, dan penggunaan data pribadi pelanggan.

---

## 2. Pemetaan Sumber Data & Insight dari Tim Data Science (`DS_CAPSTONE`)

Berdasarkan serah terima terbaru di [DS_CAPSTONE/README.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/README.md), tim DS telah mengganti dataset publik Kaggle lama dengan **dataset sintetis POS-native** yang strukturnya 100% selaras dengan backup MySQL `tongkrongan_hiroo_pos` (`2026-11-21`).

### 2.1 Kondisi & Statistik Data Serah Terima DS Saat Ini
- **Katalog Menu (`DS_CAPSTONE/data/catalog/menus.csv`):** `13` menu awal (`id = 1..13`, `code = KOP-01..MAK-02`), `4` kategori (`Kopi`, `Non-Kopi`, `Cemilan`, `Makanan`), rentang harga `Rp5.000`–`Rp25.000` (`IDR`).
- **Periode Data Demo (`DS_CAPSTONE/data/demo/metadata.json`):** `2026-08-01` s/d `2026-11-29` (`121` hari), `seed=42`, `4.558` order input → `4.304` order valid terbayar (`254` order `cancelled`/`pending_payment` disaring).
- **Ringkasan KPI Demo (`DS_CAPSTONE/outputs/demo/kpi_reference.json`):**
  - Total pemasukan sintetis: `Rp127.112.000` (`8.012` unit terjual, `AOV = Rp29.533,46`).
  - Rincian bayar (`payment_reference.csv`): `cash` (`2.374` transaksi / `Rp70.285.000`) dan `qris` (`1.930` transaksi / `Rp56.827.000`).
  - Top menu demo (`menu_reference.csv`): `Es Kopi Susu Hiroo` (`1.314` unit / `Rp23.652.000`); volume terendah: `Nasi Ayam Katsu Sambal` (`333` unit / `Rp8.325.000`) dan `Mie Goreng Spesial Hiroo` (`371` unit).
- **Layanan Live DS API (`DS_CAPSTONE/ds_api/`):** FastAPI berjalan di `http://127.0.0.1:8000` dengan autentikasi header `x-service-key` (`DS_API_KEY`) dan 3 mode (`demo_csv`, `demo_db`, `actual_db`):
  - `GET /analytics/dashboard?start_date=...&end_date=...`
  - `GET /analytics/daily-report?business_date=...`
  - `GET /analytics/menu-daily?start_date=...&end_date=...`

### 2.2 File Masukan Resmi untuk AI Engineering
| Jalur AE | Sumber Statis (Mode CSV Demo) | Sumber Live (Mode DB Demo / Aktual) | Field Kunci yang Tersedia |
|---|---|---|---|
| **Predictive AI (AE-1)** | `outputs/demo/menu_daily_reference.csv` (`1.573` baris), `data/demo/events.csv`, `data/demo/metadata.json` | `GET /analytics/menu-daily` + query metadata katalog `menus` | `date`, `menu_id`, `name`, `category`, `units_sold`, `revenue`, `data_source`, `is_live_music` |
| **Generative AI (AE-2)** | `outputs/demo/kpi_reference.json`, `daily_reference.csv`, `menu_reference.csv`, `payment_reference.csv` | `GET /analytics/dashboard` (+ output JSON dari AE-1) | `kpi`, `daily`, `menus`, `payments`, `quality`, `period`, `data_source`, `is_synthetic`, `has_data` |

### 2.3 Aturan Metodologi & Kepatuhan Data DS yang Wajib Dipatuhi AE
Mengacu pada [DATA_DICTIONARY.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/docs/DATA_DICTIONARY.md) dan [METODOLOGI.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/docs/METODOLOGI.md):
1. **Gunakan `menu_id` sebagai kunci stabil:** Jangan menjadikan nama menu sebagai *primary key* karena nama dapat berubah oleh Owner. Jangan meng-*hardcode* jumlah menu tetap `13` (desain harus tetap berjalan dinamis jika tim FS menambah menu atau menyinkronkan katalog lengkap).
2. **Penanganan `is_live_music = null`:** Pada mode database (`demo_db` / `actual_db`), tabel `events` belum tersedia di skema MySQL POS sehingga `is_live_music` bernilai `null`. Nilai `null` berarti **tidak diketahui** dan **tidak boleh dianggap `0`**. Pipeline ML harus menangani nilai `null` secara eksplisit (misal kategori `"unknown"` atau fallback fitur kalender `day_of_week`).
3. **Arti *zero-fill* pada `menu_daily_reference.csv`:** Nilai `units_sold = 0` hanya menandakan tidak ada order valid pada rentang query, bukan bukti kafe buka atau menu tersedia. Saat terhubung ke DB POS nyata nanti, wajib perhatikan `menus.is_active = 1`, `menus.is_available = 1`, dan tanggal operasional dari `shifts.business_date`.
4. **Anti-Leakage Keras:** Dilarang menggunakan `revenue` hari target (maupun agregat global masa depan) sebagai fitur untuk memprediksi `units_sold` hari target. Semua fitur *lag*, *rolling*, dan statistik agregat hanya boleh dihitung dari data historis masa lalu (`shift(1)` / sebelum *cutoff*).
5. **Validasi Kondisi Kosong & Error:** Jika `has_data = false`, kembalikan respons informatif tanpa mengarang angka; jika koneksi ke DS API gagal (`503`), kembalikan pesan status layanan tidak tersedia — jangan diam-diam mengganti data nyata dengan dummy.

---

## 3. Arsitektur & Keselarasan dengan Codebase `tongkrongan-hiroo-pos`

### 3.1 Kondisi Codebase Fullstack Saat Ini
Berdasarkan audit repositori `tongkrongan-hiroo-pos/`:
- **Frontend (`client/`):** React `19` + Vite `8` + TypeScript + Tailwind CSS `4` di `http://localhost:3000`. Vite mem-proxy `/api` dan `/uploads` ke backend Express (`http://localhost:4000`). Panel Owner sudah memiliki tab `laporan` (`OwnerReportsView.tsx`) dan lapisan HTTP terpusat di [client/src/lib/api.ts](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo-pos/client/src/lib/api.ts).
- **Backend (`server/`):** Node.js ESM + Express `4.21` di `http://localhost:4000`, autentikasi JWT `httpOnly` cookie (`hiroo_token`, 12 jam) dengan `requireAuth` & `requireRole('owner')` di [auth.js](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo-pos/server/src/middleware/auth.js). Format respons standar Express: `{ "success": true, "data": ... }` atau `{ "success": false, "message": "..." }`.
- **Database (`database/`):** MySQL 8 (`tongkrongan_hiroo_pos`) dengan 7 tabel (`roles`, `users`, `menus`, `shifts`, `orders`, `order_items`, `payments`). Belum ada tabel khusus AI (`ai_forecasts` / `ai_insights`). Kategori menu pada `menus.category` menggunakan `ENUM('Kopi', 'Non-Kopi', 'Makanan', 'Cemilan')`.
- **Catatan Status Branch FS:** Branch `main` saat ini baru memuat modul `auth` & `health`, sementara modul `shifts/orders/payments` berada di `origin/dwi/shift-orders-payment` dan modul `menus/reports/users` berada di `origin/ilham/modul-menu-laporan`. Oleh karena itu, integrasi AI dirancang **terpisah (*decoupled*)** melalui proxy Express (`/api/ai/*`) mengikuti pola [express-analytics.mjs](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/examples/express-analytics.mjs), tanpa mengganggu kode transaksi kasir.

### 3.2 Topologi Layanan End-to-End
```text
[React Client :3000 (OwnerReportsView)]
        │  (cookie httpOnly hiroo_token)
        ▼
[Express Backend :4000] ──► requireAuth + requireRole('owner') + validasi input
   ├──► /api/analytics/*  ──(x-service-key)──► [DS FastAPI :8000 (DS_CAPSTONE/ds_api)]
   └──► /api/ai/*         ──(x-service-key)──► [AE FastAPI :8001 (ae_api: ML + Gen AI)]
                                                   ├── 1. Ambil data agregat/harian dari DS API (atau outputs/demo)
                                                   ├── 2. Inferensi Model ML (AE-1)
                                                   └── 3. LLM Gemini + Guardrails + Fallback (AE-2)
```

> **Keputusan Arsitektur Kunci:** Layanan **ML (AE-1)** dan **Gen AI (AE-2)** digabung dalam **1 aplikasi FastAPI (`ae_api`)** di port `8001` (atau host online gratis bersama saat *deploy*) agar tim Fullstack cukup mengonfigurasi satu `AE_API_URL` + satu `AE_API_KEY` dan mengurangi kegagalan jaringan antar-servis.

### 3.3 Pemisahan Service DS vs AE dan Modul Internal `AE_CAPSTONE` (Panduan Praktis)
Arsitektur di atas menerapkan kombinasi **2 service terpisah untuk lintas tim (DS vs AE)** dan **1 service modular untuk internal AE (ML + Gen AI)** yang diletakkan di folder paket baru `tongkrongan-hiroo/AE_CAPSTONE/` (sejajar dengan `DS_CAPSTONE/`):

1. **DS (`ds_api`, port `8000`) vs AE (`ae_api`, port `8001`) = 2 Service FastAPI Berbeda (*Separation of Concerns*):**
   - **`ds_api`** ([DS_CAPSTONE/ds_api/](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/ds_api)) berfokus pada audit, wrangling, dan agregasi data transaksi (`pandas>=2.2,<3`, koneksi MySQL/CSV) di endpoint `/analytics/*`.
   - **`ae_api`** berfokus pada inferensi model ML (`scikit-learn`/`joblib`) dan pemanggilan API LLM eksternal (Gemini API) di endpoint `/ai/*`.
   - **Manfaatnya:** Folder `DS_CAPSTONE/` tetap *read-only*, versi library Python DS dan AE tidak saling bentrok, serta tercipta **isolasi kegagalan (*fault isolation*)** — jika API Gemini lambat/limit atau modul ML bermasalah, endpoint analitik DS (`/analytics/*`) tetap hidup normal.

2. **ML (`AE-1`) vs Gen AI (`AE-2`) di dalam `ae_api` = 1 Service, Beda Modul/Router (*Modular Monolith*):**
   - Memecah ML dan Gen AI menjadi 2 server terpisah lagi (total 3 server Python) akan menyulitkan *free-tier hosting* (boros kuota deploy/RAM, menambah latensi jaringan antar-servis, dan memaksa Express mengelola lebih banyak URL/API key).
   - Sebagai gantinya, kode `AE-1` dan `AE-2` dipisah ke file/modul berbeda dalam `AE_CAPSTONE/` lalu disatukan di `ae_api/main.py` lewat `app.include_router(...)`:
     ```text
     AE_CAPSTONE/
     ├── README.md                  # Wajib Main Quest (masalah, sumber, perbandingan model, cara run)
     ├── vercel.json                # Konfigurasi routing Vercel Serverless ke api/index.py (Mode 1)
     ├── requirements.txt           # Runtime Vercel RAMPING (<250 MB unzipped, Mode 1 demo_csv)
     ├── requirements-ml.txt        # Runtime Server Python/Docker Mode 2 (.joblib live + scikit-learn)
     ├── requirements-train.txt     # Library training/EDA lokal/Colab (matplotlib, jupyterlab, pytest, dll.)
     ├── .env.example               # Template AE_API_KEY, AE_RUNTIME_MODE, GEMINI_API_KEY, DS_API_URL
     ├── api/
     │   └── index.py               # Entrypoint Vercel Serverless (ekspor `app` dari ae_api.main)
     ├── data/demo_snapshot/        # Snapshot CSV/JSON demo mandiri AE (diprioritaskan pada Mode 1)
     ├── contracts/                 # Contoh JSON kontrak AE-1 -> AE-2
     ├── training/                  # Wilayah AE-1: preprocessing, komparasi model, export .joblib & JSON
     ├── models/                    # forecast_latest.json (Mode 1) & best_forecast_model.joblib (Mode 2)
     ├── ae_api/
     │   ├── main.py                # Entrypoint FastAPI + load model sesuai AE_RUNTIME_MODE
     │   ├── core/
     │   │   ├── config.py          # Baca .env & mode runtime (demo_csv vs actual_db)
     │   │   └── security.py        # Validasi header x-service-key (secrets.compare_digest)
     │   ├── schemas/               # Kontrak input/output Pydantic (Swagger /docs otomatis)
     │   ├── routers/
     │   │   ├── forecast.py        # Router endpoint milik AE-1 (/ai/forecast)
     │   │   └── genai.py           # Router endpoint milik AE-2 (/ai/insights, /ai/bundling, /ai/ask)
     │   └── services/
     │       ├── ds_client.py       # Ambil data DS (payload body, ds_api /dashboard & /menu-daily, atau demo_snapshot)
     │       ├── ml_service.py      # Switch 2-mode: json_artifact (demo_csv) vs lazy-import .joblib (actual_db)
     │       └── genai_service.py   # Topic guardrail, date parser, Gemini, guardrail diskon, fallback (AE-2)
     └── tests/                     # Pengujian guardrail, fallback, & endpoint Mode 1 + Mode 2
     ```
   - Dengan pola **router tipis + logika di `services/` + kontrak di `schemas/`**, `AE-1` dan `AE-2` dapat bekerja paralel di file berbeda tanpa konflik Git.

3. **Backend Express sebagai Pintu Masuk Tunggal (*API Gateway / BFF Pattern*):**
   - Frontend React (`:3000`) **tidak pernah** menghubungi `ds_api` (`:8000`), `ae_api` (`:8001`), maupun Gemini API secara langsung. Seluruh permintaan lewat Express (`:4000`) agar role `owner` tervalidasi di server dan seluruh kredensial (`DS_API_KEY`, `AE_API_KEY`, `GEMINI_API_KEY`) tetap aman di backend.

### 3.4 Arsitektur Deployment 2-Mode (Vercel Demo `< 250 MB` vs Server Production `.joblib`)
Sistem AE dirancang menggunakan **sakelar tunggal `AE_RUNTIME_MODE`** agar tetap kompatibel dengan batas gratis Vercel pada Mode Demo, sekaligus mampu menjalankan inferensi `.joblib` secara langsung pada Mode Production:

| Aspek Deployment | Mode 1: Demo Statis (`demo_csv` — Vercel-Safe) | Mode 2: Production (`actual_db` — Server Python/Docker) |
|---|---|---|
| **1. Ukuran Bundle & Dependensi** | Memakai `requirements.txt` ramping (`~37.8 MB` *unzipped*, lolos batas **`250 MB`** Vercel karena **tanpa** import `scikit-learn`/`pandas`/`numpy`/`joblib`). | Memakai `requirements-ml.txt` (`scikit-learn`, `pandas`, `numpy`, `joblib`) via *lazy import* di `ml_service.py` pada host Python/Docker tanpa batas `250 MB`. |
| **2. Sumber Prediksi ML & Data** | Membaca `models/forecast_latest.json` (`model_mode: "json_artifact"`) dan snapshot `AE_CAPSTONE/data/demo_snapshot/`. | Memuat `models/best_forecast_model.joblib` (`model_mode: "joblib"`), menarik historis dari `GET /analytics/menu-daily` & `GET /analytics/dashboard` di DS API (`503` jika DS/DB mati). |
| **3. Timeout Request & *Cold Start*** | Default `GEMINI_TIMEOUT_SEC=6.0` detik agar tersisa buffer sebelum batas **`10` detik** Vercel Free/Hobby; mendukung `analytics_payload` opsional untuk menghindari 2× *cold start*. | Dapat mengonfigurasi `GEMINI_TIMEOUT_SEC` lebih longgar sesuai server host (tanpa batas `10` detik Vercel). |
| **4. Entrypoint & Database Cloud** | Vercel memanggil `api/index.py` + `vercel.json`; mode `demo_csv` membaca file ter-bundle; riwayat chat Owner disimpan di `localStorage` browser. | Dijalankan dengan `uvicorn ae_api.main:app` (atau ASGI setara); DS API terhubung *read-only* ke DB POS cloud, sementara riwayat chat tetap dikelola frontend/Express. |

### 3.5 Kebijakan Repositori Saat Ini & Syarat Konsolidasi ke `tongkrongan-hiroo-pos/` (Opsional Akhir Proyek)
- **Keputusan Saat Ini (Tidak Digabungkan):** Selama pengembangan, `DS_CAPSTONE/` dan `AE_CAPSTONE/` tetap berada di repositori `tongkrongan-hiroo/` (terpisah dari `tongkrongan-hiroo-pos/`) dan terhubung via HTTPS REST API (`x-service-key`). Hal ini menjaga batas wewenang branch tim FS, menghindari pemeliharaan ganda, dan mencegah bentrok versi dependensi (seperti `pandas>=2.2,<3` pada `DS_CAPSTONE`).
- **4 Syarat Wajib Jika Suatu Saat Harus Digabung ke `tongkrongan-hiroo-pos/` (mis. saat finalisasi Minggu 5 jika dibutuhkan 1 repo tunggal):**
  1. Letakkan di folder terpisah (mis. `services/ds_api/` dan `services/ae_api/`), **jangan** dicampur ke dalam `server/` (Express) atau `client/` (React).
  2. Di Vercel tetap buat **Project terpisah per Root Directory** (`client/`, `server/`, `services/ds_api/`, `services/ae_api/`) — **jangan** dijadikan 1 Serverless Function Python gabungan agar tidak menembus batas `250 MB` dan tidak bentrok versi `pandas` (serta gunakan *Ignored Build Step* agar perubahan Python tidak memicu re-build React/Express).
  3. Perbarui `.gitignore` di `tongkrongan-hiroo-pos/` supaya `.venv/`, `__pycache__/`, dan `.env` Python tidak pernah ikut ter-commit.
  4. Lakukan penggabungan **hanya sekali di akhir setelah semua modul stabil (*freeze*)** agar tidak ada kode yang diedit di dua tempat berbeda.

---

## 4. Kesesuaian Checklist Tech Stack Asah 2026 (`context/checklist_tech_stack_worksheet_capstone.md`)

### 4.1 Main Quest (Wajib — Target Status `TRUE` 100%)
| No | Kriteria Main Quest Gen AI / AE | Pemenuhan dalam Sistem | Penanggung Jawab |
|---|---|---|---|
| **MQ-1** | Menjelaskan permasalahan yang diselesaikan oleh model di `README.md`. | Dokumentasikan masalah selisih pencatatan & kebutuhan estimasi stok/strategi promo Owner Tongkrongan Hiroo. | AE-1 & AE-2 |
| **MQ-2** | Membangun model AI yang disesuaikan dengan keadaan data dari tim DS. | Model prediksi dilatih pada `DS_CAPSTONE/outputs/demo/menu_daily_reference.csv` (+ `events.csv`) dengan `menu_id`, `IDR`, dan label `is_synthetic`. | AE-1 |
| **MQ-3** | Menerapkan tahapan *preprocessing* data sebelum digunakan model AI. | Parsing tanggal, pengurutan kronologis per `menu_id`, pembuatan fitur *lag*/*rolling* anti-leakage (`shift(1)`), penanganan `is_live_music = null`, dan validasi tipe/skala. | AE-1 |
| **MQ-4** | Mencantumkan sumber setiap dataset, API, library, atau data yang digunakan di `README.md`. | Daftar lengkap: `DS_CAPSTONE` (data sintetis POS-native), Google Gemini API (atau provider LLM terpilih), `scikit-learn`/`pandas`/`fastapi`/`uvicorn`/`google-genai`. | AE-1 & AE-2 |
| **MQ-5** | Membangun fitur tambahan Generative AI yang memanfaatkan API model *proprietary* (ChatGPT, Gemini, dll). | Endpoint Gen AI **wajib memanggil API LLM nyata** (mis. Gemini API) dengan *structured JSON output*; template statis hanya dipakai sebagai *fallback* saat API gagal/limit. | AE-2 |
| **MQ-6** | Membandingkan minimal 2 model atau konfigurasi dengan metrik yang sama, menuliskan tabel perbandingan & alasan pemilihan model terbaik di `README.md`. | Evaluasi minimal 2 model ML (mis. Ridge Regression vs Random Forest / LightGBM / Gradient Boosting) + *baseline* 7-day moving average memakai MAE, RMSE, dan WAPE pada split kronologis. | AE-1 |
| **MQ-7** | Bekerja sama dengan tim Fullstack mengembangkan REST API menggunakan FastAPI atau Flask untuk *serving* model AI secara online bagi backend aplikasi. | Service `ae_api` berbasis **FastAPI**, terhubung dengan `server/` Express via `/api/ai/*` (`x-service-key`), dan di-deploy online agar dapat diakses backend FS. | AE-2 + FS |

### 4.2 Side Quest yang Dipilih & Realistis (Nilai Tambah)
Berdasarkan lingkup `team_project_plan.md` dan checklist Side Quest di worksheet:
- **SQ-1 (Kontrak & Dokumentasi API):** Kontrak API disepakati bersama DS & FS sebelum integrasi; dokumentasi interaktif otomatis tersedia di Swagger UI (`/docs`) & OpenAPI FastAPI.
- **SQ-2 (Prompt Terstruktur & Keandalan LLM):** System prompt terstruktur (*few-shot* / skema JSON ketat), validasi input invalid (`400`/`422`), penanganan timeout/kuota API LLM (`fallback_template` + status terlabel jelas).
- **SQ-3 (*Single-Turn Chat* & *Out-of-Context Guardrail*):** Mengadaptasi pola *single-turn chat* + 2 *skill chips* (`Ringkasan menu dan tren` & `Saran promo`) untuk menolak pertanyaan di luar konteks operasional usaha secara sopan sebelum memanggil LLM, disertai bukti pengujian minimal **10 pertanyaan di luar konteks** di `AE_CAPSTONE/README.md`.
- **SQ-4 (Arsitektur Aman & Persistensi Riwayat):** Layanan Gen AI diakses lewat Backend Express (bukan langsung dari React); riwayat percakapan Owner disimpan persisten di `localStorage` browser sebagai struktur siap-migrasi ke DB cloud melalui Express.
- **Di Luar Prioritas MVP (Opsional Lanjutan jika waktu tersisa):** Sistem RAG (ChromaDB/FAISS + embedding), klasifikasi sentimen ulasan pelanggan, dan integrasi WhatsApp/Telegram tidak menjadi syarat utama karena tidak tercantum pada alur Dashboard Owner di `team_project_plan.md`.

---

## 5. Persyaratan Fungsional (Functional Requirements)

### 5.1 Modul Predictive AI (`AE-1`)
- **FR-AE-01 — *Data Loading & Preprocessing*:** Sistem mampu membaca `menu_daily_reference.csv` + `events.csv` (atau respons `GET /analytics/menu-daily`) serta menangani nilai `is_live_music = null` tanpa mengonversinya menjadi `0` secara diam-diam.
- **FR-AE-02 — Pembuatan Fitur Anti-Leakage:** Fitur kalender (`day_of_week`, `is_weekend`, `month`) dan fitur historis (`lag_1`, `lag_7`, `lag_14`, `rolling_mean_7`, `rolling_mean_14`) wajib dihitung per `menu_id` dengan *shift* minimal 1 hari ke belakang dan pemisahan data latih/uji secara kronologis (*time-based split*, bukan acak).
- **FR-AE-03 — Komparasi Model & Evaluasi Terukur:** Melatih dan membandingkan minimal 2 model/konfigurasi terhadap *baseline* sederhana (mis. *7-day moving average*) dengan metrik `MAE (porsi)`, `RMSE (porsi)`, dan `WAPE (%)` pada data uji yang disisihkan.
- **FR-AE-04 — Inferensi Multi-Hari Dinamis:** Menyediakan fungsi/endpoint prediksi permintaan `N` hari ke depan (`N = 1..14`, default `7`) untuk seluruh menu aktif atau berdasarkan `menu_id`. Nilai prediksi wajib `>= 0.0`, bertipe numerik Python standar (tanpa `NaN`/`Infinity`), dan total multi-hari dihitung dari penjumlahan angka mentah sebelum pembulatan tampilan.
- **FR-AE-05 — Validasi Kunci Menu Ketat:** Lookup `menu_id` atau `menu_code` wajib menolak tipe `boolean` (`True`/`False`) dan mengembalikan HTTP `404`/`422` jika ID tidak ditemukan.

### 5.2 Modul Generative AI (`AE-2` — *Single-Turn Chat* Terkurasi)
- **FR-AE-06 — Ringkasan Insight Penjualan (`ringkasan_tren` & `omzet_harian`):** Berdasarkan data agregasi DS (`kpi`, `daily`, `menus`, dan `payments` dari `payment_reference.csv` / `DS_CAPSTONE`) serta hasil prediksi AE-1 untuk rentang tanggal tertentu, sistem menyediakan:
  - **`ringkasan_tren` (via `/ai/insights` atau `/ai/ask`):** Narasi terstruktur berbahasa Indonesia berisi performa periode (`total_revenue` IDR, `total_transactions`, `average_order_value`, `units_sold`), konteks metode pembayaran (`cash`/Tunai vs `qris`), sorotan menu populer (historis & prediksi 7 hari), menu lambat laku (*slow-moving*), pola hari ramai/sepi, serta catatan keterbatasan data (`is_synthetic`, tanpa HPP).
  - **`omzet_harian` (via `/ai/ask`):** Ringkasan singkat omzet, jumlah transaksi, serta komposisi metode pembayaran (`Tunai` vs `QRIS`) periode terpilih berdasarkan `kpi` dan `payments` / `payment_reference` dari DS (dijawab deterministik dari data DS tanpa perhitungan ulang oleh LLM).
- **FR-AE-07 — Rekomendasi Promo Diskon *Bundling* (`saran_promo` via `/ai/bundling` atau `/ai/ask`):** Berdasarkan menu populer (`hero`) dan menu lambat laku (`slow_moving`) dari katalog aktif (`13` menu `DS_CAPSTONE`/DB POS atau daftar menu terkini) serta konteks pembayaran `payments` (`cash` vs `qris`), sistem menghasilkan 1–3 rekomendasi paket *bundling* yang memuat `bundle_title`, `paired_items` (`menu_id`, `menu_name`, `official_price_idr`), `normal_price_idr`, `promo_price_idr`, `discount_amount_idr`, `discount_pct`, target hari promo, `fs_category_4enum` (`Kopi | Non-Kopi | Makanan | Cemilan`), dan alasan bisnis singkat.
- **FR-AE-08 — Aturan "LLM Dilarang Berhitung" & *Guardrails* Diskon Ketat:**
  - Seluruh kalkulasi angka dasar (ranking top/slow menu, `normal_price_idr`, `promo_price_idr`, total prediksi porsi) dihitung secara deterministik di Python sebelum/sesudah pemanggilan LLM.
  - Validator pasca-LLM wajib memastikan seluruh syarat berikut terpenuhi:
    1. **Batas Persentase Diskon:** Maksimal **`15%`** dari `normal_price_idr` (`0 < discount_pct <= 15.0`).
    2. **Batas Nominal Diskon:** Potongan harga maksimal **`Rp4.000`** per paket (`1 <= normal_price_idr - promo_price_idr <= 4000`).
    3. **Batas Bawah Harga Paket:** **`promo_price_idr >= harga_hot_item_idr + 5000`** (dengan *Hot Item* adalah menu populer/*hero* dalam pasangan paket).
    4. **Validitas Katalog & Bahasa:** Semua `menu_id` benar-benar ada di katalog `DS_CAPSTONE`/POS, angka narasi cocok dengan sumber, dan bebas kata/klaim terlarang (`HPP`, `COGS`, `margin`, `laba bersih`).
- **FR-AE-08B — *Single-Turn Chat*, *Topic Guardrail*, & *Date Parser* (`/ai/ask`):**
  - **Cakupan Topik Aktif:** `/ai/ask` melayani 3 kelompok intent analitik: `ringkasan_tren`, `saran_promo`, dan `omzet_harian` (mencakup pertanyaan omzet maupun rincian metode bayar **Tunai vs QRIS**, menggunakan `skill` chip atau deteksi niat pertanyaan).
  - **Dukungan Topik Tunai/QRIS & Pengalihan Selisih Kas / Shift:** Pertanyaan mengenai rincian pembayaran **Tunai vs QRIS** (`qris`, `tunai`, `cash`, `metode pembayaran`) dijawab menggunakan data `payments` dari `ds_api` / `analytics_payload` atau referensi agregat `payment_reference.csv` pada mode CSV demo. Sebaliknya, topik **`selisih_kas` dan rekap tutup `shift`** tidak dilayani oleh LLM (karena data tabel `shifts` belum tersedia di `ds_api`), sehingga sistem merespons cepat secara deterministik (`llm_called: false`, `status: "redirected_to_dashboard"`) mengarahkan Owner ke Rekap Shift di halaman Laporan Owner.
  - ***Out-of-Context Guardrail*:** Pertanyaan di luar operasional Tongkrongan Hiroo (mis. resep rahasia, cuaca, topik umum) ditolak sopan sebelum memanggil Gemini (`llm_called: false`, `status: "rejected_out_of_scope"`).
  - ***Date Parser* Deterministik:** Frasa periode seperti `"hari ini"`, `"kemarin"`, atau `"7 hari terakhir"` maupun tanggal eksplisit dipetakan ke `start_date`/`end_date` zona waktu `Asia/Jakarta` (WIB) di Python. Jika pertanyaan menyebut tanggal kalender yang tidak valid (mis. `"31-02-2026"`), sistem menolak dengan pesan sopan tanpa memanggil Gemini (`llm_called: false`). Jika tidak menyebut periode, sistem menggunakan **periode *default* otomatis berbasis `ref_date`** (`max_date` dataset saat mode `demo_csv`, atau hari ini WIB saat `actual_db`: hari terakhir untuk `omzet_harian`, dan `30` hari terakhir untuk `ringkasan_tren`/`saran_promo`).
- **FR-AE-09 — Pemrosesan *Stateless*, Proteksi Spam UI, & *Fallback* Per-Topik (Vercel-Safe):**
  - Layanan `ae_api` bekerja secara **stateless** (tanpa cache in-memory dan tanpa *cooldown* di backend). Pertanyaan dari `/ai/ask` diteruskan langsung melalui field `question_focus` (`owner_question`) ke Gemini pada intent `ringkasan_tren` dan `saran_promo`, sehingga setiap pertanyaan dijawab sesuai fokusnya seperti antarmuka chatbot pada umumnya. Untuk mencegah klik ganda saat menunggu respons, tombol kirim pada UI dinonaktifkan selama status *loading*, sedangkan riwayat percakapan disimpan di **`localStorage` browser** (siap dimigrasikan ke tabel database riwayat chat POS lewat Express).
  - Pemanggilan API LLM menggunakan model cepat (mis. Gemini seri `Flash`) dengan **timeout maksimal `6` detik** agar masih tersisa ~3–4 detik sebelum batas timeout Vercel `10` detik. Jika timeout, error jaringan, atau kuota habis (`429`), sistem otomatis mengembalikan HTTP `200` terstruktur dengan `"generation_mode": "fallback_template"` yang **sesuai dengan topik aslinya** (`omzet_harian` → template omzet, `ringkasan_tren` → template ringkasan, `saran_promo` → template bundling — tidak saling menimpa).

### 5.3 Modul Serving & Integrasi Fullstack (`AE-2` + `FS`)
- **FR-AE-10 — REST API FastAPI dengan Auth & OpenAPI:** Semua endpoint AE berada di bawah FastAPI (`/docs` aktif) dengan entrypoint Vercel `api/index.py` + `vercel.json`, wajib memvalidasi header `x-service-key` menggunakan `secrets.compare_digest`, serta menolak akses tanpa key valid (`401`).
- **FR-AE-11 — Proxy Express Khusus Owner & Riwayat Chat:** Backend `tongkrongan-hiroo-pos/server` menyediakan route `/api/ai/*` yang dilindungi `requireAuth` + `requireRole('owner')`, meneruskan ke FastAPI AE (dapat menyertakan `analytics_payload` hasil DS agar terhindar dari 2× *cold start* Vercel), mendukung penyimpanan riwayat hasil Gen AI ke DB cloud bila tersedia, dan membungkus respons ke format standar Express `{ success, data }` / `{ success, message }`.

---

## 6. Kontrak Data & Spesifikasi API (`snake_case` Standar)

Seluruh komunikasi internal (`AE-1 -> AE-2`) dan eksternal (`ae_api -> Express -> React`) wajib memakai kunci JSON **`snake_case` bahasa Inggris** (tidak menggunakan nama kolom tampilan seperti `'Estimasi Porsi Terjual'`).

### 6.1 Kontrak Internal: Output AE-1 (ML) $\rightarrow$ Input AE-2 (Gen AI)
```json
{
  "contract_version": "1.0",
  "generated_at": "2026-11-30T00:30:00+07:00",
  "data_source": "synthetic_csv",
  "is_synthetic": true,
  "model_meta": {
    "model_name": "Ridge Regression",
    "model_version": "v1.0-ds-native",
    "forecast_horizon_days": 7,
    "evaluation_metrics": {
      "mae_units": 1.85,
      "rmse_units": 2.40,
      "wape_pct": 14.2
    }
  },
  "menu_forecasts": [
    {
      "menu_id": 1,
      "menu_code": "KOP-01",
      "menu_name": "Es Kopi Susu Hiroo",
      "category": "Kopi",
      "official_price_idr": 18000,
      "predicted_total_units": 82.4,
      "daily_predictions": [
        {
          "date": "2026-11-30",
          "day_name": "Monday",
          "is_weekend": false,
          "is_live_music": null,
          "predicted_units": 11.4
        }
      ]
    }
  ]
}
```

### 6.2 Kontrak Endpoint FastAPI AE (`ae_api`, Port `8001`)
1. **`GET /health`** *(publik, tanpa service key)*
   - Respons `200`: `{ "status": "ok", "model_loaded": true, "model_mode": "json_artifact", "llm_configured": true }` *(nilai `model_mode`: `"json_artifact"` pada Mode 1 `demo_csv`, `"joblib"` pada Mode 2 `actual_db`, atau `"contract_stub"` / `"joblib_unavailable"` jika artefak belum tersedia)*
2. **`GET /ai/forecast?horizon_days=7&menu_id=1`** *(header `x-service-key`)*
   - Parameter opsional `menu_id` (integer positif, tolak `bool`) dan `horizon_days` (`1..14`, default `7`).
   - Mengembalikan payload kontrak §6.1 yang difilter/disesuaikan.
3. **`POST /ai/insights`** *(header `x-service-key`)*
   - Body JSON: `{ "start_date": "2026-11-01", "end_date": "2026-11-29", "question_focus": null, "analytics_payload": null }` *(field `question_focus` & `analytics_payload` opsional; jika `analytics_payload` dikirim oleh Express dari hasil DS/DB, `ae_api` melewati panggilan HTTP ke `ds_api` untuk menghindari 2× *cold start* Vercel)*
   - Respons `200`:
     ```json
     {
       "contract_version": "1.0",
       "generated_at": "2026-11-30T00:35:00+07:00",
       "period": { "start_date": "2026-11-01", "end_date": "2026-11-29" },
       "data_source": "synthetic_csv",
       "is_synthetic": true,
       "has_data": true,
       "generation_mode": "llm_gemini",
       "data_disclaimer": "Analisis menggunakan data sintetis demo (bukan transaksi aktual Hiroo). Tanpa perhitungan HPP/margin.",
       "executive_summary": "...",
       "highlights": {
         "top_menus": [{ "menu_id": 1, "menu_name": "Es Kopi Susu Hiroo", "units_sold": 1314, "revenue_idr": 23652000 }],
         "slow_menus": [{ "menu_id": 13, "menu_name": "Nasi Ayam Katsu Sambal", "units_sold": 333, "revenue_idr": 8325000 }],
         "forecast_top_next_7d": [{ "menu_id": 1, "menu_name": "Es Kopi Susu Hiroo", "predicted_units": 82.4 }]
       },
       "payments": [],
       "payment_reference": {
         "period": { "start_date": "2026-08-01", "end_date": "2026-11-29" },
         "payments": [
           { "method": "cash", "revenue": 70285000.0, "transactions": 2374, "data_source": "synthetic_csv" },
           { "method": "qris", "revenue": 56827000.0, "transactions": 1930, "data_source": "synthetic_csv" }
         ]
       },
       "operational_notes": ["..."],
       "fallback_reason": null
     }
     ```
4. **`POST /ai/bundling`** *(header `x-service-key`)*
   - Body JSON: `{ "start_date": "2026-11-01", "end_date": "2026-11-29", "max_bundles": 2, "question_focus": null, "analytics_payload": null }` *(field `question_focus` & `analytics_payload` opsional sama seperti `/ai/insights`)*
   - Respons `200`:
     ```json
     {
       "contract_version": "1.0",
       "generated_at": "2026-11-30T00:35:10+07:00",
       "data_source": "synthetic_csv",
       "is_synthetic": true,
       "generation_mode": "llm_gemini",
       "data_disclaimer": "Rekomendasi promo dihitung berdasarkan harga jual resmi dan data sintetis, tanpa klaim HPP/margin.",
       "promo_bundling_recommendations": [
         {
           "bundle_title": "Paket Hemat Kopi & Katsu",
           "target_days": ["Monday", "Wednesday"],
           "paired_items": [
             { "menu_id": 1, "menu_name": "Es Kopi Susu Hiroo", "official_price_idr": 18000, "role": "hero" },
             { "menu_id": 13, "menu_name": "Nasi Ayam Katsu Sambal", "official_price_idr": 25000, "role": "slow_moving" }
           ],
           "normal_price_idr": 43000,
           "promo_price_idr": 39000,
           "discount_amount_idr": 4000,
           "discount_pct": 9.3,
           "fs_category_4enum": "Makanan",
           "strategic_rationale": "..."
         }
       ],
       "payments": [],
       "payment_reference": null,
       "fallback_reason": null
     }
     ```
5. **`POST /ai/ask`** *(header `x-service-key` — Endpoint Single-Turn Chat)*
   - Body JSON: `{ "question": "Berapa omzet hari ini?", "skill": null, "start_date": null, "end_date": null, "analytics_payload": null }`
     - `skill` opsional: `null | "ringkasan_tren" | "saran_promo"`
     - `start_date`/`end_date` opsional (`null` secara default karena panel chat tidak memiliki kotak tanggal; hanya dipakai jika dikirim dari filter halaman Laporan utama, jika `null` dan pertanyaan tidak menyebut periode maka memakai default `ref_date` sesuai `FR-AE-08B`)
   - Respons `200`:
     ```json
     {
       "contract_version": "1.0",
       "generated_at": "2026-11-30T11:00:00+07:00",
       "status": "answered",
       "intent": "omzet_harian",
       "period": { "start_date": "2026-11-29", "end_date": "2026-11-29" },
       "period_resolution_note": "Periode diambil dari kata 'hari ini' (2026-11-29 WIB).",
       "data_source": "synthetic_csv",
       "is_synthetic": true,
       "has_data": true,
       "llm_called": false,
       "generation_mode": "deterministic_data",
       "answer_paragraphs": ["..."],
       "structured_data": { "kpi": {}, "payments": [] },
       "source_label": "Data sintetis - Template",
       "data_disclaimer": "Analisis menggunakan data sintetis demo (bukan transaksi aktual Hiroo). Tanpa perhitungan HPP/margin.",
       "fallback_reason": null
     }
     ```
     - Nilai `status`: `"answered"` | `"redirected_to_dashboard"` (khusus topik rekonsiliasi selisih kas / tutup shift) | `"rejected_out_of_scope"` (untuk pertanyaan di luar operasional Hiroo).
     - Nilai `intent`: `"ringkasan_tren"` | `"saran_promo"` | `"omzet_harian"` (mencakup rincian pembayaran Tunai/QRIS) | `"redirect_payment_or_shift"` | `"out_of_scope"`.
6. **Kode Error Baku FastAPI AE:**
   - `401`: `Invalid service key`
   - `422`: Input tidak valid (rentang tanggal terbalik/melebihi 367 hari, `horizon_days` di luar `1..14`, `menu_id` bukan integer positif / `bool`, maupun `question` dan `skill` sama-sama kosong pada `/ai/ask`)
   - `503`: Sumber data DS API / database tidak dapat diakses (tidak boleh diam-diam kembali ke data dummy saat mode `actual_db`)

---

## 7. Persyaratan Non-Fungsional (Keamanan, Keandalan, & Lingkungan Vercel)

1. **Keamanan Kredensial:** API Key LLM (`GEMINI_API_KEY`) dan `AE_API_KEY` disimpan di `.env` / Vercel Environment Variables (masuk `.gitignore`), tidak pernah dikirim ke frontend React, dan tidak boleh dicatat ke log maupun dokumen.
2. **Privasi Data:** Prompt yang dikirim ke API LLM **hanya boleh** berisi data agregat menu, harian, dan ringkasan metode pembayaran (`cash` vs `qris`). Dilarang mengirim nama pelanggan (`orders.customer_name`), akun kasir, password hash, atau nomor/nama rekening QRIS (`payments.qris_account_*`).
3. **Kinerja, Latensi, & Batas Timeout Vercel:** Endpoint `/ai/forecast` merespons `< 1` detik (model `.joblib` dimuat saat *startup*/*cold start* FastAPI). Pemanggilan LLM pada `/ai/insights`, `/ai/bundling`, dan `/ai/ask` memakai model cepat (seri `Flash`) dengan **timeout maksimal `6` detik** sebelum beralih ke *fallback*, sehingga tidak melebihi batas timeout Vercel (`10` detik pada free/hobby plan).
4. **Kompatibilitas Lingkungan & Pemisahan Mode Runtime (`requirements.txt` vs `requirements-ml.txt`):**
   - Pertahankan [requirements.txt](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/requirements.txt) tetap ramping (`< 250 MB` *unzipped*) untuk **Mode 1 (`demo_csv` + `models/forecast_latest.json` di Vercel)** tanpa mengimpor `scikit-learn`/`pandas`/`numpy`/`joblib`.
   - Sediakan [requirements-ml.txt](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/requirements-ml.txt) (`scikit-learn`, `pandas`, `numpy`, `joblib`, `uvicorn`) untuk **Mode 2 (`actual_db` + `models/best_forecast_model.joblib` via *lazy import*)** pada server Python/Docker dengan versi library yang selaras dengan `requirements-train.txt`.
5. **Persistensi Riwayat Chat & Database Cloud:** Karena layanan `ae_api` bersifat *stateless* di Vercel Serverless dan Serverless tidak dapat mengakses `localhost:3306`, riwayat percakapan Owner disimpan persisten di `localStorage` browser (struktur siap-migrasi ke tabel DB cloud melalui Express), sedangkan mode `demo_db`/`actual_db` pada DS/FS wajib memakai database MySQL/Postgres cloud online.
6. **Tampilan UI Owner (`tongkrongan-hiroo-pos/client`):**
   - Antarmuka Owner menggunakan **tampilan riwayat *chat-bubble* layaknya WhatsApp** yang persisten di sisi Frontend (`localStorage`, maks ~25–30 bubble terakhir + tombol *Bersihkan chat* + tombol kirim nonaktif saat *loading* untuk mencegah klik ganda), **tanpa menampilkan kotak kalender (`input[type="date"]`)** dan tanpa menampilkan banner/tag status cache di panel chat. Riwayat percakapan **tidak dikirim** ke backend maupun LLM agar pemrosesan tetap *stateless single-turn* dan hemat token.
   - Menyediakan placeholder/petunjuk singkat agar user menyertakan topik & periode, 2 *skill chips* (`Ringkasan menu dan tren`, `Saran promo`), penolakan/saran sopan tanpa memanggil LLM untuk rujukan ambigu (`"yang tadi"`, `"kenapa turun?"`), serta kontrol **Prediksi ML per menu & rentang hari** secara terpisah.
   - Setiap bubble jawaban bot wajib menyebutkan **periode yang terbaca secara eksplisit di awal balasan** (`period_resolution_note`), serta menampilkan **label metadata ringkas 3 bagian**: **`DD-MM-YYYY - Sumber data - Mode`** (contoh: `29-11-2026 - Data sintetis - AI`, `29-11-2026 - Data sintetis - Template`, atau `30-11-2026 - Data POS - AI`).
   - Seluruh komponen memakai gaya `.hiroo-card` POS (atas persetujuan tim FS, kelas `no-print` agar riwayat chat tidak tercetak ke laporan keuangan) serta tidak menampilkan tombol contoh topik selisih kas atau tutup shift pada panel chat.

---

## 8. Rencana Kerja & Rencana Pengujian (Minggu 2–5)

### 8.1 Jadwal Eksekusi Mengikuti `team_project_plan.md`
| Fase & Target | Fokus AE-1 (Model ML) | Fokus AE-2 (Gen AI & API) | Target Keluaran Bersama |
|---|---|---|---|
| **Minggu 2** *(Berjalan s/d 03/12)* | Eksplorasi `DS_CAPSTONE` (`menu_daily_reference.csv` + `events.csv`), preprocessing anti-leakage, latih baseline + ≥2 model `scikit-learn` ringan, siapkan 1 **contoh JSON output kontrak §6.1**. | Bangun struktur `AE_CAPSTONE/` (`ae_api`, `api/index.py`, `vercel.json`, `requirements.txt` <250 MB), konektor DS, `/ai/insights`, `/ai/bundling`, & `/ai/ask` (*topic guardrail*, *date parser*, guardrail diskon `<=15%` & `<=Rp4.000`, `fallback_template` per-topik), uji di `/docs`. | Kontrak JSON terkunci; endpoint Gen AI berjalan pada data demo + mock ML; guardrail, fallback, & kelayakan ukuran Vercel teruji awal. |
| **Minggu 3** *(04/12–10/12)* | Finalisasi model terbaik, simpan `.joblib` ringan + modul inferensi sesuai kontrak §6.1, tulis tabel komparasi metrik untuk `README.md`. | Hubungkan output aktual ML AE-1 + DS API / `analytics_payload` ke `/ai/insights`, `/ai/bundling`, dan `/ai/ask`; siapkan uji 10 pertanyaan *out-of-context* & uji deploy awal ke Vercel. | Pipeline **DS → ML → Gen AI** tersambung end-to-end dengan angka konsisten dan siap uji Vercel. |
| **Minggu 4** *(11/12–17/12)* | Uji regresi model pada kasus batas (menu baru, `is_live_music = null`, `has_data = false`). | Simpan riwayat chat persisten di `localStorage` (siap migrasi ke DB via Express `/api/ai/*`), proteksi tombol *loading*, integrasikan ke Dashboard Owner `tongkrongan-hiroo-pos`, deploy semua service ke Vercel. | Fitur Prediksi, Chat Single-Turn, Ringkasan Insight, & Saran Bundling aktif online di Vercel (Dashboard Owner); terisolasi dari kasir. |
| **Minggu 5** *(18/12+)* | Finalisasi dokumentasi model & `README.md` (masalah, preprocessing, sumber, evaluasi). | Uji skenario lengkap di Vercel bersama FS & DS, catat hasil uji 10 pertanyaan *out-of-context* di `README.md`, demo ke Owner (Faiz), kumpulkan feedback & perbaiki bug. | MVP final siap dinilai terhadap checklist Main Quest & Side Quest. |

### 8.2 Skenario Uji Wajib (Acceptance Criteria)
1. **Uji Prediksi ML:** Memilih menu (mis. `menu_id=1`) dengan rentang `7` hari → hasil selalu `7` baris tanggal berurutan, nilai `>= 0`, tidak `NaN`, dan total 7 hari sama persis dengan jumlah prediksi harian mentah. Input `menu_id=true` ditolak `422` dan `menu_id=999` ditolak `404`; Mode 2 (`actual_db`) memuat `best_forecast_model.joblib` via `GET /analytics/menu-daily` dan mengembalikan `503` jika DS API tidak tersedia.
2. **Uji Akurasi Angka Gen AI & Omzet:** Membandingkan `revenue`, `units_sold`, menu populer, dan menu lambat laku pada output `/ai/insights` maupun `/ai/ask` (`omzet_harian`) terhadap `DS_CAPSTONE/outputs/demo/kpi_reference.json` dan `menu_reference.csv` → tidak ada angka fiktif.
3. **Uji Guardrail Diskon Bundling:** Memastikan setiap rekomendasi pada `/ai/bundling` dan `/ai/ask` (`saran_promo`) memenuhi `discount_pct <= 15.0`, `discount_amount_idr <= 4000`, `promo_price_idr >= harga_hot_item_idr + 5000`, tidak menyebut `HPP`/`margin`/`laba bersih`, dan memakai `fs_category_4enum` yang valid di `menus.category`.
4. **Uji *Topic Guardrail* (Minimal 10 Pertanyaan *Out-of-Context* + Pengalihan & Pembayaran):** Mengirim ≥10 pertanyaan di luar operasional Hiroo ke `/ai/ask` → seluruhnya ditolak sopan dengan `status: "rejected_out_of_scope"` dan `llm_called: false`; mengirim pertanyaan soal `Tunai vs QRIS` → dijawab (`status: "answered"`) menggunakan data `payments` / `payment_reference`; mengirim pertanyaan soal `selisih kas` atau `tutup shift` → mengembalikan `status: "redirected_to_dashboard"` dan `llm_called: false` tanpa memanggil Gemini.
5. **Uji Kegagalan, Timeout 6s, & Fallback Per-Topik (*Chaos Test*):** Memutus koneksi/mengosongkan `GEMINI_API_KEY` atau memicu timeout `> 6` detik → `/ai/insights`, `/ai/bundling`, dan `/ai/ask` mengembalikan `generation_mode: "fallback_template"` sesuai topiknya masing-masing sebelum batas `10` detik Vercel (`504`), sementara halaman kasir POS tetap berfungsi 100% normal.
6. **Uji Hak Akses & Cookie Lintas Deployment:** Mengakses `/api/ai/*` pada Express dengan akun `cashier` → ditolak `403 Forbidden`; dengan akun `owner` → `200 OK` (termasuk setelah deploy Vercel).
7. **Uji Pemrosesan *Stateless*, Fokus Pertanyaan, & Ukuran Bundle Vercel:** Mengirim dua pertanyaan berbeda pada intent & periode yang sama ke `/ai/ask` → keduanya diproses segar sesuai `owner_question` masing-masing tanpa tertimpa cache lama, dan deployment `ae_api` di Vercel lolos batas ukuran `< 250 MB`.
