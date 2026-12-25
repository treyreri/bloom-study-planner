// One goal: the garden path of milestones (done = flower in bloom), tasks of a milestone.
import { api } from './api.js';
import { busy, confirmButton, el, empty, failed, formValues, formatDate, heartButton, iso, sprite, t, today, toast, scrollBehavior } from './ui.js';
import { progressBar, valuesText } from './goals.js';

const $ = (id) => document.getElementById(id);
const goalId = $('goal-page').dataset.id;
const STATUS = Object.fromEntries(['todo', 'in_progress', 'done'].map((s) => [s, t(`goals.ms.${s}`)]));
const STAGE = { todo: 'sprout', in_progress: 'bud', done: 'bloom' };
let journey = null;
let selected = null;

const dateText = (d) => formatDate(d, { day: 'numeric', month: 'long' });

function step(m) {
  return el('li', { class: `journey-step ${m.status}` + (selected === m.id ? ' selected' : '') },
    el('button', { type: 'button', class: 'journey-node', onclick: () => { selected = m.id; draw(); }, 'aria-label': t('goals.msLabel', { title: m.title, status: STATUS[m.status], progress: m.progress }) },
      sprite(`/static/img/flowers/sakura/${STAGE[m.status]}.svg`, 48)),
    el('div', { class: 'journey-label' }, el('strong', { text: m.title }), el('span', { class: 'small muted', text: `${m.progress}% · ${STATUS[m.status]}` })));
}

function detail(m) {
  const box = $('ms-detail-body');
  $('ms-detail').hidden = false;
  $('ms-detail-title').textContent = m.title;
  const statusSelect = el('select', { class: 'input', id: 'ms-status', onchange: async (e) => {
    await api(`milestones/${m.id}`, { method: 'PATCH', body: { status: e.target.value } });
    if (e.target.value === 'done') toast(t('goals.msDone'), 'info', 'stars');
    load();
  } }, Object.entries(STATUS).map(([value, text]) => el('option', { value, text, selected: value === m.status ? '' : null })));
  const notes = el('textarea', { class: 'input', id: 'ms-notes', rows: 3, text: m.notes });
  notes.value = m.notes;
  const taskForm = el('form', { class: 'capsule', novalidate: '' },
    el('label', { for: 'ms-task-title', class: 'visually-hidden', text: t('goals.msTask') }),
    el('input', { type: 'text', id: 'ms-task-title', name: 'title', maxlength: 200, placeholder: t('goals.msTask') }),
    el('input', { type: 'date', name: 'date', value: iso(today()), 'aria-label': t('goals.taskDate'), class: 'capsule-date' }),
    el('button', { type: 'submit', class: 'btn', text: t('tasks.add') }));
  taskForm.addEventListener('submit', (event) => {
    event.preventDefault();
    busy(taskForm, async () => {
      const v = formValues(taskForm);
      if (!v.title) throw new Error(t('goals.taskRequired'));
      await api('tasks/', { method: 'POST', body: { title: v.title, date: v.date || iso(today()), milestone_id: m.id } });
      load();
    });
  });
  box.replaceChildren(
    m.description ? el('p', { text: m.description }) : null,
    el('p', { class: 'small muted', text: [m.start_date && t('goals.from', { date: dateText(m.start_date) }), m.due_date && t('goals.to', { date: dateText(m.due_date) })].filter(Boolean).join(' ') || t('goals.noDates') }),
    el('div', { class: 'field' }, el('label', { for: 'ms-status', text: t('goals.status') }), statusSelect),
    progressBar(m.progress, t('goals.msProgress', { title: m.title })),
    el('p', { class: 'small muted', text: t('goals.tasks', { done: m.tasks_done, total: m.tasks_total }) }),
    el('ul', { class: 'list' }, m.tasks.length ? m.tasks.map((task) => el('li', {},
      heartButton({ checked: task.is_done, label: task.title, onToggle: async () => { await api(`tasks/${task.id}/toggle`, { method: 'POST' }); load(); } }),
      el('span', { class: 'grow' + (task.is_done ? ' done-text' : ''), text: task.title }),
      el('span', { class: 'small muted', text: dateText(task.date) }))) : [el('li', { class: 'small muted', text: t('goals.noTasks') })]),
    taskForm,
    el('div', { class: 'field', style: 'margin-top:12px' }, el('label', { for: 'ms-notes', text: t('goals.notes') }), notes),
    el('div', { class: 'dialog-actions' },
      confirmButton({ class: 'btn ghost' }, t('goals.deleteMilestone'), async () => { await api(`milestones/${m.id}`, { method: 'DELETE' }); selected = null; $('ms-detail').hidden = true; load(); }),
      el('button', { type: 'button', class: 'btn', text: t('goals.saveNotes'), onclick: async () => {
        await api(`milestones/${m.id}`, { method: 'PATCH', body: { notes: notes.value } });
        toast(t('common.saved'), 'info', 'heart');
      } })),
  );
}

function draw() {
  const { goal, milestones } = journey;
  $('goal-heading').textContent = goal.title;
  $('goal-meta').textContent = [goal.description, goal.due_date && t('goals.dueOnCap', { date: formatDate(goal.due_date, { day: 'numeric', month: 'long', year: 'numeric' }) })].filter(Boolean).join(' · ');
  $('goal-progress').textContent = `${goal.progress}%`;
  $('goal-bar').replaceChildren(progressBar(goal.progress, t('goals.goalProgress')));
  $('journey').replaceChildren(
    el('li', { class: 'journey-step start' }, el('span', { class: 'journey-node' }, sprite('/static/img/flowers/sakura/sprout.svg', 48)), el('div', { class: 'journey-label' }, el('strong', { text: t('goals.startNode') }))),
    ...milestones.map(step),
    el('li', { class: `journey-step finish ${goal.status}` }, el('span', { class: 'journey-node' }, sprite('/static/img/pixel/goals.svg', 48)), el('div', { class: 'journey-label' }, el('strong', { text: t('goals.goalNode') }))));
  $('goal-done').textContent = t(goal.status === 'done' ? 'goals.reopen' : 'goals.markDone');
  $('goal-long').checked = goal.long_term;
  $('goal-values').hidden = !goal.measurable;
  if (goal.measurable) {
    $('goal-values-line').textContent = t('goals.valuesFrom', { initial: goal.initial, line: valuesText(goal) });
    if (document.activeElement !== $('goal-current')) $('goal-current').value = goal.current ?? goal.initial;
  }
  $('no-milestones').hidden = milestones.length > 0;
  const current = milestones.find((m) => m.id === selected);
  if (current) detail(current);
}

async function load() {
  try {
    journey = await api(`goals/${goalId}/journey`);
    draw();
  } catch (error) { $('journey').replaceChildren(failed(error)); }
}

$('goal-done').addEventListener('click', async () => {
  const next = journey.goal.status === 'done' ? 'active' : 'done';
  await api(`goals/${goalId}`, { method: 'PATCH', body: { status: next } });
  if (next === 'done') toast(t('goals.doneToast'), 'info', 'stars');
  load();
});
$('goal-long').addEventListener('change', async (e) => {
  await api(`goals/${goalId}`, { method: 'PATCH', body: { long_term: e.target.checked } });
  load();
});
$('goal-values').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  busy(form, async () => {
    const value = $('goal-current').value;
    if (value === '') throw new Error(t('goals.currentRequired'));
    await api(`goals/${goalId}`, { method: 'PATCH', body: { current: Number(value) } });
    toast(t('common.saved'), 'info', 'heart');
    load();
  });
});
$('add-first-ms').addEventListener('click', () => { $('ms-title').focus(); $('ms-title').scrollIntoView({ behavior: scrollBehavior(), block: 'center' }); });
$('goal-delete-slot').replaceWith(confirmButton({ class: 'btn ghost' }, t('goals.delete'), async () => {
  await api(`goals/${goalId}`, { method: 'DELETE' });
  location.href = '/goals/';
}));
$('milestone-form').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  busy(form, async () => {
    const v = formValues(form);
    if (!v.title) throw new Error(t('goals.msTitleRequired'));
    const m = await api('milestones/', { method: 'POST', body: { goal_id: Number(goalId), title: v.title, description: v.description || '', start_date: v.start_date, due_date: v.due_date } });
    form.reset();
    selected = m.id;
    load();
  });
});
load();
