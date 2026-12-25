// Weekly Review: the week's numbers next to the reflection.
import { api } from './api.js';
import { addDays, el, empty, failed, formatDate, icon, iso, monday, parseDate, t, today } from './ui.js';
import { progressBar } from './goals.js';

const $ = (id) => document.getElementById(id);
let week = monday(today());
const fromQuery = new URLSearchParams(location.search).get('week');
if (fromQuery) week = monday(parseDate(fromQuery));

const stat = (value, label, iconName) => el('div', { class: 'stat card' }, icon(iconName), el('strong', { text: String(value) }), el('span', { class: 'muted small', text: label }));

async function load() {
  history.replaceState(null, '', `?week=${iso(week)}`);
  try {
    const r = await api('review', { query: { week_start: iso(week) } });
    $('review-range').textContent = `${formatDate(r.week_start, { day: 'numeric', month: 'long' })} — ${formatDate(r.week_end, { day: 'numeric', month: 'long', year: 'numeric' })}`;
    const checks = r.habits.reduce((sum, h) => sum + h.checks, 0);
    $('review-stats').replaceChildren(
      stat(`${r.tasks_done} / ${r.tasks_total}`, t('review.tasksDone'), 'tasks'),
      stat(checks, t('review.checks', { count: checks }), 'can'),
      stat(r.pomodoro_minutes, t('review.pomodoro'), 'tomato'),
      stat(r.focus_minutes, t('review.focus'), 'clock'));
    $('rv-habits').replaceChildren(...(r.habits.length ? r.habits.map((h) => el('li', {},
      el('span', { text: h.emoji }), el('span', { class: 'grow', text: h.title }),
      el('span', { class: 'small muted', text: t('review.habitLine', { checks: h.checks, streak: h.streak }) }))) : [el('li', {}, empty(t('review.noHabits'), 'watering'))]));
    $('rv-goals').replaceChildren(...(r.goals.length ? r.goals.map((g) => el('a', { class: 'goal-card', href: `/goals/${g.id}/` },
      el('div', { class: 'goal-card-head' }, el('h3', { text: g.title }), el('strong', { text: `${g.progress}%` })),
      progressBar(g.progress, g.title),
      el('div', { class: 'small muted', text: t('goals.milestones', { done: g.milestones_done, total: g.milestones_total }) }))) : [empty(t('review.noGoals'), 'goals')]));
    $('rv-memories').replaceChildren(...(r.memories.length ? r.memories.map((m) => el('li', {},
      el('a', { class: 'grow', href: `/diary/entry/${m.id}/`, text: m.title }), el('span', { class: 'small muted', text: formatDate(m.date, { day: 'numeric', month: 'short' }) })))
      : [el('li', {}, empty(t('review.noMemories'), 'mail'))]));
    $('rv-achievements').replaceChildren(...(r.achievements.length ? r.achievements.map((a) => el('li', {}, icon('stars'), el('span', { class: 'grow', text: a.title })))
      : [el('li', {}, empty(t('review.noAchievements'), 'stars'))]));
    const f = r.reflection;
    $('rv-reflection').replaceChildren(...(f ? [
      el('p', {}, icon(`mood${f.mood}`, t('diary.moodOf', { n: f.mood })), ` ${t('review.moodLine', { mood: t('diary.moods')[f.mood - 1] })}`),
      ...[[t('diary.proud'), f.proud_of], [t('diary.failed'), f.failed], [t('diary.carry'), f.carry_over], [t('diary.nextPlan'), f.next_week_plan]]
        .filter(([, text]) => text).map(([title, text]) => el('div', { class: 'field' }, el('strong', { text: title }), el('p', { class: 'entry-text', text }))),
    ] : [el('p', { class: 'muted', text: t('review.notFilled') }), el('a', { class: 'btn', href: '/diary/#reflections', text: t('review.fill') })]));
  } catch (error) { $('review-stats').replaceChildren(failed(error)); }
}

$('week-prev').addEventListener('click', () => { week = addDays(week, -7); load(); });
$('week-next').addEventListener('click', () => { week = addDays(week, 7); load(); });
$('week-now').addEventListener('click', () => { week = monday(today()); load(); });
load();
