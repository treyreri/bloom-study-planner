// Focus Mode (concentration): one task, pause/continue, finish early; time by task.
import { api } from './api.js';
import { busy, el, empty, failed, formValues, t, toast } from './ui.js';
import { tabs } from './tabs.js';

const $ = (id) => document.getElementById(id);
const RING = 326.73;
let session = null;
let ticker = null;
let period = 'week';
let loaded = false;

const minutes = (n) => t('focus.minutesLong', { count: n });

function workedSeconds(s) {
  const now = Date.now();
  const started = new Date(s.started_at).getTime();
  const pausedNow = s.paused_at ? now - new Date(s.paused_at).getTime() : 0;
  return Math.max(0, (now - started - pausedNow) / 1000 - s.paused_total_sec);
}

function draw() {
  $('fm-start').hidden = Boolean(session);
  $('fm-run').hidden = !session;
  if (!session) return;
  const total = session.planned_min * 60;
  const left = Math.max(0, total - workedSeconds(session));
  const mm = String(Math.floor(left / 60)).padStart(2, '0');
  const ss = String(Math.floor(left % 60)).padStart(2, '0');
  $('fm-time').textContent = `${mm}:${ss}`;
  $('fm-bar').setAttribute('stroke-dashoffset', String(RING * (1 - left / total)));
  $('fm-run-task').textContent = session.task_title || t('focus.fmTask');
  $('fm-state').textContent = t(session.status === 'paused' ? 'focus.fmPaused' : 'focus.fmRunning');
  $('fm-pause').textContent = t(session.status === 'paused' ? 'focus.resume' : 'focus.pause');
  if (left === 0 && session.status === 'active') finish();
}

function setSession(s) {
  session = s;
  clearInterval(ticker);
  if (session) ticker = setInterval(draw, 500);
  draw();
}

async function loadTasks() {
  const select = $('fm-task');
  try {
    const page = await api('tasks/', { query: { is_done: false, ordering: 'date' } });
    select.replaceChildren(...(page.items.length
      ? page.items.map((task) => el('option', { value: task.id, text: task.title }))
      : [el('option', { value: '', text: t('focus.fmNoTasks') })]));
  } catch (error) { toast(error.message, 'error'); }
}

async function loadStats() {
  try {
    const data = await api('focus-sessions/stats', { query: { period } });
    $('fm-total').textContent = t('focus.fmTotal', { time: minutes(data.total_minutes), n: data.sessions });
    $('fm-stats').replaceChildren(...(data.by_task.length
      ? data.by_task.map((r) => el('li', { class: 'list-row' }, el('span', { class: 'grow', text: r.title }), el('strong', { text: minutes(r.minutes) })))
      : [el('li', {}, empty(t('focus.fmEmpty'), 'clock'))]));
  } catch (error) { $('fm-stats').replaceChildren(failed(error)); }
}

async function finish() {
  if (!session) return;
  const done = await api(`focus-sessions/${session.id}/finish`, { method: 'POST' });
  setSession(null);
  toast(t('focus.fmDone', { time: minutes(done.actual_min) }), 'info', 'stars');
  loadStats();
}

async function init() {
  if (loaded) return;
  loaded = true;
  await loadTasks();
  const open = await api('focus-sessions/');
  setSession(open.find((s) => s.status !== 'finished') || null);
  loadStats();
}

$('fm-start').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  busy(form, async () => {
    const v = formValues(form);
    if (!v.task_id) throw new Error(t('focus.fmChooseTask'));
    setSession(await api('focus-sessions/', { method: 'POST', body: { task_id: Number(v.task_id), planned_min: Number(v.planned_min || 50) } }));
  });
});
$('fm-pause').addEventListener('click', async () => {
  try { setSession(await api(`focus-sessions/${session.id}/pause`, { method: 'POST' })); } catch (error) { toast(error.message, 'error'); }
});
$('fm-finish').addEventListener('click', () => finish().catch((error) => toast(error.message, 'error')));
document.querySelectorAll('[data-fm-period]').forEach((b) => b.addEventListener('click', () => {
  period = b.dataset.fmPeriod;
  document.querySelectorAll('[data-fm-period]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
  loadStats();
}));
tabs((name) => { if (name === 'concentration') init(); });
