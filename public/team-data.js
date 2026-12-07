// BOOKRENT Team Profile Data Configuration
// Anda dapat menambah atau mengurangi item di dalam array `members` sesuai jumlah anggota kelompok.

window.BOOKRENT_TEAM_DATA = {
  teamSummary: {
    title: "Meet Our Team",
    subtitle: "Tim Pengembang Sistem Penyewaan Buku Online - BOOKRENT",
    description:
      "BOOKRENT dikembangkan sebagai project mata kuliah Komputasi Awan dan Terdistribusi untuk mengintegrasikan antarmuka web modern dengan layanan REST API serta mempersiapkan deployment cloud pada lingkungan terpisah.",
  },
  members: [
    {
      name: "PUTRI RAHMAWATI",
      nim: "103112400138",
      program: "S1 TEKNIK INFORMATIKA [IF-12-02]",
      role: "Frontend & UI/UX Developer",
    },
    {
      name: "FAIZ NURROSYIDDIN",
      nim: "103112400139",
      program: "S1 TEKNIK INFORMATIKA [IF-12-02]",
      role: "Backend & REST API Engineer",
    },
    {
      name: "AMELIA CANDRADEWI",
      nim: "103112400140",
      program: "S1 TEKNIK INFORMATIKA [IF-12-02]",
      role: "Cloud Architecture & Deployment",
    },
    {
      name: "MUHAMMAD AZZAM SATRIA",
      nim: "103112400112",
      program: "S1 TEKNIK INFORMATIKA [IF-12-02]",
      role: "QA Testing & Documentation",
    },
  ],
  contributions: [
    {
      area: "Frontend & UI/UX Design",
      summary:
        "Implementasi halaman Login, Register, Member Dashboard, Admin Dashboard, Book Catalog, Book Details, My Rentals, CRUD Management, serta halaman profil Our Team yang responsif.",
    },
    {
      area: "Backend REST API & Business Logic",
      summary:
        "Pengembangan layanan REST API berbasis Python Flask dengan kontrol akses role (Member/Admin), validasi stok buku, deteksi overdue, dan penyimpanan terstruktur.",
    },
    {
      area: "Cloud Deployment & Integration",
      summary:
        "Pemisahan konfigurasi API untuk lingkungan lokal dan produksi, konfigurasi SPA routing pada Vercel, CORS allowlist, serta dokumentasi deployment.",
    },
    {
      area: "Testing & Documentation",
      summary:
        "Pengujian otomatis endpoint REST API, validasi aset frontend, penyusunan panduan API, serta checklist bukti deployment Tugas-12.",
    },
  ],
};
