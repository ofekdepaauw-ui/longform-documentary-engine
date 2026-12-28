// Cut-paper thumbnails: NODE_PATH=$(npm root -g) node paper.js <know|eyes|box|behind|peel (video 2)|fine|paid|burning|blind|blind2 (video 1)|burst|gag|peek (video 4)> out.jpg
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
const [which, out] = process.argv.slice(2);
const font = fs.readFileSync(path.join(__dirname, 'fonts/anton.ttf')).toString('base64');
const cut = (s, t = '') => `<g filter="url(#cut)" ${t && `transform="${t}"`}>${s}</g>`;
const p = (d, f, x = '') => `<path d="${d}" fill="${f}" ${x}/>`;
const c = (x, y, r, f, ry = r) => `<ellipse cx="${x}" cy="${y}" rx="${r}" ry="${ry}" fill="${f}"/>`;
const line = (d, col, w) => `<path d="${d}" fill="none" stroke="${col}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
const word = (s, x, y, size, f, a = 'middle') => `<text x="${x}" y="${y}" font-family="Anton" font-size="${size}" text-anchor="${a}" fill="${f}" stroke="#0b0d14" stroke-width="${size * .13}" stroke-linejoin="round" paint-order="stroke" filter="url(#lift)">${s}</text>`;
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

const scenes = {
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
};
(async () => {
  const b = await chromium.launch(), g = await b.newPage({ viewport: { width: 1280, height: 720 } });
  await g.setContent(`<style>@font-face{font-family:Anton;src:url(data:font/ttf;base64,${font})}body{margin:0}</style><svg width="1280" height="720"><defs><filter id="cut" x="-20%" y="-20%" width="140%" height="140%"><feTurbulence type="fractalNoise" baseFrequency=".05" numOctaves="4" result="n"/><feColorMatrix in="n" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  .5 0 0 0 -.17" result="g"/><feComposite in="g" in2="SourceAlpha" operator="in" result="g2"/><feMerge result="m"><feMergeNode in="SourceGraphic"/><feMergeNode in="g2"/></feMerge><feDropShadow in="m" dx="5" dy="8" stdDeviation="6" flood-opacity=".5"/></filter><filter id="lift" x="-10%" y="-20%" width="120%" height="140%"><feDropShadow dx="6" dy="9" stdDeviation="7" flood-opacity=".6"/></filter></defs>${scenes[which]()}</svg>`);
  await g.evaluate(() => document.fonts.load('80px Anton').then(() => document.fonts.ready));
  await g.screenshot({ path: out, type: 'jpeg', quality: 94 }); await b.close();
})();
