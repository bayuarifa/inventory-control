# Inventory Control v1.5.0 — Panduan Singkat

## Yang baru
1. **Warga masuk pakai akun Home Assistant.** Tidak perlu username/password lagi.
2. **Tombol mata 👁** di setiap kolom password, untuk melihat password yang diketik.
3. **Syarat password** tampil di bawah kolom, tanda bulat berubah **hijau** kalau sudah benar:
   - minimal 8 karakter
   - ada huruf dan angka
   - tidak sama dengan username

   Password lama tetap bisa dipakai login. Syarat ini hanya berlaku saat membuat / mengganti password.

## Cara pasang (update)
1. Buka GitHub → folder **inventory_control**.
2. Ganti **app.py** dan **config.yaml** dengan file baru ini (Add file → Upload files → Commit changes).
3. Home Assistant → **Settings → Apps → Inventory Control** → tekan **Update** (kalau belum muncul: titik tiga kanan atas → **Check for updates**).
4. Data barang, pinjaman, dan akun lama **tidak hilang**.

## Admin: hubungkan akun Anda (sekali saja)
1. Buka Inventory Control dari **menu samping Home Assistant**.
2. Muncul halaman **"Masuk lewat Home Assistant"**.
3. Di kotak **"Sudah punya akun Inventory Control?"**, isi username & password admin → **Hubungkan akun**.
4. Selesai. Berikutnya langsung masuk.

## Warga: cara masuk pertama kali
1. Warga login ke Home Assistant (akun biasa, **bukan** admin).
2. Klik **Inventory Control** di menu samping (atau tombol di Dashboard).
3. Username sudah terisi otomatis → tekan **Daftar**.
4. Selesai. Warga bisa lihat barang dan **Ajukan pinjam**. Semua pinjaman tercatat atas namanya.

## Penting
- **Harus dibuka lewat Home Assistant** (menu samping, atau tombol Dashboard yang mengarah ke alamat menu samping itu).
  Kalau dibuka lewat alamat `http://IP:8090`, tetap muncul halaman login biasa.
- Tombol Dashboard: buka Inventory Control dari menu samping, salin alamat di browser
  (bentuknya `/hassio/ingress/....`), lalu pakai alamat itu untuk tombol.
- Akun warga baru selalu berperan **Warga**. Ubah ke Tim Internal/Admin lewat menu **Pengguna**.
- Di menu **Pengguna**, admin bisa melihat siapa yang terhubung ke Home Assistant (tanda hijau **HA: nama**)
  dan bisa **Putuskan akun Home Assistant** kalau salah orang.
- Warga yang ingin login tanpa Home Assistant: menu **Akun → Buat password**.
- Tekan **Keluar** = tidak otomatis masuk lagi. Untuk masuk lagi, tekan **Masuk dengan akun Home Assistant**.
