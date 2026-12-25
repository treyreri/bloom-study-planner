// Terms (§3.11): Track → Topic → Term. A topic shows compact cards (title + first line);
// a card opens in place. «Повторить <тема>» practises only that topic.
import { api } from './api.js';
import { busy, el, empty, failed, formValues, icon, t, toast } from './ui.js';
import { cardDetails, deleteWithCount, openPractice, renamable } from './practice.js';

const $ = (id) => document.getElementById(id);
const dialog = $('term-dialog');
const form = $('term-form');
let tracks = [];
let topics = [];
let selected = Number(new URLSearchParams(location.search).get('topic')) || null;
let editing = null; // term being edited, or null for a new one
let openCard = null;

dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close());

const firstLine = (text) => text.split('\n').find((line) => line.trim()) || '';
const countText = (track) => t('terms.counts', { topics: track.topic_count, cards: t('practice.cards', { count: track.term_count }) });

// ---------- tracks and topics ----------
function trackBlock(track) {
  const own = topics.filter((tp) => tp.track_id === track.id);
  const topicForm = el('form', { class: 'capsule', novalidate: true, style: 'margin-top:6px' },
    el('input', { type: 'text', name: 'title', maxlength: 100, placeholder: t('terms.newTopic'), 'aria-label': t('terms.newTopicIn', { track: track.title }), autocomplete: 'off' }),
    el('button', { type: 'submit', class: 'btn', 'aria-label': t('terms.newTopic'), text: '+' }));
  topicForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const title = topicForm.title.value.trim();
    if (!title) return;
    try {
      const topic = await api('topics/', { method: 'POST', body: { track_id: track.id, title } });
      selected = topic.id;
      await load();
    } catch (error) { toast(error.message, 'error'); }
  });
  return el('div', { class: 'goal-card' },
    el('div', { class: 'goal-card-head' },
      renamable('h3', track.title, t('terms.renameTrack'), async (title) => { await api(`tracks/${track.id}`, { method: 'PATCH', body: { title } }); await load(); }),
      deleteWithCount(track.title, track.term_count, `tracks/${track.id}`, async () => { if (own.some((tp) => tp.id === selected)) selected = null; await load(); })),
    el('div', { class: 'small muted', text: countText(track) }),
    el('div', { class: 'chips', role: 'group', 'aria-label': track.title, style: 'margin-top:6px' },
      ...own.map((tp) => el('button', { type: 'button', class: 'chip', 'aria-pressed': String(tp.id === selected), onclick: () => { selected = tp.id; $('term-search').value = ''; openCard = null; draw(); } },
        `${tp.title} · ${tp.term_count}`))),
    topicForm);
}

async function load() {
  try {
    [tracks, topics] = await Promise.all([api('tracks/'), api('topics/')]);
    if (selected && !topics.some((tp) => tp.id === selected)) selected = null;
    $('track-list').replaceChildren(...(tracks.length ? tracks.map(trackBlock) : [empty(t('terms.emptyTracks'), 'journal')]));
    await draw();
  } catch (error) { $('track-list').replaceChildren(failed(error)); }
}

// ---------- terms ----------
function termCard(term, showTopic) {
  const isOpen = openCard === term.id;
  const topic = topics.find((tp) => tp.id === term.topic_id);
  const toggle = el('button', { type: 'button', 'aria-expanded': String(isOpen), style: 'display:block;width:100%;text-align:left;background:none;border:0;padding:0;font:inherit;color:inherit;cursor:pointer', onclick: () => { openCard = isOpen ? null : term.id; draw(); } },
    el('h3', { dir: 'auto', style: 'margin:0', text: term.title }),
    showTopic && topic ? el('span', { class: 'tag', text: topic.title }) : null,
    isOpen ? null : el('div', { class: 'small muted', dir: 'auto', style: 'overflow:hidden;text-overflow:ellipsis;white-space:nowrap', text: firstLine(term.definition) }));
  const body = isOpen ? [
    el('p', { class: 'entry-text', dir: 'auto', style: 'margin:8px 0 0;font-size:1rem', text: term.definition }),
    ...cardDetails(term),
    el('div', { class: 'dialog-actions', style: 'justify-content:flex-start' },
      el('button', { type: 'button', class: 'btn ghost small', onclick: () => editTerm(term) }, icon('edit'), ' ', t('terms.edit')),
      deleteWithCount(term.title, 0, `terms/${term.id}`, async () => { openCard = null; await load(); })),
  ] : [];
  return el('div', { class: 'goal-card' }, toggle, ...body);
}

async function draw() {
  const view = $('topic-view');
  const q = $('term-search').value.trim();
  try {
    if (q) {
      const found = await api(`terms/?q=${encodeURIComponent(q)}`);
      view.replaceChildren(el('h2', { id: 'topic-title', text: t('terms.found', { count: found.length }) }),
        ...(found.length ? found.map((term) => termCard(term, true)) : [empty(t('terms.nothingFound'), 'cloud')]));
      return;
    }
    const topic = topics.find((tp) => tp.id === selected);
    if (!topic) {
      view.replaceChildren(el('h2', { id: 'topic-title', class: 'visually-hidden', text: t('terms.title') }),
        empty(t(tracks.length ? 'terms.chooseTopic' : 'terms.startHere'), 'books'));
      return;
    }
    const list = await api(`terms/?topic_id=${topic.id}`);
    const move = el('select', { class: 'input', id: 'topic-track', onchange: async (e) => {
      try { await api(`topics/${topic.id}`, { method: 'PATCH', body: { track_id: Number(e.target.value) } }); toast(t('terms.moved')); await load(); } catch (error) { toast(error.message, 'error'); }
    } }, ...tracks.map((tr) => el('option', { value: tr.id, text: tr.title })));
    move.value = String(topic.track_id);
    view.replaceChildren(
      el('div', { class: 'panel-head' },
        renamable('h2', topic.title, t('terms.renameTopic'), async (title) => { await api(`topics/${topic.id}`, { method: 'PATCH', body: { title } }); await load(); }),
        deleteWithCount(topic.title, topic.term_count, `topics/${topic.id}`, async () => { selected = null; await load(); })),
      el('div', { class: 'field' }, el('label', { for: 'topic-track', text: t('terms.track') }), move),
      el('div', { class: 'dialog-actions', style: 'justify-content:flex-start;flex-wrap:wrap' },
        el('button', { type: 'button', class: 'btn', onclick: () => practise(topic, list.length) }, icon('stars'), ' ', t('terms.practise', { topic: topic.title })),
        el('button', { type: 'button', class: 'btn ghost', onclick: () => editTerm(null) }, '+ ', t('terms.add'))),
      ...(list.length ? list.map((term) => termCard(term, false)) : [empty(t('terms.emptyTopic'), 'journal')]));
    view.querySelector('h2').id = 'topic-title';
  } catch (error) { view.replaceChildren(failed(error)); }
}

function practise(topic, count) {
  if (!count) { editTerm(null); return; } // an empty topic opens the first card instead
  openPractice($('practice'), { topic_id: topic.id }, { title: topic.title, onClose: load });
}

// ---------- create / edit dialog ----------
function editTerm(term) {
  editing = term;
  form.reset();
  form.querySelector('.form-error').textContent = '';
  $('term-dialog-title').textContent = term ? t('terms.editTitle') : t('terms.newTitle', { topic: topics.find((tp) => tp.id === selected)?.title || '' });
  if (term) for (const key of ['title', 'definition', 'usage', 'code', 'contrast', 'url']) form[key].value = term[key];
  dialog.showModal();
  form.title.focus();
}

// keep the indentation of code: Tab inserts spaces instead of leaving the field
form.code.addEventListener('keydown', (e) => {
  if (e.key !== 'Tab' || e.shiftKey) return;
  e.preventDefault();
  form.code.setRangeText('    ', form.code.selectionStart, form.code.selectionEnd, 'end');
});

form.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(form, async () => {
    const values = formValues(form);
    if (!values.title || !values.definition) throw new Error(t('terms.required'));
    const body = { title: values.title.trim(), definition: values.definition, usage: values.usage || '',
      code: form.code.value.replace(/\s+$/, ''), contrast: values.contrast || '', url: values.url || '' };
    if (editing) await api(`terms/${editing.id}`, { method: 'PATCH', body });
    else openCard = (await api('terms/', { method: 'POST', body: { ...body, topic_id: selected } })).id;
    dialog.close();
    toast(t('common.saved'));
    await load();
  });
});

// ---------- tracks form and search ----------
$('track-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const title = $('track-title').value.trim();
  $('track-error').textContent = '';
  if (!title) { $('track-error').textContent = t('terms.titleRequired'); return; }
  try {
    await api('tracks/', { method: 'POST', body: { title } });
    $('track-title').value = '';
    await load();
  } catch (error) { $('track-error').textContent = error.message; }
});

let searchTimer;
$('term-search').addEventListener('input', () => { clearTimeout(searchTimer); searchTimer = setTimeout(draw, 250); });

load();
