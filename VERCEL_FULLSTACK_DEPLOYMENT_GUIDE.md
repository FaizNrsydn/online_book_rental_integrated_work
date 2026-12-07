# Panduan Full-Stack Deployment BOOKRENT di Vercel (Single Project)

Panduan ini menjelaskan langkah-langkah untuk men-deploy aplikasi **BOOKRENT** (Frontend statis di `public/` + Backend Python Flask REST API di `api/index.py` + Persistent PostgreSQL Database) dalam **satu Vercel Project** pada paket gratis **Hobby**, menggunakan project Vercel yang sudah ada (`https://onlinebookrentalintegratedwork-fron.vercel.app`).

---

## Arsitektur Full-Stack di Vercel

```text
https://<domain-vercel>
 ├── /                  -> public/index.html (Vercel Edge Static CDN)
 ├── /catalog, /team... -> rewrite -> /index.html (SPA Frontend)
 ├── /styles.css, /app.js, /config.js, /team-data.js, /assets/* -> public/*
 └── /api/*             -> rewrite -> /api/index (Vercel Python Function -> backend/app.py)
                                        └── PostgreSQL (Neon / Supabase via DATABASE_URL)
```

- Frontend memanggil backend menggunakan same-origin relative URL `/api` (`public/config.js` & `frontend/config.js`).
- Tidak membutuhkan AWS EC2, Render, Tailscale, Cloudflare Tunnel, atau perintah Gunicorn di Vercel.

---

## 1. Persiapan GitHub

1. Pastikan Anda bekerja pada branch `vercel-fullstack` (jangan langsung mendorong perubahan yang belum diuji ke `main`).
2. Verifikasi file penting sudah ada di repository:
   - `vercel.json` (root repository)
   - `requirements.txt` (root repository: `Flask` dan `psycopg[binary]`)
   - `api/index.py` (entrypoint Python Function Vercel)
   - `public/` (berisi `index.html`, `styles.css`, `app.js`, `config.js`, `team-data.js`, `assets/`)
   - `backend/` (`app.py`, `storage.py`, `data.py`, `security.py`, `utils.py`, `routes/`)
3. Pastikan file `.env` **tidak** ter-commit (`.gitignore` sudah mengabaikan `.env`).
4. Commit dan push branch `vercel-fullstack` ke GitHub:
   ```bash
   git status
   git add .
   git commit -m "Configure full-stack BOOKRENT for single-project Vercel deployment"
   git push -u origin vercel-fullstack
   ```

---

## 2. Mengubah Root Directory Vercel Menjadi Root Repository (`.`)

Karena sebelumnya project Vercel Anda menggunakan Root Directory `frontend`, ubah pengaturannya agar Vercel membaca `vercel.json`, `api/index.py`, `requirements.txt`, `backend/`, dan `public/` dari root repository:

1. Buka [Vercel Dashboard](https://vercel.com) dan pilih project BOOKRENT yang sudah ada.
2. Masuk ke tab **Settings** -> **General** (atau **Build and Deployment**).
3. Pada bagian **Root Directory**, klik **Edit**.
4. Hapus nilai `frontend` dan kosongkan / pilih root repository **`.`** (atau `./`), lalu klik **Save**.

---

## 3. Pengaturan Framework Preset

1. Masih di **Settings** -> **Build and Deployment**, pada **Framework Preset** pilih **`Other`**.
2. Vercel secara otomatis mendeteksi Python Serverless Function pada `api/index.py` dan aset statis pada `public/` berdasarkan `vercel.json` dan `requirements.txt`.

---

## 4. Pengaturan Build Command dan Output Directory

Pastikan pengaturan Build & Output pada project Vercel adalah:

| Pengaturan | Nilai |
|---|---|
| **Framework Preset** | `Other` |
| **Root Directory** | `.` *(kosong / root repository)* |
| **Build Command** | *(Kosongkan / matikan override)* |
| **Output Directory** | *(Kosongkan / default — Vercel otomatis menyajikan folder `public/`)* |
| **Install Command** | *(Kosongkan — Vercel otomatis menginstal `requirements.txt`)* |

> **Catatan**: Jika sebelumnya Anda mengisi Output Directory `.` secara manual saat menggunakan Root Directory `frontend`, pastikan opsi override **Output Directory** dimatikan atau diarahkan ke `public` agar `public/` tersaji di `/` dengan benar.

---

## 5. Environment Variables yang Harus Ditambahkan

Masuk ke **Settings** -> **Environment Variables** pada project Vercel Anda, lalu tambahkan variabel berikut untuk environment **Preview** dan **Production**:

| Nama Variabel | Contoh / Keterangan | Wajib? |
|---|---|---|
| `APP_ENV` | `production` | Wajib |
| `SECRET_KEY` | String acak panjang (min. 32 karakter, mis. hasil `python -c "import secrets; print(secrets.token_hex(32))"`) | **Wajib** |
| `ADMIN_EMAIL` | `admin@example.com` (atau email admin pilihan Anda) | Disarankan |
| `ADMIN_PASSWORD` | Password admin yang kuat dan unik | **Wajib** |
| `DATABASE_URL` | Connection string PostgreSQL dari Neon atau Supabase | **Wajib untuk data persisten** |
| `TOKEN_MAX_AGE` | `604800` (7 hari dalam detik) | Opsional |
| `CORS_ALLOWED_ORIGINS` | `https://onlinebookrentalintegratedwork-fron.vercel.app` (same-origin sudah diizinkan otomatis, ini untuk domain tambahan bila ada) | Opsional |

> **Penting**: Jangan pernah menuliskan nilai asli `SECRET_KEY`, `ADMIN_PASSWORD`, atau `DATABASE_URL` ke dalam file kode atau GitHub.

---

## 6. Konfigurasi Persistent Database (Neon / Supabase Gratis)

Karena Vercel Python Functions bersifat *stateless* (memori di-reset saat *cold start* atau perpindahan instance), penyimpanan `in-memory-dictionary` tidak mempertahankan data secara permanen. Gunakan database PostgreSQL gratis:

### Opsi A: Neon (Direkomendasikan — Gratis tanpa kartu kredit)
1. Daftar/login di [https://neon.tech](https://neon.tech) -> **Create a Project** (pilih region terdekat, mis. Singapore).
2. Pada dashboard project Neon, klik **Connection Details** dan pilih **Pooled connection** (format: `postgresql://neondb_owner:...@ep-...-pooler....aws.neon.tech/neondb?sslmode=require`).
3. Salin connection string tersebut dan simpan sebagai nilai `DATABASE_URL` di Vercel Environment Variables.

### Opsi B: Supabase (Gratis tanpa kartu kredit)
1. Daftar/login di [https://supabase.com](https://supabase.com) -> **New Project**.
2. Buka **Project Settings** -> **Database** -> **Connection string (URI)** dan pilih mode **Transaction pooler** (`port 6543`) yang kompatibel dengan serverless.
3. Ganti `[YOUR-PASSWORD]` dengan password database Anda, tambahkan `?sslmode=require` bila belum ada, lalu simpan sebagai `DATABASE_URL` di Vercel.

### Cara Kerja Inisialisasi Database di `backend/storage.py`
- Saat request pertama masuk dengan `DATABASE_URL` aktif, backend otomatis menjalankan `CREATE TABLE IF NOT EXISTS` (non-destruktif) untuk tabel `app_meta`, `users`, `books`, `rentals`, dan `revoked_tokens`.
- Seed awal buku dan member contoh hanya dijalankan **satu kali** (dikunci secara atomik melalui baris `initial_seed_v1` pada tabel `app_meta`).
- Seed akun Admin (`ADMIN_EMAIL` & `ADMIN_PASSWORD`) hanya dibuat jika belum ada user ber-role `admin` di tabel `users`.

---

## 7. Cara Membuat Preview Deployment

1. Pastikan `vercel-fullstack` sudah di-push ke GitHub dan seluruh Environment Variables di atas sudah dicentang untuk **Preview**.
2. Vercel otomatis membuat **Preview Deployment** setiap kali Anda push ke branch `vercel-fullstack`.
3. Atau secara manual di Vercel Dashboard: buka tab **Deployments** -> **Create Deployment** -> pilih branch `vercel-fullstack` -> klik **Deploy**.
4. Catat URL Preview yang dihasilkan (misalnya `https://onlinebookrentalintegratedwork-git-vercel-fullstack-...vercel.app`).

---

## 8. Cara Memeriksa Function Logs

1. Buka project Vercel Anda -> pilih deployment Preview yang baru selesai.
2. Klik tab **Logs** (atau **Functions** -> pilih `api/index`).
3. Uji beberapa request API dari browser, lalu pantau log eksekusi Python untuk memastikan tidak ada error `500`, error import modul, maupun error koneksi `DATABASE_URL`.

---

## 9. Cara Menguji Endpoint API & Halaman Preview

Buka URL Preview di browser dan periksa:

1. **Health Check API**:
   ```text
   GET https://<preview-url>/api/health
   ```
   Pastikan response JSON mengembalikan:
   - `"success": true`
   - `"status": "healthy"`
   - `"storage": "postgresql"`
   - `"database_configured": true`
   - `"database_connected": true`
2. **Halaman Publik & SPA Refresh**:
   - Buka `/`, `/catalog`, `/team`, `/login`, `/register`, lalu tekan `F5` / refresh pada masing-masing URL (tidak boleh `404`).
3. **Alur End-to-End dengan Database**:
   - Lakukan **Register** member baru -> verifikasi dapat **Login** -> sewa buku -> refresh halaman / tunggu beberapa saat lalu cek kembali **My Rentals** untuk memastikan data tetap tersimpan di PostgreSQL.
   - Login sebagai **Admin** menggunakan `ADMIN_EMAIL` dan `ADMIN_PASSWORD` dari Environment Variables -> uji **User Management**, **Book Management**, dan **Rental Management**.

---

## 10. Cara Mempromosikan Deployment Preview Menjadi Production

Setelah seluruh pengujian pada **Preview Deployment** berhasil tanpa error:

1. **Cara 1 (Melalui GitHub Pull Request — Direkomendasikan)**:
   - Buat Pull Request dari branch `vercel-fullstack` ke `main` di GitHub.
   - Review perubahan dan lakukan **Merge Pull Request** ke `main`.
   - Vercel akan otomatis men-deploy branch `main` ke domain production (`https://onlinebookrentalintegratedwork-fron.vercel.app`).
2. **Cara 2 (Promote langsung dari Vercel Dashboard)**:
   - Buka tab **Deployments** -> klik menu titik tiga (`...`) pada Preview Deployment yang sudah teruji -> pilih **Promote to Production**.

---

## 11. Cara Rollback Jika Deployment Gagal

Jika terjadi kendala setelah update ke Production:

1. Buka project di Vercel Dashboard -> masuk ke tab **Deployments**.
2. Cari deployment Production sebelumnya yang masih berstatus **Ready** dan berjalan normal.
3. Klik menu titik tiga (`...`) pada deployment lama tersebut -> pilih **Instant Rollback**.
4. Domain production akan langsung kembali melayani versi sebelumnya dalam hitungan detik tanpa perlu menunggu build ulang.
