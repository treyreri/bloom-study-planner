// Gentle Reset wizard: overdue tasks, habits, a new period. Can be skipped at any moment.
import { api } from './api.js';
import { el, empty, failed, formatDate, iso, t, today, toast } from './ui.js';

const $ = (id) => document.getElementById(id);
let state = null;

function show(n) {
  document.querySelectorAll('[data-step]').forEach((s) => { s.hidden = s.dataset.step !== String(n); });
  document.querySelectorAll('[data-step-dot]').forEach((d) => {
    if (d.dataset.stepDot === String(n)) d.setAttribute('aria-current', 'step'); else d.removeAttribute('aria-current');
  });
}

async function act(action, ids) {
  if (!ids.length) return;
  const body = { action, task_ids: ids };
  if (action === 'move') body.date = $('rs-date').value || iso(today());
  try {
    await api('reset/tasks', { method: 'POST', body });
    state.overdue_tasks = state.overdue_tasks.filter((task) => action === 'keep' || !ids.includes(task.id));
    if (action === 'keep') state.kept = new Set([...(state.kept || []), ...ids]);
    drawTasks();
  } catch (error) { toast(error.message, 'error'); }
}

function drawTasks() {
  const kept = state.kept || new Set();
  const tasks = state.overdue_tasks;
  $('rs-bulk').hidden = !tasks.filter((task) => !kept.has(task.id)).length;
  $('rs-tasks').replaceChildren(...(tasks.length ? tasks.map((task) => el('li', { class: 'reset-task' },
    el('span', { class: 'grow' }, el('span', { text: task.title }), el('span', { class: 'small muted', text: ` · ${formatDate(task.date, { day: 'numeric', month: 'long' })}` })),
    el('span', { class: 'reset-task-actions' }, kept.has(task.id) ? el('span', { class: 'chip small', text: t('reset.kept') }) : [
      el('button', { type: 'button', class: 'chip small', text: t('reset.move'), onclick: () => act('move', [task.id]) }),
      el('button', { type: 'button', class: 'chip small', text: t('reset.keep'), onclick: () => act('keep', [task.id]) }),
      el('button', { type: 'button', class: 'chip small', text: t('common.delete'), onclick: () => act('delete', [task.id]) }),
    ]))) : [el('li', {}, empty(t('reset.noOverdue'), 'bouquet'))]));
}

function drawHabits() {
  $('rs-habits').replaceChildren(...(state.habits.length ? state.habits.map((h) => {
    const title = el('input', { class: 'input', type: 'text', value: h.title, maxlength: 150, 'aria-label': t('reset.habitTitle') });
    return el('li', {},
      el('span', { text: h.emoji }), el('span', { class: 'grow' }, title),
      el('button', { type: 'button', class: 'chip small', text: t('common.save'), onclick: async () => {
        await api(`habits/${h.id}`, { method: 'PATCH', body: { title: title.value } });
        toast(t('common.saved'), 'info', 'heart');
      } }),
      el('button', { type: 'button', class: 'chip small', text: t(h.is_active ? 'reset.pause' : 'routines.enable'), onclick: async () => {
        h.is_active = !h.is_active;
        await api(`habits/${h.id}`, { method: 'PATCH', body: { is_active: h.is_active } });
        drawHabits();
      } }));
  }) : [el('li', {}, empty(t('review.noHabits'), 'watering'))]));
}

async function finish() {
  await api('reset/dismiss', { method: 'POST' });
  location.href = '/today/';
}

document.querySelectorAll('[data-next]').forEach((b) => b.addEventListener('click', () => show(b.dataset.next)));
document.querySelectorAll('[data-bulk]').forEach((b) => b.addEventListener('click', () => {
  const kept = state.kept || new Set();
  act(b.dataset.bulk, state.overdue_tasks.filter((t) => !kept.has(t.id)).map((t) => t.id));
}));
$('rs-finish').addEventListener('click', finish);
$('rs-skip').addEventListener('click', finish);
$('rs-date').value = iso(today());
(async () => {
  try {
    state = await api('reset');
    drawTasks();
    drawHabits();
  } catch (error) { $('rs-tasks').replaceChildren(failed(error)); }
})();
