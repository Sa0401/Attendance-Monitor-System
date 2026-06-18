/* main.js – Global UI helpers for the Attendance Monitoring System */

/* ── Live clock ───────────────────────────────────────────────────────── */
function updateClock() {
  const el = document.getElementById('topbarTime');
  if (!el) return;
  const now = new Date();
  el.textContent = now.toLocaleTimeString('en-IN', {
    hour: '2-digit', minute: '2-digit', second: '2-digit'
  });
}
setInterval(updateClock, 1000);
updateClock();

/* ── Sidebar toggle ───────────────────────────────────────────────────── */
const sidebar      = document.getElementById('sidebar');
const mainWrapper  = document.getElementById('mainWrapper');
const sidebarToggle = document.getElementById('sidebarToggle');
const topbarToggle  = document.getElementById('topbarToggle');

// Desktop collapse
if (sidebarToggle) {
  sidebarToggle.addEventListener('click', () => {
    const isCollapsed = sidebar.classList.toggle('collapsed');
    mainWrapper.classList.toggle('sidebar-collapsed', isCollapsed);
    localStorage.setItem('sidebarCollapsed', isCollapsed);
  });
}

// Mobile open/close
if (topbarToggle) {
  topbarToggle.addEventListener('click', () => {
    sidebar.classList.toggle('open');
  });
  document.addEventListener('click', (e) => {
    if (sidebar.classList.contains('open') &&
        !sidebar.contains(e.target) &&
        !topbarToggle.contains(e.target)) {
      sidebar.classList.remove('open');
    }
  });
}

// Restore collapsed state
if (localStorage.getItem('sidebarCollapsed') === 'true' && sidebarToggle) {
  sidebar.classList.add('collapsed');
  mainWrapper.classList.add('sidebar-collapsed');
}

/* ── Auto-dismiss alerts ──────────────────────────────────────────────── */
document.querySelectorAll('.ams-alert').forEach(alert => {
  setTimeout(() => {
    if (alert && alert.classList.contains('show')) {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      if (bsAlert) bsAlert.close();
    }
  }, 5000);
});

/* ── Table search helper (global) ─────────────────────────────────────── */
window.filterTableById = function(inputId, tableId) {
  const q   = document.getElementById(inputId).value.toLowerCase();
  const rows = document.querySelectorAll(`#${tableId} tbody tr`);
  rows.forEach(row => {
    row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
  });
};

/* ── Toast notification ───────────────────────────────────────────────── */
window.showToast = function(message, type = 'info') {
  const container = document.querySelector('.flash-container') ||
                    (() => {
                      const c = document.createElement('div');
                      c.className = 'flash-container px-4 pt-3';
                      document.querySelector('.page-content')?.prepend(c);
                      return c;
                    })();

  const icons = { success: 'check-circle-fill', danger: 'x-circle-fill',
                  warning: 'exclamation-triangle-fill', info: 'info-circle-fill' };
  const div = document.createElement('div');
  div.className = `alert alert-${type} alert-dismissible fade show ams-alert`;
  div.innerHTML = `<i class="bi bi-${icons[type]||'info-circle-fill'} me-2"></i>${message}
    <button type="button" class="btn-close btn-close-white" data-bs-dismiss="alert"></button>`;
  container.appendChild(div);
  setTimeout(() => { bootstrap.Alert.getOrCreateInstance(div)?.close(); }, 4000);
};

/* ── Sidebar collapse CSS injection ──────────────────────────────────── */
const style = document.createElement('style');
style.textContent = `
  .sidebar.collapsed { width: 70px !important; }
  .sidebar.collapsed .logo-text,
  .sidebar.collapsed .nav-item span,
  .sidebar.collapsed .nav-section-label,
  .sidebar.collapsed .admin-info { display: none; }
  .sidebar.collapsed .logo-icon { margin: 0 auto; }
  .sidebar.collapsed .nav-item  { justify-content: center; }
  .sidebar.collapsed .admin-badge { justify-content: center; }
  .main-wrapper.sidebar-collapsed { margin-left: 70px; }
  @media (max-width: 768px) {
    .main-wrapper.sidebar-collapsed { margin-left: 0; }
  }
`;
document.head.appendChild(style);
