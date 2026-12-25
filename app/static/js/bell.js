// Notification bell on the Today page (old components/Notifications.jsx): upcoming and overdue
// deadlines, overdue tasks and today's open tasks (GET /api/v1/notifications/). Reloads when tasks
// change (DATA_CHANGED) and when the window gets focus. A deadline within WARN_DAYS also shows a
// gentle toast, once per day.
import { api } from './api.js';
import { t } from './i18n.js';
import { el, empty, formatDate, icon, priorityText, PRIORITY_ICON, toast } from './ui.js';

export const DATA_CHANGED = 'bloom:data-changed';
const WARN_DAYS = 3;
const WARNED_KEY = 'bloom.deadlineWarning.';

const $ = (id) => document.getElementById(id);
const button = $('bell-btn');
const menu = $('notif-menu');
let data = null;

function warningText(d) {
  const params = { subject: d.subject.name };
  if (d.days_left === 0) return t('notifications.warnToday', { ...params, kind: t(`kinds.${d.kind}`) });
  return t('notifications.warn', { ...params, kind: t(`kindsGenitive.${d.kind}`), count: d.days_left });
}

function deadlineItem(d, overdue) {
  let when;
  if (overdue) when = t('notifications.overdueBy', { count: -d.days_left });
  else if (d.days_left === 0) when = t('notifications.dueToday');
  else when = t('notifications.daysLeft', { count: d.days_left });
  const soon = !overdue && d.days_left <= WARN_DAYS;
  return el('li', { class: 'notif-item' + (overdue ? ' overdue' : '') + (soon ? ' soon' : '') },
    el('a', { href: '/study/#deadlines' },
      el('span', { class: 'swatch', style: `--dot:${d.subject.color}` }),
      el('span', { class: 'grow' },
        el('span', { class: 'notif-title', text: d.title }),
        el('span', { class: 'task-meta' },
          el('span', { class: 'badge' + (d.kind === 'exam' ? ' high' : ''), text: t(`kinds.${d.kind}`) }),
          el('span', { class: 'badge dot', style: `--dot:${d.subject.color}`, text: d.subject.name }),
          el('span', { class: 'small notif-when' }, `${formatDate(d.due_date)} · ${when}`, d.days_left === 0 ? icon('rose') : null)))));
}

function taskItem(task, overdue, daysOverdue = 0) {
  const color = task.subject ? task.subject.color : 'var(--soft-pink)';
  return el('li', { class: 'notif-item' + (overdue ? ' overdue' : '') },
    el('a', { href: '/tasks/' },
      el('span', { class: 'swatch', style: `--dot:${color}` }),
      el('span', { class: 'grow' },
        el('span', { class: 'notif-title', text: task.title }),
        el('span', { class: 'task-meta' },
          task.subject ? el('span', { class: 'badge dot', style: `--dot:${task.subject.color}`, text: task.subject.name }) : null,
          el('span', { class: 'badge', title: t('priority.title', { label: priorityText(task.priority) }) }, icon(PRIORITY_ICON[task.priority], priorityText(task.priority))),
          overdue ? el('span', { class: 'small notif-when', text: `${formatDate(task.date)} · ${t('notifications.overdueBy', { count: daysOverdue })}` }) : null))));
}

function draw() {
  const upcoming = data ? data.upcoming_deadlines : [];
  const overdueDeadlines = data ? data.overdue_deadlines : [];
  const overdueTasks = data ? data.overdue_tasks : [];
  const overdueCount = data ? data.overdue_tasks_count : 0;
  const todayTasks = data ? data.today_tasks : [];
  const soon = upcoming.filter((d) => d.days_left <= WARN_DAYS);
  const count = soon.length + overdueDeadlines.length + overdueCount + todayTasks.length;
  button.classList.toggle('has-alerts', count > 0);
  button.setAttribute('aria-label', count ? t('notifications.bellCount', { count }) : t('notifications.bell'));
  const badge = $('bell-badge');
  badge.hidden = count === 0;
  badge.textContent = count > 9 ? '9+' : String(count);

  const box = $('notif-scroll');
  const parts = [];
  if (!upcoming.length && !overdueDeadlines.length && !overdueCount && !todayTasks.length) {
    parts.push(empty(t('notifications.empty'), 'bell'));
  }
  if (overdueDeadlines.length || overdueCount) {
    const today = new Date(`${data.date}T00:00`);
    const daysOverdue = (task) => Math.round((today - new Date(`${task.date}T00:00`)) / 86400000);
    parts.push(el('h3', { class: 'notif-head overdue' }, icon('warning'), ' ', t('notifications.overdue')),
      el('ul', { class: 'list' }, overdueDeadlines.map((d) => deadlineItem(d, true)),
        overdueTasks.map((task) => taskItem(task, true, daysOverdue(task)))));
    if (overdueCount > overdueTasks.length) {
      parts.push(el('p', { class: 'small', style: 'margin:4px 0 0' },
        el('a', { href: '/tasks/' }, t('notifications.moreOverdue', { count: overdueCount - overdueTasks.length }), ' ', icon('right'))));
    }
  }
  if (upcoming.length) {
    parts.push(el('h3', { class: 'notif-head', text: t('notifications.upcoming') }),
      el('ul', { class: 'list' }, upcoming.map((d) => deadlineItem(d, false))));
  }
  if (todayTasks.length) {
    parts.push(el('h3', { class: 'notif-head', text: t('notifications.todayTasks') }),
      el('ul', { class: 'list' }, todayTasks.map((task) => taskItem(task, false))));
  }
  box.replaceChildren(...parts);
}

function warnOnce() {
  const next = data?.upcoming_deadlines[0];
  if (!next || next.days_left > WARN_DAYS) return;
  const key = WARNED_KEY + (document.body.dataset.user || '');
  try {
    if (localStorage.getItem(key) === data.date) return;
    localStorage.setItem(key, data.date);
  } catch {
    return; // without storage we can't tell whether it was shown today
  }
  toast(warningText(next), 'info', 'warning', 6000);
}

async function load() {
  try {
    data = await api('notifications/');
    draw();
    warnOnce();
  } catch { /* the bell simply keeps its last state */ }
}

function setOpen(open) {
  menu.hidden = !open;
  button.setAttribute('aria-expanded', String(open));
}

button.addEventListener('click', () => setOpen(menu.hidden));
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !menu.hidden) { setOpen(false); button.focus(); }
});
document.addEventListener('pointerdown', (event) => {
  if (!menu.hidden && !$('bell').contains(event.target)) setOpen(false);
});
menu.addEventListener('click', (event) => { if (event.target.closest('a')) setOpen(false); });
window.addEventListener('focus', load);
window.addEventListener(DATA_CHANGED, load);
draw();
load();
