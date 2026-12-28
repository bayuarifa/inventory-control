# Changelog

Format mengikuti [Keep a Changelog](https://keepachangelog.com/id-ID/1.1.0/). Versi terbaru di atas.

## 1.4.0

Varian barang kini lebih lengkap. Semua data lama tetap aman.

**Perhatian saat memperbarui:**
- Aplikasi menambah tiga kolom baru di tabel varian (foto, harga beli, tanggal beli). Data lama tidak diubah. Kembali ke versi lama setelah update hanya aman lewat pemulihan backup. Buat backup dulu.
- Harga dan tanggal beli yang sudah Anda isi di barang **tidak dipindahkan otomatis** ke varian. Nilainya tetap tersimpan, dan tampil sebagai catatan "Harga lama di barang" sampai Anda mengisinya di varian.

### Ditambahkan
- Foto untuk setiap varian, misalnya untuk membedakan bor 12V dan 48V yang bentuknya berbeda.
- Harga beli per unit dan tanggal beli untuk setiap varian (khusus admin).
- Satu baris per varian: foto, nama, jumlah, harga beli, tanggal beli, dan tombol hapus.
- Galeri foto yang bisa digeser di halaman detail barang: foto barang, disusul foto setiap varian. Di laptop tersedia panah dan titik penanda.
- Mengetuk sebuah varian di halaman detail memindahkan galeri ke fotonya.
- Saat meminjam, foto varian yang dipilih tampil sebagai pratinjau.
- Barang yang belum punya foto sendiri memakai foto varian pertamanya sebagai sampul di daftar barang.

### Diubah
- Barang yang memakai varian mencatat harga dan tanggal beli di variannya. Barang tanpa varian tetap mencatatnya di barang.
- Foto yang diganti atau dihapus ikut dihapus dari penyimpanan, termasuk foto barang yang diganti. Sebelumnya foto lama menumpuk.
- Halaman form barang dibuat lebih lebar supaya baris varian muat dalam satu baris di laptop.

## 1.3.0

Lanjutan dari 1.2.0. Menggabungkan perbaikan dari dua varian pengembangan ke dalam satu aplikasi.

**Perhatian saat memperbarui:**
- Semua pengguna perlu login ulang satu kali, karena nama cookie login berubah.
- Aplikasi menambah satu kolom dan satu tabel baru di database. Kembali ke versi lama setelah update hanya aman lewat pemulihan backup. Buat backup dulu.

### Ditambahkan
- Nama aplikasi bisa diganti di menu Pengaturan.
- Tombol "Kembali ke Dashboard" untuk aplikasi yang dibuka di dalam Home Assistant. Alamat tujuannya diatur admin di Pengaturan.
- Menu Akun: setiap pengguna bisa mengganti password sendiri.
- Admin bisa mereset password pengguna lain. Pengguna yang direset otomatis keluar dari semua perangkat.
- Perintah `reset-password` untuk admin yang lupa password.
- Admin bisa menghapus barang dan pengguna yang belum punya riwayat pinjaman. Tombol hapus memakai konfirmasi dua langkah.
- Percobaan login yang salah dibatasi: 5 kali per 5 menit.
- Lisensi MIT, dokumentasi di tab Documentation, dan berkas `.gitignore`.

### Diubah
- Pesan kesalahan tampil sebagai halaman yang rapi, bukan teks mentah.
- Nama cookie login unik untuk setiap pemasangan.
- Pemasangan baru dimulai dengan satu inventory ("Inventaris Utama", kode `IN`) yang bisa diubah di Pengaturan. Database yang sudah berisi tidak berubah.
- Menu header di layar kecil dirapatkan supaya tetap satu baris.
- Dockerfile memakai image `python:3.11-slim` secara langsung, dan `aarch64` ditambahkan ke daftar arsitektur (belum diuji langsung).

## 1.2.0

### Ditambahkan
- Varian barang ditulis per baris (nama dan jumlah) langsung di form barang, dengan tombol untuk menambah dan menghapus baris.
- Varian yang sudah pernah dipinjam disembunyikan saat dihapus, dan riwayat pinjamannya tetap utuh.

### Diperbaiki
- Mengedit barang yang sudah punya varian tidak lagi membuat varian lama tertinggal dan dobel.

## 1.0.0 dan 1.1.0

### Ditambahkan
- Banyak inventory dan kategori buatan sendiri, diatur di menu Pengaturan.
- Kode barang otomatis dengan format `KODE-KATEGORI-URUT`, dan kategori tertebak dari nama barang.
- Varian barang dengan stok masing-masing.
- Peminjaman dengan jumlah, nama peminjam, foto, penanda terlambat, dan pencatatan jumlah hilang atau rusak.
- Peran Admin, Tim Internal, dan Warga.
- Harga dan tanggal beli yang opsional, hanya terlihat oleh admin.
- Tampilan layar penuh dengan tiga mode, dan tanggal dalam format dd/mm/yyyy.

### Diubah
- Nama dan kode inventory tidak lagi diatur di tab Configuration, tetapi di dalam aplikasi. Sisa opsi lama hanya memicu peringatan di log dan tidak menghalangi app berjalan.
