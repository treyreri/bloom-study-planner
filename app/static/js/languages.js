// Languages (§3.12): one dictionary per language; word, translation and one example in the list,
// the rest opens on click. Every line is dir="auto", so Arabic or Korean stays as typed.
import { api } from './api.js';
import { busy, el, empty, failed, formValues, icon, t, toast } from './ui.js';
import { cardDetails, deleteWithCount, openPractice, renamable } from './practice.js';

const $ = (id) => document.getElementById(id);
const dialog = $('word-dialog');
const form = $('word-form');
let languages = [];
let selected = Number(new URLSearchParams(location.search).get('language')) || null;
let direction = 'word_translation';
let words = [];
let openWord = null;
let editing = null;

dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close());

// ---------- dictionaries ----------
function langCard(lang) {
  return el('button', { type: 'button', class: 'goal-card', style: 'width:100%;text-align:left;font:inherit', 'aria-pressed': String(lang.id === selected), onclick: () => { selected = lang.id; openWord = null; draw(); drawList(); } },
    el('div', { class: 'goal-card-head' }, el('h3', { text: lang.name }), el('strong', { class: 'num', text: lang.word_count })),
    el('div', { class: 'small muted', text: [lang.locale, t(`lang.${lang.direction}`)].filter(Boolean).join(' · ') }));
}

function drawList() {
  $('lang-list').replaceChildren(...(languages.length ? languages.map(langCard) : [empty(t('lang.emptyLanguages'), 'flag')]));
}

async function load() {
  try {
    languages = await api('languages/');
    if (!languages.some((l) => l.id === selected)) selected = languages[0]?.id ?? null;
    drawList();
    await draw();
  } catch (error) { $('lang-list').replaceChildren(failed(error)); }
}

// ---------- one dictionary ----------
function wordRow(word) {
  const isOpen = openWord === word.id;
  const first = word.examples[0];
  const toggle = el('button', { type: 'button', 'aria-expanded': String(isOpen), style: 'display:block;width:100%;text-align:left;background:none;border:0;padding:0;font:inherit;color:inherit;cursor:pointer', onclick: () => { openWord = isOpen ? null : word.id; drawWords(); } },
    el('div', {}, el('strong', { dir: 'auto', text: word.expression }), ' — ', el('span', { dir: 'auto', text: word.translation })),
    !isOpen && first ? el('div', { class: 'small muted', dir: 'auto', text: first.sentence }) : null);
  const body = isOpen ? [
    ...cardDetails(word),
    el('div', { class: 'dialog-actions', style: 'justify-content:flex-start' },
      el('button', { type: 'button', class: 'btn ghost small', onclick: () => editWord(word) }, icon('edit'), ' ', t('lang.edit')),
      deleteWithCount(word.expression, 0, `words/${word.id}`, async () => { openWord = null; await load(); })),
  ] : [];
  return el('li', { style: 'display:block' }, toggle, ...body);
}

async function drawWords() {
  const box = $('word-list');
  if (!box) return;
  const q = $('word-search').value.trim();
  try {
    words = await api(`words/?language_id=${selected}${q ? `&q=${encodeURIComponent(q)}` : ''}`);
    box.replaceChildren(...(words.length ? words.map(wordRow) : [el('li', { style: 'display:block' }, empty(t(q ? 'lang.nothingFound' : 'lang.emptyWords'), 'seedling'))]));
  } catch (error) { box.replaceChildren(failed(error)); }
}

async function draw() {
  const view = $('lang-view');
  const lang = languages.find((l) => l.id === selected);
  if (!lang) {
    view.replaceChildren(el('h2', { id: 'lang-title', class: 'visually-hidden', text: t('lang.title') }), empty(t('lang.startHere'), 'flag'));
    return;
  }
  const chip = (value) => el('button', { type: 'button', class: 'chip', 'aria-pressed': String(direction === value), onclick: () => { direction = value; draw(); } }, t(`lang.${value}`));
  const heading = renamable('h2', lang.name, t('lang.rename'), async (name) => { await api(`languages/${lang.id}`, { method: 'PATCH', body: { name } }); await load(); });
  heading.id = 'lang-title';
  view.replaceChildren(
    el('div', { class: 'panel-head' }, heading,
      deleteWithCount(lang.name, lang.word_count, `languages/${lang.id}`, async () => { selected = null; await load(); })),
    el('a', { class: 'small', href: `/writing/?language=${lang.id}` }, icon('edit'), ' ', t('lang.writeIn', { name: lang.name })),
    el('div', { class: 'chips', role: 'group', 'aria-label': t('lang.practiceDirection'), style: 'margin-top:10px' }, chip('word_translation'), chip('translation_word')),
    el('div', { class: 'dialog-actions', style: 'justify-content:flex-start;flex-wrap:wrap' },
      el('button', { type: 'button', class: 'btn', onclick: () => practise(lang) }, icon('stars'), ' ', t('lang.practise')),
      el('button', { type: 'button', class: 'btn ghost', onclick: () => editWord(null) }, '+ ', t('lang.addWord'))),
    el('div', { class: 'field' }, el('label', { for: 'word-search', text: t('lang.search') }),
      el('input', { class: 'input', type: 'search', id: 'word-search', maxlength: 200, autocomplete: 'off', dir: 'auto', oninput: () => { clearTimeout(searchTimer); searchTimer = setTimeout(drawWords, 250); } })),
    el('ul', { class: 'list', id: 'word-list' }));
  await drawWords();
}
let searchTimer;

function practise(lang) {
  if (!lang.word_count) { editWord(null); return; }
  openPractice($('practice'), { language_id: lang.id, direction }, { title: `${lang.name} · ${t(`lang.${direction}`)}`, onClose: load });
}

// ---------- word dialog ----------
function exampleRow(example = { sentence: '', translation: '' }) {
  const row = el('div', { class: 'field-row', style: 'align-items:flex-end' },
    el('div', { class: 'field' }, el('label', { class: 'small', text: t('lang.sentence') }), el('input', { class: 'input', type: 'text', name: 'sentence', maxlength: 2000, dir: 'auto', value: example.sentence })),
    el('div', { class: 'field' }, el('label', { class: 'small', text: t('lang.sentenceTranslation') }), el('input', { class: 'input', type: 'text', name: 'ex_translation', maxlength: 2000, dir: 'auto', value: example.translation })),
    el('div', { class: 'field', style: 'flex:0 0 auto' }, el('button', { type: 'button', class: 'icon-btn delete', 'aria-label': t('lang.removeExample'), onclick: () => row.remove() }, icon('close'))));
  if (example.id) row.dataset.id = example.id;
  return row;
}

function editWord(word) {
  editing = word;
  form.reset();
  form.querySelector('.form-error').textContent = '';
  $('word-dialog-title').textContent = word ? t('lang.editTitle') : t('lang.addWord');
  if (word) for (const key of ['expression', 'translation', 'pronunciation', 'notes']) form[key].value = word[key];
  $('example-rows').replaceChildren(...(word?.examples.length ? word.examples.map(exampleRow) : [exampleRow()]));
  dialog.showModal();
  form.expression.focus();
}

$('add-example').addEventListener('click', () => { const row = exampleRow(); $('example-rows').append(row); row.querySelector('input').focus(); });

const exampleValues = () => [...$('example-rows').children].map((row) => ({
  id: Number(row.dataset.id) || null,
  sentence: row.querySelector('[name="sentence"]').value.trim(),
  translation: row.querySelector('[name="ex_translation"]').value.trim(),
})).filter((ex) => ex.sentence);

form.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(form, async () => {
    const v = formValues(form);
    if (!v.expression?.trim() || !v.translation?.trim()) throw new Error(t('lang.required'));
    const body = { expression: v.expression.trim(), translation: v.translation.trim(), pronunciation: v.pronunciation || '', notes: v.notes || '' };
    const examples = exampleValues();
    if (!editing) {
      openWord = (await api('words/', { method: 'POST', body: { ...body, language_id: selected, examples: examples.map(({ sentence, translation }) => ({ sentence, translation })) } })).id;
    } else {
      await api(`words/${editing.id}`, { method: 'PATCH', body });
      const kept = new Set(examples.map((ex) => ex.id).filter(Boolean));
      for (const old of editing.examples) if (!kept.has(old.id)) await api(`words/${editing.id}/examples/${old.id}`, { method: 'DELETE' });
      for (const [position, ex] of examples.entries()) {
        const payload = { sentence: ex.sentence, translation: ex.translation };
        const id = ex.id || (await api(`words/${editing.id}/examples/`, { method: 'POST', body: payload })).id;
        await api(`words/${editing.id}/examples/${id}`, { method: 'PATCH', body: { ...payload, position } });
      }
    }
    dialog.close();
    toast(t('common.saved'));
    await load();
  });
});

// ---------- new dictionary ----------
$('lang-form').addEventListener('submit', (event) => {
  event.preventDefault();
  const langForm = event.target;
  busy(langForm, async () => {
    const v = formValues(langForm);
    if (!v.name?.trim()) throw new Error(t('lang.nameRequired'));
    const lang = await api('languages/', { method: 'POST', body: { name: v.name.trim(), locale: v.locale || '', direction: v.direction } });
    langForm.reset();
    selected = lang.id;
    await load();
  });
});

load();
