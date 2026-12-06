// BOOKRENT Front-End Runtime Configuration
// Ubah API_BASE_URL ketika frontend dan backend di-host pada VM atau domain berbeda (Tugas-12).
// Contoh: "http://13.212.xx.xx:5000/api" atau "https://api.bookrent.example.com/api"
// Default "/api" digunakan ketika frontend disajikan bersama Flask pada origin yang sama.
window.BOOKRENT_CONFIG = window.BOOKRENT_CONFIG || {
  API_BASE_URL: "/api",
};
