// Brain Dump: capsule input, list, conversion dialog.
import { api } from './api.js';
import { busy, confirmButton, el, empty, failed, formValues, formatDate, icon, iso, t, today, toast } from './ui.js';

const $ = (id) => document.getElementById(id);
const list = $('dump-list');
const dialog = $('convert-dialog');
const convertForm = $('convert-form');
const TYPES = ['task', 'goal', 'idea', 'journal'];
let current = null;

function openConvert(item, type) {
  current = item;
  convertForm.reset();
  convertForm.elements.type.value = type;
  convertForm.elements.title.value = item.text.slice(0, 200);
  convertForm.elements.date.value = iso(today());
  $('convert-title').textContent = t(`braindump.convertTo.${type}`);
  convertForm.querySelectorAll('[data-for]').forEach((n) => { n.hidden = n.dataset.for !== type; });
  convertForm.querySelector('.form-error').textContent = '';
  dialog.showModal();
}

function row(item) {
  const converted = item.converted_type
    ? el('a', { class: 'small', href: item.converted_type === 'task' ? '/tasks/' : item.converted_type === 'idea' ? '/wishlist/'
      : item.converted_type === 'goal' ? `/goals/${item.converted_id}/` : `/diary/entry/${item.converted_id}/` }, `${t(`braindump.created.${item.converted_type}`)} `, icon('right'))
    : item.is_processed ? null : el('div', { class: 'convert' }, TYPES.map((type) =>
      el('button', { type: 'button', class: 'chip small', onclick: () => openConvert(item, type), text: `→ ${t(`braindump.type.${type}`)}` })));
  return el('li', { class: 'dump-item' + (item.is_processed ? ' done' : '') },
    el('div', { class: 'grow' }, el('div', { class: 'dump-text', text: item.text }),
      el('div', { class: 'small muted', text: formatDate(new Date(item.created_at), { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) }),
      converted),
    confirmButton({ class: 'icon-btn delete', title: t('common.delete'), 'aria-label': t('common.deleteItem', { name: item.text }) }, icon('close'), async () => {
      await api(`braindump/${item.id}`, { method: 'DELETE' });
      load();
    }));
}

async function load() {
  try {
    const items = await api('braindump/');
    list.replaceChildren(...(items.length ? items.map(row) : [el('li', {}, empty(t('braindump.empty'), 'braindump'))]));
  } catch (error) { list.replaceChildren(failed(error)); }
}

$('dump-form').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  busy(form, async () => {
    const { text } = formValues(form);
    if (!text) throw new Error(t('braindump.textRequired'));
    await api('braindump/', { method: 'POST', body: { text } });
    form.reset();
    load();
  });
});
dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close());
convertForm.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(convertForm, async () => {
    const v = formValues(convertForm);
    const body = { type: v.type, title: v.title };
    if (v.type === 'task') Object.assign(body, { date: v.date, priority: v.priority });
    if (v.type === 'idea') body.category = v.category;
    const result = await api(`braindump/${current.id}/convert`, { method: 'POST', body });
    dialog.close();
    toast(t(`braindump.created.${result.type}`), 'info', 'stars');
    load();
  });
});
load();
