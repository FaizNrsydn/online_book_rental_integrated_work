# Panduan Deployment Frontend BOOKRENT ke Vercel (Paket Gratis Hobby)

Panduan ini menjelaskan langkah demi langkah untuk men-deploy frontend statis **BOOKRENT** (HTML5, CSS3, JavaScript) ke **Vercel** menggunakan paket gratis **Hobby**, tanpa memindahkan file Python backend ke deployment frontend statis.

---

## Prasyarat Sebelum Deployment

1. Pastikan data anggota kelompok sudah diisi pada `frontend/team-data.js` (nama lengkap, NIM, program studi, peran, deskripsi, dan foto portrait di `frontend/assets/`).
2. Pastikan konfigurasi `frontend/vercel.json` sudah ada di dalam folder `frontend/`:
   ```json
   {
     "$schema": "https://openapi.vercel.sh/vercel.json",
     "rewrites": [
       {
         "source": "/(.*)",
         "destination": "/index.html"
       }
     ]
   }
   ```
3. **Konfigurasi API (`frontend/config.js`)**:
   - Pada komputer lokal (`localhost` / `127.0.0.1`), frontend otomatis menggunakan `LOCAL_API_BASE_URL = "/api"`.
   - Pada domain publik Vercel, `PRODUCTION_API_BASE_URL` bernilai kosong (`""`) secara default jika backend publik belum tersedia.
   - Ketika backend Flask sudah memiliki URL publik (misalnya di-host secara terpisah dengan HTTPS/HTTP dan `CORS_ALLOWED_ORIGINS` mencakup domain Vercel Anda), ubah `PRODUCTION_API_BASE_URL` di `frontend/config.js` ke URL backend publik tersebut (contoh: `"https://api-bookrent.example.com/api"`).
   - **Catatan**: Fitur dinamis (Login, Register, Dashboard, Catalog API, Rentals, Admin CRUD) membutuhkan backend yang dapat diakses secara publik. Jika backend publik belum tersedia, halaman statis seperti **Our Team (`/team`)** tetap dapat diakses normal dan aplikasi akan menampilkan informasi koneksi API yang jelas.

---

## 1. Persiapan Repository GitHub

1. Pastikan seluruh perubahan terbaru sudah berada di folder project (termasuk `frontend/vercel.json`, `frontend/team-data.js`, `frontend/config.js`, `frontend/index.html`, `frontend/styles.css`, `frontend/app.js`, dan `frontend/assets/`).
2. Jangan menaruh file `.env`, `SECRET_KEY`, password, atau token rahasia ke dalam repository Git.
3. Inisialisasi Git (jika belum) lalu commit dan push ke repository GitHub:
   ```bash
   git status
   git add .
   git commit -m "Prepare BOOKRENT frontend and Our Team page for Vercel deployment"
   git push -u origin main
   ```

---

## 2. Menghubungkan GitHub ke Vercel

1. Buka [https://vercel.com](https://vercel.com) dan login (atau daftar menggunakan paket **Hobby** gratis).
2. Pilih **Continue with GitHub**.
3. Berikan izin akses GitHub App Vercel ke akun/organisasi GitHub Anda (pilih seluruh repository atau khusus repository project BOOKRENT ini).

---

## 3. Import Repository ke Vercel

1. Dari Vercel Dashboard, klik tombol **Add New...** -> **Project**.
2. Pada bagian **Import Git Repository**, cari repository project BOOKRENT Anda.
3. Klik tombol **Import** di sebelah nama repository tersebut.

---

## 4. Pengaturan Root Directory (`frontend`)

1. Pada halaman **Configure Project**, cari bagian **Root Directory**.
2. Klik **Edit**, pilih folder **`frontend`**, lalu klik **Continue**.
3. Dengan pengaturan ini, Vercel hanya men-deploy file statis di dalam folder `frontend/` dan tidak memasukkan file Python di `backend/`.

---

## 5. Pengaturan Framework Preset (`Other`)

1. Pada dropdown **Framework Preset**, pastikan terpilih **`Other`** (karena project frontend ini menggunakan HTML, CSS, dan Vanilla JavaScript tanpa bundler seperti Vite/Next.js).

---

## 6. Pengaturan Build Command dan Output Directory

Buka bagian **Build and Output Settings** dan pastikan pengaturannya sebagai berikut:

| Pengaturan | Nilai |
|---|---|
| **Framework Preset** | `Other` |
| **Root Directory** | `frontend` |
| **Build Command** | *(Kosongkan / Empty, atau nonaktifkan override)* |
| **Output Directory** | `.` *(titik, atau default mengikuti root `frontend`)* |
| **Install Command** | *(Kosongkan / Empty, karena tidak menggunakan `package.json`)* |

---

## 7. Melakukan Deployment

1. Periksa kembali seluruh konfigurasi di atas (tidak perlu menambahkan `SECRET_KEY` atau environment variable backend di project frontend statis ini).
2. Klik tombol **Deploy**.
3. Tunggu proses build & upload selesai (biasanya kurang dari 1 menit untuk situs statis).

---

## 8. Memeriksa Deployment Status

1. Buka tab **Deployments** pada halaman project Vercel Anda.
2. Pastikan deployment terbaru berstatus **`Ready`** (dengan indikator hijau).
3. Jika terjadi error pada deployment, klik baris deployment tersebut dan periksa bagian **Build Logs** untuk memastikan `Root Directory` sudah mengarah ke `frontend` dan `vercel.json` berformat JSON valid.

---

## 9. Membuka Production URL

1. Pada halaman **Project Overview** atau hasil deployment berstatus **Ready**, klik tombol **Visit** atau salin domain produksi yang diberikan Vercel (misalnya `https://<nama-project>.vercel.app`).
2. Uji langsung beberapa URL berikut di browser untuk memastikan SPA rewrite (`vercel.json`) bekerja tanpa error `404`:
   - `https://<nama-project>.vercel.app/team` (harus langsung membuka halaman **Our Team – BOOKRENT** tanpa perlu login)
   - `https://<nama-project>.vercel.app/catalog`
   - `https://<nama-project>.vercel.app/login`
   - `https://<nama-project>.vercel.app/register`
3. Uji tampilan pada ukuran layar desktop, tablet, dan mobile (melalui DevTools Responsive Mode atau perangkat ponsel).

---

## 10. Melakukan Redeployment Setelah Perubahan Kode

Setiap kali ada pembaruan kode frontend (misalnya mengganti data placeholder di `frontend/team-data.js`, menambah foto asli anggota di `frontend/assets/`, atau mengisi `PRODUCTION_API_BASE_URL` di `frontend/config.js`):

1. Lakukan commit dan push ke branch utama (`main`) di GitHub:
   ```bash
   git add frontend/
   git commit -m "Update team profile data / production API URL"
   git push origin main
   ```
2. Vercel secara otomatis mendeteksi push baru dan menjalankan deployment ulang (*automatic Git deployment*).
3. Alternatif manual: buka tab **Deployments** di dashboard Vercel -> klik ikon tiga titik (`...`) pada deployment terbaru -> pilih **Redeploy**.

---

## Checklist Bukti Screenshot Deployment (Untuk Laporan Tugas-12)

Setelah deployment benar-benar berhasil dan status **Ready** di Vercel, ambil screenshot asli dari deployment Anda sesuai daftar berikut:

- [ ] **Screenshot Vercel Project Overview** (menampilkan nama project, domain, dan repository GitHub terhubung).
- [ ] **Screenshot tab Deployments dengan status Ready** (menampilkan daftar deployment dengan badge hijau `Ready`).
- [ ] **Screenshot Production Deployment** (detail deployment produksi beserta preview / link aktif).
- [ ] **Screenshot domain Vercel** (address bar browser menampilkan URL `https://*.vercel.app` yang aktif).
- [ ] **Screenshot halaman Our Team** (`/team` pada domain Vercel, menampilkan Hero, Profile Cards seluruh anggota, dan Project Contribution).
- [ ] **Screenshot halaman Dashboard** (`/dashboard` atau `/admin/dashboard` saat terhubung ke backend publik).
- [ ] **Screenshot Book Catalog** (`/catalog` pada domain Vercel).

> **Penting**: Seluruh screenshot harus diambil dari deployment Vercel yang benar-benar sudah dilakukan dan diverifikasi secara langsung.
