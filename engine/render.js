// node engine/render.js <folder> [--stills 1.5,8,...] [--from s --to s] [--shots]
// --shots keeps each shot in <folder>/shots/ and redraws only the ones whose code changed. A new voice, or a change outside the shots, redraws all.
// Draws <folder>/scenes.js frame by frame. --stills writes <folder>/preview/tNN.jpg; otherwise <folder>/picture.mp4 (no sound: engine/mix.py adds it).
const { chromium } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path'), os = require('os'), crypto = require('crypto'), assert = require('assert'), { spawn, execFileSync } = require('child_process');
if (!process.argv[2]) { console.error('Usage: node engine/render.js <folder> [--stills 1.5,8,...] [--from s --to s] [--shots]'); process.exit(2); }
const ROOT = path.resolve(__dirname, '..'), dir = path.resolve(process.argv[2]), rel = path.relative(ROOT, dir), FPS = 30;
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2' };
const server = http.createServer((q, r) => { let reqPath; try { reqPath = decodeURIComponent(q.url.split('?')[0]); } catch { r.writeHead(400); return r.end(); } const p = path.join(ROOT, reqPath); if (!p.startsWith(ROOT + path.sep) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(r); });
/** scenes.js cut into [everything shared, [each shot's own text]]. A shot opens at the start of a line with `shot(` or `[() =>`; other code at the start of a line is shared.
 *  If the count is not what the page reports (shots made in a loop), all of it counts as shared. */
function chunks(text, n) { const own = [], common = []; let to = common; for (const l of text.split('\n')) { if (/^(shot\(|\[\(\) ?=>)/.test(l)) own.push(to = []); else if (/^[^\s})\]]/.test(l)) to = common; to.push(l); } return own.length === n ? [common.join('\n'), own.map(o => o.join('\n'))] : [text, Array(n).fill('')]; }
assert.deepStrictEqual(chunks('const a = 1;\nshot(x, {}, () => {\n  one\n});\nconst f = () => {\n  2\n};\nshot(y);', 2), ['const a = 1;\nconst f = () => {\n  2\n};', ['shot(x, {}, () => {\n  one\n});', 'shot(y);']]);
(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const open = async () => { const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1920, height: 1080 } }); p.on('pageerror', e => { console.error('[page]', e.message); process.exitCode = 1; }); p.on('console', m => m.type() === 'error' && console.error('[page]', m.text()));
    await p.goto(`http://127.0.0.1:${server.address().port}/engine/page.html?ep=${encodeURIComponent(rel)}`); await p.waitForFunction('window.ready || window.failed', null, { timeout: 30000 }); const bad = await p.evaluate('window.failed'); if (bad) throw new Error(bad); return { b, p }; };
  // the canvas is read straight out: faster than a page screenshot
  const shot = async (p, t) => Buffer.from(await p.evaluate(t => { frame(t); return document.getElementById('c').toDataURL('image/jpeg', .93).split(',')[1]; }, t), 'base64');
  const stills = arg('--stills');
  if (stills) { const { b, p } = await open(), o = path.join(dir, 'preview'); fs.mkdirSync(o, { recursive: true }); for (const t of stills.split(',').map(Number)) fs.writeFileSync(path.join(o, `t${t.toFixed(2).padStart(6, '0')}.jpg`), await shot(p, t)); await b.close(); server.close(); return; }
  const first = await open(), length = await first.p.evaluate('DURATION'), t0 = Date.now(), file = path.join(dir, 'picture.mp4'), list = path.join(dir, 'segs.txt');
  // Frames from `from` for `n` frames into one file; the .part name keeps a broken-off file from being taken for a finished one.
  const film = async (p, from, n, file, say) => { const part = file.replace(/\.mp4$/, '.part.mp4'), ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', part], { stdio: ['pipe', 'inherit', 'inherit'] }), done = new Promise((ok, no) => ff.on('close', c => c ? no(new Error('ffmpeg ' + c)) : ok()));
    ff.stdin.on('error', () => {});
    for (let f = 0; f < n; f++) { if (!ff.stdin.write(await shot(p, (from + f) / FPS))) await new Promise(r => ff.stdin.once('drain', r)); if (say && f % 90 === 0) console.log(`${f}/${n} ${((Date.now() - t0) / 1000).toFixed(0)}s`); } ff.stdin.end(); await done; fs.renameSync(part, file); };
  const envWorkers = Number.parseInt(process.env.RENDER_WORKERS || '', 10);
  const maxWorkers = Math.max(1, Math.min(8, Number.isFinite(envWorkers) && envWorkers > 0 ? envWorkers : os.cpus().length));
  const crew = async jobs => { const K = Math.max(1, Math.min(maxWorkers, jobs)); return [first, ...await Promise.all([...Array(K - 1)].map(open))]; };
  const join = files => { const part = file.replace(/\.mp4$/, '.part.mp4'); try { fs.writeFileSync(list, files.map(s => `file '${s.replace(/'/g, "'\\''")}'`).join('\n')); execFileSync('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', part]); fs.renameSync(part, file); } finally { if (fs.existsSync(list)) fs.unlinkSync(list); if (fs.existsSync(part)) fs.unlinkSync(part); } };
  if (process.argv.includes('--shots')) {
    const S = await first.p.evaluate(`(typeof SHOTS !== 'undefined' && SHOTS.length ? SHOTS.map(s => [s.at(), !!s.cfg.wipe]) : SCENES.map(s => [s[0](), false]))`), read = f => fs.readFileSync(path.join(ROOT, f), 'utf8'), sha = s => crypto.createHash('sha1').update(s).digest('hex').slice(0, 16);
    const [common, own] = chunks(fs.readFileSync(path.join(dir, 'scenes.js'), 'utf8'), S.length), base = sha([common, ...['engine/stage.js', 'engine/page.html', 'engine/render.js', 'library/pieces.js'].map(read), fs.readFileSync(path.join(dir, 'voice/lines.json'), 'utf8')].join('\0'));
    const o = path.join(dir, 'shots'), at = i => i < S.length ? Math.ceil(S[i][0] * FPS - 1e-6) : Math.round(length * FPS); fs.mkdirSync(o, { recursive: true });
    const plan = S.map((s, i) => ({ from: at(i), n: at(i + 1) - at(i), file: path.join(o, sha([base, own[i], s, S[i + 1], i, length].join('\0')) + '.mp4') })).filter(s => s.n > 0), todo = plan.filter(s => !fs.existsSync(s.file)), count = todo.length;
    if (!plan.length) { await first.b.close(); server.close(); throw new Error('no shots to render'); }
    console.log(`${plan.length} shots, ${count} to draw`); if (!own[0]) console.log('could not tell the shots apart in scenes.js, so any change redraws them all');
    if (count) await Promise.all((await crew(count)).map(async ({ b, p }) => { for (let s; (s = todo.shift());) { await film(p, s.from, s.n, s.file); console.log(`drew the shot at ${(s.from / FPS).toFixed(1)}s, ${todo.length} waiting, ${((Date.now() - t0) / 1000).toFixed(0)}s`); } await b.close(); })); else await first.b.close();
    server.close(); join(plan.map(s => s.file)); fs.writeFileSync(path.join(o, 'plan.json'), JSON.stringify(plan.map(s => [s.from / FPS, s.n / FPS])));
    const keep = new Set(plan.map(s => path.basename(s.file)).concat('plan.json')); for (const f of fs.readdirSync(o)) if (!keep.has(f)) fs.unlinkSync(path.join(o, f)); return console.log(`${file}: ${count} of ${plan.length} shots drawn, ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  const from = +arg('--from', 0), to = +arg('--to', length), N = Math.round((to - from) * FPS), pages = await crew(Math.ceil(N / 60)), K = pages.length, cut = k => Math.floor(k * N / K), segs = pages.map((_, k) => path.join(dir, `seg${k}.mp4`));
  await Promise.all(pages.map(async ({ b, p }, k) => { await film(p, from * FPS + cut(k), cut(k + 1) - cut(k), segs[k], !k); await b.close(); }));
  server.close(); join(segs); segs.forEach(f => fs.unlinkSync(f)); console.log(`${file}: ${N} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s`);
})().catch(e => { console.error(e); process.exit(1); });
