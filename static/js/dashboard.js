/* dashboard.js – Chart.js charts + real-time refresh for the AMS Dashboard */

let weeklyChart   = null;
let doughnutChart = null;

/* ── Palette ──────────────────────────────────────────────────────────── */
const COLORS = {
  primary:  '#6366f1',
  success:  '#22c55e',
  danger:   '#ef4444',
  info:     '#0ea5e9',
  warning:  '#f59e0b',
  purple:   '#a855f7',
  gridLine: 'rgba(99,170,255,0.08)',
  text:     '#64748b',
};

Chart.defaults.color  = COLORS.text;
Chart.defaults.font.family = "'Inter', sans-serif";

/* ── Init ─────────────────────────────────────────────────────────────── */
window.initDashboard = function(trendData, statsData) {
  buildWeeklyChart(trendData);
  buildDoughnutChart(statsData);

  // Auto-refresh every 30 s
  setInterval(() => refreshStats(), 30000);
};

/* ── Weekly trend line chart ──────────────────────────────────────────── */
function buildWeeklyChart(trendData) {
  const ctx = document.getElementById('weeklyChart');
  if (!ctx) return;

  // Fill missing days in the last 7 days
  const labels = [];
  const values = [];
  const today  = new Date();
  const dataMap = {};
  trendData.forEach(d => { dataMap[d.date] = d.count; });

  for (let i = 6; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(today.getDate() - i);
    const iso = d.toISOString().split('T')[0];
    labels.push(d.toLocaleDateString('en-IN', { month: 'short', day: 'numeric' }));
    values.push(dataMap[iso] || 0);
  }

  if (weeklyChart) weeklyChart.destroy();

  weeklyChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [{
        label: 'Present',
        data: values,
        borderColor:       COLORS.primary,
        backgroundColor:   createGradient(ctx, COLORS.primary),
        borderWidth:       2.5,
        pointBackgroundColor: COLORS.primary,
        pointRadius:       5,
        pointHoverRadius:  8,
        tension:           0.4,
        fill:              true,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: 'rgba(13,27,46,0.95)',
          borderColor:     COLORS.primary,
          borderWidth:     1,
          padding:         10,
          callbacks: {
            label: ctx => ` ${ctx.parsed.y} students present`
          }
        }
      },
      scales: {
        x: {
          grid: { color: COLORS.gridLine },
          ticks: { color: COLORS.text }
        },
        y: {
          beginAtZero: true,
          grid: { color: COLORS.gridLine },
          ticks: { color: COLORS.text, precision: 0 }
        }
      }
    }
  });
}

/* ── Doughnut chart ───────────────────────────────────────────────────── */
function buildDoughnutChart(stats) {
  const ctx = document.getElementById('doughnutChart');
  if (!ctx) return;

  const present = stats.present || 0;
  const absent  = stats.absent  || 0;
  const data    = (present === 0 && absent === 0) ? [1] : [present, absent];
  const colors  = (present === 0 && absent === 0)
    ? ['rgba(99,102,241,0.15)'] : [COLORS.success, COLORS.danger];
  const labels  = (present === 0 && absent === 0)
    ? ['No data yet'] : ['Present', 'Absent'];

  if (doughnutChart) doughnutChart.destroy();

  doughnutChart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels,
      datasets: [{
        data,
        backgroundColor:  colors,
        borderColor:      'rgba(6,13,26,0.8)',
        borderWidth:      3,
        hoverOffset:      8,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '72%',
      plugins: {
        legend: {
          position:  'bottom',
          labels: { color: COLORS.text, padding: 16, font: { size: 12 } }
        },
        tooltip: {
          backgroundColor: 'rgba(13,27,46,0.95)',
          borderColor:     COLORS.primary,
          borderWidth:     1,
        }
      }
    }
  });
}

/* ── Gradient helper ──────────────────────────────────────────────────── */
function createGradient(ctx, color) {
  const gradient = ctx.getContext('2d').createLinearGradient(0, 0, 0, 260);
  gradient.addColorStop(0,   color + '40');
  gradient.addColorStop(1,   color + '00');
  return gradient;
}

/* ── Live stats refresh ───────────────────────────────────────────────── */
window.refreshStats = async function() {
  try {
    const resp = await fetch('/api/stats');
    const data = await resp.json();
    const s    = data.stats;

    // Update cards
    animateNumber('val-total',   s.total);
    animateNumber('val-present', s.present);
    animateNumber('val-absent',  s.absent);
    document.getElementById('val-pct').textContent = s.percentage + '%';

    // Rebuild charts
    buildWeeklyChart(data.trend);
    buildDoughnutChart(s);
  } catch(e) {
    console.warn('Stats refresh failed:', e);
  }
};

/* ── Animated counter ─────────────────────────────────────────────────── */
function animateNumber(id, target) {
  const el = document.getElementById(id);
  if (!el) return;
  const current = parseInt(el.textContent) || 0;
  if (current === target) return;
  const step = (target - current) / 20;
  let val = current;
  const t = setInterval(() => {
    val += step;
    if ((step > 0 && val >= target) || (step < 0 && val <= target)) {
      val = target;
      clearInterval(t);
    }
    el.textContent = Math.round(val);
  }, 30);
}
