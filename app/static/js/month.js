// My Month: plan (title, main goal, 3 focus goals, flower), calendar with hearts, flower, tasks of a day.
import { api } from './api.js';
import {
  MONTHS, busy, celebrateIfAllDone, heartSvg, el, empty, failed, formValues, formatDate, icon, iso, loading, renderFlower, t, tNodes, toast, today,
} from './ui.js';
import { quickAdd, renderTasks } from './tasks.js';
import { monthNav } from './month-nav.js';

const $ = (id) => document.getElementById(id);
$('month-legend').replaceChildren(...tNodes('month.legend', { done: heartSvg(true), planned: heartSvg(false) }));
const form = $('plan-form');
const view = $('plan-view');
let flowers = [];
let plan = null;
let ym = null;
let selected = null;
let dayTasks = [];

const SEASON_OF_MONTH = (m) => (m === 12 || m <= 2 ? 'winter' : m <= 5 ? 'spring' : m <= 8 ? 'summer' : 'autumn');
const seasonFlower = (m) => flowers.find((f) => f.season === SEASON_OF_MONTH(m)) || flowers[0];
const EMPTY_GARDEN = () => ({ total: 0, done: 0, percent: 0, stage: 'sprout', flower: seasonFlower(ym.month)?.code || 'sakura', sprite: null, is_final: false });

function heartsSvg(done) {
  return el('span', { class: done ? 'done' : null }, heartSvg(done));
}

async function loadPlan() {
  const months = await api('months/');
  plan = months.find((m) => m.year === ym.year && m.month === ym.month) || null;
}

function showPlanView() {
  form.hidden = true;
  view.hidden = false;
  const flower = flowers.find((f) => f.id === plan.flower_id);
  const edit = el('button', { type: 'button', class: 'icon-btn', 'aria-label': t('month.editPlan'), onclick: () => showForm(true) }, icon('edit'));
  view.replaceChildren(...[
    el('div', { class: 'panel-head' }, el('h2', { text: plan.title }), edit),
    plan.main_goal ? el('p', {}, icon('goal'), ' ', plan.main_goal) : el('p', { class: 'muted', text: t('month.noGoal') }),
    el('strong', { class: 'small', text: t('month.focusGoals') }),
    plan.focus_goals.length
      ? el('ul', { style: 'margin:4px 0 0;padding-left:20px' }, plan.focus_goals.map((g) => el('li', { text: g })))
      : el('p', { class: 'muted small', text: t('month.noFocusGoals') }),
    flower ? el('p', { class: 'small muted', style: 'margin-top:8px', text: t('month.flowerOf', { title: flower.title }) }) : null,
    plan.final_stage ? el('p', { class: 'small muted' }, `${t('month.finished')} `, icon('bouquet')) : null,
  ].filter(Boolean));
}

function showForm(editing) {
  view.hidden = true;
  form.hidden = false;
  $('plan-title').textContent = editing ? t('month.editPlan') : t('month.createPlan');
  $('plan-cancel').hidden = !editing;
  const select = form.elements.flower_id;
  select.replaceChildren(...flowers.map((f) => el('option', { value: f.id, text: f.title })));
  select.disabled = Boolean(plan && plan.final_stage);
  form.elements.title.value = plan ? plan.title : `${MONTHS[ym.month - 1]} ${ym.year}`;
  form.elements.main_goal.value = plan ? plan.main_goal : '';
  [1, 2, 3].forEach((n) => { form.elements[`focus_${n}`].value = plan ? plan.focus_goals[n - 1] || '' : ''; });
  select.value = String((plan && plan.flower_id) || seasonFlower(ym.month)?.id || '');
  form.querySelector('.form-error').textContent = '';
  if (editing) form.elements.title.focus();
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(form, async () => {
    const values = formValues(form);
    const body = {
      title: values.title || '',
      main_goal: values.main_goal || '',
      focus_goals: [values.focus_1, values.focus_2, values.focus_3].filter(Boolean),
    };
    if (!form.elements.flower_id.disabled && values.flower_id) body.flower_id = Number(values.flower_id);
    plan = plan
      ? await api(`months/${plan.id}`, { method: 'PATCH', body })
      : await api('months/', { method: 'POST', body: { ...body, year: ym.year, month: ym.month } });
    toast(t('month.planSaved'), 'info', 'calendar');
    showPlanView();
    await drawFlowerAndCalendar();
  });
});
$('plan-cancel').addEventListener('click', showPlanView);

async function drawFlowerAndCalendar() {
  const counts = {};
  let garden = EMPTY_GARDEN();
  if (plan) {
    const [calendar, g] = await Promise.all([api(`months/${plan.id}/calendar`), api(`months/${plan.id}/garden`)]);
    calendar.days.forEach((d) => { counts[d.date] = d; });
    garden = g;
  }
  renderFlower($('flower'), garden);
  drawCalendar(counts);
}

function drawCalendar(counts) {
  const { year, month } = ym;
  const first = new Date(year, month - 1, 1);
  const days = new Date(year, month, 0).getDate();
  const offset = (first.getDay() + 6) % 7;
  const todayIso = iso(today());
  const cells = t('month.dow').map((d) => el('div', { class: 'dow', 'aria-hidden': 'true', text: d }));
  for (let i = 0; i < offset; i++) cells.push(el('div', { class: 'day empty', 'aria-hidden': 'true' }));
  for (let n = 1; n <= days; n++) {
    const date = iso(new Date(year, month - 1, n));
    const info = counts[date] || { total: 0, done: 0 };
    const dots = el('span', { class: 'dots', 'aria-hidden': 'true' });
    for (let k = 0; k < Math.min(info.total, 6); k++) dots.append(heartsSvg(k < info.done));
    if (info.total > 6) dots.append(`+${info.total - 6}`);
    cells.push(el('button', {
      type: 'button', class: 'day' + (date === todayIso ? ' today' : ''), 'aria-pressed': String(date === selected),
      'aria-label': t('month.dayLabel', { date: formatDate(date), total: info.total, done: info.done }), onclick: () => selectDay(date),
    }, el('span', { class: 'n', text: n }), dots));
  }
  $('calendar').replaceChildren(...cells);
}

function drawDay() {
  $('day-title').textContent = t('month.dayTasks', { date: formatDate(selected, { weekday: 'long', day: 'numeric', month: 'long' }) });
  if (!dayTasks.length) {
    $('day-tasks').replaceChildren(el('li', {}, empty(t('month.noDayTasks'), 'seedling')));
    return;
  }
  renderTasks($('day-tasks'), dayTasks, { onChange, showDate: false });
}

async function selectDay(date) {
  selected = date;
  document.querySelectorAll('.day[aria-pressed]').forEach((b) => b.setAttribute('aria-pressed', 'false'));
  $('day-tasks').replaceChildren(loading());
  try {
    const data = await api('tasks/', { query: { date } });
    dayTasks = data.items;
    drawDay();
    await drawFlowerAndCalendar();
  } catch (error) { $('day-tasks').replaceChildren(failed(error)); }
}

async function refresh() {
  try {
    await loadPlan();
    if (plan && form.hidden === false && $('plan-cancel').hidden) showPlanView();
    await drawFlowerAndCalendar();
  } catch (error) { toast(error.message, 'error'); }
}

async function onChange(kind, task) {
  if (kind === 'deleted' || (kind !== 'toggled' && task.date !== selected)) dayTasks = dayTasks.filter((t) => t.id !== task.id);
  drawDay();
  if (kind === 'toggled' && task.is_done && selected === iso(today())) celebrateIfAllDone(dayTasks);
  await refresh();
}

quickAdd($('day-add'), {
  defaults: () => ({ date: selected }),
  onCreated: async (task) => { dayTasks.push(task); drawDay(); await refresh(); },
});

async function show(state) {
  ym = state;
  $('calendar').replaceChildren(loading());
  try {
    if (!flowers.length) flowers = await api('flowers/');
    await loadPlan();
    if (plan) showPlanView(); else showForm(false);
    const now = today();
    const current = ym.year === now.getFullYear() && ym.month === now.getMonth() + 1;
    await selectDay(current ? iso(now) : iso(new Date(ym.year, ym.month - 1, 1)));
  } catch (error) { $('calendar').replaceChildren(failed(error)); }
}

monthNav(show, { useQuery: true });
