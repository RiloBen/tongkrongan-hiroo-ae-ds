# Software Requirements Specification (SRS) — Fitur AI Engineering (AE-1 & AE-2) Tongkrongan Hiroo

Dokumen ini menjadi panduan teknis dan alur data untuk seluruh tim (**Data Science / DS**, **AI Engineer / AE**, **Full Stack / POS**, dan **PM/QA**) agar punya satu gambaran yang sama tentang cara kerja fitur AI di proyek **Tongkrongan Hiroo**.

Supaya tidak membingungkan saat ngoding di laptop vs saat aplikasi sudah online nanti, dokumen ini dibagi menjadi dua kondisi jalan utama:
1. **Mode Demo (`AE_RUNTIME_MODE=demo_csv`)**: dipakai saat development lokal atau pengujian tanpa database POS yang menyala.
2. **Mode Production (`AE_RUNTIME_MODE=actual_db`)**: dipakai saat sistem sudah terhubung ke database transaksi riil Tongkrongan Hiroo.

> **Catatan Status Repo Saat Ini:** Layanan inti DS ([DS_CAPSTONE/ds_api](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/ds_api)), layanan AI 2-mode ([AE_CAPSTONE/ae_api](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/ae_api)), serta penyambungnya di `tongkrongan-hiroo-pos` (proxy Express `/api/ai/*` dan tampilan `OwnerAiAssistant.tsx` pada tab `Asisten AI`) sudah tersedia sesuai [PRD_AE.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/PRD_AE.md).

---

## Bagian 1: Mode Demo (`AE_RUNTIME_MODE=demo_csv`)

Mode Demo ibarat **simulator pesawat**: seluruh mesin AI dan logika guardrail tetap menyala beneran, tetapi bahan bakar datanya diambil dari file snapshot CSV/JSON sintetis yang sudah jadi di folder [AE_CAPSTONE/data/demo_snapshot](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/data/demo_snapshot) (atau folder output [DS_CAPSTONE/outputs/demo](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/outputs/demo)).

### 1.1 Data Flow Diagram (DFD) Sederhana — Mode Demo

*(Untuk seluruh anggota tim: melihat dari mana file berasal, diproses menjadi apa, dan keluar sebagai apa.)*

```mermaid
flowchart TD
    subgraph S1["Sumber Data Demo dan Model ML"]
        DSOFF["Pipeline Offline DS - src/pipeline.py"] -->|"Ekspor snapshot 121 hari"| SNAP["Folder demo_snapshot - CSV dan JSON"]
        SNAP -->|"Baca data periode & payment"| DSCL["Konektor DS - ds_client.py"]
        ML["Artefak Model AE-1 - models/forecast_latest.json (json_artifact)"]
    end

    subgraph S2["Validasi Request Masuk"]
        USER["Owner / Pemanggil API - Pertanyaan, Skill, Tanggal"] -->|"POST /ai/ask, insights, bundling"| GATE["Guardrail & Date Parser - topic_guardrail & date_parser"]
        GATE -.->|"Topik selisih kas atau tutup shift"| REDIR["Balas Cepat Tanpa LLM - redirected_to_dashboard"]
    end

    subgraph S3["Pemrosesan Gen AI Stateless & Output"]
        DSCL -->|"KPI, harian, menu, payments"| GENAI["Otak Gen AI Stateless - genai_service.py"]
        ML -->|"Proyeksi permintaan 1-14 hari"| GENAI
        GATE -->|"Intent valid, tanggal WIB, question_focus"| GENAI
        GENAI -.->|"Intent omzet_harian atau Tunai vs QRIS"| DET["Balas Deterministik Data DS - llm_called: false"]
        GENAI -->|"Kirim data agregat & owner_question"| GEM["Google Gemini API - gemini-2.5-flash, timeout 6s"]
        GEM -->|"JSON terstruktur"| GENAI
        GEM -.->|"Jika timeout atau gagal"| FB["Fallback Template Otomatis"]
        FB -->|"Narasi aman terstruktur"| GENAI
        GENAI -->|"Respons JSON final"| OUT["Output JSON API AE - is_synthetic: true, synthetic_csv"]
    end
```

#### 1.1.1 DFD Level 0 (Context Diagram) — Mode Demo

*(Menunjukkan batas sistem layanan AI AE dalam mode demo terhadap entitas eksternal sebelum dipecah ke Level 1.)*

```mermaid
flowchart TD
    E1["Entitas: Owner / Penguji API"] -->|"Request ask, insights, bundling, forecast + parameter tanggal"| SYS(["0.0 Sistem Layanan AI AE - Mode Demo"])
    SYS -->|"Respons JSON AI - is_synthetic: true, synthetic_csv"| E1
    SYS -->|"Ringkasan data demo + owner_question - timeout 6s"| E2["Entitas: Google Gemini API"]
    E2 -->|"Narasi & rekomendasi terstruktur JSON"| SYS
```

#### 1.1.2 DFD Level 1 — Mode Demo

*(Dekomposisi proses `0.0` menjadi proses `1.0` hingga `6.0` beserta aliran data ke Data Store `D1` dan `D2`.)*

```mermaid
flowchart TD
    E1["Entitas: Owner / Penguji API"] -->|"Header x-service-key & body request"| P1(["1.0 Validasi Keamanan & Skema Input - security.py & schemas"])
    P1 -->|"Request tervalidasi"| P2(["2.0 Resolusi Tanggal & Guardrail Topik - date_parser & topic_guardrail"])
    P2 -.->|"Topik selisih kas atau tutup shift"| E1

    D1[("D1: Snapshot Data Demo DS - CSV & KPI JSON")] -->|"KPI, daily, menu, payment 121 hari"| P3(["3.0 Pembacaan & Agregasi Data Demo - ds_client.py"])
    D2[("D2: Artefak Statis AE-1 - models/forecast_latest.json")] -->|"Proyeksi permintaan menu 1-14 hari"| P4(["4.0 Penyajian Prediksi Permintaan ML - ml_service.py"])

    P2 -->|"Intent valid, tanggal referensi, question_focus"| P5(["5.0 Kalkulasi Deterministik & Guardrail Bundling - genai_service"])
    P3 -->|"Data metrik periode & payment exact"| P5
    P4 -->|"Daftar menu prioritas & proyeksi stok"| P5

    P5 -.->|"Intent omzet_harian - llm_called: false"| E1
    P5 -->|"Konteks bisnis ringkas + batas bundling"| P6(["6.0 Orkestrasi Prompt Gemini & Fallback - llm_client"])

    P6 -->|"Prompt bisnis & owner_question"| E2["Entitas: Google Gemini API"]
    E2 -->|"Respons terstruktur LLM"| P6
    P6 -->|"JSON final - generation_mode & is_synthetic: true"| E1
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
        REACT["Container: Frontend React\n(Vite :3000 - OwnerAiAssistant.tsx)"]
        EXPRESS["Container: Express Proxy\n(Node.js :4000 - /api/ai/*)"]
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
   - **Snapshot DS ([AE_CAPSTONE/data/demo_snapshot/](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/data/demo_snapshot)):** berisi data penjualan sintetis selama 121 hari (`2026-08-01` s/d `2026-11-29`), yaitu `kpi_reference.json`, `daily_reference.csv`, `menus.csv`, `menu_reference.csv`, `menu_daily_reference.csv`, dan `payment_reference.csv`. `config.py` memprioritaskan folder snapshot AE ini terlebih dahulu sebelum fallback ke `DS_CAPSTONE/outputs/demo` (tetap bisa di-override lewat `AE_DEMO_DIR`).
   - **Artefak Prediksi AE-1 (`ml_service.py`):** di Mode Demo, `ml_service` khusus membaca `models/forecast_latest.json` (`model_mode: "json_artifact"`, atau fallback `contracts/sample_forecast_output.json`) **tanpa mengimpor library ML berat** sehingga tetap lolos batas `< 250 MB` Vercel.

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
flowchart TD
    subgraph S1["Sumber Data POS Aktual & Servis DS"]
        DB[("Database POS Aktual - MySQL / PostgreSQL")] -->|"Query READ ONLY tanpa PII & qris_account"| DSAPI["Service Data Science - ds_api prepare & summarize"]
        DSAPI -->|"Jalur A: GET /analytics/dashboard"| CLIENT["Konektor DS di AE - ds_client.py"]
        DSAPI -.->|"Jalur B Fast-Path: Express fetch DS dulu"| EXP["Express Backend - /api/ai & /api/analytics"]
        EXP -.->|"Kirim analytics_payload di body"| CLIENT
        DSAPI -.->|"Jika DB atau DS mati"| ERR503["HTTP 503 - Dilarang fallback ke dummy"]
        DSAPI -->|"GET /analytics/menu-daily (28 hari)"| ML["Inferensi Live AE-1 - best_forecast_model.joblib (lazy import)"]
    end

    subgraph S2["Autentikasi Owner & Guardrail Request"]
        OWNER["Owner Dashboard React - Filter & Chat AI"] -->|"JWT Cookie role owner"| EXP
        EXP -->|"Forward dengan header x-service-key"| GATE["Guardrail & Date Parser - Tanggal WIB nyata"]
    end

    subgraph S3["Pemrosesan Gen AI Real-Time & Output"]
        CLIENT -->|"KPI, daily, menus, payments akurat"| GENAI["Otak Gen AI Stateless - genai_service.py"]
        ML -->|"Proyeksi permintaan menu ke depan"| GENAI
        GATE -->|"Intent & validasi tanggal WIB"| GENAI
        GENAI -->|"Data agregat riil + owner_question"| GEM["Google Gemini API - gemini-2.5-flash, timeout 6s"]
        GEM -->|"JSON terstruktur"| GENAI
        GEM -.->|"Jika timeout atau gagal"| FB["Fallback Template Aman"]
        FB -->|"Narasi terstruktur"| GENAI
        GENAI -->|"Respons JSON - is_synthetic: false"| EXP
        EXP -.->|"Simpan ke localStorage atau DB opsional"| EXPDB[("DB Cloud POS - Riwayat Chat Opsional")]
        EXP -->|"JSON respons ke UI"| OWNER
    end
```

#### 2.1.1 DFD Level 0 (Context Diagram) — Mode Production

*(Menunjukkan seluruh entitas eksternal termasuk isolasi Kasir POS di batas sistem produksi Tongkrongan Hiroo.)*

```mermaid
flowchart TD
    E1["Entitas: Owner Web POS"] -->|"Login JWT, filter tanggal, pertanyaan AI"| SYS(["0.0 Sistem Layanan AI Tongkrongan Hiroo"])
    SYS -->|"Dashboard analitik, forecast, saran AI riil"| E1
    E2["Entitas: Kasir POS"] -->|"Percobaan akses endpoint AI"| SYS
    SYS -.->|"Ditolak keras HTTP 403 Forbidden"| E2
    SYS -->|"Ringkasan data POS riil + owner_question"| E3["Entitas: Google Gemini API"]
    E3 -->|"Narasi & rekomendasi terstruktur JSON"| SYS
```

#### 2.1.2 DFD Level 1 — Mode Production

*(Dekomposisi proses `0.0` menjadi proses `1.0` hingga `7.0` beserta interaksi terhadap `D1 Database POS Aktual`, `D2 Artefak Model & Katalog AE`, dan `D3 localStorage Browser`.)*

```mermaid
flowchart TD
    E1["Entitas: Owner Web POS"] -->|"JWT Cookie & payload chat/insight"| P1(["1.0 Kontrol Akses POS & Proxy AI - Express"])
    E2["Entitas: Kasir POS"] -.->|"Ditolak HTTP 403 Forbidden"| P1
    P1 -->|"Forward request + x-service-key"| P2(["2.0 Validasi Antar-Servis, WIB & Guardrail - ae_api"])
    P2 -.->|"Topik selisih kas atau tutup shift"| P1

    D1[("D1: Database POS Aktual - menus, orders, order_items, payments")] -->|"Query REPEATABLE READ + READ ONLY"| P3(["3.0 Pengambilan & Wrangling Data POS - ds_api & ds_client"])
    P1 -.->|"Jalur B: analytics_payload opsional"| P3
    P3 -.->|"DB/DS gagal -> HTTP 503 wajib"| P1

    D2[("D2: Model Terlatih AE-1 & Katalog - best_forecast_model.joblib + menus.csv")] -->|"Inferensi live via /analytics/menu-daily (1-14 hari)"| P4(["4.0 Penyajian Prediksi Permintaan ML - ml_service"])

    P2 -->|"Intent valid, tanggal WIB, question_focus"| P5(["5.0 Pengolahan Deterministik & Guardrail Bundling"])
    P3 -->|"KPI, daily, menus, payments riil"| P5
    P4 -->|"Forecast permintaan & konteks stok"| P5

    P5 -.->|"Intent omzet_harian - llm_called: false"| P1
    P5 -->|"Konteks bisnis tervalidasi"| P6(["6.0 Generasi Narasi AI & Fallback - llm_client"])
    P6 -->|"Ringkasan agregat + owner_question"| E3["Entitas: Google Gemini API"]
    E3 -->|"JSON terstruktur"| P6
    P6 -->|"Respons JSON - is_synthetic: false"| P1

    P1 -->|"Payload JSON final ke UI"| P7(["7.0 Persistensi Riwayat Chat Owner - OwnerAiAssistant.tsx"])
    P7 -->|"Simpan riwayat chat per userId"| D3[("D3: localStorage Browser")]
    P7 -->|"Render bubble chat & insight ke layar"| E1
```

### 2.2 Sequence Diagram — Mode Production

*(Khusus koordinasi developer FS ↔ DS ↔ AE: memperlihatkan mekanisme autentikasi, dua jalur pengambilan data DS, error `503` jika DB mati, pemrosesan stateless di `ae_api`, serta penyimpanan riwayat chat di browser/DB POS.)*

```mermaid
sequenceDiagram
    autonumber
    participant UI as Frontend React - Owner
    participant EXP as Backend Express - api ai
    participant EXPDB as DB Cloud POS - Opsional
    participant DS as FastAPI DS - ds_api 8000
    participant DB as Database POS Aktual
    participant AE as FastAPI AE - ae_api 8001
    participant LLM as Gemini API

    UI->>EXP: Request AI - cookie JWT hiroo_token dan loading lock
    EXP->>EXP: Cek requireAuth dan requireRole owner - 403 jika cashier

    alt Jalur B Fast-Path Vercel - Express ambil DS dulu
        EXP->>DS: GET analytics dashboard start_date end_date - x-service-key
        DS->>DB: Transaksi REPEATABLE READ READ ONLY ambil kolom FIELDS
        alt DB gagal atau tidak terjangkau
            DS-->>EXP: HTTP 503 Analytics unavailable
            EXP-->>UI: Tampilkan pesan layanan data tidak tersedia
        else DB sukses
            DB-->>DS: Rows bersih tanpa PII dan qris_account
            DS->>DS: prepare dan summarize - payments exact, is_live_music null
            DS-->>EXP: JSON analytics - data_source hiroo_actual_db
            EXP->>AE: POST ai endpoint beserta analytics_payload - x-service-key
        end
    else Jalur A Standard - Express langsung panggil AE
        EXP->>AE: POST ai endpoint tanpa analytics_payload - x-service-key
        AE->>DS: GET analytics dashboard - timeout 3.5 detik
        alt DS_API_URL kosong atau DS mati timeout
            AE-->>EXP: HTTP 503 ServiceUnavailableError - dilarang pakai demo CSV
            EXP-->>UI: HTTP 503
        else DS sukses
            DS-->>AE: JSON analytics hiroo_actual_db
        end
    end

    Note over AE: Mulai pemrosesan di dalam ae_api
    AE->>AE: get_reference_date = hari ini nyata Asia Jakarta WIB
    AE->>AE: Validasi tanggal dan topic_guardrail

    alt Topik selisih_kas atau tutup shift
        AE-->>EXP: 200 OK redirected_to_dashboard, llm_called false
    else Topik omzet_harian atau Tunai vs QRIS
        AE-->>EXP: 200 OK jawaban deterministik dari payments dan kpi DS
    else Butuh narasi AI - insights, bundling, tren, promo
        AE->>AE: Gabungkan prediksi AE-1, guardrail bundling, question_focus
        AE->>LLM: Kirim ringkasan agregat dan owner_question - timeout 6 detik
        alt Gemini sukses
            LLM-->>AE: Output terstruktur
            AE-->>EXP: 200 OK generation_mode llm_gemini, is_synthetic false
        else Gemini timeout atau gagal
            AE-->>EXP: 200 OK generation_mode fallback_template
        end
    end

    EXP-->>UI: 200 OK JSON success true dan data
    UI->>UI: Simpan riwayat bubble ke localStorage
    EXP-->>EXPDB: Opsional catat log riwayat chat ke DB POS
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

    subgraph AE_SVC["Service AI Engineering (AE_CAPSTONE - Server Python/Docker)"]
        AEAPI["Container: ae_api (FastAPI via uvicorn)\nMode actual_db: .joblib live + AE-2 + Guardrails"]
        AE_ART["Artefak Model & Katalog\n(models/best_forecast_model.joblib & menus.csv)"]
        AEAPI -->|"Lazy Load Model .joblib"| AE_ART
    end

    GEMINI["External System: Google Gemini API\n(Model Flash via HTTPS)"]

    OWNER -->|"HTTPS"| REACT
    EXPRESS -->|"GET /analytics/* (x-service-key)"| DSAPI
    EXPRESS -->|"POST /ai/* & GET /ai/forecast (x-service-key)"| AEAPI
    AEAPI -->|"GET /analytics/dashboard & /analytics/menu-daily"| DSAPI
    AEAPI -->|"HTTPS (GEMINI_TIMEOUT_SEC)"| GEMINI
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

## Bagian 3: Integrasi Codebase, Kontrak API, & Spesifikasi Teknis

### 3.1 Keselarasan Codebase `tongkrongan-hiroo-pos` & Topologi Layanan
- **Stack Aplikasi POS (`tongkrongan-hiroo-pos`):**
  - **Frontend (`client/`):** React `19` + Vite `8` + TypeScript + Tailwind CSS `4` (`:3000`); proxy Vite meneruskan `/api` dan `/uploads` ke Express (`:4000`). Tab AI berada di [OwnerAiAssistant.tsx](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo-pos/client/src/components/OwnerAiAssistant.tsx) (memakai komponen gaya `.hiroo-card` + kelas `no-print`) melalui klien API [aiApi.ts](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo-pos/client/src/lib/aiApi.ts).
  - **Backend (`server/`):** Node.js ESM + Express `4.21` (`:4000`), autentikasi JWT `httpOnly` cookie (`hiroo_token`, 12 jam) dengan `requireAuth` & `requireRole('owner')` di [auth.js](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo-pos/server/src/middleware/auth.js), membungkus respons menjadi `{ "success": true, "data": ... }` atau `{ "success": false, "message": "..." }` melalui [aiProxyService.js](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo-pos/server/src/services/aiProxyService.js) & [ai.js](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo-pos/server/src/routes/ai.js).
  - **Database (`database/`):** MySQL 8 (`tongkrongan_hiroo_pos`) dengan 7 tabel inti (`roles`, `users`, `menus`, `shifts`, `orders`, `order_items`, `payments`). `menus.category` memakai `ENUM('Kopi', 'Non-Kopi', 'Makanan', 'Cemilan')`.
- **Topologi Pemisahan Layanan (`DS` vs `AE` vs `POS`):**
  - `ds_api` (`:8000`) dan `ae_api` (`:8001`) dipisah demi isolasi kegagalan dan dependensi; di dalam `ae_api`, modul ML (`AE-1`) dan Gen AI (`AE-2`) digabung sebagai *modular monolith* (`app.include_router`) agar integrasi Express hanya memerlukan satu `AE_API_URL` dan `AE_API_KEY`.
  - Frontend React tidak pernah menghubungi `ds_api`, `ae_api`, atau Gemini API secara langsung (*API Gateway / BFF pattern* lewat Express).

### 3.2 Aturan Teknis Data DS & Antarmuka UI Owner
1. **Aturan Metodologi Data DS:**
   - Gunakan `menu_id` sebagai kunci stabil (jangan hardcode jumlah menu `13` dan jangan menjadikan nama menu sebagai primary key).
   - Nilai `is_live_music = null` (ketika tabel `events` tidak tersedia di DB POS) diperlakukan eksplisit sebagai `"tidak diketahui"` (`-1` di fitur ML), bukan `0`.
   - *Zero-fill* (`units_sold = 0`) hanya menandakan tidak ada order valid; pengecekan DB nyata memperhatikan `menus.is_active = 1`, `menus.is_available = 1`, dan `shifts.business_date`.
   - *Anti-leakage*: fitur historis dihitung memakai `shift(1)` sebelum cutoff (dilarang memakai `revenue` hari target).
2. **Spesifikasi Teknis UI Owner (`OwnerAiAssistant.tsx`):**
   - Antarmuka chat *single-turn* menyimpan maks `30` riwayat percakapan terakhir di `localStorage` browser (`hiroo_ai_chat_history_{userId}`), tanpa `input[type="date"]`, menonaktifkan tombol kirim saat *loading*, dan tidak mengirim riwayat chat ke backend.
   - Menyediakan 2 *skill chips* (`ringkasan_tren`, `saran_promo`) dan tidak menampilkan tombol contoh topik selisih kas atau tutup shift.
   - Merender `period_resolution_note` di awal balasan bot dan label metadata `DD-MM-YYYY - {source_label}` (beserta kontrol prediksi permintaan per menu & rentang `7`/`14` hari).

### 3.3 Kebutuhan Fungsional (`Functional Requirements`)

| Kode | Endpoint / Komponen | Perilaku yang Diwajibkan (Mode Demo & Production) |
| :--- | :--- | :--- |
| **SRS-F01** | `GET /health` | Menampilkan status server, `model_loaded`, `model_mode` (`json_artifact` / `joblib` / `contract_stub`), dan `llm_configured`. |
| **SRS-F02** | `GET /ai/forecast` | Mengembalikan prediksi permintaan per menu untuk `horizon_days` (`1..14`, default `7`) dan filter opsional `menu_id` positif. |
| **SRS-F03** | `POST /ai/insights` | Menghasilkan ringkasan eksekutif & catatan operasional berbasis data DS (`kpi`, `daily`, `menus`, `payments` / `payment_reference`) + proyeksi AE-1. |
| **SRS-F04** | `POST /ai/bundling` | Menghasilkan maksimal `1..3` paket bundling (default `2`) pasangan menu `hero` + `slow_moving` yang lolos guardrail harga ketat. |
| **SRS-F05** | `POST /ai/ask` | Chat **Single-Turn Stateless** (hemat token, meneruskan `owner_question` ke Gemini tanpa mengirim riwayat chat lama) untuk 3 intent analitik: `ringkasan_tren`, `saran_promo`, dan `omzet_harian` (termasuk pertanyaan **Tunai vs QRIS**). |
| **SRS-F06** | `topic_guardrail.py` | Pertanyaan di luar cakupan kafe ditolak (`rejected_out_of_scope`); pertanyaan `selisih kas`, `tutup shift`, `tekor`, `uang laci` dialihkan ke Dashboard (`redirected_to_dashboard`, `llm_called: false`). |
| **SRS-F07** | `bundling_guardrail.py` | Diskon paket promo wajib `<= 15%`, potongan maksimal `<= Rp4.000`, harga promo `>= (Harga Hero + Rp5.000)`, kategori valid 4 enum (`Kopi`, `Non-Kopi`, `Makanan`, `Cemilan`), serta dilarang menyebut klaim HPP/margin/laba bersih. |

### 3.4 Kebutuhan Non-Fungsional (`Non-Functional Requirements`)

| Aspek | Batasan & Aturan Wajib |
| :--- | :--- |
| **Keamanan Antar-Servis** | Semua endpoint `/ai/*` (selain `/health`) wajib menyertakan header `x-service-key` yang cocok dengan `AE_API_KEY` (`HTTP 401` jika salah, `HTTP 503` jika belum dikonfigurasi). |
| **Kontrol Akses POS (Target PRD)** | Di backend Express POS, rute `/api/ai/*` hanya boleh diakses oleh akun ber-role `owner` (`cashier` ditolak `HTTP 403`). |
| **Privasi Data LLM** | Prompt ke Gemini dilarang memuat nama pelanggan, password/akun kasir, atau detail rekening QRIS, serta dilarang membocorkan nama variabel internal (`is_synthetic`, `payments`, `payment_reference`, `candidates`). |
| **Timeout & Ketahanan** | Pemanggilan Gemini memakai default `GEMINI_TIMEOUT_SEC=6.0` detik (dapat diatur lewat `.env` sesuai environment; disarankan `<= 6` detik di Vercel Mode 1 agar aman di bawah batas `10` detik); jika gagal, wajib turun ke `fallback_template` per topik. |
| **Sifat Stateless & Riwayat Chat** | `ae_api` memproses setiap request secara *stateless* tanpa cache/cooldown di backend; proteksi klik ganda memakai *loading state* di UI, dan riwayat percakapan Owner disimpan di `localStorage` browser (siap migrasi ke DB POS). |
| **Pemisahan Dependensi 2-Mode** | `AE_CAPSTONE/requirements.txt` dijaga ramping `< 250 MB` (*unzipped*) untuk Vercel Mode 1 (`demo_csv` + `forecast_latest.json`), sedangkan Mode 2 (`actual_db` + `.joblib`) memakai *lazy import* dengan dependensi di `requirements-ml.txt`. |

### 3.5 Matriks Verifikasi Teknis & Error Code Baku
- **Kode Error API:** `401` (`Invalid service key`), `422` (rentang tanggal > 367 hari / terbalik, `horizon_days` di luar `1..14`, `menu_id` bukan integer positif / `bool`, atau `question` & `skill` kosong di `/ai/ask`), `404` (`menu_id` tidak ditemukan), `503` (DS API / DB / `.joblib` tidak tersedia pada `actual_db`), `403` (akses `/api/ai/*` Express oleh role `cashier`).
- **Uji Kepatuhan Teknis:** Ukuran bundle Mode 1 (`requirements.txt`) terukur `< 250 MB` *unzipped*; `ml_service.py` bebas top-level import `joblib`/`pandas`/`numpy`/`sklearn`.

---

## Bagian 4: Kontrak Data & Spesifikasi API (`snake_case` Standar)

Seluruh komunikasi internal (`AE-1 -> AE-2`) dan eksternal (`ae_api -> Express -> React`) wajib memakai kunci JSON **`snake_case` bahasa Inggris**.

### 4.1 Kontrak Internal: Output AE-1 (ML) $\rightarrow$ Input AE-2 (Gen AI)
```json
{
  "contract_version": "1.0",
  "generated_at": "2026-11-30T00:30:00+07:00",
  "data_source": "synthetic_csv",
  "is_synthetic": true,
  "model_meta": {
    "model_name": "Random Forest (n=200, depth=4)",
    "model_version": "v1.0-rf",
    "forecast_horizon_days": 7,
    "evaluation_metrics": {
      "mae_units": 1.9944,
      "rmse_units": 2.5834,
      "wape_pct": 38.59
    }
  },
  "menu_forecasts": [
    {
      "menu_id": 1,
      "menu_code": "KOP-01",
      "menu_name": "Es Kopi Susu Hiroo",
      "category": "Kopi",
      "official_price_idr": 18000,
      "predicted_total_units": 77.1,
      "daily_predictions": [
        {
          "date": "2026-11-30",
          "day_name": "Monday",
          "is_weekend": false,
          "is_live_music": null,
          "predicted_units": 9.24
        }
      ]
    }
  ]
}
```

### 4.2 Kontrak Endpoint FastAPI AE (`ae_api`, Port `8001`)
1. **`GET /health`** *(publik, tanpa service key)*
   - Respons `200`: `{ "status": "ok", "model_loaded": true, "model_mode": "json_artifact", "llm_configured": true }` *(nilai `model_mode`: `"json_artifact"` pada Mode 1 `demo_csv`, `"joblib"` pada Mode 2 `actual_db`, atau `"contract_stub"` / `"joblib_unavailable"`)*
2. **`GET /ai/forecast?horizon_days=7&menu_id=1`** *(header `x-service-key`)*
   - Parameter opsional `menu_id` (integer positif, tolak `bool`) dan `horizon_days` (`1..14`, default `7`).
   - Mengembalikan payload kontrak §4.1 yang difilter/disesuaikan.
3. **`POST /ai/insights`** *(header `x-service-key`)*
   - Body JSON: `{ "start_date": "2026-11-01", "end_date": "2026-11-29", "question_focus": null, "analytics_payload": null }` *(jika `analytics_payload` dikirim oleh Express dari hasil DS/DB, `ae_api` melewati panggilan HTTP ke `ds_api`)*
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
         "forecast_top_next_7d": [{ "menu_id": 1, "menu_name": "Es Kopi Susu Hiroo", "predicted_units": 77.1 }]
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
   - Body JSON: `{ "start_date": "2026-11-01", "end_date": "2026-11-29", "max_bundles": 2, "question_focus": null, "analytics_payload": null }`
   - Respons `200`:
     ```json
     {
       "contract_version": "1.0",
       "generated_at": "2026-11-30T00:35:10+07:00",
       "data_source": "synthetic_csv",
       "is_synthetic": true,
       "generation_mode": "llm_gemini",
       "data_disclaimer": "Rekomendasi promo dihitung berdasarkan harga jual resmi dan data sintetis demo (bukan transaksi aktual Hiroo), tanpa klaim HPP/margin.",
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
   - Respons `200`:
     ```json
     {
       "contract_version": "1.0",
       "generated_at": "2026-11-30T11:00:00+07:00",
       "status": "answered",
       "intent": "omzet_harian",
       "period": { "start_date": "2026-11-29", "end_date": "2026-11-29" },
       "period_resolution_note": "Periode dibaca: 29-11-2026 (data acuan hari ini).",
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
   - Nilai `status`: `"answered"` | `"redirected_to_dashboard"` | `"rejected_out_of_scope"`.
   - Nilai `intent`: `"ringkasan_tren"` | `"saran_promo"` | `"omzet_harian"` | `"redirect_payment_or_shift"` | `"out_of_scope"`.

---

### Lampiran: Ringkasan Perbedaan Cepat Mode Demo vs Production

| Poin Pembanding | Mode 1: Demo Statis (`AE_RUNTIME_MODE=demo_csv`) | Mode 2: Production (`AE_RUNTIME_MODE=actual_db`) |
| :--- | :--- | :--- |
| **Sumber Data (AE-2)** | CSV & JSON di `AE_CAPSTONE/data/demo_snapshot/` | Database POS via `DS_API_URL` (`GET /analytics/dashboard`) atau `analytics_payload` |
| **Model Prediksi ML (AE-1)** | `models/forecast_latest.json` (`model_mode: "json_artifact"`, tanpa import ML) | `models/best_forecast_model.joblib` (`model_mode: "joblib"` + `GET /analytics/menu-daily`) |
| **Hosting & Dependensi** | Vercel Serverless `< 250 MB` (`requirements.txt`) | Server Python/Docker (`requirements-ml.txt`) |
| **Acuan "Hari Ini"** | `2026-11-29` (ujung data demo) | Tanggal hari ini nyata (`Asia/Jakarta` WIB) |
| **Field `payments`** | Hanya terisi jika filter penuh `2026-08-01..2026-11-29` | Selalu terisi akurat sesuai `start_date..end_date` |
| **Field `payment_reference`** | Terisi sebagai konteks 121 hari saat filter sempit | Tidak diperlukan (`null`) |
| **Status `is_synthetic`** | `true` (`synthetic_csv`) | `false` (`hiroo_actual_db`) |
| **Jika DS/DB Putus** | Tidak bergantung DS API (tetap jalan lokal) | Wajib gagal cepat **`HTTP 503`** (dilarang pakai data dummy) |
