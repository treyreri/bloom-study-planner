import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { habitIcons, pixelUrl } from '../lib/pixels.js';

export default function PixelIcon({ name, alt = '' }) {
  return <img className="pixel" data-pixel={name} src={pixelUrl(name)} alt={alt} draggable="false" />;
}

export function HabitIcon({ value }) {
  return Object.hasOwn(habitIcons, value) ? <PixelIcon name={habitIcons[value]} /> : value;
}

export function HabitPicker() {
  const { t } = useTranslation();
  const labels = t('habits.icons', { returnObjects: true });
  const choices = Object.keys(habitIcons);
  const [value, setValue] = useState(choices[0]);
  return (
    <div className="habit-picker">
      <HabitIcon value={value} />
      <select id="habit-emoji" name="emoji" value={value} onChange={(event) => setValue(event.target.value)}>
        {choices.map((key, i) => <option key={key} value={key}>{labels[i]}</option>)}
      </select>
    </div>
  );
}
