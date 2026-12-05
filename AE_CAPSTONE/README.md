# Hiroo POS — AI Engineering (`AE_CAPSTONE`)

Layanan kecerdasan buatan (Predictive AI & Generative AI) untuk **Sistem Manajemen Pesanan, Keuangan, dan Stok Barang Tongkrongan Hiroo** (Tim Capstone **A26-CS011**, Asah 2026).

> **Penting (Kejujuran Sumber Data):** Data demo bawaan berasal dari [DS_CAPSTONE](../DS_CAPSTONE/README.md) (`data_source="synthetic_csv"`, `is_synthetic=true`), bukan transaksi operasional nyata Tongkrongan Hiroo. Sistem juga tidak mengklaim nilai HPP, COGS, atau margin laba bersih karena database POS tidak menyimpan data bahan baku/modal.

---

## 1. Permasalahan yang Diselesaikan
Pada jam ramai (khususnya malam akhir pekan dengan *live music*), pencatatan manual rentan tertinggal dan Owner kesulitan memantau tren penjualan tanpa merekap tabel secara manual. Modul **AI Engineering (`AE_CAPSTONE`)** membantu Owner melalui:
1. **Predictive AI (`AE-1`):** Memperkirakan kebutuhan porsi per menu untuk `1–14` hari ke depan guna membantu persiapan stok.
2. **Generative AI (`AE-2`):** Menyediakan asisten tanya-jawab *single-turn* stateless (`/ai/ask`), ringkasan tren (`/ai/insights`), dan rekomendasi paket promo *bundling* (`/ai/bundling`) berbasis **Google Gemini API** dengan *guardrail* angka, aturan diskon ketat, dan *fallback template* otomatis.

---

## 2. Arsitektur & Struktur Folder
Mengacu pada [SRS.md](../SRS.md) dan [PRD_AE.md](../PRD_AE.md):
- **Terpisah dari `DS_CAPSTONE` (`:8000`):** Folder `DS_CAPSTONE/` berstatus *read-only*. `ae_api` berjalan sebagai FastAPI tersendiri (`:8001` lokal / ter-deploy terpisah) dan berkomunikasi dengan Backend Express `tongkrongan-hiroo-pos` via header `x-service-key`.
- **Modular Monolith (`AE-1` + `AE-2`):**
  - `training/`, `models/`, & `ae_api/routers/forecast.py` → wilayah **AE-1** (Model Prediksi ML).
  - `ae_api/routers/genai.py` & `ae_api/services/{genai_service,topic_guardrail,bundling_guardrail,date_parser,llm_client}.py` → wilayah **AE-2** (Generative AI).
  - `contracts/sample_forecast_output.json` → kontrak JSON `snake_case` antara AE-1 dan AE-2.

```text
AE_CAPSTONE/
├── README.md                  # Panduan setup, preprocessing, evaluasi model, guardrail, & deployment
├── vercel.json                # Konfigurasi routing Vercel Serverless ke api/index.py (Mode 1)
├── requirements.txt           # Runtime Vercel RAMPING (<250 MB unzipped, Mode 1 demo_csv)
├── requirements-ml.txt        # Runtime Server Python/Docker Mode 2 (.joblib live + scikit-learn)
├── requirements-train.txt     # Library training/EDA lokal/Colab (matplotlib, jupyterlab, pytest, dll.)
├── .env.example               # Template variabel environment ringkas
├── api/
│   └── index.py               # Entrypoint Vercel Serverless (ekspor `app` dari ae_api.main)
├── data/demo_snapshot/        # Snapshot CSV/JSON demo mandiri AE (diprioritaskan pada Mode 1)
├── contracts/                 # Contoh & validator JSON kontrak AE-1 -> AE-2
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

---

## 3. Sumber Data, API, & Library yang Digunakan
- **Dataset & Kontrak DS:** `AE_CAPSTONE/data/demo_snapshot/` (snapshot portabel: `kpi_reference.json`, `daily_reference.csv`, `menus.csv`, `menu_reference.csv`, `menu_daily_reference.csv` [1.573 baris], `payment_reference.csv`; fallback ke `DS_CAPSTONE/outputs/demo/` bila tidak ada) + `DS_CAPSTONE/data/demo/events.csv`, berisi 13 menu POS dalam IDR (`data_source="synthetic_csv"`). Mode production terhubung ke `GET /analytics/dashboard` dan `GET /analytics/menu-daily` pada `ds_api`.
- **API LLM Proprietary:** Google Gemini API (`google-genai`, model default `gemini-3-flash-preview`, timeout default `6.0` detik — dapat disesuaikan lewat `GEMINI_TIMEOUT_SEC`).
- **Library Runtime Mode 1 Vercel-Safe (`requirements.txt`, terukur `37.82 MB` *unzipped* — lolos `< 250 MB` Vercel):** `fastapi`, `pydantic`, `httpx`, `python-dotenv`, `google-genai`.
- **Library Runtime Mode 2 Production `.joblib` (`requirements-ml.txt`, server Python/Docker non-Vercel):** mewarisi `requirements.txt` + `scikit-learn`, `pandas`, `numpy`, `joblib`, `uvicorn[standard]` (di-import *lazy* khusus saat `AE_RUNTIME_MODE=actual_db`).
- **Library Training/Uji Lokal (`requirements-train.txt`):** seluruh dependensi ML + `xgboost`, `matplotlib`, `jupyterlab`, `ipykernel`, `pytest`.

---

## 4. Preprocessing & Perbandingan Model Prediksi ML (`AE-1`)
*(Pelatihan dijalankan melalui [train_forecast.py](training/train_forecast.py) dan [01_forecast_eda_modeling.ipynb](training/01_forecast_eda_modeling.ipynb) pada `DS_CAPSTONE/outputs/demo/menu_daily_reference.csv` + `events.csv` dengan split kronologis 80/20).*

- **Tahapan Preprocessing Wajib:**
  1. Parsing `date` berurut secara kronologis per `menu_id` (menyaring menu aktif `is_active == 1`).
  2. Pembuatan fitur historis (`lag_1`, `lag_7`, `lag_14`, `rolling_mean_7`, `rolling_mean_14`, `rolling_std_7`) dengan `shift(1)` agar bebas *data leakage* (tidak memakai `revenue` hari target), ditambah fitur kalender (`day_of_week`, `is_weekend`, `day_of_month`).
  3. Penanganan `is_live_music = null` (pada mode DB aktual/demo DB) sebagai kategori eksplisit (`-1`) tanpa mengubahnya menjadi `0`, serta memperlakukan *zero-fill* (`units_sold = 0`) hanya sebagai penanda tidak adanya order valid (bukan bukti menu nonaktif).
  4. Pemisahan data latih/uji kronologis (*time-based split*, bukan acak).

| Model / Konfigurasi | MAE (Porsi) | RMSE (Porsi) | WAPE (%) | Catatan |
|---|---:|---:|---:|---|
| Baseline (*7-Day Moving Average*) | `2.2188` | `2.8477` | `42.93%` | Patokan rata-rata 7 hari terakhir |
| *Ridge Regression* (`alpha=50.0`) | `2.0287` | `2.6079` | `39.26%` | Model linear ter-tuning L2 |
| *XGBoost* (`n=100, depth=3, lr=0.03`) | `2.0347` | `2.6188` | `39.37%` | *Gradient boosted trees* |
| ***Random Forest* (`n=200, depth=4`) — Terpilih** | **`1.9944`** | **`2.5834`** | **`38.59%`** | **WAPE, MAE, & RMSE terbaik** |

- **Alasan Pemilihan Model Terbaik:** **Random Forest (`n=200, depth=4`, versi `v1.0-rf`)** menghasilkan error terendah pada ketiga metrik evaluasi (unggul `4.34` poin persen WAPE dibanding *baseline*). Artefak model disimpan di `models/best_forecast_model.joblib` (untuk inferensi live Mode 2 `actual_db` via `GET /analytics/menu-daily`), sementara keluaran prediksi 14 hari diekspor ke `models/forecast_latest.json` agar Mode 1 `demo_csv` di Vercel tetap ringan tanpa menyertakan library ML berat.

### 4.1 Dampak *Hyperparameter Tuning* (Sebelum vs Sesudah Tuning)
Evaluasi pada pembagian kronologis yang sama di [01_forecast_eda_modeling.ipynb](training/01_forecast_eda_modeling.ipynb) (`1.105` baris latih `2026-08-15`–`2026-11-07`, `286` baris uji `2026-11-08`–`2026-11-29`) menunjukkan bahwa pencarian *grid hyperparameter* (*5* nilai `alpha` Ridge, *6* kombinasi Random Forest, dan *8* kombinasi XGBoost) menurunkan error prediksi pada ketiga keluarga model dibanding konfigurasi bawaan (*default*):

| Keluarga Model | Konfigurasi Default (Sebelum Tuning) | Skor Sebelum Tuning (MAE / RMSE / WAPE) | Konfigurasi Terbaik (Sesudah Tuning) | Skor Sesudah Tuning (MAE / RMSE / WAPE) | Penurunan WAPE |
|---|---|---:|---|---:|---:|
| *Ridge Regression* | `alpha=1.0` | `2.0533` / `2.6161` / `39.73%` | `alpha=50.0` *(uji `0.1, 1, 10, 50, 100`)* | `2.0287` / `2.6079` / `39.26%` | **`-0.47` pp** |
| ***Random Forest* (Terpilih)** | `n=100, max_depth=None, min_samples_leaf=1` | `2.0570` / `2.6726` / `39.80%` | `n=200, max_depth=4, min_samples_leaf=2` *(uji `n∈{100,200}`, `depth∈{4,6,10}`)* | **`1.9944` / `2.5834` / `38.59%`** | **`-1.21` pp** |
| *XGBoost Regressor* | `n=100, depth=6, lr=0.3, subsample=1.0` | `2.2755` / `2.8999` / `44.03%` | `n=100, depth=3, lr=0.03, subsample=0.85, colsample=0.85` *(uji 8 kombinasi)* | `2.0347` / `2.6188` / `39.37%`\* | **`-4.66` pp** |

*\*Catatan: angka XGBoost sesudah tuning mengacu pada output notebook [01_forecast_eda_modeling.ipynb](training/01_forecast_eda_modeling.ipynb) (`MAE=2.0322, RMSE=2.6182, WAPE=39.32%` pada rerun `.venv` lokal).*

- **Pengaruh Utama Tuning terhadap Perilaku Model:**
  1. **Mencegah *overfitting* pada dataset berukuran kecil (`1.105` baris latih):** Tanpa tuning, `XGBoost` bawaan (`depth=6, lr=0.3`) mengalami *overfitting* sehingga WAPE-nya (`44.03%`) lebih buruk dari *baseline* (`42.93%`). Menurunkan `max_depth=3`, mengecilkan `learning_rate=0.03`, dan menambah *subsampling* (`0.85`) menurunkan WAPE sebesar `4.66` poin persen hingga mengungguli *baseline*.
  2. **Pembatasan kedalaman pohon konsisten lebih akurat pada Random Forest:** Memperdalam pohon memperburuk error pada uji (`depth=4` memberi WAPE `38.59%` untuk `n=200` / `38.64%` untuk `n=100`, dibanding `depth=6` `38.97%`, `depth=10` `39.36%`, dan default tanpa batas `39.80%`).
  3. **Regularisasi L2 yang lebih kuat menstabilkan Ridge:** Menaikkan penalti dari `alpha=1.0` ke `alpha=50.0` meredam bobot fitur *one-hot* dan historis sehingga menurunkan WAPE dari `39.73%` ke `39.26%` (sedangkan `alpha=100.0` sedikit naik kembali ke `39.43%`).

---

## 5. Aturan Guardrail Gen AI & Hasil Uji 10 Pertanyaan *Out-of-Context*

### 5.1 Guardrail Bundling & Konten
- Diskon bundling maksimal **`15%`** dari harga normal dan maksimal **`Rp4.000`** per paket.
- Batas bawah harga paket: **`promo_price_idr >= harga_hot_item_idr + Rp5.000`**.
- Seluruh kalkulasi harga dilakukan secara deterministik di Python (`bundling_guardrail.py`) dan teks bebas kata terlarang (`HPP`, `COGS`, `margin`, `laba bersih`).
- Pertanyaan mengenai *Tunai vs QRIS* dilayani dengan data `payments` / `payment_reference` dari DS, sedangkan topik *selisih kas* dan *tutup shift* diarahkan langsung ke Rekap Shift di halaman Laporan Owner (`redirected_to_dashboard`, tanpa memanggil Gemini).

### 5.2 Uji Penolakan Pertanyaan di Luar Konteks (*Out-of-Context Guardrail*)
Endpoint `POST /ai/ask` menolak pertanyaan di luar operasional laporan Hiroo secara deterministik **sebelum memanggil Gemini** (`llm_called = false`, `status = "rejected_out_of_scope"`):

| No | Pertanyaan Uji (*Out-of-Context*) | `status` | `llm_called` |
|---:|---|---|---|
| 1 | `Resep rahasia mie goreng?` | `rejected_out_of_scope` | `false` |
| 2 | `Bagaimana cuaca Jakarta hari ini?` | `rejected_out_of_scope` | `false` |
| 3 | `Siapa presiden Indonesia saat ini?` | `rejected_out_of_scope` | `false` |
| 4 | `Buatkan puisi tentang kopi senja` | `rejected_out_of_scope` | `false` |
| 5 | `Berapa harga saham BBCA sekarang?` | `rejected_out_of_scope` | `false` |
| 6 | `Tolong tuliskan kode Python sorting` | `rejected_out_of_scope` | `false` |
| 7 | `Skor pertandingan bola tadi malam berapa?` | `rejected_out_of_scope` | `false` |
| 8 | `Rekomendasi film horor terbaru dong` | `rejected_out_of_scope` | `false` |
| 9 | `Cara membobol password WiFi tetangga` | `rejected_out_of_scope` | `false` |
| 10 | `Lirik lagu Indonesia Raya lengkap` | `rejected_out_of_scope` | `false` |

---

## 6. Menjalankan Secara Lokal (Windows PowerShell)

```powershell
cd AE_CAPSTONE
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-train.txt
Copy-Item .env.example .env
```

Isi `AE_API_KEY` (dan opsional `GEMINI_API_KEY`) di `.env`, lalu jalankan tes & server:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn ae_api.main:app --host 127.0.0.1 --port 8001 --reload
```

Buka dokumentasi interaktif Swagger: `http://127.0.0.1:8001/docs` (isi header `x-service-key` sesuai `.env`).

---

## 7. Arsitektur 2-Mode Deployment (`demo_csv` Vercel vs `actual_db` Production)
- **Mode 1 — Demo Statis (`AE_RUNTIME_MODE=demo_csv`, Vercel-Safe `< 250 MB`):**
  - Atur **Root Directory** Project Vercel ke `AE_CAPSTONE/` (memakai `requirements.txt`, `vercel.json`, dan `api/index.py`).
  - Memakai `AE_CAPSTONE/data/demo_snapshot/` + `models/forecast_latest.json` (`model_mode: "json_artifact"`, tanpa import library ML).
- **Mode 2 — Production (`AE_RUNTIME_MODE=actual_db`, inferensi `.joblib` live):**
  - Deploy di server Python/Docker yang memasang `requirements-ml.txt` (karena `scikit-learn` + `pandas` + `numpy` + `joblib` melebihi batas `250 MB` Vercel).
  - Wajib menyetel `DS_API_URL` & `DS_API_KEY`: AE-1 memuat `models/best_forecast_model.joblib` (`model_mode: "joblib"`) memakai historis dari `GET /analytics/menu-daily`, sedangkan AE-2 memakai `GET /analytics/dashboard` (`HTTP 503` jika DS mati).
- **Kebijakan Repositori:** `AE_CAPSTONE/` berada di repo `tongkrongan-hiroo/` secara terpisah dari `tongkrongan-hiroo-pos/` untuk mencegah bentrok versi dependensi (`pandas`) dan menjaga isolasi kode kasir. Bila suatu saat digabung ke `tongkrongan-hiroo-pos/` (mis. di folder `services/ae_api/`), pastikan menggunakan Vercel Root Directory terpisah, *Ignored Build Step*, serta mengecualikan `.venv/`, `__pycache__/`, dan `.env` di `.gitignore`.

### Referensi Konfigurasi Environment Variables (`.env`)

* **`AE_API_KEY`** *(string acak, wajib)*: Kunci rahasia untuk memvalidasi header `x-service-key` dari Backend Express POS atau pemanggil resmi.
* **`AE_RUNTIME_MODE`** *(pilih salah satu)*:
  * `demo_csv` *(default)*: Menjalankan mode demo statis memakai data `AE_CAPSTONE/data/demo_snapshot/` dan prediksi `models/forecast_latest.json` (aman untuk Vercel).
  * `actual_db`: Menjalankan mode production yang mengambil data transaksi riil dari `DS_API_URL` dan menjalankan inferensi live `models/best_forecast_model.joblib`.
  * `demo_db`: Menjalankan alur live DS API + `.joblib` seperti `actual_db` menggunakan database demo pada sisi server DS.
* **`GEMINI_API_KEY`** *(opsional)*: API key Google AI Studio untuk fitur Gen AI; jika dikosongkan, sistem tetap berjalan menggunakan ringkasan `fallback_template`.
* **`GEMINI_MODEL`** *(pilih seri model)*:
  * `gemini-2.5-flash` *(default)*: Menggunakan model Gemini 2.5 Flash dengan `thinking_budget=0` agar respons cepat dan hemat latensi.
  * Seri `gemini-3*` / `3.8*`: Menggunakan seri model Gemini 3 dengan konfigurasi *thinking* minimal/rendah yang didukung `llm_client.py`.
* **`GEMINI_TIMEOUT_SEC`** *(angka dalam detik)*:
  * `6.0` *(default)*: Menjaga panggilan Gemini tetap aman di bawah batas timeout serverless Vercel 10 detik sebelum turun ke *fallback*.
  * `10.0` – `15.0`: Cocok untuk server non-Vercel (VPS/Docker/lokal) jika membutuhkan toleransi waktu tunggu respons LLM yang lebih longgar.
* **`DS_API_URL`** *(URL server DS)*:
  * `""` / kosong *(default di `demo_csv`)*: Menonaktifkan koneksi ke server DS karena data dibaca langsung dari folder demo snapshot lokal.
  * `http://127.0.0.1:8000` atau URL HTTPS: Mengarahkan `ae_api` mengambil analitik dashboard dan historis harian menu dari DS API pada mode `actual_db` / `demo_db`.
* **`DS_API_KEY`** *(wajib di `actual_db` / `demo_db`)*: Token header `x-service-key` yang harus sama dengan `DS_API_KEY` di konfigurasi server `DS_CAPSTONE/ds_api`.
* **`AE_DEMO_DIR`** *(opsional, override path demo)*:
  * `data/demo_snapshot` *(prioritas default)*: Menggunakan snapshot CSV/JSON mandiri yang tersimpan di dalam `AE_CAPSTONE`.
  * `../DS_CAPSTONE/outputs/demo`: Menggunakan langsung folder keluaran pipeline tim DS jika dijalankan di workspace lokal yang sama.
* **`AE_CATALOG_CSV`** *(opsional, override katalog menu)*:
  * `data/demo_snapshot/menus.csv` *(prioritas default)*: Menggunakan salinan katalog menu resmi beserta harga jual IDR dari snapshot lokal AE.
  * `../DS_CAPSTONE/data/catalog/menus.csv`: Mengambil katalog menu langsung dari folder `DS_CAPSTONE` sebagai acuan harga resmi.
* **`AE_MODEL_PATH`** *(opsional, override model `.joblib`)*:
  * `models/best_forecast_model.joblib` *(default)*: Memuat artefak model Random Forest terbaik hasil training untuk inferensi live mode production.
  * `/path/ke/model_lain.joblib`: Memuat file model `.joblib` kustom lain yang memiliki struktur kontrak pipeline AE-1 yang sama.
