/* main.js – shared utilities for Smart Waste Management System */

// ── Toast notifications ──────────────────────────────────────────────────────
const Toast = {
  container: null,
  _ensure() {
    if (!this.container) {
      this.container = document.getElementById("toast-container");
      if (!this.container) {
        this.container = document.createElement("div");
        this.container.id = "toast-container";
        document.body.appendChild(this.container);
      }
    }
  },
  show(msg, type = "info", duration = 3500) {
    this._ensure();
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = msg;
    this.container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateX(110%)";
      el.style.transition = "all 0.3s ease";
      setTimeout(() => el.remove(), 300);
    }, duration);
  },
  success(msg) { this.show("✓  " + msg, "success"); },
  error(msg)   { this.show("✗  " + msg, "error");   },
  info(msg)    { this.show("ℹ  " + msg, "info");    },
};

// ── API helper ───────────────────────────────────────────────────────────────
async function apiFetch(url, options = {}) {
  try {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    console.error(`API error [${url}]:`, err);
    throw err;
  }
}

// ── Fill-level colour ────────────────────────────────────────────────────────
function fillColor(pct) {
  if (pct >= 80) return "var(--danger)";
  if (pct >= 50) return "var(--warning)";
  return "var(--success)";
}

// ── Fill bar HTML ────────────────────────────────────────────────────────────
function fillBarHtml(pct) {
  const color = fillColor(pct);
  return `
    <div class="fill-bar-wrap">
      <div class="fill-bar-track">
        <div class="fill-bar-inner" style="width:${pct}%;background:${color}"></div>
      </div>
      <span class="fill-bar-label" style="color:${color}">${pct}%</span>
    </div>`;
}

// ── Format date ──────────────────────────────────────────────────────────────
function fmtDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleString("en-IN", {
    day: "2-digit", month: "short", year: "numeric",
    hour: "2-digit", minute: "2-digit",
  });
}

// ── Severity badge ───────────────────────────────────────────────────────────
function severityBadge(s) {
  const map = {
    CRITICAL: "danger", HIGH: "warning", MEDIUM: "info", LOW: "success",
  };
  return `<span class="badge badge-${map[s] || "info"}">${s}</span>`;
}

// ── Sortable table helper ────────────────────────────────────────────────────
function makeSortable(tableId) {
  const table = document.getElementById(tableId);
  if (!table) return;
  const ths = table.querySelectorAll("thead th");
  let sortCol = null, sortDir = 1;

  ths.forEach((th, idx) => {
    th.addEventListener("click", () => {
      if (sortCol === idx) sortDir *= -1;
      else { sortCol = idx; sortDir = 1; }
      ths.forEach(h => h.textContent = h.textContent.replace(/ [▲▼]$/, ""));
      th.textContent += sortDir === 1 ? " ▲" : " ▼";

      const tbody = table.querySelector("tbody");
      const rows  = Array.from(tbody.querySelectorAll("tr"));
      rows.sort((a, b) => {
        const av = a.cells[idx]?.textContent.trim() || "";
        const bv = b.cells[idx]?.textContent.trim() || "";
        const an = parseFloat(av), bn = parseFloat(bv);
        if (!isNaN(an) && !isNaN(bn)) return (an - bn) * sortDir;
        return av.localeCompare(bv) * sortDir;
      });
      rows.forEach(r => tbody.appendChild(r));
    });
  });
}

// ── Sidebar mobile toggle ────────────────────────────────────────────────────
function initSidebar() {
  const hamburger = document.querySelector(".hamburger");
  const sidebar   = document.querySelector(".sidebar");
  const overlay   = document.querySelector(".overlay");
  if (!hamburger) return;

  hamburger.addEventListener("click", () => {
    sidebar.classList.toggle("open");
    overlay.classList.toggle("active");
  });
  overlay?.addEventListener("click", () => {
    sidebar.classList.remove("open");
    overlay.classList.remove("active");
  });
}

// ── Tabs ─────────────────────────────────────────────────────────────────────
function initTabs(containerSelector) {
  document.querySelectorAll(`${containerSelector} .tab-btn`).forEach(btn => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(`${containerSelector} .tab-btn`).forEach(b => b.classList.remove("active"));
      document.querySelectorAll(`${containerSelector} .tab-content`).forEach(c => c.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(target)?.classList.add("active");
    });
  });
}

// ── CSV download ──────────────────────────────────────────────────────────────
function downloadCsv(url, filename) {
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  Toast.success(`Downloading ${filename} …`);
}

// ── Live clock ────────────────────────────────────────────────────────────────
function startClock(elId) {
  const el = document.getElementById(elId);
  if (!el) return;
  const tick = () => {
    el.textContent = new Date().toLocaleString("en-IN", {
      weekday: "short", day: "2-digit", month: "short",
      hour: "2-digit", minute: "2-digit", second: "2-digit",
    });
  };
  tick();
  setInterval(tick, 1000);
}

// ── Init on DOMContentLoaded ──────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  initSidebar();
  startClock("live-clock");
});
