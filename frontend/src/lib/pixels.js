const icons = import.meta.glob('../img/pixel-icons/*.svg', { eager: true, import: 'default' });

export function pixelUrl(name) {
  return icons[`../img/pixel-icons/${name}.svg`];
}

// Stored API values stay compatible with existing habits.
export const habitIcons = {
  '🌷': 'tulip', '💧': 'drop', '🏃‍♀️': 'shoe', '📖': 'books', '🇫🇷': 'flag',
  '🧘‍♀️': 'lotus', '🍎': 'apple', '😴': 'sleep', '✍️': 'edit',
};
