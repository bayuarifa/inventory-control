# Inventory Control

Inventory Control adalah buku catatan barang di layar. Aplikasi ini mencatat barang apa saja yang ada, di mana disimpan, siapa yang meminjam, dibawa ke rumah mana, kapan harus kembali, dan berapa yang hilang atau rusak.

Cocok untuk barang rumah, tim kecil, atau barang bersama milik RT atau gang.

Aplikasi ini punya login sendiri. Jadi warga **tidak perlu** punya akun Home Assistant untuk memakainya.

## Kenali istilahnya dulu

| Istilah | Artinya |
|---|---|
| **Admin** | Pengelola utama. Bisa mengatur semuanya, termasuk membuat akun orang lain. |
| **Tim Internal** | Pembantu admin. Bisa menambah barang dan menyetujui pinjaman. |
| **Warga** | Peminjam. Bisa melihat barang dan mengajukan pinjaman. |
| **Inventory** | Kelompok barang. Contoh: "Barang Pribadi" dan "Aset Gang". |
| **Varian** | Tipe berbeda dari satu barang yang sama. Contoh: satu bor dengan versi 12V dan 48V, atau dengan baterai kecil, sedang, dan besar. |
| **Kode barang** | Nomor pengenal barang yang dibuat otomatis, contoh `IN-MSN-001`. |

## 1. Memasang aplikasi

Cukup dilakukan sekali oleh admin, di Home Assistant.

1. Buka **Settings → Apps → Install app**. Di Home Assistant versi lama, menu ini bernama **Add-ons**.
2. Klik titik tiga **⋮** di pojok kanan atas, lalu pilih **Repositories**.
3. Tempel alamat di bawah ini, klik **Add**, lalu **Close**:

   ```text
   https://github.com/bayuarifa/inventory-control
   ```

4. Cari **Inventory Control** di daftar, lalu klik **Install**. Tunggu sampai selesai.
5. Klik **Start**, lalu tunggu sekitar 30 detik.
6. Nyalakan **Show in sidebar**, supaya aplikasi muncul di menu samping Home Assistant.
7. Klik **Open Web UI** untuk membuka aplikasi.

Tidak ada yang perlu diisi di tab **Configuration**. Semua pengaturan ada di dalam aplikasi.

Kalau aplikasi tidak mau jalan, buka tab **Log** dan lihat bagian "Kalau ada masalah" di bawah.

## 2. Langkah pertama setelah dipasang

**Langsung lakukan langkah 1 ini setelah menekan Start.** Halaman pembuatan admin bisa dipakai siapa saja yang membukanya lebih dulu. Setelah admin pertama dibuat, halaman ini hilang.

1. **Buat akun admin.** Saat pertama dibuka, aplikasi menampilkan halaman **Buat Admin Pertama**. Isi username (minimal 3 karakter) dan password (minimal 8 karakter). Karakter artinya huruf, angka, atau tanda baca.
2. **Atur nama.** Buka menu **Pengaturan**. Ganti **Nama aplikasi** kalau mau. Ganti juga nama dan kode inventory. Awalnya ada satu inventory bernama "Inventaris Utama" dengan kode `IN`.
3. **Buat akun untuk orang lain.** Buka menu **Pengguna**. Buat akun untuk Tim Internal dan Warga. Berikan username dan password-nya ke masing-masing orang. Minta mereka mengganti password sendiri lewat menu **Akun**.
4. **Masukkan barang pertama.** Klik **+ Tambah Barang**.

**Saran:** buat minimal dua akun admin. Kalau satu admin lupa password, admin lainnya bisa meresetnya.

## 3. Cara membuka aplikasi

Ada dua cara. Keduanya memakai username dan password aplikasi yang sama.

- **Lewat Home Assistant.** Klik **Inventory Control** di menu samping, atau ketuk kartu di dashboard. Cara ini hanya untuk orang yang punya akun Home Assistant.
- **Lewat browser biasa.** Ketik `http://ALAMAT-HOME-ASSISTANT:8090` di browser HP atau laptop. Ganti `ALAMAT-HOME-ASSISTANT` dengan alamat IP Home Assistant Anda, yaitu angka seperti `192.168.1.10`. Cara ini untuk warga yang tidak punya akun Home Assistant. HP atau laptopnya harus tersambung ke Wi-Fi atau jaringan yang sama.

## 4. Siapa boleh apa

| Yang bisa dilakukan | Admin | Tim Internal | Warga |
|---|---|---|---|
| Melihat daftar barang dan stok | Ya | Ya | Ya |
| Menambah dan mengubah barang, termasuk varian dan foto varian | Ya | Ya | Tidak |
| Mengajukan pinjaman, membatalkannya, dan mengajukan pengembalian | Ya | Ya | Ya |
| Menyetujui atau menolak pinjaman, dan memastikan barang sudah kembali | Ya | Ya, kecuali pinjamannya sendiri | Tidak |
| Mencatat pinjaman untuk orang yang tidak punya akun | Ya | Tidak | Tidak |
| Melihat semua peminjam dan riwayat | Ya | Ya | Hanya pinjaman sendiri |
| Melihat dan mengisi harga serta tanggal beli (di barang dan di varian) | Ya | Tidak | Tidak |
| Menghapus barang dan pengguna | Ya | Tidak | Tidak |
| Mengatur inventory, kategori, nama aplikasi, dan pengguna | Ya | Tidak | Tidak |
| Mengganti password sendiri | Ya | Ya | Ya |

Pinjaman milik Tim Internal hanya bisa disetujui admin. Jadi selalu ada orang lain yang memeriksa.

Foto peminjaman hanya bisa dilihat admin, Tim Internal, dan orang yang meminjam.

## 5. Menambah barang

Untuk Admin dan Tim Internal.

1. Buka menu **Inventaris**, lalu klik **+ Tambah Barang**.
2. Isi **Nama barang**. Hanya kolom ini yang wajib.
3. Isi kolom lain kalau perlu:
   - **Masuk ke inventory:** pilih kelompok barangnya.
   - **Kategori:** biarkan **Otomatis**. Aplikasi akan menebak dari nama barang. Anda juga bisa memilih sendiri, atau menulis kategori baru.
   - **Jumlah:** banyaknya barang. Kolom ini hilang sendiri kalau barang memakai varian.
   - **Lokasi simpan:** boleh kosong. Nanti tertulis "Belum diisi".
   - **Tanggal pembelian** dan **Harga beli:** hanya untuk admin, dan boleh kosong. Harga boleh ditulis `1.500.000` atau `Rp 1.500.000`. Kalau barang memakai varian, kedua kolom ini diisi di baris varian (lihat di bawah).
   - **Foto:** paling besar 2 MB, berupa JPG, PNG, atau WebP.
4. Klik **Simpan**.

### Kode barang

Kode dibuat otomatis dan tidak berubah lagi. Bentuknya: **kode inventory – kode kategori – nomor urut**. Contoh untuk inventory berkode `IN`:

| Nama yang diketik | Kode yang dibuat |
|---|---|
| Tangga teleskopik 6 meter | `IN-TGA-001` |
| Hammer drill cordless | `IN-MSN-001` |
| Mata bor beton ukuran 6 | `IN-MTB-001` |
| Tespen | `IN-UKR-001` |
| Panci besar | `IN-DPR-001` |
| Tikar pengajian | `IN-TKR-001` |

- Nomor urut dihitung sendiri-sendiri untuk setiap inventory dan kategori.
- Barang yang tidak dikenali masuk kategori **Lainnya** (`LNN`).
- Kalau barang dengan nomor paling besar dihapus, nomornya bisa dipakai lagi oleh barang berikutnya.

### Varian barang

Pakai varian kalau satu barang punya beberapa tipe dengan stok berbeda. Contoh: satu bor dengan versi 12V dan 48V, atau dengan baterai 2.0Ah, 4.0Ah, dan 5.0Ah. Kode barangnya tetap satu, tetapi stok setiap varian dihitung sendiri.

1. Di form barang, cari bagian **Varian**.
2. Isi **Nama varian** dan **Jumlah** di baris pertama.
3. Untuk menambah baris, klik **+ Tambah varian**. Kalau Jumlah dikosongkan, dianggap 1.
4. Untuk menghapus baris, klik tombol merah **×**.
5. Klik **Simpan**. Jumlah barang dihitung sendiri dari semua varian.

Perlu diingat:

- Saat mengedit barang, varian yang sudah ada tampil di form. Yang tersimpan adalah apa yang terlihat di form saat Anda menekan **Simpan**.
- Varian yang **belum pernah dipinjam** akan terhapus selamanya.
- Varian yang **pernah dipinjam** hanya disembunyikan. Riwayat pinjamannya tetap ada.
- Varian yang **sedang dipinjam** tidak bisa dihapus sampai barangnya kembali.
- Satu barang paling banyak 50 varian. Nama varian dalam satu barang tidak boleh sama.
- Peminjam wajib memilih varian. Kalau varian yang dipilih habis, pinjaman ditolak, walaupun varian lain masih ada.
- Varian juga bisa diatur di halaman detail barang, bagian **Kelola varian**. Di sana hanya nama dan jumlah. Foto, harga, dan tanggal beli diatur lewat **Edit barang**.

### Foto, harga, dan tanggal beli varian

Setiap varian punya satu baris di form barang. Isinya, dari kiri ke kanan: **foto**, **nama varian**, **jumlah**, **harga beli per unit**, dan **tanggal beli**, lalu tombol merah **×** untuk menghapus. Di HP, baris yang sama dibagi menjadi tiga tingkat supaya muat.

- **Foto:** ketuk kotak foto (tanda +) untuk memilih gambar, paling besar 2 MB. Foto membantu membedakan varian yang bentuknya berbeda, misalnya bor 12V dan bor 48V. Untuk menghapus foto, centang **hapus** di bawah foto itu lalu simpan.
- **Harga beli** dicatat **per unit**. Kalau Anda punya 3 buah seharga Rp 500.000 per buah, tulis 500.000, bukan 1.500.000.
- **Harga dan tanggal beli** hanya terlihat dan bisa diisi oleh admin. Boleh dikosongkan. Tim Internal dan Warga tidak melihatnya.
- Barang yang memakai varian mencatat harga dan tanggal beli di variannya. Barang tanpa varian tetap mencatatnya di barang.
- Kalau barang lama sudah punya harga atau tanggal beli, nilainya **tidak dipindahkan otomatis**. Nilai itu tampil sebagai catatan "Harga lama di barang". Isi harga dan tanggal di baris varian, lalu centang **Hapus catatan harga lama saat disimpan** kalau catatan itu sudah tidak diperlukan.
- Foto yang lebih dari 2 MB ditolak, dan aplikasi tidak memperkecilnya sendiri. Total foto varian dalam sekali simpan paling besar 20 MB.

### Galeri foto di halaman detail

Di halaman detail barang, gambar utama berupa galeri yang bisa digeser: foto barang lebih dulu, lalu foto setiap varian dengan nama variannya.

- Di HP, geser dengan jari ke kiri atau ke kanan.
- Di laptop, klik panah di kiri atau kanan gambar, atau klik salah satu titik di bawahnya.
- Mengetuk nama sebuah varian di daftar varian memindahkan galeri ke foto varian itu.
- Saat meminjam barang, foto varian yang dipilih tampil di bawah pilihan varian.
- Barang yang belum punya foto sendiri memakai foto varian pertamanya sebagai gambar sampul di daftar barang.

## 6. Meminjam barang (untuk warga)

1. Buka barang yang mau dipinjam.
2. Isi form **Ajukan peminjaman**:
   - **Jumlah** dan **varian** (kalau ada).
   - **Nama peminjam.** Boleh kosong. Kalau kosong, nama akun Anda yang dipakai.
   - **Rumah atau lokasi** tempat barang dibawa.
   - **Tanggal pinjam** dan **target kembali.** Ketik seperti `05/01/2027`, atau pilih lewat ikon kalender. Tulisan `5/1/2027` dan `05012027` juga bisa.
   - **Keperluan.**
   - **Foto.** Tidak wajib. Paling besar 8 MB.
3. Kirim pengajuan. Barang langsung "dipesan" untuk Anda, jadi tidak bisa diambil orang lain.
4. Tunggu disetujui. Lihat statusnya di menu **Peminjaman**. Selama belum disetujui, Anda masih bisa membatalkan.
5. Setelah barang dikembalikan, tekan **Ajukan pengembalian**.

Urutan status pinjaman:

```text
Diajukan  ->  Dipinjam  ->  Menunggu konfirmasi kembali  ->  Sudah kembali
   |
   +-> Dibatalkan (oleh peminjam)  atau  Ditolak (oleh admin atau tim)
```

Kalau beberapa orang meminjam di saat yang sama, aplikasi tidak akan memberi barang lebih banyak dari yang ada.

## 7. Mengurus pinjaman (untuk Admin dan Tim Internal)

1. Buka menu **Peminjaman**.
2. Klik **Setujui** atau **Tolak** pada setiap pengajuan.
3. Saat barang kembali, klik **Catat kembali** atau **Konfirmasi kembali**.
4. Isi **jumlah hilang/rusak**. Tulis `0` kalau barang kembali utuh. Tambahkan catatan kondisi kalau perlu.

Jumlah barang (dan varian) otomatis berkurang sebanyak yang hilang atau rusak.

Pinjaman yang melewati target kembali diberi tanda **TERLAMBAT** dan muncul paling atas.

### Mencatat pinjaman untuk orang yang tidak punya akun

Khusus admin.

1. Buka barangnya.
2. Cari bagian **Catat pinjaman langsung (admin)**.
3. Isi nama peminjam, jumlah, lokasi, dan tanggal.

Pinjaman ini langsung berstatus **Dipinjam**, tanpa perlu disetujui.

## 8. Mencari barang dan mengatur tampilan

- Ketik di kolom **Cari** untuk mencari nama, kode, merek, lokasi, atau nama varian. Kalau tidak ketemu, aplikasi mencoba mencari berdasarkan kategori, misalnya "dapur" atau "alat ukur".
- Tab di bawah menu memisahkan barang per inventory.
- Tombol **Besar**, **Kecil**, dan **Daftar** mengubah bentuk daftar barang. Pilihan Anda diingat selama masih login. Setelah keluar dan login lagi, tampilan kembali ke **Besar**.

## 9. Menghapus barang dan pengguna

Khusus admin.

- **Menghapus barang:** buka **Edit barang**, lalu klik tombol merah **Hapus barang** di bagian bawah.
- **Menghapus pengguna:** buka menu **Pengguna**, lalu klik **Hapus pengguna** pada orang yang dimaksud.

Tombol hapus harus ditekan **dua kali**. Klik pertama memunculkan tulisan "Yakin? Tekan sekali lagi". Klik kedua baru benar-benar menghapus. Ini supaya tidak terhapus tanpa sengaja.

Yang **tidak bisa** dihapus, supaya riwayat tetap lengkap:

- Barang yang pernah dipinjam. Kalau perlu, ubah nama atau jumlahnya lewat **Edit barang**.
- Pengguna yang pernah meminjam. Kalau perlu, ganti password atau hak aksesnya.
- Akun yang sedang Anda pakai sendiri.

Saat barang dihapus, foto barang dan foto variannya ikut dihapus dari penyimpanan.

## 10. Membuka dari dashboard Home Assistant

Tujuannya: warga cukup mengetuk satu kartu di dashboard untuk membuka aplikasi, lalu kembali dengan satu tombol.

### Langkah A: cari alamat panel aplikasi

1. Pastikan **Show in sidebar** menyala di halaman app. Jangan dimatikan.
2. Klik **Inventory Control** di menu samping Home Assistant.
3. Lihat kolom alamat di bagian atas browser. Salin bagian akhir alamat, mulai dari tanda `/` yang pertama setelah alamat utama. Contoh: dari `http://192.168.1.10:8123/abc-xyz`, yang disalin adalah `/abc-xyz`.

### Langkah B: buat kartu di dashboard

1. Buka dashboard, lalu klik **Edit → Add card → Manual**.
2. Hapus isi yang ada, lalu tempel ini:

   ```yaml
   type: button
   name: Inventaris
   icon: mdi:warehouse
   show_name: true
   show_icon: true
   icon_height: 56px
   tap_action:
     action: navigate
     navigation_path: /ALAMAT-PANEL-ANDA
   ```

3. Ganti `/ALAMAT-PANEL-ANDA` dengan alamat dari Langkah A.
4. Klik **Save**.

### Langkah C: atur tombol kembali

Saat aplikasi dibuka dari dalam Home Assistant, muncul tombol kuning besar **← Kembali ke Dashboard** di bagian atas. Tombol ini tetap terlihat saat halaman digulir.

1. Buka dashboard tujuan di browser, lalu salin seluruh alamatnya.
2. Di aplikasi, buka **Pengaturan → Tombol kembali ke Dashboard**.
3. Tempel alamat tadi, lalu simpan.

Perlu diingat:

- Awalnya tombol mengarah ke `/`, yaitu dashboard bawaan Home Assistant.
- Hanya alamat Home Assistant Anda sendiri yang diterima. Alamat situs lain ditolak.
- Kosongkan isian untuk menyembunyikan tombol.
- Tombol tidak muncul kalau aplikasi dibuka lewat browser biasa (`:8090`).
- Setelah tombol ditekan, Home Assistant dimuat ulang. Ini butuh sekitar satu sampai dua detik.

## 11. Password dan akun

- **Ganti password sendiri:** buka menu **Akun**. Perangkat lain yang sedang memakai akun itu akan keluar sendiri.
- **Reset password orang lain (khusus admin):** buka menu **Pengguna**, lalu klik **Reset password** pada orang yang dimaksud. Orang itu akan keluar dari semua perangkat.
- **Salah password berkali-kali:** kalau salah 5 kali dalam 5 menit, username itu dikunci sementara. Selama dikunci, password yang benar pun ditolak. Tunggu beberapa menit, atau minta admin mereset password.
- **Admin lupa password:** minta admin lain untuk mereset. Kalau tidak ada admin lain, lihat bagian "Untuk yang paham teknis" di bawah.

## 12. Backup (cadangan data)

Data barang dan foto **tetap aman** saat aplikasi di-Stop, Start, Restart, atau Update.

Data **hilang** kalau aplikasi di-uninstall, atau kalau disk rusak dan tidak ada backup. Karena itu, rutinlah membuat backup.

1. Buka **Settings → System → Backups → Create backup**.
2. Pastikan **Inventory Control** dicentang.
3. Setelah backup selesai, unduh salinannya ke komputer atau HP Anda. Backup yang hanya disimpan di server Home Assistant tidak menolong kalau disk-nya rusak.

Memulihkan backup mengembalikan data seperti saat backup dibuat. Barang dan foto yang ditambahkan sesudah itu ikut hilang.

## 13. Memperbarui ke versi baru

1. Kalau ada versi baru, tombol **Update** muncul di halaman app.
2. Baca tab **Changelog** untuk melihat apa yang berubah.
3. Buat backup dulu (lihat bagian 12).
4. Klik **Update**.
5. Buka aplikasi. Nomor versi tertulis di bagian paling bawah halaman.

Yang perlu diketahui:

- Update tidak menghapus data.
- Setelah update, semua orang mungkin perlu login ulang satu kali.
- Kalau tampilan lama masih muncul di laptop, tekan **Ctrl+F5**. Di HP, tutup lalu buka lagi.
- Kembali ke versi lama hanya aman dengan memulihkan backup.

## 14. Kalau ada masalah

| Masalah | Yang bisa dilakukan |
|---|---|
| Aplikasi tidak mau **Start** | Buka tab **Log** di halaman app. Atau buka **Settings → System → Logs**, pilih **Supervisor** di pojok kanan atas, lalu cari tulisan `inventory_control`. Sertakan isi log itu saat melapor. |
| Setelah **Restart**, aplikasi harus di-Start manual | Penyebabnya belum diketahui. Tekan **Start**, dan sertakan log saat melapor. |
| Tombol **Update** tidak muncul | Tutup halaman Install app, buka lagi, lalu klik **⋮ → Check for updates**. |
| Tampilan masih versi lama | Di laptop tekan **Ctrl+F5**. Di HP, tutup lalu buka lagi. |
| Muncul halaman "Terjadi masalah" | Baca pesannya, lalu tekan **Kembali**. Isian form biasanya masih ada. |
| Foto varian atau foto barang ditolak | Foto paling besar 2 MB, dan hanya JPG, PNG, atau WebP. Perkecil fotonya, atau pilih foto lain. |
| Muncul "Terlalu banyak percobaan yang salah" | Tunggu beberapa menit, atau minta admin mereset password. |
| Tombol **Kembali ke Dashboard** tidak muncul | Tombol ini hanya muncul di dalam Home Assistant. Pastikan isian **Pengaturan → Tombol kembali ke Dashboard** tidak kosong. |
| Tombol **Kembali ke Dashboard** tidak bekerja | Home Assistant Anda mungkin tidak mengizinkan tombol ini. Pakai menu samping Home Assistant untuk kembali. Menu **Barang** di dalam aplikasi tetap bisa dipakai. |
| Ada varian dobel dari versi lama | Buka **Edit barang**, hapus baris yang dobel dengan tombol merah **×**, lalu **Simpan**. |

## 15. Yang belum bisa

- Belum ada QR code, notifikasi, dan ekspor ke Excel.
- Foto barang dan foto varian paling besar 2 MB. Foto peminjaman paling besar 8 MB. Hanya JPG, PNG, dan WebP. Foto yang kebesaran tidak diperkecil otomatis.
- Data dari aplikasi inventaris lain tidak bisa dipindahkan otomatis.
- **Jangan dibuka langsung ke internet.** Pakai di jaringan rumah atau lewat Home Assistant saja. Alasannya ada di bagian "Untuk yang paham teknis".

## 16. Isi menu Pengaturan (untuk admin)

Menu ini hanya terlihat oleh admin. Semua perubahan langsung berlaku, tanpa perlu restart.

- **Nama aplikasi:** tampil di bagian atas aplikasi, judul tab browser, dan bagian bawah halaman. Maksimal 40 karakter. Kosongkan untuk memakai nama "Inventory Control".
- **Tombol kembali ke Dashboard:** alamat tujuan tombol kembali. Caranya ada di bagian 10, Langkah C.
- **Inventory:** nama maksimal 40 karakter, kode 2 sampai 4 huruf atau angka. Jumlah inventory tidak dibatasi. Nama dan kode tidak boleh kembar. Kode baru hanya berlaku untuk barang baru. Inventory hanya bisa dihapus kalau kosong, dan minimal harus ada satu.
- **Kategori:** kategori baru bisa ditambah di sini, atau langsung ditulis di form barang. Ada 13 kategori bawaan, termasuk **Lainnya**. Setiap kategori punya kata kunci yang dipisahkan koma, untuk menebak kategori dari nama barang. Kategori buatan sendiri dicek lebih dulu. Kategori bawaan tidak bisa dihapus, tetapi nama dan kata kuncinya bisa diubah. Kategori buatan sendiri hanya bisa dihapus kalau tidak dipakai barang mana pun.

## Untuk yang paham teknis

Bagian ini tidak perlu dibaca untuk pemakaian sehari-hari.

### Port

| Port | Bawaan di host | Fungsi |
|---|---|---|
| `8000/tcp` | `8090` | Antarmuka web untuk akses lewat alamat jaringan. Tidak diperlukan kalau aplikasi hanya dibuka lewat Home Assistant. |

### Login dan keamanan

- Tombol kembali hanya menerima jalur di domain Home Assistant yang sama; domain pada alamat lengkap dibuang otomatis. Tombol bekerja dengan mengganti alamat jendela utama, jadi bisa gagal kalau iframe panel tidak mengizinkannya.
- App tidak meminta izin khusus: tidak memakai host network, tidak berjalan dengan hak istimewa, dan tidak mengubah protection mode.
- App memakai Ingress dengan `panel_admin: false`. Semua pengguna Home Assistant, bukan hanya admin, bisa melihat menunya di sidebar, tetapi tetap harus login ke aplikasi.
- Password disimpan sebagai hash.
- Lewat Home Assistant, semua pengguna terlihat datang dari alamat yang sama. Karena itu penguncian login berlaku per username.
- Nama cookie login bisa berubah antarversi. Inilah sebabnya pengguna perlu login ulang setelah beberapa update.
- Aplikasi belum diaudit keamanannya, tidak punya log aktivitas, dan tidak menyediakan HTTPS sendiri. Karena itu jangan dibuka langsung ke internet.

### Reset password admin lewat terminal

Pakai cara ini hanya kalau tidak ada admin lain. Jalankan di dalam container aplikasi:

```bash
docker exec -it NAMA-CONTAINER python /app/app.py reset-password NAMA-ADMIN
```

- Password baru diminta di terminal, dan tidak tersimpan di riwayat perintah.
- Nama container bisa dilihat dengan perintah `docker ps`. Biasanya diawali `addon_`.
- Di Home Assistant OS, perintah ini dijalankan lewat akses SSH tingkat lanjut ke host.

### Data dan update

- Database dan foto disimpan di folder data milik app.
- Update hanya menambah kolom atau tabel baru kalau diperlukan, dan tidak menghapus data.
- Versi 1.4.0 menambah tiga kolom di tabel varian: foto, harga beli, dan tanggal beli.
- Dukungan perangkat `aarch64` (misalnya Raspberry Pi) belum diuji langsung.

## Bantuan

Laporkan masalah atau usulkan fitur lewat [GitHub Issues](https://github.com/bayuarifa/inventory-control/issues). Sertakan nomor versi aplikasi (ada di bagian bawah halaman) dan isi log kalau ada.

## Dukung pengembang

Aplikasi ini gratis dan dikembangkan di waktu luang. Kalau terasa berguna, Anda bisa mentraktir pengembangnya:

**[Rp - Traktir lewat Saweria](https://saweria.co/bayuaziz)**

## Lisensi

MIT. Teks lengkapnya ada di berkas `LICENSE` di repository.
