# Software Requirements Specification (SRS) — Fitur AI Engineering (AE-1 & AE-2) Tongkrongan Hiroo

Dokumen ini menjadi panduan teknis dan alur data untuk seluruh tim (**Data Science / DS**, **AI Engineer / AE**, **Full Stack / POS**, dan **PM/QA**) agar punya satu gambaran yang sama tentang cara kerja fitur AI di proyek **Tongkrongan Hiroo**.

Supaya tidak membingungkan saat ngoding di laptop vs saat aplikasi sudah online nanti, dokumen ini dibagi menjadi dua kondisi jalan utama:
1. **Mode Demo (`AE_RUNTIME_MODE=demo_csv`)**: dipakai saat development lokal atau pengujian tanpa database POS yang menyala.
2. **Mode Production (`AE_RUNTIME_MODE=actual_db`)**: dipakai saat sistem sudah terhubung ke database transaksi riil Tongkrongan Hiroo.

> **Catatan Status Repo Saat Ini:** Layanan inti DS ([DS_CAPSTONE/ds_api](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/ds_api)) dan layanan AI ([AE_CAPSTONE/ae_api](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/ae_api)) sudah siap di workspace ini. Sementara itu, bagian penyambung di `tongkrongan-hiroo-pos` (proxy Express `/api/ai/*` dan tampilan chat di React Owner Dashboard) pada branch `main` masih menjadi target integrasi lanjutan sesuai [PRD_AE.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/PRD_AE.md).

---

## Bagian 1: Mode Demo (`AE_RUNTIME_MODE=demo_csv`)

Mode Demo ibarat **simulator pesawat**: seluruh mesin AI dan logika guardrail tetap menyala beneran, tetapi bahan bakar datanya diambil dari file snapshot CSV/JSON sintetis yang sudah jadi di folder [AE_CAPSTONE/data/demo_snapshot](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/data/demo_snapshot) (atau folder output [DS_CAPSTONE/outputs/demo](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/outputs/demo)).

### 1.1 Data Flow Diagram (DFD) Sederhana — Mode Demo

*(Untuk seluruh anggota tim: melihat dari mana file berasal, diproses menjadi apa, dan keluar sebagai apa.)*

```mermaid
flowchart LR
    DSOFF["Pipeline Offline DS\n(DS_CAPSTONE/src/pipeline.py)"] -->|"Hasilkan file snapshot 121 hari\n(2026-08-01 s/d 2026-11-29)"| SNAP["Folder demo_snapshot\n(daily, kpi, menus, menu_daily,\nmenu_reference, payment_reference.csv)"]

    SNAP -->|"Baca file CSV & JSON"| DSCL["Konektor Data DS\n(ds_client.py)"]
    USER["Input Pemanggil / Owner\n(Pertanyaan, Skill, Filter Tanggal)"] -->|"Request POST /ai/*"| GATE["Guardrail & Date Parser\n(topic_guardrail.py & date_parser.py)"]
    ML["Model / Artefak AE-1\n(forecast_latest.json / .joblib / stub)"] -->|"Proyeksi permintaan 1-14 hari"| GENAI["Otak Gen AI Stateless\n(genai_service.py)"]

    DSCL -->|"Angka KPI, harian, menu,\n+ payments / payment_reference"| GENAI
    GATE -->|"Intent valid, tanggal WIB,\n& question_focus"| GENAI

    GATE -.->|"Topik selisih kas / tutup shift"| REDIR["Balas Cepat Tanpa LLM\n(status: redirected_to_dashboard)"]
    GENAI -.->|"Intent omzet_harian / Tunai vs QRIS"| DET["Balas Deterministik dari Data DS\n(llm_called: false)"]

    GENAI <-->|"Ringkasan & saran promo\n(owner_question, tanpa PII & anti-HPP)"| GEM["Google Gemini API\n(gemini-2.5-flash, timeout 6s)"]
    GEM -.->|"Jika timeout / gagal"| FB["Fallback Template Otomatis"]

    GENAI -->|"JSON Insights / Bundling / Ask"| OUT["Output JSON API AE\n(is_synthetic: true,\ndata_source: synthetic_csv)"]
```

### 1.2 Sequence Diagram — Mode Demo

*(Khusus koordinasi developer FS ↔ DS ↔ AE: melihat urutan langkah dari awal request masuk hingga respons keluar pada mode `demo_csv`.)*

```mermaid
sequenceDiagram
    autonumber
    participant DS as DS Pipeline (Offline)
    participant FS as Caller / Swagger / Express Dev
    participant AE as FastAPI AE (ae_api)
    participant CSV as Local demo_snapshot & AE-1 Artifact
    participant LLM as Gemini API (gemini-2.5-flash)

    Note over DS,CSV: Persiapan sebelum server demo dipakai (sekali jalan)
    DS->>CSV: Ekspor daily, menu, kpi_reference.json, & payment_reference.csv

    FS->>AE: POST /ai/ask atau /ai/insights atau /ai/bundling (header x-service-key)
    AE->>AE: Validasi x-service-key (401 jika salah) & validasi Pydantic
    AE->>CSV: get_reference_date() baca tanggal akhir daily_reference.csv (2026-11-29)
    AE->>AE: date_parser ubah frasa tanggal & topic_guardrail cek intent

    alt Topik selisih_kas atau tutup shift
        AE-->>FS: 200 OK (status=redirected_to_dashboard, llm_called=false)
    else Topik analitik valid (ringkasan_tren / saran_promo / omzet_harian)
        AE->>CSV: _load_demo_csv_dashboard(start_date, end_date)
        alt Filter tanggal = 2026-08-01 s/d 2026-11-29 (penuh)
            CSV-->>AE: Isi payments + payment_reference
        else Filter tanggal lebih sempit (mis. 7 hari)
            CSV-->>AE: payments=[], isi payment_reference (konteks 121 hari)
        end

        alt intent adalah omzet_harian (termasuk Tunai vs QRIS)
            AE-->>FS: 200 OK jawaban deterministik DS (llm_called=false)
        else butuh narasi AI (insights / bundling / tren / promo)
            AE->>CSV: Ambil prediksi AE-1 (ml_service) & hitung guardrail bundling
            AE->>LLM: Kirim konteks agregat + owner_question (timeout max 6 detik)
            alt Gemini sukses
                LLM-->>AE: Teks / JSON terstruktur
                AE->>AE: Sanitasi anti-HPP & validasi guardrail
                AE-->>FS: 200 OK (generation_mode=llm_gemini, is_synthetic=true)
            else Gemini error / timeout / key kosong
                AE->>AE: Susun fallback_template per-topik
                AE-->>FS: 200 OK (generation_mode=fallback_template, is_synthetic=true)
            end
        end
    end
```

### 1.3 System Architecture / Container Diagram (C4 Model Level 2) — Mode Demo

*(Memetakan container aplikasi yang berjalan serta batas penyimpanan lokal pada Mode Demo.)*

```mermaid
flowchart TD
    OWNER["Owner / Developer\n(Pengguna Dashboard / Penguji API)"]

    subgraph POS_DEV["Lingkungan Dev Lokal POS (Opsional saat Demo)"]
        REACT["Container: Frontend React\n(Vite :3000 - Target Integrasi PRD)"]
        EXPRESS["Container: Express Proxy\n(Node.js :4000 - Target Integrasi PRD)"]
        REACT -->|"HTTP /api/ai/*"| EXPRESS
    end

    subgraph AE_SYS["Sistem AI Engineering (AE_CAPSTONE)"]
        AEAPI["Container: ae_api (FastAPI :8001)\nPredictive ML, Guardrail, Gen AI Stateless"]
        DEMO_STORE["Data Store Lokal: data/demo_snapshot/\n& models/ (CSV, JSON, .joblib)"]
        AEAPI -->|"Baca File Statis (Read-Only)"| DEMO_STORE
    end

    subgraph DS_OFF["Sistem Data Science (DS_CAPSTONE)"]
        DSPIPE["Batch Script: src/pipeline.py\n(Menghasilkan outputs/demo/*.csv & json)"]
        DSAPI_OPT["Container Opsional: ds_api (:8000)\n(Aktif hanya jika DS_API_URL diisi)"]
        DSPIPE -.->|"Salin snapshot saat update"| DEMO_STORE
    end

    GEMINI["External System: Google Gemini API\n(gemini-2.5-flash via HTTPS)"]

    OWNER -->|"Akses UI / Swagger /docs"| REACT
    OWNER -->|"Uji Langsung (Swagger / curl)"| AEAPI
    EXPRESS -->|"HTTPS + x-service-key"| AEAPI
    AEAPI -.->|"Opsional jika DS_API_URL diset"| DSAPI_OPT
    AEAPI -->|"HTTPS + GEMINI_API_KEY"| GEMINI
```

### 1.4 Penjelasan Mode Demo (Untuk Pemula)

1. **Kapan Mode Demo dipakai?**
   Mode ini aktif secara default ketika `AE_RUNTIME_MODE=demo_csv` dan `DS_API_URL` dibiarkan kosong. Mode ini dibuat supaya tim AE dan Frontend bisa langsung mengetes semua endpoint AI (`/ai/forecast`, `/ai/insights`, `/ai/bundling`, `/ai/ask`) di laptop atau server testing tanpa harus menyalakan database MySQL/Postgres maupun server DS.

2. **Bahan Data yang Masuk:**
   Ada dua sumber bahan utama di mode ini:
   - **Snapshot DS ([AE_CAPSTONE/data/demo_snapshot/](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/data/demo_snapshot)):** berisi data penjualan sintetis selama 121 hari (`2026-08-01` s/d `2026-11-29`), yaitu `kpi_reference.json`, `daily_reference.csv`, `menus.csv`, `menu_reference.csv`, `menu_daily_reference.csv`, dan `payment_reference.csv`. Jika folder sibling `DS_CAPSTONE/outputs/demo` ada di komputer yang sama, `config.py` otomatis memprioritaskan folder tersebut (kecuali di-override lewat `AE_DEMO_DIR`).
   - **Artefak Prediksi AE-1 (`ml_service.py`):** memuat `models/forecast_latest.json`, atau `models/sales_forecaster.joblib`, atau fallback ke contoh kontrak resmi `contracts/sample_forecast_output.json`.

3. **Kenapa Tanggal Acuan Terkunci di `2026-11-29`?**
   Kalau user bertanya *"Bagaimana penjualan hari ini?"* atau *"7 hari terakhir"*, sistem butuh patokan tanggal *"hari ini"*. Di data demo, transaksi terakhir berakhir di `29 November 2026`. Kalau memakai tanggal asli kalender sekarang (misal Desember atau tahun berikutnya), hasil filternya bakal kosong melulu! Karena itu [`get_reference_date()`](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/ae_api/services/ds_client.py#L42-L62) otomatis memakai tanggal terakhir dari `daily_reference.csv` (`2026-11-29`).

4. **Perbedaan `payments` vs `payment_reference` di Mode Demo:**
   File `payment_reference.csv` hanya menyimpan dua baris angka gabungan 121 hari (`cash` dan `qris`), **tidak ada rincian per tanggal**:
   - Kalau user memfilter persis `2026-08-01` s/d `2026-11-29`, field **`payments`** terisi.
   - Kalau user memfilter tanggal lebih sempit (misal *"hari ini"* atau *"7 hari terakhir"*), **`payments` sengaja dikosongkan (`[]`)** supaya angka 121 hari tidak menipu user seolah-olah itu omzet 7 hari. Sebagai gantinya, ringkasan 121 hari dikirim lewat **`payment_reference`**, dan saat ditanya Tunai vs QRIS sistem menampilkan angka periode penuh itu disertai catatan bahwa filter pembayaran per tanggal tersedia saat terhubung ke DS API.

5. **Penanda Data Sintetis (`is_synthetic`):**
   Semua respons JSON di mode ini selalu menandai `is_synthetic: true` dan `data_source: "synthetic_csv"` lengkap dengan teks `data_disclaimer`, agar UI tidak pernah mencampuradukkan data uji coba dengan omzet asli kafe.

---

## Bagian 2: Mode Production (`AE_RUNTIME_MODE=actual_db`)

Mode Production adalah kondisi **operasional nyata di lapangan**. Tidak ada lagi file CSV statis sebagai sumber transaksi utama. Semua angka diambil langsung dari **Database POS Tongkrongan Hiroo** melalui servis **DS (`DS_CAPSTONE/ds_api`)** secara real-time dan aman.

### 2.1 Data Flow Diagram (DFD) Sederhana — Mode Production

*(Untuk seluruh anggota tim: melihat alur data transaksi asli dari Database POS hingga tampil ke Owner Dashboard.)*

```mermaid
flowchart LR
    DB["Database POS Aktual\n(MySQL / PostgreSQL)\nTabel: menus, orders,\norder_items, payments"] -->|"Query READ ONLY\nhanya kolom aman (FIELDS)\nTanpa PII & qris_account_*"| DSAPI["Service Data Science\n(DS_CAPSTONE/ds_api)\nprepare() + summarize()"]

    DSAPI -->|"Jalur A: AE fetch langsung\nGET /analytics/dashboard"| CLIENT["Konektor DS di AE\n(ds_client.py)"]
    DSAPI -.->|"Jalur B (Fast-Path Vercel):\nExpress ambil data DS dulu"| EXP["Express Backend\n(/api/ai/* & /api/analytics/*)"]
    EXP -.->|"Kirim hasil DS di body\n(analytics_payload)"| CLIENT

    OWNER["Owner di Dashboard React\n(Filter tanggal & chat/tombol AI)"] -->|"JWT Cookie (role: owner)"| EXP
    EXP -->|"Forward request\n(header x-service-key)"| GATE["Guardrail & Date Parser\n(Tanggal real-time WIB WIB_TZ)"]

    ML["Model / Artefak AE-1\n(forecast_latest.json / .joblib)"] -->|"Prediksi menu ke depan"| GENAI["Otak Gen AI & Guardrail\n(genai_service.py)"]
    CLIENT -->|"kpi, daily, menus,\npayments (akurat per tanggal)"| GENAI
    GATE -->|"Intent & validasi tanggal"| GENAI

    DSAPI -.->|"Jika DB/DS mati -> ERROR 503\n(Dilarang fallback ke dummy)"| ERR503["HTTP 503 Service Unavailable"]

    GENAI <-->|"Data agregat bisnis riil + owner_question\n(data_source: hiroo_actual_db)"| GEM["Google Gemini API\n(gemini-2.5-flash, timeout 6s)"]
    GENAI -->|"Respons JSON\n(is_synthetic: false)"| EXP
    EXP -.->|"Opsional: simpan riwayat chat\n(atau localStorage di React)"| EXPDB["DB Cloud POS\n(Tabel Riwayat Chat Opsional)"]
    EXP -->|"JSON { success: true, data }"| OWNER
```

### 2.2 Sequence Diagram — Mode Production

*(Khusus koordinasi developer FS ↔ DS ↔ AE: memperlihatkan mekanisme autentikasi, dua jalur pengambilan data DS, error `503` jika DB mati, pemrosesan stateless di `ae_api`, serta penyimpanan riwayat chat di browser/DB POS.)*

```mermaid
sequenceDiagram
    autonumber
    participant UI as Frontend React (Owner + localStorage)
    participant EXP as Backend Express (/api/ai/*)
    participant EXPDB as DB Cloud POS (Riwayat Opsional)
    participant DS as FastAPI DS (ds_api :8000)
    participant DB as Database POS Aktual (MySQL/Postgres)
    participant AE as FastAPI AE (ae_api :8001 / Vercel)
    participant LLM as Gemini API

    UI->>EXP: Request AI (cookie JWT hiroo_token; tombol loading lock)
    EXP->>EXP: Cek requireAuth + requireRole('owner') (403 jika cashier)

    alt Jalur B (Fast-Path Vercel): Express ambil DS dulu
        EXP->>DS: GET /analytics/dashboard?start_date&end_date (x-service-key)
        DS->>DB: Transaksi REPEATABLE READ + READ ONLY (ambil kolom FIELDS)
        alt DB gagal / tidak terjangkau
            DS-->>EXP: HTTP 503 Analytics unavailable
            EXP-->>UI: Tampilkan pesan layanan data tidak tersedia
        else DB sukses
            DB-->>DS: Rows bersih (tanpa PII & qris_account_*)
            DS->>DS: prepare() & summarize() (payments exact period, is_live_music=null)
            DS-->>EXP: JSON analytics (data_source=hiroo_actual_db)
            EXP->>AE: POST /ai/* beserta analytics_payload (x-service-key)
        end
    else Jalur A (Standard): Express langsung panggil AE
        EXP->>AE: POST /ai/* tanpa analytics_payload (x-service-key)
        AE->>DS: GET /analytics/dashboard (timeout 3.5 detik, x-service-key)
        alt DS_API_URL kosong atau DS mati/timeout
            AE-->>EXP: HTTP 503 ServiceUnavailableError (TIDAK boleh pakai demo CSV!)
            EXP-->>UI: HTTP 503
        else DS sukses
            DS-->>AE: JSON analytics (hiroo_actual_db)
        end
    end

    Note over AE: Mulai pemrosesan di dalam ae_api
    AE->>AE: get_reference_date() = hari ini nyata Asia/Jakarta (WIB)
    AE->>AE: Validasi tanggal & topic_guardrail

    alt Topik selisih_kas / tutup shift
        AE-->>EXP: 200 OK (redirected_to_dashboard, llm_called=false)
    else Topik omzet_harian (termasuk Tunai vs QRIS periode terkait)
        AE-->>EXP: 200 OK jawaban deterministik dari payments & kpi DS (llm_called=false)
    else Butuh narasi AI (insights / bundling / tren / promo)
        AE->>AE: Gabungkan prediksi AE-1 + guardrail bundling + question_focus
        AE->>LLM: Kirim ringkasan agregat + owner_question (timeout max 6 detik)
        alt Gemini sukses
            LLM-->>AE: Output terstruktur
            AE-->>EXP: 200 OK (generation_mode=llm_gemini, is_synthetic=false)
        else Gemini timeout / gagal
            AE-->>EXP: 200 OK (generation_mode=fallback_template)
        end
    end

    EXP-->>UI: 200 OK { success: true, data: ... }
    UI->>UI: Simpan riwayat bubble ke localStorage (siap migrasi ke DB)
    EXP--)EXPDB: Opsional: catat log/riwayat chat persisten ke DB POS
```

### 2.3 System Architecture / Container Diagram (C4 Model Level 2) — Mode Production

*(Memetakan seluruh container produksi yang saling terpisah agar kasir tidak terganggu dan deploy Vercel tetap ringan.)*

```mermaid
flowchart TD
    OWNER["Owner Tongkrongan Hiroo\n(Browser / Desktop / HP)"]
    CASHIER["Kasir POS\n(Terisolasi — Tidak Akses AI)"]

    subgraph POS_APP["Aplikasi POS (tongkrongan-hiroo-pos)"]
        REACT["Container: Frontend React + Vite\n(OwnerReportsView, Chat Single-Turn + localStorage)"]
        EXPRESS["Container: Backend Express.js\n(Auth JWT Owner, Proxy /api/analytics/* & /api/ai/*)"]
        POSDB["Database Cloud POS (MySQL / Postgres)\n(Tabel Transaksi Kasir + Riwayat Chat Opsional)"]
        REACT -->|"HTTPS + Cookie JWT"| EXPRESS
        CASHIER -->|"Transaksi Kasir Normal"| EXPRESS
        EXPRESS <-->|"Query Transaksi & Riwayat Opsional"| POSDB
    end

    subgraph DS_SVC["Service Data Science (DS_CAPSTONE)"]
        DSAPI["Container: ds_api (FastAPI)\nMode actual_db: Audit QA & Agregasi Real-Time"]
        DSAPI -->|"REPEATABLE READ, READ ONLY"| POSDB
    end

    subgraph AE_SVC["Service AI Engineering (AE_CAPSTONE - Vercel Serverless)"]
        AEAPI["Container: ae_api (FastAPI via api/index.py)\nBundle < 250 MB: AE-1 + AE-2 + Guardrails"]
        AE_ART["Artefak Read-Only\n(models/ & catalog menus.csv)"]
        AEAPI -->|"Baca Model ML"| AE_ART
    end

    GEMINI["External System: Google Gemini API\n(Model Flash via HTTPS)"]

    OWNER -->|"HTTPS"| REACT
    EXPRESS -->|"GET /analytics/* (x-service-key)"| DSAPI
    EXPRESS -->|"POST /ai/* & GET /ai/forecast (x-service-key)"| AEAPI
    AEAPI -->|"Jalur A: GET /analytics/dashboard"| DSAPI
    AEAPI -->|"HTTPS (timeout max 6s)"| GEMINI
```

### 2.4 Penjelasan Mode Production (Untuk Pemula)

Saat pindah dari laptop (`demo_csv`) ke kondisi Production (`actual_db`), ada beberapa perubahan perilaku yang **wajib dipahami seluruh tim**:

1. **Data Nyata Diambil Secara Read-Only Lewat DS (`DS_CAPSTONE/ds_api`):**
   Di mode production, `ae_api` **tidak pernah menyambung langsung ke database MySQL/Postgres POS**. Yang menyambung ke database hanyalah `ds_api` (dengan mode `DS_DATA_SOURCE=actual_db`) menggunakan transaksi database `REPEATABLE READ` + `READ ONLY`.
   - **Kenapa pakai servis terpisah (`ds_api`)?** Supaya urusan pembersihan data transaksi (misal membuang order yang masih `pending` atau pembayaran yang gagal/mismatch) dilakukan di satu pintu oleh tim DS, dan dijamin tidak mungkin mengubah/merusak data kasir.
   - **Privasi Data Ketat:** Sesuai daftar kolom `FIELDS` di [pipeline.py](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/src/pipeline.py#L8), DS hanya mengambil kolom transaksi inti (`menus`, `orders`, `order_items`, `payments`). Nama pelanggan (`orders.customer_name`), data akun kasir, serta nomor/nama rekening QRIS (`payments.qris_account_*`) **tidak ikut ditarik**, sehingga mustahil bocor ke prompt Gemini.

2. **Dilarang Diam-Diam Fallback ke Data Demo (`HTTP 503`):**
   Di [ds_client.py](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/ae_api/services/ds_client.py#L298-L301), jika `AE_RUNTIME_MODE` bukan `demo_csv` (misalnya `actual_db`) lalu koneksi ke `DS_API_URL` gagal atau `analytics_payload` tidak dikirim, server AE **langsung mengembalikan HTTP `503`**. Tujuannya jelas: jangan sampai Owner melihat angka palsu dari CSV demo saat database produksi sedang gangguan!

3. **Dua Jalur Masuk Data (`DS_API_URL` vs `analytics_payload`):**
   Supaya cepat saat di-deploy di **Vercel Serverless** (yang punya batas timeout **10 detik** per request):
   - **Jalur A (`DS_API_URL`):** Express memanggil `ae_api`, lalu `ae_api` memanggil `ds_api` (ada batas timeout `3.5` detik untuk panggil DS dan maksimal `6.0` detik untuk Gemini).
   - **Jalur B (`analytics_payload` / Jalur Cepat):** Express mengambil data dari `ds_api` lebih dulu (atau dari cache dashboard), lalu menitipkan hasil JSON-nya di dalam field `analytics_payload` saat memanggil `POST /ai/*`. Dengan cara ini, `ae_api` tidak perlu melakukan panggilan jaringan keluar lagi ke `ds_api`.

4. **`payments` Selalu Dinamis (Tidak Lagi Bergantung pada `payment_reference`):**
   Berbeda dari Mode Demo yang punya file statis 121 hari, di Production `ds_api` menghitung agregasi `cash` vs `qris` langsung dari tabel `payments` sesuai tanggal `start_date` s/d `end_date` yang dipilih Owner. Artinya, kalau Owner tanya *"Rincian tunai dan QRIS kemarin"*, **`payments` terisi persis untuk hari kemarin**, sedangkan `payment_reference` bernilai `null`.

5. **Penyesuaian Kondisi Lapangan (`is_live_music = null` & Tanggal Real-Time WIB):**
   - **Tanggal acuan real-time:** `get_reference_date()` otomatis memakai jam nyata `Asia/Jakarta` (WIB), sehingga kata *"hari ini"*, *"kemarin"*, atau *"minggu ini"* selalu mengikuti kalender hari nyata.
   - **Kolom `is_live_music` bernilai `null`:** Karena skema MySQL POS Tongkrongan Hiroo belum memiliki tabel `events`, fungsi `load_source()` di [database.py](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/ds_api/database.py#L35) mengembalikan `events = None`. Sesuai aturan [PRD_AE.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/PRD_AE.md#L61), nilai `null` berarti *"tidak diketahui"* (bukan berarti pasti tidak ada live music).

6. **Arsitektur Stateless `ae_api` & Riwayat Chat Persisten (`localStorage` $\rightarrow$ Database POS):**
   Service `ae_api` dirancang sepenuhnya *stateless* tanpa *in-memory cache* maupun *cooldown*, sehingga setiap pertanyaan pada `/ai/ask` langsung diproses segar sesuai fokus pertanyaan (`owner_question`). Agar riwayat chat tidak hilang saat halaman Owner dimuat ulang (sekaligus siap dipindahkan ke database POS oleh Express di tahap integrasi lanjutan), UI Web Owner menyimpan riwayat percakapan secara persisten di **`localStorage` browser**, dan menonaktifkan tombol kirim saat *loading* untuk mencegah klik ganda.

---

## Bagian 3: Ringkasan Spesifikasi Teknis (Checklist SRS)

### 3.1 Kebutuhan Fungsional (`Functional Requirements`)

| Kode | Endpoint / Komponen | Perilaku yang Diwajibkan (Mode Demo & Production) |
| :--- | :--- | :--- |
| **SRS-F01** | `GET /health` | Menampilkan status server, `model_loaded`, `model_mode` (`json_artifact` / `joblib` / `contract_stub`), dan `llm_configured`. |
| **SRS-F02** | `GET /ai/forecast` | Mengembalikan prediksi permintaan per menu untuk `horizon_days` (`1..14`, default `7`) dan filter opsional `menu_id` positif. |
| **SRS-F03** | `POST /ai/insights` | Menghasilkan ringkasan eksekutif & catatan operasional berbasis data DS (`kpi`, `daily`, `menus`, `payments` / `payment_reference`) + proyeksi AE-1. |
| **SRS-F04** | `POST /ai/bundling` | Menghasilkan maksimal `1..3` paket bundling (default `2`) pasangan menu `hero` + `slow_moving` yang lolos guardrail harga ketat. |
| **SRS-F05** | `POST /ai/ask` | Chat **Single-Turn Stateless** (hemat token, meneruskan `owner_question` ke Gemini tanpa mengirim riwayat chat lama) untuk 3 intent analitik: `ringkasan_tren`, `saran_promo`, dan `omzet_harian` (termasuk pertanyaan **Tunai vs QRIS**). |
| **SRS-F06** | `topic_guardrail.py` | Pertanyaan di luar cakupan kafe ditolak (`rejected_out_of_scope`); pertanyaan `selisih kas`, `tutup shift`, `tekor`, `uang laci` dialihkan ke Dashboard (`redirected_to_dashboard`, `llm_called: false`). |
| **SRS-F07** | `bundling_guardrail.py` | Diskon paket promo wajib `<= 15%`, potongan maksimal `<= Rp4.000`, harga promo `>= (Harga Hero + Rp5.000)`, kategori valid 4 enum (`Kopi`, `Non-Kopi`, `Makanan`, `Cemilan`), serta dilarang menyebut klaim HPP/margin/laba bersih. |

### 3.2 Kebutuhan Non-Fungsional (`Non-Functional Requirements`)

| Aspek | Batasan & Aturan Wajib |
| :--- | :--- |
| **Keamanan Antar-Servis** | Semua endpoint `/ai/*` (selain `/health`) wajib menyertakan header `x-service-key` yang cocok dengan `AE_API_KEY` (`HTTP 401` jika salah, `HTTP 503` jika belum dikonfigurasi). |
| **Kontrol Akses POS (Target PRD)** | Di backend Express POS, rute `/api/ai/*` hanya boleh diakses oleh akun ber-role `owner` (`cashier` ditolak `HTTP 403`). |
| **Privasi Data LLM** | Prompt ke Gemini dilarang memuat nama pelanggan, password/akun kasir, atau detail rekening QRIS, serta dilarang membocorkan nama variabel internal (`is_synthetic`, `payments`, `payment_reference`, `candidates`). |
| **Timeout & Ketahanan** | Pemanggilan Gemini dibatasi maksimal `6.0` detik (`GEMINI_TIMEOUT_SEC` di-cap `8.0` detik di `config.py`) agar aman di bawah batas `10` detik Vercel; jika gagal, wajib turun ke `fallback_template` per topik. |
| **Sifat Stateless & Riwayat Chat** | `ae_api` memproses setiap request secara *stateless* tanpa cache/cooldown di backend; proteksi klik ganda memakai *loading state* di UI, dan riwayat percakapan Owner disimpan di `localStorage` browser (siap migrasi ke DB POS). |
| **Ukuran Deployment Vercel** | Paket runtime `AE_CAPSTONE/requirements.txt` dipisah dari kebutuhan training agar ukuran deploy serverless tetap di bawah `250 MB` (*unzipped*). |

---

### Lampiran: Ringkasan Perbedaan Cepat Mode Demo vs Production

| Poin Pembanding | Mode Demo (`demo_csv`) | Mode Production (`actual_db`) |
| :--- | :--- | :--- |
| **Sumber Data** | CSV & JSON di `data/demo_snapshot/` | Database POS via `DS_API_URL` atau `analytics_payload` |
| **Acuan "Hari Ini"** | `2026-11-29` (ujung data demo) | Tanggal hari ini nyata (`Asia/Jakarta` WIB) |
| **Field `payments`** | Hanya terisi jika filter penuh `2026-08-01..2026-11-29` | Selalu terisi akurat sesuai `start_date..end_date` |
| **Field `payment_reference`** | Terisi sebagai konteks 121 hari saat filter sempit | Tidak diperlukan (`null`) |
| **Status `is_synthetic`** | `true` (`synthetic_csv`) | `false` (`hiroo_actual_db`) |
| **Jika DS/DB Putus** | Tidak bergantung DS API (tetap jalan lokal) | Wajib gagal cepat **`HTTP 503`** (dilarang pakai data dummy) |
