// Starlight Valley map: streak, open territories and silhouettes of closed ones (spec 3.24, 6.7).
import { api } from './api.js';
import { el, failed, formatDate, t as tr, today } from './ui.js';

const $ = (id) => document.getElementById(id);
const SEEN_KEY = 'mooni-valley-seen';

function drawStreak(s) {
  $('streak-current').textContent = String(s.current);
  $('streak-label').textContent = tr('valley.streakLabel', { count: s.current });
  $('streak-best').textContent = tr('valley.best', { count: s.best });
  let next = '';
  if (!s.valley_open && s.next) next = tr('valley.untilValley', { count: s.next.days_left });
  else if (s.next) next = tr('valley.untilNext', { count: s.next.days_left, title: s.next.title });
  else next = tr('valley.allOpen');
  if (s.valley_open && s.current === 0) next = tr('valley.waiting', { next });
  $('streak-next').textContent = next;
  const now = today();
  const active = new Set(s.days_this_month);
  const days = [];
  for (let d = 1; d <= now.getDate(); d++) {
    const date = new Date(now.getFullYear(), now.getMonth(), d);
    const key = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
    const on = active.has(key);
    days.push(el('li', { class: on ? 'on' : '', title: `${formatDate(date)}${on ? tr('valley.dayCounted') : ''}` },
      el('span', { class: 'visually-hidden', text: tr(on ? 'valley.dayActive' : 'valley.dayInactive', { date: formatDate(date) }) })));
  }
  $('streak-month').replaceChildren(...days);
}

function territoryNode(t) {
  const style = `left:${t.map_x}%;top:${t.map_y}%`;
  if (!t.unlocked) {
    return el('div', { class: 'valley-island locked', style, role: 'img', 'aria-label': t.aria_label, title: t.hint },
      el('span', { class: 'valley-silhouette', text: String(t.threshold ?? '?') }),
      el('span', { class: 'island-label', text: t.title }),
      el('span', { class: 'island-hint', text: tr('valley.dayN', { n: t.threshold }) }));
  }
  return el('a', { class: 'valley-island open', style, href: `/valley/${t.id}/`, 'aria-label': tr('valley.exploreItem', { title: t.title }) },
    el('img', { class: 'sprite', src: t.background, alt: '', width: 128, height: 72 }),
    el('span', { class: 'island-label', text: t.title }));
}

function celebrate(map) {
  const opened = map.territories.filter((t) => t.unlocked);
  let seen;
  try { seen = JSON.parse(localStorage.getItem(SEEN_KEY) || '[]'); } catch { seen = []; }
  const fresh = opened.filter((t) => !seen.includes(t.code));
  localStorage.setItem(SEEN_KEY, JSON.stringify(opened.map((t) => t.code)));
  if (!fresh.length) return;
  const t = fresh[fresh.length - 1];
  $('celebration-title').textContent = t.title;
  $('celebration-text').textContent = fresh.length > 1 ? tr('valley.newCount', { n: fresh.length, text: t.description }) : t.description;
  $('celebration-go').href = `/valley/${t.id}/`;
  const box = $('valley-celebration');
  box.hidden = false;
  if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    for (let i = 0; i < 30; i++) {
      box.append(el('span', { class: 'star-confetti', 'aria-hidden': 'true',
        style: `left:${Math.random() * 100}%;animation-delay:${(Math.random() * 1.2).toFixed(2)}s;animation-duration:${(2.2 + Math.random() * 2).toFixed(2)}s` }));
    }
  }
  $('celebration-close').focus();
  const close = () => { box.hidden = true; box.querySelectorAll('.star-confetti').forEach((n) => n.remove()); };
  $('celebration-close').onclick = close;
  box.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
}

async function load() {
  try {
    const [streak, worlds] = await Promise.all([api('activity/streak'), api('game-worlds/')]);
    drawStreak(streak);
    if (!worlds.length) { $('valley-map').replaceChildren(el('p', { class: 'muted', text: tr('valley.notSet') })); return; }
    const map = await api(`game-worlds/${worlds[0].id}`);
    const scene = el('div', { class: 'valley-sky' + (map.unlocked ? '' : ' closed') },
      ...Array.from({ length: 18 }, (_, i) => el('span', { class: 'valley-star', 'aria-hidden': 'true', style: `left:${(i * 37) % 97}%;top:${(i * 23) % 60}%;animation-delay:${(i % 6) * 0.4}s` })),
      ...map.territories.map(territoryNode));
    if (!map.unlocked) {
      scene.append(el('div', { class: 'valley-closed-note' }, el('strong', { text: 'Starlight Valley' }),
        el('span', { text: streak.next ? tr('valley.untilValley', { count: streak.next.days_left }) : '' })));
    }
    $('valley-map').replaceChildren(scene);
    celebrate(map);
  } catch (error) { $('valley-map').replaceChildren(failed(error)); }
}

load();
