// ── API Helper ────────────────────────────────────────────────────────────────
const api = {
  async get(url) {
    const r = await fetch(url);
    return r.json();
  },
  async post(url, data) {
    const r = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
    return { ok: r.ok, status: r.status, data: await r.json() };
  }
};

// ── Toast System ─────────────────────────────────────────────────────────────
function toast(type, title, msg, duration = 4000) {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    document.body.appendChild(container);
  }
  const icons = { success: '✓', error: '✕', info: 'ℹ' };
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.innerHTML = `
    <div class="toast-icon">${icons[type] || 'ℹ'}</div>
    <div class="toast-body">
      <div class="toast-title">${title}</div>
      ${msg ? `<div class="toast-msg">${msg}</div>` : ''}
    </div>`;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transform = 'translateX(30px)';
    el.style.transition = 'all .3s';
    setTimeout(() => el.remove(), 300);
  }, duration);
}

// ── Auth check ────────────────────────────────────────────────────────────────
async function checkAuth(requiredRole) {
  try {
    const data = await api.get('/api/me');
    if (data.error) { window.location.href = '/'; return null; }
    if (requiredRole && data.role !== requiredRole) {
      window.location.href = data.role === 'admin' ? '/admin' : '/dashboard';
      return null;
    }
    return data;
  } catch {
    window.location.href = '/';
    return null;
  }
}

// ── Logout ────────────────────────────────────────────────────────────────────
async function logout() {
  await api.post('/api/logout', {});
  window.location.href = '/';
}

// ── Format helpers ────────────────────────────────────────────────────────────
function escHtml(str) {
  return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}
