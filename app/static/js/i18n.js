// Russian / English texts (the old src/i18n.js without react-i18next).
// The page language is <html lang> (from the `lang` cookie, default ru); the dictionary is the same
// file the server uses: /static/locales/<lang>.json. Keys, {{name}} and _one/_few/_many/_other
// plural suffixes follow the old react-i18next files.

export const LANGUAGES = ['ru', 'en'];
export const lang = LANGUAGES.includes(document.documentElement.lang) ? document.documentElement.lang : 'ru';

async function load(code) {
  const response = await fetch(`/static/locales/${code}.json`, { credentials: 'same-origin' });
  return response.json();
}

const dictionaries = { [lang]: await load(lang) };
if (lang !== 'ru') dictionaries.ru = await load('ru');

function lookup(code, key) {
  let node = dictionaries[code];
  for (const part of key.split('.')) {
    if (node === null || typeof node !== 'object' || !(part in node)) return undefined;
    node = node[part];
  }
  return node;
}

export function pluralForm(code, n) {
  if (code === 'ru') {
    const n10 = Math.abs(n) % 10, n100 = Math.abs(n) % 100;
    if (n10 === 1 && n100 !== 11) return 'one';
    if (n10 >= 2 && n10 <= 4 && !(n100 >= 12 && n100 <= 14)) return 'few';
    return 'many';
  }
  return n === 1 ? 'one' : 'other';
}

const interpolate = (text, params) => text.replace(/\{\{\s*(\w+)\s*\}\}/g, (m, name) => (name in params ? String(params[name]) : m));

/** t('tasks.count', {count: 3}) → «3 задачи»; arrays (months, weekdays) are returned as they are. */
export function t(key, params = {}) {
  for (const code of [lang, 'ru']) {
    if (!dictionaries[code]) continue;
    let value;
    if ('count' in params) {
      value = lookup(code, `${key}_${pluralForm(code, Number(params.count))}`) ?? lookup(code, `${key}_other`);
    }
    if (value === undefined) value = lookup(code, key);
    if (value !== undefined) return typeof value === 'string' ? interpolate(value, params) : value;
  }
  return key;
}

/** Text with inline nodes, like <Trans>: tNodes('month.legend', {done: node, planned: node}). */
export function tNodes(key, nodes = {}, params = {}) {
  const parts = t(key, params).split(/(<\w+\/>)/);
  return parts.map((part) => {
    const match = part.match(/^<(\w+)\/>$/);
    return match && nodes[match[1]] ? nodes[match[1]].cloneNode(true) : part;
  }).filter((part) => part !== '');
}

/** 'ru-RU' / 'en-US' for Intl date formatting */
export const locale = () => (lang === 'en' ? 'en-US' : 'ru-RU');

/** Switch language: the cookie is read by the server on the next page load. */
export function setLang(code) {
  if (!LANGUAGES.includes(code)) return;
  document.cookie = `lang=${code}; path=/; max-age=31536000; samesite=lax`;
  location.reload();
}

/** Binds every RU | EN switch on the page (layout, landing, login). */
export function bindLangSwitch(root = document) {
  for (const button of root.querySelectorAll('.lang-switch [data-lang]')) {
    button.addEventListener('click', () => { if (button.dataset.lang !== lang) setLang(button.dataset.lang); });
  }
}
