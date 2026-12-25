// Decor inventory: owned decorations (placed or not) and the ones still to get.
import { api } from './api.js';
import { el, empty, failed, formatDate, sprite, t } from './ui.js';

const $ = (id) => document.getElementById(id);

(async () => {
  try {
    const [items, worlds, achievements] = await Promise.all([api('decor/inventory'), api('worlds/'), api('achievements/')]);
    const worldName = Object.fromEntries(worlds.map((w) => [w.id, w.title]));
    $('inventory-list').replaceChildren(...(items.length ? items.map((i) => el('article', { class: 'decor-card' },
      sprite(i.decor.image, 64, i.decor.title),
      el('h3', { text: i.decor.title }),
      el('div', { class: 'small muted', text: t('inventory.obtained', { date: formatDate(new Date(i.obtained_at), { day: 'numeric', month: 'long', year: 'numeric' }) }) }),
      el('span', { class: 'tag', text: i.is_placed ? (i.world_id ? t('inventory.inWorld', { world: worldName[i.world_id] }) : t('inventory.inValley')) : t('inventory.inInventory') }),
      i.decor.kind === 'memory' ? el('div', { class: 'small', text: t('inventory.memories', { n: i.memories.length }) }) : null))
      : [empty(t('inventory.empty'), 'gummy-bear')]));
    const owned = new Set(items.map((i) => i.decor.code));
    const missing = achievements.filter((a) => a.reward && !owned.has(a.reward.code));
    $('inventory-missing').replaceChildren(...(missing.length ? missing.map((a) => el('article', { class: 'decor-card missing' },
      sprite(a.reward.image, 64, a.reward.title), el('h3', { text: a.reward.title }),
      el('div', { class: 'small muted', text: t('inventory.rewardFor', { title: a.title, condition: a.condition }) })))
      : [el('p', { class: 'muted', text: t('inventory.allCollected') })]));
  } catch (error) { $('inventory-list').replaceChildren(failed(error)); }
})();
