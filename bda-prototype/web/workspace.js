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
  let currentCalendar;
  window.addEventListener('bda-language', () => {
    if (dialog.open && currentCalendar) showCalendar(currentCalendar);
  });
  function showCalendar(data) {
    currentCalendar = data;
    const title = make('h2', month.toLocaleDateString(document.documentElement.lang==='kn'?'kn-IN':'en-IN', {month: 'long', year: 'numeric', timeZone: 'UTC'}));
    const heading = make('div', '', 'actions');
    heading.append(title);
    for (const [name, step] of [['Previous', -1], ['Next', 1], ['Close', 0]]) {
      const button = make('button', name);
      button.onclick = () => {
        if (!step) return dialog.close();
        month.setUTCMonth(month.getUTCMonth() + step);
        showCalendar(data);
      };
      heading.append(button);
    }
    const grid = make('div', '', 'month');
    for (const day of ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']) grid.append(make('strong', day));
    for (let i = 0; i < (month.getUTCDay() + 6) % 7; i++) grid.append(make('span'));
    const agenda = make('div', '', 'agenda');
    const cursor = new Date(month);
    while (cursor.getUTCMonth() === month.getUTCMonth()) {
      const day = cursor.toISOString().slice(0, 10);
      const cell = make('div', cursor.getUTCDate(), day === today ? 'today' : '');
      for (const entry of data.calendar.filter(item => item.date === day)) {
        cell.append(make('span', entry.count, entry.kind));
        const line = make('p', day + ' · ' + entry.count + (entry.kind === 'legal' ? ' legal review' : ' compliance') + ' due');
        for (const item of data.entries ?? []) {
          const date = entry.kind === 'legal' ? item.legal_review?.review_by : item.due_date;
          if (date === day && item.due_state !== 'closed') {
            const a = make('a', item.case_reference);
            a.href = '/register#direction-' + item.id;
            a.onclick = () => dialog.close();
            line.append(a);
          }
        }
        agenda.append(line);
      }
      grid.append(cell);
      cursor.setUTCDate(cursor.getUTCDate() + 1);
    }
    if (!agenda.childElementCount) agenda.append(make('p', 'No verified deadlines this month.'));
    dialog.replaceChildren(heading, grid, agenda);
  }
  calendar.onclick = async () => {
    if (document.body.classList.contains('expanded')) menu.click();
    dialog.replaceChildren(make('p', 'Loading deadlines…'));
    dialog.showModal();
    try {
      const response = await fetch('/api/oversight');
      const data = await response.json();
      if (!response.ok) throw new Error(data.error);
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
    const response = await fetch('/api/register');
    if (!response.ok || !get('results').hidden) return;
    const {directions} = await response.json();
    for (const row of directions.sort((a,b) => b.updated_at.localeCompare(a.updated_at)).slice(0,4)) {
      const item = make('a', row.case_reference);
      item.href = '/register#direction-' + row.id;
      item.append(make('span', row.wing), make('span', row.due_date ?? 'Date unconfirmed'));
      get('recent-items').append(item);
    }
    get('recent').hidden = !directions.length;
  });
})();
