const byId = id => document.getElementById(id);
const form = byId('event-form');
const timing = {
  overdue: 'Overdue', due_today: 'Due today', due_soon: 'Due within 7 days',
  scheduled: 'Scheduled', unconfirmed: 'Date unconfirmed', closed: 'Closed',
};
const states = {open: 'Open', in_progress: 'In progress', completed: 'Completed', superseded: 'Superseded'};
const linkKinds = {pending: 'Related pending case', contempt: 'Contempt petition'};
const actions = {
  registered: 'Registered', progress: 'Progress recorded', assign: 'Reassigned',
  deadline: 'Deadline updated', classify: 'Case classification updated', legal_review: 'Legal review recorded',
  complete: 'Completed', supersede: 'Superseded', reopen: 'Reopened',
};
const actionLabels = {
  progress: 'Record progress', assign: 'Reassign', deadline: 'Update verified deadline',
  classify: 'Update case details', legal_review: 'Record Legal Cell decision',
  complete: 'Mark completed', supersede: 'Mark superseded', reopen: 'Reopen direction',
};
const changeNames = {
  wing: 'Wing', officer: 'Officer', due_date: 'Due date', deadline_basis: 'Deadline basis',
  deadline_calculation: 'Calendar calculation', status: 'Status',
  case_filed_date: 'Case filing date', direction_type: 'Direction type', layout_name: 'Verified layout', legal_review: 'Legal review',
};
const auditFormat = new Intl.DateTimeFormat('en-IN', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata',
});
let directions = [];
let selected = null;
let detailRequest = 0;
let account = null;
let aiAvailable = false;
let priorityReviewAvailable = false;
let activeAdvocates = [];
let directionTypes = {};
let legalReviewChoices = {};
let appliedCalculation = null;

const deadlinePreview = window.createDeadlinePreview(byId('deadline-preview'), calculation => {
  appliedCalculation = calculation;
  byId('new-date').value = calculation.projected_due_date;
});

function element(tag, text = '', className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function request(path, body) {
  const response = await fetch(path, body ? {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
  } : {});
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error);
  return payload;
}

function needsDecision(item) {
  return Boolean(Object.keys(legalReviewChoices).length) && (!item.legal_review || item.legal_review.choice === 'pending');
}

function listed() {
  const filter = byId('filter').value;
  if (filter === 'all') return directions;
  if (filter === 'upcoming') return directions.filter(item => ['overdue', 'due_today', 'due_soon'].includes(item.due_state));
  if (filter === 'legal-pending') return directions
    .filter(item => needsDecision(item) && item.due_state !== 'closed')
    .sort((a, b) => (a.legal_review?.review_by ?? '9999-12-31').localeCompare(b.legal_review?.review_by ?? '9999-12-31'));
  return directions.filter(item => item.due_state === filter);
}

function syncWingOptions() {
  const select = byId('wing-filter');
  if (!select) return;
  const current = select.value;
  const wings = [...new Set(directions.map(item => item.wing).filter(Boolean))].sort();
  select.replaceChildren(new Option('All wings', ''), ...wings.map(wing => new Option(wing, wing)));
  if (wings.includes(current)) select.value = current;
}

function renderList() {
  syncWingOptions();
  const query = byId('case-search').value.trim().toLowerCase();
  const wing = byId('wing-filter')?.value ?? '';
  const rows = listed().filter(item => (!wing || item.wing === wing) && [item.case_reference, item.direction, item.officer, item.layout_name, item.wing]
    .some(value => value?.toLowerCase().includes(query)));
  const countNode = byId('queue-count');
  if (countNode) countNode.textContent = directions.length ? `(${rows.length} of ${directions.length})` : '';
  const csvLink = byId('export-csv');
  if (csvLink) {
    const params = new URLSearchParams();
    if (wing) params.set('wing', wing);
    csvLink.href = params.toString() ? `/api/register/export.csv?${params}` : '/api/register/export.csv';
    csvLink.hidden = !directions.length;
  }
  const entries = rows.map(item => {
    const row = element('tr');
    const caseCell = element('td');
    const link = element('a', item.case_reference, 'source-link');
    link.href = `#direction-${item.id}`;
    if (item.id === selected?.id) link.setAttribute('aria-current', 'true');
    const excerpt = item.direction.length > 145 ? `${item.direction.slice(0, 145)}…` : item.direction;
    caseCell.append(link, element('span', excerpt, 'table-detail'));
    if (needsDecision(item) && item.due_state !== 'closed') {
      const review = item.legal_review ?? {due_state: 'unconfirmed'};
      const summary = review.review_by ? `Legal decision pending · review by ${review.review_by}` : 'Legal decision pending · review date not set';
      caseCell.append(element('span', summary, `table-detail timing-${review.due_state}`));
    }
    const owner = element('td', item.wing);
    if (item.officer) owner.append(element('span', item.officer, 'table-detail'));
    const deadline = element('td', item.due_date ?? 'Unconfirmed');
    if (item.due_state !== 'closed') deadline.append(element('span', timing[item.due_state], `table-detail timing-${item.due_state}`));
    row.append(caseCell, owner, deadline, element('td', states[item.status]));
    return row;
  });
  byId('queue').replaceChildren(...entries);
  byId('table-container').hidden = !entries.length;
  const empty = byId('list-empty');
  empty.hidden = Boolean(entries.length);
  const start = document.querySelector('.queue-start');
  window.bdaIdentity.then(identity => {
    start.hidden = empty.hidden || Boolean(directions.length) || identity.mode !== 'demo';
  });
  empty.textContent = directions.length ? 'No directions match this filter.' :
    ['officer', 'panel_advocate'].includes(account?.role) ? 'No directions have been assigned to you.' :
      'No registered directions yet. Review an order to add one.';
}

function actionFields() {
  const action = byId('action').value;
  byId('assignment-fields').hidden = action !== 'assign';
  byId('deadline-fields').hidden = action !== 'deadline';
  byId('classification-fields').hidden = action !== 'classify';
  byId('legal-review-fields').hidden = byId('legal-review-fields').disabled = action !== 'legal_review';
  byId('new-wing').required = byId('new-officer').required = action === 'assign';
  byId('new-basis').required = action === 'deadline';
  byId('action-evidence').required = ['complete', 'supersede', 'legal_review'].includes(action);
  deadlinePreview.show(!form.hidden && action === 'deadline');
}

function renderHistory(events) {
  const entries = [...events].reverse().map(event => {
    const item = element('li');
    item.append(element('strong', actions[event.action] ?? event.action));
    item.append(element('p', `${event.actor} · ${auditFormat.format(new Date(event.occurred_at))} IST`, 'muted'));
    if (event.note) item.append(element('p', event.note));
    if (event.evidence_reference) {
      if (selected?.support_upload_url && event.evidence_reference.startsWith(selected.support_upload_url + '/')) {
        const link = element('a', 'Open supporting PDF');
        link.href = event.evidence_reference;
        link.target = '_blank';
        link.rel = 'noopener';
        item.append(link);
      } else {
        item.append(element('p', `Reference: ${event.evidence_reference}`, 'muted'));
      }
    }
    if (event.action !== 'registered') {
      for (const [key, change] of Object.entries(event.changes)) {
        const format = value => key === 'status' ? states[value] :
          key === 'direction_type' ? directionTypes[value] ?? value :
          key === 'deadline_calculation' ? value ? window.describeDeadline(value) : 'Manual or unconfirmed' :
          key === 'legal_review' && value ? `${legalReviewChoices[value.choice]} · ${value.review_by ?? 'Date unconfirmed'}` : value;
        const before = format(change.before);
        const after = format(change.after);
        item.append(element('p', `${changeNames[key] ?? key}: ${before ?? 'Unconfirmed'} → ${after ?? 'Unconfirmed'}`, 'muted'));
      }
    }
    return item;
  });
  byId('history').replaceChildren(...entries);
}

function renderAlertHistory(alerts) {
  byId('no-alert-history').hidden = alerts.length > 0;
  byId('alert-history').replaceChildren(...alerts.map(alert => {
    const item = element('li');
    const phase = alert.kind === 'legal_review' ? `Legal review · ${timing[alert.phase]}` :
      alert.audience === 'reviewer' ? 'Overdue escalation' : timing[alert.phase];
    const recipient = alert.recipient ?? 'Reviewer queue';
    item.append(element('strong', `${phase} · ${recipient}`));
    item.append(element('p', `Due ${alert.due_date} · Created ${auditFormat.format(new Date(alert.created_at))} IST`, 'muted'));
    if (alert.acknowledged_at) {
      item.append(element('p', `Acknowledged by ${alert.acknowledged_by} · ${auditFormat.format(new Date(alert.acknowledged_at))} IST`, 'muted'));
    }
    return item;
  }));
}

function renderCaseLinks(links) {
  byId('related-cases').hidden = !links;
  if (!links) return;
  byId('no-case-links').hidden = links.length > 0;
  byId('case-links').replaceChildren(...links.map(link => {
    const item = element('li');
    const title = element(link.target_direction_id && !link.withdrawn_at ? 'a' : 'strong', link.related_case_reference);
    if (title.tagName === 'A') {
      title.href = `#direction-${link.target_direction_id}`;
      title.className = 'source-link';
    }
    const label = linkKinds[link.kind];
    item.append(title, element('p', link.withdrawn_at ? `${label} · Withdrawn` : label));
    item.append(element('p', `Verified by ${link.verified_by} · ${auditFormat.format(new Date(link.verified_at))} IST`, 'muted'));
    item.append(element('p', link.evidence_reference, 'muted'));
    if (link.withdrawn_at) {
      item.append(element('p', `Withdrawn by ${link.withdrawn_by} · ${auditFormat.format(new Date(link.withdrawn_at))} IST`, 'muted'));
      item.append(element('p', link.withdrawal_reason));
    }
    return item;
  }));
  const active = links.filter(link => !link.withdrawn_at);
  byId('withdraw-link-form').hidden = active.length === 0;
  byId('link-selection').replaceChildren(new Option('Choose a link', ''), ...active.map(link =>
    new Option(`${link.related_case_reference} · ${linkKinds[link.kind]}`, link.id)));
}

function renderComparisonOptions(record) {
  const section = byId('case-comparison');
  section.hidden = !aiAvailable || !Array.isArray(record.case_links);
  byId('compare-form').reset();
  byId('comparison-results').replaceChildren();
  byId('comparison-status').textContent = '';
  if (section.hidden) return;
  const normalize = value => value.normalize('NFKC').toLowerCase().trim().replace(/\s+/g, ' ').replace(/\s*\/\s*/g, '/');
  const current = normalize(record.case_reference);
  const options = directions.filter(item => normalize(item.case_reference) !== current);
  byId('comparison-cases').replaceChildren(...options.map(item =>
    new Option(`${item.case_reference} · Direction ${item.id}`, item.id)));
  byId('compare-form').hidden = options.length === 0;
  if (!options.length) byId('comparison-status').textContent = 'Register another case to compare its source excerpts.';
}

function renderComparison(result, record) {
  const count = result.suggestions.length;
  byId('comparison-status').textContent = count ?
    `${result.model} suggested ${count} possible case ${count === 1 ? 'link' : 'links'}.` :
    'No supported links were found in the selected excerpts.';
  byId('comparison-results').replaceChildren(...result.suggestions.map(suggestion => {
    const row = element('li');
    const heading = element('a', suggestion.case_reference, 'source-link');
    heading.href = `#direction-${suggestion.target_id}`;
    const source = suggestion.source_excerpt;
    const target = suggestion.target_excerpt;
    row.append(heading, element('p', suggestion.reason), element('strong', `${record.case_reference} · Page ${source.page}`),
      element('blockquote', source.quote), element('strong', `${suggestion.case_reference} · Page ${target.page}`),
      element('blockquote', target.quote));
    const use = element('button', 'Use case number in review');
    use.type = 'button';
    use.addEventListener('click', () => {
      byId('related-number').value = suggestion.case_reference;
      byId('related-kind').value = '';
      byId('related-source').value = '';
      byId('related-number').focus();
    });
    row.append(use);
    return row;
  }));
}

function renderAdvocateAccess(grants) {
  const canManage = account?.role === 'reviewer' && Array.isArray(grants);
  byId('advocate-access').hidden = !canManage;
  if (!canManage) return;
  const active = grants.filter(grant => !grant.revoked_at);
  const eligible = activeAdvocates.filter(username => !active.some(grant => grant.advocate === username));
  byId('no-advocate-grants').hidden = grants.length > 0;
  byId('advocate-grants').replaceChildren(...grants.map(grant => {
    const item = element('li');
    item.append(element('strong', grant.advocate));
    item.append(element('p', `Granted by ${grant.granted_by} · ${auditFormat.format(new Date(grant.granted_at))} IST`, 'muted'));
    item.append(element('p', grant.grant_reference));
    if (grant.revoked_at) {
      item.append(element('p', `Revoked by ${grant.revoked_by} · ${auditFormat.format(new Date(grant.revoked_at))} IST`, 'muted'));
      item.append(element('p', grant.revocation_reason));
    }
    return item;
  }));
  byId('grant-advocate-form').hidden = eligible.length === 0;
  byId('revoke-advocate-form').hidden = active.length === 0;
  byId('grant-advocate').replaceChildren(new Option('Choose an advocate', ''), ...eligible.map(name => new Option(name, name)));
  byId('revoke-advocate').replaceChildren(new Option('Choose an advocate', ''), ...active.map(grant => new Option(grant.advocate, grant.id)));
}

function renderDetail(record) {
  selected = record;
  const advocate = account?.role === 'panel_advocate';
  for (const a of document.querySelectorAll('[data-packet]')) {
    a.href = '/api/eoffice/' + record.id + '/' + a.dataset.packet;
  }
  byId('efile-export').hidden = Boolean(account && account.role !== 'reviewer');
  byId('efile-export').onclick = () => window.location.assign('/api/eoffice/' + record.id + '/efile');
  const nicButton = byId('nic-preview');
  nicButton.hidden = byId('efile-export').hidden;
  nicButton.onclick = async () => {
    const dialog = byId('nic-dialog');
    const status = byId('nic-status');
    const output = byId('nic-payload');
    const link = byId('nic-download');
    if (link.href) URL.revokeObjectURL(link.href);
    link.removeAttribute('href');
    link.hidden = true;
    output.textContent = '';
    status.textContent = 'Loading preview…';
    dialog.showModal();
    const controller = new AbortController();
    dialog.addEventListener('close', () => {
      controller.abort();
      if (link.href) URL.revokeObjectURL(link.href);
      link.removeAttribute('href');
    }, {once: true});
    try {
      const response = await fetch('/api/eoffice/' + record.id + '/preview', {signal: controller.signal});
      if (!response.ok) throw new Error('Preview unavailable.');
      const preview = await response.json();
      if (controller.signal.aborted) return;
      const json = JSON.stringify(preview, null, 2);
      output.textContent = json;
      link.href = URL.createObjectURL(new Blob([json], {type: 'application/json'}));
      link.hidden = false;
      status.textContent = '';
    } catch (failure) {
      if (!controller.signal.aborted) status.textContent = failure.message;
    }
  };
  byId('handoff').hidden = account?.role !== 'reviewer';
  byId('eoffice').href = '/api/eoffice/' + record.id;
  const caseReport = byId('case-report');
  caseReport.hidden = Boolean(account && account.role !== 'reviewer');
  caseReport.href = `/register/${record.id}/report`;
  byId('detail-title').textContent = record.case_reference;
  byId('record-state').textContent = `${states[record.status]} · ${timing[record.due_state]}`;
  byId('direction').textContent = record.direction;
  const fields = [
    ['Assignment', record.officer ? `${record.wing} · ${record.officer}` : record.wing],
    ['Verified due date', record.due_date ?? 'Unconfirmed'],
    ['Deadline basis', record.deadline_basis],
    ['Direction type', directionTypes[record.direction_type] ?? 'Unclassified'],
    ['Case filing date', record.case_filed_date ?? 'Unconfirmed'],
  ];
  if (record.reviewer) fields.push(['Reviewed by', record.reviewer]);
  if (record.property_reference) fields.push(['Property reference', record.property_reference]);
  if (record.layout_name) fields.push(['Verified layout', record.layout_name]);
  if (record.review_note) fields.push(['Review note', record.review_note]);
  if (record.deadline_calculation) fields.push(['Calendar calculation', window.describeDeadline(record.deadline_calculation)]);
  if (record.legal_review) {
    const review = record.legal_review;
    fields.push(['Legal Cell decision', legalReviewChoices[review.choice]], ['Legal review or limitation date', review.review_by ?? 'Unconfirmed'],
      ['Legal review reference', review.reference]);
  }
  byId('metadata').replaceChildren(...fields.flatMap(([label, value]) => [element('dt', label), element('dd', value)]));
  byId('document-name').textContent = record.document_name;
  const orderSources = [...record.evidence.sources, ...(record.evidence.adoption_sources ?? []).map(source => ({...source, context: true}))];
  byId('sources').replaceChildren(...orderSources.map(source => {
    const block = element('div', '', 'source');
    const method = {ocr:' · OCR', openai_ocr:' · OpenAI transcription'}[source.method] ?? '';
    const label = `${source.context ? 'Possible adoption wording · ' : ''}Page ${source.page}${method}`;
    const heading = record.retained_source_url ? element('a', label, 'source-link') : element('strong', label);
    if (record.retained_source_url) {
      heading.href = record.retained_source_url + '#page=' + source.page;
      heading.target = '_blank';
      heading.rel = 'noopener';
    }
    block.append(heading, element('blockquote', source.excerpt));
    return block;
  }));
  form.reset();
  byId('support-upload').hidden = !record.support_upload_url;
  byId('support-status').textContent = '';
  byId('action-status').textContent = '';
  const officer = account?.role === 'officer';
  byId('record-actions').hidden = advocate;
  byId('action-history').hidden = advocate;
  byId('record-alerts').hidden = advocate;
  form.hidden = advocate || (officer && ['superseded', 'completed'].includes(record.status));
  byId('closed-message').hidden = !form.hidden;
  byId('closed-message').textContent = record.status === 'superseded' ? 'This direction was superseded by a later action.' : 'A reviewer can reopen this direction.';
  let available = ['progress', 'assign', 'deadline', 'classify', 'complete', 'supersede'];
  if (Object.keys(legalReviewChoices).length) available.splice(3, 0, 'legal_review');
  if (record.status === 'completed') available = ['reopen', 'classify'];
  if (record.status === 'superseded') available = ['classify'];
  if (officer) available = ['progress'];
  byId('action').replaceChildren(...available.map(key => {
    const option = element('option', actionLabels[key]);
    option.value = key;
    return option;
  }));
  byId('new-wing').value = record.wing;
  byId('new-officer').value = record.officer;
  byId('new-date').value = record.due_date ?? '';
  byId('new-basis').value = record.deadline_basis;
  byId('new-type').value = record.direction_type;
  byId('new-filed-date').value = record.case_filed_date ?? '';
  byId('new-layout-name').value = record.layout_name ?? '';
  byId('legal-review-choice').value = record.legal_review?.choice ?? '';
  resetProjection();
  byId('limit-days').disabled = false;
  byId('legal-review-by').value = record.legal_review?.review_by ?? '';
  appliedCalculation = record.deadline_calculation;
  deadlinePreview.set(record.evidence.deadlines ?? [], `/api/register/${record.id}/deadline-preview`);
  actionFields();
  renderHistory(record.events ?? []);
  renderAlertHistory(record.deadline_alerts ?? []);
  byId('case-link-form').reset();
  const suggestions = byId('link-suggestions');
  suggestions.replaceChildren();
  const matches = new Map();
  for (const source of orderSources) {
    const pattern = /\b(W\.?\s*A\.?|Writ\s+Appeal|C\.?\s*C\.?\s*C\.?)(?:\s*\([A-Z]+\))?\s*(?:No\.?\s*)?\d{1,6}\s*(?:of|\/)\s*\d{4}\b/gi;
    for (const match of source.excerpt.matchAll(pattern)) {
      if (match[0].toLowerCase() !== record.case_reference.toLowerCase()) {
        matches.set(match[0], {page: source.page, kind: /^c/i.test(match[1]) ? 'contempt' : 'pending'});
      }
    }
  }
  for (const [reference, suggestion] of matches) {
    const button = element('button', 'Check ' + reference + ' · page ' + suggestion.page);
    button.type = 'button';
    button.onclick = () => {
      byId('related-number').value = reference;
      byId('related-kind').value = suggestion.kind;
      byId('related-source').focus();
    };
    suggestions.append(button);
  }
  byId('withdraw-link-form').reset();
  byId('related-status').textContent = '';
  renderCaseLinks(record.case_links);
  renderComparisonOptions(record);
  byId('priority-review').hidden = !priorityReviewAvailable || !Array.isArray(record.case_links) || record.due_state === 'closed';
  byId('priority-review-form').reset();
  byId('priority-review-basis').replaceChildren();
  byId('priority-review-status').textContent = '';
  byId('grant-advocate-form').reset();
  byId('revoke-advocate-form').reset();
  byId('advocate-status').textContent = '';
  renderAdvocateAccess(record.case_advocates);
  byId('detail').hidden = false;
  renderList();
}

async function loadList() {
  const {directions: items} = await request('/api/register');
  directions = items;
  renderList();
}

async function openSelected() {
  const requestId = ++detailRequest;
  const match = /^#direction-([1-9]\d{0,17})$/.exec(window.location.hash);
  byId('detail').hidden = true;
  byId('status').textContent = '';
  selected = null;
  renderList();
  if (!match) return;
  try {
    const record = await request(`/api/register/${match[1]}`);
    if (requestId === detailRequest) renderDetail(record);
  } catch (error) {
    if (requestId === detailRequest) byId('status').textContent = error.message;
  }
}

byId('support-document').addEventListener('change', async event => {
  const input = event.target;
  const file = input.files[0];
  const record = selected;
  if (!file || !record?.support_upload_url) return;
  const status = byId('support-status');
  const button = form.querySelector('button[type="submit"]');
  button.disabled = true;
  status.textContent = 'Attaching supporting PDF…';
  try {
    const response = await fetch(record.support_upload_url, {
      method: 'POST', headers: {'Content-Type': 'application/pdf'}, body: file,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    if (record !== selected) return;
    form.elements.evidence_reference.value = result.reference;
    status.textContent = 'PDF retained. Save the action to record its reference.';
  } catch (error) {
    status.textContent = error.message;
  } finally {
    input.value = '';
    button.disabled = false;
  }
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  const record = selected;
  if (!record) return;
  const button = form.querySelector('button[type="submit"]');
  const status = byId('action-status');
  button.disabled = true;
  status.textContent = 'Saving…';
  const body = {...Object.fromEntries(new FormData(form)), version: record.version};
  if (body.action === 'legal_review' && (byId('limit-rule').value !== 'manual' || projectedLimit)) {
    if (!projectedLimit || !byId('limit-confirm').checked) {
      status.textContent = 'Calculate and confirm the limitation date before saving.';
      button.disabled = false;
      return;
    }
    body.limitation = projectedLimit;
    body.confirm_limitation = true;
  }
  if (body.action === 'deadline' && appliedCalculation) {
    body.deadline_projection = {
      deadline_index: appliedCalculation.deadline_index, trigger_date: appliedCalculation.trigger_date,
    };
  }
  try {
    const updated = await request(`/api/register/${record.id}/events`, body);
    if (selected?.id === record.id) {
      const refreshed = await request('/api/register/' + updated.id);
      if (selected?.id === record.id) renderDetail(refreshed);
      byId('record-state').textContent += ' · Action saved';
    }
  } catch (error) {
    if (selected?.id === record.id) status.textContent = error.message;
    return;
  } finally {
    button.disabled = false;
  }
  try {
    await loadList();
  } catch (error) {
    byId('status').textContent = `Action saved. ${error.message}`;
  }
});

function bindCaseForm(id, {action, endpoint, dataKey, render, message}) {
  const linkForm = byId(id);
  linkForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (!selected) return;
    const recordId = selected.id;
    const openRequest = detailRequest;
    const section = linkForm.closest('section');
    const status = section.querySelector('[role="status"]');
    const body = {...Object.fromEntries(new FormData(linkForm)), action};
    if (body.link_id !== undefined) body.link_id = Number(body.link_id);
    if (body.grant_id !== undefined) body.grant_id = Number(body.grant_id);
    const buttons = section.querySelectorAll('form button');
    for (const button of buttons) button.disabled = true;
    status.textContent = 'Saving…';
    try {
      const updated = await request(`/api/register/${recordId}/${endpoint}`, body);
      if (openRequest === detailRequest) {
        selected[dataKey] = updated[dataKey];
        linkForm.reset();
        render(updated[dataKey]);
        status.textContent = message;
      }
    } catch (error) {
      if (openRequest === detailRequest) status.textContent = error.message;
    } finally {
      for (const button of buttons) button.disabled = false;
    }
  });
}

const caseLinkForm = {endpoint: 'case-links', dataKey: 'case_links', render: renderCaseLinks};
const advocateAccessForm = {endpoint: 'advocate-access', dataKey: 'case_advocates', render: renderAdvocateAccess};
bindCaseForm('case-link-form', {...caseLinkForm, action: 'verify', message: 'Case link verified.'});
bindCaseForm('withdraw-link-form', {...caseLinkForm, action: 'withdraw', message: 'Case link withdrawn.'});
bindCaseForm('grant-advocate-form', {...advocateAccessForm, action: 'grant', message: 'Case access granted.'});
bindCaseForm('revoke-advocate-form', {...advocateAccessForm, action: 'revoke', message: 'Case access revoked.'});
byId('compare-form').addEventListener('submit', async event => {
  event.preventDefault();
  const record = selected;
  if (!record) return;
  const openRequest = detailRequest;
  const status = byId('comparison-status');
  const button = event.currentTarget.querySelector('button[type="submit"]');
  const directionIds = Array.from(byId('comparison-cases').selectedOptions, option => Number(option.value));
  if (directionIds.length > 4) {
    status.textContent = 'Select up to four case records.';
    return;
  }
  const confirmed = byId('comparison-confirm').checked;
  byId('comparison-confirm').checked = false;
  byId('comparison-results').replaceChildren();
  button.disabled = true;
  status.textContent = 'Comparing selected excerpts…';
  try {
    const result = await request(`/api/register/${record.id}/case-comparison`, {
      direction_ids: directionIds, confirmed_public_or_synthetic: confirmed,
    });
    if (openRequest === detailRequest) renderComparison(result, record);
  } catch (error) {
    if (openRequest === detailRequest) status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
byId('priority-review-form').addEventListener('submit', async event => {
  event.preventDefault();
  const record = selected;
  if (!record) return;
  const openRequest = detailRequest;
  const status = byId('priority-review-status');
  const basis = byId('priority-review-basis');
  const button = event.currentTarget.querySelector('button[type="submit"]');
  const confirmed = byId('priority-review-confirm').checked;
  byId('priority-review-confirm').checked = false;
  basis.replaceChildren();
  status.textContent = 'Checking verified factors…';
  button.disabled = true;
  try {
    const result = await request(`/api/register/${record.id}/priority-review`, {
      confirmed_public_or_synthetic: confirmed,
    });
    if (openRequest !== detailRequest) return;
    const messages = {
      openai: 'OpenAI suggested a review focus from the verified factors.',
      register: 'One verified factor applies.',
      unavailable: result.warning || 'OpenAI was unavailable. The verified factors are shown below.',
    };
    status.textContent = messages[result.status];
    basis.replaceChildren(...result.basis.map(factor => {
      const item = element('li');
      const linked = factor.key === 'contempt_link';
      const link = element('button', linked ? 'Show verified case links' : 'Show verified deadline');
      link.type = 'button';
      link.addEventListener('click', () => byId(linked ? 'related-cases' : 'metadata').scrollIntoView());
      if (factor.key === result.focus) item.append(element('strong', 'Suggested review focus'));
      item.append(element('p', factor.fact), link);
      if (factor.key === result.focus) item.append(element('p', factor.review));
      return item;
    }));
  } catch (error) {
    if (openRequest === detailRequest) status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
byId('case-search').addEventListener('input', renderList);
byId('filter').addEventListener('change', renderList);
byId('action').addEventListener('change', actionFields);
byId('new-date').addEventListener('input', () => {
  if (appliedCalculation?.projected_due_date !== byId('new-date').value) appliedCalculation = null;
});
window.bdaIdentity.then(async identity => {
  account = identity.account;
  aiAvailable = Boolean(identity.ai_available);
  priorityReviewAvailable = Boolean(identity.priority_review_available);
  activeAdvocates = identity.advocates ?? [];
  directionTypes = identity.direction_types ?? {};
  legalReviewChoices = identity.legal_review_choices ?? {};
  byId('legal-review-choice').replaceChildren(new Option('Choose a decision', ''), ...Object.entries(legalReviewChoices)
    .map(([value, label]) => new Option(label, value)));
  byId('legal-pending-filter').hidden = !Object.keys(legalReviewChoices).length;
  if (account) byId('actor-note').textContent = 'Actions are recorded under your signed-in account.';
  window.addEventListener('hashchange', openSelected);
  await loadList();
  await openSelected();
  // Other people (officers, reviewers) update the same register. When this tab comes
  // back into view, pick up their changes, unless the user is part-way through a form.
  let typing = false;
  byId('detail').addEventListener('input', () => { typing = true; });
  byId('detail').addEventListener('submit', () => { typing = false; }, true);
  window.addEventListener('hashchange', () => { typing = false; });
  document.addEventListener('visibilitychange', async () => {
    if (document.hidden) return;
    try {
      await loadList();
      const current = selected;
      if (!current || typing) return;
      const fresh = await request('/api/register/' + current.id);
      if (selected?.id === current.id && fresh.version !== current.version) renderDetail(fresh);
    } catch {
      // A failed background refresh leaves the current view in place.
    }
  });
}).catch(error => { byId('status').textContent = error.message; });

let projectedLimit = null;
let limitRequest = 0;

function resetProjection() {
  limitRequest++;
  projectedLimit = null;
  byId('limit-confirm').checked = false;
  byId('limit-confirm-box').hidden = true;
  byId('limit-result').textContent = 'Verify the applicable rule and court calendar before saving.';
}

for (const id of ['limit-rule', 'limit-start', 'limit-days', 'limit-closed', 'limit-excluded', 'legal-review-by']) {
  byId(id).addEventListener('input', () => {
    if (projectedLimit && id !== 'legal-review-by') byId('legal-review-by').value = '';
    resetProjection();
    byId('limit-days').disabled = byId('limit-rule').value !== 'manual';
  });
}

byId('limit-apply').addEventListener('click', async () => {
  resetProjection();
  const ticket = limitRequest;
  const inputs = {
    article: byId('limit-rule').value, start: byId('limit-start').value,
    days: byId('limit-days').valueAsNumber, excluded: byId('limit-excluded').valueAsNumber,
    closed: byId('limit-closed').value.split(',').map(day => day.trim()).filter(Boolean),
  };
  try {
    const projection = await request('/api/limitation', inputs);
    if (ticket !== limitRequest) return;
    projectedLimit = projection;
    byId('legal-review-by').value = projection.filing;
    byId('limit-result').textContent = projection.days + ' days → ' + projection.base +
      ' · With exclusions ' + projection.expiry + ' · Filing date ' + projection.filing;
    byId('limit-confirm-box').hidden = false;
    if (!byId('action-note').value) byId('action-note').value = 'Legal Cell limitation review';
  } catch (error) {
    if (ticket === limitRequest) byId('limit-result').textContent = error.message;
  }
});

byId('wing-filter')?.addEventListener('change', renderList);
