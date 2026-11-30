# Panduan Kerja Paralel AE-1 (Model Prediksi ML)

Folder ini diperuntukkan bagi **AE-1** untuk mengerjakan eksperimen, *preprocessing* anti-leakage, perbandingan minimal 2 model vs *baseline*, dan ekspor artefak model.

## Sumber Data Resmi (Read-Only)
Gunakan keluaran tim DS pada `../DS_CAPSTONE/`:
- `../DS_CAPSTONE/outputs/demo/menu_daily_reference.csv`
- `../DS_CAPSTONE/data/demo/events.csv`
- `../DS_CAPSTONE/data/demo/metadata.json`

## Aturan Wajib Model & Kontrak
1. **Patuhi Anti-Leakage:** Hitung `lag_*` dan `rolling_mean_*` per `menu_id` dengan `shift(1)` dan gunakan pemisahan latih/uji secara kronologis (*time-based split*). Jangan gunakan `revenue` hari target sebagai fitur.
2. **Penanganan `is_live_music`:** Di mode database nyata/demo DB, `is_live_music` bernilai `null`. Jangan menganggap `null` sebagai `0`.
3. **Kunci Stabil:** Gunakan `menu_id` (integer positif) sebagai kunci utama, jangan meng-hardcode jumlah menu tetap 13.
4. **Kompatibilitas Vercel (`< 250 MB`):** Hasil pengukuran menunjukkan `scikit-learn + scipy + numpy` melebihi `250 MB` *unzipped* di Vercel Serverless (`~259 MB` tanpa `pandas`, `~368 MB` dengan `pandas`), sedangkan runtime tanpa `sklearn`/`pandas` hanya **`37.82 MB`**. Karena itu:
   - Latih & evaluasi model di lokal/Colab menggunakan `../requirements-train.txt` (simpan `.joblib` untuk dokumentasi lokal).
   - Ekspor hasil inferensi `14` hari sesuai kontrak JSON §6.1 ke **`../models/forecast_latest.json`** agar `ae_api` di Vercel dapat melayani `/ai/forecast` dan `/ai/insights` dengan ukuran bundle `< 40 MB`.
5. **Validasi Kontrak Output:** Sebelum menyerahkan hasil ke `ae_api`, uji JSON keluaran model menggunakan `python ../contracts/validate_forecast_contract.py <file_json_anda>`.
