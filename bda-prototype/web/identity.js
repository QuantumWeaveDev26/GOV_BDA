window.bdaIdentity = (async () => {
  const status = document.getElementById('identity-status');
  try {
    const response = await fetch('/api/session');
    if (!response.ok) throw new Error('Sign in to continue using this pilot.');
    const identity = await response.json();
    for (const select of document.querySelectorAll('[data-direction-types]')) {
      select.replaceChildren(...Object.entries(identity.direction_types).map(([value, label]) => new Option(label, value)));
    }
    for (const field of document.querySelectorAll('[data-layout-field]')) {
      field.hidden = !identity.verified_layouts_available;
      field.querySelector('input').disabled = field.hidden;
    }
    const account = identity.account;
    if (!account) return identity;

    const panel = document.getElementById('identity-panel');
    panel.hidden = false;
    document.getElementById('account-label').textContent = `${account.username} · ${account.role.replaceAll('_', ' ')}`;
    const reviewLink = document.getElementById('review-nav');
    if (reviewLink && ['officer', 'panel_advocate'].includes(account.role)) reviewLink.hidden = true;
    if (account.role === 'panel_advocate') {
      for (const link of document.querySelectorAll('[data-alert-nav]')) link.hidden = true;
    }
    if (['commissioner', 'wing_head'].includes(account.role)) {
      for (const link of document.querySelectorAll('[data-case-nav]')) link.hidden = true;
    }
    for (const input of document.querySelectorAll('[data-account-name]')) {
      input.defaultValue = account.username;
      input.value = account.username;
      input.readOnly = true;
    }
    for (const selector of document.querySelectorAll('[data-officer-list]')) {
      selector.replaceChildren(...identity.officers.map(username => {
        const option = document.createElement('option');
        option.value = username;
        return option;
      }));
    }
    const signout = document.getElementById('sign-out');
    signout.addEventListener('click', async () => {
      try {
        const result = await fetch('/api/logout', {method: 'POST'});
        if (!result.ok) throw new Error('Sign-out failed. Try again.');
        window.location.replace('/signin');
      } catch (failure) {
        status.textContent = failure.message;
      }
    });
    return identity;
  } catch (failure) {
    status.textContent = failure.message;
    return {mode: 'unknown', account: null, officers: []};
  }
})();
