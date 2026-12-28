// The second look (28 Dec 2026): the owner found the cartoon face too childish. A torn wordmark, a night city, one small figure with a lamp.
// YouTube cuts the banner to its middle 1546x423 on a phone and 2560x423 on a computer; a TV shows all of it.
const LINE = 'HOW GIANTS GET RICH.  HOW THEY FALL.', INK = '#08161d', CREAM = '#f3ead6', AMBER = '#f7a81b';

/** Text on a sheet of paper torn straight across: the lower half has slipped, and light comes through the gap. */
function torn(x, cx, cy, w, h, draw, { gap, slip, tilt, at, rough, glow, inset = 0 }) {
  const r = rng(9), edge = [...Array(61)].map((_, i) => [w * i / 60, h * at - (i / 60 - .5) * tilt + (r() - .5) * rough]);
  const half = up => { const c = canvas(w, h), y = c.getContext('2d'); poly(y, up ? [[0, 0], [w, 0], ...[...edge].reverse().map(([a, b]) => [a, b - gap / 2])] : [...edge.map(([a, b]) => [a, b + gap / 2]), [w, h], [0, h]]); y.clip(); draw(y); grainOn(y, w, h, 0, 0, .7); return c; };
  if (glow) { x.save(); x.globalCompositeOperation = 'lighter'; x.filter = `blur(${gap * 1.4}px)`; x.strokeStyle = glow; x.lineWidth = gap * 1.6; x.beginPath(); edge.filter(([a]) => a > inset && a < w - inset).forEach(([a, b], i) => x[i ? 'lineTo' : 'moveTo'](cx - w / 2 + a, cy - h / 2 + b)); x.globalAlpha = .55; x.stroke(); x.restore(); }
  for (const up of [false, true]) lay(x, half(up), cx - w / 2 + (up ? 0 : slip), cy - h / 2, { shadow: gap, dx: gap * .2, dy: gap * .4 });
}
const finish = x => { x.globalCompositeOperation = 'overlay'; x.globalAlpha = .1; x.fillStyle = x.createPattern(GRAIN, 'repeat'); x.fillRect(0, 0, W, H); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; };

/** The name's first letter, torn. */
function avatar(S, name, { bg = AMBER, fg = INK, glow = null } = {}) {
  const x = S.x; x.fillStyle = bg; x.fillRect(0, 0, W, H); x.globalAlpha = .5; x.drawImage(TEX, 0, 0); x.globalAlpha = 1;
  torn(x, 512, 512, 1024, 1024, y => { y.font = '100px Anton'; const m = y.measureText(name[0]), k = 640 / m.actualBoundingBoxAscent * 100; y.translate(512, 0); y.scale(1.22, 1); type(y, name[0], 0, 832, k, 'Anton', fg); }, { gap: 40, slip: 40, tilt: 330, at: .53, rough: 5, glow });
  finish(x);
}

/** One small figure, seen only as a shape, holding a lamp. */
function figure(x) {
  x.save(); x.translate(1948, 924); x.fillStyle = '#040b10'; x.strokeStyle = '#040b10'; x.lineCap = 'round';
  poly(x, [[-15, 0], [-12, -62], [1, -62], [-3, 0]]); x.fill(); poly(x, [[4, 0], [0, -62], [13, -62], [17, 0]]); x.fill();   // legs
  x.beginPath(); x.moveTo(-15, -132); x.quadraticCurveTo(-24, -90, -25, -38); x.lineTo(23, -38); x.quadraticCurveTo(22, -90, 15, -132); x.quadraticCurveTo(0, -143, -15, -132); x.fill();   // long coat
  x.lineWidth = 11; x.beginPath(); x.moveTo(-14, -126); x.lineTo(-23, -72); x.stroke(); x.beginPath(); x.moveTo(12, -125); x.lineTo(29, -98); x.lineTo(47, -104); x.stroke();
  oval(x, 1, -151, 10.5, 13); x.fill(); oval(x, 2, -158, 21, 4.5, null, -.05); x.fill(); x.beginPath(); x.moveTo(-12, -159); x.lineTo(-9, -177); x.quadraticCurveTo(1, -172, 11, -177); x.lineTo(14, -159); x.fill();   // head, hat
  x.lineWidth = 2.5; x.beginPath(); x.moveTo(48, -104); x.lineTo(48, -92); x.stroke(); rr(x, 40, -92, 16, 24, 3); x.fill(); x.restore();
}

function banner(S, name) {
  S.begin(1.2, INK); const x = S.x, r = rng(21), g = x.createLinearGradient(0, 0, 0, 1000); g.addColorStop(0, '#050f15'); g.addColorStop(.55, '#0c2a37'); g.addColorStop(1, '#2a5561'); x.fillStyle = g; x.fillRect(0, 0, W, H);
  const haze = (a, b, R, c) => { const q = x.createRadialGradient(a, b, 0, a, b, R); q.addColorStop(0, c); q.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = q; x.fillRect(a - R, b - R, 2 * R, 2 * R); };
  haze(1280, 1010, 1150, 'rgba(236,150,48,.34)');
  const block = (a, top, w, col, lit, seed) => { const h = 1200 - top, c = sheet(`b${seed}`, w, h, (y, q) => { y.fillStyle = col; y.fillRect(0, 0, w, h); y.fillStyle = 'rgba(0,0,0,.22)'; y.fillRect(w * .66, 0, w, h); for (let j = 22; j < h; j += 26) for (let i = 14; i < w - 14; i += 20) if (q() < lit) { y.fillStyle = q() < .8 ? 'rgba(255,190,84,.9)' : 'rgba(255,226,170,.9)'; y.fillRect(i, j, 9, 13); } }); lay(x, c, a, top, { shadow: 20, dx: 6, dy: 0 }); };
  for (let a = -30, i = 0; a < W; i++) { const w = 90 + r() * 90, far = Math.abs(a + w / 2 - 1280) / 1280; block(a, 905 - far * 250 - r() * 70, w, '#16404f', .05, 100 + i); a += w + 4; }   // far row, low behind the name
  for (const [a, top, w, i] of [[-40, 470, 210, 1], [185, 590, 150, 2], [350, 700, 120, 3], [2085, 690, 120, 4], [2215, 560, 160, 5], [2385, 440, 220, 6]]) block(a, top, w, '#0b2530', .13, i);
  x.fillStyle = '#06131a'; x.fillRect(0, 924, W, H); haze(1985, 905, 300, 'rgba(255,176,64,.45)');
  // one small figure, seen only as a shape, holding the one lamp
  figure(x);
  haze(1996, 844, 90, 'rgba(255,196,96,.85)'); haze(1996, 844, 22, 'rgba(255,248,222,1)');
  x.font = '100px Anton'; const m = x.measureText(name), k = Math.min(1230 / m.width, 230 / m.actualBoundingBoxAscent) * 100;
  torn(x, 1235, 690, 1400, 360, y => type(y, name, 700, 290, k, 'Anton', CREAM), { gap: 8, slip: 9, tilt: 74, at: .5, rough: 4, glow: '#ff9d1e', inset: 90 });
  x.letterSpacing = '7px'; type(x, LINE, 1235, 882, 37, 'Archivo', '#f3ead6'); x.letterSpacing = '0px'; finish(x);
}

/** The same banner in the thumbnails' colours (docs/STORY_RULES.md): black, white words, yellow for the one thing to look at, red for the tower that fails. */
function bannerBlack(S, name) {
  const BLACK = '#0d0d0d', WHITE = '#e2e2e2', YELLOW = '#FFD400', RED = '#E1251B';
  S.begin(1.2, BLACK); const x = S.x, r = rng(21), cx = 1235, cy = 700;
  for (let i = 0; i < 22; i++) poly(x, [[cx, cy], ...[0, 1].map(k => [cx + Math.cos((i + k * .5) / 22 * TAU) * 2600, cy + Math.sin((i + k * .5) / 22 * TAU) * 2600])], '#19191b');
  const haze = (a, b, R, c) => { const q = x.createRadialGradient(a, b, 0, a, b, R); q.addColorStop(0, c); q.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = q; x.fillRect(a - R, b - R, 2 * R, 2 * R); };
  haze(cx, cy, 1050, 'rgba(138,143,152,.5)');
  const block = (a, top, w, col, lit, seed, rot = 0) => { const h = 1000 - top, c = sheet(`k${seed}`, w, h, (y, q) => { y.fillStyle = col; y.fillRect(0, 0, w, h); y.fillStyle = 'rgba(0,0,0,.25)'; y.fillRect(w * .66, 0, w, h); for (let j = 26; j < h; j += 36) for (let i = 16; i < w - 18; i += 28) { y.fillStyle = q() < lit ? YELLOW : 'rgba(0,0,0,.3)'; y.fillRect(i, j, 13, 19); } }); lay(x, c, a, 1000, { ay: 1, rot, shadow: 26, dx: 8, dy: 4 }); };
  for (const [a, top, w, i] of [[-40, 470, 200, 1], [175, 590, 150, 2], [340, 690, 120, 3], [2110, 700, 120, 4], [2400, 480, 200, 6]]) block(a, top, w, i % 2 ? '#3a3d43' : '#4a4e55', .12, i);
  block(2245, 560, 145, '#3a3d43', .12, 5); block(1893, 575, 132, RED, 0, 7, .07);
  x.fillStyle = '#060606'; x.fillRect(0, 924, W, H); haze(1996, 850, 280, 'rgba(255,212,0,.38)');
  figure(x); haze(1996, 844, 90, 'rgba(255,212,0,.85)'); haze(1996, 844, 22, 'rgba(255,250,215,1)');
  x.font = '100px Anton'; const m = x.measureText(name), k = Math.min(1230 / m.width, 230 / m.actualBoundingBoxAscent) * 100;
  // the light in the tear is a strip of yellow paper showing through, cut to the letters and only in the gap
  x.save(); x.shadowColor = 'rgba(0,0,0,.8)'; x.shadowBlur = 26; x.shadowOffsetY = 8; x.lineJoin = 'round'; x.lineWidth = 26; x.strokeStyle = '#0b0d14'; x.font = `${k}px Anton`; x.textAlign = 'center'; x.strokeText(name, cx + 4, 800); x.restore();
  x.save(); poly(x, [[535, 711], [1935, 637], [1935, 669], [535, 743]]); x.clip(); type(x, name, cx + 4, 800, k, 'Anton', YELLOW); x.restore();
  torn(x, cx, 690, 1400, 360, y => type(y, name, 700, 290, k, 'Anton', WHITE), { gap: 17, slip: 9, tilt: 74, at: .5, rough: 4 });
  x.letterSpacing = '7px'; type(x, LINE, cx, 882, 37, 'Archivo', WHITE); x.letterSpacing = '0px'; finish(x);
}
