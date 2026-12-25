// Shared practice mode (§3.11, §3.12): one card at a time, «3 из 12», «Показать ответ»,
// then «Помню» / «Ещё раз»; at the end a round of only the «Ещё раз» cards.
// The server keeps the order and the position, so «Продолжить» works from any device.
import { api } from './api.js';
import { confirmButton, el, empty, failed, icon, t, toast, scrollBehavior } from './ui.js';

/** Inline rename: the title turns into an input; Enter saves, Escape cancels. */
export function renamable(tag, value, label, save) {
  const node = el(tag, { style: 'margin:0;cursor:text', title: label, tabindex: 0, text: value });
  const start = () => {
    const input = el('input', { class: 'input', type: 'text', value, maxlength: 100, 'aria-label': label });
    let closed = false;
    const done = async (commit) => {
      if (closed) return;
      closed = true;
      const title = input.value.trim();
      if (commit && title && title !== value) {
        try { await save(title); return; } catch (error) { toast(error.message, 'error'); }
      }
      input.replaceWith(node);
    };
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') done(true); if (e.key === 'Escape') done(false); });
    input.addEventListener('blur', () => done(true));
    node.replaceWith(input);
    input.focus();
  };
  node.addEventListener('click', start);
  node.addEventListener('keydown', (e) => { if (e.key === 'Enter') start(); });
  return node;
}

/** Delete in two clicks; a non-empty folder says how many cards go with it. */
export function deleteWithCount(label, count, url, after) {
  return confirmButton(
    { class: 'icon-btn delete', title: t('common.delete'), 'aria-label': t('common.deleteItem', { name: label }) },
    icon('close'),
    async () => { await api(url, { method: 'DELETE' }); toast(t('common.deleted')); await after(); },
    count ? t('practice.deleteWith', { cards: t('practice.cards', { count }) }) : null,
  );
}

const block = (label, ...content) => el('div', { style: 'margin-top:10px' },
  el('div', { class: 'small muted', text: label }), ...content);

/** Code keeps its indentation, is shown as text and scrolls inside its own block. */
export const codeBlock = (code) => el('pre', { class: 'panel scroll-x', dir: 'ltr', style: 'white-space:pre;font-family:ui-monospace,Consolas,monospace;font-size:.9rem;margin:4px 0 0;padding:10px 12px' }, el('code', { text: code }));

const text = (value) => el('p', { class: 'entry-text', dir: 'auto', style: 'margin:2px 0 0;font-size:1rem', text: value });

/** The optional parts of a term card or a word; empty blocks are not shown. */
export function cardDetails(card) {
  const parts = [];
  if (card.pronunciation) parts.push(block(t('lang.pronunciation'), text(card.pronunciation)));
  if (card.usage) parts.push(block(t('terms.usage'), text(card.usage)));
  if (card.code) parts.push(block(t('terms.code'), codeBlock(card.code)));
  if (card.contrast) parts.push(block(t('terms.contrast'), text(card.contrast)));
  if (card.notes) parts.push(block(t('lang.notes'), text(card.notes)));
  if (card.examples?.length) {
    parts.push(block(t('lang.examples'), el('ul', { class: 'list' }, ...card.examples.map((ex) => el('li', { style: 'display:block' },
      el('div', { dir: 'auto', text: ex.sentence }),
      ex.translation ? el('div', { class: 'small muted', dir: 'auto', text: ex.translation }) : null)))));
  }
  if (card.url) parts.push(block(t('terms.url'), el('a', { href: card.url, target: '_blank', rel: 'noopener noreferrer', dir: 'auto', style: 'overflow-wrap:anywhere', text: card.url })));
  return parts;
}

/**
 * Opens practice in `box` (a hidden <section class="card">).
 * start: body for POST /practice/ ({topic_id} or {language_id, direction}).
 * title: what is practised; onClose: called after «Закрыть».
 */
export async function openPractice(box, start, { title, onClose }) {
  box.hidden = false;
  box.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
  const close = () => { box.hidden = true; box.replaceChildren(); onClose?.(); };
  const head = el('div', { class: 'panel-head' },
    el('h2', { text: t('practice.title', { title }) }),
    el('button', { type: 'button', class: 'btn ghost small', onclick: close, text: t('common.close') }));
  const body = el('div', { 'aria-live': 'polite' });
  box.replaceChildren(head, body);

  async function send(path, payload) {
    try { return await api(path, { method: 'POST', body: payload }); } catch (error) { body.replaceChildren(failed(error)); return null; }
  }

  function finished(state) {
    body.replaceChildren(
      empty(state.total ? t('practice.done') : t('practice.noCards'), 'stars'),
      el('div', { class: 'dialog-actions', style: 'justify-content:center' },
        state.total || state.retry_round ? el('button', { type: 'button', class: 'btn', text: t('practice.restart'), onclick: () => begin(true) }) : null,
        el('button', { type: 'button', class: 'btn ghost', text: t('common.close'), onclick: close })));
  }

  function show(state) {
    if (state.finished) { finished(state); return; }
    const card = state.card;
    const answer = el('div', { hidden: true, style: 'margin-top:12px;border-top:2px dashed var(--border);padding-top:10px' },
      el('p', { class: 'entry-text', dir: 'auto', style: 'margin:0;font-size:1.25rem', text: card.back }),
      ...cardDetails(card));
    const reply = async (result) => {
      actions.querySelectorAll('button').forEach((b) => { b.disabled = true; });
      const next = await send(`practice/${state.id}/answer`, { card_id: card.id, result });
      if (next) show(next);
    };
    const actions = el('div', { class: 'dialog-actions', style: 'justify-content:flex-start' },
      el('button', { type: 'button', class: 'btn', text: t('practice.show'), onclick: () => {
        answer.hidden = false;
        actions.replaceChildren(
          el('button', { type: 'button', class: 'btn', onclick: () => reply('remember') }, icon('heart'), ' ', t('practice.remember')),
          el('button', { type: 'button', class: 'btn ghost', onclick: () => reply('retry') }, t('practice.again')));
        actions.querySelector('button').focus();
      } }));
    body.replaceChildren(
      el('div', { class: 'panel-head' },
        el('strong', { class: 'num', text: t('practice.counter', { n: state.position, total: state.total }) }),
        state.retry_round ? el('span', { class: 'badge', text: t('practice.retryRound') }) : null),
      el('h3', { dir: 'auto', style: 'font-size:1.6rem;margin:8px 0 0;overflow-wrap:anywhere', text: card.front }),
      answer, actions);
    actions.querySelector('button').focus();
  }

  async function begin(restart) {
    const state = await send('practice/', { ...start, restart });
    if (!state) return;
    if (state.resumed && !state.finished && (state.position > 1 || state.retry_round)) {
      body.replaceChildren(
        el('p', { text: t('practice.resumeAt', { n: state.position, total: state.total }) }),
        el('div', { class: 'dialog-actions', style: 'justify-content:flex-start' },
          el('button', { type: 'button', class: 'btn', text: t('practice.continue'), onclick: () => show(state) }),
          el('button', { type: 'button', class: 'btn ghost', text: t('practice.restart'), onclick: () => begin(true) })));
      return;
    }
    show(state);
  }

  await begin(false);
}
