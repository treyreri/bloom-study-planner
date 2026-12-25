// Routines: steps with today's marks, link to habits, steps → tasks.
import { api } from './api.js';
import { busy, confirmButton, el, empty, failed, flowerHead, heartButton, iso, sprite, t, today, toast } from './ui.js';

const $ = (id) => document.getElementById(id);
let habits = [];
let rowCount = 0;

function routineIcon(name) {
  return name === 'moon-star' ? sprite('/static/img/pixel/moon-star.svg', 32) : flowerHead('sakura', 32);
}

function stepRow(step = {}) {
  rowCount += 1;
  const n = rowCount;
  return el('li', { class: 'step-row' },
    el('label', { for: `step-title-${n}`, class: 'visually-hidden', text: t('routines.step') }),
    el('input', { class: 'input', type: 'text', id: `step-title-${n}`, 'data-step': 'title', maxlength: 150, placeholder: t('routines.stepPlaceholder'), value: step.title || '' }),
    el('label', { for: `step-habit-${n}`, class: 'visually-hidden', text: t('routines.habit') }),
    el('select', { class: 'input', id: `step-habit-${n}`, 'data-step': 'habit' },
      el('option', { value: '', text: t('routines.noHabit') }),
      habits.map((h) => el('option', { value: h.id, text: `${h.emoji} ${h.title}`, selected: h.id === step.habit_id ? '' : null }))),
    el('button', { type: 'button', class: 'icon-btn', 'aria-label': t('routines.removeStep'), text: '✕', onclick: (e) => e.currentTarget.closest('li').remove() }));
}

function readSteps(list) {
  return [...list.querySelectorAll('.step-row')].map((row) => ({
    title: row.querySelector('[data-step="title"]').value.trim(),
    habit_id: Number(row.querySelector('[data-step="habit"]').value) || null,
  })).filter((s) => s.title);
}

function card(r) {
  const date = el('input', { type: 'date', class: 'input', value: iso(today()), 'aria-label': t('routines.taskDate', { title: r.title }) });
  const habitName = (id) => habits.find((h) => h.id === id)?.title;
  return el('article', { class: 'routine-card' + (r.done_today ? ' done' : '') },
    el('div', { class: 'routine-head' }, routineIcon(r.icon), el('h3', { text: r.title }),
      r.done_today ? el('span', { class: 'chip small', text: t('routines.doneToday') }) : null),
    el('ol', { class: 'list routine-steps' }, r.steps.length ? r.steps.map((s) => el('li', {},
      heartButton({ checked: s.checked_today, label: s.title, onToggle: async () => {
        const result = await api(`routines/${r.id}/steps/${s.id}/check`, { method: 'POST' });
        if (result.done_today) toast(t('routines.doneToast', { title: r.title }), 'info', 'stars');
        load();
      } }),
      el('span', { class: 'grow', text: s.title }),
      s.habit_id ? el('span', { class: 'tag', text: habitName(s.habit_id) || t('routines.habitTag') }) : null)) : [el('li', { class: 'small muted', text: t('routines.noSteps') })]),
    el('div', { class: 'routine-actions' },
      date,
      el('button', { type: 'button', class: 'btn ghost small', text: t('routines.toTasks'), onclick: async () => {
        try {
          const res = await api(`routines/${r.id}/to-tasks`, { method: 'POST', body: { date: date.value } });
          toast(t('routines.tasksAdded', { n: res.tasks.length }), 'info', 'tasks');
        } catch (error) { toast(error.message, 'error'); }
      } }),
      el('button', { type: 'button', class: 'btn ghost small', text: t(r.is_active ? 'routines.pause' : 'routines.enable'), onclick: async () => {
        await api(`routines/${r.id}`, { method: 'PATCH', body: { is_active: !r.is_active } });
        load();
      } }),
      confirmButton({ class: 'icon-btn delete', 'aria-label': t('routines.delete', { title: r.title }) }, '✕', async () => {
        await api(`routines/${r.id}`, { method: 'DELETE' });
        load();
      })));
}

async function load() {
  const box = $('routine-list');
  try {
    const routines = await api('routines/');
    box.replaceChildren(...(routines.length ? routines.map(card) : [empty(t('routines.empty'), 'moon-star')]));
  } catch (error) { box.replaceChildren(failed(error)); }
}

$('step-add').addEventListener('click', () => $('step-rows').append(stepRow()));
$('routine-form').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  busy(form, async () => {
    const title = form.elements.title.value.trim();
    if (!title) throw new Error(t('routines.titleRequired'));
    await api('routines/', { method: 'POST', body: { title, icon: form.elements.icon.value, steps: readSteps($('step-rows')) } });
    form.reset();
    $('step-rows').replaceChildren(stepRow(), stepRow());
    toast(t('routines.created'), 'info', 'stars');
    load();
  });
});

(async () => {
  try { habits = await api('habits/'); } catch { habits = []; }
  $('step-rows').replaceChildren(stepRow(), stepRow());
  load();
})();
