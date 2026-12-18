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
  const privacy = make('div', '', 'privacy');
  privacy.append(icon('shield'), mode);
  header.append(privacy);
  if (!nav) { menu.hidden = true; return; }
  const calendar = make('button', 'Calendar');
  calendar.prepend(icon('calendar'));
  nav.querySelector('[href="/alerts"]').before(calendar);
  for (const link of nav.querySelectorAll('a')) link.prepend(icon(link.pathname));
  const label = make('span', '', 'user-label');
  tools.append(label);
  const dialog = make('dialog');
  dialog.setAttribute('aria-label', 'Compliance calendar');
  document.body.append(dialog);
  let month = new Date(today.slice(0, 7) + '-01T00:00:00Z');
  let selectedDay = null;
  let currentCalendar;
  window.addEventListener('bda-language', () => {
    if (dialog.open && currentCalendar) showCalendar(currentCalendar);
  });
  function showCalendar(data) {
    currentCalendar = data;
    const refToday = data.as_of || today;
    const locale = document.documentElement.lang === 'kn' ? 'kn-IN' : 'en-IN';
    const title = make('h2', month.toLocaleDateString(locale, {month: 'long', year: 'numeric', timeZone: 'UTC'}));
    const heading = make('div', '', 'actions cal-header');
    heading.append(title);

    const todayBtn = make('button', 'Today');
    todayBtn.onclick = () => {
      month = new Date(refToday.slice(0, 7) + '-01T00:00:00Z');
      selectedDay = null;
      showCalendar(data);
    };
    const prevBtn = make('button', 'Previous');
    prevBtn.onclick = () => { month.setUTCMonth(month.getUTCMonth() - 1); selectedDay = null; showCalendar(data); };
    const nextBtn = make('button', 'Next');
    nextBtn.onclick = () => { month.setUTCMonth(month.getUTCMonth() + 1); selectedDay = null; showCalendar(data); };
    const syncLink = make('a', 'Sync (.ics)', 'cal-sync-btn');
    syncLink.href = '/api/calendar.ics';
    syncLink.download = 'KAVACH-BDA-deadlines.ics';
    const closeBtn = make('button', 'Close');
    closeBtn.onclick = () => dialog.close();
    heading.append(todayBtn, prevBtn, nextBtn, syncLink, closeBtn);

    // Build month-jump bar for every month that actually has active deadlines
    const monthCounts = new Map();
    for (const entry of data.calendar || []) {
      const ym = entry.date.slice(0, 7);
      monthCounts.set(ym, (monthCounts.get(ym) || 0) + entry.count);
    }
    const activeYm = month.toISOString().slice(0, 7);
    const jumpBar = make('div', '', 'cal-jumps');
    if (monthCounts.size) {
      jumpBar.append(make('span', 'Months with deadlines:', 'cal-jump-label'));
      for (const [ym, count] of [...monthCounts.entries()].sort((a, b) => b[0].localeCompare(a[0]))) {
        const dt = new Date(ym + '-01T00:00:00Z');
        const labelText = `${dt.toLocaleDateString(locale, {month: 'short', year: 'numeric', timeZone: 'UTC'})} (${count})`;
        const pill = make('button', labelText, ym === activeYm ? 'cal-jump active' : 'cal-jump');
        pill.onclick = () => {
          month = new Date(ym + '-01T00:00:00Z');
          selectedDay = null;
          showCalendar(data);
        };
        jumpBar.append(pill);
      }
    }

    const grid = make('div', '', 'month');
    for (const day of ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']) grid.append(make('strong', day));
    for (let i = 0; i < (month.getUTCDay() + 6) % 7; i++) grid.append(make('span'));
    const agenda = make('div', '', 'agenda');
    const cursor = new Date(month);
    const monthEntries = [];
    while (cursor.getUTCMonth() === month.getUTCMonth()) {
      const day = cursor.toISOString().slice(0, 10);
      const dayEvents = (data.calendar || []).filter(item => item.date === day);
      const classes = [];
      if (day === refToday) classes.push('today');
      if (dayEvents.length) classes.push('has-events');
      if (selectedDay === day) classes.push('selected-day');
      const cell = make('div', cursor.getUTCDate(), classes.join(' '));
      for (const entry of dayEvents) {
        const isOverdue = day < refToday;
        const badgeKind = entry.kind === 'legal' ? 'legal' : (isOverdue ? 'overdue' : 'compliance');
        cell.append(make('span', entry.count, badgeKind));
        monthEntries.push({day, entry, isOverdue});
      }
      if (dayEvents.length) {
        cell.tabIndex = 0;
        cell.setAttribute('role', 'button');
        cell.onclick = () => {
          selectedDay = selectedDay === day ? null : day;
          showCalendar(data);
        };
      }
      grid.append(cell);
      cursor.setUTCDate(cursor.getUTCDate() + 1);
    }

    const visibleEntries = selectedDay ? monthEntries.filter(x => x.day === selectedDay) : monthEntries;
    if (selectedDay) {
      const clearBar = make('div', '', 'cal-filter-bar');
      clearBar.append(make('strong', `Showing deadlines for ${selectedDay}`));
      const showAll = make('button', 'Show entire month');
      showAll.onclick = () => { selectedDay = null; showCalendar(data); };
      clearBar.append(showAll);
      agenda.append(clearBar);
    }
    for (const {day, entry, isOverdue} of visibleEntries) {
      const kindLabel = entry.kind === 'legal' ? 'legal review' : (isOverdue ? 'overdue compliance' : 'compliance');
      const line = make('p', `${day} · ${entry.count} ${kindLabel} due`, isOverdue ? 'cal-overdue-row' : '');
      for (const item of data.entries ?? []) {
        const itemDate = entry.kind === 'legal' ? item.legal_review?.review_by : item.due_date;
        if (itemDate === day && item.due_state !== 'closed') {
          const a = make('a', `${item.case_reference} (${item.wing})`);
          a.href = '/register#direction-' + item.id;
          a.onclick = () => dialog.close();
          line.append(a);
        }
      }
      agenda.append(line);
    }
    if (!visibleEntries.length) {
      agenda.append(make('p', monthCounts.size ? 'No verified deadlines in this month. Choose an active month above.' : 'No verified deadlines scheduled yet.'));
    }
    dialog.replaceChildren(heading, ...(monthCounts.size ? [jumpBar] : []), grid, agenda);
  }
  calendar.onclick = async () => {
    if (document.body.classList.contains('expanded')) menu.click();
    dialog.replaceChildren(make('p', 'Loading deadlines…'));
    dialog.showModal();
    try {
      const response = await fetch('/api/oversight');
      const data = await response.json();
      if (!response.ok) throw new Error(data.error);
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
    const [regRes, ovRes, alertRes, pubRes] = await Promise.all([
      fetch('/api/register'),
      fetch('/api/oversight'),
      fetch('/api/alerts'),
      fetch('/api/public-orders').catch(() => null),
    ]);
    if (ovRes.ok && get('home-telemetry')) {
      const ov = await ovRes.json();
      get('stat-total').textContent = ov.totals.open;
      get('stat-wings').textContent = `${ov.by_wing.length} active BDA wings`;
      get('stat-overdue').textContent = ov.totals.overdue;
      if (alertRes.ok) {
        const al = await alertRes.json();
        get('stat-alerts').textContent = al.alerts.length;
      }
      if (pubRes && pubRes.ok) {
        const pub = await pubRes.json();
        get('stat-archive').textContent = Array.isArray(pub) ? pub.length : '—';
      }
      get('home-telemetry').hidden = false;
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
