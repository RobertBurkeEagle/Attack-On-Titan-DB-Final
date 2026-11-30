// Take evidence screenshots. Usage: node scripts/evidence.js [BASE_URL]  (default http://localhost:8000)
// Text-result images (EXPLAIN, view, proc ...) are rendered from files in TXT_DIR (default /tmp/claude-0/txt).
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
const base = process.argv[2] || 'http://localhost:8000';
const out = path.join(__dirname, '..', 'docs', 'evidence') + '/';
const txt = process.env.TXT_DIR || '/tmp/claude-0/txt';
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 2 });
  const shot = async (name, wait) => { if (wait) await p.waitForSelector(wait, { timeout: 10000 }); await p.screenshot({ path: out + name + '.png' }); };
  await p.goto(base + '/#characters'); await shot('gui_characters_list', 'tbody tr');
  await p.click('#add'); await p.fill('[name=name]', 'Demo Scout'); await p.selectOption('[name=status]', 'Alive'); await p.fill('[name=height_cm]', '5');
  await p.click('.form-actions .primary'); await p.waitForSelector('.toast.error'); await shot('gui_constraint_error_toast');
  await p.fill('[name=height_cm]', '172'); await p.click('.form-actions .primary'); await p.waitForSelector('.toast:not(.error)');
  await p.fill('#q', 'Demo Scout'); await p.waitForTimeout(800); await shot('gui_create_success', 'tbody tr');
  await p.click('[data-edit="0"]'); await p.selectOption('[name=status]', 'Deceased'); await shot('gui_edit_modal');
  await p.click('.form-actions .primary'); await p.waitForTimeout(800); await shot('gui_edit_result', 'tbody tr');
  p.once('dialog', d => d.accept()); await p.click('[data-del="0"]'); await p.waitForTimeout(900); await shot('gui_delete_result');
  for (const [hash, name] of [['roster','roster_join'],['profiles','profiles_view'],['lineage','titan_lineage_proc'],['memberships','gui_memberships'],['episodes','gui_episodes']]) {
    await p.goto(base + '/#' + hash); await p.reload(); await p.waitForTimeout(1200); await shot(name);
  }
  // Ask the Wiki: click the Attack Titan demo chip and wait for a grounded answer + SQL
  await p.goto(base + '/#ask'); await p.reload(); await p.waitForSelector('.chip', { timeout: 10000 });
  await p.click('.chip'); // first demo question: Attack Titan lineage
  await p.waitForSelector('#ask-out .answer', { timeout: 90000 });
  await p.waitForSelector('#ask-out details pre', { timeout: 5000 });
  await p.waitForTimeout(500);
  await shot('gui_ask_the_wiki');
  await p.goto(base + '/docs'); await p.waitForSelector('.opblock'); await shot('swagger_docs');
  await p.goto(base + '/api/stats'); await shot('row_counts_api');
  // text results rendered as images
  const files = { explain: 'EXPLAIN: idx_characters_name', join: 'JOIN query result', view: 'VIEW vw_character_profile', proc: "CALL sp_titan_lineage('Attack Titan')", constraints: 'Constraint violations (CHECK + UNIQUE)', rowcounts: 'Row counts' };
  for (const [f, title] of Object.entries(files)) {
    const f_ = path.join(txt, f + '.txt'); if (!fs.existsSync(f_)) continue;
    const t = fs.readFileSync(f_, 'utf8').replace(/&/g, '&amp;').replace(/</g, '&lt;');
    await p.setContent(`<body style="margin:0;background:#14110d;color:#e9dfc8;font:15px/1.35 Consolas,'DejaVu Sans Mono',monospace;padding:24px;width:max-content"><div style="color:#c9a24a;font:700 18px Georgia;margin-bottom:12px">${title}</div><pre style="margin:0">${t}</pre></body>`);
    await p.screenshot({ path: out + 'sql_' + f + '.png', fullPage: true });
  }
  await b.close(); console.log('screenshots saved to', out);
})();
