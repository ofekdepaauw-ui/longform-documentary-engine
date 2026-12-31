// The look: cut paper with real grain, lit by moving lamps. Canvas 2D, 1920x1080, no image files.
// Characters move at 12 frames a second (stop-motion feel); camera and light move at the full 30.
const W = 1920, H = 1080, TAU = Math.PI * 2;
const PAL = { ink: '#0d1f29', night: '#16394a', petrol: '#245a6b', mist: '#6fa3a8', paper: '#ece2c8', amber: '#f5b649', mustard: '#d99a2b', green: '#3fa66b', plum: '#8e2f45', skin: '#e6a88c' };
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k;
const ease = k => { k = clamp(k); return k * k * (3 - 2 * k); }, out = k => 1 - (1 - clamp(k)) ** 3, back = k => { k = clamp(k) - 1; return 1 + 2.7 * k * k * k + 1.7 * k * k; };
const ramp = (t, a, b, e = ease) => e((t - a) / (b - a)), twos = t => Math.floor(t * 12 + 1e-6) / 12;
const rng = seed => () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const wob = (t, f, s = 0) => Math.sin(t * f * TAU + s) * .6 + Math.sin(t * f * 2.3 * TAU + s * 1.7) * .4;   // smooth, never quite regular
const canvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };

const TEX = (() => {   // paper: speckle plus long fibres, dark and light, on a transparent tile
  const c = canvas(1024, 1024), x = c.getContext('2d'), r = rng(7), im = x.createImageData(1024, 1024);
  for (let i = 0; i < im.data.length; i += 4) { const v = r(), k = v < .5 ? 0 : 255; im.data[i] = im.data[i + 1] = im.data[i + 2] = k; im.data[i + 3] = Math.abs(v - .5) * 62; }
  x.putImageData(im, 0, 0);
  for (let i = 0; i < 1500; i++) { const a = r() * TAU, l = 8 + r() * 34, px = r() * 1024, py = r() * 1024; x.strokeStyle = r() < .55 ? `rgba(0,0,0,${.05 + r() * .1})` : `rgba(255,255,255,${.06 + r() * .13})`; x.lineWidth = .7 + r() * 1.1; x.beginPath(); x.moveTo(px, py); x.quadraticCurveTo(px + Math.cos(a) * l * .5 + r() * 8, py + Math.sin(a) * l * .5, px + Math.cos(a) * l, py + Math.sin(a) * l); x.stroke(); }
  for (let i = 0; i < 26; i++) { const px = r() * 1024, py = r() * 1024, R = 90 + r() * 170, g = x.createRadialGradient(px, py, 0, px, py, R); g.addColorStop(0, r() < .5 ? 'rgba(0,0,0,.09)' : 'rgba(255,255,255,.08)'); g.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = g; x.fillRect(px - R, py - R, 2 * R, 2 * R); }
  return c;
})();
const GRAIN = (() => { const c = canvas(512, 512), x = c.getContext('2d'), r = rng(3), im = x.createImageData(512, 512); for (let i = 0; i < im.data.length; i += 4) { im.data[i] = im.data[i + 1] = im.data[i + 2] = r() * 255; im.data[i + 3] = 255; } x.putImageData(im, 0, 0); return c; })();

const cache = new Map();
/** Draws once on its own sheet of paper, then reuses it: sheet('name', w, h, ctx => {...}). */
function sheet(key, w, h, draw, blur = 0) {
  if (cache.has(key)) return cache.get(key);
  let c = canvas(w, h), x = c.getContext('2d'); draw(x, rng([...key].reduce((a, ch) => a * 31 + ch.charCodeAt(0) | 0, 7))); grainOn(x, w, h);
  if (blur) { const b = canvas(w, h), y = b.getContext('2d'); y.filter = `blur(${blur}px)`; y.drawImage(c, 0, 0); c = b; }
  cache.set(key, c); return c;
}
function grainOn(x, w, h, ox = 0, oy = 0, a = 1) { x.save(); x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = a; x.globalCompositeOperation = 'source-atop'; x.translate(-ox, -oy); x.fillStyle = x.createPattern(TEX, 'repeat'); x.fillRect(ox, oy, w, h); x.restore(); }
/** Lays a sheet on the stage with the soft shadow that makes it read as a separate piece of card. */
function lay(x, c, px, py, { s = 1, sx = s, sy = s, rot = 0, a = 1, shadow = 18, dx = 8, dy = 12, ax = 0, ay = 0 } = {}) {
  x.save(); x.globalAlpha *= a; x.translate(px, py); x.rotate(rot); x.scale(sx, sy);
  if (shadow) { x.shadowColor = 'rgba(3,10,16,.55)'; x.shadowBlur = shadow; x.shadowOffsetX = dx; x.shadowOffsetY = dy; }
  x.drawImage(c, -c.width * ax, -c.height * ay); x.restore();
}
const poly = (x, p, fill) => { x.beginPath(); p.forEach(([a, b], i) => i ? x.lineTo(a, b) : x.moveTo(a, b)); x.closePath(); if (fill) { x.fillStyle = fill; x.fill(); } };
const rr = (x, a, b, w, h, r, fill) => { x.beginPath(); x.roundRect(a, b, w, h, r); if (fill) { x.fillStyle = fill; x.fill(); } };
const oval = (x, a, b, rx, ry, fill, rot = 0) => { x.beginPath(); x.ellipse(a, b, rx, ry, rot, 0, TAU); if (fill) { x.fillStyle = fill; x.fill(); } };
const type = (x, s, px, py, size, font, fill, align = 'center') => { x.font = `${size}px ${font}`; x.textAlign = align; x.textBaseline = 'alphabetic'; x.fillStyle = fill; x.fillText(s, px, py); };
const SLAB = '"Alfa Slab One"', TYPED = '"Special Elite"', HAND = '"Rock Salt"';

// Owner, 27 Dec: brighter and more saturated. One place for the whole film: LIFT = light in the shadows, GRADE = final colour, EDGE = how dark the corners get.
const LIFT = .42, GRADE = 'saturate(1.45) brightness(1.14)', EDGE = .5;
/** Everything in a scene draws through this: camera, depth layers, lights, air. */
class Stage {
  constructor(ctx) { this.x = ctx; this.lm = canvas(W / 4, H / 4); this.l = this.lm.getContext('2d'); }
  begin(t, bg, cam = {}) { this.t = t; this.cam = { x: 0, y: 0, z: 1, rot: 0, ...cam }; this.lights = []; this.ambient = '#5b7d92'; const x = this.x; x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; x.filter = 'none'; x.fillStyle = bg; x.fillRect(0, 0, W, H); }
  /** d = depth: 0 stays still (far away), 1 moves with the camera, more than 1 is in front. */
  layer(d, draw) { const x = this.x, c = this.cam, z = 1 + (c.z - 1) * d; x.save(); x.translate(W / 2, H / 2); x.rotate(c.rot * d); x.scale(z, z); x.translate(-W / 2 - c.x * d, -H / 2 - c.y * d); draw(x); x.restore(); }
  at(px, py, d = 1) { const c = this.cam, z = 1 + (c.z - 1) * d, a = (px - W / 2 - c.x * d) * z, b = (py - H / 2 - c.y * d) * z, r = c.rot * d; return [W / 2 + a * Math.cos(r) - b * Math.sin(r), H / 2 + a * Math.sin(r) + b * Math.cos(r)]; }
  light(px, py, r, col, k = 1, { d = 1, glow = .35, cone = null } = {}) { const [a, b] = this.at(px, py, d), z = 1 + (this.cam.z - 1) * d; this.lights.push({ a, b, r: r * z, col, k, glow, cone, z }); }
  finish({ vignette = .55, dust = 0, grain = .07, flash = 0, flashCol = '#fff', black = 0 } = {}) {
    const x = this.x, l = this.l, t = this.t; x.setTransform(1, 0, 0, 1, 0, 0);
    const paint = (g, L, k) => { const rad = (cx, cy, r) => { const q = g.createRadialGradient(cx, cy, 0, cx, cy, r); q.addColorStop(0, rgba(L.col, k)); q.addColorStop(.35, rgba(L.col, k * .55)); q.addColorStop(1, rgba(L.col, 0)); return q; };
      if (L.cone) { const { ang, spread, len } = L.cone, n = 5; for (let i = 0; i < n; i++) { const s = spread * (1 - i / n * .75), R = len * L.z; g.fillStyle = rad(L.a, L.b, R); g.globalAlpha = 1 / n; g.beginPath(); g.moveTo(L.a, L.b); g.arc(L.a, L.b, R, ang - s, ang + s); g.closePath(); g.fill(); } g.globalAlpha = 1; }
      else { g.fillStyle = rad(L.a, L.b, L.r); g.fillRect(L.a - L.r, L.b - L.r, L.r * 2, L.r * 2); } };
    l.setTransform(.25, 0, 0, .25, 0, 0); l.globalCompositeOperation = 'source-over'; l.fillStyle = this.ambient; l.fillRect(0, 0, W, H); l.fillStyle = `rgba(255,255,255,${LIFT})`; l.fillRect(0, 0, W, H); l.globalCompositeOperation = 'lighter';
    for (const L of this.lights) paint(l, L, L.k);
    x.globalCompositeOperation = 'multiply'; x.drawImage(this.lm, 0, 0, W, H);
    x.globalCompositeOperation = 'lighter'; for (const L of this.lights) if (L.glow) paint(x, { ...L, col: warm(L.col) }, L.k * L.glow * .8);
    if (dust) { const r = rng(11); x.globalCompositeOperation = 'lighter'; for (let i = 0; i < 70; i++) { const sp = 6 + r() * 20, px = (r() * W + t * sp * (r() - .3) * 2 + 40 * wob(t, .07, i) + W * 9) % W, py = (r() * H - t * sp + H * 9) % H, s = 1 + r() * 3.4; let near = 0; for (const L of this.lights) near = Math.max(near, L.k * (1 - Math.hypot(px - L.a, py - L.b) / (L.cone ? L.cone.len * .8 : L.r))); if (near > 0) oval(x, px, py, s, s, `rgba(255,232,190,${clamp(near) * dust * (.25 + .5 * r())})`); } }
    x.globalCompositeOperation = 'overlay'; x.globalAlpha = grain; const n = Math.floor(t * 12), gx = n * 197 % 512, gy = n * 311 % 512; x.save(); x.translate(-gx, -gy); x.fillStyle = x.createPattern(GRAIN, 'repeat'); x.fillRect(gx, gy, W, H); x.restore(); x.globalAlpha = 1;
    x.globalCompositeOperation = 'multiply'; const v = x.createRadialGradient(W / 2, H / 2, H * .42, W / 2, H / 2, H * 1.08); v.addColorStop(0, 'rgba(255,255,255,1)'); v.addColorStop(1, `rgba(${[8, 18, 30].map(c => Math.round(lerp(255, c, vignette * EDGE))).join()},1)`); x.fillStyle = v; x.fillRect(0, 0, W, H);
    x.globalCompositeOperation = 'source-over'; x.filter = GRADE; x.drawImage(x.canvas, 0, 0); x.filter = 'none'; if (flash > 0) { x.fillStyle = rgba(flashCol, flash); x.fillRect(0, 0, W, H); } if (black > 0) { x.fillStyle = `rgba(4,9,13,${clamp(black)})`; x.fillRect(0, 0, W, H); }
  }
}
/** The glow itself, a deeper version of the light's colour, so amber stays amber over blue walls. */
const warm = hex => { if (hex.length === 4) hex = '#' + [...hex.slice(1)].map(c => c + c).join(''); const n = parseInt(hex.slice(1), 16), c = [n >> 16, n >> 8 & 255, n & 255], m = Math.max(...c); if (!m) return '#000000'; return '#' + c.map(v => Math.round(m * (v / m) ** 2.2).toString(16).padStart(2, '0')).join(''); };
function rgba(hex, a) { if (hex.length === 4) hex = '#' + [...hex.slice(1)].map(c => c + c).join(''); const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${n >> 8 & 255},${n & 255},${clamp(a)})`; }

// ---------- Tally, the lead: an accountant who turned detective. Green eyeshade, adding-machine tape for a scarf, brass lantern. ----------
const MOODS = {   // brow lift, brow tilt (+ = worried, - = cross), eyelid, smile (-1..1), pupil size
  calm: [0, 0, .12, .2, 1], curious: [16, 4, 0, .25, 1.1], sly: [4, -9, .34, .8, .95], excited: [26, 2, 0, 1, 1.15], shock: [38, 14, -.12, -.35, .55], fear: [26, 24, -.05, -.8, .6], sad: [8, 24, .36, -.75, 1.1], grim: [-10, -13, .24, -.4, .9] };
const TS = 1.6, tw = 760, th = 860, tallyCanvas = canvas(tw * TS, th * TS), tallyCtx = tallyCanvas.getContext('2d');
/** px, py = the ground between his feet. armL / armR = [shoulder angle, elbow bend] in radians, 0 hangs straight down, + swings to screen right. */
function tally(stage, px, py, o = {}) {
  const { s = 1, t = stage.t, mood = 'calm', mood2 = mood, mix = 0, talk = 0, look = [0, 0], walk = 0, armL = [-.15, -.1], armR = [.5, .5], lantern = 1, lean = 0, head = 0, flip = false, d = 1, wind = .5, blink = true, held = null, lit = true, hide = false } = o;
  const k = twos(t), m1 = MOODS[mood] || MOODS.calm, m2 = MOODS[mood2] || m1, M = m1.map((v, i) => lerp(v, m2[i], ease(mix))), [lift, tilt, lid0, smile, pupil] = M;
  const x = tallyCtx, breath = wob(k, .28) * 3, step = Math.sin(walk * TAU), bob = -Math.abs(Math.cos(walk * TAU)) * (walk ? 9 : 0);
  const lid = blink && (k % 3.7 < .1 || (k + 1.9) % 5.3 < .1) ? 1 : lid0;
  x.setTransform(TS, 0, 0, TS, 0, 0); x.clearRect(0, 0, tw, th); x.translate(330, 800); x.lineCap = 'round'; x.lineJoin = 'round';
  // tape scarf, the part that flies behind
  const tape = (pts, w) => { for (const [ww, col] of [[w + 4, '#b9ad8d'], [w, '#f3ecd6']]) { x.strokeStyle = col; x.lineWidth = ww; x.lineCap = 'butt'; x.beginPath(); pts.forEach(([a, b], i) => i ? x.lineTo(a, b) : x.moveTo(a, b)); x.stroke(); }
    for (let i = 2; i < pts.length - 1; i += 2) { const [a, b] = pts[i], [c, e] = pts[i + 1], an = Math.atan2(e - b, c - a); x.save(); x.translate(a, b); x.rotate(an); type(x, String((i * 7919 + 13) % 900 + 100), 0, 5, 15, TYPED, i % 10 === 4 ? '#b23a48' : '#4b5a5e'); x.restore(); } x.lineCap = 'round'; };
  const fly = []; for (let i = 0; i <= 22; i++) { const q = i / 22; fly.push([-30 - q * (120 + 130 * wind), -415 + bob + q * (190 - 160 * wind) + Math.sin(q * 7 - k * (3 + 5 * wind)) * 24 * q]); } tape(fly, 30);
  // legs
  for (const side of [-1, 1]) { const f = side * step * 46, up = walk ? Math.max(0, side * Math.cos(walk * TAU)) * 22 : 0, hx = side * 30, fx = hx + f + (walk ? 6 : side * 6); x.strokeStyle = side < 0 ? '#1b2f3a' : '#243d49'; x.lineWidth = 34; x.beginPath(); x.moveTo(hx, -190); x.quadraticCurveTo(hx + f * .3 + 9, -100 - up * .5, fx, -22 - up); x.stroke(); x.fillStyle = side < 0 ? '#3a1f1a' : '#52291f'; x.beginPath(); x.ellipse(fx + 14, -12 - up, 40, 17, 0, Math.PI, 0); x.lineTo(fx + 54, -up); x.lineTo(fx - 26, -up); x.closePath(); x.fill(); }
  x.save(); x.translate(0, bob - 190); x.rotate(lean); x.translate(0, 190);
  const arm = (sx, [sh, el], back) => { const sy = -372, A = 98, B = 92, ex = sx + Math.sin(sh) * A, ey = sy + Math.cos(sh) * A, hx = ex + Math.sin(sh + el) * B, hy = ey + Math.cos(sh + el) * B; const col = back ? '#a8721f' : '#c98a24'; x.strokeStyle = back ? '#7d5416' : '#a06c1b'; x.lineWidth = 58; x.beginPath(); x.moveTo(sx, sy); x.lineTo(ex, ey); x.lineTo(hx, hy); x.stroke(); x.strokeStyle = col; x.lineWidth = 51; x.stroke(); const an = sh + el; x.strokeStyle = PAL.paper; x.lineWidth = 45; x.lineCap = 'butt'; x.beginPath(); x.moveTo(hx + Math.sin(an) * 10, hy + Math.cos(an) * 10); x.lineTo(hx + Math.sin(an) * 27, hy + Math.cos(an) * 27); x.stroke(); x.lineCap = 'round'; const gx = hx + Math.sin(an) * 44, gy = hy + Math.cos(an) * 44; oval(x, gx, gy, 25, 23, back ? '#d08d70' : PAL.skin); return [gx, gy, an]; };
  const backHand = arm(-62, armL, true);
  // coat
  x.fillStyle = '#a06c1b'; x.beginPath(); x.moveTo(-84, -402); x.quadraticCurveTo(-128, -250, -146 - step * 9, -84); x.quadraticCurveTo(0, -58, 146 - step * 9, -84); x.quadraticCurveTo(126, -250, 84, -402); x.quadraticCurveTo(0, -442, -84, -402); x.fill();
  x.fillStyle = PAL.mustard; x.beginPath(); x.moveTo(-78, -400); x.quadraticCurveTo(-120, -250, -137 - step * 9, -92); x.quadraticCurveTo(0, -67, 137 - step * 9, -92); x.quadraticCurveTo(118, -250, 78, -400); x.quadraticCurveTo(0, -436, -78, -400); x.fill();
  poly(x, [[14, -400], [40, -80], [137 - step * 9, -92], [118, -230], [78, -400]], 'rgba(120,72,14,.22)');
  poly(x, [[-40, -410], [8, -300], [48, -410]], '#f3ecd6'); poly(x, [[0, -392], [16, -392], [20, -318], [8, -302], [-3, -318]], PAL.plum);
  poly(x, [[-60, -412], [-34, -418], [10, -292], [-22, -318], [-34, -340], [-66, -352]], '#e6ad45'); poly(x, [[66, -412], [42, -418], [10, -292], [40, -318], [50, -340], [76, -352]], '#c98a24');
  x.strokeStyle = 'rgba(90,52,8,.55)'; x.lineWidth = 4; x.beginPath(); x.moveTo(10, -290); x.quadraticCurveTo(22, -180, 24, -76); x.stroke(); for (const b of [-256, -206, -156]) oval(x, 0, b, 8, 8, '#5d3a10');
  rr(x, 56, -232, 56, 14, 5, '#a06c1b'); x.save(); x.translate(76, -230); x.rotate(-.12); rr(x, -5, -44, 11, 46, 2, PAL.green); poly(x, [[-5, -44], [6, -44], [.5, -58]], PAL.paper); x.restore(); rr(x, -112, -214, 60, 14, 5, '#a06c1b');
  // scarf round the neck and its front tail
  x.lineCap = 'butt'; tape([...Array(13)].map((_, i) => { const a = Math.PI * (1.08 - i / 12 * 1.16); return [Math.cos(a) * 66, -424 + Math.sin(a) * 30]; }), 36); tape([...Array(9)].map((_, i) => [-34 - i * 2 + Math.sin(i * .8 - k * 3) * 3 * i * wind * .5, -404 + i * 17]), 32);
  // head
  x.save(); x.translate(4, -432 + breath * .5); x.rotate(head + wob(k, .17, 2) * .012); x.translate(0, -8);
  oval(x, -92, -88, 21, 29, '#d08d70'); oval(x, -90, -88, 10, 16, '#a86f49');
  x.fillStyle = '#2b3b42'; for (const [a, b, c, e] of [[-84, -128, 30, 40], [-96, -112, 22, 30], [84, -130, 20, 30]]) oval(x, a, b, c, e);
  x.fillStyle = '#c98468'; x.beginPath(); x.moveTo(-92, -150); x.bezierCurveTo(-104, -40, -74, 22, 6, 24); x.bezierCurveTo(88, 22, 104, -48, 94, -150); x.bezierCurveTo(86, -226, -84, -226, -92, -150); x.fill();
  x.fillStyle = PAL.skin; x.beginPath(); x.moveTo(-86, -150); x.bezierCurveTo(-97, -42, -68, 16, 6, 18); x.bezierCurveTo(82, 16, 97, -50, 88, -150); x.bezierCurveTo(80, -218, -78, -218, -86, -150); x.fill();
  oval(x, -52, -34, 24, 15, 'rgba(206,92,70,.28)'); oval(x, 74, -34, 18, 14, 'rgba(206,92,70,.28)');
  const mw = 34 + smile * 9, my = -14, op = clamp(talk) * 27 + (mood2 === 'shock' && mix > .5 || mood === 'shock' && mix < .5 ? 12 : 0);   // mouth
  x.save(); x.translate(20, my); const lips = new Path2D(); lips.moveTo(-mw, -smile * 9); lips.quadraticCurveTo(0, smile * 15 - op * .25, mw, -smile * 9); lips.quadraticCurveTo(0, smile * 15 + op * 1.9 + 2, -mw, -smile * 9); lips.closePath(); if (op > 3) { x.fillStyle = '#4a1720'; x.fill(lips); x.save(); x.clip(lips); rr(x, -mw, -smile * 9 - 9, mw * 2, 13 + op * .12, 3, '#f7f0dd'); oval(x, 2, smile * 15 + op * 1.05 + 5, mw * .55, op * .42, '#c4545c'); x.restore(); } x.strokeStyle = '#6b2f2a'; x.lineWidth = 6; x.stroke(lips); x.restore();
  for (const [ex, R] of [[-26, 35], [60, 33]]) {   // glasses and eyes
    oval(x, ex, -88, R, R, '#fbf6e6'); const qx = ex + 4 + look[0] * 15, qy = -86 + look[1] * 13; oval(x, qx, qy, 14 * Math.sqrt(pupil), 14 * Math.sqrt(pupil), '#7a4a1e'); oval(x, qx, qy, 9.5 * pupil, 9.5 * pupil, '#0c171d'); oval(x, qx + 4, qy - 5, 3.8, 3.8, '#fff');
    x.save(); oval(x, ex, -88, R, R); x.clip(); x.fillStyle = '#d08d70'; x.save(); x.translate(ex, -88 - R); x.rotate((ex < 0 ? -1 : 1) * tilt * .012); x.fillRect(-R * 1.4, -20, R * 2.8, 20 + R * 2 * clamp(lid, -.2, 1)); x.restore(); if (lit) poly(x, [[ex - R, -72], [ex - R * .2, -126], [ex + R * .15, -126], [ex - R * .65, -58]], 'rgba(255,255,255,.2)'); x.restore();
    x.strokeStyle = '#1b2a31'; x.lineWidth = 7; oval(x, ex, -88, R, R); x.stroke(); }
  x.beginPath(); x.moveTo(8, -92); x.quadraticCurveTo(17, -100, 27, -92); x.stroke(); x.beginPath(); x.moveTo(-60, -94); x.lineTo(-88, -100); x.stroke();
  x.fillStyle = '#d58c6e'; x.beginPath(); x.moveTo(12, -84); x.bezierCurveTo(16, -54, 52, -60, 48, -40); x.bezierCurveTo(44, -24, 8, -26, 4, -40); x.bezierCurveTo(2, -56, 12, -62, 12, -84); x.fill();
  for (const [ex, dir] of [[-26, -1], [60, 1]]) { x.save(); x.translate(ex, -136 - lift * .7); x.rotate(dir * tilt * .022); x.fillStyle = '#2b3b42'; x.beginPath(); x.moveTo(-34, 7); x.quadraticCurveTo(0, -17, 34, 5); x.quadraticCurveTo(2, 0, -34, 7); x.fill(); x.strokeStyle = '#2b3b42'; x.lineWidth = 6; x.stroke(); x.restore(); }
  // hair, eyeshade: a band and a see-through green brim that tints what is under it
  x.save(); x.translate(0, -17);
  x.fillStyle = '#2b3b42'; x.beginPath(); x.moveTo(-90, -164); x.bezierCurveTo(-82, -248, 78, -250, 92, -164); x.quadraticCurveTo(0, -196, -90, -164); x.fill(); for (const [a, b, r] of [[-16, -226, -.55], [12, -228, .25]]) { x.save(); x.translate(a, b); x.rotate(r + wob(k, .4, a) * .1 * wind); poly(x, [[-13, 12], [13, 12], [2, -28]], '#2b3b42'); x.restore(); }
  x.fillStyle = '#17472f'; x.beginPath(); x.moveTo(-95, -178); x.quadraticCurveTo(0, -212, 96, -178); x.lineTo(95, -156); x.quadraticCurveTo(0, -190, -94, -156); x.closePath(); x.fill();
  x.save(); x.globalAlpha = .84; const g = x.createLinearGradient(0, -190, 60, -110); g.addColorStop(0, '#2c8a57'); g.addColorStop(1, '#69d193'); x.fillStyle = g; x.beginPath(); x.moveTo(-93, -160); x.quadraticCurveTo(0, -192, 95, -160); x.bezierCurveTo(136, -140, 142, -122, 128, -116); x.bezierCurveTo(70, -146, -40, -150, -112, -128); x.bezierCurveTo(-118, -140, -108, -152, -93, -160); x.fill(); x.restore(); x.strokeStyle = 'rgba(205,255,222,.75)'; x.lineWidth = 3.5; x.beginPath(); x.moveTo(122, -121); x.bezierCurveTo(68, -148, -38, -152, -106, -132); x.stroke();
  x.restore(); x.restore();
  let hand = arm(64, armR, false), lamp = null;
  if (lantern) { const [hx, hy] = hand, sw = wob(k, .45, 1) * .1 * (walk ? 1.6 : 1); x.save(); x.translate(hx, hy + 6); x.rotate(-lean + sw); x.strokeStyle = '#8a5a18'; x.lineWidth = 6; x.beginPath(); x.arc(0, 24, 25, Math.PI, 0); x.stroke(); poly(x, [[-31, 32], [31, 32], [21, 14], [-21, 14]], '#c58a2c'); rr(x, -29, 32, 58, 68, 8, '#ffe7a6'); const gg = x.createRadialGradient(0, 68, 2, 0, 68, 36); gg.addColorStop(0, '#fff'); gg.addColorStop(.5, '#ffd873'); gg.addColorStop(1, '#f0a02c'); x.fillStyle = lantern > .15 ? gg : '#51616a'; x.fillRect(-27, 33, 54, 66); x.strokeStyle = '#8a5a18'; x.lineWidth = 5; for (const a of [-28, 0, 28]) { x.beginPath(); x.moveTo(a, 32); x.lineTo(a, 100); x.stroke(); } rr(x, -36, 98, 72, 15, 4, '#c58a2c'); oval(x, hand[0] - hx, -4, 23, 17, PAL.skin); x.restore(); lamp = [hx - Math.sin(-lean + sw) * 72, hy + 74]; }
  if (held) { x.save(); x.translate(backHand[0], backHand[1]); held(x); oval(x, 0, 4, 22, 18, '#d08d70'); x.restore(); }
  x.restore(); grainOn(x, tw * TS, th * TS, 0, 0, .8);
  const f = flip ? -1 : 1, toStage = ([a, b]) => { const c = Math.cos(lean), e = Math.sin(lean), yy = b + 190; return [px + f * s * (a * c - yy * e), py + s * (bob - 190 + a * e + yy * c)]; };
  if (!hide) stage.layer(d, y => { y.save(); y.translate(px, py); y.scale(f * s, s); y.shadowColor = 'rgba(3,10,16,.5)'; y.shadowBlur = 22; y.shadowOffsetX = 12; y.shadowOffsetY = 12; y.drawImage(tallyCanvas, -330, -800, tw, th); y.restore(); });
  if (lamp && lantern > 0) { const [lx, ly] = toStage(lamp), fl = 1 + wob(t, 2.1) * .035; stage.light(lx, ly, 620 * s * fl, '#ffb84d', 1.05 * lantern, { d, glow: .3 }); stage.light(lx, ly, 170 * s * fl, '#ffe9b8', .9 * lantern, { d, glow: .55 }); return [lx, ly]; }
}
