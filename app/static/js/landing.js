// Landing section 5: world tabs switch the demo scene; closed worlds show their unlock condition.
const scene = document.getElementById('landing-scene');
const tabs = [...document.querySelectorAll('[data-world]')];
const lock = document.getElementById('landing-lock');

tabs.forEach((tab) => tab.addEventListener('click', () => {
  tabs.forEach((t) => t.setAttribute('aria-selected', String(t === tab)));
  scene.className = `garden-scene world-${tab.dataset.world}` + (tab.dataset.open === 'true' ? '' : ' is-locked');
  lock.hidden = tab.dataset.open === 'true';
  document.getElementById('landing-lock-title').textContent = tab.dataset.title;
  document.getElementById('landing-lock-hint').textContent = tab.dataset.hint;
}));
