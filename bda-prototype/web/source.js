(() => {
  const get = id => document.getElementById(id);
  const select = get('source-page'), canvas = get('source-canvas'), sheet = get('sheet');
  const status = get('pdf-status');
  let file, report, sources, revision = 0, cache;
  const compact = text => text.normalize('NFC').replace(/\s+/gu, '');

  function match(items, excerpt) {
    const parts = items.map(item => compact(item[0]));
    const text = parts.join(''), needle = compact(excerpt);
    const start = text.indexOf(needle);
    if (!needle || start < 0 || text.indexOf(needle, start + 1) >= 0) return [];
    let position = 0;
    return items.flatMap((item, i) => {
      const before = position;
      position += parts[i].length;
      return position > start && before < start + needle.length ? item[1] : [];
    });
  }

  async function draw() {
    const version = ++revision, page = Number(select.value);
    get('page-back').disabled = page <= 1;
    get('page-next').disabled = page >= report.page_count;
    canvas.hidden = true;
    status.textContent = 'Rendering source…';
    try {
      if (cache?.page !== page) {
        const response = await fetch('/api/source-page', {
          method:'POST', body:file, headers:{'Content-Type':'application/pdf', 'X-BDA-Page':String(page)}
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error);
        const bytes = Uint8Array.from(atob(data.image), c => c.charCodeAt(0));
        const bitmap = await createImageBitmap(new Blob([bytes], {type:'image/jpeg'}));
        if (version !== revision) { bitmap.close(); return; }
        cache?.bitmap.close();
        cache = {page, bitmap, words:data.words, size:data.ocr_size};
      }
      const {bitmap, words, size:[w,h]} = cache;
      canvas.width = bitmap.width;
      canvas.height = bitmap.height;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(bitmap,0,0);
      const excerpts = sources.filter(s => s.page === page);
      const scan = report.ocr_review?.find(s => s.page === page);
      const lines = (scan?.blocks ?? []).flatMap(block => block.lines ?? [block]).map(line => {
        const {x0,x1,y0,y1} = line.bbox;
        return [line.text, [[x0/w,y0/h,(x1-x0)/w,(y1-y0)/h]]];
      });
      const boxes = excerpts.flatMap(s => match(s.method === 'ocr' ? lines : words, s.excerpt));
      ctx.globalCompositeOperation = 'multiply';
      ctx.fillStyle = '#ffdf65';
      for (const [x,y,width,height] of boxes) {
        ctx.fillRect(x*canvas.width-2,y*canvas.height-3,width*canvas.width+4,height*canvas.height+6);
      }
      canvas.hidden = false;
      sheet.scrollLeft = 0;
      sheet.scrollTop = boxes.length ? boxes[0][1]*canvas.clientHeight - sheet.clientHeight/3 : 0;
      status.textContent = boxes.length ? (scan ? 'Highlighted OCR lines · verify against the scan' : 'Highlighted source wording') :
        excerpts.length ? 'No unique match. Check the original page and source excerpts.' : 'Original page';
    } catch (error) {
      if (version === revision) status.textContent = error.message + ' Open the original PDF.';
    }
  }
  select.onchange = draw;
  get('page-back').onclick = () => { select.selectedIndex--; draw(); };
  get('page-next').onclick = () => { select.selectedIndex++; draw(); };
  get('magnify').onclick = event => {
    event.currentTarget.setAttribute('aria-pressed', sheet.classList.toggle('zoomed'));
    draw();
  };
  window.sourceView = {
    open(blob, documentReport, url) {
      file = blob;
      report = documentReport;
      cache?.bitmap.close();
      cache = null;
      get('whole-pdf').href = url;
    },
    show(candidate) {
      sources = [...(candidate?.sources ?? []), ...(candidate?.adoption_sources ?? [])];
      select.replaceChildren(...Array.from({length:report.page_count}, (_,i) =>
        new Option('Page ' + (i+1) + (sources.some(s => s.page === i+1) ? ' · cited' : ''), i+1)));
      select.value = sources[0]?.page ?? 1;
      draw();
    }
  };
})();
