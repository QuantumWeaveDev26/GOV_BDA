const form = document.getElementById('sign-in-form');
const status = document.getElementById('signin-status');

form.addEventListener('submit', async event => {
  event.preventDefault();
  const submit = form.querySelector('button');
  submit.disabled = true;
  status.textContent = 'Signing in…';
  try {
    const response = await fetch('/api/login', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(Object.fromEntries(new FormData(form))),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error);
    form.reset();
    window.location.replace('/register');
  } catch (failure) {
    status.textContent = failure.message;
  } finally {
    submit.disabled = false;
  }
});
