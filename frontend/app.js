// BOOKRENT Front-End Application
// API Base URL dibaca dari frontend/config.js (window.BOOKRENT_CONFIG.API_BASE_URL)
// agar dapat dikonfigurasi untuk deployment terpisah tanpa mengubah logika aplikasi.
const rawApiBase = window.BOOKRENT_CONFIG && typeof window.BOOKRENT_CONFIG.API_BASE_URL === "string"
  ? window.BOOKRENT_CONFIG.API_BASE_URL
  : "/api";
const API_BASE_URL = rawApiBase.replace(/\/+$/, "");

const TOKEN_STORAGE_KEY = "bookrent_token";
const USER_STORAGE_KEY = "bookrent_user";

let authToken = localStorage.getItem(TOKEN_STORAGE_KEY) || "";
let currentUser = null;
let booksCache = [];
let adminBooksCache = [];
let usersCache = [];
let rentalsCache = [];
let memberChartPeriod = "weekly";
let adminChartPeriod = "weekly";
let currentRoutePath = "/catalog";

try {
  currentUser = JSON.parse(localStorage.getItem(USER_STORAGE_KEY) || "null");
} catch (_error) {
  localStorage.removeItem(USER_STORAGE_KEY);
  currentUser = null;
}

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[char]);
}

function showToast(message, type = "info") {
  const toast = document.getElementById("toast");
  if (!toast) return;
  toast.textContent = message;
  toast.className = `toast${type === "error" ? " toast-error" : type === "success" ? " toast-success" : ""}`;
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => toast.classList.add("hidden"), 3800);
}

function setInlineAlert(elementId, message = "", type = "danger") {
  const el = document.getElementById(elementId);
  if (!el) return;
  if (!message) {
    el.textContent = "";
    el.className = "alert hidden";
    return;
  }
  el.textContent = message;
  el.className = `alert alert-${type}`;
}

function setButtonLoading(buttonId, isLoading, loadingText = "Processing...") {
  const btn = document.getElementById(buttonId);
  if (!btn) return;
  if (isLoading) {
    if (!btn.dataset.originalText) btn.dataset.originalText = btn.textContent;
    btn.disabled = true;
    btn.textContent = loadingText;
  } else {
    btn.disabled = false;
    if (btn.dataset.originalText) btn.textContent = btn.dataset.originalText;
  }
}

function setAuthSession(user, token) {
  currentUser = user || null;
  if (token !== undefined) {
    authToken = token || "";
  }
  if (currentUser && authToken) {
    localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(currentUser));
    localStorage.setItem(TOKEN_STORAGE_KEY, authToken);
  } else {
    currentUser = null;
    authToken = "";
    localStorage.removeItem(USER_STORAGE_KEY);
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
  updateAuthUI();
}

async function apiRequest(endpoint, method = "GET", body = null, options = {}) {
  if (!API_BASE_URL) {
    throw new Error(
      "Backend REST API belum memiliki alamat publik yang dikonfigurasi pada frontend/config.js. Halaman statis seperti Our Team (/team) tetap dapat diakses."
    );
  }

  const headers = { Accept: "application/json" };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  if (body !== null) {
    headers["Content-Type"] = "application/json";
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method,
      headers,
      body: body !== null ? JSON.stringify(body) : undefined,
    });
  } catch (_error) {
    throw new Error("Tidak dapat terhubung ke server API. Periksa koneksi dan konfigurasi backend.");
  }

  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new Error(
      "Server tidak mengembalikan respons JSON API. Pastikan backend Flask aktif dan API_BASE_URL pada frontend/config.js sudah sesuai."
    );
  }

  const result = await response.json().catch(() => ({}));

  if (response.status === 401 && !options.skipAuthReset && authToken) {
    setAuthSession(null, "");
    showToast("Sesi Anda telah berakhir. Silakan login kembali.", "error");
    navigateTo("/login", { replace: true });
    throw new Error(result.message || "Sesi tidak valid.");
  }

  if (!response.ok || result.success === false) {
    throw new Error(result.message || `HTTP Error ${response.status}`);
  }
  return result;
}

// ==================== NAVIGATION & SIDEBAR ====================
function getSidebarItems(role) {
  if (role === "admin") {
    return [
      { route: "/admin/dashboard", label: "Dashboard", icon: "grid" },
      { route: "/admin/users", label: "User Management", icon: "users" },
      { route: "/admin/books", label: "Book Management", icon: "book" },
      { route: "/admin/rentals", label: "Rental Management", icon: "repeat" },
    ];
  }
  return [
    { route: "/dashboard", label: "Dashboard", icon: "grid" },
    { route: "/catalog", label: "Book Catalog", icon: "book" },
    { route: "/my-rentals", label: "My Rentals", icon: "repeat" },
  ];
}

function getIconSvg(name) {
  const icons = {
    grid: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>',
    book: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>',
    users: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    repeat: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="17 1 21 5 17 9"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><polyline points="7 23 3 19 7 15"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/></svg>',
  };
  return icons[name] || "";
}

function updateAuthUI() {
  const badge = document.getElementById("currentUserBadge");
  const loginBtn = document.getElementById("loginNavBtn");
  const registerBtn = document.getElementById("registerNavBtn");
  const logoutBtn = document.getElementById("logoutNavBtn");
  const guestNav = document.getElementById("guestNavLinks");
  const sidebar = document.getElementById("appSidebar");
  const sidebarToggle = document.getElementById("sidebarToggleBtn");
  const sidebarRoleLabel = document.getElementById("sidebarRoleLabel");
  const sidebarNav = document.getElementById("sidebarNav");
  const brandLink = document.querySelector(".brand");

  if (currentUser && authToken) {
    badge.textContent = `${currentUser.full_name} (${currentUser.role})`;
    badge.classList.remove("hidden");
    loginBtn.classList.add("hidden");
    registerBtn.classList.add("hidden");
    logoutBtn.classList.remove("hidden");
    guestNav.classList.add("hidden");
    sidebar.classList.remove("hidden");
    sidebarToggle.classList.remove("hidden");

    const homeRoute = currentUser.role === "admin" ? "/admin/dashboard" : "/dashboard";
    if (brandLink) {
      brandLink.setAttribute("href", homeRoute);
      brandLink.onclick = (e) => {
        e.preventDefault();
        navigateTo(homeRoute);
      };
    }

    sidebarRoleLabel.textContent = currentUser.role === "admin" ? "ADMIN MENU" : "MEMBER MENU";
    const items = getSidebarItems(currentUser.role);
    sidebarNav.innerHTML = items.map((item) => `
      <button type="button" class="sidebar-link" data-route="${item.route}" onclick="navigateTo('${item.route}')">
        ${getIconSvg(item.icon)}
        <span>${escapeHTML(item.label)}</span>
      </button>
    `).join("");
  } else {
    badge.classList.add("hidden");
    loginBtn.classList.remove("hidden");
    registerBtn.classList.remove("hidden");
    logoutBtn.classList.add("hidden");
    guestNav.classList.remove("hidden");
    sidebar.classList.add("hidden");
    sidebarToggle.classList.add("hidden");
    closeMobileSidebar();

    if (brandLink) {
      brandLink.setAttribute("href", "/catalog");
      brandLink.onclick = (e) => {
        e.preventDefault();
        navigateTo("/catalog");
      };
    }
  }
  highlightActiveNav();
}

function highlightActiveNav() {
  const activeRoute = currentRoutePath.startsWith("/books/") ? "/catalog" : currentRoutePath;
  document.querySelectorAll(".sidebar-link[data-route], .nav-btn[data-route]").forEach((el) => {
    el.classList.toggle("active", el.dataset.route === activeRoute);
  });
}

function toggleMobileSidebar() {
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  const isOpen = sidebar.classList.toggle("open");
  backdrop.classList.toggle("hidden", !isOpen);
}

function closeMobileSidebar() {
  document.getElementById("appSidebar")?.classList.remove("open");
  document.getElementById("sidebarBackdrop")?.classList.add("hidden");
}

function normalizePath(path) {
  if (!path) return "/";
  const clean = path.split("?")[0].replace(/\/+$/, "") || "/";
  if (clean === "/admin") return "/admin/dashboard";
  return clean;
}

function defaultRouteForSession() {
  if (!currentUser || !authToken) return "/catalog";
  return currentUser.role === "admin" ? "/admin/dashboard" : "/dashboard";
}

function navigateTo(path, options = {}) {
  let target = normalizePath(path);
  if (target === "/") {
    target = defaultRouteForSession();
  }

  // Auth & Role Route Guards
  const isAuthenticated = Boolean(currentUser && authToken);
  if ((target === "/login" || target === "/register") && isAuthenticated) {
    target = defaultRouteForSession();
  }
  if ((target === "/dashboard" || target === "/my-rentals") && !isAuthenticated) {
    showToast("Silakan login terlebih dahulu.", "error");
    target = "/login";
  }
  if (target === "/dashboard" && isAuthenticated && currentUser.role === "admin") {
    target = "/admin/dashboard";
  }
  if (target === "/my-rentals" && isAuthenticated && currentUser.role === "admin") {
    target = "/admin/rentals";
  }
  if (target.startsWith("/admin/")) {
    if (!isAuthenticated) {
      showToast("Silakan login sebagai Admin untuk mengakses halaman ini.", "error");
      target = "/login";
    } else if (currentUser.role !== "admin") {
      showToast("Akses ditolak. Halaman ini khusus administrator.", "error");
      target = "/dashboard";
    }
  }

  currentRoutePath = target;
  if (!options.skipHistory) {
    if (options.replace) {
      window.history.replaceState({ path: target }, "", target);
    } else if (window.location.pathname !== target) {
      window.history.pushState({ path: target }, "", target);
    }
  }

  closeMobileSidebar();
  document.querySelectorAll(".view").forEach((view) => view.classList.add("hidden"));
  highlightActiveNav();
  document.title = target === "/team" ? "Our Team – BOOKRENT" : "BOOKRENT — Online Book Rental System";

  if (target === "/team") {
    document.getElementById("view-team").classList.remove("hidden");
    renderTeamPage();
    return;
  }

  if (target === "/login") {
    setInlineAlert("loginErrorBox", "");
    document.getElementById("view-login").classList.remove("hidden");
    return;
  }
  if (target === "/register") {
    setInlineAlert("registerErrorBox", "");
    document.getElementById("view-register").classList.remove("hidden");
    return;
  }
  if (target === "/dashboard") {
    document.getElementById("view-dashboard").classList.remove("hidden");
    loadMemberDashboard();
    return;
  }
  if (target === "/catalog") {
    document.getElementById("view-catalog").classList.remove("hidden");
    loadBooks();
    return;
  }
  if (target.startsWith("/books/")) {
    const bookId = decodeURIComponent(target.slice("/books/".length));
    document.getElementById("view-details").classList.remove("hidden");
    loadBookDetails(bookId);
    return;
  }
  if (target === "/my-rentals") {
    document.getElementById("view-rentals").classList.remove("hidden");
    loadMyRentals();
    return;
  }
  if (target === "/admin/dashboard") {
    document.getElementById("view-admin-dashboard").classList.remove("hidden");
    loadAdminData("dashboard");
    return;
  }
  if (target === "/admin/users") {
    document.getElementById("view-admin-users").classList.remove("hidden");
    loadAdminData("users");
    return;
  }
  if (target === "/admin/books") {
    document.getElementById("view-admin-books").classList.remove("hidden");
    loadAdminData("books");
    return;
  }
  if (target === "/admin/rentals") {
    document.getElementById("view-admin-rentals").classList.remove("hidden");
    loadAdminData("rentals");
    return;
  }

  // Fallback for unknown paths
  navigateTo(defaultRouteForSession(), { replace: true });
}

window.addEventListener("popstate", () => {
  navigateTo(window.location.pathname, { skipHistory: true });
});

// ==================== AUTHENTICATION ====================
function togglePasswordVisibility(inputId, buttonEl) {
  const input = document.getElementById(inputId);
  if (!input) return;
  const show = input.type === "password";
  input.type = show ? "text" : "password";
  buttonEl.textContent = show ? "Hide" : "Show";
}

async function handleLogin(event) {
  event.preventDefault();
  setInlineAlert("loginErrorBox", "");
  const email = document.getElementById("loginEmail").value.trim();
  const password = document.getElementById("loginPassword").value;

  if (!email || !email.includes("@")) {
    setInlineAlert("loginErrorBox", "Masukkan alamat email yang valid.");
    return;
  }
  if (!password) {
    setInlineAlert("loginErrorBox", "Password wajib diisi.");
    return;
  }

  setButtonLoading("loginSubmitBtn", true, "Signing in...");
  try {
    const result = await apiRequest("/auth/login", "POST", { email, password }, { skipAuthReset: true });
    setAuthSession(result.data, result.token);
    document.getElementById("loginForm").reset();
    showToast(`Selamat datang, ${result.data.full_name}.`, "success");
    navigateTo(result.data.role === "admin" ? "/admin/dashboard" : "/dashboard");
  } catch (error) {
    setInlineAlert("loginErrorBox", error.message);
    showToast(`Login gagal: ${error.message}`, "error");
  } finally {
    setButtonLoading("loginSubmitBtn", false);
  }
}

async function handleRegister(event) {
  event.preventDefault();
  setInlineAlert("registerErrorBox", "");

  const fullName = document.getElementById("regFullName").value.trim();
  const email = document.getElementById("regEmail").value.trim();
  const phone = document.getElementById("regPhone").value.trim();
  const address = document.getElementById("regAddress").value.trim();
  const password = document.getElementById("regPassword").value;
  const confirmPassword = document.getElementById("regConfirmPassword").value;

  if (!fullName) {
    setInlineAlert("registerErrorBox", "Full Name wajib diisi.");
    return;
  }
  if (!email || !email.includes("@") || email.startsWith("@") || email.endsWith("@")) {
    setInlineAlert("registerErrorBox", "Masukkan email yang valid.");
    return;
  }
  if (!phone) {
    setInlineAlert("registerErrorBox", "Phone Number wajib diisi.");
    return;
  }
  if (!address) {
    setInlineAlert("registerErrorBox", "Address wajib diisi.");
    return;
  }
  if (password.length < 8) {
    setInlineAlert("registerErrorBox", "Password minimal harus terdiri dari 8 karakter.");
    return;
  }
  if (password !== confirmPassword) {
    setInlineAlert("registerErrorBox", "Password dan Confirm Password harus sama.");
    return;
  }

  setButtonLoading("registerSubmitBtn", true, "Creating account...");
  try {
    const result = await apiRequest("/auth/register", "POST", {
      full_name: fullName,
      email,
      phone_number: phone,
      address,
      password,
      confirm_password: confirmPassword,
    }, { skipAuthReset: true });
    setAuthSession(result.data, result.token);
    document.getElementById("registerForm").reset();
    showToast(result.message || "Registrasi berhasil.", "success");
    navigateTo("/dashboard");
  } catch (error) {
    setInlineAlert("registerErrorBox", error.message);
    showToast(`Register gagal: ${error.message}`, "error");
  } finally {
    setButtonLoading("registerSubmitBtn", false);
  }
}

async function logoutUser() {
  try {
    if (authToken) {
      await apiRequest("/auth/logout", "POST", {}, { skipAuthReset: true });
    }
  } catch (_error) {
    // Tetap bersihkan sesi lokal walau server tidak terjangkau.
  }
  setAuthSession(null, "");
  booksCache = [];
  adminBooksCache = [];
  usersCache = [];
  rentalsCache = [];
  showToast("Anda berhasil logout.");
  navigateTo("/login");
}

async function restoreSessionOnStartup() {
  if (!authToken) {
    setAuthSession(null, "");
    return;
  }
  try {
    const result = await apiRequest("/auth/me", "GET", null, { skipAuthReset: true });
    setAuthSession(result.data, authToken);
  } catch (_error) {
    setAuthSession(null, "");
  }
}

// ==================== CHARTS (SVG) ====================
function buildRentalBuckets(rentals, period) {
  const now = new Date();
  const buckets = [];

  if (period === "monthly") {
    for (let i = 5; i >= 0; i -= 1) {
      const d = new Date(now.getFullYear(), now.getMonth() - i, 1);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
      const label = d.toLocaleDateString("en-US", { month: "short" });
      buckets.push({ key, label, count: 0 });
    }
    rentals.forEach((r) => {
      const key = String(r.rental_date || "").slice(0, 7);
      const found = buckets.find((b) => b.key === key);
      if (found) found.count += 1;
    });
  } else {
    for (let i = 6; i >= 0; i -= 1) {
      const d = new Date(now);
      d.setDate(now.getDate() - i);
      const key = d.toISOString().slice(0, 10);
      const label = d.toLocaleDateString("en-US", { weekday: "short" });
      buckets.push({ key, label, count: 0 });
    }
    rentals.forEach((r) => {
      const key = String(r.rental_date || "").slice(0, 10);
      const found = buckets.find((b) => b.key === key);
      if (found) found.count += 1;
    });
  }
  return buckets;
}

function renderAnalyticsBarChart(containerId, rentals, period) {
  const container = document.getElementById(containerId);
  if (!container) return;

  const buckets = buildRentalBuckets(rentals, period);
  const maxVal = Math.max(4, ...buckets.map((b) => b.count));
  const width = 460;
  const height = 210;
  const padLeft = 34;
  const padRight = 14;
  const padTop = 20;
  const padBottom = 32;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;
  const step = chartW / buckets.length;
  const barW = Math.min(34, step * 0.56);

  const gridLines = [0, 0.25, 0.5, 0.75, 1].map((ratio) => {
    const y = padTop + chartH * (1 - ratio);
    const val = Math.round(maxVal * ratio);
    return `
      <line x1="${padLeft}" y1="${y}" x2="${width - padRight}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="3 3" />
      <text x="${padLeft - 8}" y="${y + 4}" text-anchor="end" font-size="10" fill="#64748b">${val}</text>
    `;
  }).join("");

  const bars = buckets.map((bucket, idx) => {
    const barH = (bucket.count / maxVal) * chartH;
    const x = padLeft + idx * step + (step - barW) / 2;
    const y = padTop + chartH - barH;
    return `
      <g>
        <rect x="${x}" y="${y}" width="${barW}" height="${Math.max(barH, 2)}" rx="5" fill="#2b72b8">
          <title>${escapeHTML(bucket.label)}: ${bucket.count} rentals</title>
        </rect>
        <text x="${x + barW / 2}" y="${y - 5}" text-anchor="middle" font-size="10" font-weight="600" fill="#16335b">${bucket.count}</text>
        <text x="${x + barW / 2}" y="${height - 10}" text-anchor="middle" font-size="10.5" fill="#475569">${escapeHTML(bucket.label)}</text>
      </g>
    `;
  }).join("");

  container.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" width="100%" height="210" role="img" aria-label="Rental Analytics Chart">
      ${gridLines}
      <line x1="${padLeft}" y1="${padTop + chartH}" x2="${width - padRight}" y2="${padTop + chartH}" stroke="#cbd5e1" />
      ${bars}
    </svg>
  `;
}

function renderTrafficSourceChart(containerId) {
  const container = document.getElementById(containerId);
  if (!container) return;

  const sources = [
    { label: "Direct", value: 48, color: "#16335b" },
    { label: "Search", value: 35, color: "#2b72b8" },
    { label: "Referral", value: 17, color: "#d97706" },
  ];

  const radius = 56;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;
  const segments = sources.map((item) => {
    const dash = (item.value / 100) * circumference;
    const seg = `
      <circle cx="80" cy="80" r="${radius}" fill="transparent"
        stroke="${item.color}" stroke-width="22"
        stroke-dasharray="${dash} ${circumference - dash}"
        stroke-dashoffset="-${offset}" transform="rotate(-90 80 80)" />
    `;
    offset += dash;
    return seg;
  }).join("");

  container.innerHTML = `
    <div class="traffic-layout">
      <svg width="160" height="160" viewBox="0 0 160 160" role="img" aria-label="Traffic Source Demo Chart">
        <circle cx="80" cy="80" r="${radius}" fill="transparent" stroke="#f1f5f9" stroke-width="22" />
        ${segments}
        <text x="80" y="76" text-anchor="middle" font-size="18" font-weight="700" fill="#16335b">100%</text>
        <text x="80" y="94" text-anchor="middle" font-size="10" fill="#64748b">Demo Traffic</text>
      </svg>
      <div class="traffic-legend">
        ${sources.map((item) => `
          <div class="traffic-legend-item">
            <span class="traffic-legend-left">
              <span class="traffic-swatch" style="background:${item.color};"></span>
              <span>${escapeHTML(item.label)}</span>
            </span>
            <strong>${item.value}%</strong>
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

function setMemberChartPeriod(period, buttonEl) {
  memberChartPeriod = period;
  buttonEl.parentElement.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
  buttonEl.classList.add("active");
  renderAnalyticsBarChart("memberAnalyticsChart", rentalsCache, memberChartPeriod);
}

function setAdminChartPeriod(period, buttonEl) {
  adminChartPeriod = period;
  buttonEl.parentElement.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
  buttonEl.classList.add("active");
  renderAnalyticsBarChart("adminAnalyticsChart", rentalsCache, adminChartPeriod);
}

// ==================== MEMBER DASHBOARD ====================
async function loadMemberDashboard() {
  if (!currentUser) return;
  const stateBanner = document.getElementById("memberDashboardState");
  stateBanner.textContent = "Memuat data dashboard...";
  stateBanner.classList.remove("hidden");
  document.getElementById("memberWelcomeText").textContent =
    `Selamat datang, ${currentUser.full_name}. Pantau koleksi buku dan transaksi penyewaan Anda.`;

  try {
    const [booksRes, rentalsRes] = await Promise.all([
      apiRequest("/books"),
      apiRequest(`/rentals?user_id=${encodeURIComponent(currentUser.user_id)}`),
    ]);
    booksCache = Array.isArray(booksRes.data) ? booksRes.data : [];
    rentalsCache = Array.isArray(rentalsRes.data) ? rentalsRes.data : [];

    const totalBooks = booksCache.length;
    const availableCopies = booksCache.reduce((sum, b) => sum + (Number(b.available_copies) || 0), 0);
    const availableTitles = booksCache.filter((b) => Number(b.available_copies) > 0).length;
    const activeRentals = rentalsCache.filter((r) => r.status !== "returned").length;
    const overdueRentals = rentalsCache.filter((r) => r.status === "overdue").length;

    document.getElementById("memKpiTotalBooks").textContent = totalBooks;
    document.getElementById("memKpiAvailableBooks").textContent = availableCopies;
    document.getElementById("memKpiAvailableSub").textContent = `${availableTitles} judul tersedia`;
    document.getElementById("memKpiActiveRentals").textContent = activeRentals;
    document.getElementById("memKpiOverdueRentals").textContent = overdueRentals;

    renderAnalyticsBarChart("memberAnalyticsChart", rentalsCache, memberChartPeriod);
    renderTrafficSourceChart("memberTrafficChart");

    const recent = rentalsCache.slice().reverse().slice(0, 6);
    document.getElementById("memberRecentRentalsBody").innerHTML = recent.map((r) => `
      <tr>
        <td><strong>${escapeHTML(r.rental_id)}</strong></td>
        <td><a class="table-link" href="/books/${encodeURIComponent(r.book_id)}" onclick="navigateTo('/books/${encodeURIComponent(r.book_id)}'); return false;">${escapeHTML(r.book_title || r.book_id)}</a></td>
        <td>${escapeHTML(r.rental_date)}</td>
        <td>${escapeHTML(r.due_date)}</td>
        <td><span class="badge badge-${escapeHTML(r.status)}">${escapeHTML(r.status)}</span></td>
      </tr>
    `).join("") || `<tr><td colspan="5">Belum ada transaksi penyewaan pada akun Anda.</td></tr>`;

    stateBanner.classList.add("hidden");
  } catch (error) {
    stateBanner.textContent = `Gagal memuat dashboard: ${error.message}`;
    showToast(`Gagal memuat dashboard: ${error.message}`, "error");
  }
}

// ==================== BOOK CATALOG & DETAILS ====================
function populateCategorySelect(selectId, books) {
  const select = document.getElementById(selectId);
  if (!select) return;
  const currentValue = select.value;
  const categories = Array.from(new Set(books.map((b) => b.category).filter(Boolean))).sort();
  select.innerHTML = `<option value="">Semua Kategori</option>` +
    categories.map((cat) => `<option value="${escapeHTML(cat)}">${escapeHTML(cat)}</option>`).join("");
  if (categories.includes(currentValue)) {
    select.value = currentValue;
  }
}

function getBookInitials(title) {
  return String(title || "BK")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("");
}

async function loadBooks() {
  const grid = document.getElementById("bookGrid");
  grid.innerHTML = `<p class="subtitle">Memuat katalog buku dari server...</p>`;
  try {
    const result = await apiRequest("/books");
    booksCache = Array.isArray(result.data) ? result.data : [];
    populateCategorySelect("categoryFilter", booksCache);
    filterBooks();
  } catch (error) {
    grid.innerHTML = `
      <div class="api-notice-card">
        <strong>Informasi Koneksi API:</strong> ${escapeHTML(error.message)}
        <div style="margin-top: 10px;">
          <button type="button" class="btn btn-outline btn-xs" onclick="navigateTo('/team')">Buka Halaman Our Team</button>
        </div>
      </div>
    `;
    const summaryEl = document.getElementById("catalogSummary");
    if (summaryEl) summaryEl.textContent = "Menunggu koneksi backend REST API.";
    showToast(`Gagal memuat katalog: ${error.message}`, "error");
  }
}

function filterBooks() {
  const keyword = (document.getElementById("searchInput")?.value || "").trim().toLowerCase();
  const category = (document.getElementById("categoryFilter")?.value || "").toLowerCase();
  const availability = (document.getElementById("availabilityFilter")?.value || "").toLowerCase();

  const filtered = booksCache.filter((book) => {
    const title = String(book.title || "").toLowerCase();
    const author = String(book.author || "").toLowerCase();
    const bookCategory = String(book.category || "").toLowerCase();
    const isbn = String(book.isbn || "").toLowerCase();
    const available = Number(book.available_copies) || 0;

    const matchesSearch = !keyword || title.includes(keyword) || author.includes(keyword) || bookCategory.includes(keyword) || isbn.includes(keyword);
    const matchesCategory = !category || bookCategory === category;
    const matchesAvailability = !availability
      || (availability === "available" && available > 0)
      || (availability === "unavailable" && available <= 0);

    return matchesSearch && matchesCategory && matchesAvailability && book.is_active !== false;
  });

  const summaryEl = document.getElementById("catalogSummary");
  if (summaryEl) {
    summaryEl.textContent = `Menampilkan ${filtered.length} dari ${booksCache.length} buku aktif.`;
  }
  renderBookGrid(filtered);
}

function resetCatalogFilters() {
  document.getElementById("searchInput").value = "";
  document.getElementById("categoryFilter").value = "";
  document.getElementById("availabilityFilter").value = "";
  filterBooks();
}

function renderBookGrid(books) {
  const grid = document.getElementById("bookGrid");
  if (!books.length) {
    grid.innerHTML = `<div class="panel-card"><p class="subtitle">Tidak ada buku yang sesuai dengan filter pencarian.</p></div>`;
    return;
  }

  grid.innerHTML = books.map((book) => {
    const available = Number(book.available_copies) || 0;
    const isAvailable = available > 0;
    return `
      <article class="book-card">
        <div class="book-card-top">
          <div class="book-cover-box" aria-hidden="true">
            <span class="book-cover-code">${escapeHTML(getBookInitials(book.title))}</span>
            <span class="book-cover-tag">${escapeHTML(book.book_id)}</span>
          </div>
          <div class="book-info">
            <h4>${escapeHTML(book.title)}</h4>
            <p class="book-meta">by ${escapeHTML(book.author)}</p>
            <span class="category-chip">${escapeHTML(book.category)}</span>
          </div>
        </div>
        <div class="book-card-bottom">
          <div class="stock-info">
            <span class="stock-text">${available} / ${Number(book.total_copies) || 0} copies</span>
            <span class="badge ${isAvailable ? "badge-available" : "badge-out"}">
              ${isAvailable ? "Available" : "Out of Stock"}
            </span>
          </div>
          <button type="button" class="btn btn-primary btn-sm" onclick="navigateTo('/books/${encodeURIComponent(book.book_id)}')">View Details</button>
        </div>
      </article>
    `;
  }).join("");
}

async function loadBookDetails(bookId) {
  const container = document.getElementById("bookDetailContainer");
  setInlineAlert("bookDetailAlert", "");
  container.innerHTML = `<p class="subtitle">Memuat detail buku...</p>`;

  try {
    const result = await apiRequest(`/books/${encodeURIComponent(bookId)}`);
    const book = result.data;
    const available = Number(book.available_copies) || 0;
    const total = Number(book.total_copies) || 0;
    const isAvailable = available > 0 && book.is_active !== false;

    container.innerHTML = `
      <div class="detail-cover">
        <span class="detail-cover-code">${escapeHTML(getBookInitials(book.title))}</span>
        <span class="detail-cover-cat">${escapeHTML(book.category)}</span>
      </div>
      <div class="detail-info">
        <h2>${escapeHTML(book.title)}</h2>
        <p class="book-meta">Ditulis oleh <strong>${escapeHTML(book.author)}</strong></p>

        <div class="detail-specs">
          <div class="spec-box"><span class="spec-label">Book ID</span><span class="spec-value">${escapeHTML(book.book_id)}</span></div>
          <div class="spec-box"><span class="spec-label">Category</span><span class="spec-value">${escapeHTML(book.category)}</span></div>
          <div class="spec-box"><span class="spec-label">ISBN</span><span class="spec-value">${escapeHTML(book.isbn || "-")}</span></div>
          <div class="spec-box"><span class="spec-label">Publication Year</span><span class="spec-value">${escapeHTML(book.publication_year ?? "-")}</span></div>
          <div class="spec-box"><span class="spec-label">Total Copies</span><span class="spec-value">${total}</span></div>
          <div class="spec-box"><span class="spec-label">Available Copies</span><span class="spec-value">${available}</span></div>
        </div>

        <div class="availability-banner ${isAvailable ? "is-available" : "is-out"}">
          Status: ${isAvailable ? "Available" : "Out of Stock"} — ${available} of ${total} copies available (Masa sewa default: 7 hari)
        </div>

        <div class="detail-actions">
          <button type="button" id="rentBookBtn" class="btn btn-primary" ${isAvailable ? "" : "disabled"}
            onclick="rentBook('${escapeHTML(book.book_id)}')">Rent This Book</button>
          <button type="button" class="btn btn-outline" onclick="navigateTo('/catalog')">Back to Catalog</button>
          ${currentUser ? `<button type="button" class="btn btn-outline" onclick="navigateTo('/my-rentals')">Go to My Rentals</button>` : ""}
        </div>
      </div>
    `;
  } catch (error) {
    container.innerHTML = `
      <div>
        <div class="alert alert-danger">${escapeHTML(error.message)}</div>
        <button type="button" class="btn btn-outline" onclick="navigateTo('/catalog')">Back to Catalog</button>
      </div>
    `;
  }
}

async function rentBook(bookId) {
  if (!currentUser || !authToken) {
    showToast("Silakan login terlebih dahulu untuk menyewa buku.", "error");
    navigateTo("/login");
    return;
  }

  setButtonLoading("rentBookBtn", true, "Processing rental...");
  try {
    const result = await apiRequest("/rentals", "POST", {
      user_id: currentUser.user_id,
      book_id: bookId,
    });
    showToast(result.message || "Buku berhasil disewa.", "success");
    await loadBookDetails(bookId);
    setInlineAlert(
      "bookDetailAlert",
      `Berhasil menyewa buku! ID Transaksi: ${result.data.rental_id} (Jatuh tempo: ${result.data.due_date}).`,
      "success"
    );
  } catch (error) {
    setInlineAlert("bookDetailAlert", `Penyewaan gagal: ${error.message}`, "danger");
    showToast(`Penyewaan gagal: ${error.message}`, "error");
  } finally {
    setButtonLoading("rentBookBtn", false);
  }
}

// ==================== MEMBER MY RENTALS ====================
async function loadMyRentals() {
  if (!currentUser) return;
  const tbody = document.getElementById("myRentalsBody");
  tbody.innerHTML = `<tr><td colspan="7">Memuat transaksi penyewaan...</td></tr>`;
  try {
    const result = await apiRequest(`/rentals?user_id=${encodeURIComponent(currentUser.user_id)}`);
    rentalsCache = Array.isArray(result.data) ? result.data : [];
    renderMyRentalsTable();
  } catch (error) {
    tbody.innerHTML = `<tr><td colspan="7">${escapeHTML(error.message)}</td></tr>`;
    showToast(`Gagal memuat riwayat sewa: ${error.message}`, "error");
  }
}

function renderMyRentalsTable() {
  const tbody = document.getElementById("myRentalsBody");
  const keyword = (document.getElementById("myRentalsSearch")?.value || "").trim().toLowerCase();
  const statusFilter = (document.getElementById("myRentalsStatusFilter")?.value || "").toLowerCase();

  const filtered = rentalsCache
    .slice()
    .reverse()
    .filter((r) => {
      const matchKey = !keyword
        || String(r.rental_id).toLowerCase().includes(keyword)
        || String(r.book_title || r.book_id).toLowerCase().includes(keyword);
      const matchStatus = !statusFilter || r.status === statusFilter;
      return matchKey && matchStatus;
    });

  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="7">Tidak ada transaksi penyewaan yang sesuai.</td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map((r) => `
    <tr>
      <td><strong>${escapeHTML(r.rental_id)}</strong></td>
      <td><a class="table-link" href="/books/${encodeURIComponent(r.book_id)}" onclick="navigateTo('/books/${encodeURIComponent(r.book_id)}'); return false;">${escapeHTML(r.book_title || r.book_id)}</a></td>
      <td>${escapeHTML(r.rental_date)}</td>
      <td>${escapeHTML(r.due_date)}</td>
      <td>${escapeHTML(r.return_date || "-")}</td>
      <td><span class="badge badge-${escapeHTML(r.status)}">${escapeHTML(r.status)}</span></td>
      <td>
        <div class="table-actions">
          <button type="button" class="btn btn-outline btn-xs" onclick="navigateTo('/books/${encodeURIComponent(r.book_id)}')">View Book</button>
          ${r.status !== "returned"
            ? `<button type="button" class="btn btn-primary btn-xs" onclick="returnBook('${escapeHTML(r.rental_id)}')">Return</button>`
            : ""}
        </div>
      </td>
    </tr>
  `).join("");
}

async function returnBook(rentalId) {
  try {
    const result = await apiRequest(`/rentals/${encodeURIComponent(rentalId)}/return`, "PATCH", {});
    showToast(result.message || "Pengembalian buku berhasil.", "success");
    if (currentRoutePath.startsWith("/admin/")) {
      await loadAdminData(currentRoutePath.replace("/admin/", ""));
    } else if (currentRoutePath === "/dashboard") {
      await loadMemberDashboard();
    } else {
      await loadMyRentals();
    }
  } catch (error) {
    showToast(`Pengembalian gagal: ${error.message}`, "error");
  }
}

// ==================== ADMIN DASHBOARD & MANAGEMENT ====================
async function loadAdminData(section = "dashboard") {
  if (!currentUser || currentUser.role !== "admin") return;

  try {
    const [booksRes, usersRes, rentalsRes] = await Promise.all([
      apiRequest("/books?active_only=false"),
      apiRequest("/users"),
      apiRequest("/rentals"),
    ]);

    adminBooksCache = Array.isArray(booksRes.data) ? booksRes.data : [];
    usersCache = Array.isArray(usersRes.data) ? usersRes.data : [];
    rentalsCache = Array.isArray(rentalsRes.data) ? rentalsRes.data : [];

    if (section === "dashboard") {
      renderAdminOverview();
    }
    if (section === "users") {
      renderAdminUsersTable();
    }
    if (section === "books") {
      populateCategorySelect("adminBookCategoryFilter", adminBooksCache);
      renderAdminBooksTable();
    }
    if (section === "rentals") {
      renderAdminRentalsTable();
    }
  } catch (error) {
    showToast(`Gagal memuat data admin: ${error.message}`, "error");
  }
}

function renderAdminOverview() {
  const activeUsers = usersCache.filter((u) => u.account_status === "active").length;
  const availableCopies = adminBooksCache.reduce((sum, b) => sum + (Number(b.available_copies) || 0), 0);
  const activeRentals = rentalsCache.filter((r) => r.status !== "returned").length;
  const overdueRentals = rentalsCache.filter((r) => r.status === "overdue").length;

  document.getElementById("admKpiTotalUsers").textContent = usersCache.length;
  document.getElementById("admKpiActiveUsersSub").textContent = `${activeUsers} akun aktif`;
  document.getElementById("admKpiTotalBooks").textContent = adminBooksCache.length;
  document.getElementById("admKpiCopiesSub").textContent = `${availableCopies} eksemplar tersedia`;
  document.getElementById("admKpiActiveRentals").textContent = activeRentals;
  document.getElementById("admKpiOverdueRentals").textContent = overdueRentals;

  renderAnalyticsBarChart("adminAnalyticsChart", rentalsCache, adminChartPeriod);
  renderTrafficSourceChart("adminTrafficChart");

  const recent = rentalsCache.slice().reverse().slice(0, 6);
  document.getElementById("adminRecentRentalsBody").innerHTML = recent.map((r) => `
    <tr>
      <td><strong>${escapeHTML(r.rental_id)}</strong></td>
      <td>${escapeHTML(r.user_name || r.user_id)}</td>
      <td>${escapeHTML(r.book_title || r.book_id)}</td>
      <td>${escapeHTML(r.due_date)}</td>
      <td><span class="badge badge-${escapeHTML(r.status)}">${escapeHTML(r.status)}</span></td>
    </tr>
  `).join("") || `<tr><td colspan="5">Belum ada transaksi penyewaan.</td></tr>`;
}

function openOverdueRentals() {
  navigateTo("/admin/rentals");
  const filter = document.getElementById("adminRentalStatusFilter");
  if (filter) {
    filter.value = "overdue";
    renderAdminRentalsTable();
  }
}

// --- ADMIN USERS CRUD ---
function renderAdminUsersTable() {
  const tbody = document.getElementById("adminUsersBody");
  const keyword = (document.getElementById("adminUserSearch")?.value || "").trim().toLowerCase();
  const roleFilter = document.getElementById("adminUserRoleFilter")?.value || "";
  const statusFilter = document.getElementById("adminUserStatusFilter")?.value || "";

  const filtered = usersCache.filter((u) => {
    const matchKey = !keyword
      || u.user_id.toLowerCase().includes(keyword)
      || u.full_name.toLowerCase().includes(keyword)
      || u.email.toLowerCase().includes(keyword)
      || String(u.phone_number || "").toLowerCase().includes(keyword);
    const matchRole = !roleFilter || u.role === roleFilter;
    const matchStatus = !statusFilter || u.account_status === statusFilter;
    return matchKey && matchRole && matchStatus;
  });

  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="7">Tidak ada pengguna yang sesuai dengan filter.</td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map((u) => `
    <tr>
      <td><strong>${escapeHTML(u.user_id)}</strong></td>
      <td>${escapeHTML(u.full_name)}</td>
      <td>${escapeHTML(u.email)}</td>
      <td>${escapeHTML(u.phone_number || "-")}</td>
      <td><span class="badge badge-${escapeHTML(u.role)}">${escapeHTML(u.role)}</span></td>
      <td><span class="badge badge-${escapeHTML(u.account_status)}">${escapeHTML(u.account_status)}</span></td>
      <td>
        <div class="table-actions">
          <button type="button" class="btn btn-outline btn-xs" onclick="viewUserDetails('${escapeHTML(u.user_id)}')">Details</button>
          <button type="button" class="btn btn-outline btn-xs" onclick="openUserModal('${escapeHTML(u.user_id)}')">Edit</button>
          ${u.user_id === currentUser.user_id
            ? `<span class="book-meta">(You)</span>`
            : `<button type="button" class="btn btn-danger btn-xs" onclick="deleteUser('${escapeHTML(u.user_id)}')">Delete / Deactivate</button>`}
        </div>
      </td>
    </tr>
  `).join("");
}

function viewUserDetails(userId) {
  const user = usersCache.find((u) => u.user_id === userId);
  if (!user) return;
  document.getElementById("detailModalTitle").textContent = `User Details (${user.user_id})`;
  document.getElementById("detailModalBody").innerHTML = `
    <div class="detail-kv-item"><span class="detail-kv-key">User ID</span><span class="detail-kv-val">${escapeHTML(user.user_id)}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Full Name</span><span class="detail-kv-val">${escapeHTML(user.full_name)}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Email</span><span class="detail-kv-val">${escapeHTML(user.email)}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Phone Number</span><span class="detail-kv-val">${escapeHTML(user.phone_number || "-")}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Address</span><span class="detail-kv-val">${escapeHTML(user.address || "-")}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Role</span><span class="detail-kv-val">${escapeHTML(user.role)}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Account Status</span><span class="detail-kv-val">${escapeHTML(user.account_status)}</span></div>
  `;
  document.getElementById("detailModal").classList.remove("hidden");
}

function openUserModal(userId = "") {
  const modal = document.getElementById("userModal");
  const form = document.getElementById("userForm");
  document.getElementById("editUserId").value = userId;

  if (userId) {
    const user = usersCache.find((u) => u.user_id === userId);
    if (!user) {
      showToast("Data pengguna tidak ditemukan.", "error");
      return;
    }
    document.getElementById("userModalTitle").textContent = `Edit User (${userId})`;
    document.getElementById("userFullName").value = user.full_name;
    document.getElementById("userEmail").value = user.email;
    document.getElementById("userPhone").value = user.phone_number || "";
    document.getElementById("userAddress").value = user.address || "";
    document.getElementById("userRole").value = user.role;
    document.getElementById("userStatus").value = user.account_status;
    document.getElementById("userPassword").value = "";
    document.getElementById("userPasswordLabel").textContent = "Password Baru (kosongkan jika tidak diubah)";
  } else {
    form.reset();
    document.getElementById("userModalTitle").textContent = "Add New User";
    document.getElementById("userRole").value = "member";
    document.getElementById("userStatus").value = "active";
    document.getElementById("userPasswordLabel").textContent = "Password (opsional, minimal 8 karakter)";
  }
  modal.classList.remove("hidden");
}

function closeUserModal() {
  document.getElementById("userModal").classList.add("hidden");
}

async function handleSaveUser(event) {
  event.preventDefault();
  const userId = document.getElementById("editUserId").value;
  const password = document.getElementById("userPassword").value;
  const payload = {
    full_name: document.getElementById("userFullName").value.trim(),
    email: document.getElementById("userEmail").value.trim(),
    phone_number: document.getElementById("userPhone").value.trim(),
    address: document.getElementById("userAddress").value.trim(),
    role: document.getElementById("userRole").value,
    account_status: document.getElementById("userStatus").value,
  };
  if (password) {
    if (password.length < 8) {
      showToast("Password minimal 8 karakter.", "error");
      return;
    }
    payload.password = password;
  }

  setButtonLoading("saveUserBtn", true, "Saving...");
  try {
    const result = userId
      ? await apiRequest(`/users/${encodeURIComponent(userId)}`, "PUT", payload)
      : await apiRequest("/users", "POST", payload);
    showToast(result.message || "Data pengguna berhasil disimpan.", "success");
    closeUserModal();
    await loadAdminData(currentRoutePath === "/admin/dashboard" ? "dashboard" : "users");
  } catch (error) {
    showToast(`Gagal menyimpan pengguna: ${error.message}`, "error");
  } finally {
    setButtonLoading("saveUserBtn", false);
  }
}

async function deleteUser(userId) {
  if (!window.confirm(`Hapus atau nonaktifkan pengguna ${userId}?`)) return;
  try {
    const result = await apiRequest(`/users/${encodeURIComponent(userId)}`, "DELETE");
    showToast(result.message || "Pengguna berhasil dihapus/dinonaktifkan.", "success");
    await loadAdminData("users");
  } catch (error) {
    showToast(`Gagal menghapus pengguna: ${error.message}`, "error");
  }
}

// --- ADMIN BOOKS CRUD ---
function renderAdminBooksTable() {
  const tbody = document.getElementById("adminBooksBody");
  const keyword = (document.getElementById("adminBookSearch")?.value || "").trim().toLowerCase();
  const category = (document.getElementById("adminBookCategoryFilter")?.value || "").toLowerCase();
  const statusFilter = document.getElementById("adminBookStatusFilter")?.value || "";

  const filtered = adminBooksCache.filter((b) => {
    const matchKey = !keyword
      || b.book_id.toLowerCase().includes(keyword)
      || b.title.toLowerCase().includes(keyword)
      || b.author.toLowerCase().includes(keyword)
      || b.category.toLowerCase().includes(keyword)
      || String(b.isbn || "").toLowerCase().includes(keyword);
    const matchCat = !category || b.category.toLowerCase() === category;
    let matchStatus = true;
    if (statusFilter === "active") matchStatus = b.is_active !== false;
    if (statusFilter === "inactive") matchStatus = b.is_active === false;
    if (statusFilter === "out_of_stock") matchStatus = Number(b.available_copies) <= 0;
    return matchKey && matchCat && matchStatus;
  });

  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="7">Tidak ada buku yang sesuai dengan filter.</td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map((b) => `
    <tr>
      <td>
        <strong>${escapeHTML(b.title)}</strong>
        <div class="book-meta">${escapeHTML(b.book_id)} · ISBN: ${escapeHTML(b.isbn || "-")}</div>
      </td>
      <td>${escapeHTML(b.author)}</td>
      <td>${escapeHTML(b.category)}</td>
      <td>${Number(b.available_copies)}</td>
      <td>${Number(b.total_copies)}</td>
      <td>
        <span class="badge ${b.is_active === false ? "badge-inactive" : "badge-active"}">
          ${b.is_active === false ? "Inactive" : "Active"}
        </span>
      </td>
      <td>
        <div class="table-actions">
          <button type="button" class="btn btn-outline btn-xs" onclick="openBookModal('${escapeHTML(b.book_id)}')">Edit</button>
          <button type="button" class="btn btn-danger btn-xs" onclick="deleteBook('${escapeHTML(b.book_id)}')">Delete / Deactivate</button>
        </div>
      </td>
    </tr>
  `).join("");
}

function openBookModal(bookId = "") {
  const modal = document.getElementById("bookModal");
  const form = document.getElementById("bookForm");
  document.getElementById("editBookId").value = bookId;

  if (bookId) {
    const book = adminBooksCache.find((b) => b.book_id === bookId);
    if (!book) {
      showToast("Data buku tidak ditemukan.", "error");
      return;
    }
    document.getElementById("bookModalTitle").textContent = `Edit Book (${bookId})`;
    document.getElementById("bookTitle").value = book.title;
    document.getElementById("bookAuthor").value = book.author;
    document.getElementById("bookCategory").value = book.category;
    document.getElementById("bookIsbn").value = book.isbn || "";
    document.getElementById("bookYear").value = book.publication_year ?? "";
    document.getElementById("bookCopies").value = book.total_copies;
    document.getElementById("bookIsActive").value = book.is_active === false ? "false" : "true";
  } else {
    form.reset();
    document.getElementById("bookModalTitle").textContent = "Add New Book";
    document.getElementById("bookCopies").value = 1;
    document.getElementById("bookIsActive").value = "true";
  }
  modal.classList.remove("hidden");
}

function closeBookModal() {
  document.getElementById("bookModal").classList.add("hidden");
}

async function handleSaveBook(event) {
  event.preventDefault();
  const bookId = document.getElementById("editBookId").value;
  const yearInput = document.getElementById("bookYear").value;
  const payload = {
    title: document.getElementById("bookTitle").value.trim(),
    author: document.getElementById("bookAuthor").value.trim(),
    category: document.getElementById("bookCategory").value.trim(),
    isbn: document.getElementById("bookIsbn").value.trim(),
    publication_year: yearInput ? Number(yearInput) : null,
    total_copies: Number(document.getElementById("bookCopies").value),
    is_active: document.getElementById("bookIsActive").value === "true",
  };

  setButtonLoading("saveBookBtn", true, "Saving...");
  try {
    const result = bookId
      ? await apiRequest(`/books/${encodeURIComponent(bookId)}`, "PUT", payload)
      : await apiRequest("/books", "POST", payload);
    showToast(result.message || "Data buku berhasil disimpan.", "success");
    closeBookModal();
    await loadAdminData(currentRoutePath === "/admin/dashboard" ? "dashboard" : "books");
  } catch (error) {
    showToast(`Gagal menyimpan buku: ${error.message}`, "error");
  } finally {
    setButtonLoading("saveBookBtn", false);
  }
}

async function deleteBook(bookId) {
  if (!window.confirm(`Hapus atau nonaktifkan buku ${bookId}?`)) return;
  try {
    const result = await apiRequest(`/books/${encodeURIComponent(bookId)}`, "DELETE");
    showToast(result.message || "Data buku berhasil dihapus/dinonaktifkan.", "success");
    await loadAdminData("books");
  } catch (error) {
    showToast(`Gagal menghapus buku: ${error.message}`, "error");
  }
}

// --- ADMIN RENTALS CRUD ---
function renderAdminRentalsTable() {
  const tbody = document.getElementById("adminRentalsBody");
  const keyword = (document.getElementById("adminRentalSearch")?.value || "").trim().toLowerCase();
  const statusFilter = (document.getElementById("adminRentalStatusFilter")?.value || "").toLowerCase();

  const filtered = rentalsCache
    .slice()
    .reverse()
    .filter((r) => {
      const matchKey = !keyword
        || String(r.rental_id).toLowerCase().includes(keyword)
        || String(r.user_name || r.user_id).toLowerCase().includes(keyword)
        || String(r.book_title || r.book_id).toLowerCase().includes(keyword);
      const matchStatus = !statusFilter || r.status === statusFilter;
      return matchKey && matchStatus;
    });

  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="8">Tidak ada transaksi yang sesuai dengan filter.</td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map((r) => `
    <tr>
      <td><strong>${escapeHTML(r.rental_id)}</strong></td>
      <td>${escapeHTML(r.user_name || r.user_id)}</td>
      <td>${escapeHTML(r.book_title || r.book_id)}</td>
      <td>${escapeHTML(r.rental_date)}</td>
      <td>${escapeHTML(r.due_date)}</td>
      <td>${escapeHTML(r.return_date || "-")}</td>
      <td><span class="badge badge-${escapeHTML(r.status)}">${escapeHTML(r.status)}</span></td>
      <td>
        <div class="table-actions">
          <button type="button" class="btn btn-outline btn-xs" onclick="viewRentalDetails('${escapeHTML(r.rental_id)}')">Details</button>
          ${r.status !== "returned"
            ? `<button type="button" class="btn btn-outline btn-xs" onclick="openEditRentalModal('${escapeHTML(r.rental_id)}')">Edit</button>
               <button type="button" class="btn btn-success btn-xs" onclick="returnBook('${escapeHTML(r.rental_id)}')">Return</button>`
            : ""}
          <button type="button" class="btn btn-danger btn-xs" onclick="deleteRental('${escapeHTML(r.rental_id)}')">Delete</button>
        </div>
      </td>
    </tr>
  `).join("");
}

function viewRentalDetails(rentalId) {
  const r = rentalsCache.find((item) => item.rental_id === rentalId);
  if (!r) return;
  document.getElementById("detailModalTitle").textContent = `Rental Details (${r.rental_id})`;
  document.getElementById("detailModalBody").innerHTML = `
    <div class="detail-kv-item"><span class="detail-kv-key">Rental ID</span><span class="detail-kv-val">${escapeHTML(r.rental_id)}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Member</span><span class="detail-kv-val">${escapeHTML(r.user_name || r.user_id)} (${escapeHTML(r.user_id)})</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Member Email</span><span class="detail-kv-val">${escapeHTML(r.user_email || "-")}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Book Title</span><span class="detail-kv-val">${escapeHTML(r.book_title || r.book_id)} (${escapeHTML(r.book_id)})</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Rental Date</span><span class="detail-kv-val">${escapeHTML(r.rental_date)}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Due Date</span><span class="detail-kv-val">${escapeHTML(r.due_date)}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Return Date</span><span class="detail-kv-val">${escapeHTML(r.return_date || "Belum dikembalikan")}</span></div>
    <div class="detail-kv-item"><span class="detail-kv-key">Status</span><span class="detail-kv-val"><span class="badge badge-${escapeHTML(r.status)}">${escapeHTML(r.status)}</span></span></div>
  `;
  document.getElementById("detailModal").classList.remove("hidden");
}

function closeDetailModal() {
  document.getElementById("detailModal").classList.add("hidden");
}

function populateRentalSelects(selectedUserId = "", selectedBookId = "") {
  const userSelect = document.getElementById("rentalUserId");
  const bookSelect = document.getElementById("rentalBookId");

  const activeUsers = usersCache.filter((u) => u.account_status === "active" || u.user_id === selectedUserId);
  userSelect.innerHTML = activeUsers.map((u) =>
    `<option value="${escapeHTML(u.user_id)}">${escapeHTML(u.user_id)} — ${escapeHTML(u.full_name)} (${escapeHTML(u.role)})</option>`
  ).join("");
  if (selectedUserId) userSelect.value = selectedUserId;

  const availableBooks = adminBooksCache.filter((b) => (b.is_active && b.available_copies > 0) || b.book_id === selectedBookId);
  bookSelect.innerHTML = availableBooks.map((b) =>
    `<option value="${escapeHTML(b.book_id)}">${escapeHTML(b.book_id)} — ${escapeHTML(b.title)} (Stok: ${Number(b.available_copies)})</option>`
  ).join("");
  if (selectedBookId) bookSelect.value = selectedBookId;
}

async function openCreateRentalModal() {
  if (!usersCache.length || !adminBooksCache.length) {
    await loadAdminData(currentRoutePath === "/admin/dashboard" ? "dashboard" : "rentals");
  }
  document.getElementById("editRentalId").value = "";
  document.getElementById("rentalModalTitle").textContent = "Create Rental";
  populateRentalSelects();
  const today = new Date();
  const due = new Date(today);
  due.setDate(today.getDate() + 7);
  document.getElementById("rentalDate").value = today.toISOString().slice(0, 10);
  document.getElementById("rentalDueDate").value = due.toISOString().slice(0, 10);
  document.getElementById("rentalModal").classList.remove("hidden");
}

function openEditRentalModal(rentalId) {
  const rental = rentalsCache.find((r) => r.rental_id === rentalId);
  if (!rental) return;
  document.getElementById("editRentalId").value = rentalId;
  document.getElementById("rentalModalTitle").textContent = `Edit Rental (${rentalId})`;
  populateRentalSelects(rental.user_id, rental.book_id);
  document.getElementById("rentalDate").value = rental.rental_date;
  document.getElementById("rentalDueDate").value = rental.due_date;
  document.getElementById("rentalModal").classList.remove("hidden");
}

function closeRentalModal() {
  document.getElementById("rentalModal").classList.add("hidden");
}

async function handleSaveRental(event) {
  event.preventDefault();
  const rentalId = document.getElementById("editRentalId").value;
  const payload = {
    user_id: document.getElementById("rentalUserId").value,
    book_id: document.getElementById("rentalBookId").value,
    rental_date: document.getElementById("rentalDate").value,
    due_date: document.getElementById("rentalDueDate").value,
  };

  setButtonLoading("saveRentalBtn", true, "Saving...");
  try {
    const result = rentalId
      ? await apiRequest(`/rentals/${encodeURIComponent(rentalId)}`, "PUT", payload)
      : await apiRequest("/rentals", "POST", payload);
    showToast(result.message || "Transaksi penyewaan berhasil disimpan.", "success");
    closeRentalModal();
    await loadAdminData(currentRoutePath === "/admin/dashboard" ? "dashboard" : "rentals");
  } catch (error) {
    showToast(`Gagal menyimpan transaksi: ${error.message}`, "error");
  } finally {
    setButtonLoading("saveRentalBtn", false);
  }
}

async function deleteRental(rentalId) {
  if (!window.confirm(`Hapus transaksi ${rentalId}? Jika masih aktif, stok buku akan dikembalikan.`)) return;
  try {
    const result = await apiRequest(`/rentals/${encodeURIComponent(rentalId)}`, "DELETE");
    showToast(result.message || "Transaksi berhasil dihapus.", "success");
    await loadAdminData("rentals");
  } catch (error) {
    showToast(`Gagal menghapus transaksi: ${error.message}`, "error");
  }
}

// ==================== OUR TEAM PAGE ====================
function renderTeamPage() {
  const data = window.BOOKRENT_TEAM_DATA || {};
  const summary = data.teamSummary || {};
  const members = Array.isArray(data.members) ? data.members : [];
  const contributions = Array.isArray(data.contributions) ? data.contributions : [];

  const titleEl = document.getElementById("teamHeroTitle");
  const subtitleEl = document.getElementById("teamHeroSubtitle");
  const descEl = document.getElementById("teamHeroDesc");
  if (titleEl) titleEl.textContent = summary.title || "Meet Our Team";
  if (subtitleEl) subtitleEl.textContent = summary.subtitle || "";
  if (descEl) descEl.textContent = summary.description || "";

  const grid = document.getElementById("teamGrid");
  if (grid) {
    const defaultAvatarSvg = `
      <div class="team-avatar-box" aria-hidden="true">
        <div class="team-avatar-circle">
          <svg width="46" height="46" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
            <circle cx="12" cy="7" r="4"/>
          </svg>
        </div>
      </div>
    `;
    grid.innerHTML = members.length
      ? members.map((member) => `
        <article class="team-card">
          ${member.photo
            ? `<div class="team-photo-wrap"><img class="team-photo" src="${escapeHTML(member.photo)}" alt="Foto ${escapeHTML(member.name)}" loading="lazy" /></div>`
            : defaultAvatarSvg}
          <div class="team-card-body">
            <span class="team-role-pill">${escapeHTML(member.role || "Developer")}</span>
            <h3 class="team-name">${escapeHTML(member.name)}</h3>
            <p class="team-meta"><strong>NIM:</strong> ${escapeHTML(member.nim)}</p>
            <p class="team-meta"><strong>Program Studi:</strong> ${escapeHTML(member.program)}</p>
            ${member.description ? `<p class="team-desc">${escapeHTML(member.description)}</p>` : ""}
          </div>
        </article>
      `).join("")
      : `<div class="panel-card"><p class="subtitle">Data anggota tim belum tersedia pada team-data.js.</p></div>`;
  }

  const contribGrid = document.getElementById("teamContributions");
  if (contribGrid) {
    contribGrid.innerHTML = contributions.map((item) => `
      <article class="contribution-card">
        <h3>${escapeHTML(item.area)}</h3>
        <p>${escapeHTML(item.summary)}</p>
      </article>
    `).join("");
  }
}

// ==================== INITIALIZE ====================
document.addEventListener("DOMContentLoaded", async () => {
  updateAuthUI();
  await restoreSessionOnStartup();
  const initialPath = window.location.pathname || "/";
  navigateTo(initialPath, { replace: true });
});
