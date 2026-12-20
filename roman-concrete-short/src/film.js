// film.js - "The Ancient Concrete That Refused to Die"
// Original 8-bit film renderer. Internal frame 270x480, upscaled x4 (nearest) to 1080x1920.
// Every frame is a pure function of (t, timeline): no wall-clock time, no unseeded randomness.
// Runs in a browser canvas (render) and in Node (event/caption export, no canvas needed).
(function (G) {
  'use strict';
  const X = G.PX;
  const { clamp, lerp, ease, easeOut, easeIn } = X;
  const W = 270, H = 480, CX = 135, CY = 240;

  // ------------------------------------------------------------------ palette (Roman, limited)
  const HEX = {
    cream: '#f3e6c4', sand1: '#e6cf9f', sand2: '#d4b27a', sand3: '#b98f5a', sand4: '#94703f',
    terra: '#c0643c', terraD: '#93462a', terraL: '#dc8458',
    brown: '#4a2e1f', brownD: '#2e1c12', brownX: '#1f130c',
    olive: '#7d8046', oliveD: '#5e6134', oliveL: '#a3a463',
    gold: '#e8b84a', goldL: '#f6d77c',
    m0: '#ddd0b5', m1: '#c8b99c', m2: '#ae9e81', m3: '#8f7f66', m4: '#6f6150',
    lime: '#fbf8ee', limeS: '#e6dfc8', limeD: '#cfc6a8',
    ash0: '#8e8794', ash1: '#6f6878', ash2: '#56505f',
    w0: '#62b4e2', w1: '#3a86c0', wL: '#b0e0f6',
    h0: '#ffb347', h1: '#ff7a2f', h2: '#ffe08a',
    calc: '#fff4d2', calcL: '#ffffff',
    crack: '#241710',
    g0: '#d1ad74', g1: '#b8915b', g2: '#94713f', g3: '#735532',
    wd0: '#a87642', wd1: '#83572f', wd2: '#5e3d1f',
    skin: '#d9a06c', skinD: '#b07a4b', hair: '#3a2618', tunic: '#efe2c0', tunicT: '#c0643c', belt: '#6b4426',
    red: '#d6453a', white: '#ffffff', ink: '#1d130c',
    grass: '#7d8046', grassL: '#a3a463',
    mod0: '#8c95ad', mod1: '#6d7690', mod2: '#4a5170', modWin: '#ffd86b', modN: '#2c3050',
    star: '#fff6d8', moon: '#f4efe0',
  };
  const PK = {};
  for (const k in HEX) { const [r, g, b] = X.hexToRgb(HEX[k]); PK[k] = (255 << 24) | (b << 16) | (g << 8) | r; }
  function pkRGB(r, g, b) { return (255 << 24) | ((b | 0) << 16) | ((g | 0) << 8) | (r | 0); }
  function mixHex(a, b, t) {
    const A = X.hexToRgb(a), B = X.hexToRgb(b);
    return [lerp(A[0], B[0], t), lerp(A[1], B[1], t), lerp(A[2], B[2], t)];
  }

  // ------------------------------------------------------------------ noise
  function h2(x, y, s) {
    let h = (Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263) + Math.imul(s | 0, 1442695041)) | 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    h ^= h >>> 16;
    return (h >>> 0) / 4294967296;
  }
  function vnoise(x, y, s) {
    const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
    const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
    const a = h2(xi, yi, s), b = h2(xi + 1, yi, s), c = h2(xi, yi + 1, s), d = h2(xi + 1, yi + 1, s);
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  }
  function fbm(x, y, s) {
    return (0.5 * vnoise(x, y, s) + 0.25 * vnoise(x * 2.03, y * 2.03, s + 11) + 0.125 * vnoise(x * 4.07, y * 4.07, s + 23)) / 0.875;
  }
  const bay = X.bayer;

  // ------------------------------------------------------------------ material: Roman concrete
  // Returns packed colour for world point (wx,wy); sx,sy = screen pixel (for dither).
  // o: {cs, fill, clastP, seed, age, wet}
  function concrete(wx, wy, sx, sy, o) {
    const cs = o.cs, gx = Math.floor(wx / cs), gy = Math.floor(wy / cs);
    const dist = (vnoise(wx * 0.35 * 9 / cs, wy * 0.35 * 9 / cs, o.seed + 4) - 0.5) * cs * 0.22;
    let best = 1e9, bt = 0, bdx = 0, bdy = 0, br = 1;
    for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) {
      const cx = gx + i, cy = gy + j;
      const k = h2(cx, cy, o.seed);
      if (k > o.fill) continue;
      const pxx = (cx + 0.2 + 0.6 * h2(cx, cy, o.seed + 1)) * cs;
      const pyy = (cy + 0.2 + 0.6 * h2(cx, cy, o.seed + 2)) * cs;
      const r = cs * (0.2 + 0.24 * h2(cx, cy, o.seed + 3));
      const dx = wx - pxx, dy = wy - pyy;
      const rel = Math.sqrt(dx * dx + dy * dy) + dist - r;
      if (rel < best) { best = rel; bt = k / o.fill; bdx = dx; bdy = dy; br = r; }
    }
    const b = bay(sx, sy);
    if (best < 0) {
      const rim = best > -1.15;
      const hi = (bdx + bdy) < -br * 0.55;
      if (bt < o.clastP) { // lime clast
        if (rim) return PK.limeD;
        if (hi) return PK.lime;
        return (h2(Math.floor(wx), Math.floor(wy), 77) < 0.08) ? PK.limeD : PK.limeS;
      }
      if (bt < 0.5) return rim ? PK.oliveD : hi ? PK.oliveL : PK.olive;           // volcanic tuff
      if (bt < 0.76) return rim ? PK.terraD : hi ? PK.terraL : PK.terra;           // brick / tile fragment
      return rim ? PK.brownD : hi ? PK.sand4 : PK.brown;                          // dark stone
    }
    // mortar matrix
    let n = fbm(wx * 0.09, wy * 0.09, o.seed + 7) + (b - 0.5) * 0.14;
    if (o.wet) n -= 0.25 * o.wet;
    // weathering stains (vertical streaks)
    if (o.age > 0) {
      const st = fbm(wx * 0.05, wy * 0.008, o.seed + 31);
      n -= Math.max(0, st - 0.55) * 1.6 * o.age;
    }
    let col = n < 0.30 ? PK.m3 : n < 0.47 ? PK.m2 : n < 0.62 ? PK.m1 : PK.m0;
    if (n < 0.12) col = PK.m4;
    if (h2(Math.floor(wx * 0.8), Math.floor(wy * 0.8), o.seed + 9) < 0.018) col = PK.m4; // pores
    if (best < 0.9) col = (col === PK.m0) ? PK.m1 : col; // soft contact shadow around aggregates
    return col;
  }
  // surface cracks for aged wall faces
  function surfaceCrack(wx, wy, age, seed) {
    if (age <= 0) return 0;
    const mask = vnoise(wx * 0.011, wy * 0.011, seed + 51);
    if (mask < 0.42) return 0;
    const warp = 3 * vnoise(wx * 0.06, wy * 0.06, seed + 53);
    const r = Math.abs(vnoise(wx * 0.028 + warp, wy * 0.028, seed + 55) - 0.5);
    const w = 0.03 * age * clamp((mask - 0.42) * 6, 0, 1);
    if (r < w * 0.45) return 2;
    if (r < w) return 1;
    return 0;
  }

  // ------------------------------------------------------------------ timeline helpers
  let TL = null;
  function setTimeline(tl) { TL = tl; buildScenes(); }
  function L(i) { return TL.lines[i]; }
  // start time of the first word in line i that starts with `w` (case-insensitive)
  function wt(i, w, which) {
    const ln = L(i); w = w.toLowerCase();
    let n = 0;
    for (const x of ln.words) {
      if (x.w.toLowerCase().replace(/[^a-z']/g, '').startsWith(w)) { if (!which || n === which) return x.s; n++; }
    }
    return ln.start;
  }
  function wend(i, w) {
    const ln = L(i); w = w.toLowerCase();
    for (const x of ln.words) if (x.w.toLowerCase().replace(/[^a-z']/g, '').startsWith(w)) return x.e;
    return ln.end;
  }
  const prog = (t, a, b) => clamp((t - a) / Math.max(1e-6, b - a), 0, 1);

  let SC = [];
  const XF = 0.4; // dissolve length (s)
  function buildScenes() {
    const s = [0, L(1).start - 0.15, L(3).start - 0.15, L(6).start - 0.15, L(11).start - 0.2, TL.duration];
    SC = [];
    for (let k = 0; k < 5; k++) SC.push({ id: k + 1, a: s[k], b: s[k + 1] });
  }

  // ------------------------------------------------------------------ frame buffers
  let cv, ctx, img, buf, cvB, ctxB, imgB, bufB, WLc, WL;
  const WLW = 640, WLH = 960, WLOX = 320, WLOY = 480; // world sprite layer (origin offset)
  function init(canvas, mk) {
    cv = canvas; ctx = cv.getContext('2d');
    img = ctx.createImageData(W, H); buf = new Uint32Array(img.data.buffer);
    cvB = mk(W, H); ctxB = cvB.getContext('2d'); imgB = ctxB.createImageData(W, H); bufB = new Uint32Array(imgB.data.buffer);
    WLc = mk(WLW, WLH); WL = WLc.getContext('2d');
    for (const c of [ctx, ctxB, WL]) c.imageSmoothingEnabled = false;
  }

  // composite world sprite layer through camera (nearest)
  function blitWorld(c, cam) {
    const vw = W / cam.z, vh = H / cam.z;
    const x0 = cam.x - vw / 2 + WLOX, y0 = cam.y - vh / 2 + WLOY;
    c.imageSmoothingEnabled = false;
    c.drawImage(WLc, x0, y0, vw, vh, 0, 0, W, H);
  }
  function worldBegin() { WL.setTransform(1, 0, 0, 1, 0, 0); WL.clearRect(0, 0, WLW, WLH); WL.setTransform(1, 0, 0, 1, WLOX, WLOY); }
  const toScreen = (cam, wx, wy) => [Math.round((wx - cam.x) * cam.z + CX), Math.round((wy - cam.y) * cam.z + CY)];

  // ------------------------------------------------------------------ sprites
  const R = X.rect;
  function worker(c, x, y, f, pose, ft, look) {
    // x,y = feet centre; f = facing (1 right, -1 left); ft = stepped frame counter
    x = Math.round(x); y = Math.round(y);
    const tunic = look.tunic, step = (pose === 'walk' || pose === 'carry') ? (ft % 2) : 0;
    // legs
    R(c, x - 3 + (step ? 1 : 0), y - 8, 2, 8, HEX.skinD);
    R(c, x + 1 - (step ? 1 : 0), y - 8, 2, 8, HEX.skin);
    R(c, x - 4 + (step ? 1 : 0), y - 1, 3, 1, HEX.brown);
    R(c, x + 1 - (step ? 1 : 0), y - 1, 3, 1, HEX.brown);
    // tunic
    R(c, x - 5, y - 20, 10, 12, tunic);
    R(c, x - 5, y - 10, 10, 2, look.hem || HEX.sand2);
    R(c, x - 5, y - 15, 10, 1, HEX.belt);
    // head
    R(c, x - 4, y - 28, 8, 8, HEX.skin);
    R(c, x - 4, y - 29, 8, 3, HEX.hair);
    R(c, x - 4 * f - (f > 0 ? 0 : -0), y - 27, 2, 5, HEX.hair);
    R(c, x + 2 * f - (f < 0 ? 1 : 0), y - 25, 1, 1, HEX.ink);
    // arms + tools
    const sx = x + 2 * f, sy = y - 18;
    if (pose === 'hoe') {
      const a = (ft % 4 < 2) ? 0 : 1;
      const hx = x + f * (6 + a * 3), hy = y - 12 + a;
      X.line(c, sx, sy, hx, hy, 2, HEX.skin);
      X.line(c, hx - f * 4, hy - 6, hx + f * 8, y + 1, 1, HEX.wd1);
      R(c, x + f * (13 + a * 3) - 2, y - 1, 5, 2, HEX.m4);
    } else if (pose === 'carry') {
      X.line(c, sx, sy, x + f * 1, y - 30, 2, HEX.skin);
      R(c, x - 6, y - 35, 12, 5, HEX.wd0); R(c, x - 6, y - 35, 12, 1, HEX.wd1);
      R(c, x - 4, y - 37, 8, 2, look.load || HEX.m2);
    } else if (pose === 'pour') {
      X.line(c, sx, sy, x + f * 8, y - 22, 2, HEX.skin);
    } else if (pose === 'point') {
      X.line(c, sx, sy, x + f * 9, y - 24, 2, HEX.skin);
    } else {
      X.line(c, sx, sy, x + f * 3, y - 10 + step, 2, HEX.skin);
    }
  }
  function mound(c, x, y, w, h, cols, seed) {
    // pixel mound with dithered speckle
    for (let dy = 0; dy < h; dy++) {
      const yy = y - dy;
      const hw = Math.round(w / 2 * Math.sqrt(1 - (dy / h) * (dy / h)));
      for (let dx = -hw; dx <= hw; dx++) {
        const k = h2(x + dx, yy, seed);
        let col = cols[1];
        if (dx < -hw * 0.3 && dy > h * 0.3) col = cols[0];
        if (dx > hw * 0.35 || dy < 2) col = cols[2];
        if (k < 0.12) col = cols[2]; else if (k > 0.9) col = cols[0];
        c.fillStyle = col; c.fillRect(x + dx, yy, 1, 1);
      }
    }
  }
  function amphora(c, x, y) {
    R(c, x - 4, y - 18, 8, 13, HEX.terra); R(c, x - 3, y - 20, 6, 2, HEX.terra);
    R(c, x - 2, y - 23, 4, 3, HEX.terraD); R(c, x - 3, y - 24, 6, 1, HEX.terra);
    R(c, x - 2, y - 5, 4, 3, HEX.terraD); R(c, x - 1, y - 2, 2, 2, HEX.terraD);
    R(c, x + 2, y - 17, 1, 10, HEX.terraD); R(c, x - 3, y - 17, 1, 8, HEX.terraL);
    R(c, x - 6, y - 21, 2, 6, HEX.terraD); R(c, x + 4, y - 21, 2, 6, HEX.terraD);
  }
  function bucket(c, x, y, tilt) {
    c.save(); c.translate(Math.round(x), Math.round(y));
    if (tilt) c.rotate(tilt);
    R(c, -6, -9, 12, 9, HEX.wd0); R(c, -6, -9, 12, 1, HEX.wd2); R(c, -6, -5, 12, 1, HEX.wd2);
    R(c, -5, -8, 10, 2, HEX.w0); R(c, -7, -1, 14, 1, HEX.wd2);
    c.restore();
  }
  function stonePile(c, x, y) {
    const st = [[-9, 0, 7, 5, 'olive'], [-1, 0, 8, 6, 'brown'], [7, 0, 6, 4, 'terra'], [-5, -5, 7, 5, 'terra'], [2, -6, 6, 5, 'olive'], [-1, -10, 5, 4, 'brown']];
    for (const [dx, dy, w, h, k] of st) {
      const base = HEX[k], dark = HEX[k + 'D'] || HEX.brownD, light = HEX[k + 'L'] || HEX.sand4;
      R(c, x + dx, y + dy - h, w, h, base); R(c, x + dx, y + dy - 1, w, 1, dark); R(c, x + dx + w - 1, y + dy - h, 1, h, dark);
      R(c, x + dx, y + dy - h, w - 1, 1, light);
    }
  }
  function sacks(c, x, y) {
    for (const [dx, dy] of [[-7, 0], [3, 0], [-2, -7]]) {
      R(c, x + dx - 4, y + dy - 7, 9, 7, HEX.sand1); R(c, x + dx - 4, y + dy - 1, 9, 1, HEX.sand3);
      R(c, x + dx - 1, y + dy - 9, 3, 2, HEX.sand2); R(c, x + dx + 4, y + dy - 7, 1, 7, HEX.sand3);
    }
  }
  function trough(c, x, y, fillCol) {
    R(c, x - 26, y - 11, 52, 11, HEX.wd1); R(c, x - 26, y - 11, 52, 2, HEX.wd0);
    R(c, x - 26, y - 6, 52, 1, HEX.wd2); R(c, x - 27, y - 12, 2, 12, HEX.wd2); R(c, x + 25, y - 12, 2, 12, HEX.wd2);
    R(c, x - 24, y - 12, 48, 2, fillCol || HEX.m2);
  }
  function scaffold(c, x0, x1, ytop, yb) {
    for (let x = x0; x <= x1; x += 16) R(c, x, ytop, 2, yb - ytop, HEX.wd1);
    for (let y = ytop + 14; y < yb; y += 38) { R(c, x0, y, x1 - x0 + 2, 3, HEX.wd0); R(c, x0, y + 3, x1 - x0 + 2, 1, HEX.wd2); }
    for (let y = ytop + 14; y + 38 < yb; y += 38) X.line(c, x0 + 1, y + 4, x1 + 1, y + 37, 1, HEX.wd2);
  }

  // label tag: box with text (+ optional leader line), screen space
  function tag(c, str, x, y, s, pop, anchor) {
    if (pop <= 0) return;
    const tw = X.textWidth(str, s), pad = 2 * s;
    const bw = tw + pad * 2 + 2, bh = 7 * s + pad * 2 + 2;
    let bx = Math.round(x - bw / 2), by = Math.round(y - bh / 2);
    bx = clamp(bx, 4, W - 4 - bw);
    if (pop < 1) { // 8-bit pop: grow in 3 steps
      const k = pop < 0.34 ? 0.35 : pop < 0.67 ? 0.7 : 1;
      const w2 = Math.max(4, Math.round(bw * k)), h2_ = Math.max(4, Math.round(bh * k));
      R(c, bx + (bw - w2) / 2, by + (bh - h2_) / 2, w2, h2_, HEX.gold);
      return;
    }
    if (anchor) X.line(c, clamp(anchor[0], bx + 2, bx + bw - 2), by + bh, anchor[0], anchor[1], 1, HEX.gold);
    R(c, bx, by, bw, bh, HEX.brownD);
    R(c, bx, by, bw, 1, HEX.gold); R(c, bx, by + bh - 1, bw, 1, HEX.gold);
    R(c, bx, by, 1, bh, HEX.gold); R(c, bx + bw - 1, by, 1, bh, HEX.gold);
    X.text(c, str, bx + pad + 1, by + pad + 1, s, HEX.cream);
    if (anchor) R(c, anchor[0] - 1, anchor[1] - 1, 3, 3, HEX.gold);
  }
  const popOf = (t, t0) => t < t0 ? 0 : clamp((t - t0) / 0.2, 0, 1);

  // ------------------------------------------------------------------ backgrounds
  function skyCol(wy, sx, sy, k) {
    // k: 0 ancient day, 1 sunset, 2 night, 3 modern day
    const day = ['#9fd3ec', '#b9e0ef', '#d6ebee', '#f0eedd'];
    const sun = ['#5d7fb5', '#c27a8a', '#ec9e6c', '#f6cf86'];
    const ngt = ['#141433', '#1d1c45', '#2a2a5a', '#3d3a6e'];
    const mod = ['#8fc8ea', '#a9d6ef', '#c9e5f1', '#e6f0ea'];
    const sets = [day, sun, ngt, mod];
    const kf = Math.floor(k), kt = k - kf;
    const A = sets[clamp(kf, 0, 3)], B = sets[clamp(kf + 1, 0, 3)];
    const band = clamp((wy + 260) / 330, 0, 0.999) * 4;
    const bi = Math.floor(band), bt = band - bi;
    const ca = mixHex(A[bi], B[bi], kt);
    const cb = mixHex(A[Math.min(3, bi + 1)], B[Math.min(3, bi + 1)], kt);
    const use = bt > bay(sx, sy) ? cb : ca;
    return pkRGB(use[0], use[1], use[2]);
  }

  // structure geometry (world units; ground at y=90)
  const GROUND = 90;
  function inStructure(wx, wy, ruin, building) {
    if (wx < -100 || wx > 100 || wy > GROUND || wy < -112) return false;
    // arch opening
    const ax = Math.abs(wx);
    if (ax < 30 && wy > 40) return false;
    if (ax < 30 && wy > 10 && (wx * wx + (wy - 40) * (wy - 40)) < 900) return false;
    // windows
    if (wy > -85 && wy < -55 && wx > 58 && wx < 78) {
      if (wy > -77 || Math.abs(wx - 68) < Math.sqrt(Math.max(0, 100 - (wy + 77) * (wy + 77)))) return false;
    }
    // unfinished / ruined top edge
    if (building > 0) {
      const col = Math.floor((wx + 100) / 7);
      const top = -112 + building * (8 + 30 * h2(col, 1, 5) + (wx > 20 ? 26 : 0));
      if (wy < top) return false;
    }
    if (ruin > 0) {
      const top = -112 + ruin * (40 * Math.max(0, fbm(wx * 0.03, 3, 8) - 0.35) * 2 + (wx > 40 ? (wx - 40) * 0.9 : 0));
      if (wy < top) return false;
    }
    return true;
  }
  function structureCol(wx, wy, sx, sy, age, seed) {
    // brick bonding courses and arch voussoirs (opus mixtum look)
    const ax = Math.abs(wx);
    const rr = Math.sqrt(wx * wx + (wy - 40) * (wy - 40));
    if (wy <= 40 && rr >= 30 && rr < 37) { // arch ring of bricks
      const ang = Math.atan2(wy - 40, wx);
      const seg = Math.floor(ang * 12);
      if (Math.abs(ang * 12 - seg) < 0.12 || rr < 31) return PK.m2;
      return (seg & 1) ? PK.terra : PK.terraD;
    }
    const bandY = ((wy + 112) % 46 + 46) % 46;
    if (bandY < 6 && !(ax < 37 && wy > 3)) {
      const row = Math.floor(bandY / 3);
      const bx = Math.floor((wx + 200 + row * 5) / 10);
      if (bandY % 3 === 2 || ((wx + 200 + row * 5) % 10 + 10) % 10 < 1) return PK.m1;
      const cr = surfaceCrack(wx, wy, age, seed);
      if (cr === 2) return PK.crack;
      return (h2(bx, row, 3) < 0.5) ? PK.terra : PK.terraD;
    }
    if (wy < -106) { // cornice
      return wy < -109 ? PK.sand2 : PK.sand3;
    }
    const cr = surfaceCrack(wx, wy, age, seed);
    if (cr === 2) return PK.crack;
    let c = concrete(wx, wy, sx, sy, { cs: 9, fill: 0.62, clastP: 0.06, seed, age });
    if (cr === 1) c = PK.m4;
    // edge shading
    if (wx > 96 || (ax < 33 && ax > 29.5 && wy > 40)) c = PK.m4;
    return c;
  }
  function groundCol(wx, wy, sx, sy, modern) {
    const n = fbm(wx * 0.08, wy * 0.2, 41) + (bay(sx, sy) - 0.5) * 0.18;
    if (modern > 0.5) {
      // modern plaza paving
      const tx = ((wx + 400) % 18 + 18) % 18, ty = ((wy - GROUND) % 9 + 9) % 9;
      if (tx < 1 || ty < 1) return PK.sand3;
      return n < 0.45 ? PK.sand2 : PK.sand1;
    }
    if (wy < GROUND + 2) return PK.g2;
    if (h2(Math.floor(wx), Math.floor(wy), 9) < 0.03) return PK.g3;
    return n < 0.38 ? PK.g2 : n < 0.58 ? PK.g1 : PK.g0;
  }

  // ------------------------------------------------------------------ SCENE 1: wall close-up
  const WALL_SEED = 1337;
  function camS1(t) {
    const a = 0, b = L(1).start;
    const p = ease(prog(t, a, b));
    return { x: -56 + p * 2, y: -26 + p * 2, z: lerp(2.6, 3.6, p) };
  }
  function bgWorld(cam, k, age, building, ruin, modern) {
    const iz = 1 / cam.z;
    for (let sy = 0; sy < H; sy++) {
      const wy = (sy - CY) * iz + cam.y;
      for (let sx = 0; sx < W; sx++) {
        const wx = (sx - CX) * iz + cam.x;
        let col;
        if (inStructure(wx, wy, ruin, building)) col = structureCol(wx, wy, sx, sy, age, WALL_SEED);
        else if (wy >= GROUND) col = groundCol(wx, wy, sx, sy, modern);
        else {
          col = skyCol(wy, sx, sy, k);
          if (modern > 0) { const m = skyline(wx, wy, sx, sy, k, modern); if (m) col = m; }
          // inner arch shadow
          if (Math.abs(wx) < 30 && wy > 10 && wy < GROUND && wx > -100 && wx < 100 && !modern) {
            const inArch = wy > 40 || (wx * wx + (wy - 40) * (wy - 40)) < 900;
            if (inArch && (sx + sy) % 2 === 0) col = PK.ash2;
          }
        }
        buf[sy * W + sx] = col;
      }
    }
  }
  function skyline(wx, wy, sx, sy, k, m) {
    // generic modern towers behind the ruin (no brands)
    if (wy > GROUND || wy < -60) return 0;
    const col = Math.floor((wx + 400) / 17);
    const ht = 20 + Math.floor(h2(col, 7, 2) * 120);
    if (wy < GROUND - ht) return 0;
    if (bay(sx, sy) > m) return 0;
    const night = clamp(1 - Math.abs(k - 2), 0, 1);
    const lx = ((wx + 400) % 17 + 17) % 17;
    if (lx > 15) return 0; // gaps
    const win = (lx % 4 > 1) && (((wy + 400) % 6) > 3);
    if (win && night > 0.3 && h2(Math.floor(wx), Math.floor(wy / 6), 4) < 0.55) return PK.modWin;
    if (win) return night > 0.5 ? PK.modN : PK.mod0;
    return night > 0.5 ? PK.modN : (lx < 2 ? PK.mod2 : PK.mod1);
  }

  function scene1(t) {
    const cam = camS1(t);
    bgWorld(cam, 0, 1, 0, 0, 0);
    ctx.putImageData(img, 0, 0);
    // dust motes drifting in sunlight
    for (let i = 0; i < 14; i++) {
      const s = 7.3 * i;
      const x = ((h2(i, 1, 9) * W + t * (6 + 5 * h2(i, 2, 9))) % W) | 0;
      const y = ((h2(i, 3, 9) * H - t * (3 + 4 * h2(i, 4, 9)) + H * 4) % H) | 0;
      if (Math.floor(t * 4 + s) % 3) R(ctx, x, y, 1, 1, HEX.cream);
    }
    // vignette frame (pixel corners)
    vignette(ctx);
  }
  function vignette(c) {
    for (let i = 0; i < 6; i++) {
      c.fillStyle = HEX.brownX;
      const w = 6 - i;
      c.fillRect(0, i, w, 1); c.fillRect(W - w, i, w, 1); c.fillRect(0, H - 1 - i, w, 1); c.fillRect(W - w, H - 1 - i, w, 1);
    }
  }

  // ------------------------------------------------------------------ SCENE 2: construction site
  function camS2(t) {
    const t0 = SC[1].a, pull = 1.3;
    const p = ease(prog(t, t0, t0 + pull));
    // from the close-up framing back to the site wide shot
    return { x: lerp(-54, 0, p), y: lerp(-24, -10, p), z: p < 1 ? Math.exp(lerp(Math.log(3.6), Math.log(1), p)) : 1 };
  }
  function scene2(t) {
    const cam = camS2(t);
    const l1 = L(1), l2 = L(2);
    const ft = Math.floor(t * 6);
    bgWorld(cam, 0, 0.15, 1, 0, 0);
    ctx.putImageData(img, 0, 0);
    worldBegin();
    const c = WL;
    const settled = prog(t, SC[1].a + 0.9, SC[1].a + 1.4);
    // scaffold + formwork on the unfinished right side
    scaffold(c, 62, 110, -128, GROUND);
    R(c, 30, -82, 60, 3, HEX.wd0);
    // workers
    const g = GROUND;
    worker(c, 86, -128 + 14 + 0, -1, 'carry', ft, { tunic: HEX.tunic, load: HEX.m2 });
    // ingredient piles appear on the word that names them
    const tA = wt(1, 'volcanic'), tL = wt(1, 'lime'), tW = wt(1, 'water'), tS = wt(1, 'broken');
    const drop = (t0) => { const p = prog(t, t0 - 0.05, t0 + 0.25); return p <= 0 ? null : Math.round(-30 * (1 - easeIn(p))); };
    let d;
    if ((d = drop(tA)) !== null) mound(c, -88, g + 12 + d, 34, 14, [HEX.ash2, HEX.ash1, HEX.ash0], 3);
    if ((d = drop(tL)) !== null) { mound(c, -44, g + 14 + d, 26, 11, [HEX.limeD, HEX.limeS, HEX.lime], 4); sacks(c, -58, g + 16 + d); }
    if ((d = drop(tW)) !== null) { amphora(c, 46, g + 14 + d); bucket(c, 60, g + 15 + d, 0); }
    if ((d = drop(tS)) !== null) stonePile(c, 88, g + 15 + d);
    // trough + mixing worker
    const mixT = wt(2, 'binding');
    const mixP = prog(t, wt(2, 'reacts'), mixT + 0.4);
    const trCol = mixP < 0.5 ? HEX.ash1 : HEX.m2;
    trough(c, 0, g + 22, trCol);
    worker(c, -32, g + 22, 1, t > l2.start - 0.2 ? 'hoe' : 'idle', ft, { tunic: HEX.tunicT, hem: HEX.terraD });
    worker(c, 34, g + 22, -1, t > wt(2, 'ash') ? 'pour' : 'idle', ft, { tunic: HEX.tunic });
    // line 3: ash + lime particles arc into the trough and bind
    if (t > wt(2, 'ash') - 0.1 && t < l2.end + 0.3) {
      for (let i = 0; i < 18; i++) {
        const fromAsh = i % 2 === 0;
        const st = wt(2, 'ash') + i * 0.07;
        const p = prog(t, st, st + 0.55);
        if (p <= 0 || p >= 1) continue;
        const sx0 = fromAsh ? -88 : -44, sy0 = g + 4;
        const ex = -10 + (i * 7) % 22, ey = g + 11;
        const x = lerp(sx0, ex, p), y = lerp(sy0, ey, p) - Math.sin(p * Math.PI) * 28;
        R(c, Math.round(x), Math.round(y), 2, 2, fromAsh ? HEX.ash1 : HEX.lime);
      }
    }
    blitWorld(ctx, cam);
    // labels (screen space) - only once the camera has settled
    if (settled > 0) {
      const lab = [
        ['VOLCANIC ASH', tA, -88, g + 2],
        ['LIME', tL, -44, g + 4],
        ['WATER', tW, 50, g - 8],
        ['STONE', tS, 88, g + 2],
      ];
      // active label large, previous ones small
      let active = -1;
      for (let i = 0; i < lab.length; i++) if (t >= lab[i][1]) active = i;
      const ys = [304, 286, 286, 304];
      for (let i = 0; i < lab.length; i++) {
        const [s, t0, ax, ay] = lab[i];
        if (t < t0) continue;
        const [px, py] = toScreen(cam, ax, ay);
        const big = (i === active && t < l1.end + 0.2);
        tag(ctx, s, px, big ? ys[i] - 10 : ys[i], big ? 2 : 1, popOf(t, t0), [px, py - 2]);
      }
      if (t > wt(2, 'binding')) tag(ctx, 'ASH + LIME = BINDER', CX, 392, 1, popOf(t, wt(2, 'binding')));
    }
    vignette(ctx);
  }

  // ------------------------------------------------------------------ SCENE 3: mixing close-up
  const chunks = [[-78, 250, 13], [-34, 262, 11], [10, 248, 14], [52, 258, 11], [92, 246, 10], [-50, 300, 6], [30, 318, 6], [70, 296, 5], [-90, 330, 5], [0, 345, 5]];
  const HERO = [0, 345]; // hero clast that becomes scene 4's clast
  function scene3(t) {
    const t0 = SC[2].a, l3 = L(3), l4 = L(4), l5 = L(5);
    const tQ = wt(3, 'quicklime'), tWater = wt(4, 'meets'), tSet = l5.start - 0.1;
    const setP = ease(prog(t, tSet, tSet + 1.0));
    const zoomP = ease(prog(t, wt(5, 'lime', 0) - 0.6, SC[2].b));
    const z = lerp(1, 3, zoomP);
    const cam = { x: lerp(0, HERO[0], zoomP), y: lerp(300, HERO[1], zoomP), z };
    const heat = prog(t, tWater, tWater + 0.6) * (1 - prog(t, tSet + 0.3, tSet + 1.2));
    const surf = (wx) => 236 + Math.round(Math.sin(wx * 0.06 + t * 3) * 1.5 * (1 - setP));
    const iz = 1 / z;
    for (let sy = 0; sy < H; sy++) {
      const wy = (sy - CY) * iz + cam.y;
      for (let sx = 0; sx < W; sx++) {
        const wx = (sx - CX) * iz + cam.x;
        let col;
        if (wy > 410) col = (wy < 418) ? PK.wd0 : PK.wd2;                      // trough front lip
        else if (wy >= surf(wx)) {
          // the mix: wet mortar dissolving into set concrete with clasts
          const wet = bay(sx, sy) >= setP;
          if (wet) {
            const n = fbm(wx * 0.07 + t * 0.4, wy * 0.12, 5) + (bay(sx, sy) - 0.5) * 0.2;
            col = n < 0.35 ? PK.m4 : n < 0.6 ? PK.m3 : PK.m2;
            if (heat > 0 && n > 0.7 && ((sx + sy + Math.floor(t * 12)) % 5 === 0)) col = PK.h1;
          } else {
            col = concrete(wx, wy, sx, sy, { cs: 11, fill: 0.55, clastP: 0.0, seed: 909, age: 0 });
            // clasts left where the quicklime chunks sank
            for (const [cx, cy, r] of chunks) {
              const rr = (cy > 280 ? r : r * 0.55);
              const ccy = cy > 280 ? cy : cy + 40;
              const dx = wx - cx, dy = wy - ccy;
              const d = Math.sqrt(dx * dx + dy * dy) + (vnoise(wx * 0.5, wy * 0.5, 2) - 0.5) * 2;
              if (d < rr) { col = d > rr - 1 ? PK.limeD : (dx + dy < -rr * 0.5 ? PK.lime : PK.limeS); break; }
            }
          }
        } else if (wy > 120) {                                                // back planks of the trough
          const pl = ((wy - 120) % 22 + 22) % 22;
          col = pl < 1 ? PK.wd2 : (fbm(wx * 0.02, wy * 0.4, 61) < 0.45 ? PK.wd1 : PK.wd0);
          if (pl > 9 && pl < 11 && ((wx + 300) % 80 + 80) % 80 < 2) col = PK.brownD;  // nails
        } else col = PK.brownD;
        buf[sy * W + sx] = col;
      }
    }
    ctx.putImageData(img, 0, 0);
    worldBegin();
    const c = WL;
    // quicklime chunks falling in (before set)
    if (setP < 1) {
      for (let i = 0; i < 5; i++) {
        const [cx, cy, r] = chunks[i];
        const st = tQ - 0.25 + i * 0.12;
        const p = prog(t, st, st + 0.35);
        if (p <= 0) continue;
        const y = lerp(90, cy - 236 + 236 - 4, easeIn(p)) + (p >= 1 ? Math.sin(t * 5 + i) * 1 : 0);
        const glow = heat > 0 && ((Math.floor(t * 8) + i) % 2 === 0);
        R(c, cx - r, y - r * 0.7, r * 2, r * 1.4, glow ? HEX.h2 : HEX.lime);
        R(c, cx - r, y - r * 0.7, r * 2, 2, HEX.white);
        R(c, cx + r - 2, y - r * 0.7, 2, r * 1.4, HEX.limeD);
        R(c, cx - r + 2, y + r * 0.7 - 2, r * 2 - 2, 2, HEX.limeD);
        if (glow) { R(c, cx - r - 1, y - r * 0.7 - 1, r * 2 + 2, 1, HEX.h1); R(c, cx - r - 1, y + r * 0.7, r * 2 + 2, 1, HEX.h1); }
      }
      // water pouring in from a bucket
      const wp = prog(t, tWater - 0.5, tWater) * (1 - prog(t, tWater + 1.1, tWater + 1.4));
      if (wp > 0) {
        bucket(c, -86, 118, 0.9 * wp);
        if (wp > 0.6) for (let y = 128; y < 236; y += 2) {
          const x = -78 + Math.round(Math.sin(y * 0.3 + t * 20) * 1.2) + (y - 128) * 0.12;
          R(c, x, y, 3, 2, ((y + Math.floor(t * 30)) % 6 < 3) ? HEX.w0 : HEX.wL);
        }
      }
      // heat shimmer + steam
      if (heat > 0) {
        for (let i = 0; i < 46; i++) {
          const life = 1.4 + h2(i, 1, 3);
          const ph = ((t - tWater) / life + h2(i, 2, 3)) % 1;
          if (t < tWater + h2(i, 4, 3) * 0.6) continue;
          const bx = -120 + h2(i, 3, 3) * 240;
          const x = bx + Math.sin(ph * 9 + i) * 4, y = 232 - ph * 120;
          if (bay(Math.round(x), Math.round(y)) > heat * (1 - ph * 0.7)) continue;
          if (i % 3 === 0) { X.disc(c, x, y, 2 + Math.round(ph * 5), ph > 0.6 ? HEX.limeD : HEX.lime); }
          else R(c, Math.round(x), Math.round(y), 2, 2, ph < 0.4 ? HEX.h1 : ph < 0.7 ? HEX.h0 : HEX.h2);
        }
      }
      // hoe stirring from the right
      const st = Math.floor(t * 4) % 2;
      X.line(c, 132, 110, 92 + st * 10, 232, 3, HEX.wd1);
      R(c, 84 + st * 10, 229, 16, 4, HEX.m4);
    }
    blitWorld(ctx, cam);
    // thermometer (screen space, left) - heat meter
    if (heat > 0 || (t > tWater && t < tSet + 1.2)) {
      const hx = 22, hy = 150;
      R(ctx, hx - 4, hy - 2, 9, 76, HEX.brownD); R(ctx, hx - 3, hy - 1, 7, 74, HEX.cream);
      const fill = Math.round(60 * clamp(heat, 0, 1));
      R(ctx, hx - 1, hy + 62 - fill, 3, fill + 4, HEX.red);
      X.disc(ctx, hx, hy + 70, 4, HEX.red);
    }
    // labels
    if (t >= wt(3, 'hot') - 0.05 && t < tSet + 0.2) tag(ctx, 'HOT MIXING', CX, 112, 2, popOf(t, wt(3, 'hot') - 0.05));
    if (t >= tQ && t < tSet + 0.2) tag(ctx, 'QUICKLIME', 190, 168, 2, popOf(t, tQ), [178, 224]);
    if (t >= tWater && t < tSet + 0.2) tag(ctx, '+ WATER = HEAT', 120, 196, 1, popOf(t, tWater + 0.15));
    const tClast = wt(5, 'lime', 0);
    if (t >= tClast) tag(ctx, 'LIME CLASTS', CX, 150, 2, popOf(t, tClast), [CX, 214]);
    vignette(ctx);
  }

  // ------------------------------------------------------------------ SCENE 4: cross-section
  // crack path (slab local coords; slab = x[-115,115] y[-130,130]; hero clast at (0,50) r 18)
  function mkCrack(seed, x0, y0, x1, y1, n, jit) {
    const rnd = X.mulberry32(seed), pts = [[x0, y0]];
    for (let i = 1; i < n; i++) { const f = i / n; pts.push([lerp(x0, x1, f) + (rnd() - 0.5) * 2 * jit, lerp(y0, y1, f) + (rnd() - 0.5) * 4]); }
    pts.push([x1, y1]);
    const cum = [0];
    for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    return { pts, cum, len: cum[cum.length - 1] };
  }
  const CRACK = mkCrack(42, -8, -130, 1, 33, 11, 7);
  const CRACK2 = mkCrack(7, -4, -130, 3, 130, 14, 6);     // through-crack for the lab panels
  function crackHit(cr, x, y) {
    // returns [distance, along (0..1)]
    let best = 1e9, al = 0;
    const p = cr.pts;
    for (let i = 0; i < p.length - 1; i++) {
      const ax = p[i][0], ay = p[i][1], bx = p[i + 1][0], by = p[i + 1][1];
      const vx = bx - ax, vy = by - ay, l2 = vx * vx + vy * vy;
      let u = ((x - ax) * vx + (y - ay) * vy) / l2; u = clamp(u, 0, 1);
      const dx = x - (ax + vx * u), dy = y - (ay + vy * u), d = dx * dx + dy * dy;
      if (d < best) { best = d; al = (cr.cum[i] + u * Math.sqrt(l2)) / cr.len; }
    }
    return [Math.sqrt(best), al];
  }
  function crackPoint(cr, a) {
    const L_ = a * cr.len, c = cr.cum, p = cr.pts;
    for (let i = 0; i < p.length - 1; i++) if (L_ <= c[i + 1]) {
      const u = (L_ - c[i]) / (c[i + 1] - c[i]);
      return [lerp(p[i][0], p[i + 1][0], u), lerp(p[i][1], p[i + 1][1], u)];
    }
    return p[p.length - 1];
  }
  // slab pixel; st: {grow, water, heal, clastR, through, big, seed, cs}
  function slabPx(lx, ly, sx, sy, st) {
    const cr = st.through ? CRACK2 : CRACK;
    if (st.big) { // large structural fracture (wide gap)
      const [d] = crackHit(CRACK2, lx, ly);
      if (d < 5) return d < 4 ? PK.brownX : PK.m4;
    }
    if (st.grow > 0) {
      const [d, al] = crackHit(cr, lx, ly);
      const wdt = (st.through ? 1.3 : 1.7) * (1 - 0.35 * al);
      if (d < wdt && al <= st.grow) {
        if (st.heal > 0 && (1 - al) <= st.heal * 1.02 + (st.through ? 1 - st.heal : 0) * 0) {
          return ((sx * 3 + sy * 5 + Math.floor(st.t * 6)) % 11 === 0) ? PK.calcL : PK.calc;
        }
        if (al <= st.water) return ((sy + Math.floor(st.t * 20)) % 5 === 0) ? PK.wL : PK.w0;
        return PK.crack;
      }
      if (d < wdt + 1.2 && al <= st.grow) return PK.m4;
    }
    if (!st.through && !st.mini) {
      const dx = lx - 0, dy = ly - 50;
      const pit = (vnoise(lx * 0.4, ly * 0.4, 13) - 0.5) * 3;
      const d = Math.sqrt(dx * dx + dy * dy) + pit;
      if (d < st.clastR) {
        if (d > st.clastR - 1.5) return PK.limeD;
        if (st.dissolve > 0 && vnoise(lx * 0.6, ly * 0.6, 17) < st.dissolve * 0.45 && d > st.clastR - 6) return PK.w1;
        if (dx + dy < -st.clastR * 0.6) return PK.lime;
        return (h2(Math.floor(lx), Math.floor(ly), 3) < 0.06) ? PK.limeD : PK.limeS;
      }
      if (d < st.clastR + 1.5) return PK.m4;
    }
    return concrete(lx + 400, ly + 400, sx, sy, { cs: st.cs || 24, fill: 0.5, clastP: st.clastP == null ? 0.14 : st.clastP, seed: st.seed || 2024, age: 0 });
  }
  function backdrop(sx, sy) {
    return ((sx + sy) % 8 === 0) ? PK.brown : PK.brownD;
  }
  function scene4(t) {
    const l6 = L(6), l7 = L(7), l8 = L(8), l9 = L(9), l10 = L(10);
    const tCrack = wt(7, 'crack'), tReach = wt(7, 'reaches'), tWater = wt(7, 'water');
    const tDiss = wt(8, 'dissolves'), tNew = wt(8, 'new'), tSeal = wt(8, 'sealing');
    const grow = prog(t, tCrack - 0.1, tReach + 0.45);
    const water = prog(t, tWater, l7.end + 0.2);
    const heal = ease(prog(t, tNew - 0.2, l8.end + 0.1));
    const dissolve = prog(t, tDiss - 0.1, tNew + 0.3) * 0.8;
    const clastR = 18 - 2 * prog(t, tDiss, l8.end);
    // camera: arrive zoomed on the clast (continuity from scene 3), pull out to the slab
    const zp = ease(prog(t, SC[3].a + 0.1, wt(6, 'clever') + 0.4));
    const cam = { x: 0, y: lerp(50, 0, zp), z: lerp(3, 1, zp) };
    const phase = t < l9.start - 0.1 ? 'main' : t < l10.start - 0.1 ? 'lab' : 'limits';
    const iz = 1 / cam.z;
    if (phase === 'main') {
      const st = { grow, water, heal, clastR, dissolve, t };
      for (let sy = 0; sy < H; sy++) {
        const ly = (sy - 250) * iz + cam.y;
        for (let sx = 0; sx < W; sx++) {
          const lx = (sx - CX) * iz + cam.x;
          buf[sy * W + sx] = (lx >= -115 && lx <= 115 && ly >= -130 && ly <= 130) ? slabPx(lx, ly, sx, sy, st) : backdrop(sx, sy);
        }
      }
      ctx.putImageData(img, 0, 0);
      const S = (lx, ly) => [Math.round((lx - cam.x) * cam.z + CX), Math.round((ly - cam.y) * cam.z + 250)];
      // slab outline
      if (zp > 0.98) {
        R(ctx, 19, 119, 232, 1, HEX.gold); R(ctx, 19, 380, 232, 1, HEX.gold); R(ctx, 19, 119, 1, 262, HEX.gold); R(ctx, 250, 119, 1, 262, HEX.gold);
        X.text(ctx, 'CROSS-SECTION', 22, 110, 1, HEX.sand2);
      }
      // water droplets entering from above
      if (t > tWater - 0.4 && t < l8.end) {
        for (let i = 0; i < 5; i++) {
          const ph = ((t - tWater + 0.4) * 1.6 + i * 0.2) % 1;
          const [x, y] = S(-8 + (i % 2), -130 - 40 + ph * 40);
          if (y < 118) R(ctx, x - 1, y, 3, 3, HEX.w0), R(ctx, x, y - 1, 1, 1, HEX.wL);
        }
      }
      // calcium particles travelling up the crack
      if (t > tDiss && t < l8.end + 0.2) {
        for (let i = 0; i < 10; i++) {
          const a = 1 - (((t - tDiss) * 0.45 + i * 0.1) % 1);
          if (a < 1 - heal * 1.0 - 0.02 || true) {
            const [lx, ly] = crackPoint(CRACK, a);
            const [x, y] = S(lx + ((i % 3) - 1) * 3, ly);
            R(ctx, x - 1, y - 1, 2, 2, i % 2 ? HEX.calcL : HEX.gold);
          }
        }
      }
      // sparkle on the clast at "clever bit"
      if (t > wt(6, 'clever') - 0.2 && t < tCrack) {
        const k = Math.floor(t * 8) % 4;
        const [x, y] = S(-6, 42);
        R(ctx, x - k, y, 2 * k + 1, 1, HEX.white); R(ctx, x, y - k, 1, 2 * k + 1, HEX.white);
      }
      // labels
      const [cx_, cy_] = S(0, 50);
      if (t > SC[3].a + 0.3) tag(ctx, 'LIME CLAST', 205, zp > 0.9 ? 420 : 410, 1, popOf(t, SC[3].a + 0.3), [cx_ + 16, cy_ + 8]);
      if (t > tWater) tag(ctx, 'WATER', 205, 104, 2, popOf(t, tWater), S(-8, -126));
      if (t > tDiss) tag(ctx, 'CALCIUM', 200, 200, 1, popOf(t, tDiss), S(4, 0));
      if (t > tNew) tag(ctx, 'CRACK HEALING', CX, 434, 2, popOf(t, tNew));
    } else if (phase === 'lab') {
      // before / after lab-test panels
      const tLab = l9.start - 0.1;
      const healR = ease(prog(t, tLab + 0.4, wt(9, 'within')));
      const panels = [[12, 150, 120, 220, 0], [138, 150, 120, 220, 1]];
      for (let sy = 0; sy < H; sy++) for (let sx = 0; sx < W; sx++) {
        let col = backdrop(sx, sy);
        for (const [px0, py0, pw, ph, k] of panels) {
          if (sx >= px0 && sx < px0 + pw && sy >= py0 && sy < py0 + ph) {
            const lx = (sx - px0 - pw / 2) * 2, ly = (sy - py0 - ph / 2) * (260 / ph);
            col = slabPx(lx, ly, sx, sy, { grow: 1, water: 1, heal: k ? healR : 0, through: true, mini: true, t, cs: 30, clastP: 0.2, seed: 77 });
          }
        }
        buf[sy * W + sx] = col;
      }
      ctx.putImageData(img, 0, 0);
      for (const [px0, py0, pw, ph] of panels) { R(ctx, px0 - 1, py0 - 1, pw + 2, 1, HEX.gold); R(ctx, px0 - 1, py0 + ph, pw + 2, 1, HEX.gold); R(ctx, px0 - 1, py0, 1, ph, HEX.gold); R(ctx, px0 + pw, py0, 1, ph, HEX.gold); }
      // water on top: left flows through and drips below, right pools once healed
      const flowR = 1 - healR;
      for (let k = 0; k < 2; k++) {
        const px0 = panels[k][0], mid = px0 + 60 - 2;
        R(ctx, mid - 10, 140, 22, 4, HEX.w0); R(ctx, mid - 8, 139, 18, 1, HEX.wL);
        const flow = k === 0 ? 1 : flowR;
        if (flow > 0.15) for (let i = 0; i < 3; i++) {
          const ph = ((t * 1.3 + i / 3) % 1);
          if (k === 1 && h2(i, Math.floor(t * 1.3 + i / 3), 5) > flow) continue;
          R(ctx, mid + 3, 372 + ph * 40, 2, 3, HEX.w0);
        }
      }
      tag(ctx, 'LAB TEST', CX, 112, 2, popOf(t, tLab));
      tag(ctx, 'DAY 1', 72, 400, 1, popOf(t, tLab + 0.2));
      const day = 1 + Math.floor(13 * prog(t, tLab + 0.4, wt(9, 'within')));
      tag(ctx, 'DAY ' + day, 198, 400, 1, popOf(t, tLab + 0.2));
      if (t > wt(9, 'sealed')) tag(ctx, healR > 0.99 ? 'SEALED: NO FLOW' : 'SEALING', 198, 430, 1, popOf(t, wt(9, 'sealed')));
      tag(ctx, 'OPEN: WATER FLOWS', 72, 430, 1, popOf(t, tLab + 0.6));
    } else {
      // limits: big damage does not heal + recipes varied
      const tRec = wt(10, 'recipes');
      if (t < tRec - 0.1) {
        for (let sy = 0; sy < H; sy++) for (let sx = 0; sx < W; sx++) {
          const lx = (sx - CX), ly = (sy - 250);
          buf[sy * W + sx] = (lx >= -115 && lx <= 115 && ly >= -130 && ly <= 130) ? slabPx(lx, ly, sx, sy, { grow: 0, big: true, clastR: 18, t }) : backdrop(sx, sy);
        }
        ctx.putImageData(img, 0, 0);
        // red X
        const xp = popOf(t, l10.start);
        if (xp >= 1) for (let i = -14; i <= 14; i++) { R(ctx, CX + i - 2, 250 + i - 2, 5, 5, HEX.red); R(ctx, CX + i - 2, 250 - i - 2, 5, 5, HEX.red); }
        tag(ctx, 'SMALL CRACKS ONLY', CX, 420, 2, popOf(t, wt(10, 'big')));
      } else {
        const sw = [[20, 0.05, 30, 11], [101, 0.2, 18, 12], [182, 0.32, 24, 13]];
        for (let sy = 0; sy < H; sy++) for (let sx = 0; sx < W; sx++) {
          let col = backdrop(sx, sy);
          for (const [x0, cp, cs, sd] of sw) {
            if (sx >= x0 && sx < x0 + 68 && sy >= 190 && sy < 330) {
              col = concrete(sx * 1.6 + sd * 50, sy * 1.6, sx, sy, { cs, fill: 0.5 + cp * 0.3, clastP: cp, seed: sd, age: 0 });
            }
          }
          buf[sy * W + sx] = col;
        }
        ctx.putImageData(img, 0, 0);
        for (const [x0] of sw) { R(ctx, x0 - 1, 189, 70, 1, HEX.gold); R(ctx, x0 - 1, 330, 70, 1, HEX.gold); R(ctx, x0 - 1, 189, 1, 142, HEX.gold); R(ctx, x0 + 68, 189, 1, 142, HEX.gold); }
        ['MIX A', 'MIX B', 'MIX C'].forEach((s, i) => X.text(ctx, s, sw[i][0] + 34 - X.textWidth(s, 1) / 2, 338, 1, HEX.sand2));
        tag(ctx, 'RECIPES VARIED', CX, 420, 2, popOf(t, tRec));
      }
    }
    vignette(ctx);
  }

  // ------------------------------------------------------------------ SCENE 5: final reveal
  function scene5(t) {
    const t0 = SC[4].a, t1 = TL.duration;
    const lapseEnd = L(11).end - 0.2;           // time-lapse runs under the closing line
    const lp = prog(t, t0 + 0.2, lapseEnd);
    // sky cycle 0 day -> 1 sunset -> 2 night -> 3 modern day
    const k = lp * 3;
    const age = 0.15 + 0.85 * lp;
    const ruin = clamp((lp - 0.35) * 1.6, 0, 1);
    const modern = clamp((lp - 0.45) * 2.2, 0, 1);
    // final push back to the wall close-up (bookend with scene 1)
    const fp = ease(prog(t, lapseEnd - 0.1, lapseEnd + 1.2));
    const cam = { x: lerp(0, -56, fp), y: lerp(-10, -26, fp), z: Math.exp(lerp(Math.log(1), Math.log(3.2), fp)) };
    bgWorld(cam, Math.min(k, 3), age, 0, ruin, modern);
    ctx.putImageData(img, 0, 0);
    // sun / moon arcs and stars (screen space, only when wide)
    if (fp < 0.05) {
      const night = clamp(1 - Math.abs(k - 2), 0, 1);
      if (night > 0.2) for (let i = 0; i < 40; i++) {
        const x = Math.floor(h2(i, 1, 21) * W), y = Math.floor(h2(i, 2, 21) * 200);
        if (bay(x, y) < night && (Math.floor(t * 3) + i) % 7) R(ctx, x, y, 1, 1, HEX.star);
      }
      const sa = (lp * 3) % 1, inDayHalf = k < 1.2 || k > 2.6;
      const ang = Math.PI * (0.15 + 0.7 * clamp(k < 1.5 ? k / 1.2 : (k - 2.6) / 0.4, 0, 1));
      if (inDayHalf) {
        const sx = Math.round(CX - Math.cos(ang) * 120), sy = Math.round(230 - Math.sin(ang) * 180);
        X.disc(ctx, sx, sy, 9, HEX.goldL); X.disc(ctx, sx, sy, 6, HEX.cream);
      } else {
        const mx = Math.round(40 + (k - 1.2) / 1.4 * 190), my = Math.round(90 - Math.sin((k - 1.2) / 1.4 * Math.PI) * 50);
        X.disc(ctx, mx, my, 6, HEX.moon); X.disc(ctx, mx + 3, my - 2, 5, '#2a2a5a');
      }
      void sa;
      // era tag
      const era = lp < 0.4 ? 'ANCIENT ROME' : lp > 0.7 ? 'TODAY' : '';
      if (era) tag(ctx, era, CX, 418, 1, 1);
    }
    // end card
    const tc = lapseEnd + 1.1;
    if (t >= tc) {
      const p = popOf(t, tc);
      if (p >= 1) {
        R(ctx, 14, 196, 242, 86, HEX.brownD);
        R(ctx, 14, 196, 242, 2, HEX.gold); R(ctx, 14, 280, 242, 2, HEX.gold);
        R(ctx, 14, 196, 2, 86, HEX.gold); R(ctx, 254, 196, 2, 86, HEX.gold);
        const a = 'ANCIENT ENGINEERING.', b = 'REMARKABLE SCIENCE.';
        X.text(ctx, a, CX - X.textWidth(a, 2) / 2, 212, 2, HEX.goldL);
        X.text(ctx, b, CX - X.textWidth(b, 2) / 2, 246, 2, HEX.cream);
      } else tag(ctx, '..', CX, 239, 2, p);
    }
    vignette(ctx);
  }

  // ------------------------------------------------------------------ captions
  function captionChunks() {
    // split each narration line into <=2-row chunks at scale 2 (max ~19 chars a row)
    const out = [];
    const MAXW = 232;
    for (const ln of TL.lines) {
      const words = ln.words;
      let rows = [], cur = [], chunks = [];
      const flush = () => { if (cur.length) { rows.push(cur); cur = []; } };
      for (const w of words) {
        const test = cur.concat([w]).map(x => x.w).join(' ').toUpperCase();
        if (X.textWidth(test, 2) > MAXW && cur.length) { flush(); if (rows.length === 2) { chunks.push(rows); rows = []; } }
        cur.push(w);
      }
      flush(); if (rows.length) chunks.push(rows);
      chunks.forEach((rs, i) => {
        const first = rs[0][0], lastRow = rs[rs.length - 1], last = lastRow[lastRow.length - 1];
        const next = chunks[i + 1];
        out.push({
          rows: rs.map(r => r.map(x => x.w).join(' ').toUpperCase()),
          text: rs.map(r => r.map(x => x.w).join(' ')).join(' '),
          start: i === 0 ? ln.start : first.s,
          end: next ? next[0][0].s : ln.end + 0.15,
        });
      });
    }
    return out;
  }
  let CAPS = null;
  function drawCaption(c, t) {
    if (!CAPS) CAPS = captionChunks();
    if (t > L(11).end + 0.6) return; // end card takes over
    for (const k of CAPS) {
      if (t >= k.start && t < k.end) {
        const rows = k.rows, h = rows.length * 18 + 8;
        const y0 = 34;
        let bw = 0; for (const r of rows) bw = Math.max(bw, X.textWidth(r, 2));
        bw += 14;
        const x0 = Math.round(CX - bw / 2);
        R(c, x0, y0, bw, h, HEX.brownX);
        R(c, x0, y0 + h, bw, 2, HEX.ink);
        rows.forEach((r, i) => X.text(c, r, CX - Math.round(X.textWidth(r, 2) / 2), y0 + 5 + i * 18, 2, HEX.cream));
        return;
      }
    }
  }

  // ------------------------------------------------------------------ frame dispatch
  const SCN = [scene1, scene2, scene3, scene4, scene5];
  function sceneIndex(t) { for (let i = 0; i < SC.length; i++) if (t < SC[i].b) return i; return SC.length - 1; }
  function renderFrame(t) {
    const i = sceneIndex(t);
    // dissolve window around the boundary into scene i+1 (scene 1->2 is a camera move, no dissolve)
    const bnd = i < SC.length - 1 ? SC[i].b : null;
    const prevB = i > 0 ? SC[i - 1].b : null;
    let mixFrom = -1, p = 1;
    if (prevB !== null && i !== 1 && t < prevB + XF / 2) { mixFrom = i - 1; p = (t - (prevB - XF / 2)) / XF; }
    else if (bnd !== null && i + 1 !== 1 && t > bnd - XF / 2 && i + 1 < SC.length) { mixFrom = i; p = (t - (bnd - XF / 2)) / XF; }
    if (mixFrom >= 0 && p < 1) {
      const a = mixFrom, b = mixFrom + 1;
      SCN[a](t); const A = ctx.getImageData(0, 0, W, H);
      SCN[b](t); const B = ctx.getImageData(0, 0, W, H);
      const a32 = new Uint32Array(A.data.buffer), b32 = new Uint32Array(B.data.buffer);
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const q = y * W + x;
        // 2x2-blocked bayer dissolve (chunky 8-bit wipe)
        if (bay(x >> 1, y >> 1) < p) a32[q] = b32[q];
      }
      ctx.putImageData(A, 0, 0);
    } else SCN[i](t);
    drawCaption(ctx, t);
  }

  // ------------------------------------------------------------------ sound events (shared timeline)
  function events() {
    const E = [];
    const add = (t, s, g) => E.push({ t: Math.max(0, +t.toFixed(3)), s, g: g || 1 });
    add(0, 'amb_wind', 0.5);
    add(L(0).end - 0.35, 'crack_small', 0.5);
    add(SC[1].a, 'whoosh', 0.5);
    add(SC[1].a + 0.2, 'amb_site', 0.7);
    for (const w of ['volcanic', 'lime', 'water', 'broken']) add(wt(1, w) + 0.2, w === 'water' ? 'splash' : 'thud', 0.8);
    add(wt(2, 'ash'), 'mix', 0.7);
    add(wt(2, 'binding'), 'blip', 0.5);
    add(SC[2].a, 'dissolve', 0.5);
    add(wt(3, 'hot') - 0.05, 'blip', 0.5);
    for (let i = 0; i < 5; i++) add(wt(3, 'quicklime') - 0.25 + i * 0.12 + 0.35, 'plop', 0.6);
    add(wt(4, 'meets') - 0.4, 'pour', 0.7);
    add(wt(4, 'meets'), 'sizzle', 0.8);
    add(wt(5, 'lime', 0), 'blip', 0.5);
    add(SC[3].a, 'dissolve', 0.5);
    add(wt(6, 'clever'), 'sparkle', 0.6);
    add(wt(7, 'crack') - 0.1, 'crack_grow', 0.8);
    add(wt(7, 'water'), 'drip', 0.8);
    add(wt(7, 'water') + 0.45, 'drip', 0.6);
    add(wt(8, 'dissolves'), 'fizz', 0.5);
    add(wt(8, 'new') - 0.2, 'heal', 0.8);
    add(L(9).start - 0.1, 'blip', 0.5);
    add(L(9).start + 0.4, 'tick', 0.5);
    add(wt(9, 'sealed'), 'heal_short', 0.6);
    add(L(10).start, 'thud_low', 0.7);
    add(wt(10, 'recipes'), 'blip', 0.5);
    add(SC[4].a, 'dissolve', 0.5);
    add(SC[4].a + 0.2, 'timelapse', 0.6);
    add(L(11).end + 1.0, 'final', 1.0);
    return E.sort((a, b) => a.t - b.t);
  }

  G.FILM = { W, H, init, setTimeline, renderFrame, events, captions: () => (CAPS = captionChunks()), scenes: () => SC };
})(typeof window !== 'undefined' ? window : globalThis);
