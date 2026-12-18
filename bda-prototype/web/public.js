// Public archive results never alter the reviewed register.
window.bdaIdentity.then(async identity => {
  if (identity.mode !== 'demo') return;
  const get = id => document.getElementById(id);
  const node = (tag, value) => {
    const n = document.createElement(tag);
    n.textContent = value;
    return n;
  };
  const panel = get('public-cases');
  function switchView() {
    panel.hidden = location.hash === '#verified';
    for (const link of get('view-switch').querySelectorAll('a[href^="#"]')) {
      link.setAttribute('aria-current', String(link.hash === (panel.hidden ? '#verified' : '#public')));
    }
  }
  let rows;
  try {
    const response = await fetch('/api/public-orders');
    if (!response.ok) throw new Error();
    rows = await response.json();
  } catch {
    get('status').textContent = 'Public archive unavailable.';
    return;
  }
  get('view-switch').hidden = false;
  window.addEventListener('hashchange', switchView);
  if (!rows.length && !location.hash) location.hash = 'verified';
  switchView();
  if (!rows.length) {
    get('public-info').textContent = 'No public judgments loaded yet. Run python public_orders.py to build the local archive.';
    for (const item of panel.children) if (item.id !== 'public-info') item.hidden = true;
    return;
  }
  const today = new Date().toLocaleDateString('sv-SE', {timeZone:'Asia/Kolkata'});
  const eight = row => row.directions.some(d => d.eight);
  const past = row => row.directions.some(d => d.projected && d.projected < today);
  const cases = prefix => rows.filter(r => r.case_number.startsWith(prefix)).length;
  const dates = rows.map(r => r.disposal_date).sort();
  get('public-info').textContent = 'Karnataka High Court · Bengaluru · ' + dates[0] + ' to ' + dates.at(-1) +
    ' · Official downloads and public archive mirror. Dates are estimates. Receipt dates and compliance need Legal Cell verification.';
  for (const [label,count] of [
    ['Disposed writ petitions',cases('WP/')], ['Disposed writ appeals',cases('WA/')],
    ['Eight-week wording',rows.filter(eight).length], ['Projected date passed',rows.filter(past).length]
  ]) {
    const tile = document.createElement('div');
    tile.className = 'overview-metric';
    tile.append(node('dt',label),node('dd',count));
    get('public-counts').append(tile);
  }
  const search = get('find-order'), filter = get('public-filter');
  const layouts = get('layout-counts');
  layouts.append(node('h2','Layout mentions'),node('p','Distinct cases mentioning each layout. A judgment may cite several layouts or earlier cases.'));
  if (rows.some(row => row.portal)) filter.add(new Option('Official downloads', 'official'));
  const names = new Set(rows.flatMap(row => row.layouts));
  const counts = [...names].map(name => rows.filter(r => r.layouts.includes(name)).length);
  const maximum = Math.max(1,...counts);
  for (const name of names) {
    const count = rows.filter(r => r.layouts.includes(name)).length;
    const button = node('button', '');
    const bar = document.createElement('progress');
    bar.max = maximum;
    bar.value = count;
    bar.setAttribute('aria-hidden','true');
    button.append(node('span',name),node('b',count),bar);
    button.dataset.layout = name;
    filter.add(new Option(name, name));
    button.onclick = () => {filter.value = filter.value === name ? '' : name; search.value = ''; render();};
    layouts.append(button);
  }
  rows.sort((a,b) => Number(Boolean(b.portal))-Number(Boolean(a.portal)) || Number(past(b))-Number(past(a)) || Number(eight(b))-Number(eight(a)) ||
    b.disposal_date.localeCompare(a.disposal_date));
  function render(limit = 10) {
    const query = search.value.trim().toLowerCase().replace(/[೦-೯]/g, c => c.charCodeAt(0)-0xCE6)
      .replace(/ಅರ್ಕಾವತಿ/g,'arkavathy').replace(/ಬನಶಂಕರಿ/g,'banashankari')
      .replace(/ನಾಡಪ್ರಭು\s*ಕೆಂಪೇಗೌಡ/g,'nadaprabhu kempegowda').replace(/ಕೆಂಪೇಗೌಡ/g,'kempegowda');
    const category = filter.value;
    for (const btn of layouts.querySelectorAll('button')) btn.setAttribute('aria-pressed',String(btn.dataset.layout === category));
    const matches = rows.filter(row => {
      const show = category === 'official' ? Boolean(row.portal) : category === 'eight' ? eight(row) : category === 'past' ? past(row) :
        category === 'kn' ? row.kannada : row.case_number.startsWith(category) || row.layouts.includes(category);
      return show && [row.case_number,row.cnr,...row.layouts,...Object.values(row.properties).flat(),
        ...row.directions.map(d => d.wording)].join(' ').toLowerCase().includes(query);
    });
    get('matches').textContent = matches.length + ' of ' + rows.length + ' cases';
    const list = get('public-list');
    list.replaceChildren();
    if (!matches.length) {
      const reset = node('button','Reset filters');
      reset.onclick = () => {search.value=''; filter.value=''; render(); search.focus();};
      const empty = node('div','');
      empty.className = 'order-empty';
      empty.append(node('h3','No matching orders'),reset);
      list.append(empty);
    }
    for (const row of matches.slice(0,limit)) {
      const card = document.createElement('article');
      const title = node('a',row.case_number);
      title.href = '/#public=' + row.cnr;
      const source = node('a',(row.portal || 'Archive') + ' PDF ↗');
      source.href = row.url;
      source.target = '_blank';
      source.rel = 'noopener noreferrer';
      source.className = 'pdf-link';
      card.append(title,node('span','Disposed ' + row.disposal_date),source);
      const props = [...new Set([...row.layouts,...row.properties.survey_numbers,...row.properties.site_numbers])];
      if (props.length) card.append(node('p',props.join(' · ')));
      if (eight(row)) card.append(node('strong','Eight weeks · verify trigger date'));
      for (const d of row.directions.filter(d => d.projected)) {
        card.append(node('strong','Projected ' + d.projected + ' · check action taken'));
      }
      const details = document.createElement('details');
      details.append(node('summary',row.directions.length ? 'Review extracted wording (' + row.directions.length + ')' : 'Manual reading required'));
      for (const d of row.directions) {
        details.append(node('p','p. ' + d.pages.join(', ') + ' · ' + d.wording));
        const download = node('button', 'Export to e-Office / eFile JSON');
        download.onclick = () => location.assign('/api/public-orders/' + row.cnr + '/efile/' + d.candidate_id);
        details.append(download, node('small',' Unverified preview only'));
      }
      const open = node('a','Open for verification →');
      open.href = title.href;
      details.append(open);
      card.append(details);
      list.append(card);
    }
    get('more-orders').hidden = matches.length <= limit;
    get('more-orders').onclick = () => render(limit + 10);
  }
  filter.onchange = search.oninput = () => render();
  render();
});
