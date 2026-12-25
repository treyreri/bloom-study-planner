// Profile: display name, avatar, accent colour, semester goal (PATCH /profile as multipart form).
import { api } from './api.js';
import { busy, formValues, t, toast } from './ui.js';

const form = document.getElementById('profile-form');

for (const radio of form.querySelectorAll('[name="accent_color"]')) {
  radio.addEventListener('change', () => { document.body.dataset.accent = radio.value; });
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(form, async () => {
    const data = new FormData(form);
    if (!data.get('avatar') || !data.get('avatar').size) data.delete('avatar');
    const profile = await api('profile', { method: 'PATCH', body: data });
    if (profile.avatar_url) {
      const img = document.createElement('img');
      img.className = 'avatar large';
      img.src = profile.avatar_url;
      img.alt = t('profile.avatar');
      document.getElementById('avatar-preview').replaceChildren(img);
    }
    form.elements.avatar.value = '';
    document.querySelector('.sidebar-user strong').textContent = profile.display_name || profile.username;
    toast(t('profile.saved'), 'info', 'bow');
  });
});

const passwordForm = document.getElementById('password-form');
passwordForm.addEventListener('submit', (event) => {
  event.preventDefault();
  busy(passwordForm, async () => {
    await api('profile/password', { method: 'POST', body: formValues(passwordForm) });
    passwordForm.reset();
    toast(t('profile.passwordChanged'), 'info', 'bow');
  });
});
