# PENGAJUAN HAK KEKAYAAN INTELEKTUAL (HKI)
# DOKUMENTASI PROGRAM KOMPUTER

---

```text
[MASUKKAN LOGO APLIKASI / TONGKRONGAN HIROO]
```

**Asisten AI Bisnis Hiroo**  
*Layanan Kecerdasan Buatan Prediktif & Generatif untuk Sistem Manajemen Pesanan, Keuangan, dan Reservasi Berbasis Web pada Tongkrongan Hiroo*

---

**BUKU MANUAL**

**TIM PENGEMBANG**
- `[NAMA DOSEN PEMBIMBING / MENTOR]`
- `[NAMA LENGKAP ANDA]`

---

## DAFTAR ISI RINGKAS
1. **Bagian I — Tampilan UI**
   - Tab `Asisten AI` — Kondisi Awal & Status Layanan
   - Tab `Asisten AI` — Interaksi `Tanya Laporan Hiroo` & *Guardrails*
   - Tab `Asisten AI` — Interaksi `Perkiraan Kebutuhan Stok`
   - Tab `Asisten AI` — Penanganan *Fallback* & Status Offline
2. **Bagian II — Arsitektur, Dokumentasi API (Swagger UI), & Source Code (`AE_CAPSTONE`)**
   - Ringkasan Arsitektur 2-Mode & Teknologi
   - Ringkasan Evaluasi Model Machine Learning
   - Bukti Integrasi & Dokumentasi REST API (`Swagger UI`)
   - Entrypoint, Konfigurasi, & Keamanan
   - Skema Data & Kontrak API
   - API Routers
   - Layanan Inti, Inferensi ML, & Guardrails
   - Pipeline Pelatihan Model ML
3. **Bagian III — Tautan Layanan, Repositori, & Batas Kepemilikan HKI**

---

## BAGIAN I — TAMPILAN ANTARMUKA / UI

Asisten AI Bisnis Hiroo (`AE_CAPSTONE`) merupakan layanan REST API kecerdasan buatan berbasis FastAPI yang menyediakan fitur **Predictive AI** dan **Generative AI**. Tampilan antarmuka pengguna (UI) dari layanan ini diakses oleh pemilik usaha (`owner`) melalui tab khusus **`Asisten AI`** pada aplikasi web POS `tongkrongan-hiroo-pos`.

> **Catatan Kepemilikan:** Aplikasi web POS `tongkrongan-hiroo-pos` merupakan sistem klien terpisah yang telah didaftarkan HKI oleh tim Fullstack. Tangkapan layar pada Bagian I khusus menampilkan **tab `Asisten AI`** sebagai antarmuka pengguna yang menyajikan output layanan API `AE_CAPSTONE`.

### 1. Tab `Asisten AI` — Kondisi Awal & Status Layanan | Tampilan UI
Menampilkan antarmuka tab **`Asisten AI`** yang terhubung ke layanan AI, terdiri atas:
- **Header Status:** judul **`AI Asisten Bisnis Hiroo`**, penanda **`Mode Data Simulasi`** (ketika menggunakan data simulasi), dan indikator koneksi **`Terhubung`** / **`Sedang Offline`**.
- **Kolom Kiri (`Tanya Laporan Hiroo`):** empat tombol *Quick Prompts* (**`Omzet hari ini`**, **`Tunai & QRIS hari ini`**, **`Menu terlaris 30 hari`**, **`Menu paling sepi 30 hari`**), dua *Skill Chips* (**`Ringkasan penjualan`** dan **`Saran promo bundling`**), kolom input pertanyaan, tombol **`Tanya`**, dan tombol **`Bersihkan chat`**.
- **Kolom Kanan (`Perkiraan Kebutuhan Stok`):** daftar awal proyeksi kebutuhan porsi seluruh menu aktif dengan pilihan rentang **`7 Hari`** dan **`14 Hari`**.

```text
[SCREENSHOT TAB "Asisten AI" DALAM KONDISI AWAL]
```

---

### 2. Tab `Asisten AI` — Interaksi `Tanya Laporan Hiroo` | Tampilan UI
Menampilkan hasil respons layanan AI pada kolom percakapan *single-turn* dengan riwayat tersimpan di browser:
- Penggunaan *Skill Chip* **`Ringkasan penjualan`** / **`Saran promo bundling`** (narasi bisnis dari Google Gemini API sesuai aturan diskon bundling ketat maks `15%` / `Rp4.000` dan tanpa klaim HPP/margin).
- Jawaban deterministik untuk pertanyaan **Omzet & Tunai vs QRIS**.
- Bukti kerja **Guardrail Topik**: penolakan sopan pertanyaan di luar konteks bisnis serta pengalihan topik selisih kas/tutup shift ke halaman Laporan Owner.

```text
[SCREENSHOT HASIL CHAT: RINGKASAN / SARAN BUNDLING & CONTOH PENOLAKAN GUARDRAIL PADA TAB "Asisten AI"]
```

---

### 3. Tab `Asisten AI` — Interaksi `Perkiraan Kebutuhan Stok` | Tampilan UI
Menampilkan daftar menu yang diurutkan dari estimasi porsi tertinggi (rentang `7 Hari` / `14 Hari`) hasil model prediksi **Ridge Regression**, serta tampilan **Detail Harian Per Menu** saat salah satu menu diklik (tombol kembali **`Semua Menu`**, total periode, dan rincian harian per tanggal beserta penanda **`Akhir Pekan`**).

```text
[SCREENSHOT DAFTAR PREDIKSI STOK & DETAIL HARIAN PER MENU PADA TAB "Asisten AI"]
```

---

### 4. Tab `Asisten AI` — Penanganan *Fallback* & Status Offline | Tampilan UI
Menampilkan bukti isolasi layanan ketika API LLM mengalami gangguan/timeout (respons *fallback template* otomatis dengan keterangan *"Ringkasan dihitung otomatis dari data laporan."*) atau saat layanan AI tidak terjangkau (indikator **`Sedang Offline`** tanpa mengganggu fitur kasir POS).

```text
[SCREENSHOT KONDISI FALLBACK TEMPLATE / STATUS SEDANG OFFLINE PADA TAB "Asisten AI"]
```

---

## BAGIAN II — ARSITEKTUR, DOKUMENTASI API (SWAGGER UI), & SOURCE CODE (`AE_CAPSTONE`)

Berikut adalah dokumentasi arsitektur dan kode sumber inti yang **100% berasal dari repositori layanan `AE_CAPSTONE`** (tidak menyertakan kode sumber aplikasi klien `tongkrongan-hiroo-pos` milik tim Fullstack). Sistem menerapkan arsitektur **2-Mode Runtime**:
1. **Mode 1 (`demo_csv`):** mode demo statis ringan untuk deployment serverless menggunakan data snapshot lokal dan artefak prediksi JSON.
2. **Mode 2 (`actual_db` / `demo_db`):** mode produksi yang memuat model `.joblib` secara langsung (*live inference*) menggunakan data historis dari layanan Data Science API.

| Komponen | Teknologi | Deskripsi |
|---|---|---|
| **AI REST API & Guardrails (`ae_api`)** | Python, FastAPI, Pydantic, HTTPX, Google GenAI SDK | Layanan REST API *stateless* (`/health`, `/ai/forecast`, `/ai/insights`, `/ai/bundling`, `/ai/ask`), autentikasi `x-service-key`, *topic guardrail*, *date parser* WIB, *bundling guardrail*, dan *fallback template*. |
| **Predictive AI / ML (`training` & `ml_service`)** | Scikit-learn, XGBoost, Pandas, NumPy, Joblib | *Preprocessing* anti-leakage, komparasi 4 model (Baseline 7-Day MA, Ridge, XGBoost, Random Forest; **Ridge Regression terpilih**), serta serving ganda (artefak JSON & `.joblib`). |
| **Serverless Entrypoint & Kontrak** | Vercel Python Serverless, JSON Schema Validator | Konfigurasi deployment (`api/index.py`) dan validasi skema kontrak JSON `contracts/validate_forecast_contract.py`. |

### Ringkasan Evaluasi Model ML (`AE-1` — Sebelum & Sesudah Tuning)
*(Sebagai pengganti lampiran mentah berkas notebook `.ipynb`, berikut ringkasan hasil komparasi model pada split kronologis `80/20`)*:

| Model / Konfigurasi | MAE (Porsi) | RMSE (Porsi) | WAPE (%) | Catatan |
|---|---:|---:|---:|---|
| Baseline (*7-Day Moving Average*) | `2.3112` | `3.1831` | `45.05%` | Patokan rata-rata 7 hari terakhir |
| *Random Forest* (`n=200, depth=4`) | `2.2215` | `3.0492` | `43.31%` | *Ensemble* bagging pohon keputusan (sebelum tuning `45.52%`) |
| *XGBoost* (`n=100, depth=3, lr=0.03`) | `2.2149` | `3.0281` | `43.18%` | *Gradient boosted trees* (sebelum tuning `49.14%`) |
| ***Ridge Regression* (`alpha=10.0`) — Terpilih** | **`2.1674`** | **`2.9476`** | **`42.25%`** | **Error terendah di semua metrik (sebelum tuning `42.68%`)** |

---

### Bukti Integrasi & Dokumentasi REST API (`Swagger UI /docs`)

Sebagai layanan microservice mandiri berbasis FastAPI, `AE_CAPSTONE` menyediakan dokumentasi interaktif OpenAPI di endpoint `/docs` beserta bukti pengujian endpoint secara langsung:

1. **Halaman Utama Swagger UI (`/docs`) & Pemeriksaan Status (`GET /health`)**  
   Menampilkan daftar seluruh endpoint layanan (`GET /health`, `GET /ai/forecast`, `POST /ai/insights`, `POST /ai/bundling`, `POST /ai/ask`), mekanisme otorisasi header `x-service-key`, serta respons `GET /health` yang menunjukkan status server, mode model aktif (`json_artifact` pada Mode 1 atau `joblib` pada Mode 2), dan kesiapan konfigurasi LLM.
   ```text
   [SCREENSHOT HALAMAN SWAGGER UI (/docs) & RESPONS GET /health]
   ```

2. **Eksekusi Endpoint Predictive AI (`GET /ai/forecast`)**  
   Menampilkan contoh permintaan prediksi kebutuhan porsi per menu (`horizon_days = 7` atau `14`) melalui Swagger UI beserta respons JSON terstruktur (`contract_version`, `is_synthetic`, `model_meta` berisi metrik `MAE`/`RMSE`/`WAPE`, dan daftar `menu_forecasts`).
   ```text
   [SCREENSHOT TRY IT OUT & RESPONS JSON GET /ai/forecast DI SWAGGER UI]
   ```

3. **Eksekusi Endpoint Generative AI (`/ai/insights`, `/ai/bundling`, `/ai/ask`)**  
   Menampilkan contoh eksekusi endpoint Generative AI *stateless* (`POST /ai/insights`, `POST /ai/bundling`, dan `POST /ai/ask`), termasuk bukti kepatuhan guardrail diskon bundling (`<= 15%`, maks `Rp4.000`, `promo_price_idr >= harga_hot_item_idr + Rp5.000`) serta penolakan *out-of-context* deterministik (`status = "rejected_out_of_scope"`, `llm_called = false`).
   ```text
   [SCREENSHOT TRY IT OUT & RESPONS JSON /ai/bundling & /ai/ask (TERMASUK GUARDRAIL) DI SWAGGER UI]
   ```

---

### A. Entrypoint, Konfigurasi, & Keamanan (`AE_CAPSTONE/api/` & `ae_api/core/`)

#### 1. File: `index.py`
Lokasi: `AE_CAPSTONE/api/index.py` — Entrypoint serverless yang mengekspor instance FastAPI `app`.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/api/index.py]
```

#### 2. File: `main.py`
Lokasi: `AE_CAPSTONE/ae_api/main.py` — Entrypoint utama FastAPI (`ae_api`), registrasi router, dan endpoint `GET /health`.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/main.py]
```

#### 3. File: `config.py`
Lokasi: `AE_CAPSTONE/ae_api/core/config.py` — Pembaca konfigurasi environment, mode runtime (`demo_csv` vs `actual_db`), dan path artefak model.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/core/config.py]
```

#### 4. File: `security.py`
Lokasi: `AE_CAPSTONE/ae_api/core/security.py` — Validasi header autentikasi antar-layanan `x-service-key`.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/core/security.py]
```

---

### B. Skema Data & Kontrak API (`AE_CAPSTONE/ae_api/schemas/` & `contracts/`)

#### 5. File: `forecast.py` (Schema)
Lokasi: `AE_CAPSTONE/ae_api/schemas/forecast.py` — Model Pydantic untuk kontrak respons endpoint `GET /ai/forecast`.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/schemas/forecast.py]
```

#### 6. File: `genai.py` (Schema)
Lokasi: `AE_CAPSTONE/ae_api/schemas/genai.py` — Model Pydantic untuk kontrak request/response `/ai/insights`, `/ai/bundling`, dan `/ai/ask`.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/schemas/genai.py]
```

#### 7. File: `validate_forecast_contract.py`
Lokasi: `AE_CAPSTONE/contracts/validate_forecast_contract.py` — Validator kontrak JSON antara modul Predictive AI (`AE-1`) dan Generative AI (`AE-2`).
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/contracts/validate_forecast_contract.py]
```

---

### C. API Routers (`AE_CAPSTONE/ae_api/routers/`)

#### 8. File: `forecast.py` (Router)
Lokasi: `AE_CAPSTONE/ae_api/routers/forecast.py` — Router endpoint Predictive AI (`GET /ai/forecast`).
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/routers/forecast.py]
```

#### 9. File: `genai.py` (Router)
Lokasi: `AE_CAPSTONE/ae_api/routers/genai.py` — Router endpoint Generative AI (`POST /ai/insights`, `/ai/bundling`, `/ai/ask`).
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/routers/genai.py]
```

---

### D. Layanan Inti, Inferensi ML, & Guardrails (`AE_CAPSTONE/ae_api/services/`)

#### 10. File: `ds_client.py`
Lokasi: `AE_CAPSTONE/ae_api/services/ds_client.py` — Konektor pembaca data agregat dari layanan Data Science API maupun snapshot demo lokal.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/services/ds_client.py]
```

#### 11. File: `ml_service.py`
Lokasi: `AE_CAPSTONE/ae_api/services/ml_service.py` — Layanan inferensi prediksi permintaan 2-mode (artefak JSON statis dan model `.joblib` live).
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/services/ml_service.py]
```

#### 12. File: `genai_service.py`
Lokasi: `AE_CAPSTONE/ae_api/services/genai_service.py` — Orkestrator utama *stateless* untuk `/ai/insights`, `/ai/bundling`, dan `/ai/ask` (kalkulasi deterministik, guardrail, & *fallback*).
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/services/genai_service.py]
```

#### 13. File: `llm_client.py`
Lokasi: `AE_CAPSTONE/ae_api/services/llm_client.py` — Pembungkus panggilan Google Gemini API dengan *structured JSON output* dan batas timeout.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/services/llm_client.py]
```

#### 14. File: `topic_guardrail.py`
Lokasi: `AE_CAPSTONE/ae_api/services/topic_guardrail.py` — Router intent deterministik, pengalihan topik selisih kas/shift, dan penolakan *out-of-context*.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/services/topic_guardrail.py]
```

#### 15. File: `bundling_guardrail.py`
Lokasi: `AE_CAPSTONE/ae_api/services/bundling_guardrail.py` — Validasi batas diskon bundling (`<= 15%`, maks `Rp4.000`) dan penyaringan istilah non-HPP/margin.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/services/bundling_guardrail.py]
```

#### 16. File: `date_parser.py`
Lokasi: `AE_CAPSTONE/ae_api/services/date_parser.py` — Parser periode berbahasa Indonesia (WIB) dan validasi tanggal kalender.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/ae_api/services/date_parser.py]
```

---

### E. Pipeline Pelatihan Model ML (`AE_CAPSTONE/training/`)

#### 17. File: `train_forecast.py`
Lokasi: `AE_CAPSTONE/training/train_forecast.py` — Skrip pelatihan model *forecasting*, pembuatan fitur *anti-leakage*, evaluasi 4 model, dan ekspor artefak model.
```python
# [MASUKKAN KODE PROGRAM DARI: AE_CAPSTONE/training/train_forecast.py]
```

*(Seluruh endpoint, guardrail, parser tanggal, dan inferensi 2-mode di atas juga telah diverifikasi melalui pengujian otomatis menggunakan `pytest` di direktori `AE_CAPSTONE/tests/`.)*

---

## BAGIAN III — TAUTAN LAYANAN, REPOSITORI, & BATAS KEPEMILIKAN HKI

- **Tautan Service REST API AI (`AE_CAPSTONE`):** `[MASUKKAN URL DEPLOYMENT AE_CAPSTONE]`
- **Tautan Dokumentasi Interaktif API (Swagger UI):** `[MASUKKAN URL DEPLOYMENT AE_CAPSTONE]/docs`
- **Repositori GitHub Karya Ciptaan (khusus direktori `AE_CAPSTONE/`):** `https://github.com/RiloBen/tongkrongan-hiroo-notebook`
- **Aplikasi Klien Eksternal Pemanggil (Terpisah — HKI Terdaftar oleh Tim Fullstack):** `tongkrongan-hiroo-pos` (`[MASUKKAN URL DEPLOYMENT WEBSITE POS jika ada]`, Repo: `https://github.com/karirahpuspa/tongkrongan-hiroo-pos`)

### Catatan Batas Kepemilikan, Data Sintetis, & Atribusi Lisensi
1. **Objek Ciptaan HKI:** Ciptaan Program Komputer yang didokumentasikan dalam buku manual ini **hanya mencakup layanan perangkat lunak AI pada direktori `AE_CAPSTONE` (`Asisten AI Bisnis Hiroo`)**. Meskipun berada dalam satu repositori GitHub yang sama, direktori **`DS_CAPSTONE/`** (karya terpisah tim Data Science) **tidak termasuk** ke dalam objek HKI/hak cipta yang didaftarkan pada dokumen ini. Begitu pula aplikasi web POS `tongkrongan-hiroo-pos` (beserta kode sumber React/Express-nya) merupakan karya terpisah milik tim Fullstack yang telah terdaftar HKI tersendiri; tangkapan layar tab **`Asisten AI`** pada Bagian I hanya ditampilkan sebagai bukti tampilan antarmuka pengguna yang menyajikan output layanan API `AE_CAPSTONE`.
2. **Merek UMKM & Data Sintetis:** Penyebutan **Tongkrongan Hiroo** merupakan konteks studi kasus mitra UMKM (Owner: Faiz), dan dataset snapshot pada `AE_CAPSTONE/data/demo_snapshot/` adalah data sintetis POS-native dari modul Data Science Tim A26-CS011 (`data_source = "synthetic_csv"`, `is_synthetic = true`), bukan data transaksi riil UMKM.
3. **Pustaka Pihak Ketiga:** Seluruh pustaka pendukung (*FastAPI*, *Pydantic*, *HTTPX*, *Google GenAI SDK*, *Scikit-learn*, *XGBoost*, *Pandas*, *NumPy*, *Joblib*) tetap tunduk pada lisensi perangkat lunak masing-masing.
