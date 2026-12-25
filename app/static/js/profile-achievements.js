// Profile: earned achievements with dates (§3.13).
import { api } from './api.js';
import { el, empty, failed, formatDate, sprite, t } from './ui.js';

const box = document.getElementById('profile-achievements');
api('achievements/').then((list) => {
  const earned = list.filter((a) => a.earned_at);
  box.replaceChildren(...(earned.length ? earned.map((a) => el('figure', { class: 'achievement-badge', title: a.description },
    sprite(a.icon, 48, ''), el('figcaption', {}, el('strong', { text: a.title }),
      el('span', { class: 'small muted', text: formatDate(new Date(a.earned_at), { day: 'numeric', month: 'short', year: 'numeric' }) }))))
    : [empty(t('profile.noAchievements'), 'stars')]));
}).catch((error) => box.replaceChildren(failed(error)));
