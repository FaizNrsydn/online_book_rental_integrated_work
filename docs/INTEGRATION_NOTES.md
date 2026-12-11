# Catatan Integrasi Front-End dan Back-End

## Hasil penggabungan
Front-end pada folder `frontend/` disajikan oleh Flask dari `backend/app.py`. Browser membuka `/`, sedangkan file CSS dan JavaScript diambil dari `/static/`.

Base URL front-end adalah:

```javascript
const API_BASE_URL = "/api";
```

Dengan demikian, aplikasi dapat dijalankan di lokal maupun EC2 menggunakan host yang sama tanpa mengganti IP pada JavaScript.

## Kontrak response
Semua route backend menggunakan pola:

```json
{"success": true, "message": "Pesan", "data": {}}
```

JavaScript membaca `result.data` untuk memperoleh record atau list.

## Autentikasi demo
Front-end sebelumnya menampilkan field password tetapi tidak memverifikasinya. Backend sebelumnya juga belum memiliki endpoint login. Untuk menyambungkan alur Login/Register, ditambahkan:
- `POST /api/auth/register`
- `POST /api/auth/login`
- `POST /api/auth/logout`

Password di-hash dan disimpan pada dictionary `CREDENTIALS` terpisah dari record User. Struktur atribut User (user_id, full_name, email, phone_number, address, role, account_status) tetap tidak menampilkan password. Register publik hanya dapat membuat role `member`; akun admin demo disediakan dalam data awal.

Ini masih autentikasi prototipe. Endpoint CRUD belum dilindungi session/token server-side atau otorisasi role.

## Halaman yang dilengkapi
File HTML dari ZIP front-end berhenti di tengah elemen `My Rentals`. Halaman dilengkapi kembali agar selector yang digunakan JavaScript tersedia:
- Login
- Register
- Book Catalog
- Book Details
- My Rentals
- Admin Dashboard (overview, Book Management, User Management, Rental Management)
- Add/Edit Book modal

## Pengujian
Jalankan dari folder `backend`:

```bash
python -m unittest discover -s tests -v
```

## Batasan multi-instance
Data tetap menggunakan Python Dictionary sesuai larangan database pada tugas. Karena tiap proses Flask memiliki memori sendiri, dua backend VM di belakang Round Robin Load Balancer dapat menampilkan data yang berbeda. Jangan menyimpulkan bahwa penggabungan front-end dan backend dalam satu project otomatis menyelesaikan sinkronisasi antar-VM.
