const {createWorker} = require('tesseract.js');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

async function readPages() {
  const pages = JSON.parse(fs.readFileSync(0, 'utf8'));
  const langPath = fs.mkdtempSync(path.join(os.tmpdir(), 'bda-lang-'));
  let worker;
  try {
    for (const lang of ['kan', 'eng']) {
      const file = lang + '.traineddata.gz';
      fs.copyFileSync(require.resolve('@tesseract.js-data/' + lang + '/4.0.0/' + file), path.join(langPath, file));
    }
    worker = await createWorker('kan+eng', 1, {langPath, cacheMethod: 'none'});
    const output = {};
    for (const [number, image] of Object.entries(pages)) {
      const input = Buffer.from(image, 'base64');
      await worker.setParameters({tessedit_pageseg_mode: '3'});
      let {data} = await worker.recognize(input, {}, {text: true, blocks: true});
      if (!data.blocks?.length || data.confidence < 75) {
        await worker.setParameters({tessedit_pageseg_mode: '6'});
        const fallback = await worker.recognize(input, {}, {text: true, blocks: true});
        if (!data.blocks?.length || fallback.data.confidence > data.confidence) data = fallback.data;
      }
      const blocks = (data.blocks || []).flatMap(block =>
        block.paragraphs.map(paragraph => ({
          bbox: paragraph.bbox,
          lines: paragraph.lines.map(line => ({text: line.text.trim(), bbox: line.bbox})),
          text: paragraph.text.trim(),
          confidence: paragraph.confidence,
        }))
      ).filter(block => block.text);
      const text = blocks.length ? blocks.map(block => block.text).join('\n\n') : data.text;
      output[number] = {text, confidence: data.confidence, blocks};
    }
    process.stdout.write(JSON.stringify(output));
  } finally {
    if (worker) await worker.terminate();
    fs.rmSync(langPath, {recursive: true, force: true});
  }
}

readPages().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
