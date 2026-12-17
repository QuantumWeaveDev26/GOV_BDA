const byId = id => document.getElementById(id);
const filter = byId('filter');
const status = byId('status');
const phases = {due_soon: 'Due within 7 days', due_today: 'Due today', overdue: 'Overdue'};
let alerts = [];
let loadRevision = 0;

function element(tag, text = '', className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function render() {
  const items = filter.value === 'open' ? alerts.filter(item => !item.acknowledged_at) : alerts;
  const rows = items.map(item => {
    const row = element('tr');
    const caseCell = element('td');
    const link = element('a', item.case_reference, 'source-link');
    link.href = `/register#direction-${item.direction_id}`;
    caseCell.append(link, element('span', `${item.wing} · ${item.officer}`, 'table-detail'));
    const phase = item.kind === 'legal_review' ? `Legal review · ${phases[item.phase]}` :
      item.audience === 'reviewer' ? 'Overdue escalation' : phases[item.phase];
    const recipient = item.audience === 'reviewer' ? 'Reviewer queue' : item.recipient;
    const notice = element('td', phase, `timing-${item.phase}`);
    notice.append(element('span', recipient, 'table-detail'));
    const action = element('td');
    if (item.acknowledged_at) {
      action.append(element('span', `Acknowledged by ${item.acknowledged_by}`));
    } else {
      const button = element('button', 'Acknowledge');
      button.type = 'button';
      button.addEventListener('click', () => acknowledge(item, button));
      action.append(button);
    }
    row.append(caseCell, notice, element('td', item.due_date), action);
    return row;
  });
  byId('queue').replaceChildren(...rows);
  byId('table-container').hidden = !rows.length;
  byId('empty').hidden = Boolean(rows.length);
  byId('empty').textContent = alerts.length ? 'All current notices have been acknowledged.' : 'No current deadline notices.';
}

async function refresh() {
  const revision = ++loadRevision;
  try {
    const response = await fetch('/api/alerts');
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error);
    if (revision !== loadRevision) return;
    alerts = payload.alerts;
    render();
  } catch (error) {
    if (revision === loadRevision) status.textContent = error.message;
  }
}

async function acknowledge(item, button) {
  button.disabled = true;
  try {
    const route = item.kind === 'legal_review' ? 'legal-review/' : '';
    const response = await fetch(`/api/alerts/${route}${item.id}/acknowledge`, {method: 'POST'});
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error);
    ++loadRevision;
    alerts = alerts.map(alert => alert.id === item.id && alert.kind === item.kind ? {...alert, ...payload} : alert);
    status.textContent = 'Notice acknowledged.';
    render();
  } catch (error) {
    status.textContent = error.message;
    if (button.isConnected) button.disabled = false;
    await refresh();
  }
}

filter.addEventListener('change', render);
window.bdaIdentity.then(identity => {
  const description = byId('alert-description');
  if (identity.account?.role === 'reviewer') description.textContent = 'Overdue compliance escalations and verified legal review reminders. Dates use India Standard Time.';
  if (identity.account?.role === 'officer') description.textContent = 'Deadline notices for your assigned directions. Dates use India Standard Time.';
  refresh();
  window.setInterval(() => { if (!document.hidden) refresh(); }, 60_000);
});
