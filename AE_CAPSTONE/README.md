# Hiroo POS — AI Engineering (`AE_CAPSTONE`)

Layanan kecerdasan buatan (Predictive AI & Generative AI) untuk **Sistem Manajemen Pesanan, Keuangan, dan Stok Barang Tongkrongan Hiroo** (Tim Capstone **A26-CS011**, Asah 2026).

> **Penting (Kejujuran Sumber Data):** Data demo bawaan berasal dari [DS_CAPSTONE](../DS_CAPSTONE/README.md) (`data_source="synthetic_csv"`, `is_synthetic=true`), bukan transaksi operasional nyata Tongkrongan Hiroo. Sistem juga tidak mengklaim nilai HPP, COGS, atau margin laba bersih karena database POS tidak menyimpan data bahan baku/modal.

---

## 1. Permasalahan yang Diselesaikan
Pada jam ramai (khususnya malam akhir pekan dengan *live music*), pencatatan manual rentan tertinggal dan Owner kesulitan memantau tren penjualan tanpa merekap tabel secara manual. Modul **AI Engineering (`AE_CAPSTONE`)** membantu Owner melalui:
1. **Predictive AI (`AE-1`):** Memperkirakan kebutuhan porsi per menu untuk `1–14` hari ke depan guna membantu persiapan stok.
2. **Generative AI (`AE-2`):** Menyediakan asisten tanya-jawab *single-turn* (`/ai/ask`), ringkasan tren (`/ai/insights`), dan rekomendasi paket promo *bundling* (`/ai/bundling`) berbasis **Google Gemini API** dengan *guardrail* angka, aturan diskon ketat, *caching*, *cooldown*, dan *fallback template* otomatis.

---

## 2. Arsitektur & Pembagian Peran
Mengacu pada [PRD_AE.md](../PRD_AE.md):
- **Terpisah dari `DS_CAPSTONE` (`:8000`):** Folder `DS_CAPSTONE/` berstatus *read-only*. `ae_api` berjalan sebagai FastAPI tersendiri (`:8001` lokal / Project Vercel terpisah) dan berkomunikasi dengan Backend Express `tongkrongan-hiroo-pos` via header `x-service-key`.
- **Modular Monolith (`AE-1` + `AE-2`):**
  - `training/` & `models/` & `ae_api/routers/forecast.py` → wilayah **AE-1** (Model Prediksi ML).
  - `ae_api/routers/genai.py` & `ae_api/services/{genai_service,topic_guardrail,bundling_guardrail,date_parser,llm_client}.py` → wilayah **AE-2** (Generative AI).
  - `contracts/sample_forecast_output.json` → kontrak JSON `snake_case` antara AE-1 dan AE-2.

---

## 3. Sumber Data, API, & Library yang Digunakan
- **Dataset & Kontrak DS:** `DS_CAPSTONE/outputs/demo/{kpi_reference.json, daily_reference.csv, menu_reference.csv, menu_daily_reference.csv}`, `DS_CAPSTONE/data/catalog/menus.csv` (13 menu POS dalam IDR, `data_source="synthetic_csv"`).
- **API LLM Proprietary:** Google Gemini API (`google-genai`, model default `gemini-2.5-flash`, timeout `6.0` detik).
- **Library Runtime (`requirements.txt`, terukur `37.82 MB` *unzipped* — lolos `< 250 MB` Vercel):** `fastapi`, `pydantic`, `httpx`, `python-dotenv`, `google-genai`.
- **Library Training/Uji Lokal (`requirements-train.txt`):** `scikit-learn`, `pandas`, `numpy`, `joblib`, `uvicorn`, `matplotlib`, `jupyterlab`, `ipykernel`, `pytest` *(dipisahkan karena `scikit-learn + scipy + pandas + numpy` melebihi batas `250 MB` Vercel; model diekspor ke `models/forecast_latest.json` untuk serving ringan di Vercel)*.

---

## 4. Preprocessing & Perbandingan Model Prediksi ML (`AE-1`)
*(Bagian ini diisi final oleh AE-1 setelah pelatihan model pada `DS_CAPSTONE/outputs/demo/menu_daily_reference.csv` + `events.csv` selesai).*

- **Tahapan Preprocessing Wajib:**
  1. Parsing `date` berurut secara kronologis per `menu_id`.
  2. Pembuatan fitur historis (`lag_1`, `lag_7`, `lag_14`, `rolling_mean_7`, `rolling_mean_14`) dengan `shift(1)` agar bebas *data leakage* (tidak memakai `revenue` hari target).
  3. Penanganan `is_live_music = null` (pada mode DB aktual/demo DB) sebagai nilai tidak diketahui tanpa mengubahnya menjadi `0`.
  4. Pemisahan data latih/uji kronologis (*time-based split*).

| Model / Konfigurasi | MAE (Porsi) | RMSE (Porsi) | WAPE (%) | Catatan |
|---|---:|---:|---:|---|
| Baseline (*7-day Moving Average*) | *TBD (AE-1)* | *TBD* | *TBD* | Pembanding sederhana |
| Model 1 (mis. *Ridge Regression*) | *TBD (AE-1)* | *TBD* | *TBD* | Ringan & ramah kuota Vercel |
| Model 2 (mis. *Random Forest*) | *TBD (AE-1)* | *TBD* | *TBD* | Evaluasi non-linear |

---

## 5. Aturan Guardrail Gen AI & Hasil Uji 10 Pertanyaan *Out-of-Context*

### 5.1 Guardrail Bundling & Konten
- Diskon bundling maksimal **`15%`** dari harga normal dan maksimal **`Rp4.000`** per paket.
- Batas bawah harga paket: **`promo_price_idr >= harga_hot_item_idr + Rp5.000`**.
- Seluruh kalkulasi harga dilakukan secara deterministik di Python (`bundling_guardrail.py`) dan teks bebas kata terlarang (`HPP`, `COGS`, `margin`, `laba bersih`).
- Topik *Tunai vs QRIS* dan *selisih kas* tidak diproses oleh LLM; sistem mengarahkan Owner langsung ke Kartu Ringkasan / Rekap Shift di halaman Laporan.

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

## 7. Deploy ke Vercel
- Atur **Root Directory** Project Vercel ke `AE_CAPSTONE/`.
- File `vercel.json` dan `api/index.py` sudah dikonfigurasi untuk menjalankan `ae_api.main:app` tanpa memanggil `uvicorn.run()`.
- Tambahkan Environment Variables di Vercel: `AE_API_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SEC=6.0`, `AE_RUNTIME_MODE` (`demo_csv` atau `actual_db`), serta `DS_API_URL` & `DS_API_KEY`.
