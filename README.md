# BOOKRENT — Online Book Rental System

Aplikasi web full-stack **Online Book Rental System (BOOKRENT)** yang mengintegrasikan frontend **HTML5/CSS3/JavaScript (Vanilla)** dan backend **Python Flask REST API** dalam satu repository, dirancang mengikuti prinsip **Twelve-Factor App** (*Codebase*, *Dependencies*, *Config*) dan siap dideploy sebagai satu **Vercel Multi-Service Project** dengan database **PostgreSQL (Neon)**.

---

## 1. Struktur Repository Aktual

```text
online_book_rental_integrated_work/
├── backend/
│   ├── __init__.py
│   ├── app.py                     # Entrypoint Flask (memuat .env lebih dulu, CORS, SPA dev routes, /api/health)
│   ├── data.py                    # Definisi seed awal & store in-memory fallback (development/testing)
│   ├── security.py                # Token signing (itsdangerous), Bearer auth, RBAC decorators
│   ├── storage.py                 # Adapter dual-mode: PostgreSQL (Neon) & in-memory dev fallback
│   ├── utils.py                   # Response helpers, ID generator, date & overdue calculation
│   ├── requirements.txt           # Daftar dependency Python backend
│   ├── postman_collection.json    # Koleksi request pengujian REST API
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── auth.py                # /api/auth/register, login, logout, me
│   │   ├── books.py               # /api/books CRUD & search/filter
│   │   ├── rentals.py             # /api/rentals CRUD, return, & ownership guard
│   │   └── users.py               # /api/users CRUD (Admin protected)
│   └── tests/
│       └── test_api.py            # Automated unit & integration tests
├── frontend/
│   ├── assets/
│   │   └── member-placeholder.svg # Aset placeholder profil
│   ├── index.html                 # Halaman SPA (Public, Member, Admin) + modal
│   ├── config.js                  # Konfigurasi API_BASE_URL (/api same-origin)
│   ├── team-data.js               # Data anggota kelompok untuk halaman /team
│   ├── app.js                     # Routing SPA, auth session, integrasi REST API, SVG charts, CRUD
│   ├── styles.css                 # Desain responsif BOOKRENT
│   └── vercel.json                # SPA fallback rewrite untuk service frontend
├── docs/
│   ├── API_DOCUMENTATION.md       # Spesifikasi lengkap seluruh endpoint REST API
│   ├── INTEGRATION_NOTES.md       # Catatan integrasi awal frontend-backend
│   ├── VERCEL_DEPLOYMENT_GUIDE.md # Panduan deployment frontend statis Vercel
│   └── VERCEL_FULLSTACK_DEPLOYMENT_GUIDE.md # Panduan deployment Multi-Service Vercel + Neon PostgreSQL
├── .env.example                   # Template seluruh environment variables (tanpa secret asli)
├── .gitignore                     # Mengabaikan .venv, .vercel, .env, dan .env.* (kecuali .env.example)
├── requirements.txt               # Daftar dependency Python root untuk Vercel Python Runtime
├── vercel.json                    # Konfigurasi Vercel Services (frontend + backend) & rewrites
└── README.md
```

---

## 2. Fitur Aplikasi

### Halaman Publik
- **Book Catalog (`/catalog` & `/`)**: Daftar buku aktif, pencarian (judul, penulis, kategori, ISBN), filter kategori, dan filter ketersediaan stok.
- **Book Details (`/books/{book_id}`)**: Detail lengkap buku (ISBN, tahun terbit, total & available copies, status) serta tombol **Rent This Book** (masa sewa default 7 hari).
- **Our Team (`/team`)**: Profil anggota tim pengembang BOOKRENT yang dapat diakses secara publik tanpa login.
- **Login (`/login`) & Register (`/register`)**: Autentikasi berbasis token (`Bearer`), validasi input, show/hide password, dan registrasi otomatis dengan role `member`.

### Halaman Member (`/dashboard`, `/my-rentals`)
- **Member Dashboard**: 4 KPI cards (`Total Books`, `Available Books`, `Active Rentals`, `Overdue Rentals`), grafik Rental Analytics (Weekly/Monthly dari backend), Traffic Source (`Demo Data`), dan Recent Transactions.
- **My Rentals**: Daftar penyewaan milik member yang sedang login (`Borrowed`, `Overdue`, `Returned`), filter status/pencarian, dan tombol **Return** untuk pengembalian buku.

### Halaman Admin (`/admin/dashboard`, `/admin/users`, `/admin/books`, `/admin/rentals`)
- **Admin Dashboard**: 4 KPI cards sistem, Quick Actions, System Rental Analytics, Traffic Source (`Demo Data`), dan Recent Transactions.
- **User Management**: CRUD pengguna lengkap, filter role & status, serta deaktivasi aman bagi pengguna yang memiliki riwayat transaksi.
- **Book Management**: CRUD buku lengkap, pengaturan stok dan status aktif/nonaktif, serta pencarian/filter.
- **Rental Management**: Melihat seluruh transaksi, membuat transaksi baru, memperbarui jatuh tempo/buku, memproses pengembalian buku, dan menghapus transaksi.

---

## 3. Penyimpanan Data & Keamanan Akun

Backend menggunakan arsitektur dual-mode pada [`backend/storage.py`](backend/storage.py):

1. **Mode Development / Testing (`APP_ENV=development` tanpa `DATABASE_URL`)**:
   - Menggunakan penyimpanan **in-memory Python Dictionary** (`STORE` di `backend/data.py`) agar aplikasi dan unit test dapat dijalankan secara lokal tanpa setup database eksternal.
   - Akun demo awal (`putri@example.com`, `dimas@example.com`, `siti@example.com`) **hanya** di-seed pada mode development/testing.
2. **Mode Production (`APP_ENV=production` atau `VERCEL_ENV=production`)**:
   - **Wajib** terhubung ke **PostgreSQL** (misalnya **Neon**) melalui `DATABASE_URL`.
   - Fallback in-memory **dinonaktifkan sepenuhnya** pada production (jika `DATABASE_URL` kosong, `/api/health` dan endpoint data mengembalikan HTTP `503`).
   - Akun demo member dengan password tetap **tidak** dibuat pada environment production.
   - Hanya akun administrator awal yang dibuat secara otomatis (bila belum ada admin di database) menggunakan `ADMIN_EMAIL` dan `ADMIN_PASSWORD` dari environment variables.

### Akun Demo Khusus Development Lokal
*(Hanya aktif ketika `APP_ENV=development`)*:

| Role | Email | Password Lokal | Status |
|---|---|---|---|
| Member | `putri@example.com` | `Member123!` | Active |
| Member | `dimas@example.com` | `Member123!` | Active |
| Member | `siti@example.com` | `Member123!` | Inactive (uji penolakan login) |
| Admin | `admin@example.com` | `Admin123!` (atau `ADMIN_PASSWORD` di `.env`) | Active |

---

## 4. Instalasi Dependencies

Prasyarat: **Python 3.10+** sudah terpasang.

- **Backend Python**: Semua dependency eksternal tercatat pada `requirements.txt` (root) dan `backend/requirements.txt`:
  - `Flask>=3.0,<4.0` (web framework & REST API)
  - `psycopg[binary]>=3.2,<4.0` (driver PostgreSQL v3 untuk Neon/PostgreSQL)
  - `python-dotenv>=1.0,<2.0` (pemuatan `.env` untuk pengembangan lokal)
- **Frontend**: Menggunakan HTML5, CSS3, dan Vanilla JavaScript tanpa npm dependencies sehingga tidak memerlukan `package.json` atau `node_modules`.

### Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## 5. Pengaturan Environment Variables

1. Salin `.env.example` menjadi `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
   *(Linux/macOS: `cp .env.example .env`)*
2. Sesuaikan nilai variabel di `.env` untuk kebutuhan lokal. Pada `backend/app.py`, `load_dotenv()` dipanggil paling awal sebelum modul konfigurasi/route diimpor.
3. File `.gitignore` dan `backend/.gitignore` mengabaikan `.env` dan seluruh variasi `.env.*` (`.env.local`, `.env.production`, dll.), sementara `.env.example` tetap diizinkan masuk ke repository.

| Variabel | Fungsi | Wajib di Production |
|---|---|---|
| `APP_ENV` | Mode environment (`development` / `production`) | Ya (`production`) |
| `SECRET_KEY` | Kunci signing token autentikasi | **Ya** |
| `ADMIN_EMAIL` | Email akun admin awal (default `admin@example.com`) | Disarankan |
| `ADMIN_PASSWORD` | Password akun admin awal | **Ya** |
| `DATABASE_URL` | PostgreSQL Neon connection URI (`?sslmode=require`) | **Ya** |
| `TOKEN_MAX_AGE` | Masa berlaku token dalam detik (default `604800`) | Opsional |
| `CORS_ALLOWED_ORIGINS` | Origin CORS tambahan selain same-origin | Opsional |
| `FLASK_HOST` / `FLASK_PORT` / `FLASK_DEBUG` | Pengaturan server lokal | Tidak (lokal saja) |

---

## 6. Menjalankan Aplikasi & Pengujian Lokal

### Menjalankan Server Lokal
```powershell
python backend/app.py
```
Buka browser pada `http://127.0.0.1:5000`.

### Menjalankan Automated Tests
```powershell
cd backend
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
*(Linux/macOS: `cd backend && python -m unittest discover -s tests -v`)*

---

## 7. Deployment ke Vercel (Multi-Service Project)

Deployment produksi menggunakan satu **Vercel Multi-Service Project** yang membaca [vercel.json](vercel.json) di root repository (service `frontend` dari `frontend/` dan service `backend` dari `backend/` dengan entrypoint `app:app`) serta database PostgreSQL Neon.

Panduan lengkap langkah konfigurasi dashboard Vercel, environment variables, Neon PostgreSQL, Preview Deployment, dan rollback tersedia di [docs/VERCEL_FULLSTACK_DEPLOYMENT_GUIDE.md](docs/VERCEL_FULLSTACK_DEPLOYMENT_GUIDE.md).

---

## 8. Penerapan Prinsip Twelve-Factor App (Referensi Laporan Akademik)

Proyek BOOKRENT menerapkan tiga prinsip awal **Twelve-Factor App** sebagai standar pengembangan aplikasi cloud-native:

### I. Codebase (*One codebase tracked in revision control, many deploys*)
- Seluruh komponen frontend (`frontend/`), backend (`backend/`), dokumentasi (`docs/`), dan konfigurasi deployment (`vercel.json`) dikelola dalam **satu repository Git** (`https://github.com/FaizNrsydn/online_book_rental_integrated_work`).
- Satu codebase yang sama digunakan di berbagai *deploy* (pengembangan lokal developer, Vercel Preview, dan Vercel Production) tanpa memisahkan kode ke repository berbeda ataupun memodifikasi kode sumber saat berpindah environment.

### II. Dependencies (*Explicitly declare and isolate dependencies*)
- Seluruh dependency Python dideklarasikan secara eksplisit dengan batasan versi kompatibel pada [`requirements.txt`](requirements.txt) dan [`backend/requirements.txt`](backend/requirements.txt) (`Flask`, `psycopg[binary]`, `python-dotenv`), tanpa mengandalkan package yang terpasang secara implisit di sistem operasi.
- Isolasi dependency lokal dilakukan menggunakan Python Virtual Environment (`.venv`), sedangkan pada Vercel, Python Runtime membangun lingkungan eksekusi terisolasi berdasarkan manifes `requirements.txt`.
- Frontend tetap memakai Vanilla HTML/CSS/JavaScript tanpa library eksternal sehingga tidak memerlukan `package.json`.

### III. Config (*Store config in the environment*)
- Seluruh konfigurasi yang berubah antar environment (`APP_ENV`, `SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `DATABASE_URL`, `TOKEN_MAX_AGE`, `CORS_ALLOWED_ORIGINS`) dipisahkan dari kode sumber dan dibaca melalui environment variables (`os.environ`).
- Template konfigurasi terdokumentasi pada [`.env.example`](.env.example), sementara file `.env` dan `.env.*` dikecualikan dari Git melalui [`.gitignore`](.gitignore) agar secret tidak pernah terunggah ke GitHub.
- Untuk pengembangan lokal, `python-dotenv` memuat `.env` di awal [`backend/app.py`](backend/app.py) sebelum modul lain diimpor (`override=False`), sedangkan pada mode production aplikasi memvalidasi ketersediaan `SECRET_KEY`, `ADMIN_PASSWORD`, dan `DATABASE_URL` secara ketat tanpa silent fallback.
