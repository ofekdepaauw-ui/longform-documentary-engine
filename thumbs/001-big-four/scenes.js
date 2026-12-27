// Thumbnail ideas for video 1: node engine/render.js thumbs/001-big-four --stills 0,1
const DURATION = 2;
const fat = (x, s, px, py, size, col) => { x.save(); x.lineJoin = 'round'; x.strokeStyle = '#0b1a22'; x.lineWidth = size * .15; x.font = `${size}px ${SLAB}`; x.textAlign = 'center'; x.strokeText(s, px, py); x.fillStyle = '#0b1a22'; x.fillText(s, px + size * .05, py + size * .07); x.fillStyle = col; x.fillText(s, px, py); x.restore(); };
const burst = (x, a, b, px, py) => { x.fillStyle = a; x.fillRect(-100, -100, 2120, 1280); for (let i = 0; i < 18; i++) { const q = i * TAU / 18; poly(x, [[px, py], [px + Math.cos(q) * 2600, py + Math.sin(q) * 2600], [px + Math.cos(q + .17) * 2600, py + Math.sin(q + .17) * 2600]], b); } };
function shred(S) {   // A: the smoking-gun memo goes into the shredder, Tally sees it
  S.layer(0, x => burst(x, '#0f5560', '#187480', 1330, 560));
  tally(S, 520, 2010, { s: 2.75, mood: 'shock', look: [.9, .1], armL: [-.3, -.2], armR: [.2, .2], wind: .2, blink: false, lantern: 0, lit: false });
  S.layer(1, x => {
    x.save(); x.translate(1400, 470); x.rotate(.05); rr(x, -250, -330, 500, 560, 6, '#0b1a22'); rr(x, -238, -318, 476, 540, 4, '#fff6dc'); type(x, 'SMOKING', 0, -165, 82, SLAB, '#d8262f'); type(x, 'GUN', 0, -40, 150, SLAB, '#d8262f'); x.fillStyle = '#b9ad8d'; [20, 62, 104].forEach(y => x.fillRect(-180, y, 360, 14)); x.restore();
    rr(x, 1040, 640, 720, 210, 30, '#0b1a22'); rr(x, 1054, 654, 692, 182, 22, '#e2452f'); rr(x, 1110, 668, 580, 30, 12, '#3a0d10'); oval(x, 1665, 765, 24, 24, '#ffd36b');
    for (let i = 0; i < 15; i++) { const px = 1110 + i * 40, h = 180 + (i * 53) % 110; x.save(); x.translate(px, 836); x.rotate(((i * 37) % 11 - 5) * .022); x.fillStyle = '#0b1a22'; x.fillRect(-3, 0, 34, h + 4); x.fillStyle = i % 3 ? '#fff6dc' : '#f0b9a8'; x.fillRect(0, 0, 28, h); x.restore(); }
  });
}
function gone(S) {   // B: Tally opens the vault, and the 1.9 billion isn't there
  S.layer(0, x => burst(x, '#e8962a', '#ffbf47', 1330, 600));
  S.layer(1, x => {
    rr(x, 960, 330, 820, 720, 40, '#0b1a22'); rr(x, 980, 350, 780, 680, 30, '#5b8a94'); rr(x, 1050, 420, 640, 540, 14, '#0b1a22'); rr(x, 1066, 436, 608, 508, 8, '#122b36'); poly(x, [[1066, 944], [1674, 944], [1590, 850], [1150, 850]], '#1d4150');
    x.strokeStyle = '#9fb4b8'; x.lineWidth = 5; for (let i = 1; i < 6; i++) { x.beginPath(); x.moveTo(1066, 436 + i * 34); x.quadraticCurveTo(1066 + i * 12, 436 + i * 12, 1066 + i * 34, 436); x.stroke(); }
    coin(x, 1370, 880, 46, '€'); poly(x, [[1760, 330], [1960, 250], [1960, 1130], [1760, 1050]], '#0b1a22'); poly(x, [[1772, 348], [1960, 272], [1960, 1108], [1772, 1032]], '#79a7b0'); oval(x, 1870, 690, 40, 76, '#0b1a22'); oval(x, 1870, 690, 28, 60, '#ffd36b');
    x.letterSpacing = '16px'; fat(x, '€1.9B?', 1400, 260, 215, '#fff6dc'); x.letterSpacing = '0px';
  });
  tally(S, 480, 2010, { s: 2.75, mood: 'shock', look: [.9, .3], armL: [-.3, -.2], armR: [.2, .2], wind: .2, blink: false, lantern: 0, lit: false });
}
function drawFrame(S, t) { S.begin(0, PAL.petrol); S.ambient = '#ffffff'; (t < 1 ? shred : gone)(S); S.finish({ vignette: .12, grain: .03 }); }
