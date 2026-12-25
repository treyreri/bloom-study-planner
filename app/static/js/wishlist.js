// Wishlist: categories, status filter, image, "done" with date.
import { api } from './api.js';
import { busy, confirmButton, el, empty, failed, formValues, formatDate, icon, t, toast } from './ui.js';

const $ = (id) => document.getElementById(id);
const CATEGORIES = Object.fromEntries(['wish', 'idea', 'experience', 'skill', 'book', 'place', 'thing'].map((c) => [c, t(`wishlist.categories.${c}`)]));
const form = $('wish-form');
const filters = $('wish-filters');

for (const select of document.querySelectorAll('[data-categories]')) {
  select.replaceChildren(...(select.dataset.empty ? [el('option', { value: '', text: select.dataset.empty })] : []),
    ...Object.entries(CATEGORIES).map(([value, label]) => el('option', { value, text: label })));
}

function card(w) {
  const done = w.status === 'done';
  return el('article', { class: 'wish-card' + (done ? ' done' : '') },
    w.image_url ? el('img', { class: 'cover', src: w.image_url, alt: '', 'aria-hidden': 'true' }) : null,
    el('span', { class: 'tag', text: CATEGORIES[w.category] }),
    el('h3', { text: w.title }),
    w.description ? el('p', { class: 'small', text: w.description }) : null,
    el('div', { class: 'small muted', text: done ? t('wishlist.doneAt', { date: formatDate(w.done_at, { day: 'numeric', month: 'long', year: 'numeric' }) }) : t('wishlist.addedAt', { date: formatDate(w.date) }) }),
    el('div', { class: 'actions' },
      done
        ? el('button', { type: 'button', class: 'btn ghost small', text: t('wishlist.back'), onclick: async () => { await api(`wishlist/${w.id}`, { method: 'PATCH', body: { status: 'active' } }); load(); } })
        : el('button', { type: 'button', class: 'btn small', onclick: async () => {
          await api(`wishlist/${w.id}/done`, { method: 'POST' });
          toast(t('wishlist.doneToast'), 'info', 'stars');
          load();
        } }, icon('heart'), ` ${t('wishlist.done')}`),
      confirmButton({ class: 'icon-btn delete', 'aria-label': t('common.deleteItem', { name: w.title }) }, icon('close'), async () => {
        await api(`wishlist/${w.id}`, { method: 'DELETE' });
        load();
      })));
}

async function load() {
  const box = $('wish-list');
  try {
    const items = await api('wishlist/', { query: formValues(filters) });
    box.replaceChildren(...(items.length ? items.map(card) : [empty(t('wishlist.empty'), 'wishlist')]));
  } catch (error) { box.replaceChildren(failed(error)); }
}

filters.addEventListener('change', load);
form.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(form, async () => {
    const v = formValues(form);
    if (!v.title) throw new Error(t('wishlist.titleRequired'));
    const wish = await api('wishlist/', { method: 'POST', body: { title: v.title, category: v.category, description: v.description || '' } });
    const file = form.elements.image.files[0];
    if (file) {
      const data = new FormData();
      data.append('image', file);
      try { await api(`wishlist/${wish.id}/image`, { method: 'POST', body: data }); } catch (error) { toast(error.message, 'error'); }
    }
    form.reset();
    toast(t('wishlist.added'), 'info', 'stars');
    load();
  });
});
load();
