// node engine/render.js <folder> [--stills 1.5,8,...] [--from s --to s]
// Draws <folder>/scenes.js frame by frame. --stills writes <folder>/preview/tNN.jpg; otherwise <folder>/picture.mp4 (no sound: engine/mix.py adds it).
const { chromium } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path'), os = require('os'), { spawn, execFileSync } = require('child_process');
const ROOT = path.resolve(__dirname, '..'), dir = path.resolve(process.argv[2]), rel = path.relative(ROOT, dir), FPS = 30;
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2' };
const server = http.createServer((q, r) => { const p = path.join(ROOT, decodeURIComponent(q.url.split('?')[0])); if (!p.startsWith(ROOT + path.sep) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(r); });
(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const open = async () => { const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1920, height: 1080 } }); p.on('pageerror', e => { console.error('[page]', e.message); process.exitCode = 1; }); p.on('console', m => m.type() === 'error' && console.error('[page]', m.text()));
    await p.goto(`http://127.0.0.1:${server.address().port}/engine/page.html?ep=${encodeURIComponent(rel)}`); await p.waitForFunction('window.ready || window.failed', null, { timeout: 30000 }); const bad = await p.evaluate('window.failed'); if (bad) throw new Error(bad); return { b, p }; };
  // the canvas is read straight out: faster than a page screenshot
  const shot = async (p, t) => Buffer.from(await p.evaluate(t => { frame(t); return document.getElementById('c').toDataURL('image/jpeg', .93).split(',')[1]; }, t), 'base64');
  const stills = arg('--stills');
  if (stills) { const { b, p } = await open(), o = path.join(dir, 'preview'); fs.mkdirSync(o, { recursive: true }); for (const t of stills.split(',').map(Number)) fs.writeFileSync(path.join(o, `t${t.toFixed(2).padStart(6, '0')}.jpg`), await shot(p, t)); await b.close(); server.close(); return; }
  const first = await open(), from = +arg('--from', 0), to = +arg('--to', await first.p.evaluate('DURATION')), N = Math.round((to - from) * FPS), K = Math.max(1, Math.min(os.cpus().length, 8, Math.ceil(N / 60))), t0 = Date.now();
  const pages = [first, ...await Promise.all([...Array(K - 1)].map(open))], segs = pages.map((_, k) => path.join(dir, `seg${k}.mp4`));
  await Promise.all(pages.map(async ({ b, p }, k) => { const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', segs[k]], { stdio: ['pipe', 'inherit', 'inherit'] }), done = new Promise((ok, no) => ff.on('close', c => c ? no(new Error('ffmpeg ' + c)) : ok()));
    for (let f = Math.floor(k * N / K); f < Math.floor((k + 1) * N / K); f++) { if (!ff.stdin.write(await shot(p, from + f / FPS))) await new Promise(r => ff.stdin.once('drain', r)); if (!k && f % 90 === 0) console.log(`${f}/${Math.floor(N / K)} ${((Date.now() - t0) / 1000).toFixed(0)}s`); } ff.stdin.end(); await done; await b.close(); }));
  server.close(); const list = path.join(dir, 'segs.txt'), o = path.join(dir, 'picture.mp4'); fs.writeFileSync(list, segs.map(s => `file '${s}'`).join('\n'));
  execFileSync('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', o]); [...segs, list].forEach(f => fs.unlinkSync(f)); console.log(`${o}: ${N} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s`);
})().catch(e => { console.error(e); process.exit(1); });
