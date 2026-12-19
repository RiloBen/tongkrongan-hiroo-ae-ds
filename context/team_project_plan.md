**Dokumen Project Plan**  
**Asah 2026 led by Dicoding supported by GoTo**

**INSTRUKSI**
- Ini adalah project plan tim, bukan PRD_AE. PRD_AE hanya berfokus pada fitur yang dibuat role Next-Gen AI Engineer
- Faiz adalah owner Tongkrongan Hiroo

**ID Tim Capstone Project:** A26-CS011 

**Nama UMKM:** Tongkrongan Hiroo

**Bidang UMKM:** Kuliner F\&B

**Judul Use Case:** Sistem Manajemen Pesanan, Keuangan, dan Stok Barang Berbasis Web pada Tongkrongan Hiroo 

1. # **Ringkasan Eksekutif**

Tongkrongan Hiroo adalah kafe di bidang kuliner (F\&B) dengan menu berharga Rp5.000 hingga Rp25.000 per item. Berdasarkan wawancara dengan pemilik, pencatatan pesanan, transaksi, dan keuangan masih dilakukan manual dengan buku. Pada jam ramai, terutama malam minggu dengan live music, banyak transaksi tidak tercatat sehingga pemasukan yang tercatat berbeda dari uang yang diterima, dengan selisih hingga sekitar Rp600.000 per malam (keterangan lisan pemilik, belum diverifikasi dengan data).

Tim membangun aplikasi web pencatatan pesanan dan transaksi. Kasir memilih menu dan jumlah, melihat total otomatis, memilih metode pembayaran (tunai atau QRIS), lalu menyimpan transaksi ke database yang terhubung ke spreadsheet. Pemilik dan istri masuk melalui login dengan hak akses terbatas untuk melihat laporan pemasukan harian dan dashboard analitik; kasir tidak dapat membuka laporan keuangan. Aplikasi juga menyediakan pengelolaan menu. Sebagai pendukung, tim menyiapkan model prediksi tren penjualan dan ringkasan insight berbasis Generative AI, yang diuji dengan data dummy berdasarkan menu Hiroo.

Pengerjaan berlangsung empat minggu: alur utama ditargetkan berjalan pada akhir minggu ketiga, dan minggu keempat dipakai untuk pengujian, demonstrasi kepada pemilik, perbaikan, serta dokumentasi. Hasilnya adalah prototipe MVP untuk demonstrasi dan validasi, belum untuk operasional produksi. Manfaat yang diharapkan jika nanti digunakan: pencatatan lebih cepat, transaksi terlewat dan selisih pemasukan berkurang, serta pemilik lebih mudah memeriksa pemasukan tanpa merekap manual dari buku.

2. # **Cakupan Proyek dan Hasil Kerja**

Alur penggunaan utama: Kasir login → memilih menu dan jumlah pesanan → sistem menghitung total otomatis → kasir memilih metode pembayaran (tunai/QRIS) lalu menyimpan → transaksi tercatat di database dan spreadsheet → owner login → membuka laporan pemasukan harian dan dashboard (termasuk prediksi tren dan ringkasan insight AI) → mencocokkan pemasukan tercatat dengan uang yang diterima.

Pekerjaan wajib didahulukan: fitur tambahan dikerjakan hanya jika seluruh pekerjaan wajib sudah berjalan.

| Fitur / hasil kerja | Wajib / tambahan | Indikator Keberhasilan | Penanggung jawab |
| ----- | ----- | ----- | ----- |
| Desain UI/UX (Figma) halaman kasir, menu, dan laporan | Wajib | Desain ditinjau Faiz (owner) sebelum pengembangan frontend dimulai, dan masukannya dicatat. | AI Full-Stack Developer (UI/UX) |
| Login dan hak akses pengguna | Wajib | Kasir serta owner/istri dapat login sesuai peran. Kasir tidak dapat membuka laporan keuangan. | AI Full-Stack Developer |
| Pengelolaan menu produk | Wajib | Menu dapat ditambah, diubah, dan dinonaktifkan. Menu nonaktif tidak tampil di halaman kasir. | AI Full-Stack Developer |
| Halaman kasir: pencatatan pesanan dan transaksi | Wajib | Kasir memilih menu per kategori dan jumlah, total dihitung otomatis dan sesuai. Satu pesanan lengkap dapat diinput kasir hanya dengan panduan singkat. | AI Full-Stack Developer |
| Pencatatan metode pembayaran tunai dan QRIS | Wajib | Metode bayar wajib dipilih dan tercatat pada setiap transaksi. QRIS hanya dicatat, tanpa integrasi pembayaran otomatis. | AI Full-Stack Developer |
| Penyimpanan dan riwayat transaksi | Wajib | Seluruh transaksi tersimpan di database dan dapat ditampilkan kembali dengan nominal sesuai input. | AI Full-Stack Developer |
| Pencatatan metode pembayaran tunai dan QRIS | Wajib | Metode bayar wajib dipilih dan tercatat pada setiap transaksi. QRIS hanya dicatat, tanpa integrasi pembayaran otomatis. | AI Full-Stack Developer |
| Penyimpanan dan riwayat transaksi | Wajib | Seluruh transaksi tersimpan di database dan dapat ditampilkan kembali dengan nominal sesuai input. | AI Full-Stack Developer |
| Integrasi spreadsheet | Wajib | Transaksi tersimpan otomatis ke spreadsheet (Google Sheets) dan/atau dapat diekspor ke .xlsx tanpa salin manual. Jumlah baris dan total sama dengan database. | AI Full-Stack Developer (integrasi), Data Science Specialist (format kolom) |
| Analisis masalah dan perumusan pertanyaan bisnis  | Wajib | Masalah pencatatan manual dari wawancara dijabarkan menjadi pertanyaan analisis: berapa total pemasukan tercatat, bagaimana rincian tunai/QRIS, dan apakah total transaksi konsisten dengan laporan.  | Data Science Specialist (Ds) |
| Persiapan dan pemeriksaan data transaksi | Wajib | Data transaksi database diperiksa dan diolah melalui proses data wrangling meliputi pemeriksaan tipe data, duplikasi, nilai tidak wajar, dan konsistensinya.  | Data Science Specialist |
| Analisis statistik dan tren penjualan | Wajib | Menghasilkan statistik pemasukan, jumlah transaksi, tren penjualan dari database untuk digunakan di  Dashboard | Data Science Specialist |
| Laporan pemasukan harian | Wajib | Owner/istri dapat melihat total pemasukan harian, rincian per metode bayar, dan daftar transaksi untuk dicocokkan dengan uang yang diterima. | Data Science Specialist (logika laporan), AI Full-Stack Developer (tampilan) |
| Model prediksi tren penjualan / menu populer | Wajib | Model menghasilkan prediksi dari data penjualan historis, dievaluasi pada data uji dengan metrik yang dicatat dan dibandingkan dengan baseline sederhana. Hasil tampil di dashboard. | Next-Gen AI Engineer Arif Fernanda (AI Engineer) |
| Integrasi Generative AI: ringkasan insight penjualan | Wajib | Owner dapat meminta ringkasan insight dari AI generatif berbasis LLM yang menerima input data terstruktur dari model diskriminatif dan agregasi tren penjualan (ranking menu yang diprediksi populer, estimasi porsi laku, serta daftar menu yang teridentifikasi lambat laku dalam periode tertentu). Sistem secara otomatis menyusun narasi strategi bisnis untuk pemilik usaha, yang mencakup rekomendasi promo diskon *bundling* terukur untuk mendorong perputaran stok menu yang lambat laku dengan memasangkannya bersama menu populer. Angka dalam ringkasan sesuai dengan data aktual, ringkasan harus sesuai guardrail, dan bila layanan AI mengalami kelambatan, gagal atau token habis, sistem menampilkan pesan fallback. | Next-Gen AI Engineer (AI Engineer) |
| Pengujian, perbaikan, dan dokumentasi | Wajib | Seluruh skenario uji dijalankan dan hasilnya tercatat. Modul penggunaan (kasir dan owner/istri) serta dokumentasi teknis selesai. | Seluruh anggota |
| Tutup kas harian (input uang fisik dan selisih) | Tambahan | Owner memasukkan uang fisik harian dan melihat selisihnya terhadap total tercatat. | AI Full-Stack Developer, Data Science Specialist|

Yang tidak dikerjakan: pemantauan stok bahan baku jarak jauh, modul manajemen stok dan rekap stok bulanan, sistem antrean pesanan otomatis, pengaturan meja pelanggan, pencatatan pengeluaran operasional lengkap, integrasi pembayaran otomatis QRIS, integrasi dengan mesin kasir/POS pihak ketiga, media sosial, marketplace, dan layanan pesan antar, penggunaan data pribadi pelanggan, serta uji coba langsung di kafe saat jam operasional ramai.

Hasil akhir yang dikumpulkan: aplikasi web pencatatan pesanan dan transaksi yang dapat digunakan, kode sumber, desain UI/UX di Figma, kode dan catatan model (data dummy, pelatihan, evaluasi), modul penggunaan untuk kasir dan owner/istri, dokumentasi teknis (alur sistem, struktur database, cara menjalankan aplikasi), serta catatan hasil pengujian dan feedback UMKM.

**Perubahan dari use case:**

* Dashboard analitik penjualan, model prediksi tren penjualan, dan Generative AI dijadikan pekerjaan wajib. Pada dokumen use case, fitur AI berstatus opsional/di luar scope. Perubahan ini dilakukan agar pekerjaan learning path Data Science dan AI Engineering tercakup dalam proyek. Prioritas tetap pada alur utama kasir, sehingga fitur ini dikerjakan paralel dengan data dummy, tidak berada di jalur input kasir, dan hasilnya bersifat simulasi.  
* Integrasi spreadsheet diwujudkan lewat sinkronisasi ke Google Sheets dan/atau ekspor .xlsx. Bentuk finalnya akan dikonfirmasi kepada Faiz, karena use case hanya menyebut “spreadsheet/Excel”.  
* Tutup kas harian dan deteksi pemasukan janggal ditambahkan sebagai fitur tambahan (bukan wajib) karena langsung berkaitan dengan masalah selisih pemasukan.  
* Lingkup lain (alur utama, pengguna, batasan, dan hal di luar scope) tidak berubah.

3. # **Jadwal Pengerjaan**

Buat jadwal sesuai periode pengerjaan program. Pilih salah satu format: tabel di bawah, Gantt chart, atau format jadwal lain yang mudah dibaca. Jadwal harus memuat waktu pengerjaan, pekerjaan, hasil yang ditargetkan, dan penanggung jawab. Jika menggunakan format lain, ganti tabel dengan gambar jadwal yang terbaca atau tautan yang dapat diakses asesor.

Masukkan waktu untuk membuat fitur, menghubungkan bagian-bagian aplikasi, menguji, memperbaiki masalah, dan menulis dokumentasi. Mulai pengujian sejak fitur dikembangkan. Targetkan alur utama berjalan pada akhir minggu ketiga; minggu keempat untuk pengujian menyeluruh, perbaikan, dan dokumentasi.

| Waktu | Pekerjaan | Hasil yang ditargetkan | Penanggung jawab |
| ----- | ----- | ----- | ----- |
| Minggu 1 20/11/2026 | Analisis kebutuhan dan klarifikasi ke Faiz (perangkat kasir, internet, jumlah kasir, format spreadsheet, foto buku catatan). Desain UI/UX Figma dan review dengan Faiz. Rancangan database dan alur sistem, setup repositori dan lingkungan kerja. Pembuatan data dummy berbasis menu Hiroo dan eksplorasi data awal. Riset awal model prediksi diskriminatif Penyepakatan skema JSON end to end (agregasi data statistik penjualan menu dari DS dan estimasi/tren penjualan porsi dari model diskriminatif → input LLM) serta pengujian akses API LLM.  | Figma siap ditinjau Faiz. Rancangan database (ERD) dan repositori siap. Dataset dummy v1 tersedia. Baseline awal model dan uji coba API AI tercatat. Skema/struktur JSON antara modul DS, model diskriminatif, Gen AI, dan backend disepakati.  | AI Full-Stack Developer (Figma), AI Full-Stack Developer (database dan repositori), Data Science Specialist (data dummy), Data Science Specialistience Specialist(eksplorasi data), Next-Gen AI Engineer (riset model), Next-Gen AI Engineer (uji API AI) |
| Minggu 2 27/11/2026 | Backend: autentikasi, hak akses, dan pengelolaan menu. Frontend: halaman login dan menu. Pemrosesan data dan pelatihan model prediksi v1. Membangun REST API untuk ringkasan insight berbasis LLM yang mengolah data terstruktur (tren/estimasi penjualan menu), merancang context/prompt engineering (system prompt) untuk narasi strategi bisnis dan rekomendasi promo diskon bundling, serta mengimplementasikan guardrails (aturan diskon & ketepatan angka) dan mekanisme fallback | Login, hak akses, dan pengelolaan menu berjalan. Model v1 dengan hasil evaluasi. Endpoint REST API ringkasan insight bisnis & rekomendasi promo bundling berjalan pada data dummy, mematuhi guardrails dan akurasi angka, serta menampilkan pesan fallback saat simulasi gagal/timeout.  | AI Full-Stack Developer (login dan hak akses), AI Full-Stack Developer (pengelolaan menu), Data Science Specialist (pemrosesan data), Next-Gen AI Engineer (model), Next-Gen AI Engineer (Generative AI) |
| Minggu 3 04/12/2026 | Halaman kasir: pemilihan menu, total otomatis, dan pencatatan metode pembayaran (tunai/QRIS). Penyimpanan dan riwayat transaksi di database. Prototipe dashboard dan laporan harian. Evaluasi dan perbaikan model prediksi. Menghubungkan output aktual model diskriminatif (Next-Gen AI Engineer) dan agregasi data tren penjualan (dashboard DS) ke endpoint Generative AI, menguji respon AI dan menyempurnakannya (kesesuaian konteks, kualitas narasi strategi bisnis dan kalkulasi diskon bundling, serta menguji konsistensi angka terhadap data sumber) Pengujian tiap fitur yang selesai. | Alur kasir (pilih menu, total otomatis, bayar, simpan) berjalan dan tersimpan di database. Prototipe dashboard dan laporan harian. Pipeline data terintegrasi → ringkasan insight & bundling LLM tervalidasi akurat sesuai konteks dan data aktual | AI Full-Stack Developer (halaman kasir, penyimpanan transaksi), AI Full-Stack Developer (metode pembayaran), Data Science Specialist(prototipe dashboard), Data Science Specialist (pemeriksaan data), Next-Gen AI Engineer (evaluasi model), Next-Gen AI Engineer (penyempurnaan ringkasan AI) |
| Minggu 4 11/12/2026 | Integrasi spreadsheet, laporan pemasukan harian, dan pembatasan akses kasir vs owner/istri. Dashboard terhubung ke database; model prediksi dan ringkasan AI terhubung ke aplikasi.  Penerapan mekanisme caching hasil insight, cooldown permintaan API untuk menghemat kuota token, serta validasi isolasi sistem agar latensi/kegagalan AI menampilkan pesan fallback tanpa memengaruhi halaman kasir.  Deploy ke lingkungan demo. Uji internal simulasi jam ramai (20 pesanan). Fitur tambahan hanya jika alur wajib selesai. | Seluruh fitur utama terhubung dan berjalan end-to-end pada akhir minggu 4\. Aplikasi dapat diakses lewat tautan untuk demo. Hasil uji internal tercatat. Fitur ringkasan insight dan saran promo bundling aktif di Dashboard Owner dengan caching serta penanganan fallback yang terbukti terisolasi dari alur transaksi kasir.  | AI Full-Stack Developer (spreadsheet dan deploy), AI Full-Stack Developer (tampilan laporan), Data Science Specialistdan Data Science Specialist (laporan dan dashboard), Next-Gen AI Engineer dan Next-Gen AI Engineer (integrasi AI) |
| Minggu 5 18/12/2026 | Pengujian menyeluruh (fungsional, input salah, hak akses, simulasi jam ramai). Demo ke Faiz melalui Google Meet dan pengumpulan feedback. Perbaikan masalah dan uji ulang, optimasi model prediksi.  Pengujian dan verifikasi akurasi angka ringkasan terhadap database aktual, kepatuhan guardrails pada kalkulasi diskon bundling, serta simulasi timeout/ kuota token habis untuk memastikan pesan fallback dan ringkasan template statis tampil dengan benar.  Modul penggunaan, dokumentasi teknis, dan finalisasi kode sumber. | Aplikasi MVP final. Catatan pengujian dan feedback UMKM. Modul penggunaan kasir dan owner/istri, dokumentasi teknis, serta berkas pengumpulan siap. | Seluruh anggota (demo: AI Full-Stack Developer; modul penggunaan: Data Science Specialist dan Fawwaz; dokumentasi teknis: AI Full-Stack Developer, Next-Gen AI Engineer, Next-Gen AI Engineer) |

4. # **Sumber Daya Proyek**

Tuliskan teknologi, alat, layanan, dan data yang akan digunakan beserta fungsinya. Jelaskan apakah sudah tersedia atau masih perlu disiapkan, termasuk izin jika diperlukan. Cantumkan batas pemakaian dan pilihan pengganti jika ada; jika tidak ada, tuliskan “Tidak ada” atau “Tidak diperlukan”. Baris contoh dapat diganti sesuai kebutuhan tim. Jangan mencantumkan kata sandi atau data pribadi pelanggan.

| Sumber daya / fungsi | Ketersediaan / izin | Batas pemakaian | Pilihan pengganti |
| ----- | ----- | ----- | ----- |
| Menu dan harga Hiroo (foto menu) untuk data menu dan simulasi | Sudah diberikan kak Faiz; izin penggunaan akan dikonfirmasi tertulis lewat WhatsApp. | Hanya menu, harga, dan pemasukan yang diizinkan Faiz. | Menu contoh buatan tim. |
| Data buku penjualan harian untuk acuan pola penjualan | Belum tersedia digital; tim akan meminta foto catatan buku dan izin ke kak Faiz. | Tanpa identitas pelanggan; hanya data yang diizinkan. | Data dummy buatan tim (dibantu Generative AI). |
| Data dummy transaksi untuk uji aplikasi, dashboard, dan model | Dibuat tim pada minggu 1\. | Tidak mewakili kondisi nyata Hiroo; hasil model bersifat simulasi. | Diganti data asli jika kak Faiz mengizinkan. |
| Framework web (frontend dan backend) untuk aplikasi kasir dan laporan | Gratis/open-source; tersedia. | Tidak ada batas berarti. | Framework lain yang dikuasai tim. |
| Database untuk menyimpan menu, pengguna, dan transaksi | Layanan gratis atau lokal; perlu disiapkan AI Full-Stack Developer. | Batas penyimpanan paket gratis; data uji kecil. | Database lokal (misalnya SQLite) untuk demo. |
| Google Sheets API (atau ekspor .xlsx) untuk sinkronisasi spreadsheet | Perlu akun Google dan kredensial layanan yang dibuat tim; Faiz perlu menyetujui format. | Kuota permintaan API per menit. | Ekspor .xlsx/.csv otomatis dan tombol unduh. |
| Python, pustaka data/ML, dan Jupyter/Colab untuk pemrosesan data dan model | Gratis; tersedia. | Batas sumber daya komputasi Colab gratis. | Menjalankan di laptop anggota. |
| API Generative AI untuk ringkasan insight | Perlu kunci API milik tim (tidak dicantumkan dalam dokumen use case). | Batas kuota/biaya paket gratis; hanya data agregat tanpa identitas pelanggan maupun staff. | Model open-source lokal atau ringkasan berbasis template. |
| Hosting aplikasi untuk demo online | Paket gratis; perlu disiapkan tim. | Sumber daya terbatas dan bisa lambat saat pertama diakses. | Demo lewat layar bersama di Google Meet atau server lokal. |
| Figma, GitHub, WhatsApp, dan Google Meet untuk desain, kode, dan komunikasi | Tersedia (akun gratis). | Tidak ada batas berarti. | Alat setara. |

Alur kerja aplikasi: Kasir memilih menu dan jumlah pesanan melalui website POS, kemudian sistem menghitung total pesanan secara otomatis. Kasir lalu memilih metode pembayaran, yaitu tunai atau QRIS. Backend/API memproses transaksi dan menyimpannya ke database, yang terhubung dengan spreadsheet. Data transaksi tersebut diolah oleh modul Data Science melalui proses data wrangling, analisis statistik, analisis tren penjualan, dan validasi data. Hasilnya disediakan melalui database/API untuk ditampilkan sebagai laporan pemasukan yang dapat dilihat oleh owner dan istri pada dashboard. 

Model Machine Learning yang dikembangkan AI Engineer menggunakan data penjualan historis yang telah diproses untuk menghasilkan prediksi tren penjualan atau menu populer. Generative AI menggunakan hasil analisis untuk membuat ringkasan insight penjualan. Hasil prediksi dan insight ditampilkan pada dashboard website melalui API. Seluruh proses terintegrasi dalam satu aplikasi web.

5. # **Risiko dan Cara Mengatasinya**

Tuliskan kendala yang sudah terjadi atau mungkin menghambat pengerjaan, beserta dampaknya. Contoh: data belum tersedia, layanan AI tidak dapat diakses, atau anggota berhalangan. Jelaskan cara mencegah atau mengatasinya, rencana cadangan jika cara pertama tidak berhasil, serta anggota yang bertanggung jawab.

| Kendala dan dampak | Cara menangani | Rencana cadangan | Penanggung jawab |
| ----- | ----- | ----- | ----- |
| Data historis transaksi digital belum tersedia karena pencatatan UMKM masih manual sehingga analisis historis terbatas.  | Meminta izin dan mengonversi catatan penjualan manual yang tersedia menjadi data terstruktur.  | Menggunakan data simulasi untuk pengujian dan data transaksi baru dari POS untuk analisis aktual.  | Muhmammad Data Science Specialist/DS |
| Data transaksi tidak lengkap, duplikat, atau memiliki nilai tidak wajar sehingga hasil analisis berpotensi tidak akurat.  | Melakukan data wrangling, pemeriksaan missing values, duplikasi, tipe data, dan konsistensi nilai transaksi. | Menandai data bermasalah untuk diperiksa dan membatasi analisis pada data valid.  | Data Science Specialist/DS |
| Hasil perhitungan statistik tidak sesuai dengan data transaksi sumber sehingga laporan dan insight berisiko salah  | Memvalidasi jumlah transaksi, total pemasukan, dan agregasi hasil analisis terhadap database.  | Menggunakan rekap langsung dari database sampai hasil modul analisis berhasil diperbaiki.  | Muahmmad Data Science Specialist (DS)  |
| Jumlah data transaksi masih terbatas sehingga analisis tren belum representatif.  | Menampilkan statistik berdasarkan periode data yang tersedia dan mencantumkan keterbatasan interpretasi.  | Memprioritaskan analisis deskriptif sampai data transaksi nyata mencukupi.  | Data Science Specialist (DS) |
| Waktu empat minggu ketat; pekerjaan AI/DS dan fitur kasir bisa saling menunda. | Mengutamakan alur kasir; pekerjaan DS/AI berjalan paralel dengan data dummy; cek progres di akhir minggu 2 dan 3\. | Fitur tambahan dibatalkan, dan fitur AI disederhanakan agar alur utama tetap selesai di minggu 3\. | AI Full-Stack Developer, AI Full-Stack Developer |
| Integrasi Google Sheets gagal atau terkena batas kuota; Excel lokal tidak dapat ditulis langsung oleh web. | Memakai Google Sheets API dengan antrean kirim ulang; transaksi selalu disimpan di database terlebih dahulu. | Ekspor .xlsx/.csv otomatis dan tombol unduh. | AI Full-Stack Developer |
| Waktu empat minggu ketat; pekerjaan AI/DS dan fitur kasir bisa saling menunda. | Mengutamakan alur kasir; pekerjaan DS/AI berjalan paralel dengan data dummy; cek progres di akhir minggu 2 dan 3\. | Fitur tambahan dibatalkan, dan fitur AI disederhanakan agar alur utama tetap selesai di minggu 3\. | AI Full-Stack Developer, AI Full-Stack Developer |
| Anggota berhalangan atau kendala teknis yang tidak terselesaikan di dalam tim. | Dokumentasi dan kode di repositori bersama; anggota yang lebih paham membantu. | Pekerjaan dialihkan ke anggota lain dan kendala dikonsultasikan ke mentor. | Seluruh anggota |
| Kuota token / batas pemakaian gratis (*rate limit*) API Generative AI habis  | Menerapkan mekanisme *caching* (menyimpan hasil *insight* terakhir agar tidak memanggil API berulang kali untuk data yang sama), membatasi frekuensi klik tombol (*cooldown*), serta merancang *prompt* yang ringkas untuk menghemat penggunaan token.  Menampilkan pesan *fallback* beserta ringkasan berbasis *template* statis dari angka agregasi agar *dashboard* *Owner* tetap informatif.  | Mengganti API key/akun cadangan, beralih ke penyedia atau model LLM alternatif yang memiliki kuota gratis dengan router otomatis (misalnya model ringan/SLM dengan OpenRouter). | AI Engineer |

6. # **Rencana Pengujian**

Tuliskan cara tim memastikan fitur utama berfungsi dengan baik. Isi fitur yang diuji, cara menguji, hasil yang diharapkan, dan penanggung jawab. Sertakan pengujian saat data yang dimasukkan salah atau tidak lengkap. Ganti baris contoh sesuai proyek tim.

| Fitur yang diuji | Cara menguji | Hasil yang diharapkan | Penanggung jawab |
| ----- | ----- | ----- | ----- |
| Login dan hak akses | Login sebagai kasir dan sebagai owner/istri. Kasir mencoba membuka halaman laporan. Coba login dengan kata sandi salah. | Kasir tidak dapat membuka laporan, sedangkan owner/istri dapat. Login salah ditolak dengan pesan yang jelas. | AI Full-Stack Developer |
| Pengelolaan menu | Tambah, ubah, dan nonaktifkan menu. Coba menyimpan menu dengan nama kosong atau harga negatif. | Perubahan tersimpan, menu nonaktif tidak tampil di kasir. Input tidak valid ditolak dengan pesan. | AI Full-Stack Developer |
| Pencatatan pesanan dan total otomatis | Pesan 2 item Rp10.000 dan 1 item Rp15.000, lalu simpan. Ulangi dengan keranjang kosong, jumlah 0, dan tanpa memilih metode bayar. | Total Rp35.000 tersimpan sesuai input. Keranjang kosong, jumlah 0, dan metode bayar kosong ditolak dengan pesan. | AI Full-Stack Developer |
| Penyimpanan dan riwayat transaksi | Simpan beberapa transaksi, muat ulang halaman, dan buka dari perangkat lain. Putuskan internet saat menyimpan. | Transaksi tetap ada dengan nominal sesuai. Saat gagal simpan muncul pesan dan tidak ada transaksi ganda. | AI Full-Stack Developer |
| Integrasi spreadsheet | Simpan transaksi baru, lalu bandingkan spreadsheet dengan database. Matikan akses spreadsheet sementara. | Data muncul di spreadsheet tanpa salin manual, dengan jumlah baris dan total sama. Saat spreadsheet tidak dapat diakses, transaksi tetap tersimpan dan dikirim ulang. | AI Full-Stack Developer, Data Science Specialist |
| Alur utama: simulasi jam ramai | Input 20 pesanan berturut-turut memakai data menu Hiroo, lalu buka laporan harian dan spreadsheet. | Ke-20 transaksi muncul di laporan dan spreadsheet tanpa ada yang hilang, dan total laporan sama dengan total input. | AI Full-Stack Developer, Data Science Specialist|
| Uji kegunaan bersama UMKM | Demo online ke Faiz, lalu Faiz mengisi form feedback (skala 1 sampai 5 dan komentar). | Penilaian tentang kemudahan, kecepatan pencatatan, kejelasan laporan, dan kesesuaian kebutuhan tercatat. | AI Full-Stack Developer |
| Model AI Prediksi Tren Penjualan / Menu Populer  | Memilih salah satu menu dari daftar pilihan, mengisi rentang hari yang ingin diprediksi, lalu menekan tombol prediksi pada halaman *dashboard* | Sistem menampilkan rincian hasil prediksi jumlah terjual untuk setiap tanggal ke depan menggunakan model terpilih. | AI Engineer |
| Integrasi Generative AI: ringkasan insight penjualan  | Membuka halaman *dashboard owner*, memilih periode laporan setelah data agregasi tren penjualan tersedia, lalu menekan tombol Ringkasan Menu/Tren Penjualan maupun tombol Saran Promo yang tersedia pada antarmuka.  | Tombol Ringkasan Menu/Tren Penjualan menghasilkan narasi analisis peringkat menu populer, estimasi porsi laku, dan menu lambat laku. Tombol Saran Promo menghasilkan rekomendasi strategi diskon *bundling* untuk mendorong perputaran stok. Seluruh hasil konsisten dengan angka data aktual dan mematuhi *guardrail* yang ditetapkan.  | AI Engineer |

Pencatatan hasil uji: \[Sebutkan tempat tim mencatat hasil pengujian dan masalah yang perlu diperbaiki, misalnya spreadsheet bersama atau papan tugas.\]

Perbaiki masalah yang ditemukan, lalu uji kembali fitur tersebut.