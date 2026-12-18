const byId = id => document.getElementById(id);
const filters = byId('overview-filters');
const status = byId('status');
const totals = [
  ['open', 'Open directions'], ['overdue', 'Overdue'], ['high_risk', 'Critical / High risk'],
  ['due_today', 'Due today'], ['due_soon', 'Due in 7 days'], ['unconfirmed', 'Needs verified date'],
  ['closed', 'Closed'], ['linked_contempt', 'With linked contempt petition'],
];
const summaries = [
  ['total', 'Total'], ['overdue', 'Overdue'], ['high_risk', 'High risk'], ['unconfirmed', 'Needs date'],
  ['closed', 'Closed'], ['linked_contempt', 'Contempt link'],
];
let requestVersion = 0;
let sessionIdentity = null;

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (className) node.className = className;
  return node;
}

function breakdown(title, groupLabel, rows, labels = {}, columns = summaries) {
  const section = element('section', null, 'panel overview-section');
  const heading = element('h2', title);
  const scroll = element('div', null, 'table-scroll');
  const table = element('table');
  const header = table.createTHead().insertRow();
  for (const label of [groupLabel, ...columns.map(([, name]) => name)]) {
    const cell = element('th', label);
    cell.scope = 'col';
    header.append(cell);
  }
  const body = table.createTBody();
  for (const stats of rows) {
    const row = body.insertRow();
    const group = element('th', Object.hasOwn(labels, stats.group) ? labels[stats.group] : stats.group);
    group.scope = 'row';
    row.append(group, ...columns.map(([key]) => element('td', stats[key])));
  }
  scroll.append(table);
  section.append(heading, scroll);
  return section;
}

function render(data, refresh = false) {
  const updated = new Date().toLocaleTimeString('en-IN', {timeZone:'Asia/Kolkata'});
  byId('scope').textContent = `${data.scope} · Updated ${data.as_of} at ${updated} IST`;
  for (const select of filters.querySelectorAll('select')) {
    const options = data.filters[select.name];
    const entries = Array.isArray(options) ? options.map(value => [value, value]) : Object.entries(options);
    select.replaceChildren(new Option('All', ''), ...entries.map(([value, label]) => new Option(label, value)));
    select.value = data.selected[select.name] ?? '';
  }
  byId('metrics').replaceChildren(...totals.map(([key, label]) => {
    const card = element('div', null, 'panel overview-metric');
    card.append(element('dt', label), element('dd', data.totals[key], `timing-${key}`));
    return card;
  }));
  const chart = byId('risk-chart');
  chart.hidden = !data.totals.open;
  chart.replaceChildren(element('h2', 'Contempt risk across open directions'));
  for (const level of ['critical', 'high', 'medium', 'low']) {
    const count = data.by_risk.find(row => row.group === level)?.open ?? 0;
    const row = element('label', data.filters.risk_level[level], 'bar-' + level);
    const bar = element('progress');
    bar.max = data.totals.open || 1;
    bar.value = count;
    row.append(bar, element('strong', count));
    chart.append(row);
  }
  const empty = byId('empty');
  empty.hidden = data.totals.total > 0;
  const filtered = Object.values(data.selected ?? {}).some(value => value);
  empty.replaceChildren(filtered ? 'No directions match this view.' :
    'No directions registered yet. Review an order and register a verified direction to see it here.');
  if (!filtered) {
    const start = element('a', 'Review a court order');
    start.href = '/';
    start.className = 'empty-action';
    empty.append(document.createElement('br'), start);
  }
  byId('breakdowns').replaceChildren(...(data.totals.total ? [
    breakdown('By wing', 'Wing', data.by_wing),
    breakdown('By contempt risk', 'Risk level', data.by_risk ?? [], data.filters.risk_level),
    breakdown('By direction type', 'Direction type', data.by_type, data.filters.direction_type),
    breakdown('By case age', 'Case age', data.by_age, data.filters.age_band),
  ] : []));
  if (data.recurring_layouts?.length) {
    const rows = data.recurring_layouts.map(item => ({...item, group: item.name}));
    byId('breakdowns').append(breakdown('Recurring layouts', 'Verified layout', rows, {}, [
      ['cases', 'Distinct cases'], ['overdue_cases', 'Cases with overdue actions'],
      ['contempt_cases', 'Cases with a contempt link'],
    ]));
  }
  byId('direction-details').hidden = !data.entries?.length;
  byId('direction-rows').replaceChildren(...(data.entries ?? []).map(entry => {
    const row = element('tr');
    const caseCell = element('td');
    const link = element('a', entry.case_reference, 'source-link');
    link.href = `/register#direction-${entry.id}`;
    const excerpt = entry.direction.length > 120 ? `${entry.direction.slice(0, 120)}…` : entry.direction;
    caseCell.append(link, element('span', excerpt, 'table-detail'));
    if (entry.layout_name) caseCell.append(element('span', entry.layout_name, 'table-detail'));
    if (entry.linked_contempt) caseCell.append(element('span', 'Linked contempt petition', 'table-detail'));
    const age = entry.case_age_days == null ? 'Unconfirmed' : `${entry.case_age_days} days`;
    const riskCell = element('td', '', `risk-${entry.risk_level}`);
    const riskLabel = data.filters.risk_level?.[entry.risk_level] ?? entry.risk_level;
    riskCell.append(element('span', entry.risk_level === 'closed' ? riskLabel : `${riskLabel} (${entry.risk_score})`));
    if (entry.risk_factors?.length) {
      const reasons = element('details');
      reasons.append(element('summary', entry.risk_factors[0], 'table-detail'));
      for (const factor of entry.risk_factors.slice(1)) reasons.append(element('p', factor));
      if (entry.days_remaining != null) {
        reasons.append(element('p', entry.days_remaining < 0 ? Math.abs(entry.days_remaining) + ' days overdue' :
          entry.days_remaining + ' days remaining'));
      }
      riskCell.append(reasons);
    }
    row.append(caseCell, element('td', entry.wing), element('td', data.filters.direction_type[entry.direction_type]),
      element('td', age), element('td', entry.due_date ?? 'Unconfirmed'),
      element('td', data.filters.priority[entry.due_state], `timing-${entry.due_state}`), riskCell);
    return row;
  }));
  const role = sessionIdentity?.account?.role;
  byId('executive-brief').hidden = role === 'panel_advocate';
  byId('brief-ai-option').hidden = !sessionIdentity?.ai_brief_available;
  if (!refresh) byId('brief-output').hidden = true;
  byId('brief-status').textContent = '';
  byId('overview').hidden = false;
}

async function generateBrief() {
  const button = byId('generate-brief');
  const briefStatus = byId('brief-status');
  const useAI = !byId('brief-ai-option').hidden && byId('brief-use-ai').checked;
  const language = byId('brief-language').value;
  const currentFilters = Object.fromEntries(new FormData(filters));
  button.disabled = true;
  briefStatus.textContent = useAI ? 'Generating grounded OpenAI compliance brief…' : 'Generating verified register brief…';
  try {
    const response = await fetch('/api/oversight/brief', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        filters: currentFilters,
        language,
        use_openai: useAI,
        confirmed_public_or_synthetic: useAI,
      }),
    });
    const brief = await response.json();
    if (!response.ok) throw new Error(brief.error);
    byId('brief-headline').textContent = brief.headline;
    const isKn = brief.language === 'kn';
    const modeLabel = brief.mode === 'openai'
      ? `OpenAI · ${brief.model}`
      : (isKn ? 'ದೃಢೀಕರಿಸಿದ ರಿಜಿಸ್ಟರ್ ಸಾರಾಂಶ' : 'Verified register summary');
    byId('brief-meta').textContent = `${modeLabel} · ${brief.scope} · ${brief.as_of} IST`;
    if (byId('brief-risks-title')) byId('brief-risks-title').textContent = isKn ? 'ಪ್ರಮುಖ ಅಪಾಯದ ಸೂಚನೆಗಳು' : 'Key risk signals';
    if (byId('brief-checks-title')) byId('brief-checks-title').textContent = isKn ? 'ಶಿಫಾರಸು ಮಾಡಿದ ಪರಿಶೀಲನೆಗಳು' : 'Recommended verification checks';
    byId('brief-risks').replaceChildren(...brief.key_risks.map(text => element('li', text)));
    byId('brief-checks').replaceChildren(...brief.recommended_checks.map(text => element('li', text)));
    byId('brief-disclaimer').textContent = brief.disclaimer;
    byId('brief-output').hidden = false;
    briefStatus.textContent = brief.warning ?? '';
  } catch (error) {
    briefStatus.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

async function loadOverview(refresh = false) {
  const version = ++requestVersion;
  const params = new URLSearchParams(new FormData(filters));
  if (!refresh) status.textContent = 'Loading compliance overview…';
  try {
    const response = await fetch(`/api/oversight?${params}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    if (version === requestVersion) {
      render(data, refresh);
      status.textContent = '';
    }
  } catch (error) {
    if (version === requestVersion) status.textContent = error.message;
  }
}

filters.addEventListener('change', () => loadOverview());
setInterval(() => {
  if (!document.hidden && !filters.contains(document.activeElement) && byId('brief-output').hidden) loadOverview(true);
}, 30000);
byId('generate-brief').addEventListener('click', generateBrief);
window.bdaIdentity.then(identity => {
  sessionIdentity = identity;
  loadOverview();
});
