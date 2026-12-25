// Habit tracker: a month grid of heart checkboxes, streaks, archive and delete.
import { api } from './api.js';
import {
  HABIT_ICONS, HABIT_LABELS, busy, confirmButton, el, empty, failed, formValues, formatDate, habitIcon, heartButton, icon, iso, loading, t, toast, today,
} from './ui.js';
import { monthNav } from './month-nav.js';

const box = document.getElementById('habit-grid');
const form = document.getElementById('habit-form');
const picker = form.elements.emoji;
let ym = null;

picker.replaceChildren(...Object.keys(HABIT_ICONS).map((value, i) => el('option', { value, text: HABIT_LABELS[i] })));
const preview = () => document.getElementById('habit-icon-preview').replaceChildren(habitIcon(picker.value));
picker.addEventListener('change', preview);
preview();

function row(habit, days, todayIso) {
  const checked = new Set(habit.checks);
  const streak = el('div', { class: 'streak small' });
  const setStreak = (n) => streak.replaceChildren(...(n ? [icon('fire'), ` ${t('habits.streak', { count: n })}`] : []));
  setStreak(habit.streak);
  const archive = el('button', {
    type: 'button', class: 'icon-btn small', title: t(habit.is_active ? 'habits.archive' : 'habits.unarchive'),
    'aria-label': `${t(habit.is_active ? 'habits.archive' : 'habits.unarchiveShort')}: ${habit.title}`,
    onclick: async () => {
      try { await api(`habits/${habit.id}`, { method: 'PATCH', body: { is_active: !habit.is_active } }); load(); } catch (e) { toast(e.message, 'error'); }
    },
  }, icon(habit.is_active ? 'archive' : 'back'));
  const remove = confirmButton({ class: 'icon-btn delete', title: t('common.delete'), 'aria-label': t('common.deleteItem', { name: habit.title }) }, icon('close'), async () => {
    await api(`habits/${habit.id}`, { method: 'DELETE' });
    toast(t('habits.deleted'));
    load();
  });
  return el('tr', { class: habit.is_active ? '' : 'inactive' },
    el('th', { class: 'name', scope: 'row' }, el('div', {}, habitIcon(habit.emoji), ' ', habit.title), streak),
    days.map((d) => el('td', {}, heartButton({
      checked: checked.has(d), disabled: d > todayIso, label: `${habit.title}, ${formatDate(d)}`,
      onToggle: async () => setStreak((await api(`habits/${habit.id}/check`, { method: 'POST', body: { date: d } })).streak),
    }))),
    el('td', { style: 'white-space:nowrap' }, archive, remove));
}

async function load(state = ym) {
  ym = state;
  box.replaceChildren(loading());
  try {
    const habits = await api('habits/', { query: { year: ym.year, month: ym.month } });
    if (!habits.length) {
      box.replaceChildren(empty(t('habits.empty'), 'watering'));
      return;
    }
    const total = new Date(ym.year, ym.month, 0).getDate();
    const days = Array.from({ length: total }, (_, i) => iso(new Date(ym.year, ym.month - 1, i + 1)));
    const todayIso = iso(today());
    box.replaceChildren(el('table', { class: 'habit-grid' },
      el('thead', {}, el('tr', {},
        el('th', { class: 'name', scope: 'col', text: t('habits.habit') }),
        days.map((d, i) => el('th', { scope: 'col', class: d === todayIso ? 'today-col' : '', text: i + 1 })),
        el('th', { scope: 'col' }))),
      el('tbody', {}, habits.map((h) => row(h, days, todayIso)))));
    box.querySelector('.today-col')?.scrollIntoView({ block: 'nearest', inline: 'center' });
  } catch (error) { box.replaceChildren(failed(error)); }
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(form, async () => {
    const values = formValues(form);
    if (!values.title) throw new Error(t('habits.titleRequired'));
    await api('habits/', { method: 'POST', body: values });
    form.elements.title.value = '';
    toast(t('habits.added'), 'info', 'stars');
    load();
  });
});

monthNav(load);
