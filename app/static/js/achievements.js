// Achievements: all of them, earned ones with the date, others with the condition and progress.
import { api } from './api.js';
import { el, failed, formatDate, sprite, t } from './ui.js';
import { progressBar } from './goals.js';


export function achievementCard(a) {
  return el('article', { class: 'achievement' + (a.earned_at ? ' earned' : '') },
    sprite(a.icon, 48, ''),
    el('div', { class: 'grow' },
      el('h3', { text: a.title }),
      el('p', { class: 'small', text: a.description }),
      el('div', { class: 'small muted', text: [t(`achievements.category.${a.category}`), t('achievements.condition', { condition: a.condition }), a.season && t(`achievements.season.${a.season}`)].filter(Boolean).join(' · ') }),
      a.reward ? el('div', { class: 'small' }, t('achievements.reward'), sprite(a.reward.image, 24, ''), ` ${a.reward.title}`) : null,
      a.earned_at ? el('span', { class: 'badge', text: t('inventory.obtained', { date: formatDate(new Date(a.earned_at), { day: 'numeric', month: 'long', year: 'numeric' }) }) })
        : a.progress ? [progressBar(Math.round(a.progress.current * 100 / a.progress.needed), a.title), el('span', { class: 'small muted', text: t('achievements.progress', a.progress) })] : null));
}

const box = document.getElementById('achievement-list');
if (box) {
  api('achievements/').then((list) => {
    const earned = list.filter((a) => a.earned_at).length;
    document.getElementById('ach-summary').textContent = t('achievements.summary', { earned, total: list.length });
    box.replaceChildren(...list.sort((a, b) => Boolean(b.earned_at) - Boolean(a.earned_at)).map(achievementCard));
  }).catch((error) => box.replaceChildren(failed(error)));
}
