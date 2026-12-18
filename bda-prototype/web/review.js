const byId = id => document.getElementById(id);
const upload = byId('upload');
const choose = byId('choose');
const sample = byId('sample');
const useOpenAI = byId('use-openai');
const scanPage = byId('scan-page');
const exportButton = byId('export');
const form = byId('review-form');
const registerForm = byId('register-form');
const reviews = new Map();
const drafts = new Map();
const registered = new Map();
const calculations = new Map();
const labels = {
  pending: 'Pending',
  verified: 'Direction verified',
  needs_context: 'Needs context',
  dismissed: 'Dismissed',
};

let report;
let documentName;
let originalUrl;
let selected;

window.kavachOpenOrder = analyze;

window.bdaIdentity.then(identity => {
  byId('court-lookup').hidden = identity.account?.role !== 'reviewer';
  byId('openai-option').hidden = !identity.ai_available;
});

function syncOCR() {
  byId('local-ocr').disabled = useOpenAI.checked;
  byId('full-ocr').disabled = useOpenAI.checked || !byId('local-ocr').checked;
  byId('local-page').disabled = byId('full-ocr').disabled || byId('full-ocr').checked;
}
for (const control of [useOpenAI, byId('local-ocr'), byId('full-ocr')]) {
  control.addEventListener('change', syncOCR);
}
syncOCR();

useOpenAI.addEventListener('change', () => {
  byId('scan-page-option').hidden = !useOpenAI.checked;
  scanPage.disabled = !useOpenAI.checked;
  if (!useOpenAI.checked) scanPage.value = '';
});

const deadlinePreview = window.createDeadlinePreview(byId('deadline-preview'), calculation => {
  if (!selected) return;
  calculations.set(selected.id, calculation);
  const dateInput = byId('verified-date');
  dateInput.value = calculation.projected_due_date;
  dateInput.dispatchEvent(new Event('input', {bubbles: true}));
});

function makeElement(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

function sourceLink(label, page) {
  const link = makeElement('a', label, 'source-link');
  link.href = `${originalUrl}#page=${page}`;
  link.target = '_blank';
  link.rel = 'noopener';
  return link;
}

function showQueue() {
  const completed = [...reviews.values()].filter(review => review.decision !== 'pending').length;
  const pages = `${report.page_count} ${report.page_count === 1 ? 'page' : 'pages'}`;
  byId('summary').textContent = `${pages} · ${report.candidates.length} candidates · ${completed} reviewed`;
  const queue = byId('queue');
  queue.replaceChildren();
  for (const candidate of report.candidates) {
    const pressed = candidate.id === selected?.id;
    const label = labels[reviews.get(candidate.id)?.decision ?? 'pending'];
    const item = makeElement('li', '');
    const button = makeElement('button', '', 'queue-button');
    button.type = 'button';
    button.setAttribute('aria-current', pressed ? 'true' : 'false');
    const excerpt = candidate.direction.length > 88 ? `${candidate.direction.slice(0, 88)}…` : candidate.direction;
    button.append(makeElement('span', `${candidate.id} · ${label}`, 'queue-label'), makeElement('span', excerpt));
    button.addEventListener('click', () => showCandidate(candidate));
    item.append(button);
    queue.append(item);
  }
  if (!report.candidates.length) queue.append(makeElement('li', 'No candidates detected.', 'queue-empty'));
}

function formValues() {
  const calculation = calculations.get(selected.id);
  return {
    decision: byId('decision').value,
    verified_direction: byId('verified-direction').value.trim(),
    verified_scan: !byId('scan-review').hidden && byId('verified-scan').checked,
    verified_due_date: byId('verified-date').value || null,
    note: byId('note').value.trim(),
    deadline_projection: calculation ? {deadline_index: calculation.deadline_index, trigger_date: calculation.trigger_date} : null,
  };
}

function renderCaseMetadata() {
  const panel = byId('case-metadata');
  const list = byId('metadata-list');
  const meta = report?.case_metadata;
  list.replaceChildren();
  if (!meta) {
    panel.hidden = true;
    return;
  }
  const rows = [
    ['Case reference', meta.case_references],
    ['Neutral citation', meta.neutral_citations],
    ['Order date', meta.order_dates],
    ['Layout', meta.layout_names],
    ['Survey numbers', meta.survey_numbers],
    ['Site numbers', meta.site_numbers],
  ].filter(([, items]) => Array.isArray(items) && items.length);
  if (!rows.length) {
    panel.hidden = true;
    return;
  }
  for (const [label, items] of rows) {
    const group = makeElement('div', '', 'metadata-item');
    group.append(makeElement('dt', label));
    const dd = makeElement('dd', '');
    for (const item of items.slice(0, 3)) {
      const chip = sourceLink(`${item.value} (p. ${item.page})`, item.page);
      chip.className = 'meta-chip';
      dd.append(chip);
    }
    group.append(dd);
    list.append(group);
  }
  panel.hidden = false;
}

function showCandidate(candidate) {
  if (candidate?.id !== selected?.id) {
    registerForm.reset();
    byId('register-status').textContent = '';
  }
  selected = candidate;
  window.sourceView.show(candidate);
  byId('review-receipt').textContent = reviews.get(candidate?.id)?.receipt ?? '';
  byId('candidate').hidden = !candidate;
  byId('empty').hidden = Boolean(candidate);
  byId('open-original').href = originalUrl;
  showQueue();
  if (!candidate) return;
  const {evidence_token, ...evidenceCandidate} = candidate;
  deadlinePreview.set(candidate.deadlines, '/api/deadlines/preview', {
    document_sha256: report.document_sha256, evidence_token, candidate: evidenceCandidate,
  });

  byId('detail-title').textContent = `Candidate ${candidate.id}`;
  byId('direction').textContent = candidate.direction;
  const proposal = report.structured_order?.operative_directions.find(item => item.candidate_id === candidate.id);
  const flags = [candidate.actor_mention ? `Party mentioned: ${candidate.actor_mention}` : 'Verify the responsible party'];
  if (proposal?.action_type) flags.push('Proposed action for review: ' + proposal.action_type);
  if (candidate.model_suggestion) {
    flags.push(`OpenAI suggestion · ${candidate.model_suggestion.model}`);
    if (candidate.model_suggestion.context === 'uncertain') flags.push('Verify whether this excerpt contains an operative direction');
  }
  if (candidate.conditional) flags.push('Check the condition and date trigger');
  if (candidate.quoted_context) flags.push('Quoted wording. Check whether the order adopts it.');
  if (candidate.earlier_order_context) flags.push('Earlier order referenced. Verify whether it applies to this case.');
  byId('flags').textContent = flags.join(' · ');

  const routingBox = byId('routing-suggestion');
  const routing = candidate.routing_suggestion;
  if (routing) {
    byId('routing-summary').textContent = `Suggested routing: ${routing.suggested_wing} · ${routing.suggested_direction_label}`;
    const evidenceParts = [];
    if (routing.wing_evidence) evidenceParts.push(`Wing cue: ${routing.wing_evidence}`);
    if (routing.type_evidence) evidenceParts.push(`Type cue: ${routing.type_evidence}`);
    evidenceParts.push('Verify before assigning.');
    byId('routing-evidence').textContent = evidenceParts.join(' · ');
    routingBox.hidden = false;
  } else {
    routingBox.hidden = true;
  }

  const deadlines = byId('deadlines');
  deadlines.replaceChildren();
  for (const deadline of candidate.deadlines) {
    const item = makeElement('li', deadline.phrase);
    if (deadline.requires_trigger_verification) {
      let text = 'Confirm the event that governs this deadline.';
      if (deadline.trigger_context) text = `Verify the date for “${deadline.trigger_context}”.`;
      else if (deadline.trigger && deadline.trigger_context !== null) text = 'Verify when this trigger occurred.';
      item.append(makeElement('span', text, 'muted'));
    }
    deadlines.append(item);
  }
  if (!candidate.deadlines.length) deadlines.append(makeElement('li', 'No deadline wording detected for this item.'));

  const sources = byId('sources');
  sources.replaceChildren();
  const orderSources = [...candidate.sources, ...(candidate.adoption_sources ?? []).map(source => ({...source, context: true}))];
  byId('scan-review').hidden = !orderSources.some(source => ['openai_ocr', 'ocr'].includes(source.method));
  for (const source of orderSources) {
    const method = {ocr:' · OCR', openai_ocr:' · OpenAI transcription'}[source.method] ?? '';
    const label = `${source.context ? 'Possible adoption wording · ' : ''}Open page ${source.page}${method}`;
    const block = makeElement('div', '', 'source');
    block.append(sourceLink(label, source.page), makeElement('blockquote', source.excerpt));
    sources.append(block);
  }

  const draft = drafts.get(candidate.id);
  const review = draft ?? reviews.get(candidate.id);
  byId('verified-direction').value = review?.verified_direction ?? candidate.direction;
  byId('verified-scan').checked = review?.verified_scan ?? false;
  byId('decision').value = review?.decision ?? 'pending';
  byId('verified-date').value = review?.verified_due_date ?? '';
  byId('note').value = review?.note ?? '';
  byId('review-status').textContent = draft ? 'Unsaved changes' : '';
  showRegistration();
}

function showRegistration() {
  const recordId = registered.get(selected.id);
  const ready = reviews.get(selected.id)?.decision === 'verified' && !drafts.has(selected.id);
  byId('register-panel').hidden = !recordId && !ready;
  registerForm.hidden = Boolean(recordId);
  const meta = report?.case_metadata;
  const hasPrefill = Boolean(selected?.routing_suggestion || meta?.primary_case_reference || meta?.primary_property_reference || meta?.primary_layout_name);
  byId('apply-triage').hidden = Boolean(recordId) || !hasPrefill;
  const link = byId('register-link');
  link.hidden = !recordId;
  if (recordId) link.href = `/register#direction-${recordId}`;
}

byId('apply-triage').addEventListener('click', () => {
  if (!selected || !report) return;
  const meta = report.case_metadata ?? {};
  const routing = selected.routing_suggestion ?? {};
  if (meta.primary_case_reference && !byId('case-reference').value.trim()) {
    byId('case-reference').value = meta.primary_case_reference;
  }
  if (meta.primary_property_reference && !byId('property-reference').value.trim()) {
    byId('property-reference').value = meta.primary_property_reference;
  }
  const layoutInput = byId('layout-name');
  if (meta.primary_layout_name && !layoutInput.disabled && !layoutInput.value.trim()) {
    layoutInput.value = meta.primary_layout_name;
  }
  if (routing.suggested_wing && !byId('wing').value.trim()) {
    byId('wing').value = routing.suggested_wing;
  }
  if (routing.suggested_direction_type) {
    const typeSelect = byId('registered-type');
    if (typeSelect.value === 'unclassified' && [...typeSelect.options].some(o => o.value === routing.suggested_direction_type)) {
      typeSelect.value = routing.suggested_direction_type;
    }
  }
  byId('register-status').textContent = 'Suggested fields filled from order evidence. Verify every field before registering.';
});

async function analyze(file, name, intake = null) {
  if (!file || choose.disabled) return;
  const status = byId('status');
  const error = byId('error');
  if ((reviews.size || drafts.size) && !window.confirm('Open a new order and clear the current review? Export it first if you need a copy.')) return;
  error.hidden = true;
  if (!file.size || file.size > 20 * 1024 * 1024) {
    error.textContent = 'Choose a PDF up to 20 MB.';
    error.hidden = false;
    return;
  }

  if (byId('local-ocr').checked && !useOpenAI.checked && !byId('local-page').reportValidity()) return;
  const withAI = useOpenAI.checked;
  if (withAI && !scanPage.checkValidity()) {
    scanPage.reportValidity();
    return;
  }
  const pageNumber = withAI ? scanPage.valueAsNumber : NaN;
  useOpenAI.checked = false;
  useOpenAI.dispatchEvent(new Event('change'));
  useOpenAI.disabled = true;
  status.textContent = withAI ? 'Reading the order with OpenAI suggestions…' : 'Reading the order…';
  choose.disabled = sample.disabled = true;
  try {
    const headers = {'Content-Type': 'application/pdf'};
    if (!withAI && byId('local-ocr').checked) {
      const full = byId('full-ocr').checked;
      headers['X-BDA-Local-OCR'] = full ? 'full' : 'yes';
      if (!full && byId('local-page').value) headers['X-BDA-Scan-Page'] = byId('local-page').value;
    }
    if (withAI) headers['X-BDA-Use-OpenAI'] = 'yes';
    if (Number.isInteger(pageNumber)) headers['X-BDA-Scan-Page'] = String(pageNumber);
    const response = await fetch('/api/extract', {
      method: 'POST', headers, body: file,
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error);

    if (originalUrl) URL.revokeObjectURL(originalUrl);
    originalUrl = URL.createObjectURL(new Blob([file], { type: 'application/pdf' }));
    byId('recent').hidden = true;
    if (byId('pending-queue')) byId('pending-queue').hidden = true;
    report = payload;
    window.sourceView.open(file, report, originalUrl);
    report.intake = intake ?? {source: byId('intake-source').value, reference: byId('intake-ref').value.trim()};
    if (payload.archive_entry?.portal) {
      report.intake = {source: payload.archive_entry.portal === 'eCourts' ? 'ecourts' : 'court', reference: payload.archive_entry.cnr};
    }
    byId('previous').hidden = !report.review_history?.length;
    byId('previous-list').replaceChildren(...(report.review_history ?? []).map(row =>
      makeElement('li', [row.reviewed_at, row.reviewer, row.candidate.id, row.decision, row.direction, row.due_date, row.note, row.receipt].filter(Boolean).join(' · '))));
    documentName = name;
    reviews.clear();
    drafts.clear();
    registered.clear();
    calculations.clear();
    registerForm.reset();
    byId('register-status').textContent = '';
    const structured = report.structured_order;
    byId('document-title').textContent = [name, structured?.case_number, structured?.disposal_date].filter(Boolean).join(' · ');
    const warnings = byId('warnings');
    warnings.replaceChildren(...report.warnings.map(message => makeElement('li', message)));
    warnings.hidden = !report.warnings.length;
    const scans = report.ocr_review ?? [];
    byId('ocr-panel').hidden = !scans.length;
    byId('ocr-summary').textContent = 'OCR transcripts · ' + scans.length + ' of ' + report.page_count + ' pages';
    byId('ocr-pages').replaceChildren(...scans.map(scan => {
      const section = document.createElement('details');
      section.append(makeElement('summary', 'Page ' + scan.page + ' · confidence ' + scan.confidence + '/100'),
                     sourceLink('Open original page', scan.page), makeElement('p', scan.text || 'No text recovered'));
      if (scan.kannada_suggestions?.length) {
        const hints = makeElement('ul', '');
        hints.lang = 'kn';
        for (const hint of scan.kannada_suggestions) {
          hints.append(makeElement('li', hint.observed + ' → ' + hint.suggested));
        }
        section.append(makeElement('strong', 'Suggested Kannada readings · check against the original'), hints);
      }
      return section;
    }));
    renderCaseMetadata();
    byId('results').hidden = false;
    const first = report.structured_order?.operative_directions[0]?.candidate_id;
    showCandidate(report.candidates.find(item => item.id === first) ?? report.candidates[0]);
    const statusLabel = report.ai_extraction?.status === 'completed' ? 'OpenAI-assisted review complete.' : 'Rule-based review complete.';
    status.textContent = `${statusLabel} Verify each candidate against the original order.`;
  } catch (failure) {
    status.textContent = '';
    error.textContent = failure.message || 'The order could not be processed.';
    error.hidden = false;
  } finally {
    choose.disabled = sample.disabled = false;
    useOpenAI.disabled = false;
  }
}

choose.addEventListener('click', () => upload.click());
upload.addEventListener('change', () => {
  const files = Array.from(upload.files);
  upload.value = '';
  byId('batch').replaceChildren();
  if (files.length > 1) {
    for (const file of files) {
      const button = document.createElement('button');
      button.textContent = file.name;
      button.onclick = () => analyze(file, file.name);
      byId('batch').append(button);
    }
  }
  if (files.length) analyze(files[0], files[0].name);
});

const samples = [
  [byId('try-sample'), '/sample.pdf', 'sample-order.pdf', false],
  [byId('try-scan'), '/sample-scan.pdf', 'sample-bilingual-scan.pdf', true],
];
window.bdaIdentity.then(identity => {
  const allowed = identity.mode === 'demo' || identity.account?.role === 'reviewer';
  for (const [button] of samples) button.hidden = !allowed;
}).catch(() => {});
for (const [button, path, name, scanned] of samples) {
  button.addEventListener('click', async () => {
    byId('error').hidden = true;
    for (const [other] of samples) other.disabled = true;
    try {
      const response = await fetch(path);
      if (!response.ok) throw new Error('Unable to load the sample order.');
      if (scanned && !useOpenAI.checked) {
        byId('local-ocr').checked = true;
        syncOCR();
      }
      await analyze(await response.blob(), name);
      if (!byId('results').hidden) byId('results').scrollIntoView({behavior: 'smooth'});
    } catch (error) {
      byId('error').textContent = error.message;
      byId('error').hidden = false;
    } finally {
      for (const [other] of samples) other.disabled = false;
    }
  });
}

sample.addEventListener('click', async () => {
  try {
    const identity = await window.bdaIdentity;
    if (identity.mode === 'demo') location.assign('/oversight#public');
    else {
      byId('court-lookup').open = true;
      byId('court-lookup').scrollIntoView();
    }
  } catch (error) {
    byId('error').textContent = error.message;
    byId('error').hidden = false;
  }
});

window.bdaIdentity.then(async identity => {
  const cnr = new URLSearchParams(location.hash.slice(1)).get('public');
  if (identity.mode !== 'demo' || !/^KAHC01[0-9]{10}$/.test(cnr)) return;
  try {
    const response = await fetch('/api/public-orders/' + cnr);
    if (!response.ok) throw new Error('Unable to open this public order.');
    await analyze(await response.blob(), cnr + '.pdf', {source:'court', reference:cnr});
    if (!byId('results').hidden) byId('results').scrollIntoView();
  } catch (error) {
    byId('error').textContent = error.message;
    byId('error').hidden = false;
  }
});

form.addEventListener('input', () => {
  const calculation = calculations.get(selected.id);
  if (calculation && calculation.projected_due_date !== byId('verified-date').value) calculations.delete(selected.id);
  drafts.set(selected.id, formValues());
  byId('review-receipt').textContent = '';
  byId('review-status').textContent = 'Unsaved changes';
  showRegistration();
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  const review = formValues();
  if (review.decision === 'verified' && !review.verified_direction) {
    byId('review-status').textContent = 'Enter the direction you verified.';
    return;
  }
  if (review.decision === 'verified' && !byId('scan-review').hidden && !review.verified_scan) {
    byId('review-status').textContent = 'Check the original scanned pages before verifying this direction.';
    return;
  }
  if (review.decision !== 'verified' && review.verified_due_date) {
    byId('review-status').textContent = 'Use a verified decision to record a confirmed date.';
    return;
  }
  const current = selected;
  let receipt;
  if (report.review_history) {
    const {evidence_token, ...candidate} = current;
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
      const response = await fetch('/api/reviews', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({...review, candidate, evidence_token, intake: report.intake,
                              document_sha256: report.document_sha256}),
      });
      const saved = await response.json();
      if (!response.ok) throw new Error(saved.error);
      if (current !== selected || JSON.stringify(review) !== JSON.stringify(formValues())) return;
      receipt = saved;
      report.review_history.push({...saved, candidate, decision:review.decision, direction:review.verified_direction,
        due_date:review.verified_due_date, note:review.note, verified_scan:review.verified_scan, intake:report.intake});
      byId('review-receipt').textContent = 'SHA-256 · ' + saved.receipt;
    } catch (error) {
      byId('review-status').textContent = error.message;
      return;
    } finally {
      button.disabled = false;
    }
  }
  drafts.delete(selected.id);
  reviews.set(selected.id, {...review, ...receipt});
  byId('review-status').textContent = 'Recorded by ' + receipt.reviewer + ' · ' + new Date(receipt.reviewed_at).toLocaleString('en-IN', {timeZone:'Asia/Kolkata'}) + ' IST';
  showQueue();
  showRegistration();
});

registerForm.addEventListener('submit', async event => {
  event.preventDefault();
  if (!selected || registerForm.hidden || drafts.has(selected.id)) return;
  const currentReport = report;
  const { evidence_token, ...candidate } = selected;
  const review = reviews.get(candidate.id);
  if (review?.decision !== 'verified') return;
  const status = byId('register-status');
  const submit = registerForm.querySelector('button[type="submit"]');
  submit.disabled = true;
  status.textContent = 'Saving the direction…';
  const body = {
    ...Object.fromEntries(new FormData(registerForm)),
    ...review,
    review_note: review.note,
    document_sha256: report.document_sha256,
    document_name: documentName,
    evidence_token,
    candidate,
  };
  try {
    const response = await fetch('/api/register', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
    });
    const saved = await response.json();
    if (!response.ok) throw new Error(saved.error);
    if (report === currentReport) registered.set(candidate.id, saved.id);
    if (report === currentReport && selected?.id === candidate.id) {
      status.textContent = saved.created ? 'Direction saved to the local register.' : 'This source direction is already in the register.';
      showRegistration();
    }
  } catch (failure) {
    if (report === currentReport && selected?.id === candidate.id) status.textContent = failure.message;
  } finally {
    submit.disabled = false;
  }
});

exportButton.addEventListener('click', () => {
  if (!report) return;
  if (drafts.size) {
    byId('status').textContent = 'Save outstanding review edits before exporting.';
    return;
  }
  const output = {
    ...report,
    document_name: documentName,
    candidates: report.candidates.map(({ evidence_token, ...candidate }) => ({
      ...candidate, review: reviews.get(candidate.id) ?? null,
    })),
  };
  const blob = new Blob([JSON.stringify(output, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'court-order-review.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  byId('status').textContent = 'Review JSON exported.';
});

async function courtRequest(endpoint, payload) {
  const response = await fetch('/api/court/' + endpoint, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error((await response.json()).error);
  return response;
}

byId('court-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const query = {cnr: byId('court-cnr').value.toUpperCase().replace(/[ -]/g, ''), year: byId('court-year').value};
  const status = byId('court-status');
  const results = byId('court-results');
  results.replaceChildren();
  status.textContent = 'Searching the public archive…';
  form.querySelector('button').disabled = true;
  try {
    const response = await courtRequest('search', query);
    const {orders, truncated} = await response.json();
    status.textContent = orders.length ? query.cnr + (truncated ? ' · First 100 entries' : '') : 'No archived orders found for this CNR and year.';
    for (const key of orders) {
      const name = key.split('/').pop();
      const button = makeElement('button', 'Review ' + name);
      button.onclick = async () => {
        button.disabled = true;
        try {
          const pdf = await courtRequest('download', {...query, key});
          await analyze(await pdf.blob(), name, {source: 'court', reference: key});
        } catch (error) {
          status.textContent = error.message;
        } finally {
          button.disabled = false;
        }
      };
      results.append(button);
    }
  } catch (error) {
    status.textContent = error.message;
  } finally {
    form.querySelector('button').disabled = false;
  }
});

byId('respondent-form').addEventListener('submit', async event => {
  event.preventDefault();
  const button = event.currentTarget.querySelector('button');
  const status = byId('respondent-status');
  const results = byId('respondent-results');
  const year = byId('respondent-year').value;
  results.hidden = true;
  button.disabled = true;
  status.textContent = 'Checking the public High Court index…';
  try {
    const response = await courtRequest('respondent', {year});
    const {matches} = await response.json();
    status.textContent = matches.length + ' disposed cases in ' + year;
    const select = byId('respondent-select');
    select.replaceChildren(...matches.map((item, index) =>
      new Option(item.disposal_date + ' · ' + item.case_number + ' · ' + item.respondent, index)));
    results.hidden = !matches.length;
    byId('open-match').onclick = async () => {
      const {key, cnr} = matches[select.value];
      await importCourtPDF('download', {year, cnr, key, respondent_search: true},
                           byId('open-match'), status, {source: 'public_archive', reference: key});
    };
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

async function importCourtPDF(endpoint, body, button, status, intake) {
  if (choose.disabled) return;
  button.disabled = true;
  status.textContent = 'Downloading order…';
  try {
    const response = await courtRequest(endpoint, body);
    status.textContent = 'Downloaded. Check the original before approval.';
    await analyze(await response.blob(), intake.reference.split('/').pop() || 'order.pdf', intake);
  } catch (error) {
    status.textContent = error.message + ' You can also upload the downloaded PDF.';
  } finally {
    button.disabled = false;
  }
}

byId('official-form').addEventListener('submit', async event => {
  event.preventDefault();
  const url = new URL(byId('official-url').value);
  await importCourtPDF('official', {url: url.href}, event.currentTarget.querySelector('button'),
                       byId('official-status'), {source: url.hostname, reference: url.pathname});
});
