// Tabs: buttons [data-tab] show the matching [data-panel]; the hash keeps the open tab.
export function tabs(onOpen = () => {}) {
  const buttons = [...document.querySelectorAll('[data-tab]')];
  const open = (name, push = true) => {
    buttons.forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === name)));
    document.querySelectorAll('[data-panel]').forEach((p) => { p.hidden = p.dataset.panel !== name; });
    if (push) history.replaceState(null, '', `#${name}`);
    onOpen(name);
  };
  buttons.forEach((b) => b.addEventListener('click', () => open(b.dataset.tab)));
  const initial = location.hash.slice(1);
  if (buttons.some((b) => b.dataset.tab === initial)) open(initial, false);
  else if (buttons[0]) onOpen(buttons[0].dataset.tab);
  return open;
}
