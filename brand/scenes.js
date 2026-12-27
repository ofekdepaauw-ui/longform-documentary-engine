// The channel's name lives here, once. YouTube cuts the banner to its middle 1546x423 on a phone and 2560x423 on a computer; a TV shows all of it.
const NAME = ['TALLY', 'THE DAMAGE'], LINE = 'How giants get rich. How they fall.';
const burst = (S, cx, cy, a, b, n = 18) => S.layer(0, x => { x.fillStyle = a; x.fillRect(0, 0, W, H); for (let i = 0; i < n; i++) poly(x, [[cx, cy], ...[0, 1].map(k => [cx + Math.cos((i + k * .5) / n * TAU) * 2600, cy + Math.sin((i + k * .5) / n * TAU) * 2600])], b); x.globalAlpha = .5; x.drawImage(TEX, 0, 0, W, W); });

function avatar(S) {
  S.begin(.6, PAL.petrol); S.ambient = '#ffffff'; burst(S, 512, 560, '#f5b63a', '#ffc95c', 14);
  tally(S, 500, 2090, { s: 2.85, mood: 'sly', look: [.75, .1], lantern: 0, blink: false, wind: 0, armL: [-.1, 0], armR: [.1, 0] });
  S.finish({ vignette: 0, grain: .05 });
}

/** A tower cut from ledger paper; its windows are account lines, some lit. */
function tower(x, px, top, w, base, col, seed, { rot = 0, lit = .3 } = {}) {
  const h = base - top, c = sheet(`tower${seed}`, w, h, (y, r) => { y.fillStyle = col; y.fillRect(0, 0, w, h); y.fillStyle = 'rgba(255,255,255,.16)'; y.fillRect(0, 0, 10, h); y.fillStyle = 'rgba(0,0,0,.16)'; y.fillRect(w * .72, 0, w * .28, h);
    const n = Math.max(2, Math.floor(w / 46)), g = w / (n + .35); for (let j = 0; j < h / 58; j++) for (let i = 0; i < n; i++) { y.fillStyle = r() < lit ? '#ffd873' : 'rgba(9,32,44,.5)'; y.fillRect(g * .35 + i * g, 34 + j * 58, g * .62, 30); } });
  lay(x, c, px, base, { rot, ax: 0, ay: 1, shadow: 26, dx: 10, dy: 8 });
}

function banner(S) {
  S.begin(1.2, PAL.night); S.ambient = '#dce9ee'; burst(S, 1290, 760, '#16566b', '#1c6a80', 22);
  S.layer(1, x => {
    [[-30, 610, 190, 1], [140, 540, 150, 2], [300, 690, 170, 3], [2110, 700, 180, 4], [2270, 560, 160, 5], [2410, 640, 190, 6]].forEach(([a, b, w, s]) => tower(x, a, b, w, 1250, s % 2 ? '#2f8494' : '#3b97a3', s));
    // the empire that falls: cream ledger tower, snapped, its top sliding off
    tower(x, 1800, 770, 200, 1250, PAL.paper, 7, { lit: .1 }); poly(x, [[1790, 800], [1835, 745], [1870, 790], [1915, 735], [1955, 785], [2010, 750], [2010, 830], [1790, 830]], PAL.paper);
    x.save(); x.translate(1850, 770); x.rotate(.3); tower(x, 0, -225, 190, 0, PAL.paper, 8, { lit: .1 }); poly(x, [[-14, 6], [95, -262], [204, 6]].map(([a, b]) => [a, b === 6 ? -222 : b - 40]), PAL.plum); x.restore();
    const r = rng(5); for (let i = 0; i < 16; i++) { const px = 1760 + r() * 620, py = 440 + r() * 560; x.save(); x.translate(px, py); x.rotate(r() * TAU); x.shadowColor = 'rgba(3,10,16,.5)'; x.shadowBlur = 10; x.shadowOffsetY = 6; rr(x, -17, -22, 34, 44, 2, '#f7f0dd'); x.shadowColor = 'transparent'; x.fillStyle = '#9b9c88'; for (let k = 0; k < 4; k++) x.fillRect(-11, -14 + k * 8, 22, 3); x.restore(); }
    const ground = sheet('ground', 1000, 156, y => { y.scale(1 / 2.7, 1 / 2.7); y.fillStyle = '#0f3645'; y.beginPath(); y.moveTo(0, 50); y.quadraticCurveTo(1300, -30, 2700, 60); y.lineTo(2700, 420); y.lineTo(0, 420); y.fill(); }); lay(x, ground, -70, 1070, { s: 2.7, dy: -8 });
  });
  tally(S, 672, 1098, { s: .8, mood: 'sly', look: [.8, 0], armL: [-.35, -.2], armR: [.75, .95], wind: .55, blink: false });
  S.layer(1, x => { x.save(); x.shadowColor = 'rgba(3,10,16,.6)'; x.shadowBlur = 14; x.shadowOffsetX = 6; x.shadowOffsetY = 9; type(x, NAME[0], 930, 690, 190, SLAB, '#fffaf0', 'left');
    x.font = `100px ${SLAB}`; type(x, NAME[1], 930, 816, 100 * 830 / x.measureText(NAME[1]).width, SLAB, '#ffc23d', 'left'); type(x, LINE, 933, 886, 44, TYPED, '#fffaf0', 'left'); x.restore(); });
  S.finish({ vignette: .25 });
}
