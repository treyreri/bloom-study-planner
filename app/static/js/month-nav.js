// Previous / next month buttons shared by Month and Habits pages.
import { MONTHS, today } from './ui.js';

export function monthNav(onChange, { useQuery = false } = {}) {
  const start = today();
  const params = new URLSearchParams(location.search);
  const state = {
    year: (useQuery && Number(params.get('year'))) || start.getFullYear(),
    month: (useQuery && Number(params.get('month'))) || start.getMonth() + 1,
  };
  const label = document.getElementById('month-label');
  const show = () => {
    label.textContent = `${MONTHS[state.month - 1]} ${state.year}`;
    if (useQuery) history.replaceState(history.state, '', `?year=${state.year}&month=${state.month}`);
    onChange(state);
  };
  const shift = (delta) => {
    state.month += delta;
    if (state.month === 0) { state.month = 12; state.year -= 1; }
    if (state.month === 13) { state.month = 1; state.year += 1; }
    show();
  };
  document.getElementById('prev-month').addEventListener('click', () => shift(-1));
  document.getElementById('next-month').addEventListener('click', () => shift(1));
  show();
  return state;
}
