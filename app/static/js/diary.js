// Diary: weekly reflections, one per week (port of the old Diary.jsx) on the lined notebook paper.
import { api } from './api.js';
import { addDays, busy, confirmButton, el, empty, failed, formValues, formatDate, icon, iso, monday, parseDate, t, toast, today, scrollBehavior } from './ui.js';

const form = document.getElementById('reflection-form');
const feed = document.getElementById('reflection-feed');
const FIELDS = ['proud_of', 'failed', 'carry_over', 'next_week_plan'];
let reflections = [];

const current = () => reflections.find((r) => r.week_start === form.elements.week_start.value);
const range = (start) => `${formatDate(start)} — ${formatDate(addDays(start, 6))}`;

/** Snap any chosen date to the Monday of its week and show the existing entry. */
function selectWeek(value) {
  const start = monday(value ? parseDate(value) : today());
  form.elements.week_start.value = iso(start);
  document.getElementById('week-range').textContent = range(start);
  const entry = current();
  form.querySelectorAll('input[name="mood"]').forEach((radio) => { radio.checked = entry ? Number(radio.value) === entry.mood : false; });
  for (const key of FIELDS) form.elements[key].value = entry ? entry[key] || '' : '';
  document.getElementById('reflection-submit').textContent = entry ? t('diary.update') : t('common.save');
  form.querySelector('.form-error').textContent = '';
}

function card(r) {
  const start = parseDate(r.week_start);
  const parts = [
    [t('diary.proud'), r.proud_of], [t('diary.failed'), r.failed], [t('diary.carry'), r.carry_over], [t('diary.nextPlan'), r.next_week_plan],
  ].filter(([, text]) => text);
  return el('article', { class: 'diary-entry' },
    el('h3', {},
      el('span', { text: range(start) }),
      el('span', { 'aria-label': t('diary.moodOf', { n: r.mood }) }, icon(`mood${r.mood}`))),
    parts.length
      ? el('dl', {}, parts.map(([title, text]) => [el('dt', { text: title }), el('dd', { text })]))
      : el('p', { class: 'muted', text: t('diary.noNotes') }),
    el('div', { class: 'dialog-actions' },
      el('button', {
        type: 'button', class: 'btn ghost small', text: t('diary.edit'),
        onclick: () => { selectWeek(r.week_start); form.scrollIntoView({ behavior: scrollBehavior() }); },
      }),
      confirmButton({ class: 'btn ghost small' }, t('common.delete'), async () => {
        await api(`reflections/${r.id}`, { method: 'DELETE' });
        toast(t('diary.deleted'));
        load();
      })));
}

async function load(week) {
  try {
    reflections = await api('reflections/');
    feed.replaceChildren(...(reflections.length ? reflections.map(card) : [empty(t('diary.empty'), 'mail')]));
  } catch (error) { feed.replaceChildren(failed(error)); }
  selectWeek(week || form.elements.week_start.value || null);
}

form.elements.week_start.addEventListener('change', (event) => selectWeek(event.target.value));
form.addEventListener('submit', (event) => {
  event.preventDefault();
  const values = formValues(form);
  if (!values.mood) {
    form.querySelector('.form-error').textContent = t('diary.chooseMood');
    return;
  }
  const body = { week_start: values.week_start, mood: Number(values.mood) };
  for (const key of FIELDS) body[key] = values[key] || '';
  const entry = current();
  busy(form, async () => {
    if (entry) await api(`reflections/${entry.id}`, { method: 'PATCH', body });
    else await api('reflections/', { method: 'POST', body });
    toast(t('diary.saved'), 'info', 'mail');
    await load(body.week_start);
  });
});

load();
