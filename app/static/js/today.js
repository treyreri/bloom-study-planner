// Today dashboard: everything comes from GET /api/v1/dashboard.
import { api } from './api.js';
import {
  celebrateIfAllDone, el, empty, failed, formatDate, habitIcon, heartButton, icon, renderFlower, t, today, iso,
} from './ui.js';
import { quickAdd, renderTasks } from './tasks.js';

const $ = (id) => document.getElementById(id);
let tasks = [];


function greeting(name) {
  const hour = new Date().getHours();
  const hello = t(hour < 12 ? 'today.morning' : hour < 18 ? 'today.afternoon' : 'today.evening');
  return t('today.greeting', { hello, name });
}

function drawTasks() {
  const list = $('today-tasks');
  const done = tasks.filter((t) => t.is_done).length;
  $('tasks-count').textContent = tasks.length ? t('today.tasksCount', { done, total: tasks.length }) : '';
  if (!tasks.length) {
    list.replaceChildren(el('li', {}, empty(t('today.noTasks'), 'seedling')));
    return;
  }
  renderTasks(list, tasks, { onChange, showDate: false });
}

async function refreshFlower() {
  try {
    const data = await api('dashboard');
    renderFlower($('flower'), data.month.garden);
  } catch { /* updates on the next page load */ }
}

function onChange(kind, task) {
  if (kind === 'deleted' || kind === 'moved' || (kind === 'updated' && task.date !== iso(today()))) {
    tasks = tasks.filter((t) => t.id !== task.id);
  }
  drawTasks();
  if (kind === 'toggled' && task.is_done) celebrateIfAllDone(tasks);
  refreshFlower();
}

function drawDeadline(deadline) {
  const box = $('deadline');
  if (!deadline) {
    box.replaceChildren(empty(t('today.noDeadlines'), 'cloud'));
    return;
  }
  const n = deadline.days_left;
  const when = n === 0 ? t('today.dueToday') : n === 1 ? t('today.dueTomorrow') : t('today.dueIn', { count: n });
  box.replaceChildren(el('p', { class: 'deadline-line', text: `${deadline.title} · ${when}` }));
}

function drawHabits(habits) {
  const list = $('today-habits');
  if (!habits.length) {
    list.replaceChildren(el('li', { class: 'muted' }, icon('watering'), ` ${t('today.noHabits')} `, el('a', { href: '/habits/', text: t('today.create') })));
    return;
  }
  list.replaceChildren(...habits.map((habit) => {
    const streak = el('span', { class: 'streak small' });
    const setStreak = (n) => streak.replaceChildren(...(n ? [icon('fire'), ` ${n}`] : []));
    setStreak(habit.streak);
    return el('li', {},
      heartButton({
        checked: habit.checked,
        label: t('today.checkHabit', { title: habit.title }),
        onToggle: async () => setStreak((await api(`habits/${habit.id}/check`, { method: 'POST' })).streak),
      }),
      el('span', { class: 'grow' }, habitIcon(habit.emoji), ' ', habit.title),
      streak);
  }));
}



async function load() {
  try {
    const data = await api('dashboard');
    $('greeting').textContent = greeting(data.name);
    $('today-date').textContent = formatDate(data.date, { weekday: 'long', day: 'numeric', month: 'long' });
    $('quote').replaceChildren(el('p', { text: `«${data.quote.text}»` }), ...(data.quote.author ? [el('footer', { text: `— ${data.quote.author}` })] : []));
    tasks = data.tasks_today;
    drawTasks();
    drawDeadline(data.next_deadline);
    drawHabits(data.habits_today);
    renderFlower($('flower'), data.month.garden);
    $('reset-offer').hidden = !data.reset_needed;
  } catch (error) {
    $('today-tasks').replaceChildren(el('li', {}, failed(error)));
  }
}

$('reset-skip').addEventListener('click', async () => {
  await api('reset/dismiss', { method: 'POST' });
  $('reset-offer').hidden = true;
});

quickAdd($('today-add'), {
  defaults: () => ({ date: iso(today()) }),
  onCreated: (task) => { tasks.push(task); drawTasks(); refreshFlower(); },
});
load();
