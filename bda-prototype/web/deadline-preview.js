window.describeDeadline = calculation => calculation.method === 'explicit_date'
  ? `Source date: ${calculation.projected_due_date}`
  : `${calculation.trigger_date} + ${calculation.amount} calendar ${calculation.unit}${calculation.amount === 1 ? '' : 's'} = ${calculation.projected_due_date}`;

window.createDeadlinePreview = (root, useDate) => {
  const wording = root.querySelector('[data-wording]');
  const triggerGroup = root.querySelector('[data-trigger-group]');
  const triggerDate = root.querySelector('[data-trigger-date]');
  const triggerContext = root.querySelector('[data-trigger-context]');
  const preview = root.querySelector('[data-preview]');
  const apply = root.querySelector('[data-apply]');
  const status = root.querySelector('[data-result]');
  let choices = [];
  let endpoint;
  let extra;
  let allowed = true;
  let result;
  let version = 0;

  function invalidate() {
    version += 1;
    result = null;
    status.textContent = '';
    apply.hidden = true;
    preview.disabled = false;
  }

  function showTrigger() {
    const entry = choices.find(choice => choice.index === Number(wording.value));
    const deadline = entry?.deadline;
    triggerGroup.hidden = deadline?.kind !== 'relative';
    triggerContext.textContent = deadline?.trigger_context ?? '';
    triggerContext.hidden = !triggerContext.textContent;
  }

  preview.addEventListener('click', async () => {
    if (root.hidden) return;
    invalidate();
    const revision = version;
    preview.disabled = true;
    const inputs = {deadline_index: Number(wording.value), trigger_date: triggerGroup.hidden ? null : triggerDate.value || null};
    try {
      const response = await fetch(endpoint, {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({...extra, ...inputs}),
      });
      const projection = await response.json();
      if (revision !== version) return;
      if (!response.ok) throw new Error(projection.error);
      result = projection;
      status.textContent = `Projected date. ${window.describeDeadline(projection)}.`;
      apply.hidden = false;
    } catch (error) {
      if (revision === version) status.textContent = error.message;
    } finally {
      if (revision === version) preview.disabled = false;
    }
  });

  apply.addEventListener('click', () => {
    if (!result || root.hidden) return;
    useDate(result);
    status.textContent = `${window.describeDeadline(result)}. Confirm and save the verified date.`;
  });
  wording.addEventListener('change', () => { invalidate(); showTrigger(); });
  triggerDate.addEventListener('input', invalidate);

  return {
    set(deadlines, path, payload = {}) {
      invalidate();
      endpoint = path;
      extra = payload;
      triggerDate.value = '';
      choices = deadlines.map((deadline, index) => ({deadline, index})).filter(({deadline}) =>
        deadline.kind === 'fixed' || (deadline.kind === 'relative' && deadline.trigger && deadline.trigger_context !== null));
      wording.replaceChildren(...choices.map(({deadline, index}) => {
        const option = document.createElement('option');
        option.value = index;
        option.textContent = deadline.phrase;
        return option;
      }));
      root.hidden = !allowed || !choices.length;
      showTrigger();
    },
    show(visible) {
      allowed = visible;
      root.hidden = !visible || !choices.length;
      if (!visible) invalidate();
    },
  };
};
