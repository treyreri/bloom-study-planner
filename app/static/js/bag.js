// What to bring (§3.14): the things of every class of the chosen date (tomorrow by default).
// «Уже в сумке» marks and one-off items belong to that date only.
import { api } from './api.js';
import { addDays, confirmButton, el, empty, failed, formatDate, heartButton, icon, iso, parseDate, t, today } from './ui.js';

const $ = (id) => document.getElementById(id);
const fromQuery = new URLSearchParams(location.search).get('date');
$('bag-date').value = fromQuery || iso(addDays(today(), 1));

function row(day, item) {
  const change = (body) => api(`bag/${day}`, { method: 'PATCH', body: { title: item.title, ...body } });
  return el('li', {},
    heartButton({ checked: item.packed, label: t('bag.packed', { title: item.title }), onToggle: async (packed) => { await change({ packed }); load(); } }),
    el('span', { class: 'grow' + (item.packed ? ' done-text' : '') }, item.title,
      ...item.subjects.map((s) => el('span', { class: 'badge', style: 'margin-left:6px' }, el('span', { class: 'swatch', style: `--dot:${s.color}` }), ` ${s.name}`)),
      item.is_extra ? el('span', { class: 'badge', style: 'margin-left:6px', text: t('bag.extra') }) : null),
    item.is_extra ? confirmButton({ class: 'icon-btn delete', 'aria-label': t('common.deleteItem', { name: item.title }) }, icon('close'),
      async () => { await change({ extra: 'remove' }); load(); }) : null);
}

async function load() {
  const day = $('bag-date').value;
  history.replaceState(null, '', `?date=${day}`);
  $('bag-day').textContent = formatDate(parseDate(day), { weekday: 'long', day: 'numeric', month: 'long' });
  const list = $('bag-list');
  try {
    const bag = await api(`bag/${day}`);
    const rows = bag.items.map((item) => row(day, item));
    if (!bag.has_classes) rows.unshift(el('li', {}, empty(t('bag.noClasses'), 'cloud')));
    else if (!bag.items.length) rows.push(el('li', {}, empty(t('bag.nothing'), 'books')));
    list.replaceChildren(...rows);
  } catch (error) { list.replaceChildren(el('li', {}, failed(error))); }
}

$('bag-date').addEventListener('change', load);
$('bag-extra').addEventListener('submit', async (event) => {
  event.preventDefault();
  const title = $('bag-extra-title').value.trim();
  $('bag-error').textContent = '';
  if (!title) { $('bag-error').textContent = t('bag.titleRequired'); return; }
  try {
    await api(`bag/${$('bag-date').value}`, { method: 'PATCH', body: { title, extra: 'add' } });
    $('bag-extra-title').value = '';
    load();
  } catch (error) { $('bag-error').textContent = error.message; }
});
load();
