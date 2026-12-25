// Study (/study/): subjects, deadlines with countdown, weekly schedule (port of the old Study.jsx).
import { api } from './api.js';
import { busy, confirmButton, el, empty, failed, formValues, formatDate, icon, t, toast, today, scrollBehavior } from './ui.js';

const $ = (id) => document.getElementById(id);
let subjects = [];

const roomText = (room) => (room ? t('common.room', { room }) : '');
const daysLeft = (d) => Math.round((new Date(`${d.due_date}T00:00`) - today()) / 86400000);

function countdownText(days) {
  if (days < 0) return t('study.passed', { count: -days });
  if (days === 0) return t('study.today');
  return t('study.left', { count: days });
}

function deleteButton(label, url, after) {
  return confirmButton(
    { class: 'icon-btn delete', title: t('common.delete'), 'aria-label': t('common.deleteItem', { name: label }) },
    icon('close'),
    async () => { await api(url, { method: 'DELETE' }); toast(t('common.deleted')); await after(); },
  );
}

/** A form that creates items, or edits one item after startEdit(item) (subjects and deadlines). */
function editableForm(form, { endpoint, toValues, fill, afterSave }) {
  let editingId = null;
  const submit = form.querySelector('[type=submit]');
  const cancel = form.querySelector('[data-cancel]');
  const stopEdit = () => {
    editingId = null;
    form.reset();
    submit.textContent = submit.dataset.add;
    cancel.hidden = true;
    form.querySelector('.form-error').textContent = '';
  };
  cancel.addEventListener('click', stopEdit);
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    busy(form, async () => {
      const body = toValues(formValues(form));
      if (editingId) await api(`${endpoint}${editingId}`, { method: 'PATCH', body });
      else await api(endpoint, { method: 'POST', body });
      toast(t(editingId ? 'common.saved' : 'common.added'), 'info', editingId ? 'heart' : 'tulip');
      stopEdit();
      await afterSave();
    });
  });
  return (item) => {
    editingId = item.id;
    fill(form.elements, item);
    submit.textContent = t('common.save');
    cancel.hidden = false;
    form.scrollIntoView({ behavior: scrollBehavior(), block: 'center' });
    form.querySelector('input').focus();
  };
}

// ---------- subjects ----------
const editSubject = editableForm($('subject-form'), {
  endpoint: 'subjects/',
  toValues: (v) => {
    if (!v.name) throw new Error(t('study.nameRequired'));
    return { name: v.name, color: v.color, teacher: v.teacher || '', room: v.room || '' };
  },
  fill: (f, s) => { f.name.value = s.name; f.color.value = s.color; f.teacher.value = s.teacher; f.room.value = s.room; },
  afterSave: () => loadAll(),
});

function drawSubjects() {
  const list = $('subject-list');
  if (!subjects.length) {
    list.replaceChildren(el('li', {}, empty(t('study.noSubjects'), 'books')));
  } else {
    list.replaceChildren(...subjects.map((s) => el('li', {},
      el('span', { class: 'swatch', style: `--dot:${s.color}` }),
      el('div', { class: 'grow' },
        el('div', { text: s.name }),
        el('div', { class: 'small muted', text: [s.teacher, roomText(s.room)].filter(Boolean).join(' · ') })),
      el('button', { type: 'button', class: 'icon-btn', title: t('bag.items'), 'aria-label': t('bag.itemsOf', { name: s.name }), onclick: () => openItems(s) }, icon('bow')),
      el('button', { type: 'button', class: 'icon-btn', 'aria-label': t('common.editItem', { name: s.name }), onclick: () => editSubject(s) }, icon('edit')),
      deleteButton(s.name, `subjects/${s.id}`, loadAll))));
  }
  const emptyLabel = t(subjects.length ? 'study.chooseSubject' : 'study.addSubjectFirst');
  for (const select of document.querySelectorAll('[data-subject-select]')) {
    const value = select.value;
    select.replaceChildren(el('option', { value: '', text: emptyLabel }), ...subjects.map((s) => el('option', { value: s.id, text: s.name })));
    select.value = value;
  }
}

// ---------- deadlines ----------
const editDeadline = editableForm($('deadline-form'), {
  endpoint: 'deadlines/',
  toValues: (v) => {
    if (!v.subject_id) throw new Error(t('study.subjectRequired'));
    if (!v.title || !v.due_date) throw new Error(t('study.deadlineRequired'));
    return { ...v, subject_id: Number(v.subject_id) };
  },
  fill: (f, d) => { f.title.value = d.title; f.kind.value = d.kind; f.due_date.value = d.due_date; f.subject_id.value = d.subject_id; },
  afterSave: () => loadDeadlines(),
});

function upcomingLine(d) {
  const kind = t(`kindsGenitive.${d.kind}`);
  const subject = d.subject.name;
  const p = el('p', { class: 'countdown', style: 'margin:0 0 4px' });
  if (d.days_left === 0) p.append(t('study.upcomingToday', { kind, subject }));
  else {
    p.append(
      t('study.upcomingBefore', { kind, subject }),
      el('span', { class: 'num', style: 'color:var(--accent);font-weight:700', text: d.days_left }),
      t('study.upcomingAfter', { count: d.days_left, kind: t(`kinds.${d.kind}`), subject }),
    );
  }
  p.append(' ', icon(d.days_left === 0 ? 'rose' : 'tulip'));
  return p;
}

async function loadDeadlines() {
  const list = $('deadline-list');
  try {
    const [upcoming, all] = await Promise.all([api('deadlines/upcoming'), api('deadlines/')]);
    $('upcoming').replaceChildren(...upcoming.map(upcomingLine));
    if (!all.length) { list.replaceChildren(el('li', {}, empty(t('study.noDeadlines'), 'cloud'))); return; }
    list.replaceChildren(...all.map((d) => {
      const days = daysLeft(d);
      return el('li', { style: days < 0 ? 'opacity:.5' : null },
        el('span', { class: 'swatch', style: `--dot:${d.subject.color}` }),
        el('div', { class: 'grow' },
          el('div', { text: d.title }),
          el('div', { class: 'task-meta' },
            el('span', { class: 'badge' + (d.kind === 'exam' ? ' high' : ''), text: t(`kinds.${d.kind}`) }),
            el('span', { class: 'badge', text: d.subject.name }),
            el('span', { class: 'small muted', text: `${formatDate(d.due_date)} · ${countdownText(days)}` }))),
        el('button', { type: 'button', class: 'icon-btn', 'aria-label': t('common.editItem', { name: d.title }), onclick: () => editDeadline(d) }, icon('edit')),
        deleteButton(d.title, `deadlines/${d.id}`, loadDeadlines));
    }));
  } catch (error) { list.replaceChildren(failed(error)); }
}

// ---------- schedule ----------
async function loadSchedule() {
  const grid = $('week-grid');
  try {
    const slots = await api('schedule/');
    const todayIndex = (today().getDay() + 6) % 7;
    grid.replaceChildren(...t('study.weekdays').map((name, weekday) => {
      const daySlots = slots.filter((s) => s.weekday === weekday);
      return el('div', { class: 'week-day' + (weekday === todayIndex ? ' today' : '') }, el('h3', { text: name }),
        ...(daySlots.length
          ? daySlots.map((s) => {
            const room = subjects.find((x) => x.id === s.subject_id)?.room;
            // §3.4: «09:30–10:45 · Python · 204»
            const line = [`${s.start_time.slice(0, 5)}–${s.end_time.slice(0, 5)}`, s.subject.name, room].filter(Boolean).join(' · ');
            return el('div', { class: 'slot', style: `--dot:${s.subject.color}` },
              el('div', { class: 'grow slot-line', text: line }),
              deleteButton(s.subject.name, `schedule/${s.id}`, loadSchedule));
          })
          : [el('p', { class: 'small muted', style: 'text-align:center' }, `${t('study.free')} `, icon('stem'))]));
    }));
  } catch (error) { grid.replaceChildren(failed(error)); }
}

$('slot-form').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  busy(form, async () => {
    const values = formValues(form);
    if (!values.subject_id) throw new Error(t('study.subjectRequired'));
    await api('schedule/', { method: 'POST', body: { ...values, subject_id: Number(values.subject_id), weekday: Number(values.weekday) } });
    toast(t('study.slotAdded'), 'info', 'books');
    await loadSchedule();
  });
});

// ---------- things a subject needs (§3.14) ----------
const itemsDialog = $('items-dialog');
let itemsSubject = null;
itemsDialog.querySelector('[data-close]').addEventListener('click', () => itemsDialog.close());

async function drawItems() {
  const list = $('items-list');
  try {
    const items = await api(`subjects/${itemsSubject.id}/items/`);
    list.replaceChildren(...(items.length ? items.map((item) => el('li', {},
      el('span', { class: 'grow', text: item.title }),
      confirmButton({ class: 'icon-btn delete', 'aria-label': t('common.deleteItem', { name: item.title }) }, icon('close'),
        async () => { await api(`subjects/${itemsSubject.id}/items/${item.id}`, { method: 'DELETE' }); drawItems(); })))
      : [el('li', { class: 'small muted', text: t('bag.noItems') })]));
  } catch (error) { list.replaceChildren(el('li', {}, failed(error))); }
}

function openItems(subject) {
  itemsSubject = subject;
  $('items-dialog-title').textContent = t('bag.itemsOf', { name: subject.name });
  $('items-error').textContent = '';
  drawItems();
  itemsDialog.showModal();
  $('items-title').focus();
}

$('items-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const title = $('items-title').value.trim();
  $('items-error').textContent = '';
  if (!title) { $('items-error').textContent = t('bag.titleRequired'); return; }
  try {
    await api(`subjects/${itemsSubject.id}/items/`, { method: 'POST', body: { title } });
    $('items-title').value = '';
    drawItems();
  } catch (error) { $('items-error').textContent = error.message; }
});

async function loadAll() {
  try {
    subjects = await api('subjects/');
    drawSubjects();
  } catch (error) { $('subject-list').replaceChildren(failed(error)); }
  await Promise.all([loadDeadlines(), loadSchedule()]);
}

loadAll();
