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

## 2. Ringkasan Sumber Data & Tata Kelola Data (`DS_CAPSTONE`)

Berdasarkan serah terima di [DS_CAPSTONE/README.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/DS_CAPSTONE/README.md), tim DS menyediakan **dataset sintetis POS-native** yang strukturnya selaras dengan database `tongkrongan_hiroo_pos` untuk fase demo, serta layanan DS API untuk data operasional riil:

- **Statistik Acuan Demo (`2026-08-01` s/d `2026-11-29`, 121 hari):** `13` menu awal (`Kopi`, `Non-Kopi`, `Cemilan`, `Makanan`; harga `Rp5.000`–`Rp25.000`), `4.304` order valid terbayar (`Rp127.112.000`, `8.012` unit, `AOV = Rp29.533,46`; Tunai `Rp70.285.000` & QRIS `Rp56.827.000`). Menu terlaris demo: *Es Kopi Susu Hiroo* (`1.314` unit); volume terendah: *Nasi Ayam Katsu Sambal* (`333` unit) & *Mie Goreng Spesial Hiroo* (`371` unit).
- **Prinsip Tata Kelola Data (Wajib Dipatuhi):**
  1. **Kunci Menu Stabil:** Gunakan ID menu sebagai identitas utama (tidak meng-hardcode jumlah menu tetap `13`).
  2. **Kejujuran Status *Live Music* & Data Kosong:** Status jadwal yang belum tercatat di database (`null`) berarti *"tidak diketahui"*, bukan *"tidak ada"*; ketiadaan transaksi (`0`) bukan bukti menu nonaktif.
  3. **Bebas Kebocoran Data Masa Depan (*Anti-Leakage*):** Prediksi hari target dilarang memakai informasi penjualan/pendapatan hari yang sama atau masa depan.
  4. **Penanganan Kegagalan Tegas:** Jika tidak ada transaksi valid (`has_data = false`), sistem tidak mengarang angka; jika koneksi sumber data production terputus, sistem wajib gagal eksplisit tanpa diam-diam kembali ke data demo.

*(Rincian daftar file CSV/JSON, definisi field teknis, dan aturan preprocessing berada di [SRS.md §3.2](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/SRS.md) dan [AE_CAPSTONE/README.md §3–4](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/README.md).)*

---

## 3. Gambaran Arsitektur Produk & Integrasi Lintas-Tim

Untuk menjaga stabilitas kasir dan kemudahan integrasi tim DS, AE, dan Fullstack, sistem menggunakan pola layanan terpisah dengan 2 mode operasi:

1. **Pintu Masuk Tunggal di Backend POS:** Antarmuka Owner berkomunikasi hanya lewat Backend Express POS (hak akses khusus role `owner`); kasir diblokir keras dan kredensial AI tidak pernah dikirim ke browser.
2. **Isolasi Servis Data (`ds_api`) vs Kecerdasan Buatan (`ae_api`):** Pengolahan data transaksi dipisahkan dari layanan ML (`AE-1`) dan Gen AI (`AE-2`), sehingga gangguan pada API LLM atau model ML tidak mengganggu endpoint data maupun kasir.
3. **Arsitektur 2-Mode (`demo_csv` vs `actual_db`):**
   - **Mode 1 — Demo Statis:** Memakai snapshot demo mandiri & artefak prediksi ringan agar tetap kompatibel di platform serverless berbatas ukuran (`< 250 MB`).
   - **Mode 2 — Production Live:** Terhubung *read-only* ke database POS melalui layanan DS dan menjalankan inferensi live model `.joblib` terbaru.

*(Topologi port, struktur folder kode `AE_CAPSTONE/`, pemisahan dependensi `requirements.txt` vs `requirements-ml.txt`, dan diagram C4/Sequence dijelaskan lengkap di [SRS.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/SRS.md) dan [AE_CAPSTONE/README.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/README.md).)*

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
- **FR-AE-09 — Pemrosesan *Stateless*, Anti-Spam Klik, & *Fallback* Per-Topik:**
  - Layanan AI memproses setiap permintaan secara mandiri (*stateless*) sehingga pertanyaan dengan fokus berbeda tetap dijawab sesuai topik dan konteks masing-masing tanpa tertahan cache/cooldown, sementara riwayat percakapan tetap tersimpan nyaman di sisi antarmuka Owner dan tombol kirim dikunci selama proses berlangsung.
  - Pemanggilan model bahasa eksternal memiliki batas waktu ketat serta mekanisme *fallback* otomatis sesuai topik aslinya (`omzet_harian`, `ringkasan_tren`, `saran_promo`) saat API timeout, error jaringan, atau kuota habis.

### 5.3 Modul Serving & Integrasi Fullstack (`AE-2` + `FS`)
- **FR-AE-10 — REST API Terproteksi & Dokumentasi Terbuka:** Seluruh endpoint AE berada di bawah FastAPI dengan autentikasi service key antar-layanan (menolak permintaan tanpa kunci valid).
- **FR-AE-11 — Proxy Khusus Owner:** Backend POS hanya meneruskan permintaan AI untuk akun ber-role `owner`, mendukung integrasi data terusan guna mempercepat respons, dan mengembalikan format respons standar aplikasi POS.

---

## 6. Ringkasan Antarmuka Layanan & Kontrak API

Seluruh skema payload JSON lengkap (`snake_case`), contoh request/response per endpoint, dan matriks kode status HTTP kini dikelola terpusat di **[SRS.md Bagian 4](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/SRS.md)**. Ringkasan fungsi endpoint utama:

| Endpoint | Peran & Kegunaan Utama | Akses |
|---|---|---|
| `GET /health` | Mengecek kesiapan layanan, mode model aktif (`json_artifact` vs `joblib`), dan kesiapan LLM. | Publik |
| `GET /ai/forecast` | Menyajikan proyeksi kebutuhan porsi `1..14` hari untuk seluruh menu aktif atau per `menu_id`. | `x-service-key` / Owner |
| `POST /ai/insights` | Menghasilkan ringkasan eksekutif, sorotan menu populer/lambat laku, konteks pembayaran, & proyeksi 7 hari. | `x-service-key` / Owner |
| `POST /ai/bundling` | Menghasilkan 1–3 rekomendasi paket *bundling* yang lolos batas diskon ketat (`<=15%` & `<=Rp4.000`). | `x-service-key` / Owner |
| `POST /ai/ask` | Chat *single-turn* dengan *topic guardrail*, *date parser*, dukungan Tunai vs QRIS, dan pengalihan topik kas/shift. | `x-service-key` / Owner |

---

## 7. Persyaratan Non-Fungsional (Level Produk)

1. **Keamanan Kredensial:** Seluruh API key layanan dan LLM disimpan di environment backend, tidak pernah dikirim ke browser, dan dilarang masuk log/repositori.
2. **Privasi Data Pelanggan & Kasir:** Data yang dikirim ke model LLM hanya berupa agregat penjualan dan komposisi metode bayar — dilarang memuat nama pelanggan, kredensial kasir, atau identitas rekening QRIS.
3. **Kinerja & Keandalan *Fallback*:** Prediksi permintaan merespons `< 1` detik, sementara layanan tanya-jawab & ringkasan AI wajib menyediakan batas timeout cepat + *fallback* deterministik yang sesuai topik sehingga fitur kasir tidak pernah terganggu.
4. **Dukungan 2-Mode Operasi (Demo Ringan vs Production Live):** Mendukung Mode Demo ringan yang kompatibel di serverless (`< 250 MB` tanpa library ML berat) maupun Mode Production dengan inferensi model `.joblib` live di server Python/Docker (rincian teknis paket ada di [AE_CAPSTONE/README.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/AE_CAPSTONE/README.md) & [SRS.md](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/SRS.md)).
5. **Pengalaman Pengguna Owner:** Menyajikan antarmuka percakapan *single-turn* yang ringkas, menyediakan pintasan topik utama tanpa kotak kalender terpisah, menampilkan penanda kejujuran sumber data (*sintetis vs aktual*) & periode data yang terbaca, menolak sopan topik di luar cakupan, dan menjaga bagian AI tidak ikut tercetak saat Owner mencetak laporan keuangan.

---

## 8. Rencana Kerja & Kriteria Penerimaan Produk

### 8.1 Jadwal Eksekusi Mengikuti `team_project_plan.md`
| Fase & Target | Fokus AE-1 (Model ML) | Fokus AE-2 (Gen AI & API) | Target Keluaran Bersama |
|---|---|---|---|
| **Minggu 2** *(Berjalan s/d 03/12)* | Eksplorasi data demo DS, preprocessing anti-leakage, latih baseline + ≥2 model `scikit-learn`, kunci format output ML. | Bangun struktur `AE_CAPSTONE/`, konektor DS, `/ai/insights`, `/ai/bundling`, & `/ai/ask` (*guardrail*, *date parser*, *fallback* per-topik). | Kontrak JSON terkunci; endpoint Gen AI berjalan pada data demo; guardrail & kelayakan ukuran demo teruji. |
| **Minggu 3** *(04/12–10/12)* | Finalisasi model terbaik, simpan `.joblib` + `forecast_latest.json`, susun tabel komparasi metrik di `README.md`. | Hubungkan output ML AE-1 + DS API (`actual_db` vs `demo_csv`) ke seluruh endpoint AI; siapkan uji 10 pertanyaan *out-of-context*. | Pipeline **DS → ML → Gen AI** tersambung end-to-end dalam arsitektur 2-mode. |
| **Minggu 4** *(11/12–17/12)* | Uji regresi model pada kasus batas (menu baru, status live music tak diketahui, data kosong). | Integrasikan UI Owner Dashboard `tongkrongan-hiroo-pos` lewat proxy Express `/api/ai/*` & simpan riwayat chat persisten. | Fitur Prediksi, Chat Single-Turn, Ringkasan Insight, & Saran Bundling aktif di Dashboard Owner; terisolasi dari kasir. |
| **Minggu 5** *(18/12+)* | Finalisasi dokumentasi model & `AE_CAPSTONE/README.md`. | Uji skenario lengkap lintas tim bersama FS & DS, dokumentasikan uji 10 pertanyaan *out-of-context*, demo ke Owner (Faiz), & perbaikan bug. | MVP final siap dinilai terhadap checklist Main Quest & Side Quest. |

### 8.2 Kriteria Penerimaan Produk (*Acceptance Criteria*)
1. **Keandalan Prediksi Stok:** Prediksi `1–14` hari selalu menghasilkan deret tanggal berurutan bernilai non-negatif dan konsisten antara rincian harian dengan total periode; Mode Production menjalankan inferensi `.joblib` live dari data DS dan gagal tegas bila layanan DS tidak aktif.
2. **Ketepatan Angka & Kejujuran Sumber:** Angka omzet, transaksi, top/slow menu, dan Tunai/QRIS pada jawaban AI selalu cocok 100% dengan data sumber (tidak ada angka fiktif), serta menandai data simulasi secara jelas.
3. **Kepatuhan Guardrail Promo:** Semua saran paket *bundling* mematuhi diskon `<= 15%`, maksimal `Rp4.000`, harga promo `>= (Harga Hero + Rp5.000)`, serta bebas klaim HPP/margin/laba bersih.
4. **Ketepatan Pembatasan Topik:** Minimal `10` pertanyaan di luar konteks bisnis ditolak sopan tanpa memanggil LLM; pertanyaan Tunai/QRIS dijawab dari data pembayaran; topik selisih kas/tutup shift diarahkan ke Rekap Shift Laporan Owner.
5. **Ketahanan *Fallback* & Isolasi Kasir:** Saat LLM gagal/timeout atau API key kosong, sistem tetap merespons terstruktur sesuai topik, akun kasir ditolak mengakses fitur AI, dan transaksi kasir POS berjalan normal tanpa gangguan.

*(Rincian verifikasi kode status HTTP dan batas ukuran bundle teknis tercantum pada [SRS.md §3.5](file:///c:/Users/rilob/BELAJAR%20PROGRAMMING/Asah%20Dicoding%202026/tongkrongan-hiroo/SRS.md).)*
