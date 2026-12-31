// Cut-paper thumbnails: NODE_PATH=$(npm root -g) node paper.js <know|eyes|box|behind|peel (video 2)|fine|paid|burning|blind|blind2 (video 1)|burst|gag|peek|snow|sorry|arrow|fixed|fixed2 (video 4)|lens|both|both2 (video 1)|busy (video 2)> out.jpg
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
const [which, out, spec] = process.argv.slice(2), OWN = spec && JSON.parse(spec);   // spec (tools/auto.py): {words: ["ALL", "GOOD"], shapes: [...]} puts other words on a scene, or draws a new object for the scene `prop`
const font = fs.readFileSync(path.join(__dirname, 'fonts/anton.ttf')).toString('base64'), hand = fs.readFileSync(path.join(__dirname, '../engine/fonts/caveat-brush.woff2')).toString('base64');
const cut = (s, t = '') => `<g filter="url(#cut)" ${t && `transform="${t}"`}>${s}</g>`;
const p = (d, f, x = '') => `<path d="${d}" fill="${f}" ${x}/>`;
const c = (x, y, r, f, ry = r) => `<ellipse cx="${x}" cy="${y}" rx="${r}" ry="${ry}" fill="${f}"/>`;
const line = (d, col, w) => `<path d="${d}" fill="none" stroke="${col}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
const word = (s, x, y, size, f, a = 'middle') => OWN ? '' : text(s, x, y, size, f, a);
const text = (s, x, y, size, f, a = 'middle') => `<text x="${x}" y="${y}" font-family="Anton" font-size="${size}" text-anchor="${a}" fill="${f}" stroke="#0b0d14" stroke-width="${size * .13}" stroke-linejoin="round" paint-order="stroke" filter="url(#lift)">${s}</text>`;
const rays = (x, y, a, b, n = 18) => `<rect width="1280" height="720" fill="${a}"/>` + Array.from({ length: n }, (_, i) => { const q = i * 2 * Math.PI / n, w = Math.PI / n; return p(`M${x} ${y}L${x + 2000 * Math.cos(q)} ${y + 2000 * Math.sin(q)}L${x + 2000 * Math.cos(q + w)} ${y + 2000 * Math.sin(q + w)}Z`, b); }).join('');
const drop = (x, y, s = 1, col = '#5fd0ff') => cut(p('M0 -34C16 -8 24 4 24 18A24 24 0 0 1 -24 18C-24 4 -16 -8 0 -34Z', col) + c(-8, 16, 5, '#dff6ff', 9), `translate(${x} ${y}) scale(${s})`);

// The owner's colour guide (docs/STORY_RULES.md): dark background, at most three strong colours, one job each.
const BLACK = '#0d0d0d', RED = '#E1251B', GREEN = '#00B140', YELLOW = '#FFD400', WHITE = '#e2e2e2';
const night = (x, y, r = 620) => rays(x, y, BLACK, '#19191b') + `<radialGradient id="spot" gradientUnits="userSpaceOnUse" cx="${x}" cy="${y}" r="${r}"><stop offset="0" stop-color="#8A8F98" stop-opacity=".62"/><stop offset="1" stop-color="#8A8F98" stop-opacity="0"/></radialGradient><rect width="1280" height="720" fill="url(#spot)"/>`;
// "You": the red hero of the film. Origin = chin; look = where the eyes go.
const YOU = { suit: '#ee1f1b', lapel: '#b81210', tie: '#ffc21a', skin: '#bd7145', ear: '#a9623a', shade: '#8f4f2c', hair: '#15151c' };
const AUDITOR = { suit: '#2b3f66', lapel: '#1a2947', tie: '#22b35a', skin: '#f0b48c', ear: '#dd9a70', shade: '#b8734a', hair: '#8b93a3' };
const boss = (x, y, s, [lx, ly], tilt = 0, k = YOU, blind = false) => `<g transform="translate(${x} ${y}) scale(${s})">`
  + cut(p('M-250 420C-250 130 -190 60 -80 34L80 34C190 60 250 130 250 420Z', k.suit) + p('M-62 26L0 150L62 26L40 0L-40 0Z', '#fff8ea') + p('M-20 58L20 58L34 210L0 250L-34 210Z', k.tie) + p('M-80 30L-6 210L-84 150Z', k.lapel) + p('M80 30L6 210L84 150Z', k.lapel))
  + `<g transform="rotate(${tilt} 0 0)">` + cut(p('M-52 -40L52 -40L46 44Q0 74 -46 44Z', k.shade))
  + cut(c(-142, -150, 28, k.ear, 36) + c(142, -150, 28, k.ear, 36) + p('M-138 -190C-138 -310 138 -310 138 -190L132 -90C120 -10 60 22 0 22C-60 22 -120 -10 -132 -90Z', k.skin))
  + cut(p('M-148 -190C-160 -330 -40 -350 20 -338C120 -340 160 -270 146 -186L118 -200C112 -240 90 -252 60 -250C0 -236 -70 -238 -108 -252C-122 -236 -126 -214 -128 -186Z', k.hair))
  + (typeof blind === 'string' ? '' : blind ? cut(p('M-146 -196L146 -196L140 -112L-140 -112Z', RED) + p('M140 -176L228 -214L214 -160L238 -120L140 -132Z', RED)) + line('M-120 -176H120', '#ff6a5c', 6) : cut(c(-56, -150, 47, '#fff', 52) + c(56, -150, 47, '#fff', 52)) + c(-56 + lx, -150 + ly, 17, '#15151c') + c(56 + lx, -150 + ly, 17, '#15151c'))
  + line('M-104 -206Q-70 -236 -24 -222', '#15151c', 15) + line('M104 -206Q70 -236 24 -222', '#15151c', 15) + line('M-8 -108Q6 -92 12 -106', k.shade, 9)
  + cut(p('M-78 -72Q0 -52 78 -72Q74 -8 0 -8Q-74 -8 -78 -72Z', '#15151c') + p('M-68 -62Q0 -44 68 -62Q62 -18 0 -18Q-62 -18 -68 -62Z', '#fff')) + [-40, -14, 14, 40].map(q => line(`M${q} -53L${q} -21`, '#c3ccd7', 4)).join('')
  + (typeof blind === 'string' ? blind : '') + '</g></g>';
// Somebody who knows: flat, cold, staring.
const staff = (x, y, s, skin, suit, hair, lx, ly = 6) => `<g transform="translate(${x} ${y}) scale(${s})">` + cut(p('M-190 620C-190 120 -150 60 -60 34L60 34C150 60 190 120 190 620Z', suit) + p('M-46 30L0 120L46 30Z', '#c9ccd2')) + cut(p('M-104 -170C-104 -270 104 -270 104 -170L98 -70C90 0 44 28 0 28C-44 28 -90 0 -98 -70Z', skin)) + cut(p(hair ? 'M-114 -150C-130 -300 130 -300 114 -150L112 -30L84 -60L88 -190Q0 -220 -88 -190L-84 -60L-112 -30Z' : 'M-112 -160C-120 -290 120 -290 112 -160L90 -196Q0 -216 -90 -196Z', '#121214'))
  + cut(c(-44, -116, 35, '#fff', 30) + c(44, -116, 35, '#fff', 30)) + c(-44 + lx, -116 + ly, 14, '#0b0d14') + c(44 + lx, -116 + ly, 14, '#0b0d14') + p('M-86 -156L-8 -136L-8 -126L-86 -132Z', '#121214') + p('M86 -156L8 -136L8 -126L86 -132Z', '#121214') + line('M-34 -34L34 -34', '#121214', 10) + '</g>';

const flame = (x, y, z) => cut(p('M0 0C-90 -20 -96 -120 -40 -180C-38 -140 -20 -130 -8 -150C6 -200 -10 -240 20 -290C40 -220 100 -170 92 -90C88 -30 50 0 0 0Z', '#ff4a14') + p('M4 -4C-46 -16 -52 -76 -16 -116C-10 -90 10 -92 16 -130C46 -96 62 -60 50 -30C42 -8 24 0 4 -4Z', '#ffc61a'), `translate(${x} ${y}) scale(${z})`);
const GREY_SUIT = { ...AUDITOR, suit: '#5d626b', lapel: '#44484f', tie: '#1c1c1f', hair: '#b9bdc4' };
// A banknote strapped over the eyes.
const cash = cut(p('M-150 -166H150V-138H-150Z', '#e2e2e2')) + `<g transform="translate(0 -142) rotate(-3) scale(.94 .92) translate(0 149)">` + cut(`<rect x="-172" y="-222" width="344" height="146" rx="8" fill="${GREEN}"/>`) + `<rect x="-158" y="-208" width="316" height="118" rx="4" fill="none" stroke="#d6f7df" stroke-width="7"/>` + c(0, -149, 52, '#d6f7df') + `<text x="0" y="-110" font-family="Anton" font-size="98" text-anchor="middle" fill="#00702a">$</text>` + [-112, 112].map(x => `<text x="${x}" y="-126" font-family="Anton" font-size="56" text-anchor="middle" fill="#d6f7df">100</text>`).join('') + '</g>';
// Eyes in the dark, all on the boss.
const stare = (x, y, s, lx, ly) => `<g transform="translate(${x} ${y}) scale(${s})">` + [-1, 1].map(d => c(d * 48, 0, 42, '#fff', 36) + c(d * 48 + lx, ly, 17, '#0b0d14') + p(`M${d * 100} -52L${d * 2} -16L${d * 2} -50Z`, BLACK)).join('') + '</g>';

// A small whole figure, feet at (x, y): running for his life, or (wave) holding something up with a grin.
const man = (x, y, s, tilt = 0, wave = false) => { const S = '#ee1f1b', D = '#15151c', K = '#bd7145', eye = q => c(q, -234, 17, '#fff', 19) + c(q + (wave ? 0 : -8), -232, 7, D);
  return `<g transform="translate(${x} ${y}) scale(${s}) rotate(${tilt})">` + cut((wave ? line('M-16 -76L-20 0L-34 0', D, 24) + line('M16 -76L20 0L34 0', D, 24) + line('M36 -158L74 -116L46 -84', S, 24) + c(42, -80, 13, K) + line('M-36 -160L-78 -200L-84 -252', S, 24) + c(-85, -266, 15, K)
    : line('M-10 -80L-54 -46L-96 -70', D, 24) + line('M10 -80L54 -50L40 0L56 2', D, 24) + line('M30 -158L82 -176L112 -222', S, 24) + c(117, -234, 15, K) + line('M-30 -158L-80 -164L-102 -118', S, 24) + c(-104, -106, 15, K))
    + p('M-46 -66L-42 -172Q0 -198 42 -172L46 -66Z', S) + p('M-20 -184L0 -130L20 -184Z', '#fff8ea') + p('M-7 -180L7 -180L10 -128L0 -114L-10 -128Z', D)) + cut(c(0, -234, 52, K, 56) + p('M-54 -238C-64 -314 64 -318 54 -238L40 -262Q0 -276 -40 -262Z', D)) + eye(-19) + eye(21)
    + p(wave ? 'M-22 -206Q2 -198 26 -206Q20 -184 2 -184Q-16 -184 -22 -206Z' : 'M-22 -206H22V-188H-22Z', '#fff') + (wave ? '' : line('M-22 -197H22M-8 -206V-188M8 -206V-188', D, 3)) + (wave ? '' : drop(-78, -290, .55, '#eaf6ff') + drop(-50, -318, .4, '#eaf6ff')) + '</g>'; };

// A crash with a green arrow taped over it; the man holds it up.
const taped = (bg, grid, tape) => `<rect width="1280" height="720" fill="${bg}"/>` + Array.from({ length: 12 }, (_, i) => line(`M0 ${i * 72}H1280`, grid, 4) + line(`M${i * 116} 0V720`, grid, 4)).join('')
  + (bg === BLACK ? `<radialGradient id="spot" gradientUnits="userSpaceOnUse" cx="1085" cy="540" r="330"><stop offset="0" stop-color="#8A8F98" stop-opacity=".85"/><stop offset="1" stop-color="#8A8F98" stop-opacity="0"/></radialGradient><rect width="1280" height="720" fill="url(#spot)"/>` : '')
  + cut(line('M-30 560L110 450L230 530L380 425L560 500L690 560L800 545L905 820', RED, 62)) + `<g transform="translate(580 545) rotate(-33)">` + cut(p('M-20 -54H575V-122L775 0L575 122V54H-20Z', GREEN)) + cut(p('M-62 -72L44 -78L52 70L-54 76Z', tape)) + cut(p('M330 -82L432 -76L424 80L322 74Z', tape)) + '</g>' + man(1085, 712, 1.22, 0, true);
const bold = (t, x, y, size, f, rot) => `<text transform="rotate(${rot} ${x} ${y})" x="${x}" y="${y}" font-family="Anton" font-size="${size}" text-anchor="middle" fill="${f}">${t}</text>`;

const glass = eyes => { const X = []; for (let r = 0; r < 4; r++) for (let k = 0; k < 7; k++) X.push(cut(line('M-48 -48L48 48M48 -48L-48 48', '#8f1710', 30), `translate(${70 + k * 190} ${75 + r * 190}) rotate(${(r * 5 + k * 7) % 13 - 6})`));
  return `<rect width="1280" height="720" fill="${BLACK}"/>` + X.join('') + `<radialGradient id="spot" gradientUnits="userSpaceOnUse" cx="930" cy="360" r="420"><stop offset=".45" stop-color="${BLACK}" stop-opacity=".85"/><stop offset="1" stop-color="${BLACK}" stop-opacity="0"/></radialGradient><rect width="1280" height="720" fill="url(#spot)"/>`
    + boss(945, 520, 1.42, [0, 0], 4, GREY_SUIT, eyes) + cut(line('M520 490L690 690', '#8A8F98', 62)) + cut(c(335, 325, 305, '#8A8F98') + c(335, 325, 266, '#ffffff')) + cut(line('M235 205L318 288L450 108', GREEN, 64) + '<rect x="170" y="40" width="340" height="320" fill="none"/>') + bold('ALL GOOD', 335, 470, 132, BLACK, 0)
    + cut(p('M590 760L640 640L760 610L900 760Z', GREY_SUIT.suit) + p('M640 652L754 618L772 650L656 690Z', '#fff8ea')) + cut(p('M588 600Q612 560 668 566Q716 580 716 626Q700 668 648 668Q596 656 588 600Z', '#f0b48c') + line('M600 604L652 582M604 630L664 606', '#dd9a70', 9)); };

// Shapes as in library/kit.js, drawn as paper: rect, oval, poly, line, text on a 400 x 400 sheet.
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const hexOk = col => /^#[0-9a-fA-F]{6}$/.test(col) ? col : '#000000';
const numOk = v => Number.isFinite(+v) ? +v : 0;
const shape = ([k, ...v]) => k === 'rect' ? `<rect x="${numOk(v[0])}" y="${numOk(v[1])}" width="${Math.max(0, numOk(v[2]))}" height="${Math.max(0, numOk(v[3]))}" rx="5" fill="${hexOk(v[4])}"/>` : k === 'oval' ? c(numOk(v[0]), numOk(v[1]), Math.max(0, numOk(v[2])), hexOk(v[4]), Math.max(0, numOk(v[3]))) : k === 'poly' ? p('M' + v[0].map(q => `${numOk(q[0])} ${numOk(q[1])}`).join('L') + 'Z', hexOk(v[1])) : k === 'line' ? line('M' + v[0].map(q => `${numOk(q[0])} ${numOk(q[1])}`).join('L'), hexOk(v[2]), Math.max(0, numOk(v[1]))) : `<text x="${numOk(v[1])}" y="${numOk(v[2])}" font-family="Anton" font-size="${Math.max(1, numOk(v[3]))}" text-anchor="middle" fill="${hexOk(v[4])}">${esc(v[0])}</text>`;
const ownWords = () => OWN ? OWN.words.map((w, i) => text(esc(w), 965, ({ eyes: 425, know: 520 }[which] || 345) + i * ({ eyes: 220, know: 180 }[which] || 263), Math.min({ eyes: 215, know: 190 }[which] || 260, 560 / (Math.max(1, String(w).length) * .47)), i ? YELLOW : WHITE)).join('') : '';

const scenes = {
  prop: () => night(350, 360) + `<g transform="translate(40 40) rotate(-3) scale(1.6)">${cut(OWN.shapes.map(shape).join(''))}</g>`,
  know: () => night(390, 340)
    + staff(690, 330, .8, '#8A8F98', '#3a3d44', 0, -17) + staff(890, 300, .84, '#747982', '#2f3238', 1, -18) + staff(1095, 335, .8, '#989da6', '#3f4249', 0, -19) + staff(120, 330, .8, '#7d828b', '#33363c', 1, 17)
    + boss(390, 520, 1.32, [22, 4], -4, { ...YOU, suit: RED, lapel: '#a3150d', tie: '#2a2a2e' }) + drop(150, 420, 1.3, '#d5e3ec') + drop(610, 150, 1.25, '#d5e3ec') + drop(625, 300, .9, '#d5e3ec')
    + word('THEY', 960, 520, 190, WHITE) + word('KNOW', 960, 700, 190, YELLOW),
  behind: () => { const W = []; for (let r = 0; r < 11; r++) for (let k = 0; k < 4; k++) W.push(`<rect x="${32 + k * 62}" y="${150 + r * 52}" width="40" height="32" fill="${(r * 3 + k * 5) % 7 < 2 ? '#8fd3ff' : '#fff3b0'}"/>`);
    return rays(420, 260, '#ffb915', '#ffd04a') + p('M690 0H1280V720H640Z', '#123a70') + p('M640 640H1280V720H634Z', '#0c2850')
      + cut(p('M700 170L1190 690L1120 690L690 240Z', '#c98a45') + p('M690 420L960 690L890 690L680 490Z', '#b87a38'))
      + boss(1005, 462, 1.1, [-24, 6], -9) + drop(1165, 130, 1.4) + drop(1190, 270, 1) + drop(822, 92, 1.1)
      + `<g transform="translate(395 0) skewY(3)">` + cut(`<rect x="296" y="-30" width="66" height="780" fill="#d99a52"/>` + Array.from({ length: 27 }, (_, i) => line(`M306 ${i * 28 - 20}L352 ${i * 28 - 6}L306 ${i * 28 + 8}`, '#a56a2c', 5)).join('')) + cut(`<rect x="0" y="-10" width="300" height="740" fill="#1667d9"/>` + W.join('') + `<rect x="18" y="22" width="264" height="104" rx="6" fill="#0b2c66"/><text x="150" y="110" font-family="Anton" font-size="92" text-anchor="middle" fill="#fff">HQ</text>`) + `</g>`
      + cut(p('M0 0H92V44H0Z', '#f3e3b5'), 'translate(690 300) rotate(-14)') + cut(p('M790 612L872 540Q990 640 1030 790L860 790Q840 690 790 612Z', '#ff2a24')) + cut(p('M784 600L862 524L890 552L808 630Z', '#fff8ea')) + cut(p('M-48 40Q-60 -40 -30 -76Q0 -96 34 -70Q58 -30 48 40Z', '#bd7145') + line('M-62 -52L-6 -46M-66 -26L-8 -22M-62 0L-10 2', '#bd7145', 25) + line('M-56 -39L-14 -35M-58 -13L-16 -10', '#8f4f2c', 5), 'translate(808 535) rotate(-40)')  
      + word("DON'T", 200, 235, 170, '#fff') + word('LOOK', 200, 425, 185, '#fff') + word('BEHIND', 196, 595, 134, '#ff3b2f'); },
  fine: () => { const W = []; for (let r = 0; r < 9; r++) for (let k = 0; k < 5; k++) W.push(`<rect x="${26 + k * 62}" y="${190 + r * 58}" width="42" height="36" fill="${(r * 3 + k * 5) % 6 < 2 ? '#ff8a1f' : '#ffe27a'}"/>`);
    return rays(960, 420, '#0d5560', '#12707c') + flame(850, 210, .72) + flame(1125, 220, .78) + flame(985, 200, .72)
      + cut(`<rect x="0" y="0" width="350" height="760" fill="#3b4a66"/>` + W.join('') + `<rect x="14" y="40" width="322" height="112" rx="6" fill="#111a2e"/><text x="175" y="130" font-family="Anton" font-size="92" text-anchor="middle" fill="#fff">ENRON</text>`, 'translate(800 150) rotate(3)')
      + flame(812, 440, .6) + flame(1165, 400, .72)
      + boss(360, 520, 1.3, [-4, 4], -3, AUDITOR) + cut(p('M0 0H190V250H0Z', '#8a4a20') + p('M14 26H176V238H14Z', '#fffdf2') + p('M62 -14H128V22H62Z', '#c3ccd7') + line('M46 142L82 182L148 82', '#12b04b', 26), 'translate(560 400) rotate(9) scale(1.12)')
      + cut(p('M-46 36Q-58 -34 -20 -48Q30 -56 48 -20Q56 20 40 40Z', AUDITOR.skin) + line('M-24 -40H34M-30 -14H40M-28 12H38', AUDITOR.shade, 5), 'translate(610 668)')
      + word('LOOKS', 985, 510, 185, '#fff') + word('FINE', 985, 696, 185, '#ffd21f'); },
  blind: () => night(400, 330)
    + boss(400, 520, 1.36, [0, 0], -4, { ...AUDITOR, suit: '#5d626b', lapel: '#44484f', tie: '#1c1c1f', hair: '#b9bdc4' }, true)
    + cut(p('M0 0H420V470H0Z', '#fffdf2') + [0, 1, 2, 3].map(i => p(`M40 ${52 + i * 44}H${[360, 300, 340, 260][i]}V${66 + i * 44}H40Z`, '#aab3c2')).join(''), 'translate(780 70) rotate(5)')
    + cut(p('M0 0H350V150H0Z', GREEN) + p('M10 10H340V140H10Z', '#fffdf2') + `<text x="175" y="122" font-family="Anton" font-size="112" text-anchor="middle" fill="${GREEN}">OK</text>`, 'translate(790 300) rotate(-9)')
    + cut(p('M-130 -22H130V26H-130Z', '#3a3d44') + p('M-34 -22C-20 -60 -58 -96 -44 -140H44C58 -96 20 -60 34 -22Z', '#8A8F98'), 'translate(730 560) rotate(-10)') + cut(p('M-52 34Q-66 -34 -24 -50Q34 -58 54 -20Q62 20 44 40Z', AUDITOR.skin) + line('M-28 -40H38M-34 -14H46M-32 12H44', AUDITOR.shade, 5), 'translate(712 455) rotate(-10)')
    + word('ALL', 745, 700, 170, WHITE) + word('GOOD', 1045, 700, 170, YELLOW),
  // Two stops only: the blindfold, then the words. They stay clear of YouTube's length badge, bottom right.
  blind2: () => night(430, 330)
    + boss(380, 590, 1.72, [0, 0], -4, { ...AUDITOR, suit: '#5d626b', lapel: '#44484f', tie: '#1c1c1f', hair: '#b9bdc4' }, true)
    + word('ALL', 975, 345, 260, WHITE) + word('GOOD', 975, 608, 260, YELLOW),
  paid: () => night(400, 330) + boss(385, 585, 1.7, [0, 0], -4, GREY_SUIT, cash) + word('LOOKS', 985, 345, 215, WHITE) + word('FINE', 985, 600, 255, YELLOW),
  burning: () => night(400, 330) + flame(210, 330, 1.15) + flame(560, 330, 1.15) + flame(385, 260, 1.05) + boss(385, 640, 1.55, [0, 0], -4, GREY_SUIT, true) + word('LOOKS', 985, 345, 215, WHITE) + word('FINE', 985, 600, 255, YELLOW),
  eyes: () => `<rect width="1280" height="720" fill="${BLACK}"/>` + `<radialGradient id="spot" gradientUnits="userSpaceOnUse" cx="390" cy="380" r="430"><stop offset="0" stop-color="#8A8F98" stop-opacity=".6"/><stop offset="1" stop-color="#8A8F98" stop-opacity="0"/></radialGradient><rect width="1280" height="720" fill="url(#spot)"/>`
    + stare(765, 90, .9, -18, 8) + stare(990, 165, 1.05, -20, 6) + stare(1180, 70, .8, -18, 10) + stare(75, 110, .72, 16, 10)
    + boss(390, 590, 1.62, [24, -8], -4, { ...YOU, suit: RED, lapel: '#a3150d', tie: '#2a2a2e' }) + drop(140, 250, 1.5, '#d5e3ec')
    + word('THEY', 975, 425, 205, WHITE) + word('KNOW', 975, 645, 220, YELLOW),
  box: () => night(400, 330, 700) + `<g transform="translate(120 40) rotate(-3)">`
    + cut(`<rect width="500" height="760" fill="#b9793b"/>`) + Array.from({ length: 24 }, (_, i) => line(`M${12 + i * 21} 6V750`, '#a0642c', 5)).join('') + [300, 410].map(x => p(`M${x} 90l48 -62l48 62h-28v84h-40v-84Z`, '#3a2210')).join('')
    + cut(p('M0 0H235L500 330V760H0Z', YELLOW)) + Array.from({ length: 40 }, (_, i) => [28 + (i % 5) * 94, 190 + Math.floor(i / 5) * 78]).filter(([x, y]) => y > 1.245 * (x + 70) - 250).map(([x, y]) => `<rect x="${x}" y="${y}" width="66" height="50" fill="#1c1c1f"/>`).join('')
    + `<rect x="24" y="40" width="196" height="112" rx="6" fill="#1c1c1f"/><text x="122" y="138" font-family="Anton" font-size="100" text-anchor="middle" fill="#fff">HQ</text>`
    + cut(p('M235 0Q190 190 215 300Q340 270 500 330Z', '#fff1a8') + p('M235 0Q215 180 240 278Q350 262 500 330Z', '#d9ab00')) + '</g>'
    + word("DON'T", 940, 335, 225, WHITE) + word('TOUCH', 940, 590, 225, RED),
  peel: () => rays(640, 440, '#0f8fd6', '#1fa2ea')
    + `<g transform="translate(640 455) rotate(-8) scale(1.02)">` + cut(`<rect x="-480" y="-215" width="960" height="430" rx="34" fill="#8d99a8"/><rect x="-462" y="-197" width="924" height="394" rx="24" fill="#4d5866"/>`)
    + cut(`<rect x="-440" y="-176" width="880" height="352" rx="14" fill="#d9361c"/>`) + Array.from({ length: 60 }, (_, i) => c(-425 + (i * 197) % 850, -165 + (i * 83) % 330, 3 + i % 4, i % 2 ? '#b52a14' : '#ee5a38')).join('') + [40, 190, 340].map(x => c(x, 0, 52, '#7c1608', 62) + c(x + 6, 8, 44, '#3f0a04', 52)).join('')
    + cut(p('M-480 -181Q-480 -215 -446 -215H-60L-150 215H-446Q-480 215 -480 181Z', '#c3ccd7') + `<rect x="-430" y="-120" width="250" height="230" rx="8" fill="#fff"/><rect x="-430" y="-120" width="250" height="62" rx="8" fill="#0e9f4f"/>` + `<text x="-305" y="-72" font-family="Anton" font-size="42" text-anchor="middle" fill="#fff">HARD DRIVE</text>` + Array.from({ length: 22 }, (_, i) => `<rect x="${-412 + i * 10}" y="-36" width="${3 + i * 7 % 5}" height="74" fill="#15151c"/>`).join('') + `<rect x="-412" y="58" width="160" height="12" fill="#9aa3b5"/><rect x="-412" y="80" width="110" height="12" fill="#9aa3b5"/>` + [[-452, -186], [-452, 186]].map(([x, y]) => c(x, y, 14, '#6f7b8a') + line(`M${x - 8} ${y}H${x + 8}`, '#333c47', 4)).join(''))
    + cut(p('M-60 -215C20 -235 60 -190 44 -140L-52 250C-70 296 -130 280 -150 215Z', '#eef3f8') + p('M-60 -215C-6 -222 14 -186 2 -140L-92 246C-110 270 -138 250 -150 215Z', '#98a5b5'))
    + `</g>` + word('$4 MILLION', 640, 178, 176, '#ffd21f'),
  // Video 4. burst: the drawer that won't stay shut. gag: paid to keep quiet. peek: something is in there.
  burst: () => { const slip = (x, y, r, k, col = '#fff8ea') => cut(`<rect x="-62" y="-84" width="124" height="168" rx="4" fill="${col}"/>` + [0, 1, 2].map(i => `<rect x="-44" y="${10 + i * 22}" width="${84 - i * 18}" height="8" fill="${col === RED ? '#8d120c' : '#b9b3a4'}"/>`).join('') + `<text x="0" y="-14" font-family="Anton" font-size="62" text-anchor="middle" fill="${col === RED ? '#fff' : RED}">-$</text>`, `translate(${x} ${y}) rotate(${r}) scale(${k})`);
    return night(400, 330) + [[690, 420, -28, 1.05], [790, 370, -14, 1.15, RED], [900, 345, 6, 1.2], [1010, 355, -8, 1.15, RED], [1115, 375, 14, 1.15], [1205, 430, 30, 1.05, RED], [850, 440, 12, 1], [970, 430, -4, 1.05], [1080, 450, 8, 1]].map(q => slip(...q)).join('')
      + cut(p('M650 470H1262L1240 730H672Z', '#a8642c') + `<rect x="694" y="506" width="524" height="230" rx="8" fill="#c98442"/>` + `<rect x="880" y="590" width="152" height="34" rx="17" fill="#efe6cd"/>`, 'rotate(-2 950 600)')
      + boss(372, 520, 1.36, [22, 12], -5, { ...YOU, suit: RED, lapel: '#a3150d', tie: '#2a2a2e' }) + drop(118, 300, 1.5, '#d5e3ec') + drop(600, 120, 1.15, '#d5e3ec')
      + cut(p('M470 640L700 520L742 588L520 740Z', RED) + p('M686 512L742 484L786 556L734 594Z', '#fff8ea') + c(790, 512, 46, '#bd7145', 40))
      + word("IT'S FINE", 950, 222, 178, YELLOW); },
  gag: () => night(420, 340) + boss(420, 530, 1.42, [-20, 2], 3, { ...YOU, suit: RED, lapel: '#a3150d', tie: '#2a2a2e' })
    + `<g transform="translate(420 530) scale(1.42) rotate(3) translate(4 -38) rotate(-5)">` + cut(`<rect x="-150" y="-54" width="300" height="122" rx="6" fill="${GREEN}"/>`) + `<rect x="-138" y="-43" width="276" height="100" rx="4" fill="none" stroke="#d6f7df" stroke-width="6"/>` + c(0, 7, 42, '#d6f7df') + `<text x="0" y="38" font-family="Anton" font-size="78" text-anchor="middle" fill="#00702a">$</text>` + [-104, 104].map(x => `<text x="${x}" y="24" font-family="Anton" font-size="46" text-anchor="middle" fill="#d6f7df">100</text>`).join('')
    + cut(p('M-196 -58L-112 -76L-104 -28L-190 -10Z', '#e9dfb8')) + cut(p('M108 -30L192 -44L198 4L114 18Z', '#e9dfb8')) + `</g>` + drop(150, 330, 1.45, '#d5e3ec') + drop(690, 210, 1.2, '#d5e3ec')
    + word('SAY', 1010, 330, 200, WHITE) + word('NOTHING', 1010, 530, 156, YELLOW),
  peek: () => night(640, 330, 700) + cut(`<rect x="60" y="250" width="1160" height="520" rx="14" fill="#5a3014"/>`) + `<rect x="92" y="282" width="1096" height="440" fill="#050507"/>` + stare(640, 372, 1.75, 8, 10).replace(BLACK, '#050507')
    + cut(`<rect x="40" y="440" width="1200" height="330" rx="12" fill="#c98442"/><rect x="76" y="474" width="1128" height="300" rx="6" fill="#b87436"/>`) + cut(`<rect x="500" y="590" width="280" height="54" rx="27" fill="${YELLOW}"/>`)
    + word("DON'T LOOK", 640, 205, 190, WHITE),
  // Video 4, second round (the owner: "creativity and diversity", too close to video 2): no big face, no black, no words on the right.
  // snow: the small slip that grew. sorry: the note a trader left. arrow: the lie taped over the truth.
  snow: () => { const hill = 'M-20 300L1300 660V760H-20Z', R = [];
    for (let i = 0; i < 17; i++) { const q = i * 2.4, r = 178 * Math.sqrt((16 - i) / 16); R.push(`<g transform="translate(${r * Math.cos(q)} ${r * Math.sin(q)}) rotate(${i * 47 % 70 - 35}) scale(1.7)"><rect x="-44" y="-30" width="88" height="60" rx="4" fill="${i % 3 ? '#fffdf6' : RED}"/><text x="0" y="21" font-family="Anton" font-size="50" text-anchor="middle" fill="${i % 3 ? RED : '#fff'}">-$</text></g>`); }
    return `<rect width="1280" height="720" fill="#1E8BFF"/>` + p('M0 0H1280V300L700 0Z', '#3a9cff') + cut(p('M700 470L960 210L1130 380L1230 300L1400 520V720H700Z', '#1672dc')) + cut(p(hill, '#f4faff')) + line('M-20 338L300 424', '#c3dcf5', 30)
      + cut(c(480, 262, 250, '#ffffff') + c(480, 262, 234, '#dcecfb')) + `<g transform="translate(480 262)">` + R.map(q => cut(q)).join('') + `</g>`
      + man(985, 565, 1.3, 15); },
  sorry: () => `<rect width="1280" height="720" fill="#20262f"/>` + cut(`<rect x="-60" y="-60" width="1400" height="850" rx="30" fill="#0f2a3a"/>`) + Array.from({ length: 9 }, (_, i) => line(`M${i * 160} 0V720`, '#1a3e52', 3) + line(`M0 ${i * 90}H1280`, '#1a3e52', 3)).join('')
    + cut(line('M-20 130L110 90L200 170L300 120L400 250L520 210L700 420L820 380L1010 610L1100 590L1240 760', RED, 34)) + cut(p('M330 66L948 30L985 560Q940 640 880 668L372 676Z', '#ffd83a') + p('M985 560Q930 566 858 590Q880 630 880 668Q950 636 985 560Z', '#e0a900'), 'rotate(-3 640 360)')
    + `<g transform="rotate(-7 640 340)" font-family="Hand" font-weight="700" fill="#14244d" text-anchor="middle"><text x="640" y="320" font-size="230">I'm</text><text x="640" y="530" font-size="230">sorry</text></g>`,
  arrow: () => `<rect width="1280" height="720" fill="#f3ead6"/>` + Array.from({ length: 12 }, (_, i) => line(`M0 ${i * 72}H1280`, '#dccfb2', 4) + line(`M${i * 116} 0V720`, '#dccfb2', 4)).join('')
    + cut(line('M-30 330L130 250L250 310L400 190L560 270L700 420L820 400L960 800', RED, 62))
    + cut(p('M560 330L1010 128L980 62L1235 60L1130 292L1096 226L640 424Z', GREEN), 'rotate(-3 880 240)') + cut(p('M540 300L640 256L690 372L590 414Z', '#efe0a0', 'opacity=".92"')) + cut(p('M960 60L1040 20L1110 160L1030 196Z', '#efe0a0', 'opacity=".92"'))
    + man(1075, 690, 1.42, 0, true),
  // The owner's mix (29 Dec): the taped arrow, the sticky note and bold text, in the colour table's own colours.
  fixed: () => taped(BLACK, '#26272b', WHITE) + cut(p('M44 34L600 12L622 300Q596 338 560 352L62 366Z', YELLOW) + p('M622 300Q584 304 548 318Q562 336 560 352Q600 336 622 300Z', '#c9a600'), 'rotate(-2 330 190)') + bold('FIXED IT', 318, 256, 166, BLACK, -4),
  fixed2: () => taped(WHITE, '#cfcfd1', '#8A8F98') + bold('FIXED IT', 350, 262, 214, BLACK, -3),
  // Second look for videos 1 and 2 (29 Dec), so no two videos share a layout. lens (video 1): he only sees one good spot. busy (video 2): staff cut out of paper.
  lens: () => { const X = []; for (let r = 0; r < 4; r++) for (let k = 0; k < 7; k++) X.push(cut(line('M-52 -52L52 52M52 -52L-52 52', RED, 34), `translate(${70 + k * 190} ${75 + r * 190}) rotate(${(r * 5 + k * 7) % 13 - 6})`));
    return `<rect width="1280" height="720" fill="${BLACK}"/>` + X.join('') + cut(line('M850 545L1130 790', '#8A8F98', 74)) + cut(p('M960 760L1090 590L1180 560L1330 660V800H960Z', '#3a3d44') + p('M985 640Q1010 560 1090 548L1150 610Q1120 700 1040 735Z', '#f0b48c') + line('M1000 590L1078 668M1035 560L1108 634', '#dd9a70', 9))
      + cut(c(610, 335, 322, '#8A8F98') + c(610, 335, 280, '#ffffff')) + cut(line('M505 205L590 290L725 105', GREEN, 66) + '<rect x="440" y="40" width="340" height="320" fill="none"/>') + bold('ALL GOOD', 610, 480, 138, BLACK, 0) + line('M385 250Q420 150 510 105', '#d5e3ec', 16); },
  busy: () => { const doll = x => `<g transform="translate(${x} 0)">` + p('M-124 500L-62 452L-62 440Q-84 420 -84 370Q-84 286 0 286Q84 286 84 370Q84 420 62 440L62 452L124 500V566L70 540V760H-70V540L-124 566Z', WHITE) + '</g>',
      ink = (x, i) => `<g transform="translate(${x} 0)">` + p('M-80 356Q-70 292 0 290Q70 292 80 356Q40 322 0 326Q-40 322 -80 356Z', BLACK) + c(-28, 376, 15, BLACK, 17) + c(28, 376, 15, BLACK, 17) + p('M-42 408Q0 422 42 408Q36 446 0 446Q-36 446 -42 408Z', BLACK) + p('M-34 414Q0 425 34 414L32 424Q0 434 -32 424Z', '#fff') + p('M-13 462H13L20 560L0 590L-20 560Z', RED) + `<g transform="rotate(${i % 2 ? 12 : 6} 86 380)">` + cut(`<rect x="66" y="318" width="40" height="112" rx="16" fill="${GREEN}"/>`) + '</g></g>', D = [118, 354, 590, 826];
    return `<rect width="1280" height="720" fill="${BLACK}"/>` + `<radialGradient id="spot" gradientUnits="userSpaceOnUse" cx="560" cy="560" r="720"><stop offset="0" stop-color="#8A8F98" stop-opacity=".6"/><stop offset="1" stop-color="#8A8F98" stop-opacity="0"/></radialGradient><rect width="1280" height="720" fill="url(#spot)"/>`
      + cut(D.map(doll).join('') + p('M938 566V500L1000 452L1040 300L1300 270V760H960V556Z', WHITE)) + D.map(ink).join('') + [0, 236, 472, 708, 944].map(x => `<path d="M${x} 500V566" stroke="#8A8F98" stroke-width="5" stroke-dasharray="10 8"/>`).join('') + line('M960 560V720', '#8A8F98', 5)
      + `<g transform="translate(1068 420) rotate(-14)">` + cut(p('M0 0L-36 -30L-150 170L-128 182Z', '#cfd3d9')) + cut(p('M0 0L30 -34L-10 212L-34 206Z', '#f4f5f7')) + cut(line('M6 -14L74 -96', RED, 34) + `<ellipse cx="112" cy="-150" rx="52" ry="68" transform="rotate(35 112 -150)" fill="none" stroke="${RED}" stroke-width="32"/>` + line('M-8 -14L-34 -108', RED, 34) + `<ellipse cx="-44" cy="-176" rx="50" ry="68" transform="rotate(-12 -44 -176)" fill="none" stroke="${RED}" stroke-width="32"/>`) + c(0, -6, 13, BLACK) + '</g>'
      + bold('LOOK BUSY', 472, 228, 220, YELLOW, 0); },
  // The owner's mix for video 1: the first idea's covered-eyed auditor holding the glass. both = blindfold, both2 = banknote.
  both: () => glass(true), both2: () => glass(cash),
};
(async () => {
  if (!Object.prototype.hasOwnProperty.call(scenes, which)) throw new Error('unknown thumbnail scene: ' + which);
  if (which === 'prop' && (!OWN || !Array.isArray(OWN.shapes))) throw new Error('prop thumbnail requires shapes array');
  const b = await chromium.launch();
  try {
    const g = await b.newPage({ viewport: { width: 1280, height: 720 } });
    await g.setContent(`<style>@font-face{font-family:Anton;src:url(data:font/ttf;base64,${font})}@font-face{font-family:Hand;src:url(data:font/woff2;base64,${hand})}body{margin:0}</style><svg width="1280" height="720"><defs><filter id="cut" x="-20%" y="-20%" width="140%" height="140%"><feTurbulence type="fractalNoise" baseFrequency=".05" numOctaves="4" result="n"/><feColorMatrix in="n" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  .5 0 0 0 -.17" result="g"/><feComposite in="g" in2="SourceAlpha" operator="in" result="g2"/><feMerge result="m"><feMergeNode in="SourceGraphic"/><feMergeNode in="g2"/></feMerge><feDropShadow in="m" dx="5" dy="8" stdDeviation="6" flood-opacity=".5"/></filter><filter id="lift" x="-10%" y="-20%" width="120%" height="140%"><feDropShadow dx="6" dy="9" stdDeviation="7" flood-opacity=".6"/></filter></defs>${scenes[which]()}${ownWords()}</svg>`);
    await g.evaluate(() => Promise.all(['Anton', 'Hand'].map(q => document.fonts.load('80px ' + q))).then(() => document.fonts.ready));
    await g.screenshot({ path: out, type: 'jpeg', quality: 94 });
  } finally {
    await b.close();
  }
})().catch(e => { console.error(e); process.exit(1); });
