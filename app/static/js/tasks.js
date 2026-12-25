// Shared task components (Today, Tasks and Month pages): task row and the edit dialog.
import { api, getAll } from './api.js';
import { PRIORITY, busy, confirmButton, el, formValues, formatDate, heartButton, icon, priorityBadge, t, toast } from './ui.js';

let subjectsCache = null;
export async function subjects() {
  if (!subjectsCache) subjectsCache = await getAll('subjects/');
  return subjectsCache;
}

/** Fills every <select data-subject-options> / <select data-priority-options> in root. */
export async function fillSelects(root = document) {
  for (const select of root.querySelectorAll('[data-priority-options]')) {
    select.replaceChildren(
      ...(select.dataset.empty ? [el('option', { value: '', text: select.dataset.empty })] : []),
      ...Object.entries(PRIORITY).map(([value, p]) => el('option', { value, text: p.label })),
    );
    if (select.dataset.default) select.value = select.dataset.default;
  }
  const selects = root.querySelectorAll('[data-subject-options]');
  if (!selects.length) return;
  let list = [];
  try { list = await subjects(); } catch (error) { toast(error.message, 'error'); }
  for (const select of selects) {
    select.replaceChildren(
      el('option', { value: '', text: select.dataset.empty || t('common.noSubject') }),
      ...list.map((s) => el('option', { value: s.id, text: s.name })),
    );
  }
}

/**
 * One task row. onChange(kind, task) after each successful change:
 * kind = 'toggled' | 'updated' | 'moved' | 'deleted'.
 */
export function taskItem(task, { onChange = () => {}, showDate = true } = {}) {
  const li = el('li', { class: 'task' + (task.is_done ? ' done' : ''), 'data-id': task.id });
  const heart = heartButton({
    checked: task.is_done,
    label: t('tasks.done', { title: task.title }),
    onToggle: async () => {
      Object.assign(task, await api(`tasks/${task.id}/toggle`, { method: 'POST' }));
      li.classList.toggle('done', task.is_done);
      onChange('toggled', task);
    },
  });
  const edit = () => taskDialog.open(task, onChange);
  const meta = el('div', { class: 'task-meta' },
    showDate ? el('span', { class: 'badge', text: formatDate(task.date, { day: 'numeric', month: 'short' }) }) : null,
    task.subject ? el('span', { class: 'badge dot', style: `--dot:${task.subject.color}`, text: task.subject.name }) : null,
    priorityBadge(task.priority));
  const body = el('div', { class: 'task-body', tabindex: '0', role: 'button', 'aria-label': t('tasks.edit', { title: task.title }), onclick: edit, onkeydown: (e) => { if (e.key === 'Enter') edit(); } },
    el('div', { class: 'task-title', text: task.title }), meta);
  const actions = el('div', { class: 'actions' });
  if (!task.is_done) {
    const move = el('button', { type: 'button', class: 'icon-btn', title: t('tasks.moveTomorrow'), 'aria-label': t('tasks.moveTomorrowItem', { title: task.title }) }, icon('right'));
    move.addEventListener('click', async () => {
      move.disabled = true;
      try {
        Object.assign(task, await api(`tasks/${task.id}/move-tomorrow`, { method: 'POST' }));
        toast(t('tasks.moved', { date: formatDate(task.date) }), 'info', 'stars');
        onChange('moved', task);
      } catch (error) { toast(error.message, 'error'); move.disabled = false; }
    });
    actions.append(move);
  }
  actions.append(confirmButton({ class: 'icon-btn delete', title: t('common.delete'), 'aria-label': t('common.deleteItem', { name: task.title }) }, icon('close'), async () => {
    await api(`tasks/${task.id}`, { method: 'DELETE' });
    li.remove();
    onChange('deleted', task);
  }));
  li.append(heart, body, actions);
  return li;
}

export function renderTasks(list, tasks, options) {
  list.replaceChildren(...tasks.map((t) => taskItem(t, options)));
}

/** The edit dialog (macros/task_dialog.html must be on the page). */
export const taskDialog = {
  async open(task, onChange = () => {}) {
    const dialog = document.getElementById('task-dialog');
    const form = dialog.querySelector('form');
    if (!form.dataset.ready) {
      await fillSelects(form);
      form.dataset.ready = '1';
      dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close());
      form.addEventListener('submit', (event) => {
        event.preventDefault();
        const { task: current, onChange: notify } = this.target;
        busy(form, async () => {
          const values = formValues(form);
          values.description = values.description || '';
          values.subject_id = values.subject_id ? Number(values.subject_id) : null;
          Object.assign(current, await api(`tasks/${current.id}`, { method: 'PATCH', body: values }));
          dialog.close();
          toast(t('common.saved'), 'info', 'heart');
          notify('updated', current);
        });
      });
    }
    this.target = { task, onChange };
    form.elements.title.value = task.title;
    form.elements.description.value = task.description || '';
    form.elements.date.value = task.date;
    form.elements.priority.value = task.priority;
    form.elements.subject_id.value = task.subject_id || '';
    form.querySelector('.form-error').textContent = '';
    dialog.showModal();
    form.elements.title.focus();
  },
};

/** Quick add form: POST /tasks/ with title (+ date, priority, subject from the form). */
export function quickAdd(form, { defaults = () => ({}), onCreated }) {
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    busy(form, async () => {
      const values = { ...defaults(), ...formValues(form) };
      if (!values.title || !values.title.trim()) throw new Error(t('tasks.titleRequired'));
      if (values.subject_id) values.subject_id = Number(values.subject_id);
      for (const key of Object.keys(values)) if (values[key] === null) delete values[key];
      const task = await api('tasks/', { method: 'POST', body: values });
      form.elements.title.value = '';
      onCreated(task);
    });
  });
}
