// node tools/cues.js <folder>: lists every moment something lands on screen, as [line, seconds after its start, kind], so effects sit on the picture.
// It runs the film's own shots and notes the times they pass to pop / big / stamped / hit / gavel. Writes <folder>/cues.json; mix.py lays the "auto" sounds of sound.json on them.
const { chromium } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path');
if (!process.argv[2]) { console.error('Usage: node tools/cues.js <folder>'); process.exit(2); }
const ROOT = path.resolve(__dirname, '..'), dir = path.resolve(process.argv[2]), rel = path.relative(ROOT, dir);
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2' };
let pieces = fs.readFileSync(path.join(ROOT, 'library/pieces.js'), 'utf8');
const swap = (from, to) => { if (!pieces.includes(from)) throw new Error('pieces.js changed, update cues.js: ' + from); pieces = pieces.replace(from, to); };
swap('const pop = (t, a, d = .4) => ', "window.CUES = []; const NOTE = (k, a) => CUES.push([k, a]), pop = (t, a, d = .4) => (NOTE('pop', a), 0) || ");
swap("} = {}) => { const k = grow ?", "} = {}) => { NOTE('big', when); const k = grow ?");
swap('=> { if (t < when) return; const k = 1 + 1.6', "=> { NOTE('stamp', when); if (t < when) return; const k = 1 + 1.6");
const srv = http.createServer((q, r) => { let reqPath; try { reqPath = decodeURIComponent(q.url.split('?')[0]); } catch { r.writeHead(400); return r.end(); } const p = path.join(ROOT, reqPath); if (!p.startsWith(ROOT + path.sep) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'x' }); r.end(p.endsWith('library/pieces.js') ? pieces : fs.readFileSync(p)); });
(async () => {
  await new Promise(r => srv.listen(0, '127.0.0.1', r));
  let b;
  try {
    b = await chromium.launch();
    const p = await b.newPage(); let failed = false; p.on('pageerror', e => { console.error('[page]', e.message); failed = true; process.exitCode = 1; });
    await p.goto(`http://127.0.0.1:${srv.address().port}/engine/page.html?ep=${encodeURIComponent(rel)}`); await p.waitForFunction('window.ready||window.failed', null, { timeout: 60000 });
    const bad = await p.evaluate('window.failed'); if (bad) throw new Error(bad);
    const raw = await p.evaluate(() => { const o = []; SHOTS.forEach((s, i) => { const a = s.at(), e = i + 1 < SHOTS.length ? SHOTS[i + 1].at() : DURATION; o.push(['cut', a]); if (s.cfg.wipe) o.push(['wipe', a]); for (const h of [s.cfg.hit || []].flat()) o.push(['hit', h()]); for (const f of [.02, .35, .65, .97]) { CUES.length = 0; frame(a + (e - a) * f); for (const [k, t] of CUES) if (t > a + .05 && t < e - .1) o.push([k, t]); } }); return o; });
    if (failed) throw new Error('page error while collecting cues');
    const lines = JSON.parse(fs.readFileSync(path.join(dir, 'voice/lines.json'), 'utf8')), rank = ['hit', 'stamp', 'wipe', 'big', 'cut', 'pop'], out = [];
    if (!lines.length) throw new Error('voice/lines.json is empty');
    for (const [k, t] of raw.sort((x, y) => rank.indexOf(x[0]) - rank.indexOf(y[0]) || x[1] - y[1])) if (Number.isFinite(t) && !out.some(o => Math.abs(o[1] - t) < (k === 'pop' ? .45 : .12) && o[0] !== 'cut')) out.push([k, t]);   // the strongest of a cluster wins
    const at = t => { let i = lines.length - 1; while (i && lines[i].start - .5 > t) i--; return [i, +(t - lines[i].start).toFixed(3)]; };
    const dest = path.join(dir, 'cues.json'), part = dest + '.part';
    fs.writeFileSync(part, JSON.stringify(out.sort((x, y) => x[1] - y[1]).map(([k, t]) => [...at(t), k])).replace(/\],/g, '],\n'));
    fs.renameSync(part, dest);
    console.log(out.length, 'cues', JSON.stringify(out.reduce((n, [k]) => ({ ...n, [k]: (n[k] || 0) + 1 }), {})));
  } finally {
    if (b) await b.close();
    srv.close();
  }
})().catch(e => { console.error(e); process.exit(1); });
