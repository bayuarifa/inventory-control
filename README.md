# Inventory Control

> Catat barang, lokasi simpannya, dan siapa yang meminjamnya. Ringan, berbahasa Indonesia, dan berjalan sebagai add-on Home Assistant atau lewat Docker biasa.

<a href="https://saweria.co/bayuaziz"><img src="saweria-rp.svg" alt="Traktir lewat Saweria"></a>

Inventory Control adalah aplikasi web untuk mengelola inventaris dan peminjaman barang: siapa meminjam apa, dibawa ke rumah mana, kapan harus kembali, dan berapa yang hilang atau rusak. Cocok untuk rumah, tim kecil, dan aset bersama lingkungan seperti RT atau gang. Dibuat supaya mudah dipakai orang yang tidak terbiasa dengan aplikasi: satu kartu di dashboard untuk membuka, satu tombol untuk meminjam, dan satu tombol untuk kembali.

Versi saat ini: **1.4.0**. Riwayat perubahan ada di [CHANGELOG](inventory_control/CHANGELOG.md).

## Dokumentasi lengkap

Panduan pasang, pakai, dan pemecahan masalah ada di **[inventory_control/DOCS.md](inventory_control/DOCS.md)**. Berkas yang sama tampil di tab **Documentation** pada halaman app di Home Assistant.

## Fungsi utama

- **Banyak inventory** dengan nama dan kode yang bisa diatur sendiri, tanpa restart.
- **Kode barang otomatis** dengan format `KODE-KATEGORI-URUT`, contoh `IN-MSN-001`, dan kategori yang ditebak dari nama barang. Kategori buatan sendiri juga bisa.
- **Varian barang** dengan stok, foto, harga beli per unit, dan tanggal beli masing-masing. Misalnya satu bor dengan versi 12V dan 48V yang bentuknya berbeda. Satu baris per varian.
- **Galeri foto yang bisa digeser** di halaman detail, seperti di marketplace: foto barang, lalu foto tiap varian.
- **Peminjaman lengkap:** jumlah, varian, nama peminjam, lokasi, tanggal, dan foto. Stok ditahan otomatis, pinjaman yang telat ditandai, dan barang hilang atau rusak tercatat.
- **Tiga peran** (Admin, Tim Internal, Warga) dengan login sendiri. Harga dan tanggal beli hanya terlihat oleh admin.
- **Tampilan menyesuaikan layar:** layar penuh di laptop, rapi di HP, dengan menu yang tetap di atas.
- **Tombol "Kembali ke Dashboard"** untuk dibuka dari kartu dashboard Home Assistant.
- **Data tetap milik Anda:** disimpan di database SQLite lokal, tanpa layanan cloud.

## Memasang

### Add-on Home Assistant

Butuh Home Assistant OS atau Supervised. Home Assistant Container dan Core tidak mendukung add-on, jadi pakai cara Docker di bawah.

1. Di Home Assistant, buka **Settings → Apps → Install app**. Di versi lama, menunya bernama **Add-ons**.
2. Klik titik tiga **⋮** di kanan atas, lalu **Repositories**.
3. Tempel alamat ini, klik **Add**, lalu **Close**:

   ```text
   https://github.com/bayuarifa/inventory-control
   ```

   Atau coba [tautan otomatis ini](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fbayuarifa%2Finventory-control). Jika dialog tidak muncul, pakai cara manual di atas.
4. Cari **Inventory Control**, klik **Install**, lalu **Start**.
5. Klik **Open Web UI**, lalu buat akun admin pertama.

### Docker

Cocok untuk CasaOS, Portainer, atau server Docker lain, tanpa Home Assistant.

```bash
git clone https://github.com/bayuarifa/inventory-control.git
cd inventory-control
docker compose up -d --build
```

Buka `http://IP-SERVER:8090`. Data tersimpan di folder `data` di samping file compose.

### Setelah terpasang

Buat akun admin segera setelah aplikasi pertama kali dibuka, karena halaman itu terbuka untuk siapa saja yang lebih dulu sampai. Langkah selanjutnya ada di [DOCS.md](inventory_control/DOCS.md).

## Memperbarui

- **Home Assistant:** tekan **Update** di halaman app saat tombolnya muncul. Buat backup dulu.
- **Docker:** `git pull`, lalu `docker compose up -d --build`.

Data tidak dihapus saat update. Baca [CHANGELOG](inventory_control/CHANGELOG.md) sebelum memperbarui.

## Batasan

- **Belum layak dibuka langsung ke internet.** Gunakan di jaringan lokal atau lewat Home Assistant.
- Belum ada QR code, notifikasi, dan ekspor Excel.
- Dukungan `aarch64` (misalnya Raspberry Pi) belum diuji langsung.

Daftar lengkapnya ada di bagian Batasan pada [DOCS.md](inventory_control/DOCS.md).

## Untuk pengembang

Stack: Python, FastAPI, Uvicorn, SQLite, dan sedikit JavaScript murni. Docker memakai image `python:3.11-slim`. Halaman dibuat di sisi server, tanpa framework front-end.

```text
inventory-control/
  README.md                    halaman ini
  LICENSE
  saweria-rp.svg               gambar tombol donasi
  repository.yaml              identitas repository untuk Home Assistant
  docker-compose.yml           cara menjalankan lewat Docker biasa
  .github/FUNDING.yml          tombol Sponsor di GitHub
  inventory_control/
    README.md                  pengantar singkat di toko app
    DOCS.md                    dokumentasi (tab Documentation)
    CHANGELOG.md               riwayat perubahan (tab Changelog)
    app.py                     seluruh program
    config.yaml                konfigurasi add-on (nomor versi ada di sini)
    Dockerfile
    requirements.txt
```

Menjalankan di komputer sendiri:

```bash
cd inventory_control
pip install -r requirements.txt
DATA_DIR=./data uvicorn app:app --host 0.0.0.0 --port 8000
```

| Variabel | Bawaan | Keterangan |
|---|---|---|
| `DATA_DIR` | `/data` | Folder database dan foto. |
| `COOKIE_SECURE` | `false` | Ganti `true` jika aplikasi diakses lewat HTTPS. |

Isi `DATA_DIR`: `inventory.db` (database), folder `photos` (foto barang, foto varian, dan foto peminjaman), dan `session.key` (kunci sesi login). Port bawaan add-on adalah `8090`.

Setiap kali mengganti `app.py`, naikkan `version` di `config.yaml`. Home Assistant hanya membangun ulang app jika nomor versinya naik. Catat perubahannya di `inventory_control/CHANGELOG.md`.

Laporan masalah dan saran fitur bisa dikirim lewat tab **Issues**. Sertakan versi aplikasi (tertulis di bagian bawah halaman) dan, jika perlu, log dari Home Assistant.

## Lisensi

Dirilis dengan [lisensi MIT](LICENSE).

## Dukung proyek ini

Inventory Control gratis dan dikembangkan di waktu luang. Jika aplikasi ini membantu Anda, dukungan sekecil apa pun sangat berarti.

<a href="https://saweria.co/bayuaziz"><img src="saweria-rp.svg" alt="Traktir lewat Saweria"></a>

Tautan langsung: [saweria.co/bayuaziz](https://saweria.co/bayuaziz)

Cara lain yang juga sangat membantu:

- Beri bintang (**Star**) pada repository ini.
- Laporkan masalah dan beri saran lewat **Issues**.
- Ceritakan aplikasi ini ke teman atau tetangga yang butuh mencatat inventaris.

Terima kasih sudah memakai Inventory Control.
