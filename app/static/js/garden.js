// My garden (port of the old Garden.jsx): one card per month plan, oldest first, with its flower at the
// reached stage (the spec's per-month flower sprites); summary and legend use the old stage icons.
import { api } from './api.js';
import { MONTHS, el, empty, failed, flowerSrc, icon, loading, sprite, stageLabel, t, tNodes } from './ui.js';

const box = document.getElementById('garden');
const summary = document.getElementById('garden-summary');
const STAGE_ORDER = ['sprout', 'stem', 'bud', 'bloom'];
const STAGE_ICON = { sprout: 'seedling', stem: 'stem', bud: 'bud', bloom: 'bouquet' };

document.getElementById('garden-legend').replaceChildren(
  ...tNodes('garden.legend1', Object.fromEntries(Object.values(STAGE_ICON).map((name) => [name, icon(name)]))),
  ` ${t('garden.legend2')}`,
);

async function load() {
  box.replaceChildren(loading());
  try {
    const months = (await api('months/')).sort((a, b) => a.year - b.year || a.month - b.month);
    const gardens = await Promise.all(months.map((m) => api(`months/${m.id}/garden`)));
    const counts = Object.fromEntries(STAGE_ORDER.map((s) => [s, 0]));
    gardens.forEach((g) => { counts[g.stage] += 1; });
    summary.replaceChildren(...STAGE_ORDER.map((stage) => el('div', { class: 'stat' },
      el('strong', {}, icon(STAGE_ICON[stage]), ` ${counts[stage]}`),
      el('span', { class: 'muted small', text: stageLabel(stage) }))));
    if (!months.length) {
      box.replaceChildren(empty(t('garden.empty'), 'seedling'));
      return;
    }
    box.replaceChildren(...months.map((m, i) => {
      const g = gardens[i];
      const name = `${MONTHS[m.month - 1]} ${m.year}`;
      return el('a', {
        class: 'bouquet' + (g.is_final ? '' : ' growing'), href: `/month/?year=${m.year}&month=${m.month}`,
        style: 'text-decoration:none;color:inherit',
        'aria-label': t('garden.monthLabel', { month: name, stage: stageLabel(g.stage), percent: g.percent }),
      },
      el('div', { class: 'flower-emoji', role: 'img', 'aria-label': t('flower.label', { stage: stageLabel(g.stage) }) }, sprite(g.sprite || flowerSrc(g.flower || 'sakura', g.stage), 96)),
      el('h3', { style: 'margin:6px 0 2px', text: name }),
      el('div', { class: 'small', text: m.title }),
      el('div', { class: 'small muted' }, el('span', { class: 'num', text: `${g.percent}%` }), t('garden.tasks', { done: g.done, total: g.total })),
      el('span', { class: 'badge', style: 'margin-top:6px' }, `${t(g.is_final ? 'garden.kept' : 'garden.growing')} `, icon(g.is_final ? 'bouquet' : 'seedling')));
    }));
  } catch (error) { box.replaceChildren(failed(error)); }
}
load();
