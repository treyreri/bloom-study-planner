// App layout: "Ещё" sheet on phones, RU | EN switch and logout (old AppLayout).
import { api } from './api.js';
import { bindLangSwitch } from './i18n.js';

bindLangSwitch();

const toggle = document.querySelector('[data-more-toggle]');
const sheet = document.getElementById('more-sheet');
if (toggle && sheet) {
  const set = (open) => { sheet.hidden = !open; toggle.setAttribute('aria-expanded', String(open)); };
  toggle.addEventListener('click', () => set(sheet.hidden));
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') set(false); });
}

for (const button of document.querySelectorAll('[data-logout]')) {
  button.addEventListener('click', async () => {
    button.disabled = true;
    try { await api('auth/logout', { method: 'POST' }); } catch { /* the cookie may already be gone */ }
    location.href = '/';
  });
}
