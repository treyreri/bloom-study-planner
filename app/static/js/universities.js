// Universities (§3.10): one card per application, nearest not-submitted first, own checklist inside.
// Ticks mean «document ready»; only the «Заявка подана» button records the submission.
import { api } from './api.js';
import { busy, confirmButton, el, empty, failed, formValues, formatDate, heartButton, icon, locale, t, toast, scrollBehavior } from './ui.js';
import { progressBar } from './goals.js';

const $ = (id) => document.getElementById(id);
const SITE_TZ = $('apps-page').dataset.tz;
const MY_TZ = Intl.DateTimeFormat().resolvedOptions().timeZone;
let filter = 'open';
let apps = [];
let selected = null;

if (Intl.supportedValuesOf) {
  $('tz-list').replaceChildren(...Intl.supportedValuesOf('timeZone').map((zone) => el('option', { value: zone })));
}

const longDate = (d) => formatDate(d, { day: 'numeric', month: 'long', year: 'numeric' });
const titleOf = (a) => [a.university, a.program].filter(Boolean).join(' · ');

/** «15 января 2027 · 23:59 America/New_York · у вас: 16 января, 09:59» (time only when the university gave one). */
function deadlineText(a) {
  if (!a.deadline_at) return t('apps.dateOnly', { date: longDate(a.deadline_date), tz: a.timezone });
  const theirs = t('apps.theirTime', { date: longDate(a.deadline_date), time: a.deadline_time.slice(0, 5), tz: a.timezone });
  if (MY_TZ === a.timezone) return theirs;
  const mine = new Date(a.deadline_at).toLocaleString(locale(), { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
  return `${theirs} · ${t('apps.yourTime', { time: mine })}`;
}

function badges(a) {
  if (a.submitted_at) return el('span', { class: 'badge' }, icon('mail'), ' ', t('apps.submittedOn', { date: formatDate(a.submitted_at.slice(0, 10)) }));
  if (a.is_overdue) return el('span', { class: 'badge high', text: t('apps.overdue') });
  return null;
}

function card(a) {
  return el('button', { type: 'button', class: 'goal-card', style: 'width:100%;text-align:left;font:inherit', 'aria-pressed': String(selected === a.id), onclick: () => { selected = a.id; drawDetail(); } },
    el('div', { class: 'goal-card-head' }, el('h3', { text: titleOf(a) }), el('strong', { text: t('apps.readyOf', { ready: a.ready_count, total: a.total }) })),
    a.round ? el('div', { class: 'small', text: a.round }) : null,
    el('div', { class: 'small muted', text: deadlineText(a) }),
    progressBar(a.total ? Math.round((a.ready_count * 100) / a.total) : 0, t('apps.readyLabel', { title: titleOf(a) })),
    badges(a));
}

async function load() {
  const box = $('app-list');
  try {
    apps = await api('applications/');
    const shown = apps.filter((a) => (filter === 'submitted') === Boolean(a.submitted_at));
    box.replaceChildren(...(shown.length ? shown.map(card) : [empty(t(filter === 'submitted' ? 'apps.emptySubmitted' : 'apps.empty'), 'books')]));
    drawDetail();
  } catch (error) { box.replaceChildren(failed(error)); }
}

// ---------- one application ----------
function docRow(app, doc, index, count) {
  const url = `applications/${app.id}/documents/${doc.id}`;
  const title = el('button', { type: 'button', class: 'grow link-like', style: 'text-align:left;background:none;border:0;font:inherit;color:inherit;cursor:text', text: doc.title, title: t('apps.rename') });
  title.addEventListener('click', () => {
    const input = el('input', { class: 'input grow', type: 'text', value: doc.title, maxlength: 200, 'aria-label': t('apps.rename') });
    const save = async () => {
      const value = input.value.trim();
      if (value && value !== doc.title) await api(url, { method: 'PATCH', body: { title: value } });
      load();
    };
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') save(); if (e.key === 'Escape') load(); });
    input.addEventListener('blur', save);
    title.replaceWith(input);
    input.focus();
  });
  const move = (delta, label, arrow) => el('button', { type: 'button', class: 'icon-btn', 'aria-label': label, disabled: index + delta < 0 || index + delta >= count ? '' : null,
    onclick: async () => { await api(url, { method: 'PATCH', body: { position: index + delta } }); load(); } }, arrow);
  return el('li', {},
    heartButton({ checked: doc.ready, label: t('apps.readyDoc', { title: doc.title }), onToggle: async (ready) => { await api(url, { method: 'PATCH', body: { ready } }); load(); } }),
    title,
    move(-1, t('apps.up'), '↑'), move(1, t('apps.down'), '↓'),
    confirmButton({ class: 'icon-btn delete', 'aria-label': t('common.deleteItem', { name: doc.title }) }, icon('close'), async () => { await api(url, { method: 'DELETE' }); load(); }));
}

async function drawDetail() {
  const app = apps.find((a) => a.id === selected);
  $('app-detail').hidden = !app;
  if (!app) return;
  $('app-detail-title').textContent = titleOf(app);
  $('app-detail-meta').replaceChildren(...[app.round, deadlineText(app)].filter(Boolean).join(' · '),
    ...(app.portal_url ? [' · ', el('a', { href: app.portal_url, target: '_blank', rel: 'noopener', text: t('apps.portalLink') })] : []));
  $('app-detail-count').textContent = t('apps.readyOf', { ready: app.ready_count, total: app.total });
  $('app-detail-bar').replaceChildren(progressBar(app.total ? Math.round((app.ready_count * 100) / app.total) : 0, t('apps.readyLabel', { title: titleOf(app) })));
  const docs = await api(`applications/${app.id}/documents/`);
  $('doc-list').replaceChildren(...(docs.length ? docs.map((d, i) => docRow(app, d, i, docs.length))
    : [el('li', {}, el('button', { type: 'button', class: 'btn ghost', text: t('apps.addDocFirst'), onclick: () => $('doc-title').focus() }))]));
  const others = apps.filter((a) => a.id !== app.id);
  $('copy-row').hidden = !others.length;
  $('copy-from').replaceChildren(...others.map((a) => el('option', { value: a.id, text: titleOf(a) })));
  $('submit-btn').textContent = t(app.submitted_at ? 'apps.unsubmit' : 'apps.submit');
}

$('doc-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const title = $('doc-title').value.trim();
  $('doc-error').textContent = '';
  if (!title) { $('doc-error').textContent = t('apps.docRequired'); return; }
  try {
    await api(`applications/${selected}/documents/`, { method: 'POST', body: { title } });
    $('doc-title').value = '';
    await load();
    $('doc-title').focus();
  } catch (error) { $('doc-error').textContent = error.message; }
});

$('copy-btn').addEventListener('click', async () => {
  try {
    await api(`applications/${selected}/documents/copy`, { method: 'POST', body: { from_application_id: Number($('copy-from').value) } });
    toast(t('apps.copied'), 'info', 'heart');
    load();
  } catch (error) { toast(error.message, 'error'); }
});

$('submit-btn').addEventListener('click', async () => {
  const app = apps.find((a) => a.id === selected);
  await api(`applications/${app.id}`, { method: 'PATCH', body: { submitted: !app.submitted_at } });
  if (!app.submitted_at) toast(t('apps.submittedToast'), 'info', 'stars');
  load();
});

$('app-delete-slot').replaceWith(confirmButton({ class: 'btn ghost' }, t('apps.delete'), async () => {
  await api(`applications/${selected}`, { method: 'DELETE' });
  selected = null;
  load();
}));

$('app-form').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  busy(form, async () => {
    const v = formValues(form);
    if (!v.university || !v.deadline_date) throw new Error(t('apps.required'));
    const app = await api('applications/', { method: 'POST', body: {
      university: v.university, program: v.program || '', round: v.round || '', deadline_date: v.deadline_date,
      deadline_time: v.deadline_time, timezone: v.timezone || SITE_TZ, portal_url: v.portal_url || '', notes: v.notes || '',
    } });
    form.reset();
    $('app-tz').value = SITE_TZ;
    selected = app.id;
    filter = 'open';
    document.querySelectorAll('[data-filter]').forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.filter === 'open')));
    await load();
    $('app-detail').scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
  });
});

document.querySelectorAll('[data-filter]').forEach((b) => b.addEventListener('click', () => {
  filter = b.dataset.filter;
  document.querySelectorAll('[data-filter]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
  load();
}));
load();
