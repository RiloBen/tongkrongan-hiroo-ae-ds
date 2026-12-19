# Aturan Kerja Ruang Lingkup Workspace (Tongkrongan Hiroo)

## 1. Kedisiplinan Ruang Lingkup Modifikasi Berkas (Strict File Scope Adherence)
1. **Patuhi Batasan Instruksi Secara Ketat**:
   - Jika pengguna secara eksplisit meminta pembuatan atau pengubahan tipe berkas tertentu (misalnya: *"buat file md khusus..."*), **HANYA** buat atau ubah berkas yang diminta tersebut.
   - **DILARANG KERAS** memodifikasi, mengisi, atau menimpa berkas lain yang tidak diminta (seperti file template CSV, skrip pipeline, kode backend, atau konfigurasi) sebagai "inisiatif tambahan" atau "bonus".
2. **Saran Lanjutan Melalui Teks**:
   - Jika ada tindakan lanjutan yang relevan (misalnya mengisi template CSV atau memperbarui kode lain), **cukup sarankan secara tertulis** pada respon teks dan tanyakan persetujuan pengguna sebelum mengeksekusinya.

## 2. Larangan Modifikasi Direktori Data Science (`hiroo_ds_capstone`)
1. **Status Read-Only Mutlak**:
   - **DILARANG KERAS** membuat, mengedit, memodifikasi, menimpa (*overwrite*), memindahkan, atau menghapus berkas dan folder apapun di dalam direktori `hiroo_ds_capstone/` (termasuk subdirektori `data/`, `docs/`, `notebooks/`, `outputs/`, `src/`, maupun berkas template di dalamnya).
2. **Batas Kewenangan Tim**:
   - Direktori `hiroo_ds_capstone/` sepenuhnya merupakan ranah kerja dan wewenang tim Data Science (DS). Tim AI Engineer hanya diizinkan membaca (*read-only*) data olahan dan dokumentasi di dalamnya sebagai bahan baku pemodelan.
3. **Lokasi Kerja AI Engineer**:
   - Seluruh artefak, skrip baru, pemetaan data (*data mapping*), dan eksperimen model Machine Learning/AI harus ditempatkan di luar direktori `hiroo_ds_capstone/` (misalnya pada root workspace atau folder khusus milik AI Engineer).
