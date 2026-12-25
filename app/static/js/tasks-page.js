// Tasks page: views (today / week / overdue / all), filters, quick add, "show more".
import { api } from './api.js';
import { addDays, celebrateIfAllDone, el, empty, failed, formValues, iso, loading, monday, t, toast, today } from './ui.js';
import { fillSelects, quickAdd, taskItem } from './tasks.js';

const list = document.getElementById('task-list');
const more = document.getElementById('load-more');
const summary = document.getElementById('tasks-summary');
const filters = document.getElementById('task-filters');
const addForm = document.getElementById('task-add');
let view = 'today';
let page = 1;
let shown = [];
let timer;

function query() {
  const q = { ...formValues(filters), page };
  const day = today();
  if (view === 'today') q.date = iso(day);
  if (view === 'week') { q.date_from = iso(monday(day)); q.date_to = iso(addDays(monday(day), 6)); }
  if (view === 'overdue') q.overdue = 'true';
  return q;
}

function onChange(kind) {
  if (kind === 'toggled' && view === 'today') celebrateIfAllDone(shown);
  if (kind !== 'toggled') load();
}

async function load(append = false) {
  page = append ? page + 1 : 1;
  more.hidden = true;
  if (!append) { shown = []; list.replaceChildren(loading()); }
  try {
    const data = await api('tasks/', { query: query() });
    if (!append) list.replaceChildren();
    shown.push(...data.items);
    summary.textContent = t('tasks.count', { count: data.total });
    if (!data.total) {
      list.replaceChildren(el('li', {}, view === 'overdue' ? empty(t('tasks.noOverdue'), 'bouquet') : empty(t('tasks.empty'), 'seedling')));
      return;
    }
    list.append(...data.items.map((task) => taskItem(task, { onChange })));
    more.hidden = data.page >= data.pages;
  } catch (error) {
    list.replaceChildren(failed(error));
  }
}

for (const chip of document.querySelectorAll('[data-view]')) {
  chip.addEventListener('click', () => {
    view = chip.dataset.view;
    document.querySelectorAll('[data-view]').forEach((c) => c.setAttribute('aria-pressed', String(c === chip)));
    load();
  });
}
filters.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => load(), 300); });
filters.addEventListener('submit', (e) => { e.preventDefault(); load(); });
more.addEventListener('click', () => load(true));

quickAdd(addForm, { onCreated: () => { toast(t('tasks.added'), 'info', 'tulip'); load(); } });

addForm.elements.date.value = iso(today());
await fillSelects(document);
load();
