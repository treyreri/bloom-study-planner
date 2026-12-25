// Future Me (§3.18): drafts can be reread and changed; «Запечатать» fixes the date in the chosen
// zone and the text leaves this page. A sealed letter shows only its envelope and a lock; at
// midnight of its date «Открыть письмо» appears, and the text is shown only on that click.
import { api } from './api.js';
import { addDays, busy, confirmButton, el, empty, failed, formValues, formatDate, icon, iso, t, toast, today, scrollBehavior } from './ui.js';

const $ = (id) => document.getElementById(id);
const SITE_TZ = $('letters-page').dataset.tz;
const form = $('letter-form');
const editor = $('letter-editor');
const reader = $('letter-reader');
const sealDialog = $('seal-dialog');
let current = null; // the draft in the editor
let dirty = false;

if (Intl.supportedValuesOf) {
  $('letter-tz-list').replaceChildren(...Intl.supportedValuesOf('timeZone').map((zone) => el('option', { value: zone })));
}

const longDate = (d) => formatDate(d, { day: 'numeric', month: 'long', year: 'numeric' });
const opensText = (l) => t('letters.opensOn', { date: longDate(l.open_date), tz: l.timezone });

// ---------- clearing text from the page ----------
function closeEditor() {
  form.reset();
  form.timezone.value = SITE_TZ;
  current = null;
  dirty = false;
  editor.hidden = true;
  $('letter-empty-side').hidden = !reader.hidden;
}

function closeReader() {
  $('letter-reader-body').textContent = '';
  $('letter-reader-title').textContent = '';
  reader.hidden = true;
  $('letter-empty-side').hidden = !editor.hidden;
}

// ---------- list ----------
function row(l) {
  const lines = [el('strong', { dir: 'auto', text: l.envelope_title })];
  let action = null;
  if (l.status === 'draft') {
    lines.push(el('div', { class: 'small muted', text: `${t('letters.draftBadge')} · ${opensText(l)}` }));
    action = el('button', { type: 'button', class: 'btn ghost small', onclick: () => openDraft(l.id) }, icon('edit'), ' ', t('letters.openDraft'));
  } else if (l.status === 'sealed') {
    lines.push(el('div', { class: 'small muted', text: `🔒 ${opensText(l)}` }));
    lines.push(el('div', { class: 'small muted', text: t('letters.sealedOn', { date: longDate(l.sealed_at.slice(0, 10)) }) }));
  } else if (l.status === 'ready') {
    lines.push(el('div', { class: 'small', text: t('letters.readyText', { date: longDate(l.open_date) }) }));
    action = el('button', { type: 'button', class: 'btn small', onclick: () => openLetter(l.id) }, icon('mail'), ' ', t('letters.open'));
  } else {
    lines.push(el('div', { class: 'small muted', text: t('letters.openedOn', { date: longDate(l.opened_at.slice(0, 10)) }) }));
    action = el('button', { type: 'button', class: 'btn ghost small', onclick: () => openLetter(l.id) }, t('letters.reread'));
  }
  return el('li', {}, el('div', { class: 'grow' }, ...lines), action);
}

async function load() {
  const box = $('letter-list');
  try {
    const letters = await api('letters/');
    box.replaceChildren(...(letters.length ? letters.map(row) : [el('li', { style: 'display:block' }, empty(t('letters.empty'), 'mail'))]));
  } catch (error) { box.replaceChildren(failed(error)); }
}

// ---------- reading (only on click, after the server says it may open) ----------
async function openLetter(id) {
  try {
    const letter = await api(`letters/${id}/open`, { method: 'POST' });
    closeEditor();
    $('letter-reader-title').textContent = letter.envelope_title;
    $('letter-reader-meta').textContent = t('letters.writtenFor', { date: longDate(letter.open_date), tz: letter.timezone });
    $('letter-reader-body').textContent = letter.body;
    reader.hidden = false;
    $('letter-empty-side').hidden = true;
    reader.scrollIntoView({ behavior: scrollBehavior() });
    load();
  } catch (error) {
    toast(error.message, 'error');
    load();
  }
}
$('letter-reader-close').addEventListener('click', closeReader);

// ---------- drafts ----------
function showEditor(letter) {
  closeReader();
  current = letter;
  form.envelope_title.value = letter?.envelope_title || '';
  form.body.value = letter?.body || '';
  form.open_date.value = letter?.open_date || '';
  form.timezone.value = letter?.timezone || SITE_TZ;
  form.open_date.min = iso(addDays(today(), 1));
  form.querySelector('.form-error').textContent = '';
  $('letter-status').textContent = '';
  $('letter-editor-title').textContent = letter ? t('letters.draft') : t('letters.newLetter');
  $('letter-delete-slot').replaceChildren(letter ? confirmButton({ class: 'btn ghost small' }, t('letters.deleteDraft'), async () => {
    await api(`letters/${letter.id}`, { method: 'DELETE' });
    closeEditor();
    toast(t('common.deleted'));
    load();
  }) : '');
  dirty = false;
  editor.hidden = false;
  $('letter-empty-side').hidden = true;
  form.envelope_title.focus();
}

async function openDraft(id) {
  try { showEditor(await api(`letters/${id}`)); } catch (error) { toast(error.message, 'error'); load(); }
}

$('letter-new').addEventListener('click', () => showEditor(null));
$('letter-close').addEventListener('click', () => {
  if (dirty && !window.confirm(t('letters.unsaved'))) return;
  closeEditor();
});
form.addEventListener('input', () => { dirty = true; });

function values() {
  const v = formValues(form);
  if (!v.envelope_title?.trim()) throw new Error(t('letters.envelopeRequired'));
  if (!v.open_date) throw new Error(t('letters.dateRequired'));
  return { envelope_title: v.envelope_title.trim(), body: form.body.value, open_date: v.open_date, timezone: v.timezone || SITE_TZ };
}

async function saveDraft() {
  const body = values();
  current = current
    ? await api(`letters/${current.id}`, { method: 'PATCH', body })
    : await api('letters/', { method: 'POST', body });
  dirty = false;
  $('letter-status').textContent = t('letters.draftSaved');
  load();
  return current;
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(form, saveDraft);
});

// ---------- sealing ----------
$('letter-seal').addEventListener('click', () => {
  busy(form, async () => {
    const body = values();
    if (!body.body.trim()) throw new Error(t('letters.textRequired'));
    $('seal-dialog-date').textContent = `🔒 ${t('letters.opensOn', { date: longDate(body.open_date), tz: body.timezone })}`;
    $('seal-error').textContent = '';
    sealDialog.showModal();
  });
});
sealDialog.querySelector('[data-close]').addEventListener('click', () => sealDialog.close());
$('seal-ok').addEventListener('click', async () => {
  const button = $('seal-ok');
  button.disabled = true;
  try {
    const draft = await saveDraft();
    await api(`letters/${draft.id}/seal`, { method: 'POST' });
    sealDialog.close();
    closeEditor(); // the text leaves the page state
    toast(t('letters.sealed'));
    load();
  } catch (error) {
    $('seal-error').textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

window.addEventListener('beforeunload', (event) => { if (dirty) { event.preventDefault(); event.returnValue = ''; } });
// a page restored from the back/forward cache asks the server again and shows no old text
window.addEventListener('pagehide', closeReader);
window.addEventListener('pageshow', (event) => { if (event.persisted) { closeReader(); closeEditor(); load(); } });

load();
