// Garden: worlds with drag-and-drop decor, Memory Corner, Garden Progress, season (§3.10–3.14, 3.18).
import { api } from './api.js';
import { MONTHS, el, empty, failed, flowerHead, flowerSrc, formatDate, sprite, t, toast } from './ui.js';
import { tabs } from './tabs.js';

const $ = (id) => document.getElementById(id);
let worlds = [];
let current = null;
let inventory = [];
let season = null;
const loaded = new Set();

function decorImg(item, size = 48) {
  return sprite(item.decor.image, size, item.decor.title);
}

async function loadSeason() {
  if (season) return season;
  season = await api('seasons/current');
  $('season-line').replaceChildren(flowerHead(season.flower || 'sakura', 24), ` ${t('worlds.seasonNow', { season: t(`seasons.${season.name}`).toLowerCase() })}`);
  return season;
}

// ---- worlds -------------------------------------------------------------------------------
async function bouquetsOnHill(scene) {
  const [all, flowers] = await Promise.all([api('months/'), api('flowers/')]);
  const codes = Object.fromEntries(flowers.map((f) => [f.id, f.code]));
  const months = all.filter((m) => m.final_stage).sort((a, b) => a.year - b.year || a.month - b.month);
  const row = el('div', { class: 'scene-bouquets' }, months.slice(-6).map((m) => el('figure', {},
    sprite(flowerSrc(codes[m.flower_id] || 'sakura', m.final_stage), 48, t('worlds.bouquetOf', { month: `${MONTHS[m.month - 1]} ${m.year}` })),
    el('figcaption', { class: 'capsule-label', text: `${MONTHS[m.month - 1].slice(0, 3)} ${String(m.year).slice(2)}` }))));
  scene.append(row);
}

function makeDraggable(node, item, scene) {
  node.addEventListener('pointerdown', (event) => {
    event.preventDefault();
    node.setPointerCapture(event.pointerId);
    node.classList.add('dragging');
    const rect = scene.getBoundingClientRect();
    const move = (e) => {
      const x = Math.min(100, Math.max(0, ((e.clientX - rect.left) / rect.width) * 100));
      const y = Math.min(100, Math.max(0, ((e.clientY - rect.top) / rect.height) * 100));
      node.style.left = `${x}%`;
      node.style.top = `${y}%`;
      node.dataset.x = Math.round(x);
      node.dataset.y = Math.round(y);
    };
    const up = async () => {
      node.removeEventListener('pointermove', move);
      node.classList.remove('dragging');
      if (node.dataset.x === undefined) {
        if (item.decor.code === 'dolphin') { node.classList.remove('jump'); void node.offsetWidth; node.classList.add('jump'); }
        return;
      }
      try {
        await api(`decor/${item.id}/place`, { method: 'PATCH', body: { world_id: current.id, pos_x: Number(node.dataset.x), pos_y: Number(node.dataset.y) } });
      } catch (error) { toast(error.message, 'error'); }
      delete node.dataset.x;
    };
    node.addEventListener('pointermove', move);
    node.addEventListener('pointerup', up, { once: true });
  });
  node.addEventListener('keydown', async (e) => {
    const step = { ArrowLeft: [-3, 0], ArrowRight: [3, 0], ArrowUp: [0, -3], ArrowDown: [0, 3] }[e.key];
    if (!step) return;
    e.preventDefault();
    item.pos_x = Math.min(100, Math.max(0, item.pos_x + step[0]));
    item.pos_y = Math.min(100, Math.max(0, item.pos_y + step[1]));
    node.style.left = `${item.pos_x}%`;
    node.style.top = `${item.pos_y}%`;
    await api(`decor/${item.id}/place`, { method: 'PATCH', body: { world_id: current.id, pos_x: item.pos_x, pos_y: item.pos_y } });
  });
}

async function drawWorld() {
  const box = $('world-scene');
  $('world-tabs').replaceChildren(...worlds.map((w) => el('button', {
    type: 'button', class: 'chip' + (w.unlocked ? '' : ' locked'), 'aria-pressed': String(w.id === current.id),
    onclick: () => { current = w; drawWorld(); },
  }, w.unlocked ? '' : '🔒 ', w.title)));
  if (!current.unlocked) {
    box.replaceChildren(el('div', { class: `world-scene world-${current.theme} locked season-${season?.name || ''}` },
      el('div', { class: 'locked-note' },
        el('h3', { text: current.title }), el('p', { text: current.description }),
        el('p', {}, el('strong', { text: t('worlds.opensAt') }), current.unlock_hint),
        current.progress ? el('p', { class: 'small', text: t('worlds.progressNow', current.progress) }) : null)));
    drawInventory();
    return;
  }
  try {
    const world = await api(`worlds/${current.id}`);
    const scene = el('div', { class: `world-scene world-${world.theme} season-${season?.name || ''}`, role: 'img', 'aria-label': `${world.title}: ${world.description}` },
      el('span', { class: 'sky-light' }), el('span', { class: 'hill' }),
      el('div', { class: 'scene-flowers' }, world.flowers.map((code) => flowerHead(code, 24))),
      el('h3', { class: 'scene-title', text: world.title }));
    if (world.theme === 'my-garden') await bouquetsOnHill(scene);
    world.decors.forEach((item) => {
      const node = el('button', {
        type: 'button', class: `placed-decor decor-${item.decor.code}`, style: `left:${item.pos_x}%;top:${item.pos_y}%`,
        'aria-label': t('worlds.dragItem', { title: item.decor.title }), title: item.decor.title,
      }, decorImg(item, 48));
      makeDraggable(node, item, scene);
      scene.append(node);
    });
    box.replaceChildren(scene);
    current.placedItems = world.decors;
  } catch (error) { box.replaceChildren(failed(error)); }
  drawInventory();
}

function drawInventory() {
  const list = $('world-inventory');
  const free = inventory.filter((i) => !i.is_placed);
  const placedHere = inventory.filter((i) => i.is_placed && i.world_id === current?.id);
  list.replaceChildren(
    ...(free.length ? free.map((item) => el('li', {}, decorImg(item, 32), el('span', { class: 'grow', text: item.decor.title }),
      current?.unlocked ? el('button', { type: 'button', class: 'chip small', text: t('worlds.place'), onclick: async () => {
        try {
          await api(`decor/${item.id}/place`, { method: 'PATCH', body: { world_id: current.id, pos_x: 50, pos_y: 62 } });
          await refreshAll();
        } catch (error) { toast(error.message, 'error'); }
      } }) : null)) : [el('li', { class: 'small muted', text: t('worlds.noFree') })]),
    ...placedHere.map((item) => el('li', {}, decorImg(item, 32), el('span', { class: 'grow', text: t('worlds.inWorld', { title: item.decor.title }) }),
      el('button', { type: 'button', class: 'chip small', text: t('worlds.remove'), onclick: async () => {
        await api(`decor/${item.id}/remove`, { method: 'POST' });
        await refreshAll();
      } }))));
}

async function refreshAll() {
  [worlds, inventory] = await Promise.all([api('worlds/'), api('decor/inventory')]);
  current = worlds.find((w) => w.id === current?.id) || worlds[0];
  await drawWorld();
}

// ---- Memory Corner --------------------------------------------------------------------------
async function loadMemory() {
  const box = $('memory-list');
  try {
    const [items, entries] = await Promise.all([api('decor/inventory'), api('journal/')]);
    const shells = items.filter((i) => i.decor.kind === 'memory');
    if (!shells.length) {
      box.replaceChildren(empty(t('worlds.noShells'), 'pearl-shell'));
      return;
    }
    box.replaceChildren(...shells.map((item) => {
      const select = el('select', { class: 'input', 'aria-label': t('worlds.entryFor', { title: item.decor.title }) },
        el('option', { value: '', text: t('worlds.pickEntry') }),
        entries.filter((e) => !item.memories.some((m) => m.id === e.id)).map((e) => el('option', { value: e.id, text: `${e.title} · ${formatDate(e.date, { day: 'numeric', month: 'short', year: 'numeric' })}` })));
      return el('article', { class: 'memory-card' },
        el('div', { class: 'routine-head' }, decorImg(item, 64), el('h3', { text: item.decor.title })),
        el('ul', { class: 'list' }, item.memories.length ? item.memories.map((m) => el('li', {},
          el('a', { class: 'grow', href: `/diary/entry/${m.id}/`, text: m.title }),
          el('span', { class: 'small muted', text: formatDate(m.date, { day: 'numeric', month: 'short', year: 'numeric' }) }),
          el('button', { type: 'button', class: 'icon-btn', 'aria-label': t('worlds.unlink', { title: m.title }), text: '✕', onclick: async () => {
            await api(`decor/${item.id}/memories`, { method: 'DELETE', query: { entry_id: m.id } });
            loadMemory();
          } }))) : [el('li', { class: 'small muted', text: t('worlds.shellEmpty') })]),
        el('div', { class: 'routine-actions' }, select, el('button', { type: 'button', class: 'btn small', text: t('worlds.saveToShell'), onclick: async () => {
          if (!select.value) return;
          await api(`decor/${item.id}/memories`, { method: 'POST', body: { entry_id: Number(select.value) } });
          loadMemory();
        } })));
    }));
  } catch (error) { box.replaceChildren(failed(error)); }
}

// ---- Garden Progress --------------------------------------------------------------------------
const stat = (value, label, img) => el('div', { class: 'stat card' }, img, el('strong', { text: String(value) }), el('span', { class: 'muted small', text: label }));

async function loadProgress() {
  try {
    const [p, achievements, s] = await Promise.all([api('garden/progress'), api('achievements/'), loadSeason()]);
    $('progress-stats').replaceChildren(
      stat(p.bouquets, t('worlds.statBouquets', { n: p.bouquets_by_stage.bloom }), sprite(flowerSrc('sakura', 'bloom'), 32)),
      stat(`${p.worlds_open} / ${p.worlds_total}`, t('worlds.statWorlds'), sprite('/static/img/pixel-icons/garden.svg', 32)),
      stat(`${p.decor_owned} / ${p.decor_total}`, t('worlds.statDecor'), sprite('/static/img/pixel/gummy-bear.svg', 32)),
      stat(p.journal_entries, t('worlds.statEntries'), sprite('/static/img/pixel-icons/journal.svg', 32)),
      stat(`${p.achievements_earned} / ${p.achievements_total}`, t('worlds.statAchievements'), sprite('/static/img/pixel-icons/stars.svg', 32)),
      stat(p.milestones_done, t('worlds.statMilestones'), sprite('/static/img/pixel/goals.svg', 32)),
      stat(`${p.territories_open} / ${p.territories_total}`, t('worlds.statTerritories'), sprite('/static/img/pixel/valley.svg', 32)),
      stat(`${p.secrets_found} / ${p.secrets_total}`, t('worlds.statSecrets'), sprite('/static/img/pixel/star-jar.svg', 32)));
    const earned = achievements.filter((a) => a.earned_at);
    $('progress-achievements').replaceChildren(...(earned.length ? earned.map((a) => el('li', {}, sprite(a.icon, 32), el('span', { class: 'grow', text: a.title }),
      el('span', { class: 'small muted', text: formatDate(new Date(a.earned_at), { day: 'numeric', month: 'short' }) }))) : [el('li', {}, empty(t('worlds.noAchievements'), 'stars'))]));
    $('season-collections').replaceChildren(el('p', { class: 'small muted', text: t('worlds.seasonKeep', { season: t(`seasons.${s.name}`) }) }),
      ...s.collections.map((c) => el('div', { class: 'collection' }, el('h3', { text: c.title }),
        el('div', { class: 'collection-row' }, c.decors.map((d) => el('span', { class: 'collection-item' + (d.owned ? '' : ' missing'), title: d.owned ? d.title : t('worlds.notYet', { title: d.title }) },
          sprite(d.image, 48, d.title)))))));
  } catch (error) { $('progress-stats').replaceChildren(failed(error)); }
}

async function onOpen(name) {
  await loadSeason().catch(() => null);
  if (name === 'worlds' && !loaded.has(name)) {
    loaded.add(name);
    try { await refreshAll(); } catch (error) { $('world-scene').replaceChildren(failed(error)); }
  }
  if (name === 'memory') loadMemory();
  if (name === 'progress') loadProgress();
}
tabs(onOpen);
