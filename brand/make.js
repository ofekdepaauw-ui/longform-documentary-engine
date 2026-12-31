// Profile picture and banner, drawn with the film's own paper, light and Tally: NODE_PATH=$(npm root -g) node brand/make.js [NAME]
// Writes brand/out/: the two upload files, plus check.jpg (the avatar and banner at the sizes YouTube really shows).
const { chromium } = require('playwright'), fs = require('fs'), path = require('path'), assert = require('assert');
const ROOT = path.resolve(__dirname, '..'), OUT = path.join(__dirname, 'out'), read = f => fs.readFileSync(path.join(ROOT, f), 'utf8');
const swap = (s, a, b) => { assert(s.includes(a), `engine/stage.js no longer contains: ${a}`); return s.replace(a, b); };
const NAME = (process.argv[2] || 'UNACCOUNTED').trim().toUpperCase() || 'UNACCOUNTED';
const font = [['Anton', 'anton'], ['Archivo', 'archivo-600'], ['Special Elite', '../../engine/fonts/special-elite']].map(([n, f]) => `@font-face{font-family:"${n}";src:url(data:font/woff2;base64,${fs.readFileSync(path.join(__dirname, 'fonts', f + '.woff2')).toString('base64')})}`).join('');
(async () => {
  fs.mkdirSync(OUT, { recursive: true }); const b = await chromium.launch(), done = {};
  for (const [name, w, h, ts] of [['avatar', 1024, 1024, 1.6], ['banner', 2560, 1440, 1.6]]) {
    const p = await b.newPage(); p.on('pageerror', e => { throw e; });
    const stage = swap(swap(read('engine/stage.js'), 'const W = 1920, H = 1080', `const W = ${w}, H = ${h}`), 'TS = 1.6', `TS = ${ts}`);
    await p.setContent(`<style>${font}</style><canvas id="c" width="${w}" height="${h}"></canvas>`);
    await p.evaluate(() => Promise.all(['Anton', 'Archivo', 'Special Elite'].map(f => document.fonts.load(`40px "${f}"`))));
    await p.addScriptTag({ content: stage + read('brand/scenes.js') + `;${name}(new Stage(document.getElementById('c').getContext('2d', { alpha: false })), ${JSON.stringify(NAME)});` });
    const url = await p.evaluate(n => document.getElementById('c').toDataURL(n === 'avatar' ? 'image/png' : 'image/jpeg', .94), name), buf = Buffer.from(url.split(',')[1], 'base64');
    fs.writeFileSync(path.join(OUT, name + (name === 'avatar' ? '.png' : '.jpg')), buf); done[name] = url;
    assert(buf.length < (name === 'banner' ? 6e6 : 15e6), name + ' is over YouTube\'s upload limit');
  }
  const p = await b.newPage({ viewport: { width: 1300, height: 1010 } }), a = (s, bg = 'transparent') => `<img src="${done.avatar}" style="width:${s}px;height:${s}px;border-radius:50%;background:${bg}">`;
  const crop = (w, h, sw, sh) => `<div style="width:${w}px;height:${h}px;overflow:hidden;position:relative;border-radius:10px"><img src="${done.banner}" style="position:absolute;width:${2560 * w / sw}px;left:${-(2560 - sw) / 2 * w / sw}px;top:${-(1440 - sh) / 2 * w / sw}px"></div>`;
  await p.setContent(`<body style="margin:0;padding:15px;background:#fff;display:grid;gap:12px;font:14px sans-serif">Computer<div>${crop(1240, 205, 2560, 423)}</div>Phone<div style="display:flex;gap:20px;align-items:center">${crop(390, 107, 1546, 423)}${[160, 98, 48, 32, 24].map(s => a(s)).join('')}<div style="background:#0f0f0f;padding:14px;display:flex;gap:14px">${[98, 48, 32, 24].map(s => a(s)).join('')}</div></div>TV<div>${crop(800, 450, 2560, 1440)}</div>`);
  await p.screenshot({ path: path.join(OUT, 'check.jpg'), quality: 90 }); await b.close();
})().catch(e => { console.error(e); process.exit(1); });
