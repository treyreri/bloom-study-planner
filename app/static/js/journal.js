// Memory Garden: free entries with photos and tags, search, archive, on this day.
import { api } from './api.js';
import { MONTHS, busy, el, empty, failed, formValues, formatDate, icon, iso, loading, t, today, toast } from './ui.js';
import { tabs } from './tabs.js';

const $ = (id) => document.getElementById(id);
const form = $('entry-form');
let filters = {};

export function entryCard(entry) {
  const photo = entry.photos[0];
  // same lined notebook paper and mood corner as the weekly reflections
  return el('a', { class: 'entry-card diary-entry', href: `/diary/entry/${entry.id}/` },
    el('div', {},
      el('h3', {}, el('span', { text: entry.title }),
        entry.mood ? el('span', { 'aria-label': t('diary.moodOf', { n: entry.mood }) }, icon(`mood${entry.mood}`)) : null),
      el('div', { class: 'small muted', text: formatDate(entry.date, { day: 'numeric', month: 'long', year: 'numeric' }) }),
      entry.text ? el('p', { text: entry.text }) : null,
      el('div', {}, entry.tags.map((tag) => el('span', { class: 'tag', text: `#${tag}` })))),
    photo ? el('img', { class: 'thumb', src: photo.url, alt: '', 'aria-hidden': 'true' }) : el('span'));
}

async function loadEntries() {
  const list = $('entry-list');
  list.replaceChildren(loading());
  const note = $('entry-filter-note');
  const parts = [];
  if (filters.search) parts.push(t('diary.filterSearch', { q: filters.search }));
  if (filters.tag) parts.push(t('diary.filterTag', { tag: filters.tag }));
  if (filters.year) parts.push(`${filters.month ? MONTHS[filters.month - 1] + ' ' : ''}${filters.year}`);
  note.hidden = !parts.length;
  note.replaceChildren(...(parts.length ? [t('diary.filterShown', { parts: parts.join(', ') }),
    el('button', { type: 'button', class: 'icon-btn small', text: t('diary.filterReset'), onclick: () => { filters = {}; $('entry-search-input').value = ''; loadEntries(); } })] : []));
  try {
    const entries = await api('journal/', { query: filters });
    list.replaceChildren(...(entries.length ? entries.map(entryCard) : [parts.length ? empty(t('diary.nothingFound'), 'cloud') : empty(t('diary.entriesEmpty'), 'mail')]));
  } catch (error) { list.replaceChildren(failed(error)); }
}

async function loadArchive() {
  const box = $('archive-list');
  try {
    const months = await api('journal/archive');
    box.replaceChildren(...(months.length ? months.map((m) => el('button', {
      type: 'button', class: 'chip', onclick: () => { filters = { year: m.year, month: m.month }; openTab('entries'); loadEntries(); },
    }, `${MONTHS[m.month - 1]} ${m.year} · ${m.count}`)) : [empty(t('diary.archiveEmpty'), 'archive')]));
  } catch (error) { box.replaceChildren(failed(error)); }
}

async function loadOnThisDay() {
  const box = $('otd-list');
  try {
    const entries = await api('journal/on-this-day');
    box.replaceChildren(...(entries.length ? entries.map(entryCard) : [empty(t('diary.onThisDayEmpty'), 'calendar')]));
  } catch (error) { box.replaceChildren(failed(error)); }
}

const openTab = tabs((name) => {
  if (name === 'archive') loadArchive();
  if (name === 'on-this-day') loadOnThisDay();
});

export async function uploadPhotos(entryId, input) {
  for (const file of input.files) {
    const data = new FormData();
    data.append('photo', file);
    try { await api(`journal/${entryId}/photos`, { method: 'POST', body: data }); } catch (error) { toast(`${file.name}: ${error.message}`, 'error'); }
  }
  input.value = '';
}

export function tagList(value) {
  return (value || '').split(',').map((tag) => tag.trim()).filter(Boolean);
}

form.elements.date.value = iso(today());
form.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(form, async () => {
    const values = formValues(form);
    if (!values.title) throw new Error(t('diary.titleRequired'));
    const entry = await api('journal/', {
      method: 'POST',
      body: { title: values.title, text: values.text || '', date: values.date, mood: values.mood ? Number(values.mood) : null, tags: tagList(values.tags) },
    });
    await uploadPhotos(entry.id, form.elements.photos);
    form.reset();
    form.elements.date.value = iso(today());
    toast(t('diary.saved'), 'info', 'mail');
    loadEntries();
  });
});
$('entry-search').addEventListener('submit', (event) => {
  event.preventDefault();
  filters = { search: $('entry-search-input').value.trim() || undefined };
  loadEntries();
});
const params = new URLSearchParams(location.search);
if (params.get('tag')) { filters.tag = params.get('tag'); openTab('entries', false); }
loadEntries();
