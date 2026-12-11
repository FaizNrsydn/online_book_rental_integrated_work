# BOOKRENT — API Documentation

Base URL (same-origin default): `http://127.0.0.1:5000/api`

Semua response mengikuti format JSON yang konsisten:

```json
{
  "success": true,
  "message": "Pesan deskriptif.",
  "data": {}
}
```

Response error:

```json
{
  "success": false,
  "message": "Pesan error.",
  "details": {}
}
```

## Authentication & Authorization

Endpoint terproteksi menggunakan header HTTP:

```http
Authorization: Bearer <token>
```

Token ditandatangani menggunakan `SECRET_KEY` (dari environment variable) dan dikirim pada response `POST /api/auth/login` dan `POST /api/auth/register`.

---

## 1. Health & Index

### `GET /api/health`
- **Access**: Public
- **Response `200`**:
```json
{
  "success": true,
  "status": "healthy",
  "message": "API is healthy.",
  "storage": "in-memory-dictionary",
  "timestamp": "2026-12-06T09:41:23+00:00"
}
```

### `GET /api`
- **Access**: Public
- **Response `200`**: Daftar endpoint utama API.

---

## 2. Authentication Endpoints (`/api/auth`)

### `POST /api/auth/register`
- **Access**: Public
- **Body**:
```json
{
  "full_name": "Budi Santoso",
  "email": "budi@example.com",
  "phone_number": "081234567890",
  "address": "Purwokerto, Indonesia",
  "password": "Password123!",
  "confirm_password": "Password123!"
}
```
- **Notes**:
  - `confirm_password` bersifat opsional untuk API client, tetapi jika dikirim harus sama dengan `password`.
  - Akun baru otomatis memiliki `role: "member"` dan `account_status: "active"`.
  - Password disimpan ter-hash pada `CREDENTIALS` dan tidak pernah dikembalikan.
- **Response `201`**: User object di `data` + `token`.
- **Errors**: `400` (validasi), `409` (email duplikat).

### `POST /api/auth/login`
- **Access**: Public
- **Body**:
```json
{
  "email": "putri@example.com",
  "password": "Member123!"
}
```
- **Response `200`**: User object di `data` + `token`.
- **Errors**: `400` (input kosong), `401` (email/password salah), `403` (akun inactive).

### `POST /api/auth/logout`
- **Access**: Authenticated (idempotent)
- **Header**: `Authorization: Bearer <token>`
- **Response `200`**: Mencabut token aktif (dimasukkan ke `REVOKED_TOKENS`).

### `GET /api/auth/me`
- **Access**: Authenticated (`member` / `admin`)
- **Header**: `Authorization: Bearer <token>`
- **Response `200`**: Profil user yang sedang login.
- **Errors**: `401` (token tidak ada/tidak valid/sudah logout), `403` (akun nonaktif).

---

## 3. User Management Endpoints (`/api/users`)

### `GET /api/users`
- **Access**: Admin only
- **Query Params**:
  - `role` (`admin` | `member`)
  - `status` (`active` | `inactive`)
  - `search` (cari `user_id`, `full_name`, `email`, `phone_number`)
- **Response `200`**: Array of User objects (tanpa `password_hash`).

### `POST /api/users`
- **Access**: Admin only
- **Body**:
```json
{
  "full_name": "Rina Wijaya",
  "email": "rina@example.com",
  "phone_number": "081234567899",
  "address": "Semarang, Indonesia",
  "role": "member",
  "account_status": "active",
  "password": "Password123!"
}
```
- **Notes**: `password` opsional (default `Member123!` jika tidak dikirim).
- **Response `201`**: User object.
- **Errors**: `400` (validasi), `409` (email duplikat).

### `GET /api/users/{user_id}`
- **Access**: Admin, atau user pemilik `user_id` tersebut.
- **Response `200`**: User object.
- **Errors**: `403` (member mengakses user lain), `404` (tidak ditemukan).

### `PUT /api/users/{user_id}`
- **Access**: Admin only
- **Body**: Atribut parsial/lengkap (`full_name`, `email`, `phone_number`, `address`, `role`, `account_status`, opsional `password`).
- **Response `200`**: User object terbaru.
- **Errors**: `400`, `404`, `409` (email duplikat).

### `DELETE /api/users/{user_id}`
- **Access**: Admin only
- **Behavior**:
  - Jika user memiliki riwayat transaksi di `STORE["rentals"]`, akun diubah menjadi `account_status: "inactive"` (deaktivasi aman).
  - Jika belum memiliki riwayat transaksi, user dihapus dari `STORE["users"]`.
  - Admin tidak dapat menghapus/menonaktifkan akunnya sendiri (`409`).
- **Response `200`**: User object yang dihapus/dinonaktifkan.

---

## 4. Book Management Endpoints (`/api/books`)

### `GET /api/books`
- **Access**: Public (Admin dengan token valid dapat mengirim `?active_only=false` untuk melihat buku nonaktif).
- **Query Params**:
  - `search` (cari `title`, `author`, `category`, `isbn`)
  - `category` (filter kategori persis, case-insensitive)
  - `availability` (`available` | `unavailable`)
  - `active_only` (`true` | `false`, khusus Admin)
- **Response `200`**: Array of Book objects.

### `POST /api/books`
- **Access**: Admin only
- **Body**:
```json
{
  "title": "Fluent Python",
  "author": "Luciano Ramalho",
  "category": "Programming",
  "isbn": "9781492056355",
  "publication_year": 2022,
  "total_copies": 4,
  "is_active": true
}
```
- **Response `201`**: Book object (`available_copies == total_copies`).
- **Errors**: `400`, `409` (ISBN duplikat).

### `GET /api/books/{book_id}`
- **Access**: Public (untuk buku aktif; buku nonaktif hanya dapat diakses Admin).
- **Response `200`**: Book object.
- **Errors**: `404`.

### `PUT /api/books/{book_id}`
- **Access**: Admin only
- **Body**: `title`, `author`, `category`, `isbn`, `publication_year`, `total_copies`, `is_active`. (`available_copies` tidak dapat diubah manual; dihitung otomatis dari `total_copies - currently_borrowed`).
- **Response `200`**: Book object terbaru.
- **Errors**: `400`, `404`, `409` (`total_copies < currently_borrowed` atau ISBN duplikat).

### `DELETE /api/books/{book_id}`
- **Access**: Admin only
- **Behavior**:
  - Jika buku pernah disewa, `is_active` diubah menjadi `false`.
  - Jika belum pernah disewa, buku dihapus dari `STORE["books"]`.
- **Response `200`**: Book object.

---

## 5. Rental & Return Endpoints (`/api/rentals`)

### `GET /api/rentals`
- **Access**: Authenticated
  - **Member**: Hanya mengembalikan transaksi miliknya sendiri. Mengirim `?user_id=<id_lain>` ditolak dengan `403`.
  - **Admin**: Mengembalikan seluruh transaksi; mendukung query `?user_id=`, `?status=` (`borrowed` | `overdue` | `returned`), `?search=`.
- **Response `200`**: Array of Rental views (disertai `user_name`, `user_email`, `book_title`, `status` terhitung otomatis).

### `POST /api/rentals`
- **Access**: Authenticated
  - **Member**: Hanya boleh menyewa untuk `user_id` miliknya sendiri (jika mengirim `user_id` milik orang lain -> `403`).
  - **Admin**: Dapat membuat rental untuk user aktif mana pun.
- **Body**:
```json
{
  "user_id": "U001",
  "book_id": "B001"
}
```
- **Behavior**:
  - Default `rental_date` = hari ini, `due_date` = `rental_date + 7 hari`.
  - Memvalidasi user aktif, buku aktif, dan `available_copies > 0`.
  - Mengurangi `available_copies` sebanyak `1`.
- **Response `201`**: Rental view.
- **Errors**: `400`, `403`, `404`, `409` (stok habis, user inactive, buku inactive).

### `GET /api/rentals/{rental_id}`
- **Access**: Admin, atau Member pemilik transaksi tersebut (`403` jika mengakses milik member lain).
- **Response `200`**: Rental view.

### `PUT /api/rentals/{rental_id}`
- **Access**: Admin only
- **Body**: `user_id`, `book_id`, `rental_date`, `due_date`.
- **Behavior**: Tidak dapat mengubah transaksi yang sudah dikembalikan (`409`). Jika `book_id` diganti, stok buku lama dikembalikan +1 dan stok buku baru dikurangi -1.
- **Response `200`**: Rental view terbaru.

### `PATCH /api/rentals/{rental_id}/return`
- **Access**: Admin, atau Member pemilik transaksi tersebut (`403` jika milik member lain).
- **Body**: `{}` atau `{"return_date": "YYYY-MM-DD"}` (default hari ini).
- **Behavior**:
  - Menolak pengembalian ganda (`409`).
  - Mencatat `return_date`, mengubah `status` menjadi `"returned"`, dan menambah `available_copies` sebanyak `1` (dengan guard `available_copies < total_copies`).
- **Response `200`**: Rental view terbaru.

### `DELETE /api/rentals/{rental_id}`
- **Access**: Admin only
- **Behavior**: Menghapus record transaksi. Jika buku pada transaksi tersebut belum dikembalikan, `available_copies` otomatis dikembalikan +1.
- **Response `200`**: Rental view yang dihapus.
