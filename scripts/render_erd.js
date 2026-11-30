// Render docs/erd.svg -> docs/erd.png with the preinstalled Playwright Chromium.
const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path');
(async () => {
  const svgPath = path.join(__dirname, '..', 'docs', 'erd.svg');
  const svg = fs.readFileSync(svgPath, 'utf8');
  const m = svg.match(/width="(\d+(?:\.\d+)?)" height="(\d+(?:\.\d+)?)"/);
  const w = Math.ceil(+m[1]), h = Math.ceil(+m[2]);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1.5 });
  await p.setContent(`<body style="margin:0">${svg}</body>`);
  await p.screenshot({ path: path.join(__dirname, '..', 'docs', 'erd.png'), clip: { x: 0, y: 0, width: w, height: h } });
  await b.close();
  console.log('wrote docs/erd.png', w, h);
})();
