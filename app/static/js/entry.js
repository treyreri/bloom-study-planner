// One journal entry: full text, photos, tags, edit, delete, related memories.
import { api } from './api.js';
import { busy, confirmButton, el, empty, failed, formValues, formatDate, icon, t, toast } from './ui.js';

const $ = (id) => document.getElementById(id);
const id = $('entry-page').dataset.id;
const form = $('entry-edit-form');
let entry = null;

function entryLink(e) {
  return el('a', { class: 'entry-card', href: `/diary/entry/${e.id}/` },
    el('div', {}, el('h3', { text: e.title }), el('div', { class: 'small muted', text: formatDate(e.date, { day: 'numeric', month: 'long', year: 'numeric' }) })),
    e.photos[0] ? el('img', { class: 'thumb', src: e.photos[0].url, alt: '', 'aria-hidden': 'true' }) : el('span'));
}

function draw() {
  $('entry-heading').textContent = entry.title;
  document.title = `${entry.title} · Mooni`;
  const meta = [formatDate(entry.date, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })];
  if (entry.mood) meta.push(' · ', icon(`mood${entry.mood}`, t('diary.moodOf', { n: entry.mood })));
  $('entry-meta').replaceChildren(...meta);
  $('entry-body').textContent = entry.text;
  $('entry-photos').replaceChildren(...entry.photos.map((p) => el('figure', {},
    el('img', { src: p.url, alt: t('diary.photoAlt', { title: entry.title }) }),
    confirmButton({ class: 'icon-btn delete', 'aria-label': t('diary.deletePhoto') }, icon('close'), async () => {
      await api(`journal/${id}/photos/${p.id}`, { method: 'DELETE' });
      await load();
    }))));
  $('entry-tags').replaceChildren(...entry.tags.map((t) => el('a', { class: 'tag', href: `/diary/?tag=${encodeURIComponent(t)}`, text: `#${t}` })));
}

async function load() {
  entry = await api(`journal/${id}`);
  draw();
  try {
    const related = await api(`journal/${id}/related`);
    $('related-list').replaceChildren(...(related.length ? related.map(entryLink) : [empty(t('diary.noRelated'), 'cloud')]));
  } catch (error) { $('related-list').replaceChildren(failed(error)); }
}

$('entry-edit').addEventListener('click', () => {
  form.hidden = false;
  form.elements.title.value = entry.title;
  form.elements.date.value = entry.date;
  form.elements.tags.value = entry.tags.join(', ');
  form.elements.text.value = entry.text;
  form.querySelectorAll('[name="mood"]').forEach((r) => { r.checked = Number(r.value) === entry.mood; });
  form.elements.title.focus();
});
$('entry-edit-cancel').addEventListener('click', () => { form.hidden = true; });
form.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(form, async () => {
    const v = formValues(form);
    entry = await api(`journal/${id}`, {
      method: 'PATCH',
      body: { title: v.title, date: v.date, text: v.text || '', mood: v.mood ? Number(v.mood) : null,
        tags: (v.tags || '').split(',').map((t) => t.trim()).filter(Boolean) },
    });
    form.hidden = true;
    toast(t('common.saved'), 'info', 'heart');
    await load();
  });
});
$('entry-add-photos').addEventListener('change', async (event) => {
  for (const file of event.target.files) {
    const data = new FormData();
    data.append('photo', file);
    try { await api(`journal/${id}/photos`, { method: 'POST', body: data }); } catch (error) { toast(`${file.name}: ${error.message}`, 'error'); }
  }
  event.target.value = '';
  await load();
});
$('entry-delete-slot').replaceWith(confirmButton({ class: 'btn ghost' }, t('diary.deleteEntry'), async () => {
  await api(`journal/${id}`, { method: 'DELETE' });
  location.href = '/diary/';
}));
load().catch((error) => $('entry-body').replaceChildren(failed(error)));
