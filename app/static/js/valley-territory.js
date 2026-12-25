// A Starlight Valley territory: exploring, secrets, creatures, interactive objects, decor (spec 3.24.3).
import { api } from './api.js';
import { confetti, el, failed, sprite, t as tr, toast } from './ui.js';

const $ = (id) => document.getElementById(id);
const page = $('territory-page');
const territoryId = Number(page.dataset.id);
let territory = null;
let inventory = [];

const say = (text) => { $('territory-bubble').textContent = text; };

function rewardText(rewards) {
  return rewards.map((r) => {
    if (r.type === 'decor') return tr('valley.rewardDecor', { title: r.title });
    if (r.type === 'achievement') return r.decor ? tr('valley.rewardAchievementDecor', { title: r.title, decor: r.decor }) : tr('valley.rewardAchievement', { title: r.title });
    if (r.type === 'territory') return tr('valley.rewardTerritory', { title: r.title });
    return r.title;
  });
}

function showRewards(rewards) {
  rewardText(rewards).forEach((text) => toast(`${text} 🌟`));
  if (rewards.length) { confetti(); loadInventory(); }
}

function objectNode(obj) {
  const classes = ['valley-object', `kind-${obj.kind}`, `object-${obj.code}`];
  if (obj.state?.on) classes.push('on');
  const label = obj.kind === 'decor_spot' ? tr('valley.spotLabel', { title: obj.title }) : obj.title;
  const node = el('button', { type: 'button', class: classes.join(' '), style: `left:${obj.pos_x}%;top:${obj.pos_y}%`, 'aria-label': label, title: obj.title },
    obj.kind === 'decor_spot' ? el('span', { class: 'decor-spot-ring', 'aria-hidden': 'true' }) : sprite(obj.image, 48, ''));
  node.addEventListener('click', async (event) => {
    event.stopPropagation();
    if (obj.kind === 'decor_spot') { say(tr('valley.spotSay')); return; }
    node.classList.remove('react'); void node.offsetWidth; node.classList.add('react');
    try {
      const result = await api(`territories/${territoryId}/objects/${obj.id}/interact`, { method: 'POST' });
      obj.state = result.state;
      node.classList.toggle('on', Boolean(result.state.on));
      say(`${obj.title}: ${result.message}`);
      showRewards(result.rewards);
    } catch (error) { toast(error.message, 'error'); }
  });
  return node;
}

function position(event, scene) {
  const rect = scene.getBoundingClientRect();
  return [
    Math.round(Math.min(100, Math.max(0, ((event.clientX - rect.left) / rect.width) * 100))),
    Math.round(Math.min(100, Math.max(0, ((event.clientY - rect.top) / rect.height) * 100))),
  ];
}

async function place(item, x, y) {
  await api(`decor/${item.id}/place`, { method: 'PATCH', body: { territory_id: territoryId, pos_x: x, pos_y: y } });
}

function decorNode(item, scene) {
  const node = el('button', { type: 'button', class: `placed-decor decor-${item.decor.code}`, style: `left:${item.pos_x}%;top:${item.pos_y}%`,
    'aria-label': tr('worlds.dragItem', { title: item.decor.title }), title: item.decor.title }, sprite(item.decor.image, 48, item.decor.title));
  node.addEventListener('click', (e) => e.stopPropagation());
  node.addEventListener('pointerdown', (event) => {
    event.preventDefault();
    event.stopPropagation();
    node.setPointerCapture(event.pointerId);
    node.classList.add('dragging');
    let moved = null;
    const move = (e) => {
      moved = position(e, scene);
      node.style.left = `${moved[0]}%`;
      node.style.top = `${moved[1]}%`;
    };
    node.addEventListener('pointermove', move);
    node.addEventListener('pointerup', async () => {
      node.removeEventListener('pointermove', move);
      node.classList.remove('dragging');
      if (!moved) return;
      try { await place(item, ...moved); item.pos_x = moved[0]; item.pos_y = moved[1]; } catch (error) { toast(error.message, 'error'); }
    }, { once: true });
  });
  node.addEventListener('keydown', async (e) => {
    const step = { ArrowLeft: [-3, 0], ArrowRight: [3, 0], ArrowUp: [0, -3], ArrowDown: [0, 3] }[e.key];
    if (!step) return;
    e.preventDefault();
    item.pos_x = Math.min(100, Math.max(0, item.pos_x + step[0]));
    item.pos_y = Math.min(100, Math.max(0, item.pos_y + step[1]));
    node.style.left = `${item.pos_x}%`;
    node.style.top = `${item.pos_y}%`;
    await place(item, item.pos_x, item.pos_y);
  });
  return node;
}

function drawScene() {
  const t = territory;
  $('territory-secrets').textContent = t.secrets_total
    ? tr('valley.secrets', { found: t.secrets_found, total: t.secrets_total }) : '';
  const scene = el('div', { class: `valley-scene territory-${t.code}`, 'aria-label': tr('valley.sceneLabel', { title: t.title }) },
    el('img', { class: 'valley-bg', src: t.background, alt: '', 'aria-hidden': 'true' }),
    el('span', { class: 'valley-waterfall', 'aria-hidden': 'true' }));
  t.objects.forEach((obj) => scene.append(objectNode(obj)));
  t.decors.forEach((item) => scene.append(decorNode(item, scene)));
  scene.addEventListener('click', async (event) => {
    const [x, y] = position(event, scene);
    const mark = el('span', { class: 'explore-ring', style: `left:${x}%;top:${y}%`, 'aria-hidden': 'true' });
    scene.append(mark);
    setTimeout(() => mark.remove(), 700);
    try {
      const result = await api(`territories/${territoryId}/explore`, { method: 'POST', body: { pos_x: x, pos_y: y } });
      say(result.message);
      if (result.found) {
        territory.objects.push(result.object);
        territory.secrets_found += result.object.kind === 'secret' ? 1 : 0;
        drawScene();
        showRewards(result.rewards);
      }
    } catch (error) { toast(error.message, 'error'); }
  });
  $('territory-scene').replaceChildren(scene);
}

function drawInventory() {
  const free = inventory.filter((i) => !i.is_placed);
  const here = inventory.filter((i) => i.is_placed && i.territory_id === territoryId);
  const spot = territory.objects.find((o) => o.kind === 'decor_spot');
  $('territory-inventory').replaceChildren(
    ...(free.length ? free.map((item) => el('li', {}, sprite(item.decor.image, 32, ''), el('span', { class: 'grow', text: item.decor.title }),
      el('button', { type: 'button', class: 'chip small', text: tr('worlds.place'), onclick: async () => {
        try { await place(item, spot?.pos_x ?? 50, spot?.pos_y ?? 60); await refresh(); } catch (error) { toast(error.message, 'error'); }
      } }))) : [el('li', { class: 'small muted', text: tr('valley.noFree') })]),
    ...here.map((item) => el('li', {}, sprite(item.decor.image, 32, ''), el('span', { class: 'grow', text: tr('valley.here', { title: item.decor.title }) }),
      el('button', { type: 'button', class: 'chip small', text: tr('worlds.remove'), onclick: async () => {
        await api(`decor/${item.id}/remove`, { method: 'POST' });
        await refresh();
      } }))));
}

async function loadInventory() {
  inventory = await api('decor/inventory');
  if (territory) drawInventory();
}

async function refresh() {
  try {
    [territory, inventory] = await Promise.all([api(`territories/${territoryId}`), api('decor/inventory')]);
    drawScene();
    drawInventory();
  } catch (error) { $('territory-scene').replaceChildren(failed(error)); }
}

refresh();
