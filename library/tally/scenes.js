// Tally's model sheet: node engine/render.js library/tally --stills 0.5
const DURATION = 1;
const SHEET = [['calm'], ['curious', { look: [.8, -.2], armL: [-.3, -.2] }], ['sly', { armR: [.9, 1.2] }], ['excited', { talk: .9, armL: [-1.9, -.7], armR: [1.1, 1.2] }], ['shock', { armL: [-.9, -1.4], lean: -.08 }], ['fear', { talk: .3, armL: [-.4, 1.9], armR: [.8, .9], lean: -.05 }], ['sad', { head: .13, look: [0, .8], armR: [.2, .1], lantern: .45 }], ['grim', { walk: .12, lean: .06 }]];
function drawFrame(S, t) {
  S.begin(t, PAL.petrol); S.ambient = '#a9bcc4';
  SHEET.forEach(([mood, o], i) => { const px = 250 + (i % 4) * 470, py = 520 + (i >> 2) * 520; tally(S, px, py, { s: .62, mood, wind: .35, blink: false, ...o }); S.layer(1, x => type(x, mood, px + 125, py - 14, 28, TYPED, PAL.paper, 'left')); });
  S.lights.forEach(l => { l.k *= .55; }); S.finish({ vignette: .3 });
}
