// Goals list with progress (Goal Journey, §3.19).
import { api } from './api.js';
import { busy, el, empty, failed, formValues, formatDate, iso, t, today } from './ui.js';

const $ = (id) => document.getElementById(id);
let goalStatus = 'active';

export function progressBar(percent, label) {
  return el('div', { class: 'progress', role: 'progressbar', 'aria-valuemin': 0, 'aria-valuemax': 100, 'aria-valuenow': percent, 'aria-label': label },
    el('span', { style: `width:${percent}%` }));
}

function card(goal) {
  return el('a', { class: 'goal-card', href: `/goals/${goal.id}/` },
    el('div', { class: 'goal-card-head' }, el('h3', { text: goal.title }), el('strong', { text: `${goal.progress}%` })),
    progressBar(goal.progress, t('goals.progressOf', { title: goal.title })),
    el('div', { class: 'small muted', text: [
      t('goals.milestones', { done: goal.milestones_done, total: goal.milestones_total }),
      goal.due_date ? t('goals.dueOn', { date: formatDate(goal.due_date, { day: 'numeric', month: 'long', year: 'numeric' }) }) : null,
    ].filter(Boolean).join(' · ') }));
}

async function load() {
  const box = $('goal-list');
  try {
    const goals = await api('goals/', { query: { status: goalStatus } });
    box.replaceChildren(...(goals.length ? goals.map(card)
      : [empty(t(goalStatus === 'active' ? 'goals.emptyActive' : 'goals.emptyDone'), 'goals')]));
  } catch (error) { box.replaceChildren(failed(error)); }
}

if ($('goal-form')) {
  $('goal-start').value = iso(today());
  $('goal-form').addEventListener('submit', (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    busy(form, async () => {
      const v = formValues(form);
      if (!v.title) throw new Error(t('goals.titleRequired'));
      const goal = await api('goals/', { method: 'POST', body: { title: v.title, description: v.description || '', start_date: v.start_date, due_date: v.due_date } });
      location.href = `/goals/${goal.id}/`;
    });
  });
  document.querySelectorAll('[data-status]').forEach((b) => b.addEventListener('click', () => {
    goalStatus = b.dataset.status;
    document.querySelectorAll('[data-status]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    load();
  }));
  load();
}
