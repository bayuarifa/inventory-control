# Inventory Control

> Catat barang, lokasi simpannya, dan siapa yang meminjamnya. Ringan, berbahasa Indonesia, dan berjalan sebagai add-on Home Assistant atau lewat Docker biasa.

Inventory Control adalah aplikasi web untuk mengelola inventaris dan peminjaman barang. Dibuat untuk kebutuhan rumah, tim kecil, dan aset bersama lingkungan (misalnya RT atau gang): siapa meminjam apa, dibawa ke rumah mana, kapan harus kembali, dan berapa yang hilang atau rusak.

Versi saat ini: **1.2.0**

## Daftar isi

- [Fungsi utama](#fungsi-utama)
- [Siapa boleh apa](#siapa-boleh-apa)
- [Alur peminjaman](#alur-peminjaman)
- [Memasang](#memasang)
- [Cara memakai](#cara-memakai)
- [Memperbarui](#memperbarui)
- [Backup data](#backup-data)
- [Pemecahan masalah](#pemecahan-masalah)
- [Batasan](#batasan)
- [Untuk pengembang](#untuk-pengembang)
- [Dukung proyek ini](#dukung-proyek-ini)

## Fungsi utama

- **Banyak inventory.** Pisahkan barang ke beberapa inventory, misalnya "Inventory ZLINK" untuk barang pribadi dan "Inventory Gang" untuk aset bersama. Jumlahnya bebas. Tambah, ganti nama, dan ganti kode inventory kapan saja di menu **Pengaturan**, tanpa restart.
- **Kode barang otomatis.** Cukup ketik nama barang. Kode dibuat dengan format `KODE-KATEGORI-URUT`, contoh `ZL-MSN-001`. Kode tidak berubah setelah dibuat.
- **Kategori otomatis.** Kategori ditebak dari nama barang (13 kategori bawaan). Bisa diganti manual, dan Anda bisa menulis kategori baru sendiri.
- **Jumlah dan varian.** Satu barang bisa punya jumlah (50 piring) atau varian, misalnya satu bor cordless dengan baterai 2.0Ah, 4.0Ah, dan 5.0Ah. Setiap varian punya stok sendiri, tetapi barangnya tetap satu kode.
- **Peminjaman lengkap.** Pinjam sebagian jumlah, pilih varian, catat nama peminjam, rumah atau lokasi, tanggal pinjam, target kembali, keperluan, dan foto barang bersama peminjam (opsional).
- **Stok otomatis.** Begitu pinjaman diajukan, stoknya ditahan. Permintaan yang masuk bersamaan tidak bisa membuat stok terpesan lebih dari yang ada.
- **Penanda terlambat.** Pinjaman yang lewat target kembali ditandai **TERLAMBAT** dan diurutkan paling atas.
- **Hilang atau rusak.** Saat barang kembali, catat jumlah yang hilang atau rusak. Jumlah total barang (dan varian) ikut berkurang, dan catatannya masuk riwayat.
- **Tiga peran.** Admin, Tim Internal, dan Warga, dengan hak akses berbeda.
- **Harga dan tanggal beli (opsional).** Boleh dikosongkan, cocok untuk barang lama. Hanya admin yang bisa melihat dan mengisinya.
- **Tampilan menyesuaikan layar.** Layar penuh di laptop, rapi di HP. Tiga mode: Besar, Kecil, dan Daftar. Menu, filter, dan pencarian tetap di atas saat Anda menggulir daftar.
- **Tanggal dd/mm/yyyy.** Semua tanggal ditampilkan dan diketik dalam format hari/bulan/tahun.
- **Data tetap milik Anda.** Disimpan di database SQLite lokal, tanpa layanan cloud.

## Siapa boleh apa

| Fitur | Admin | Tim Internal | Warga |
|---|---|---|---|
| Melihat daftar barang dan stok | Ya | Ya | Ya |
| Menambah dan mengubah barang, termasuk varian | Ya | Ya | Tidak |
| Mengajukan pinjaman, membatalkannya, dan mengajukan pengembalian | Ya | Ya | Ya |
| Menyetujui atau menolak pinjaman, dan mengonfirmasi pengembalian | Ya | Ya, kecuali pinjamannya sendiri | Tidak |
| Mencatat pinjaman langsung untuk orang yang tidak punya akun | Ya | Tidak | Tidak |
| Melihat semua peminjam dan riwayat | Ya | Ya | Hanya pinjaman sendiri |
| Melihat dan mengisi harga serta tanggal beli | Ya | Tidak | Tidak |
| Mengatur inventory, kategori, dan pengguna | Ya | Tidak | Tidak |

Pinjaman milik Tim Internal sendiri hanya bisa disetujui admin, supaya selalu ada pemeriksa lain. Foto peminjaman hanya bisa dibuka oleh admin, Tim Internal, dan peminjam yang bersangkutan.

## Alur peminjaman

```text
Diajukan  ->  Dipinjam  ->  Menunggu konfirmasi kembali  ->  Sudah kembali
   |
   +-> Dibatalkan (oleh peminjam)  atau  Ditolak (oleh admin atau tim)
```

1. Peminjam membuka barang, lalu mengisi form **Ajukan peminjaman**. Stok langsung ditahan.
2. Admin atau Tim Internal menyetujui di halaman **Peminjaman**. Status menjadi **Dipinjam**.
3. Setelah barang dikembalikan, peminjam menekan **Ajukan pengembalian**. Admin atau Tim juga bisa langsung menekan **Catat kembali**.
4. Admin atau Tim mengonfirmasi dan mengisi jumlah yang hilang atau rusak (isi 0 jika utuh). Status menjadi **Sudah kembali**.

## Memasang

Ada dua cara. Pilih salah satu.

### Cara 1: add-on Home Assistant

Cara ini butuh Home Assistant OS atau Supervised. Home Assistant Container dan Core tidak mendukung add-on, jadi gunakan cara 2.

1. Di Home Assistant, buka **Settings → Apps → Install app**. Di versi lama, menunya bernama **Add-ons**.
2. Klik titik tiga **⋮** di kanan atas, lalu **Repositories**.
3. Tempel alamat ini, klik **Add**, lalu **Close**:

   ```text
   https://github.com/bayuarifa/inventory-control
   ```

   Atau coba [tautan otomatis ini](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fbayuarifa%2Finventory-control). Jika dialog tidak muncul, pakai cara manual di atas.
4. Cari **Inventory Control**, klik **Install**, lalu **Start**. Tunggu sekitar 30 detik.
5. Klik **Open Web UI**. Anda juga bisa mengaktifkan **Show in sidebar** supaya aplikasinya muncul di menu samping.

Aplikasi bisa dibuka lewat dua jalur. Keduanya memakai login aplikasi sendiri:

- **Lewat Home Assistant** (tombol Open Web UI atau menu samping). Hanya orang yang sudah login ke Home Assistant yang bisa membuka.
- **Lewat alamat jaringan** `http://IP-HOME-ASSISTANT:8090`, untuk orang yang tidak punya akun Home Assistant dan berada di jaringan yang sama.

### Cara 2: Docker biasa

Cocok untuk CasaOS, Portainer, atau server Docker lain, tanpa Home Assistant.

1. Salin repository ini ke server Anda.
2. Di folder yang berisi `docker-compose.yml`, jalankan:

   ```bash
   docker compose up -d --build
   ```

3. Buka `http://IP-SERVER:8090`.

Data tersimpan di folder `data` di samping file compose.

### Langkah pertama setelah terpasang

1. Saat pertama kali dibuka, aplikasi menampilkan halaman **Buat Admin Pertama**. Isi username (minimal 3 karakter) dan password (minimal 8 karakter). Lakukan ini sebelum orang lain mengakses aplikasinya.
2. Buka **Pengaturan**. Ubah nama dan kode inventory sesuai kebutuhan, atau tambah inventory baru. Tambah kategori sendiri jika perlu.
3. Buka **Pengguna**. Tambahkan akun untuk Tim Internal dan Warga, lalu berikan username dan passwordnya kepada mereka.
4. Mulai [menambah barang](#menambah-barang).

## Cara memakai

### Menambah barang

Menu **Inventaris**, tombol **+ Tambah Barang** (Admin dan Tim Internal).

- **Nama barang** adalah satu-satunya kolom wajib.
- **Masuk ke inventory**: pilih inventory tempat barang ini berada.
- **Kategori**: biarkan **Otomatis**, pilih dari daftar, atau tulis kategori baru di kolom di bawahnya.
- **Jumlah**: banyaknya barang. Kolom ini otomatis hilang jika barang memakai varian.
- **Lokasi simpan**: boleh kosong, nanti tertulis "Belum diisi".
- **Tanggal pembelian** dan **Harga beli** (hanya admin): boleh kosong. Harga bisa ditulis `1.500.000` atau `Rp 1.500.000`.
- **Foto**: maksimal 2 MB, format JPG, PNG, atau WebP.

### Varian barang

Gunakan varian jika satu jenis barang punya beberapa tipe yang stoknya berbeda. Contoh: Bor cordless dengan tiga baterai.

1. Di form barang, bagian **Varian**, isi **Nama varian** dan **Jumlah** pada baris pertama.
2. Klik **+ Tambah varian** untuk baris berikutnya. Kolom Jumlah boleh dikosongkan (dianggap 1).
3. Klik tombol merah **×** untuk menghapus sebuah baris.
4. Tekan **Simpan**. Jumlah barang dihitung otomatis dari semua varian.

Hal yang perlu diketahui:

- Saat Anda mengedit barang, form terisi varian yang sudah ada. Apa yang tampil di form itulah yang tersimpan: baris yang diubah akan berubah, baris yang dihapus akan hilang, dan baris baru ditambahkan.
- Perubahan baru tersimpan setelah tombol **Simpan** ditekan.
- Varian yang **belum pernah dipinjam** dihapus permanen. Varian yang **pernah dipinjam** disembunyikan, dan riwayat pinjamannya tetap utuh. Varian yang **sedang dipinjam** tidak bisa dihapus sampai dikembalikan.
- Maksimal 50 varian per barang, dan nama varian tidak boleh kembar dalam satu barang.
- Peminjam wajib memilih varian. Varian yang stoknya habis ditolak walaupun varian lain masih tersedia.
- Kelola varian juga tersedia di halaman detail barang, bagian **Kelola varian**.

### Kategori dan kode barang

Kode barang berbentuk `KODE-INVENTORY` + `KATEGORI` + `NOMOR-URUT`. Nomor urut dihitung terpisah untuk setiap kombinasi inventory dan kategori.

| Nama yang diketik | Inventory | Kode |
|---|---|---|
| Tangga teleskopik 6 meter | ZLINK | `ZL-TGA-001` |
| Hammer drill cordless | ZLINK | `ZL-MSN-001` |
| Mata bor beton ukuran 6 | ZLINK | `ZL-MTB-001` |
| Tespen | ZLINK | `ZL-UKR-001` |
| Panci besar | Gang | `GG-DPR-001` |
| Tikar pengajian | Gang | `GG-TKR-001` |

- Nama yang tidak dikenali masuk kategori **Lainnya** (`LNN`). Anda bisa mengubahnya lewat form edit.
- Kategori dan kata kuncinya bisa diatur di **Pengaturan → Kategori**. Kategori buatan sendiri dibaca lebih dulu daripada kategori bawaan.
- Mengganti nama atau kode inventory hanya berlaku untuk barang baru. Kode barang lama tidak berubah.

### Mencari dan mengatur tampilan

- Kolom **Cari** mencari nama, kode, merek, lokasi, dan nama varian. Jika tidak ada yang cocok, pencarian mencoba kategori (misalnya "dapur" atau "alat ukur").
- Tab di bawah menu memfilter per inventory.
- Tombol **Besar**, **Kecil**, dan **Daftar** mengubah tampilan daftar barang. Pilihan Anda diingat di browser.

### Meminjam dan mengembalikan

**Peminjam (Warga atau Tim Internal):**

1. Buka barangnya, lalu isi form **Ajukan peminjaman**: jumlah, varian (jika ada), nama peminjam (boleh kosong, bawaannya nama akun Anda), rumah atau lokasi, tanggal pinjam, target kembali, keperluan, dan foto (opsional, maksimal 8 MB).
2. Tanggal diketik sebagai `dd/mm/yyyy`, atau dipilih lewat ikon kalender. Format seperti `5/1/2027` dan `05012027` juga diterima.
3. Pantau statusnya di menu **Peminjaman**. Anda bisa membatalkan selama masih menunggu persetujuan.
4. Setelah barang kembali, tekan **Ajukan pengembalian**.

**Admin dan Tim Internal:** buka menu **Peminjaman**, lalu **Setujui** atau **Tolak** pengajuan. Saat barang kembali, tekan **Catat kembali** atau **Konfirmasi kembali**, isi jumlah hilang atau rusak, dan tambahkan catatan kondisi jika perlu.

### Mencatat pinjaman untuk orang tanpa akun

Khusus admin. Buka barangnya, lalu bagian **Catat pinjaman langsung (admin)**. Isi nama peminjam, jumlah, lokasi, dan tanggal. Pinjaman langsung berstatus **Dipinjam**, tanpa menunggu persetujuan.

## Memperbarui

Data tidak berubah saat update. Buat [backup](#backup-data) dulu untuk berjaga-jaga.

**Home Assistant:**

1. Di GitHub, buka folder `inventory_control` di repository ini.
2. Klik **Add file → Upload files**, seret `app.py` dan `config.yaml` yang baru, lalu **Commit changes**.
3. Home Assistant hanya membangun ulang aplikasi jika nomor `version` di `config.yaml` naik. Pastikan versinya lebih tinggi dari yang terpasang.
4. Di Home Assistant: **Settings → Apps → Install app → ⋮ → Check for updates**, buka **Inventory Control**, klik **Update**, lalu **Start**.
5. Pastikan versi di bagian bawah halaman aplikasi sudah berubah. Tekan **Ctrl+F5** di laptop jika tampilan lama masih tertahan.

**Docker:** ganti file di folder `inventory_control`, lalu jalankan `docker compose up -d --build`.

## Backup data

Database dan foto disimpan di penyimpanan data aplikasi. Data aman saat Stop, Start, Restart, dan Update. Data **hilang** jika aplikasi di-uninstall, atau jika disk rusak dan tidak ada backup.

- **Home Assistant:** **Settings → System → Backups → Create backup**, pastikan Inventory Control tercentang, lalu unduh salinannya ke komputer Anda. Backup yang hanya ada di server tidak melindungi Anda dari disk yang rusak.
- **Docker:** salin folder `data`.

Memulihkan backup mengembalikan data ke kondisi saat backup dibuat. Barang dan foto yang ditambahkan sesudahnya ikut hilang.

## Pemecahan masalah

| Masalah | Penyebab dan cara memperbaiki |
|---|---|
| Home Assistant menolak repository ("not a valid app repository") | `repository.yaml` harus berada di tingkat paling atas repository, bukan di dalam folder lain. Cek struktur repository. |
| Aplikasi tidak muncul setelah repository ditambahkan | Tutup halaman Install app, buka lagi, lalu **⋮ → Check for updates**. |
| Tombol Update tidak muncul setelah mengganti file | Nomor `version` di `config.yaml` belum naik. Naikkan, lalu **Commit changes**. |
| Aplikasi tidak mau Start | Buka **Settings → System → Logs**, pilih **Supervisor** di pojok kanan atas, lalu cari baris yang mengandung `inventory_control`. Pastikan `app.py` di GitHub berakhir dengan baris `# ===== END INGRESS =====`. Jika tidak, file terpotong saat diunggah. |
| Setelah Restart, aplikasi harus di-Start manual | Pernah dilaporkan dan penyebabnya belum diketahui. Tekan **Start**, dan sertakan log dari Supervisor saat melaporkan. |
| Tampilan lama setelah update | Tekan **Ctrl+F5** di laptop, atau tutup dan buka lagi di HP. |
| Muncul pesan kesalahan berupa teks (JSON) | Tekan tombol Kembali di browser. Isian form biasanya masih ada. Baca pesannya, misalnya "varian masih dipinjam". |
| Varian dobel dari versi lama | Buka **Edit barang**, hapus baris varian yang tidak diperlukan dengan tombol merah, lalu **Simpan**. |

## Batasan

- Barang dan pengguna belum bisa dihapus, hanya diubah. Peran pengguna bisa diganti, tetapi password belum bisa diganti atau di-reset dari aplikasi.
- Belum ada pembatasan percobaan login, log audit, QR code, notifikasi, dan ekspor Excel.
- **Belum layak dibuka langsung ke internet.** Gunakan di jaringan lokal atau lewat Home Assistant.
- Data dari aplikasi lain, termasuk ZLINK Inventory, tidak dipindahkan otomatis. Barang perlu dimasukkan ulang.
- Foto peminjaman maksimal 8 MB, foto barang maksimal 2 MB. Format yang diterima: JPG, PNG, WebP.
- Pesan kesalahan masih berupa teks mentah, belum berupa halaman yang rapi.

## Untuk pengembang

Stack: Python, FastAPI, Uvicorn, SQLite, dan sedikit JavaScript murni. Docker memakai image `python:3.11-slim`. Halaman dibuat di sisi server, tanpa framework front-end.

```text
inventory-control/
  README.md
  repository.yaml              identitas repository untuk Home Assistant
  docker-compose.yml           cara menjalankan lewat Docker biasa
  inventory_control/
    app.py                     seluruh program
    config.yaml                konfigurasi add-on Home Assistant (nomor versi ada di sini)
    Dockerfile
    requirements.txt
```

Menjalankan di komputer sendiri:

```bash
cd inventory_control
pip install -r requirements.txt
DATA_DIR=./data uvicorn app:app --host 0.0.0.0 --port 8000
```

Variabel lingkungan:

| Variabel | Bawaan | Keterangan |
|---|---|---|
| `DATA_DIR` | `/data` | Folder database dan foto. |
| `COOKIE_SECURE` | `false` | Ganti `true` jika aplikasi diakses lewat HTTPS. |

Isi `DATA_DIR`: `inventory.db` (database), folder `photos` (foto barang dan foto peminjaman), dan `session.key` (kunci sesi login). Cookie login bernama `invctl_session`, jadi tidak bentrok dengan aplikasi lain di alamat yang sama. Port bawaan add-on adalah `8090`.

Setiap kali mengganti `app.py`, naikkan `version` di `config.yaml`.

Laporan masalah dan saran fitur bisa dikirim lewat tab **Issues** di repository ini. Sertakan versi aplikasi (tertulis di bagian bawah halaman) dan, jika perlu, log dari Home Assistant.

## Dukung proyek ini

Inventory Control gratis dan dikembangkan di waktu luang. Jika aplikasi ini membantu Anda, dukungan sekecil apa pun sangat berarti untuk perbaikan dan fitur berikutnya.

<!-- GANTI "USERNAME-SAWERIA-ANDA" dengan username Saweria Anda sebelum mengunggah file ini. -->
**[Traktir lewat Saweria](https://saweria.co/USERNAME-SAWERIA-ANDA)**

Cara lain yang juga sangat membantu:

- Beri bintang (**Star**) pada repository ini.
- Laporkan masalah dan beri saran lewat **Issues**.
- Ceritakan aplikasi ini ke teman atau tetangga yang butuh mencatat inventaris.

Terima kasih sudah memakai Inventory Control.
