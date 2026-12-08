# Metodologi dan pembagian ruang lingkup

## Business understanding (01)
Berdasarkan Project Plan Tim A26-CS011: laporan pemasukan harian, statistik pemasukan/jumlah transaksi/tren, rincian metode bayar dan daftar transaksi untuk rekonsiliasi. Faiz: definisi pertanyaan bisnis dan KPI; Fawwaz: data quality, statistik dan tren, logika laporan; keduanya memvalidasi output. FS mengurus UI, Express, database, dan spreadsheet. AE mengembangkan model, bukan bagian dari paket ini.

## Gathering
Data berasal dari generator dengan seed tetap, struktur field backup SQL 6 Desember 2026. Katalog seed bukan bukti menu aktual. Generator membuat order, item, payment, shift dan events; transaksi sepenuhnya sintetis. Tidak mengambil histori Kaggle dan tidak perlu mapping nama produk. Asumsi jam, demand, bobot kategori, proporsi status, proporsi payment, weekend/live music adalah parameter simulasi. `metadata.json` mendokumentasikan asumsi inti; kode generator mendokumentasikan distribusi lengkap.

## Assessing dan cleaning
Audit field minimum, dtype, missing, blank, duplikasi exact, primary key. Periksa ID integer positif, quantity positif, nominal hingga dua desimal, tanggal valid, status order/payment dan method. Trim string, konversi numeric dan timestamp. Hapus duplikat identik di proyeksi analitik; konflik PK ditolak, tidak memilih salah satu secara arbitrer. Validasi relasi item ke menu/order, payment ke order dan keunikan payment per order. Rekonsiliasi subtotal dengan quantity × unit_price, total order dengan sum subtotal, amount_paid - change_amount dengan total, kembalian QRIS nol. Keluarkan order terkait jika inkonsisten; catat reason pada rejected_rows. Status pending dan cancelled adalah pengecualian bisnis, bukan otomatis data rusak. Audit IQR pada notebook: flag nilai ekstrem, pertahankan jika valid secara bisnis. Tidak melakukan imputasi nominal, scaling atau encoding untuk EDA. Gunakan harga historis item (bukan harga katalog saat ini). Diasumsikan tidak ada diskon/refund parsial.

## Feature engineering, EDA dan interpretasi
Derived weekday, hour, month, weekend; agregasi hari/menu dan metode pembayaran; tanggal bisnis sebagai unit pengelompokan. EDA: statistik deskriptif, histogram/boxplot, tren harian dan rolling 7, bulanan per hari, weekday, jam, kategori, ranking, heatmap, payment, dan skenario live music. Live music sengaja memengaruhi generator; tidak membuktikan pengaruh asli. Event DB belum tersedia. Output menu-daily mencakup zero-fill: angka nol hanya berarti tidak ada order valid dalam rentang query, bukan jaminan buka/stok tersedia. Untuk model, gunakan rentang historis yang memang tercatat dan ketersediaan menu; AE wajib menghindari leakage.

## Validasi dan evaluasi
Rekonsiliasi KPI dengan total daily/menu/payment. Order multi-item dihitung sekali. Data kosong nol, tidak menyamakan koneksi gagal dengan nol. Notebook 03 membandingkan KPI dengan API TestClient. Unit test menguji fixture normal, duplikat, payment ganda, subtotal salah, orphan, data kosong, autentikasi. Pengujian DB asli dan UI belum dilakukan. Setelah FS siap, uji insert order dari UI, refresh dan cocokan perubahan terhadap order yang sudah dibayar, lalu uji cancel/pending. Dokumentasikan hasil aktual, jangan mengklaim kinerja bisnis dari simulasi.


## Tambahan skema 6 Desember 2026

`orders.service_type` dan `table_number`, serta `order_items.menu_name` adalah field operasional tambahan pada CSV; KPI tetap memakai harga historis item. Katalog 14 menu dari database. Pembayaran order yang belum lunas/batal tidak wajib memiliki baris.

| Tabel | Kolom analitik |
|---|---|
| reservations | id, reservation_date, total, status |
| reservation_items | id, reservation_id, menu_id (nullable), quantity, unit_price, subtotal |
| reservation_transactions | id, reservation_id, transaction_type, payment_stage, method, amount, amount_received (nullable), change_amount, transaction_at |
| reservation_status_history | id, reservation_id, old_status (nullable), new_status, changed_at |

Reservasi diproses terpisah. Validasi ID, relasi, status, jumlah item, subtotal, nominal ledger dan balance; duplikat identik dihapus, konflik/inkonsistensi dikecualikan. `completed_sales` adalah total reservasi completed dan lunas berdasarkan tanggal reservasi; `payments_received`, `refunds`, `net_cash_flow` berdasarkan tanggal transaksi pembayaran. Bukan laporan historis as-of: status dan saldo sepanjang histori saat request dipakai. Status history divalidasi nilai dan relasinya, belum digunakan merekonstruksi status pada tanggal historis. Menu reservasi yang dihapus dapat ber-ID null; tidak dihitung dalam ranking POS. `reservation_daily_reference.csv` dan JSON `reservations` tersedia; audit rinci lama tetap khusus POS. Aturan integrasi dan akuntansi gabungan belum disepakati FS. Seluruh reservasi demo sintetis.
