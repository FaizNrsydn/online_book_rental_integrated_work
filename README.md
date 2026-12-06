# BOOKRENT — Online Book Rental System

Aplikasi web full-stack **Online Book Rental System (BOOKRENT)** yang mengintegrasikan frontend **HTML5/CSS3/JavaScript** dan backend **Python Flask REST API** menggunakan penyimpanan **in-memory Python Dictionary/List** (tanpa database) sesuai ketentuan Tugas-9, Tugas-10, dan kesiapan deployment Tugas-12.

---

## 1. Struktur Folder

```text
online_book_rental_integrated_work/
├── frontend/
│   ├── index.html             # Seluruh halaman SPA (Public, Member, Admin) + modal
│   ├── config.js              # Konfigurasi API_BASE_URL untuk local / VM terpisah
│   ├── app.js                 # Routing, auth session, REST integration, SVG charts, CRUD
│   └── styles.css             # Desain responsif BOOKRENT (Navy/White/Light Gray)
├── backend/
│   ├── app.py                 # Entrypoint Flask, CORS, SPA routes, & /api/health
│   ├── data.py                # STORE {"users", "books", "rentals"}, CREDENTIALS, REVOKED_TOKENS
│   ├── security.py            # Token signing (itsdangerous), Bearer auth, RBAC decorators
│   ├── utils.py               # Response helpers, ID generator, date/overdue helpers
│   ├── requirements.txt       # Dependensi Python backend (Flask, gunicorn)
│   ├── postman_collection.json
│   ├── routes/
│   │   ├── auth.py            # /api/auth/register, login, logout, me
│   │   ├── users.py           # /api/users CRUD (Admin protected)
│   │   ├── books.py           # /api/books CRUD & search/filter
│   │   └── rentals.py         # /api/rentals CRUD, return, & ownership guard
│   └── tests/
│       └── test_api.py        # Automated integration & business logic tests
├── .env.example               # Template environment variables
├── requirements.txt           # Salinan dependensi di root project
├── API_DOCUMENTATION.md       # Dokumentasi lengkap seluruh endpoint REST API
├── INTEGRATION_NOTES.md       # Catatan arsitektur integrasi
└── README.md
```

---

## 2. Fitur Aplikasi

### Halaman Publik
- **Login (`/login`)**: Logo BOOKRENT, validasi input, tombol Show/Hide Password, notifikasi error, tombol pengisi akun demo, dan redirect otomatis berdasarkan role (`admin` -> `/admin/dashboard`, `member` -> `/dashboard`).
- **Register (`/register`)**: Form Full Name, Email, Phone Number, Address, Password, dan Confirm Password dengan validasi kecocokan password, penolakan email duplikat, hashing password, dan role otomatis `member`.

### Halaman Member
- **Member Dashboard (`/dashboard`)**: Sidebar navigasi, topbar, 4 KPI cards (`Total Books`, `Available Books`, `Active Rentals`, `Overdue Rentals`), grafik Rental Analytics (Weekly/Monthly dari data backend), grafik Traffic Source (`Direct`, `Search`, `Referral` — berlabel `Demo Data`), dan tabel Recent Transactions.
- **Book Catalog (`/catalog`)**: Menampilkan seluruh buku aktif dengan cover buku, judul, penulis, kategori, stok tersedia, status ketersediaan, pencarian (title/author/category/ISBN), filter kategori, dan filter ketersediaan.
- **Book Details (`/books/{book_id}`)**: Detail lengkap buku (ISBN, tahun terbit, total & available copies, status), tombol **Rent This Book** (masa sewa default 7 hari) yang langsung memperbarui stok pada backend dan tampilan detail, serta tombol **Back to Catalog**.
- **My Rentals (`/my-rentals`)**: Menampilkan transaksi penyewaan milik member yang sedang login (`Borrowed`, `Overdue`, `Returned`), kolom Return Date, filter status/pencarian, lihat detail buku, dan tombol **Return** pada transaksi aktif.

### Halaman Admin
- **Admin Dashboard (`/admin/dashboard`)**: 4 KPI cards (`Total Users`, `Total Books`, `Active Rentals`, `Overdue Rentals`), Quick Actions (`+ Add New Book`, `+ Add New User`, `+ Create Rental`, `View Overdue Rentals`), grafik System Rental Analytics, Traffic Source (`Demo Data`), dan tabel Recent Transactions.
- **User Management (`/admin/users`)**: CRUD lengkap (Add User, View Details, Edit User, Delete/Deactivate User), pencarian, filter Role, filter Account Status, tanpa pernah menampilkan password atau `password_hash`.
- **Book Management (`/admin/books`)**: CRUD lengkap (Add Book, Edit Book termasuk status aktif/nonaktif, Delete/Deactivate Book), pencarian, filter kategori, dan filter status.
- **Rental Management (`/admin/rentals`)**: Melihat seluruh transaksi, membuat transaksi, melihat detail, mengubah data/jatuh tempo (`PUT`), memproses pengembalian (`PATCH .../return`), menghapus transaksi tidak valid (`DELETE`), pencarian, dan filter status.

---

## 3. Akun Demo Awal (`backend/data.py`)

| Role | Email | Password | Status |
|---|---|---|---|
| Member | `putri@example.com` | `Member123!` | Active |
| Member | `dimas@example.com` | `Member123!` | Active |
| Member | `siti@example.com` | `Member123!` | Inactive (uji penolakan login) |
| Admin | `admin@example.com` | `Admin123!` | Active |

---

## 4. Instalasi & Menjalankan Secara Lokal

Prasyarat: **Python 3.10+** sudah terpasang.

### Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
python backend/app.py
```

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
python backend/app.py
```

Setelah server berjalan, buka browser pada:

```text
http://127.0.0.1:5000
```

> **Penting**: Jangan membuka `frontend/index.html` langsung via `file://`. Jalankan server Flask (atau web server static + backend Flask) agar routing SPA dan pemanggilan REST API berjalan normal.

---

## 5. Menjalankan Pengujian Otomatis

```powershell
cd backend
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Atau di Linux/macOS:
```bash
cd backend
python -m unittest discover -s tests -v
```

Test suite (`backend/tests/test_api.py`) menguji:
- `GET /api/health`, penyajian seluruh route SPA dan static assets.
- CORS allowlist & `OPTIONS` preflight.
- Register, Login Admin/Member, Login gagal, Logout + pencabutan token, `GET /api/auth/me`.
- Pembatasan akses role (401/403 untuk admin endpoints & transaksi milik member lain).
- CRUD User, Book, dan Rental lengkap termasuk validasi stok, overdue detection, dan safe deactivation.

---

## 6. Persiapan Konfigurasi Deployment (Tugas-12 / AWS EC2)

Aplikasi sudah disiapkan agar frontend dan backend dapat di-host secara terpisah maupun bersamaan:

### A. Backend (Standalone Flask / Gunicorn di EC2 Backend VM)
1. Salin `.env.example` menjadi environment variables sistem:
   - `SECRET_KEY`: isi dengan string acak panjang (wajib berbeda pada production).
   - `CORS_ALLOWED_ORIGINS`: isi dengan URL/origin frontend VM, misalnya `http://<FRONTEND_EC2_IP>,http://localhost:8080`.
   - `FLASK_HOST=0.0.0.0`, `FLASK_PORT=5000`, `FLASK_DEBUG=false`.
2. Jalankan dengan Gunicorn (gunakan **`-w 1`** karena penyimpanan menggunakan Python Dictionary in-memory):
   ```bash
   cd backend
   gunicorn -w 1 -b 0.0.0.0:5000 app:app
   ```
3. Verifikasi kesehatan server melalui endpoint:
   ```text
   GET http://<BACKEND_EC2_IP>:5000/api/health
   ```

### B. Frontend (Static Web Application di EC2 Frontend VM / Nginx)
1. Upload seluruh isi folder `frontend/` (`index.html`, `config.js`, `app.js`, `styles.css`) ke web root Nginx (misalnya `/usr/share/nginx/html` atau `/var/www/bookrent`).
2. Ubah **`frontend/config.js`** agar mengarah ke alamat backend tanpa menyentuh `app.js`:
   ```javascript
   window.BOOKRENT_CONFIG = {
     API_BASE_URL: "http://<BACKEND_EC2_IP>:5000/api",
   };
   ```
3. Konfigurasikan Nginx SPA fallback (`try_files $uri /index.html;`) agar direct refresh pada `/login`, `/dashboard`, `/books/B001`, atau `/admin/users` tetap membuka `index.html`.

---

## 7. Batasan Penting Penyimpanan In-Memory

1. Aplikasi **tidak menggunakan database** (tidak ada MySQL, PostgreSQL, SQLite, MongoDB, dll.). Seluruh data disimpan di `STORE = {"users": {}, "books": {}, "rentals": {}}` dalam memori proses Python.
2. Data akan kembali ke seed data awal (`INITIAL_STORE`) setiap kali proses server Flask/Gunicorn di-restart.
3. Dua instance/VM backend yang berjalan terpisah **tidak otomatis berbagi data yang sama**, karena masing-masing proses memiliki memori tersendiri. Untuk deployment dengan satu proses per node, jalankan Gunicorn dengan 1 worker (`-w 1`) agar request dalam satu VM selalu membaca dictionary yang sama.


## 7. Deployment Backend ke Render

Untuk deployment backend Flask terpisah dari frontend Vercel, ikuti `RENDER_DEPLOYMENT_GUIDE.md` atau gunakan `render.yaml` melalui Render Blueprint.

Pada production, `APP_ENV=production`, `ADMIN_PASSWORD`, dan `SECRET_KEY` wajib tersedia. Aplikasi menolak start jika `ADMIN_PASSWORD` atau `SECRET_KEY` tidak diatur. Kode seed admin membaca password dari environment tersebut. Password demo `Admin123!` hanya untuk pengembangan lokal; jangan gunakan untuk service publik.

Gunakan satu Gunicorn worker (`-w 1`) karena data disimpan dalam Dictionary/List di memori proses. Pada paket Render Free, service dapat spin down setelah 15 menit idle dan restart dapat mengembalikan data ke seed awal.
