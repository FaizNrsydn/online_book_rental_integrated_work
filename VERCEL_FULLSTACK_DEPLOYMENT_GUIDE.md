# Panduan Full-Stack Deployment BOOKRENT di Vercel (Multi-Service Project)

Panduan ini menjelaskan deployment aplikasi **BOOKRENT** sebagai **satu Vercel Multi-Service Project** pada domain `https://onlinebookrentalintegratedwork-fron.vercel.app` (paket gratis Hobby), menggunakan **Vercel Services** (`vercel.json`) untuk menjalankan frontend statis (`frontend/`) dan backend Python Flask (`backend/` dengan entrypoint `app:app`) bersama PostgreSQL **Neon**.

---

## Arsitektur Vercel Services

```text
vercel.json (Root Repository: .)
├── services.frontend  (root: "frontend/", framework: null)
├── services.backend   (root: "backend/", framework: "flask", entrypoint: "app:app")
│                        └── PostgreSQL Neon (wajib via DATABASE_URL pada production)
└── rewrites
     ├── /api/(.*)                              -> service: backend (path asli /api/... dipertahankan)
     ├── /api                                   -> service: backend
     ├── /(styles.css|app.js|config.js|team-data.js) -> service: frontend
     ├── /assets/(.*)                           -> service: frontend
     └── /(.*)                                  -> service: frontend (path: /index.html untuk SPA)
```

> **Catatan Penyelesaian Duplikasi Backend**:
> Sebelumnya file `render.yaml` mendefinisikan service `bookrent-api` yang mengarah ke `backend/app.py`, sehingga Vercel mendeteksi dua backend (`backend` dan `bookrent-api`). File `render.yaml` telah dihapus dan digantikan oleh konfigurasi **Vercel Services** di `vercel.json` yang secara eksplisit mendefinisikan 1 service `frontend` (`frontend/`) dan 1 service `backend` (`backend/`, `app:app`).

---

## 1. Persiapan GitHub (`main`)

1. Pastikan seluruh perubahan terbaru sudah berada pada branch `main` (tanpa `.env` maupun kredensial).
2. Verifikasi struktur utama repository:
   - `vercel.json` (root repository dengan schema `services` & `rewrites`)
   - `frontend/` (`index.html`, `styles.css`, `app.js`, `config.js`, `team-data.js`, `assets/`, `vercel.json`)
   - `backend/` (`app.py`, `storage.py`, `data.py`, `security.py`, `utils.py`, `requirements.txt`, `routes/`)
   - `requirements.txt` (root & `backend/requirements.txt`: `Flask>=3.0,<4.0`, `psycopg[binary]>=3.2,<4.0`)

---

## 2. Pengaturan Project di Dashboard Vercel

1. Buka **Vercel Dashboard** pada project BOOKRENT yang sudah ada (jangan membuat project baru).
2. Masuk ke **Settings** -> **Build and Deployment**:
   - **Root Directory**: ubah ke **`.`** *(atau kosongkan agar mengarah ke root repository `/`)*.
   - **Framework Preset**: pilih **`Other`** (Vercel otomatis membaca blok `"services"` di `vercel.json`).
   - **Build Command**: kosongkan / matikan override.
   - **Output Directory**: kosongkan / matikan override.
   - **Install Command**: kosongkan / matikan override.

---

## 3. Konfigurasi PostgreSQL Neon

1. Masuk ke [https://neon.tech](https://neon.tech) (paket gratis tanpa kartu kredit) -> **Create Project**.
2. Pada dashboard Neon, buka **Connection Details** dan pilih **Pooled connection** (`postgresql://...?sslmode=require`).
3. Salin connection string tersebut untuk digunakan sebagai `DATABASE_URL` di Vercel.

> Pada mode production (`APP_ENV=production` atau `VERCEL_ENV=production`), backend **tidak** menggunakan fallback in-memory secara diam-diam. Jika `DATABASE_URL` belum diisi, `/api/health` dan endpoint data mengembalikan status HTTP `503`.

---

## 4. Environment Variables di Vercel

Masuk ke **Settings** -> **Environment Variables**, lalu tambahkan variabel berikut untuk environment **Preview** dan **Production**:

| Nama Variabel | Keterangan | Wajib |
|---|---|---|
| `APP_ENV` | `production` | Wajib |
| `SECRET_KEY` | String acak panjang untuk signing token autentikasi | Wajib |
| `ADMIN_EMAIL` | Email akun admin awal (default: `admin@example.com`) | Disarankan |
| `ADMIN_PASSWORD` | Password akun admin awal | Wajib |
| `DATABASE_URL` | Connection string PostgreSQL Neon (`?sslmode=require`) | Wajib |
| `TOKEN_MAX_AGE` | Masa berlaku token dalam detik (default: `604800`) | Opsional |

*(Variabel `CORS_ALLOWED_ORIGINS` bersifat opsional karena request same-origin pada domain Vercel sudah diizinkan otomatis di `backend/app.py`).*

---

## 5. Langkah Deployment Preview

1. Pastikan branch `main` sudah di-push ke GitHub dan Environment Variables sudah terpasang untuk **Preview** (atau gunakan Vercel CLI untuk preview deployment).
2. Jika ingin membuat Preview Deployment dari Git tanpa langsung menimpa Production, buat deployment melalui **Deployments** -> **Create Deployment** (atau buat branch preview dari `main`), tunggu hingga build kedua service (`frontend` dan `backend`) berstatus **Ready**.
3. Periksa tab **Logs** untuk memastikan service `backend` (`app:app`) tidak mengalami error import atau koneksi database.
4. Uji URL Preview pada endpoint berikut:
   - `GET https://<preview-url>/api/health` -> harus mengembalikan `200 OK` dengan `"storage": "postgresql"` dan `"database_connected": true`.
   - `GET https://<preview-url>/` -> halaman utama BOOKRENT.
   - `GET https://<preview-url>/catalog`, `/team`, `/login`, `/register` (termasuk refresh halaman langsung) -> tidak boleh `404`.
   - Alur Register -> Login -> Sewa Buku -> Return -> Admin Dashboard -> pastikan data tersimpan permanen di Neon PostgreSQL.

---

## 6. Promosi ke Production & Rollback

1. Setelah Preview Deployment teruji penuh, lakukan **Promote to Production** di tab **Deployments** Vercel (atau redeploy `main` ke Production).
2. Jika ditemukan masalah setelah rilis, gunakan **Instant Rollback** pada tab **Deployments** menuju deployment Production sebelumnya yang berstatus **Ready**.
