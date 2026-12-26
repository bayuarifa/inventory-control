# INVENTORY CONTROL

Aplikasi web untuk mencatat barang, lokasinya, dan peminjamannya. Berdiri sendiri, terpisah dari
HA-Inventory (ZLINK): datanya, akun penggunanya, port, nama aplikasi, dan cookie login semuanya sendiri.

Versi: 1.0.0

## Isi paket

    README.md
    repository.yaml          untuk Home Assistant (cara 1)
    docker-compose.yml       untuk Docker biasa (cara 2)
    inventory_control/
        app.py               seluruh program
        config.yaml          konfigurasi add-on Home Assistant
        Dockerfile
        requirements.txt

## Cara 1 - sebagai add-on Home Assistant (repository GitHub baru)

1. Buat repository GitHub BARU, misalnya bernama `inventory-control`. Jangan pakai repository `ha-inventory`.
2. Ekstrak ZIP. Buka folder hasil ekstrak, lalu seret ISINYA (README.md, repository.yaml,
   docker-compose.yml, dan folder `inventory_control`) ke halaman Add file > Upload files di GitHub,
   kemudian Commit changes.
3. Pastikan di GitHub: `repository.yaml` ada di paling atas, dan folder `inventory_control`
   berisi tepat empat file (app.py, config.yaml, Dockerfile, requirements.txt).
4. Home Assistant: Settings > Apps > Install app > titik tiga > Repositories > tambahkan
   `https://github.com/AKUN-ANDA/inventory-control`.
5. Install "Inventory Control", lalu Start, lalu Open Web UI. Buat akun admin pada halaman pertama.
   Akun ini terpisah dari akun di ZLINK.

Port lokal: 8090. Tidak bentrok dengan ZLINK Inventory (8088).
Setiap mengganti `app.py`, naikkan `version` di `config.yaml`, kalau tidak Home Assistant tidak membangun ulang.

## Cara 2 - Docker biasa (CasaOS, Portainer, server Docker, tanpa Home Assistant)

    docker compose up -d --build

Buka `http://IP-SERVER:8090`. Data ada di folder `data` di samping file compose.

## Nama inventory

Dua inventory, bawaannya "Inventory ZLINK" (kode ZL) dan "Inventory Gang" (kode GG).
- Home Assistant: Settings > Apps > Inventory Control > Configuration, ubah `group_a_name`,
  `group_a_code`, `group_b_name`, `group_b_code`, lalu Restart.
- Docker: ubah baris `GROUP_A_NAME` dan sejenisnya di `docker-compose.yml`, lalu jalankan ulang.
Kode maksimal 4 huruf atau angka. Barang yang sudah dibuat tetap memakai kode lamanya.

## Fitur

- Peran: Admin, Tim Internal, Warga. Admin dan Tim mengelola barang dan memproses pinjaman.
  Tim tidak bisa menyetujui pinjamannya sendiri. Harga dan tanggal beli hanya terlihat oleh admin.
- Kode barang otomatis: `<kode inventory>-<kategori>-<urut>`, contoh `ZL-MSN-001`.
  Kategori ditebak dari nama barang (13 kategori), bisa diganti manual.
- Form barang hanya mewajibkan nama. Spesifikasi, merek, lokasi, jumlah, tanggal beli, harga, dan foto opsional.
- Peminjaman dengan jumlah (pinjam sebagian), stok otomatis, penanda TERLAMBAT, dan pencatatan
  jumlah hilang atau rusak saat barang kembali. Admin bisa mencatat pinjaman langsung untuk orang tanpa akun.
- Tampilan layar penuh, menyesuaikan laptop, tablet, dan HP. Tiga mode: Besar, Kecil, Daftar.
  Header, filter, dan pencarian tetap di atas saat scroll.

## Data dan backup

Database dan foto ada di penyimpanan data aplikasi (`/data`), bukan di paket ini.
Aman saat Stop, Start, Restart, dan Update. Hilang jika aplikasi di-uninstall atau disknya rusak tanpa backup.
Home Assistant: Settings > System > Backups > Create backup (centang Inventory Control), lalu unduh salinannya.
Docker: salin folder `data`.

## Sudah diuji, belum diuji

Sudah diuji pada app.py ini: alur fungsi lengkap, kompatibilitas dengan database aplikasi lama,
pengaturan nama inventory, pemisahan cookie dari aplikasi lain, start dan restart seperti perintah
di Dockerfile, dan tampilan di browser pada layar 1920, 1366, 390, dan 320 px.
Belum diuji: pembangunan container Docker dan jalannya di Home Assistant OS atau Docker sungguhan.

## Batasan

Belum ada pembatasan percobaan login, reset password mandiri, log audit, QR code, notifikasi, dan ekspor Excel.
Belum layak dibuka langsung ke internet. Lewat Ingress Home Assistant, hanya orang yang login ke Home Assistant yang bisa membuka.
Data dari ZLINK Inventory tidak dipindahkan otomatis. Barang perlu dimasukkan ulang.
