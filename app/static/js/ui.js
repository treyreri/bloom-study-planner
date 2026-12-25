// Small UI helpers shared by all pages (the old lib/bloom.js + components/ui.jsx): dates, plurals,
// toasts, confetti, heart checkbox, flower. Texts come from static/locales via i18n.js.
import { locale, t, tNodes } from './i18n.js';

export { locale, t, tNodes };

export const ICONS = '/static/img/pixel-icons/';
export const iconUrl = (name) => `${ICONS}${name}.svg`;

export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (key === 'style') node.style.cssText = value;
    else if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? '' : value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

export function icon(name, label = '') {
  return el('img', { class: 'pixel', 'data-pixel': name, src: iconUrl(name), alt: label, width: 24, height: 24, draggable: 'false', 'aria-hidden': label ? null : 'true' });
}

export function sprite(src, size, label = '') {
  return el('img', { class: `sprite sprite-${size}`, src, alt: label, width: size, height: size, draggable: 'false', 'aria-hidden': label ? null : 'true' });
}

export const flowerSrc = (code, stage) => `/static/img/flowers/${code}/${stage}.svg`;

/** Priority: the old pixel icon (low bloom, mid tulip, high rose) and the localized name. */
export const PRIORITY_ICON = { low: 'bloom', mid: 'tulip', high: 'rose' };
export const priorityText = (priority) => t(`priority.${priority}`);
export const PRIORITY = Object.fromEntries(['low', 'mid', 'high'].map((p) => [p, { get label() { return priorityText(p); }, icon: PRIORITY_ICON[p] }]));

export function flowerHead(code, size = 16) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('class', `sprite sprite-${size}`);
  svg.setAttribute('width', size);
  svg.setAttribute('height', size);
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('viewBox', '-1 -1 11 11');
  svg.setAttribute('shape-rendering', 'crispEdges');
  const use = document.createElementNS(ns, 'use');
  use.setAttribute('href', `/static/img/flowers/sprite.svg#flower-${code}-head`);
  svg.append(use);
  return svg;
}

export function priorityBadge(priority) {
  const key = PRIORITY_ICON[priority] ? priority : 'mid';
  const label = t('priority.title', { label: priorityText(key) });
  // spec 6.6: a meaningful picture is one role="img" with an aria-label (the icon inside is decorative)
  return el('span', { class: 'badge' + (key === 'high' ? ' high' : ''), title: label, role: 'img', 'aria-label': label },
    icon(PRIORITY_ICON[key]), ' ', priorityText(key));
}

/** API stage codes (sprout/stem/bud/bloom) → the old locale keys (seedling/stem/bud/bouquet). */
const STAGE_KEYS = { sprout: 'seedling', stem: 'stem', bud: 'bud', bloom: 'bouquet', seedling: 'seedling', bouquet: 'bouquet' };
export const stageLabel = (stage) => t(`stages.${STAGE_KEYS[stage] || stage}`);
export const STAGE_LABEL = new Proxy({}, { get: (_, stage) => stageLabel(stage) });

// ---------- dates ----------------------------------------------------------

const pad = (n) => String(n).padStart(2, '0');
export const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
export function parseDate(value) { const [y, m, d] = value.split('-').map(Number); return new Date(y, m - 1, d); }
/** "Today" in the server's TIME_ZONE (body[data-today]), not the browser's. */
export function today() { return parseDate(document.body.dataset.today || iso(new Date())); }
export function addDays(date, days) { const d = new Date(date); d.setDate(d.getDate() + days); return d; }
export function monday(date) { return addDays(date, -((date.getDay() + 6) % 7)); }
export function formatDate(value, options = { day: 'numeric', month: 'long' }) {
  const date = typeof value === 'string' ? parseDate(value) : value;
  return date.toLocaleDateString(locale(), options);
}
export const MONTHS = t('months');
export const monthName = (month) => MONTHS[month - 1];
/** daysWord(5) → 'дней' / 'days' */
export const daysWord = (n) => t('common.days', { count: n });
export function minutesText(minutes) {
  const h = Math.floor(minutes / 60), m = minutes % 60;
  if (!h) return t('common.minutes', { m });
  return m ? t('common.hoursMinutes', { h, m }) : t('common.hours', { h });
}

/** plural(5, ['день', 'дня', 'дней']) → 'дней' (Russian forms; English uses forms[0] / forms[2]) */
export function plural(n, forms) {
  if (document.documentElement.lang === 'en') return n === 1 ? forms[0] : forms[2];
  const a = Math.abs(n) % 100;
  const b = a % 10;
  if (a > 10 && a < 20) return forms[2];
  if (b > 1 && b < 5) return forms[1];
  if (b === 1) return forms[0];
  return forms[2];
}

// ---------- feedback -------------------------------------------------------

export function toast(message, type = 'info', iconName = null, duration = null) {
  let box = document.querySelector('.toasts');
  if (!box) {
    box = el('div', { class: 'toasts', role: 'status', 'aria-live': 'polite' });
    document.body.append(box);
  }
  const item = el('div', { class: 'toast' + (type === 'error' ? ' error' : '') }, iconName ? [icon(iconName), ' '] : null, message);
  box.append(item);
  setTimeout(() => item.remove(), duration || (type === 'error' ? 5000 : 2600));
}

/** 'auto' instead of smooth scrolling when the system asks for reduced motion (spec 6.6). */
export const scrollBehavior = () => (window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth');

export function confetti() {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const hearts = ['heart', 'stars', 'bloom', 'heart', 'tulip'];
  for (let i = 0; i < 36; i++) {
    const piece = el('img', { class: 'confetti-heart pixel', 'aria-hidden': 'true', alt: '', src: iconUrl(hearts[i % hearts.length]) });
    piece.style.cssText = `left:${Math.random() * 100}vw;animation-duration:${2 + Math.random() * 2}s;` +
      `animation-delay:${Math.random() * 0.6}s;font-size:${16 + Math.random() * 16}px`;
    document.body.append(piece);
    setTimeout(() => piece.remove(), 5000);
  }
}

export function celebrateIfAllDone(tasks) {
  if (tasks.length && tasks.every((t) => t.is_done)) {
    confetti();
    toast(t('common.allDone'), 'info', 'bouquet');
  }
}

/** Form → object; empty strings become null. */
export function formValues(form) {
  const values = {};
  for (const [key, value] of new FormData(form).entries()) {
    if (value instanceof File) continue;
    values[key] = value === '' ? null : value;
  }
  return values;
}

export function showError(form, error) {
  const box = form.querySelector('.form-error');
  if (box) box.textContent = error ? error.message : '';
}

/** Disables the submit button while work() runs; shows its error in the form. */
export async function busy(form, work) {
  const button = form.querySelector('[type="submit"]');
  if (button) button.disabled = true;
  showError(form, null);
  try {
    return await work();
  } catch (error) {
    showError(form, error);
    return undefined;
  } finally {
    if (button) button.disabled = false;
  }
}

export function loading(text = null) {
  return el('p', { class: 'loading' }, text || t('common.loading'), ' ', icon('seedling'));
}

/**
 * Empty state as in the old app: a big pixel icon + text. Old pages pass an original icon name
 * (cloud, watering…); new spec sections may pass a pixel sprite name (penguin, pearl-shell…).
 */
const SPRITES = new Set(['penguin', 'pearl-shell', 'opal-shell', 'gamepad', 'star-jar', 'crystal-heart', 'dolphin', 'water-lily', 'gummy-bear', 'moon-star', 'goals', 'wishlist', 'braindump', 'valley', 'photo-frame', 'memory-tree']);
export function empty(text, iconName = 'cloud') {
  const art = SPRITES.has(iconName) ? sprite(`/static/img/pixel/${iconName}.svg`, 64) : icon(iconName);
  return el('div', { class: 'empty-state' }, el('span', { class: 'icon', 'aria-hidden': 'true' }, art), text);
}

export function failed(error) {
  return el('p', { class: 'form-error', role: 'alert', text: t('common.failed', { message: error.message }) });
}

// ---------- pixel heart checkbox ------------------------------------------

const HEART = ['.XX...XX.', 'XXXX.XXXX', 'XXXXXXXXX', 'XXXXXXXXX', '.XXXXXXX.', '..XXXXX..', '...XXX...', '....X....'];
const isPixel = (x, y) => HEART[y] && HEART[y][x] === 'X';
const pixelPath = (test) => {
  let d = '';
  HEART.forEach((row, y) => [...row].forEach((_, x) => { if (test(x, y)) d += `M${x} ${y}h1v1h-1z`; }));
  return d;
};
const OUTLINE = pixelPath((x, y) => isPixel(x, y) && (!isPixel(x - 1, y) || !isPixel(x + 1, y) || !isPixel(x, y - 1) || !isPixel(x, y + 1)));
const FILLED = pixelPath(isPixel);

export function heartSvg(filled) {
  const path = filled
    ? `<path d="${FILLED}" class="fill"/><path d="M2 1h1v1h-1z" fill="#fff" fill-opacity=".75"/>`
    : `<path d="${OUTLINE}" class="outline"/>`;
  const wrap = document.createElement('span');
  wrap.innerHTML = `<svg class="pixel-check" shape-rendering="crispEdges" viewBox="0 0 9 8" aria-hidden="true">${path}</svg>`;
  return wrap.firstChild;
}

/** A heart that works as a checkbox. onToggle(next) returns a Promise; on failure the heart goes back. */
export function heartButton({ checked, label, onToggle, disabled = false }) {
  let value = Boolean(checked);
  const button = el('button', { type: 'button', class: 'heart-check', role: 'checkbox', 'aria-checked': String(value), 'aria-label': label, title: label, disabled });
  const draw = (pulse) => {
    button.replaceChildren(heartSvg(value));
    button.setAttribute('aria-checked', String(value));
    button.classList.toggle('pulse', pulse && value);
  };
  draw(false);
  button.addEventListener('click', async () => {
    value = !value;
    draw(true);
    button.disabled = true;
    try {
      await onToggle(value);
    } catch (error) {
      value = !value;
      draw(false);
      toast(error.message, 'error');
    } finally {
      button.disabled = false;
    }
  });
  return button;
}

/** Two clicks: the first one shows confirmText (default «Точно?»), the second runs action. */
export function confirmButton(attrs, content, action, confirmText = null) {
  let armed = false;
  let timer;
  const button = el('button', { type: 'button', ...attrs }, content);
  button.addEventListener('click', async () => {
    if (!armed) {
      armed = true;
      button.dataset.armed = 'true';
      button.replaceChildren(confirmText || t('common.confirm'));
      timer = setTimeout(() => { armed = false; button.dataset.armed = 'false'; button.replaceChildren(content); }, 3000);
      return;
    }
    clearTimeout(timer);
    button.disabled = true;
    try { await action(); } catch (error) { toast(error.message, 'error'); button.disabled = false; }
  });
  return button;
}

// ---------- flower of the month -------------------------------------------

/**
 * Flower in a pot + vine progress (garden = MonthGarden from the API).
 * When previousStage differs, the sprite plays the 4-step growth animation.
 */
export function flowerBlock(garden, previousStage = null) {
  const label = stageLabel(garden.stage);
  const grow = previousStage && previousStage !== garden.stage;
  const src = garden.sprite || flowerSrc(garden.flower || 'sakura', garden.stage);
  const pot = el('div', { class: 'pot' + (grow ? ' grow' : ''), role: 'img', 'aria-label': t('flower.label', { stage: label }) }, sprite(src, 96));
  const wrap = el('div', { 'data-stage': garden.stage });
  wrap.append(
    el('div', { class: 'flower' }, pot,
      el('strong', { text: label[0].toUpperCase() + label.slice(1) }),
      el('span', { class: 'muted small', text: t('flower.tasks', { done: garden.done, total: garden.total }) })),
    el('div', { class: 'vine', role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-valuenow': String(garden.percent), 'aria-label': t('flower.progress') },
      el('div', { class: 'vine-fill', style: `width:${garden.percent}%` })),
    el('div', { class: 'small muted', style: 'text-align:center' }, el('span', { class: 'num', text: `${garden.percent}%` }), ` ${t('flower.done')}`),
  );
  return wrap;
}

/** Re-draws a flower block in container, animating if the stage changed. */
export function renderFlower(container, garden) {
  const old = container.querySelector('[data-stage]');
  container.replaceChildren(flowerBlock(garden, old ? old.dataset.stage : null));
}

/** Habit icons: stored emoji → original pixel icon (same mapping as the old app). */
export const HABIT_ICONS = {
  '🌷': 'tulip', '💧': 'drop', '🏃‍♀️': 'shoe', '📖': 'books', '🇫🇷': 'flag',
  '🧘‍♀️': 'lotus', '🍎': 'apple', '😴': 'sleep', '✍️': 'edit',
};
export const HABIT_LABELS = t('habits.icons');
export function habitIcon(value) {
  return Object.hasOwn(HABIT_ICONS, value) ? icon(HABIT_ICONS[value]) : document.createTextNode(value);
}
