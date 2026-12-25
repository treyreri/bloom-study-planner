// Login and registration forms.
import { api } from './api.js';
import { busy, formValues, t } from './ui.js';
import { bindLangSwitch } from './i18n.js';

bindLangSwitch();

async function login(username, password, next) {
  await api('auth/login', { method: 'POST', body: new URLSearchParams({ username, password }) });
  location.href = next || '/today/';
}

const loginForm = document.getElementById('login-form');
if (loginForm) {
  loginForm.addEventListener('submit', (event) => {
    event.preventDefault();
    busy(loginForm, async () => {
      const { username, password } = formValues(loginForm);
      if (!username || !password) throw new Error(t('auth.fillBoth'));
      await login(username, password, loginForm.dataset.next);
    });
  });
}

const registerForm = document.getElementById('register-form');
if (registerForm) {
  registerForm.addEventListener('submit', (event) => {
    event.preventDefault();
    busy(registerForm, async () => {
      const values = formValues(registerForm);
      if (values.password !== values.password2) throw new Error(t('auth.mismatch'));
      await api('auth/register', { method: 'POST', body: values });
      await login(values.username, values.password, '/today/');
    });
  });
}
