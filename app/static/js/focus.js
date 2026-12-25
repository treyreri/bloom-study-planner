// Study timer (pomodoro): work/break phases, saves finished sessions, statistics with a Chart.js doughnut.
import { api } from './api.js';
import { confirmButton, el, empty, failed, icon, locale, minutesText, t as tr, toast } from './ui.js';
import { fillSelects, subjects } from './tasks.js';

const $ = (id) => document.getElementById(id);
const CIRCLE = 2 * Math.PI * 52;
const DEMO_SECONDS = 10;
const settings = $('timer-settings');
const t = { phase: 'work', total: 1500, remaining: 1500, endsAt: null, tick: null, startedAt: null };
let period = 'week';
let chart = null;
let subjectList = [];

const clamp = (n, min, max) => Math.min(max, Math.max(min, Math.round(n)));
const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
const isDemo = () => settings.elements.demo.checked;
const workMinutes = () => clamp(Number(settings.elements.work.value) || 25, 1, 180);
const breakMinutes = () => clamp(Number(settings.elements.break.value) || 5, 1, 60);

function beep() {
  try {
    const audio = new (window.AudioContext || window.webkitAudioContext)();
    const osc = audio.createOscillator();
    const gain = audio.createGain();
    osc.frequency.value = 880;
    gain.gain.setValueAtTime(0.15, audio.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + 0.8);
    osc.connect(gain).connect(audio.destination);
    osc.start();
    osc.stop(audio.currentTime + 0.8);
  } catch { /* sound is optional */ }
}

function draw() {
  $('timer-time').textContent = fmt(t.remaining);
  $('timer-bar').style.strokeDashoffset = String(CIRCLE * (1 - t.remaining / t.total));
  $('timer-ring').classList.toggle('break', t.phase === 'break');
  $('break-art').hidden = t.phase !== 'break';
  $('phase-label').replaceChildren(`${tr(t.phase === 'work' ? 'focus.work' : 'focus.break')} `, icon(t.phase === 'work' ? 'tomato' : 'tea'));
  const subject = subjectList.find((s) => String(s.id) === settings.elements.subject_id.value);
  $('timer-subject').textContent = subject ? subject.name : tr('focus.noSubject');
  document.title = t.endsAt ? `${fmt(t.remaining)} · ${tr(t.phase === 'work' ? 'focus.tabWork' : 'focus.tabBreak')} · Mooni` : tr('common.pageTitle', { title: tr('focus.title') });
}

function resetPhase() {
  t.total = isDemo() ? DEMO_SECONDS : (t.phase === 'work' ? workMinutes() : breakMinutes()) * 60;
  t.remaining = t.total;
  draw();
}

function setRunning(running, label) {
  $('timer-start').textContent = label;
  for (const field of settings.elements) field.disabled = running;
}

function start() {
  if (t.endsAt) return;
  if (t.phase === 'work' && t.remaining === t.total) t.startedAt = new Date();
  t.endsAt = Date.now() + t.remaining * 1000;
  t.tick = setInterval(update, 250);
  setRunning(true, tr('focus.pause'));
  draw();
}

function pause() {
  clearInterval(t.tick);
  t.endsAt = null;
  $('timer-start').textContent = tr('focus.resume');
  draw();
}

function stop() {
  clearInterval(t.tick);
  t.endsAt = null;
  setRunning(false, tr('focus.start'));
}

function update() {
  t.remaining = Math.max(0, Math.round((t.endsAt - Date.now()) / 1000));
  draw();
  if (t.remaining === 0) finishPhase();
}

async function finishPhase() {
  stop();
  beep();
  if (t.phase === 'work') {
    await saveSession();
    t.phase = 'break';
    toast(tr('focus.finished'), 'info', 'tea');
  } else {
    t.phase = 'work';
    toast(tr('focus.breakOver'), 'info', 'tulip');
  }
  resetPhase();
}

async function saveSession() {
  try {
    const subjectId = settings.elements.subject_id.value;
    await api('pomodoro/', {
      method: 'POST',
      body: {
        subject_id: subjectId ? Number(subjectId) : null,
        duration_min: isDemo() ? 1 : workMinutes(),
        started_at: (t.startedAt || new Date()).toISOString(),
      },
    });
    loadStats();
    loadSessions();
  } catch (error) { toast(tr('focus.saveFailed', { message: error.message }), 'error'); }
}

async function loadStats() {
  try {
    const data = await api('pomodoro/stats', { query: { period } });
    $('stats-total').textContent = tr('focus.total', {
      period: tr(period === 'week' ? 'focus.week' : 'focus.month'),
      time: minutesText(data.total_minutes),
      sessions: tr('focus.sessions', { count: data.sessions }),
    });
    $('chart-wrap').hidden = !data.by_subject.length;
    if (!data.by_subject.length) {
      $('stats-list').replaceChildren(el('li', {}, empty(tr('focus.noStats'), 'tomato')));
      return;
    }
    $('stats-list').replaceChildren(...data.by_subject.map((r) => el('li', {},
      el('span', { class: 'swatch', style: `--dot:${r.color}` }), el('span', { class: 'grow', text: r.name }),
      el('span', { class: 'num', text: minutesText(r.minutes) }))));
    drawChart(data.by_subject);
  } catch (error) { $('stats-list').replaceChildren(failed(error)); }
}

function drawChart(rows) {
  if (!window.Chart) return;   // CDN not reachable: the list above still shows the numbers
  const data = {
    labels: rows.map((r) => r.name),
    datasets: [{ data: rows.map((r) => r.minutes), backgroundColor: rows.map((r) => r.color), borderWidth: 2, borderColor: '#fff' }],
  };
  if (chart) { chart.data = data; chart.update(); return; }
  chart = new window.Chart($('stats-chart'), {
    type: 'doughnut',
    data,
    options: {
      responsive: false,   // fixed 260×260 canvas: auto-sizing measured a just-shown wrapper as 0 px
      cutout: '62%',
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (ctx) => `${ctx.label}: ${minutesText(ctx.parsed)}` } } },
    },
  });
}

async function loadSessions() {
  try {
    const sessions = await api('pomodoro/');
    if (!sessions.length) { $('session-list').replaceChildren(el('li', {}, empty(tr('focus.noSessions'), 'clock'))); return; }
    $('session-list').replaceChildren(...sessions.slice(0, 8).map((s) => el('li', {},
      el('span', { class: 'swatch', style: `--dot:${s.subject ? s.subject.color : 'var(--soft-pink)'}` }),
      el('span', { class: 'grow' }, s.subject ? s.subject.name : tr('common.noSubject'),
        el('span', { class: 'small muted', text: ` · ${new Date(s.started_at).toLocaleString(locale(), { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}` })),
      el('span', { class: 'num small', text: tr('focus.minutes', { n: s.duration_min }) }),
      confirmButton({ class: 'icon-btn delete', title: tr('common.delete'), 'aria-label': tr('focus.deleteSession') }, icon('close'), async () => {
        await api(`pomodoro/${s.id}`, { method: 'DELETE' });
        loadSessions();
        loadStats();
      }))));
  } catch (error) { $('session-list').replaceChildren(failed(error)); }
}

$('timer-start').addEventListener('click', () => (t.endsAt ? pause() : start()));
$('timer-reset').addEventListener('click', () => { stop(); resetPhase(); });
$('timer-skip').addEventListener('click', () => { stop(); t.phase = t.phase === 'work' ? 'break' : 'work'; resetPhase(); });
settings.addEventListener('change', () => { if (!t.endsAt) resetPhase(); });
document.querySelectorAll('[data-period]').forEach((chip) => chip.addEventListener('click', () => {
  period = chip.dataset.period;
  document.querySelectorAll('[data-period]').forEach((c) => c.setAttribute('aria-pressed', String(c === chip)));
  loadStats();
}));

await fillSelects(settings);
try { subjectList = await subjects(); } catch { subjectList = []; }
resetPhase();
loadStats();
loadSessions();
if (new URLSearchParams(location.search).get('start') === '1') start();
