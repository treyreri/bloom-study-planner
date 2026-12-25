// Writing (§3.13): a language, «Предложить тему» or «Моя тема», then a title, the prompt and a
// free text. Autosave 1 s after typing stops; «Сохранено» only after the server answers.
// On failure the text stays on screen with «Повторить», and leaving the page asks first.
// Korean (any IME) composition is never interrupted: nothing is saved or redrawn mid-composition.
import { api } from './api.js';
import { confirmButton, el, empty, failed, formatDate, icon, t, toast, scrollBehavior } from './ui.js';

const $ = (id) => document.getElementById(id);
const titleInput = $('w-title');
const bodyInput = $('w-body');
let languages = [];
let languageId = Number(new URLSearchParams(location.search).get('language')) || null;
let genre = '';
let filter = '';

// editor state
let entry = null; // the saved entry (with revision) or null before the first save
let promptText = null;
let entryStatus = 'draft';
let dirty = false;
let saving = null;
let failedSave = false;
let conflict = false;
let composing = false;
let timer;

const language = () => languages.find((l) => l.id === languageId);
const promptLocale = (lang) => (lang.locale || lang.name).trim().toLowerCase().replace('_', '-').split('-')[0];

// ---------- status line ----------
function setStatus(text) { $('w-status').textContent = text; }
function drawDone() { $('w-done').textContent = entryStatus === 'done' ? t('writing.backToDraft') : t('writing.markDone'); }

// ---------- saving ----------
function schedule() {
  dirty = true;
  clearTimeout(timer);
  if (composing || conflict) return;
  setStatus(t('writing.typing'));
  timer = setTimeout(save, 1000);
}

async function save() {
  clearTimeout(timer);
  while (saving) await saving;
  if (!dirty || conflict || composing || !languageId) return;
  const body = { title: titleInput.value, body: bodyInput.value, prompt_snapshot: promptText, status: entryStatus };
  dirty = false;
  setStatus(t('writing.saving'));
  saving = (async () => {
    try {
      entry = entry
        ? await api(`writing/${entry.id}`, { method: 'PATCH', body: { ...body, revision: entry.revision } })
        : await api('writing/', { method: 'POST', body: { ...body, language_id: languageId } });
      failedSave = false;
      $('w-retry').hidden = true;
      if (!dirty) setStatus(t('writing.saved'));
      loadArchive();
    } catch (error) {
      dirty = true;
      if (error.status === 409) showConflict(error.message);
      else {
        failedSave = true;
        setStatus(t('writing.notSaved', { message: error.message }));
        $('w-retry').hidden = false;
      }
    } finally {
      saving = null;
    }
  })();
  await saving;
}

/** Waits for pending typing to reach the server; false if it could not be saved. */
async function flush() {
  if (dirty && !conflict) await save();
  else if (saving) await saving;
  return !dirty;
}

function showConflict(message) {
  conflict = true;
  clearTimeout(timer);
  $('w-conflict-text').textContent = message;
  $('w-conflict').hidden = false;
  setStatus(t('writing.notSavedShort'));
}

$('w-copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(bodyInput.value); toast(t('writing.copied')); } catch { bodyInput.select(); }
});
$('w-reload').addEventListener('click', async () => {
  try { openEntry(await api(`writing/${entry.id}`)); } catch (error) { toast(error.message, 'error'); }
});
$('w-retry').addEventListener('click', () => { dirty = true; save(); });

for (const input of [titleInput, bodyInput]) {
  input.addEventListener('input', schedule);
  input.addEventListener('compositionstart', () => { composing = true; clearTimeout(timer); });
  input.addEventListener('compositionend', () => { composing = false; schedule(); });
}

window.addEventListener('beforeunload', (event) => {
  if (dirty || saving || failedSave) { event.preventDefault(); event.returnValue = ''; }
});

// ---------- editor ----------
function fill({ title = '', prompt = null, body = '', status = 'draft' }) {
  clearTimeout(timer);
  conflict = false; failedSave = false; dirty = false;
  $('w-conflict').hidden = true;
  $('w-retry').hidden = true;
  titleInput.value = title;
  bodyInput.value = body;
  promptText = prompt;
  entryStatus = status;
  $('w-prompt').textContent = prompt || '';
  $('w-prompt-box').hidden = !prompt;
  drawDone();
  setStatus('');
  $('w-editor').hidden = false;
}

function openEntry(saved) {
  entry = saved;
  fill({ title: saved.title, prompt: saved.prompt_snapshot, body: saved.body, status: saved.status });
  setStatus(t('writing.savedAt', { date: formatDate(saved.updated_at.slice(0, 10)) }));
}

async function drawPrompt() {
  return api('prompts/draw', { method: 'POST', body: { language_id: languageId, genre: genre || null } });
}

$('w-suggest').addEventListener('click', async () => {
  $('w-start-error').textContent = '';
  if (!languageId) { $('w-start-error').textContent = t('writing.chooseLanguage'); return; }
  if (!(await flush())) return;
  try {
    const prompt = await drawPrompt();
    entry = null;
    fill({ prompt: prompt.question });
    titleInput.focus();
  } catch (error) { $('w-start-error').textContent = error.message; }
});

$('w-own').addEventListener('click', async () => {
  $('w-start-error').textContent = '';
  if (!languageId) { $('w-start-error').textContent = t('writing.chooseLanguage'); return; }
  if (!(await flush())) return;
  entry = null;
  fill({});
  titleInput.focus();
});

// «Другой вопрос» changes only the prompt; a started text is saved with the old one first
const newDraftDialog = $('w-new-draft');
let pendingPrompt = null;
newDraftDialog.querySelector('[data-close]').addEventListener('click', () => newDraftDialog.close());
$('w-new-draft-ok').addEventListener('click', () => {
  newDraftDialog.close();
  entry = null;
  fill({ prompt: pendingPrompt });
  bodyInput.focus();
});

$('w-another').addEventListener('click', async () => {
  const started = bodyInput.value.trim() !== '';
  if (started && !(await flush())) return;
  let prompt;
  try { prompt = await drawPrompt(); } catch (error) { toast(error.message, 'error'); return; }
  if (started) {
    pendingPrompt = prompt.question;
    $('w-new-draft-prompt').textContent = prompt.question;
    newDraftDialog.showModal();
    return;
  }
  promptText = prompt.question;
  $('w-prompt').textContent = promptText;
  if (entry) { dirty = true; save(); }
});

$('w-done').addEventListener('click', async () => {
  entryStatus = entryStatus === 'done' ? 'draft' : 'done';
  drawDone();
  dirty = true;
  await save();
  if (!dirty) toast(entryStatus === 'done' ? t('writing.doneToast') : t('writing.draftToast'));
});

// ---------- archive ----------
function archiveRow(item) {
  const firstLines = item.body.split('\n').filter((line) => line.trim()).slice(0, 2).join(' ');
  return el('li', { style: 'display:block' },
    el('div', { class: 'goal-card-head' },
      el('button', { type: 'button', style: 'text-align:left;background:none;border:0;padding:0;font:inherit;color:inherit;cursor:pointer;flex:1;min-width:0', onclick: async () => { if (await flush()) { openEntry(item); $('w-editor').scrollIntoView({ behavior: scrollBehavior() }); } } },
        el('strong', { dir: 'auto', text: item.title || t('writing.untitled') }),
        el('div', { class: 'small muted', text: formatDate(item.updated_at.slice(0, 10), { day: 'numeric', month: 'long', year: 'numeric' }) }),
        firstLines ? el('div', { class: 'small', dir: 'auto', style: 'overflow:hidden;text-overflow:ellipsis;white-space:nowrap', text: firstLines }) : null),
      el('span', { class: item.status === 'done' ? 'badge' : 'badge dot', text: t(item.status === 'done' ? 'writing.finishedOne' : 'writing.draftOne') }),
      confirmButton({ class: 'icon-btn delete', title: t('common.delete'), 'aria-label': t('common.deleteItem', { name: item.title || t('writing.untitled') }) }, icon('close'), async () => {
        await api(`writing/${item.id}`, { method: 'DELETE' });
        if (entry?.id === item.id) { entry = null; $('w-editor').hidden = true; dirty = false; }
        toast(t('common.deleted'));
        loadArchive();
      })));
}

async function loadArchive() {
  const box = $('w-archive');
  if (!languageId) { box.replaceChildren(el('li', { style: 'display:block' }, empty(t('writing.noLanguages'), 'edit'))); return; }
  try {
    const items = await api('writing/', { query: { language_id: languageId, status: filter } });
    box.replaceChildren(...(items.length ? items.map(archiveRow) : [el('li', { style: 'display:block' }, empty(t('writing.emptyArchive'), 'edit'))]));
  } catch (error) { box.replaceChildren(failed(error)); }
}

// ---------- own prompts ----------
async function loadPrompts() {
  const box = $('w-prompts');
  const lang = language();
  if (!lang) { box.replaceChildren(); return; }
  try {
    const own = (await api('prompts/', { query: { locale: promptLocale(lang) } })).filter((p) => p.own);
    box.replaceChildren(...own.map((p) => el('li', {},
      el('span', { class: 'grow', dir: 'auto', text: p.question }),
      el('span', { class: 'tag', text: t(`writing.genres.${p.genre}`) }),
      confirmButton({ class: 'icon-btn delete', title: t('common.delete'), 'aria-label': t('common.deleteItem', { name: p.question }) }, icon('close'), async () => {
        await api(`prompts/${p.id}`, { method: 'DELETE' }); loadPrompts();
      }))));
  } catch (error) { box.replaceChildren(failed(error)); }
}

$('w-prompt-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const form = event.target;
  const error = form.querySelector('.form-error');
  error.textContent = '';
  const lang = language();
  const question = form.question.value.trim();
  if (!lang) { error.textContent = t('writing.chooseLanguage'); return; }
  if (!question) { error.textContent = t('writing.questionRequired'); return; }
  try {
    await api('prompts/', { method: 'POST', body: { locale: promptLocale(lang), genre: form.genre.value, question } });
    form.reset();
    toast(t('common.added'));
    loadPrompts();
  } catch (e) { error.textContent = e.message; }
});

// ---------- language, genre, filter ----------
function pressOnly(group, button) {
  for (const chip of group.querySelectorAll('.chip')) chip.setAttribute('aria-pressed', String(chip === button));
}

$('w-genres').addEventListener('click', (event) => {
  const chip = event.target.closest('.chip');
  if (!chip) return;
  genre = chip.dataset.genre;
  pressOnly($('w-genres'), chip);
});

$('w-filter').addEventListener('click', (event) => {
  const chip = event.target.closest('.chip');
  if (!chip) return;
  filter = chip.dataset.status;
  pressOnly($('w-filter'), chip);
  loadArchive();
});

$('w-language').addEventListener('change', async (event) => {
  const next = Number(event.target.value);
  if (!(await flush())) { event.target.value = String(languageId); return; }
  languageId = next;
  entry = null;
  $('w-editor').hidden = true;
  history.replaceState(null, '', `?language=${languageId}`);
  loadArchive();
  loadPrompts();
});

async function init() {
  try {
    languages = await api('languages/');
  } catch (error) { $('w-start-error').textContent = error.message; return; }
  if (!languages.some((l) => l.id === languageId)) languageId = languages[0]?.id ?? null;
  $('w-language').replaceChildren(...languages.map((l) => el('option', { value: l.id, text: l.name })));
  if (languageId) $('w-language').value = String(languageId);
  else $('w-start-error').textContent = t('writing.noLanguages');
  loadArchive();
  loadPrompts();
}

init();
