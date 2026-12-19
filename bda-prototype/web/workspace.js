(() => {
  const get = id => document.getElementById(id);
  const make = (tag, text = '', cls = '') => {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = cls;
    return node;
  };
  const icons = {
    authority: 'M2 8 12 2l10 6v1H2z M5 12v6m5-6v6m4-6v6m5-6v6M3 21h18',
    '/': 'M6 3h8l4 4v6M14 3v5h4M6 3H4v18h9M8 12h4m-4 4h2m4 3 2 2 5-6',
    '/register': 'M3 5h7l2 3h9v12H3zM3 11h18',
    '/alerts': 'M5 16V9a7 7 0 0114 0v7l2 2H3zM10 21h4',
    '/oversight': 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
    calendar: 'M3 5h18v16H3zM3 10h18M8 3v4m8-4v4M8 14h1m5 0h1m-7 3h1',
    upload: 'M12 16V3m-5 5 5-5 5 5M4 14v6h16v-6',
    shield: 'M12 2 4 5v6q0 7 8 11 8-4 8-11V5zM8 11l3 3 5-6',
    menu: 'M3 5h18M3 12h18M3 19h18',
  };
  function icon(name) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    const path = document.createElementNS(svg.namespaceURI, 'path');
    path.setAttribute('d', icons[name]);
    svg.append(path);
    return svg;
  }
  const header = document.querySelector('.masthead-inner');
  const brand = header.firstElementChild;
  brand.className = 'brand';
  brand.prepend(icon('authority'));
  brand.append(make('small', 'Bangalore Development Authority'));
  const nav = header.querySelector('nav');
  const tools = make('div', '', 'utilities');
  const top = make('div', '', 'app-bar');
  const menu = make('button', '', 'menu');
  menu.setAttribute('aria-label', 'Navigation');
  menu.setAttribute('aria-expanded', 'false');
  menu.append(icon('menu'));
  menu.onclick = () => {
    menu.setAttribute('aria-expanded', document.body.classList.toggle('expanded'));
  };
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && document.body.classList.contains('expanded')) {
      menu.click();
      menu.focus();
    }
  });
  const today = new Date().toLocaleDateString('sv-SE', {timeZone: 'Asia/Kolkata'});
  const product = make('strong', 'KAVACH', 'app-product');
  product.setAttribute('aria-label', 'KAVACH (ಕವಚ)');
  top.append(menu, product, tools);
  const date = make('time','','work-date');
  date.dateTime = today;
  const updateDate = () => {
    date.textContent = new Date().toLocaleDateString(document.documentElement.lang==='kn'?'kn-IN':'en-IN',
      {timeZone:'Asia/Kolkata',weekday:'short',day:'numeric',month:'short',year:'numeric'});
  };
  updateDate();
  window.addEventListener('bda-language',updateDate);
  tools.before(date);
  document.body.prepend(top);
  const observer = new ResizeObserver(() => header.parentElement.style.setProperty('--bar-height', top.offsetHeight+'px'));
  observer.observe(top);
  const mode = make('span', 'Local workspace', 'mode');
  const footer = make('div', '', 'rail-footer');
  const privacy = make('div', '', 'privacy');
  privacy.append(icon('shield'), mode);
  const accountPanel = nav?.querySelector('#identity-panel');
  if (accountPanel) footer.append(accountPanel);
  footer.append(privacy);
  header.append(footer);
  if (!nav) { menu.hidden = true; return; }
  const calendar = make('button', 'Calendar');
  calendar.prepend(icon('calendar'));
  nav.querySelector('[href="/alerts"]').before(calendar);
  for (const link of nav.querySelectorAll('a')) link.prepend(icon(link.pathname));
  const label = make('span', '', 'user-label');
  tools.append(label);
  const dialog = make('dialog', '', 'cal-modal');
  dialog.setAttribute('aria-label', 'Compliance calendar');
  document.body.append(dialog);
  let month = new Date(today.slice(0, 7) + '-01T00:00:00Z');
  let selectedDay = null;
  let calWing = '';
  let currentCalendar;
  window.addEventListener('bda-language', () => {
    if (dialog.open && currentCalendar) showCalendar(currentCalendar);
  });

  function collectCalendarEvents(data, wingFilter) {
    const refToday = data.as_of || today;
    const byDate = new Map();
    const pushEvent = (dateStr, ev) => {
      if (!byDate.has(dateStr)) byDate.set(dateStr, []);
      byDate.get(dateStr).push(ev);
    };
    const entries = (data.entries || []).filter(item => item.due_state !== 'closed' && (!wingFilter || item.wing === wingFilter));
    for (const item of entries) {
      if (item.due_date) {
        const isOverdue = item.due_date < refToday;
        pushEvent(item.due_date, {
          date: item.due_date,
          kind: isOverdue ? 'overdue' : 'compliance',
          case_reference: item.case_reference,
          wing: item.wing,
          layout_name: item.layout_name,
          direction: item.direction,
          id: item.id,
          officer: item.officer,
        });
      }
      if (item.legal_review?.review_by) {
        pushEvent(item.legal_review.review_by, {
          date: item.legal_review.review_by,
          kind: 'legal',
          case_reference: item.case_reference,
          wing: item.wing,
          layout_name: item.layout_name,
          direction: item.direction,
          id: item.id,
          officer: item.officer,
        });
      }
    }
    // Fallback for oversight roles where entries is aggregate-only
    if (!data.entries && !wingFilter) {
      for (const row of data.calendar || []) {
        const isOverdue = row.date < refToday;
        pushEvent(row.date, {
          date: row.date,
          kind: row.kind === 'legal' ? 'legal' : (isOverdue ? 'overdue' : 'compliance'),
          case_reference: `${row.count} ${row.kind === 'legal' ? 'Legal review' : 'Compliance'} deadline${row.count > 1 ? 's' : ''}`,
          wing: 'BDA Aggregate',
          direction: 'Open compliance overview for wing breakdown.',
          id: null,
        });
      }
    }
    return byDate;
  }

  function showCalendar(data) {
    currentCalendar = data;
    const refToday = data.as_of || today;
    const locale = document.documentElement.lang === 'kn' ? 'kn-IN' : 'en-IN';
    const eventsByDate = collectCalendarEvents(data, calWing);

    // Header Bar
    const topBar = make('div', '', 'cal-top');
    const titleGroup = make('div', '', 'cal-title-group');
    const title = make('h2', month.toLocaleDateString(locale, {month: 'long', year: 'numeric', timeZone: 'UTC'}));
    const navSeg = make('div', '', 'cal-nav-seg');
    const prevBtn = make('button', '‹');
    prevBtn.setAttribute('aria-label', 'Previous month');
    prevBtn.onclick = () => { month.setUTCMonth(month.getUTCMonth() - 1); selectedDay = null; showCalendar(data); };
    const todayBtn = make('button', 'Today');
    todayBtn.onclick = () => { month = new Date(refToday.slice(0, 7) + '-01T00:00:00Z'); selectedDay = null; showCalendar(data); };
    const nextBtn = make('button', '›');
    nextBtn.setAttribute('aria-label', 'Next month');
    nextBtn.onclick = () => { month.setUTCMonth(month.getUTCMonth() + 1); selectedDay = null; showCalendar(data); };
    navSeg.append(prevBtn, todayBtn, nextBtn);
    titleGroup.append(title, navSeg);

    const rightControls = make('div', '', 'cal-controls');
    const wings = [...new Set((data.entries || []).map(e => e.wing).filter(Boolean))].sort();
    if (wings.length) {
      const wingSel = make('select', '', 'cal-wing-select');
      wingSel.setAttribute('aria-label', 'Filter calendar by wing');
      wingSel.append(new Option('All wings', ''), ...wings.map(w => new Option(w, w)));
      wingSel.value = calWing;
      wingSel.onchange = () => { calWing = wingSel.value; selectedDay = null; showCalendar(data); };
      rightControls.append(wingSel);
    }
    const syncLink = make('a', 'Sync (.ics)', 'cal-sync-btn');
    syncLink.href = '/api/calendar.ics';
    syncLink.download = 'KAVACH-BDA-deadlines.ics';
    const closeBtn = make('button', '✕', 'cal-close-btn');
    closeBtn.setAttribute('aria-label', 'Close calendar');
    closeBtn.onclick = () => dialog.close();
    rightControls.append(syncLink, closeBtn);
    topBar.append(titleGroup, rightControls);

    // Active Deadline Months + Legend Sub-Bar
    const monthCounts = new Map();
    for (const [dStr, list] of eventsByDate.entries()) {
      const ym = dStr.slice(0, 7);
      monthCounts.set(ym, (monthCounts.get(ym) || 0) + list.length);
    }
    const activeYm = month.toISOString().slice(0, 7);
    const subBar = make('div', '', 'cal-subbar');
    const jumpGroup = make('div', '', 'cal-jumps');
    if (monthCounts.size) {
      jumpGroup.append(make('span', 'Active months:', 'cal-jump-label'));
      for (const [ym, count] of [...monthCounts.entries()].sort((a, b) => b[0].localeCompare(a[0]))) {
        const dt = new Date(ym + '-01T00:00:00Z');
        const txt = `${dt.toLocaleDateString(locale, {month: 'short', year: 'numeric', timeZone: 'UTC'})} · ${count}`;
        const pill = make('button', txt, ym === activeYm ? 'cal-jump active' : 'cal-jump');
        pill.onclick = () => { month = new Date(ym + '-01T00:00:00Z'); selectedDay = null; showCalendar(data); };
        jumpGroup.append(pill);
      }
    } else {
      jumpGroup.append(make('span', 'No active deadlines for this filter', 'cal-jump-label'));
    }
    const legend = make('div', '', 'cal-legend');
    legend.append(
      make('span', 'Overdue', 'leg leg-overdue'),
      make('span', 'Upcoming', 'leg leg-upcoming'),
      make('span', 'Legal review', 'leg leg-legal'),
    );
    subBar.append(jumpGroup, legend);

    // Split Workspace: Calendar Grid (Left) + Agenda Inspector (Right)
    const split = make('div', '', 'cal-split');
    const gridWrap = make('div', '', 'cal-grid-wrap');
    const weekdays = make('div', '', 'cal-weekdays');
    for (const wd of ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']) {
      weekdays.append(make('span', wd, (wd === 'Sat' || wd === 'Sun') ? 'wknd' : ''));
    }
    const grid = make('div', '', 'cal-grid');

    // Compute full 5- or 6-week balanced grid including leading/trailing days
    const firstOfMonth = new Date(month);
    const leadDays = (firstOfMonth.getUTCDay() + 6) % 7;
    const startCell = new Date(firstOfMonth);
    startCell.setUTCDate(startCell.getUTCDate() - leadDays);
    const daysInMonth = new Date(Date.UTC(month.getUTCFullYear(), month.getUTCMonth() + 1, 0)).getUTCDate();
    const totalCells = Math.ceil((leadDays + daysInMonth) / 7) * 7;

    const monthEvents = [];
    for (let i = 0; i < totalCells; i++) {
      const cellDate = new Date(startCell);
      cellDate.setUTCDate(startCell.getUTCDate() + i);
      const iso = cellDate.toISOString().slice(0, 10);
      const inMonth = cellDate.getUTCMonth() === month.getUTCMonth();
      const dow = cellDate.getUTCDay();
      const dayEvents = eventsByDate.get(iso) || [];
      if (inMonth && dayEvents.length) monthEvents.push(...dayEvents);

      const cls = ['cal-cell'];
      if (!inMonth) cls.push('is-outside');
      if (dow === 0 || dow === 6) cls.push('is-weekend');
      if (iso === refToday) cls.push('is-today');
      if (dayEvents.length) cls.push('has-events');
      if (selectedDay === iso) cls.push('is-selected');

      const cell = make('div', '', cls.join(' '));
      const head = make('div', '', 'cal-cell-head');
      head.append(make('span', cellDate.getUTCDate(), 'cal-day-num'));
      if (dayEvents.length) head.append(make('span', dayEvents.length, 'cal-day-count'));
      cell.append(head);

      const chips = make('div', '', 'cal-chips');
      for (const ev of dayEvents.slice(0, 2)) {
        const chip = make('span', ev.case_reference, `cal-chip cal-chip-${ev.kind}`);
        chip.title = `${ev.case_reference} · ${ev.wing}`;
        chips.append(chip);
      }
      if (dayEvents.length > 2) chips.append(make('span', `+${dayEvents.length - 2} more`, 'cal-chip cal-chip-more'));
      cell.append(chips);

      if (inMonth && dayEvents.length) {
        cell.tabIndex = 0;
        cell.setAttribute('role', 'button');
        cell.onclick = () => { selectedDay = selectedDay === iso ? null : iso; showCalendar(data); };
      } else if (!inMonth && dayEvents.length) {
        cell.tabIndex = 0;
        cell.setAttribute('role', 'button');
        cell.onclick = () => {
          month = new Date(iso.slice(0, 7) + '-01T00:00:00Z');
          selectedDay = iso;
          showCalendar(data);
        };
      }
      grid.append(cell);
    }
    gridWrap.append(weekdays, grid);

    // Right-Side Inspector Panel
    const inspector = make('aside', '', 'cal-inspector');
    const inspHead = make('div', '', 'cal-insp-head');
    const visibleEvents = selectedDay ? (eventsByDate.get(selectedDay) || []) : monthEvents;
    const inspTitleText = selectedDay
      ? new Date(selectedDay + 'T00:00:00Z').toLocaleDateString(locale, {weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'})
      : `${month.toLocaleDateString(locale, {month: 'long', year: 'numeric', timeZone: 'UTC'})} (${monthEvents.length})`;
    inspHead.append(make('h3', inspTitleText));
    if (selectedDay) {
      const resetBtn = make('button', 'All month', 'cal-reset-btn');
      resetBtn.onclick = () => { selectedDay = null; showCalendar(data); };
      inspHead.append(resetBtn);
    }
    inspector.append(inspHead);

    const listWrap = make('div', '', 'cal-insp-list');
    if (visibleEvents.length) {
      for (const ev of visibleEvents) {
        const card = make('article', '', `cal-event-card cal-event-${ev.kind}`);
        const cardTop = make('div', '', 'cal-event-top');
        const pillText = ev.kind === 'overdue' ? 'Overdue' : ev.kind === 'legal' ? 'Legal review' : 'Compliance due';
        cardTop.append(make('span', pillText, `cal-badge cal-badge-${ev.kind}`), make('time', ev.date));
        card.append(cardTop);
        card.append(make('strong', ev.case_reference, 'cal-event-case'));
        const snippet = (ev.direction || '').length > 110 ? ev.direction.slice(0, 110) + '…' : (ev.direction || '');
        if (snippet) card.append(make('p', snippet, 'cal-event-desc'));
        const cardFoot = make('div', '', 'cal-event-foot');
        const tags = make('div', '', 'cal-event-tags');
        tags.append(make('span', ev.wing, 'pill pill-wing'));
        if (ev.layout_name) tags.append(make('span', ev.layout_name, 'pill pill-layout'));
        cardFoot.append(tags);
        if (ev.id) {
          const openLink = make('a', 'Open →', 'cal-open-link');
          openLink.href = '/register#direction-' + ev.id;
          openLink.onclick = () => dialog.close();
          cardFoot.append(openLink);
        }
        card.append(cardFoot);
        listWrap.append(card);
      }
    } else {
      const emptyBox = make('div', '', 'cal-empty');
      emptyBox.append(make('strong', 'No deadlines in this month'));
      emptyBox.append(make('p', monthCounts.size ? 'Select one of the active deadline months above to inspect due orders.' : 'Verified court compliance dates will appear here automatically.'));
      listWrap.append(emptyBox);
    }
    inspector.append(listWrap);

    split.append(gridWrap, inspector);
    dialog.replaceChildren(topBar, subBar, split);
  }

  calendar.onclick = async () => {
    if (document.body.classList.contains('expanded')) menu.click();
    dialog.replaceChildren(make('p', 'Loading compliance calendar…'));
    dialog.showModal();
    try {
      const response = await fetch('/api/oversight');
      const data = await response.json();
      if (!response.ok) throw new Error(data.error);
      calWing = '';
      const refToday = data.as_of || today;
      const curYm = refToday.slice(0, 7);
      const dates = (data.calendar || []).map(item => item.date).sort();
      if (dates.length && !dates.some(d => d.startsWith(curYm))) {
        const upcoming = dates.find(d => d >= refToday);
        const targetDate = upcoming || dates[dates.length - 1];
        month = new Date(targetDate.slice(0, 7) + '-01T00:00:00Z');
      } else {
        month = new Date(curYm + '-01T00:00:00Z');
      }
      selectedDay = null;
      showCalendar(data);
    } catch (error) {
      const close = make('button', 'Close');
      close.onclick = () => dialog.close();
      dialog.replaceChildren(make('p', error.message), close);
    }
  };
  document.addEventListener('DOMContentLoaded', async () => {
    const identity = await window.bdaIdentity;
    const account = identity.account;
    label.textContent = account ? ({reviewer:'Legal Cell Reviewer', officer:'Wing Officer'}[account.role] || account.role.replaceAll('_', ' ')) : identity.mode === 'demo' ? 'BDA Legal Cell' : 'Session unavailable';
    mode.textContent = identity.ai_available ? 'Optional external AI' : 'Local document processing';
    if (!get('drop')) return;
    get('paper-art').append(icon('upload'));
    const drop = get('drop');
    drop.ondragover = e => { e.preventDefault(); drop.classList.add('drag'); };
    drop.ondragleave = () => drop.classList.remove('drag');
    drop.ondrop = e => {
      e.preventDefault();
      drop.classList.remove('drag');
      if (get('choose').disabled) return;
      get('upload').files = e.dataTransfer.files;
      get('upload').dispatchEvent(new Event('change'));
    };
    const [regRes, ovRes, alertRes, pubRes, pendRes] = await Promise.all([
      fetch('/api/register'),
      fetch('/api/oversight'),
      fetch('/api/alerts'),
      identity.mode === 'demo' ? fetch('/api/public-orders').catch(() => null) : Promise.resolve(null),
      identity.mode === 'pilot' && account && account.role === 'reviewer'
        ? fetch('/api/reviews/pending').catch(() => null)
        : Promise.resolve(null),
    ]);
    const pendingPayload = pendRes && pendRes.ok ? await pendRes.json() : null;
    if (ovRes.ok && get('home-telemetry')) {
      const ov = await ovRes.json();
      get('stat-total').textContent = ov.totals.open;
      const activeWings = ov.by_wing.filter(wing => wing.open > 0).length;
      get('stat-wings').textContent = activeWings
        ? `${activeWings} active BDA wing${activeWings === 1 ? '' : 's'}` : 'Verified register';
      get('stat-overdue').textContent = ov.totals.overdue;
      if (alertRes.ok) {
        const al = await alertRes.json();
        get('stat-alerts').textContent = al.alerts.filter(alert => !alert.acknowledged_at).length;
      }
      if (identity.mode === 'pilot' && pendingPayload) {
        get('stat-fourth-label').textContent = 'Awaiting Legal Cell review';
        get('stat-archive').textContent = pendingPayload.count;
        get('stat-fourth-sub').textContent = 'Pending human verification';
        get('stat-fourth-card').href = '#pending-queue';
      } else if (pubRes && pubRes.ok) {
        const pub = await pubRes.json();
        get('stat-archive').textContent = Array.isArray(pub) ? pub.length : '—';
      }
      get('home-telemetry').hidden = false;
    }
    if (pendingPayload && pendingPayload.pending.length && get('pending-queue') && get('results').hidden) {
      if (get('pending-count')) get('pending-count').textContent = `(${pendingPayload.count})`;
      const wrap = get('pending-items');
      wrap.replaceChildren();
      for (const item of pendingPayload.pending.slice(0, 12)) {
        const row = make('div', '', 'pending-row');
        const primary = make('div', '', 'recent-primary');
        primary.append(make('strong', item.case_number + (item.disposal_date ? ` · Disposed ${item.disposal_date}` : '')));
        const excerpt = item.direction.length > 115 ? item.direction.slice(0, 115) + '…' : item.direction;
        primary.append(make('span', excerpt, 'recent-excerpt'));
        const meta = make('div', '', 'recent-meta');
        meta.append(make('span', item.suggested_wing, 'pill pill-wing'));
        meta.append(make('span', 'Pending review', 'pill pill-warn'));
        if (item.has_retained_pdf && item.pdf_url) {
          const btn = make('button', 'Review & Verify →', 'pending-open-btn');
          btn.type = 'button';
          btn.onclick = async () => {
            btn.disabled = true;
            btn.textContent = 'Opening PDF…';
            try {
              const res = await fetch(item.pdf_url);
              if (!res.ok) throw new Error('Could not load retained PDF.');
              const blob = await res.blob();
              const file = new File([blob], `${item.cnr || item.case_number}.pdf`, {type: 'application/pdf'});
              if (typeof window.kavachOpenOrder === 'function') {
                await window.kavachOpenOrder(file, file.name, {source: 'court', reference: item.cnr || item.case_number});
              }
            } catch (err) {
              btn.textContent = err.message || 'Retry';
              btn.disabled = false;
            }
          };
          meta.append(btn);
        }
        row.append(primary, meta);
        wrap.append(row);
      }
      get('pending-queue').hidden = false;
    }
    if (!regRes.ok || !get('results').hidden) return;
    const {directions} = await regRes.json();
    const priorityRank = {overdue: 0, due_today: 1, due_soon: 2, scheduled: 3, unconfirmed: 4, closed: 5};
    const topRows = [...directions]
      .sort((a, b) => (priorityRank[a.due_state] ?? 9) - (priorityRank[b.due_state] ?? 9) || (a.due_date || '9999').localeCompare(b.due_date || '9999'))
      .slice(0, 6);
    for (const row of topRows) {
      const item = make('a', '', 'recent-row');
      item.href = '/register#direction-' + row.id;
      const primary = make('div', '', 'recent-primary');
      primary.append(make('strong', row.case_reference));
      const excerpt = row.direction.length > 105 ? row.direction.slice(0, 105) + '…' : row.direction;
      primary.append(make('span', excerpt, 'recent-excerpt'));
      const meta = make('div', '', 'recent-meta');
      meta.append(make('span', row.wing, 'pill pill-wing'));
      if (row.layout_name) meta.append(make('span', row.layout_name, 'pill pill-layout'));
      const badgeClass = row.due_state === 'overdue' ? 'pill pill-danger' : row.due_state === 'due_soon' || row.due_state === 'due_today' ? 'pill pill-warn' : 'pill pill-muted';
      const badgeText = row.due_state === 'overdue' ? `Overdue · ${row.due_date}` : row.due_date ? `Due · ${row.due_date}` : 'Date pending';
      meta.append(make('span', badgeText, badgeClass));
      item.append(primary, meta);
      get('recent-items').append(item);
    }
    get('recent').hidden = !directions.length;
  });
})();
