// The nine scenes of "Why Airplane Windows Are Round".
// Every scene is a pure function of time: draw(f, t, T) paints frame f for film time t,
// using cue times from the resolved timeline T. No state is carried between frames.

import { W, H, C, RAMP, Frame, bayer, inRRect, rng, clamp, lerp, ease, easeOut, span, snap, textWidth } from './pixel.js';

// ---------------------------------------------------------------- shared pieces

const CAPTION_TOP = 318;            // captions live in 318..352; scenes keep labels above it

function rrectPoint(x, y, w, h, r, u) {
  // point on a rounded-rectangle outline; u in [0,1), clockwise from top-middle
  const sw = w - 2 * r, sh = h - 2 * r, arc = Math.PI * r / 2;
  const segs = [sw / 2, arc, sh, arc, sw, arc, sh, arc, sw / 2];
  const total = segs.reduce((a, b) => a + b, 0);
  let d = ((u % 1) + 1) % 1 * total;
  const cx0 = x + r, cx1 = x + w - r, cy0 = y + r, cy1 = y + h - r;
  const arcAt = (cx, cy, a0, k) => [cx + Math.cos(a0 + k * Math.PI / 2) * r, cy + Math.sin(a0 + k * Math.PI / 2) * r];
  if ((d -= 0) < segs[0]) return [x + w / 2 + d, y];
  d -= segs[0]; if (d < segs[1]) return arcAt(cx1, cy0, -Math.PI / 2, d / arc);
  d -= segs[1]; if (d < segs[2]) return [x + w, cy0 + d];
  d -= segs[2]; if (d < segs[3]) return arcAt(cx1, cy1, 0, d / arc);
  d -= segs[3]; if (d < segs[4]) return [cx1 - d, y + h];
  d -= segs[4]; if (d < segs[5]) return arcAt(cx0, cy1, Math.PI / 2, d / arc);
  d -= segs[5]; if (d < segs[6]) return [x, cy1 - d];
  d -= segs[6]; if (d < segs[7]) return arcAt(cx0, cy0, Math.PI, d / arc);
  d -= segs[7]; return [cx0 + d, y];
}

// fixed cloud puffs (normalised units), seeded once
const PUFFS = (() => {
  const r = rng(7), out = [];
  for (let i = 0; i < 9; i++) {
    const bx = i / 9 * 1.6, by = 0.62 + r() * 0.25;
    for (let k = 0; k < 4; k++) out.push([bx + (k - 1.5) * 0.06 + r() * 0.03, by - (k === 1 || k === 2 ? 0.04 : 0) + r() * 0.02, 0.05 + r() * 0.035]);
  }
  return out;
})();

// One passenger window centred at (cx, cy) with scale z. Returns the bezel box.
function drawWindow(f, cx, cy, z, t, opts = {}) {
  const bw = 132 * z, bh = 184 * z, br = 58 * z;
  const bx = cx - bw / 2, by = cy - bh / 2;
  // soft shadow of the bezel on the wall
  f.rrect(bx + 3 * z, by + 4 * z, bw, bh, br, C.light);
  f.rrect(bx, by, bw, bh, br, C.white);
  f.rrectLine(bx, by, bw, bh, br, Math.max(1, z), C.light);
  // reveal (the deep frame)
  const rw = 112 * z, rh = 164 * z, rr = 48 * z, rx = cx - rw / 2, ry = cy - rh / 2;
  f.rrect(rx, ry, rw, rh, rr, C.grey);
  f.rrect(rx + 2 * z, ry + 3 * z, rw - 4 * z, rh - 4 * z, rr - 2 * z, C.light);
  // the glass and the sky behind it
  const gw = 96 * z, gh = 148 * z, gr = 40 * z, gx = cx - gw / 2, gy = cy - gh / 2;
  const shift = t * 0.018;
  const x0 = Math.max(0, Math.floor(gx)), x1 = Math.min(W, Math.ceil(gx + gw));
  const y0 = Math.max(0, Math.floor(gy)), y1 = Math.min(H, Math.ceil(gy + gh));
  for (let y = y0; y < y1; y++)
    for (let x = x0; x < x1; x++) {
      if (!inRRect(x + 0.5, y + 0.5, gx, gy, gw, gh, gr)) continue;
      const u = (x + 0.5 - gx) / gw, v = (y + 0.5 - gy) / gh;
      let c = v < 0.5 ? (v * 2 > bayer(x, y) ? C.sky : C.blue) : ((v - 0.5) * 2 > bayer(x, y) ? C.pale : C.sky);
      // sun
      const sdx = (u - 0.3) * gw, sdy = (v - 0.24) * gh, sd = Math.hypot(sdx, sdy);
      if (sd < 7 * z) c = C.white; else if (sd < 11 * z) c = C.yellow; else if (sd < 15 * z && bayer(x, y) < 0.35) c = C.yellow;
      // clouds drift past
      for (const [px, py, pr] of PUFFS) {
        let du = ((u + shift - px) % 1.6 + 1.6) % 1.6; if (du > 0.8) du -= 1.6;
        const dd = Math.hypot(du * gw, (v - py) * gh);
        if (dd < pr * gw * 1.4) { c = (v - py) * gh > pr * gw * 0.6 ? C.light : C.white; break; }
      }
      // diagonal reflection on the glass
      const diag = (u * 0.8 + v) * 10;
      if (diag > 3.1 && diag < 3.9 && bayer(x, y) < 0.45) c = C.white;
      f.set(x, y, c);
    }
  // window shade, pulled most of the way up
  const shadeH = 24 * z;
  for (let y = Math.floor(gy); y < Math.ceil(gy + shadeH); y++)
    for (let x = Math.floor(gx); x < Math.ceil(gx + gw); x++)
      if (inRRect(x + 0.5, y + 0.5, gx, gy, gw, gh, gr)) f.set(x, y, (y - gy) % (5 * z) < 1 ? C.light : C.cream);
  f.rect(cx - 8 * z, gy + shadeH - 1, 16 * z, Math.max(1, 3 * z), C.grey);
  if (opts.inner !== false) f.rrectLine(gx, gy, gw, gh, gr, 1, C.dark);
  return { x: bx, y: by, w: bw, h: bh, r: br };
}

function drawCabinWall(f, cx, cy, z) {
  f.clear(C.cream);
  // wall shading: darker towards the floor
  for (let y = 0; y < H; y++) {
    const k = (y - (cy + 280 * z)) / (160 * z);
    if (k > 0) for (let x = 0; x < W; x++) if (k * 0.5 > bayer(x, y)) f.set(x, y, C.light);
  }
  // panel seams between windows
  for (let k = -3; k <= 3; k++) {
    const sx = snap(cx + (k + 0.5) * 200 * z);
    f.rect(sx, 0, 1, H, C.light);
  }
  // overhead bins and seats appear as the camera pulls back
  const binB = cy - 270 * z;
  if (binB > 0) {
    f.rect(0, 0, W, binB, C.light);
    f.rect(0, binB - 3, W, 3, C.grey);
    for (let k = -4; k <= 4; k++) f.rect(snap(cx + k * 200 * z - 1), 0, 2, binB - 3, C.grey);
  }
  const seatT = cy + 330 * z;
  if (seatT < H) {
    for (let k = -3; k <= 3; k++) {
      const sx = cx + k * 200 * z;
      f.rrect(sx - 60 * z, seatT, 120 * z, 400 * z, 24 * z, C.navy);
      f.rrect(sx - 50 * z, seatT + 6 * z, 100 * z, 30 * z, 10 * z, C.white);   // headrest cover
    }
  }
}

function ramp(k) { return RAMP[Math.max(0, Math.min(RAMP.length - 1, Math.floor(k * RAMP.length)))]; }

// ---------------------------------------------------------------- stress diagrams
// Illustrative only: a smooth heuristic that puts high stress at sharp corners and
// spreads it along a curve. It is labelled on screen as not a measured simulation.

function holeSD(px, py, h) {      // signed distance to a rounded-rect hole (negative inside)
  const qx = Math.abs(px - h.cx) - (h.a - h.r), qy = Math.abs(py - h.cy) - (h.b - h.r);
  const ox = Math.max(qx, 0), oy = Math.max(qy, 0);
  return Math.hypot(ox, oy) + Math.min(Math.max(qx, qy), 0) - h.r;
}

function stressAt(px, py, h, amount) {
  const sd = holeSD(px, py, h);
  if (sd < 0) return -1;
  const s = h.unit || 1;
  // where the load has to squeeze past: above and below the hole
  const inX = Math.abs(px - h.cx) < h.a + 4 * s ? 1 : Math.exp(-(((Math.abs(px - h.cx) - h.a) / (10 * s)) ** 2));
  let k = 0.08 + 0.42 * Math.exp(-sd / (16 * s)) * inX;
  // sharp corners concentrate it into a point
  const sharp = clamp(1 - h.r / (12 * s));
  if (sharp > 0) {
    let m = 0;
    for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      const d = Math.hypot(px - (h.cx + sx * h.a), py - (h.cy + sy * h.b));
      m = Math.max(m, Math.exp(-d / (7 * s)));
    }
    k += 0.95 * m * sharp;
  }
  return 0.08 + (k - 0.08) * amount;
}

function flowY(y0, x, h, d) {
  const dy = y0 - h.cy, s = h.unit || 1, M = h.b + 30 * s;
  if (Math.abs(dy) >= M || d <= 0) return y0;
  const sign = dy >= 0 ? 1 : -1;
  const target = h.b + 3 * s + Math.abs(dy) / M * (M - h.b - 3 * s);
  const u = Math.abs(x - h.cx) - h.a;
  const w = u <= 0 ? 1 : Math.exp(-((u / (26 * s)) ** 2));
  return h.cy + sign * lerp(Math.abs(dy), target, w * d);
}

// A riveted metal panel in box b with a hole h (absolute coords), stress lines bent by d.
function drawPanel(f, b, h, t, { d = 1, showHole = true, holeCut = 1, lines = 13, heat = false, glow = 1, flow = true } = {}) {
  f.rect(b.x - 2, b.y - 2, b.w + 4, b.h + 4, C.ink);
  for (let y = b.y; y < b.y + b.h; y++)
    for (let x = b.x; x < b.x + b.w; x++) {
      let c = ((x * 3 + y * 7) % 23 === 0) ? C.light : C.grey;
      if (y < b.y + 3) c = C.light;
      if (heat && showHole) {
        const k = stressAt(x + 0.5, y + 0.5, h, d * glow);
        if (k > 0.25 && (k - 0.25) * 2.2 > bayer(x, y)) c = ramp(k);
      }
      f.set(x, y, c);
    }
  // rivets along the edges
  for (let x = b.x + 6; x < b.x + b.w - 3; x += 10) { f.rect(x, b.y + 4, 2, 2, C.dark); f.rect(x, b.y + b.h - 6, 2, 2, C.dark); }
  for (let y = b.y + 14; y < b.y + b.h - 8; y += 10) { f.rect(b.x + 4, y, 2, 2, C.dark); f.rect(b.x + b.w - 6, y, 2, 2, C.dark); }
  // stress lines
  const spacing = b.h / (lines + 1);
  for (let i = 1; i <= lines; i++) {
    const y0 = b.y + i * spacing + 0.37;
    let prev = null;
    for (let x = b.x + 8; x < b.x + b.w - 8; x++) {
      const y = flowY(y0, x + 0.5, h, showHole ? d : 0);
      const k = showHole ? stressAt(x + 0.5, y, h, d * glow) : 0.08;
      if (k < 0) { prev = null; continue; }
      let c = ramp(Math.max(0.05, k));
      if (flow && ((x - t * 26 + i * 5) % 14 + 14) % 14 < 3) c = c === C.blue ? C.pale : C.white;
      if (prev) f.line(x - 1, prev, x, y, c); else f.set(x, y, c);
      prev = y;
    }
  }
  // the hole itself (cut progressively when holeCut < 1)
  if (showHole && holeCut > 0) {
    const hx = h.cx - h.a, hy = h.cy - h.b;
    if (holeCut >= 1) {
      f.rrect(hx, hy, 2 * h.a, 2 * h.b, h.r, C.ink);
      f.rrectLine(hx - 1, hy - 1, 2 * h.a + 2, 2 * h.b + 2, h.r + 1, 1, C.dark);
    } else {
      const n = 120;
      for (let i = 0; i < n * holeCut; i++) {
        const [px, py] = rrectPoint(hx, hy, 2 * h.a, 2 * h.b, h.r, i / n);
        f.rect(Math.round(px) - 1, Math.round(py) - 1, 2, 2, C.yellow);
      }
      const [px, py] = rrectPoint(hx, hy, 2 * h.a, 2 * h.b, h.r, holeCut);
      f.disc(px, py, 3, C.white);
    }
  }
}

function legend(f, x, y) {
  f.text('LOW', x, y, C.white, { outline: C.ink });
  for (let i = 0; i < RAMP.length; i++) f.rect(x + 22 + i * 8, y, 8, 7, RAMP[i]);
  f.frame(x + 21, y - 1, RAMP.length * 8 + 2, 9, C.ink);
  f.text('HIGH', x + 26 + RAMP.length * 8, y, C.white, { outline: C.ink });
}

function illustrative(f, y = 44) {
  f.tag('ILLUSTRATIVE, NOT A SIMULATION', W / 2, y, { bg: C.white, fg: C.ink });
}

function popTag(f, str, x, y, t, t0, opts = {}) {
  if (t < t0) return;
  const k = easeOut(span(t, t0, t0 + 0.18));
  if (k < 1 && bayer(1, 1) > k) return;   // one-frame blink-in
  f.tag(str, x, y, opts);
}

function arrow(f, x0, y0, x1, y1, c, head = 4) {
  f.thick(x0, y0, x1, y1, c, 2);
  const a = Math.atan2(y1 - y0, x1 - x0);
  f.poly([[x1 + Math.cos(a) * 2, y1 + Math.sin(a) * 2],
          [x1 - Math.cos(a) * head + Math.cos(a + Math.PI / 2) * head, y1 - Math.sin(a) * head + Math.sin(a + Math.PI / 2) * head],
          [x1 - Math.cos(a) * head - Math.cos(a + Math.PI / 2) * head, y1 - Math.sin(a) * head - Math.sin(a + Math.PI / 2) * head]], c);
}

// ---------------------------------------------------------------- the aircraft (generic, unbranded)

function drawPlane(f, x, y, s) {
  const P = pts => pts.map(([u, v]) => [x + u * s, y + v * s]);
  f.poly(P([[-74, -13], [-104, -52], [-92, -52], [-56, -13]]), C.light);          // fin
  f.poly(P([[-72, -12], [-112, -9], [-112, -4], [-72, 12]]), C.white);            // tail cone
  f.poly(P([[-98, -6], [-122, -2], [-94, -1]]), C.light);                         // stabiliser
  f.rrect(x - 84 * s, y - 13 * s, 182 * s, 26 * s, 13 * s, C.white);              // fuselage
  for (let yy = Math.floor(y + 6 * s); yy < y + 13 * s; yy++)
    for (let xx = Math.floor(x - 110 * s); xx < x + 98 * s; xx++)
      if (f.get(xx, yy) === C.white && ((yy - y - 6 * s) / (7 * s)) * 0.8 > bayer(xx, yy)) f.set(xx, yy, C.light);
  f.rect(x - 96 * s, y + 1 * s, 192 * s, Math.max(1, 2 * s), C.teal);             // plain stripe
  for (let u = -66; u <= 70; u += 7) f.rrect(x + u * s, y - 6 * s, 3 * s, 4 * s, 1.4 * s, C.navy); // round windows
  f.poly(P([[80, -8], [89, -8], [94, -3], [80, -3]]), C.navy);                    // cockpit glass
  f.poly(P([[-12, 4], [24, 4], [-26, 17], [-42, 17]]), C.grey);                   // wing
  f.rrect(x - 6 * s, y + 11 * s, 30 * s, 11 * s, 5 * s, C.light);                 // engine
  f.ellipse(x + 23 * s, y + 16.5 * s, 2 * s, 4.5 * s, C.dark);
}

// ---------------------------------------------------------------- scenes

const AIR_IN = (() => { const r = rng(11), o = []; for (let i = 0; i < 110; i++) { const a = r() * 6.283, d = Math.sqrt(r()); o.push([a, d, r() * 6.283]); } return o; })();
const AIR_OUT = (() => { const r = rng(12), o = []; for (let i = 0; i < 16; i++) o.push([r() * W, 40 + r() * 270, r() * 6.283]); return o; })();

export const SCENES = {
  window_open(f, t, T) {
    const c = T.cues;
    const pull = ease(span(t, c.pull, c.atHeight + 0.15));
    const z = lerp(1, 0.36, pull);
    const cx = 135, cy = lerp(170 + Math.round(Math.sin(t * 0.8)), 150, pull);
    drawCabinWall(f, cx, cy, z);
    for (let k = -3; k <= 3; k++) {
      const wx = cx + k * 200 * z;
      if (wx + 70 * z < 0 || wx - 70 * z > W) continue;
      drawWindow(f, wx, cy, z, t);
    }
    // the outline is traced as the narration names each part
    const box = { x: cx - 66 * z, y: cy - 92 * z, w: 132 * z, h: 184 * z, r: 58 * z };
    if (t >= c.trace && pull < 0.05) {
      const u = easeOut(span(t, c.trace, c.traceEnd));
      const fade = 1 - span(t, c.why + 0.6, c.pull);
      for (let i = 0; i <= 140 * u; i++) {
        const [px, py] = rrectPoint(box.x - 2, box.y - 2, box.w + 4, box.h + 4, box.r + 2, i / 140);
        if (fade > bayer(Math.round(px), Math.round(py))) f.rect(Math.round(px) - 1, Math.round(py) - 1, 3, 3, C.yellow);
      }
      if (u < 1) { const [px, py] = rrectPoint(box.x - 2, box.y - 2, box.w + 4, box.h + 4, box.r + 2, u); f.disc(px, py, 4, C.white); }
    }
    if (t >= c.why && pull < 0.3) {
      const s = t < c.why + 0.07 ? 3 : t < c.why + 0.14 ? 4 : 5;
      f.text('?', 214, 64 - (s - 5) * 3, C.yellow, { s, outline: C.ink });
    }
    if (pull > 0.4) popTag(f, 'THE CABIN', W / 2, 44, t, c.pull + 0.35, { bg: C.white });
  },

  exterior(f, t, T) {
    const c = T.cues;
    f.vgrad(0, 150, C.navy, C.blue);
    f.vgrad(150, 290, C.blue, C.sky);
    f.rect(0, 290, W, H - 290, C.sky);
    // cloud deck far below, scrolling
    const r = rng(5);
    for (let layer = 0; layer < 2; layer++) {
      const speed = layer ? 55 : 30, y = layer ? 330 : 296;
      for (let i = 0; i < 14; i++) {
        const base = r() * 400, rad = (layer ? 26 : 12) + r() * 10;
        const x = ((base - t * speed) % 400 + 400) % 400 - 60;
        f.disc(x, y + r() * 10, rad, layer ? C.white : C.pale);
      }
      if (layer) f.rect(0, 340, W, H - 340, C.white);
    }
    // thin air outside: a few slow particles
    for (const [x0, y0, ph] of AIR_OUT) {
      const x = ((x0 - t * 22) % W + W) % W, y = y0 + Math.sin(t + ph) * 3;
      f.rect(snap(x), snap(y), 2, 2, C.pale);
    }
    drawPlane(f, 140, snap(176 + Math.sin(t * 1.3) * 1.5), 1);
    popTag(f, 'CRUISING HEIGHT', W / 2, 44, t, c.atHeight + 0.1, { bg: C.white });
    if (t >= c.thin) {
      popTag(f, 'OUTSIDE: THIN AIR', W / 2, 236, t, c.thin, { bg: C.pale });
      for (const [x0, y0] of AIR_OUT.slice(0, 5)) {
        const x = ((x0 - t * 22) % W + W) % W, y = y0 + Math.sin(t + 1) * 3;
        if (y < 140 || y > 215) f.ring(x + 1, y + 1, 5, 1, C.yellow);
      }
    }
  },

  xsection(f, t, T) {
    const c = T.cues;
    f.clear(C.navy);
    for (const [x0, y0, ph] of AIR_OUT) f.rect(snap(x0 + Math.sin(t * 0.7 + ph) * 4), snap(y0 + Math.cos(t * 0.5 + ph) * 4), 2, 2, C.blue);
    const cx = 135, cy = 175;
    const fill = ease(span(t, c.pumped - 0.2, c.pumped + 0.8));
    const swell = t >= c.balloon ? 4 * ease(span(t, c.balloon, c.balloon + 0.4)) * (0.75 + 0.25 * Math.sin((t - c.balloon) * 4)) : 0;
    const R = 80 + swell;
    f.disc(cx, cy, R - 6, C.blue);
    // cabin air: dense particles, more of them as it fills
    for (let i = 0; i < AIR_IN.length * (0.15 + 0.85 * fill); i++) {
      const [a, d, ph] = AIR_IN[i];
      const rr = (R - 12) * d, x = cx + Math.cos(a + t * 0.15) * rr + Math.sin(t * 3 + ph) * 1.2, y = cy + Math.sin(a + t * 0.15) * rr + Math.cos(t * 3 + ph) * 1.2;
      f.rect(snap(x), snap(y), 2, 2, C.white);
    }
    // cabin floor and seats in section
    f.rect(cx - 66, cy + 34, 132, 3, C.grey);
    for (const sx of [-48, -24, 12, 36]) { f.rect(cx + sx, cy + 14, 10, 20, C.navy); f.rect(cx + sx, cy + 10, 10, 5, C.white); }
    f.ring(cx, cy, R, 6, C.light);
    f.ring(cx, cy, R, 2, C.white);
    for (let i = 0; i < 24; i++) { const a = i / 24 * 6.283; f.rect(snap(cx + Math.cos(a) * (R - 3)), snap(cy + Math.sin(a) * (R - 3)), 1, 1, C.dark); }
    // pressure arrows pushing outward
    if (t >= c.pushing) {
      const k = easeOut(span(t, c.pushing, c.pushing + 0.5));
      const beat = Math.sin((t - c.pushing) * 5) * 2;
      for (let i = 0; i < 12; i++) {
        const a = i / 12 * 6.283 + 0.26;
        const r0 = R + 6, r1 = R + 6 + (12 + beat) * k;
        arrow(f, cx + Math.cos(a) * r0, cy + Math.sin(a) * r0, cx + Math.cos(a) * r1, cy + Math.sin(a) * r1, C.orange, 4);
      }
    }
    popTag(f, 'CABIN AIR', cx, cy - 30, t, c.pumped, { bg: C.pale });
    popTag(f, 'THIN AIR', 44, 284, t, c.pumped + 0.4, { bg: C.blue, fg: C.white });
    popTag(f, 'AIR PUSHES OUT', W / 2, 44, t, c.pushing, { bg: C.orange });
    if (t >= c.balloon) f.text('SIZE CHANGE EXAGGERATED', W / 2, 300, C.light, { align: 'c' });
  },

  breathe(f, t, T) {
    const c = T.cues;
    f.vgrad(0, 260, C.navy, C.blue);
    f.rect(0, 260, W, H - 260, C.blue);
    // mini flight path: one flight = one pressure cycle
    const up = span(t, c.flight1, c.landing), down = span(t, c.landing, c.thousands);
    let swell;
    if (t < c.thousands) swell = ease(span(t, c.flight1, c.flight1 + 1.0)) * (1 - ease(span(t, c.landing, c.landing + 1.0)));
    else { const ph = (t - c.thousands) * lerp(1.2, 3.0, span(t, c.thousands, c.thousands + 2)); swell = 0.5 - 0.5 * Math.cos(ph * 6.283); }
    // flight path arc
    const px0 = 40, px1 = 230, py = 120;
    for (let x = px0; x <= px1; x += 3) {
      const u = (x - px0) / (px1 - px0), y = py - Math.sin(u * Math.PI) * 50;
      f.rect(x, snap(y), 1, 1, C.grey);
    }
    f.rect(px0 - 10, py + 2, 20, 2, C.light); f.rect(px1 - 10, py + 2, 20, 2, C.light);
    if (t < c.thousands) {
      const u = t < c.landing ? up * 0.5 : 0.5 + down * 0.5;
      const x = lerp(px0, px1, u), y = py - Math.sin(u * Math.PI) * 50;
      f.rect(snap(x) - 4, snap(y) - 1, 9, 3, C.white); f.rect(snap(x) - 3, snap(y) - 3, 2, 2, C.white);
    } else {
      const ph = ((t - c.thousands) * 2.4) % 1, x = lerp(px0, px1, ph), y = py - Math.sin(ph * Math.PI) * 50;
      f.rect(snap(x) - 4, snap(y) - 1, 9, 3, C.white);
    }
    // the fuselage, breathing (exaggerated)
    const cx = 135, cy = 215, L = 228, h0 = 40, hh = h0 + swell * 10;
    f.rrect(cx - L / 2, cy - hh / 2, L, hh, hh / 2, C.white);
    f.rrectLine(cx - L / 2, cy - hh / 2, L, hh, hh / 2, 2, swell > 0.5 ? C.orange : C.light);
    for (let u = -96; u <= 96; u += 9) f.rrect(cx + u, cy - 6, 4, 6, 2, C.navy);
    if (swell > 0.15) for (let u = -80; u <= 80; u += 32) {
      arrow(f, cx + u, cy - hh / 2 - 3, cx + u, cy - hh / 2 - 3 - 8 * swell, C.orange, 3);
      arrow(f, cx + u, cy + hh / 2 + 3, cx + u, cy + hh / 2 + 3 + 8 * swell, C.orange, 3);
    }
    f.text('STRETCH EXAGGERATED', W / 2, 262, C.light, { align: 'c' });
    if (t < c.landing) popTag(f, 'TAKEOFF: STRETCH', W / 2, 44, t, c.stretches - 0.2, { bg: C.orange });
    else if (t < c.thousands) popTag(f, 'LANDING: RELAX', W / 2, 44, t, c.landing, { bg: C.pale });
    else {
      f.tag('1 FLIGHT = 1 CYCLE', W / 2, 44, { bg: C.yellow });
      const n = Math.floor(Math.pow(10, lerp(0.3, 3.7, ease(span(t, c.thousands, c.thousands + 2.6)))));
      f.tag('FLIGHTS ' + n.toLocaleString('en-US'), W / 2, 280, { bg: C.white, s: 2 });
    }
  },

  panel(f, t, T) {
    const c = T.cues;
    f.clear(C.navy);
    const b = { x: 30, y: 72, w: 210, h: 220 };
    const h = { cx: 135, cy: 182, a: 34, b: 42, r: 0 };
    const cut = span(t, c.cut, c.cut + 0.9);
    const d = ease(span(t, c.stress + 0.2, c.around + 0.5));
    drawPanel(f, b, h, t, { d, showHole: cut > 0, holeCut: cut, glow: 1 });
    // load arrows: the skin is being stretched
    for (const y of [120, 182, 244]) { arrow(f, 24, y, 9, y, C.orange, 4); arrow(f, 246, y, 261, y, C.orange, 4); }
    illustrative(f);
    popTag(f, 'METAL SKIN', W / 2, 58, t, T.scenes.find(s => s.id === 'panel').start + 0.3, { bg: C.light });
    if (t >= c.stress) f.text('STRESS FLOW', W / 2, 298, C.pale, { align: 'c' });
    if (t >= c.around + 0.3) legend(f, 72, 306);
  },

  compare(f, t, T) {
    const c = T.cues;
    f.clear(C.navy);
    const top = { x: 30, y: 60, w: 210, h: 116 }, bot = { x: 30, y: 192, w: 210, h: 116 };
    const hs = { cx: 135, cy: 118, a: 26, b: 30, r: 0 }, hr = { cx: 135, cy: 250, a: 26, b: 30, r: 22 };
    const pulse = 0.85 + 0.15 * Math.sin(t * 8);
    drawPanel(f, top, hs, t, { d: 1, lines: 9, heat: true, glow: t >= c.sharp ? pulse : 0.9 });
    drawPanel(f, bot, hr, t, { d: 1, lines: 9, heat: true });
    const focusTop = t >= c.sharp - 0.1 && t < c.curve - 0.1, focusBot = t >= c.curve - 0.1 && t < c.evenly + 0.4;
    if (focusBot) f.dither(top.x - 2, top.y - 2, top.w + 4, top.h + 4, C.ink, 0.55);
    if (focusTop) f.dither(bot.x - 2, bot.y - 2, bot.w + 4, bot.h + 4, C.ink, 0.55);
    f.tag('SHARP', 34, top.y + 4, { bg: C.white, align: 'l' });
    f.tag('ROUNDED', 34, bot.y + 4, { bg: C.white, align: 'l' });
    illustrative(f);
    if (focusTop || t >= c.evenly + 0.4) {
      f.ring(hs.cx + hs.a, hs.cy + hs.b, 9 + Math.sin(t * 8) * 1.5, 1, C.yellow);
      popTag(f, 'PILES UP', 206, top.y + top.h - 15, t, c.point - 0.1, { bg: C.red, fg: C.white });
    }
    if (focusBot || t >= c.evenly + 0.4) popTag(f, 'SPREADS OUT', 196, bot.y + bot.h - 15, t, c.curve + 0.2, { bg: C.yellow });
  },

  crack(f, t, T) {
    const c = T.cues;
    const s0 = T.scenes.find(s => s.id === 'crack');
    // push in on the sharp corner of the hole
    const zoom = lerp(2.2, 3.4, ease(span(t, s0.start, s0.start + 2.2)));
    const fx = 150, fy = 150;   // screen position of the corner
    const h = { cx: fx - 30 * zoom, cy: fy - 36 * zoom, a: 30 * zoom, b: 36 * zoom, r: 0, unit: zoom };
    drawPanel(f, { x: 0, y: 30, w: W, h: 285 }, h, t, { d: 1, lines: 11, heat: true, glow: 0.8 + 0.2 * Math.sin(t * 6) });
    illustrative(f, 40);
    popTag(f, 'STRESS HOTSPOT', 186, 104, t, c.trouble - 0.2, { bg: C.red, fg: C.white });
    // the crack grows a little with every cycle (enlarged)
    if (t >= c.crack) {
      const steps = 9, tEnd = s0.end - 0.5;
      const k = Math.min(steps, 1 + Math.floor((t - c.crack) / ((tEnd - c.crack) / steps)));
      const r = rng(21);
      let x = fx, y = fy;
      for (let i = 0; i < k * 2; i++) {
        const nx = x + 2 + r() * 2.5, ny = y + 2 + (r() - 0.35) * 4;
        f.thick(x, y, nx, ny, C.ink, 2); f.line(x + 1, y, nx + 1, ny, C.dark);
        x = nx; y = ny;
      }
      const sinceStep = ((t - c.crack) % ((tEnd - c.crack) / steps));
      if (sinceStep < 0.18) f.ring(x, y, 4 + sinceStep * 40, 1, C.yellow);
      popTag(f, 'TINY CRACK (ENLARGED)', 130, 240, t, c.crack + 0.1, { bg: C.white });
      if (t >= c.grows) {
        f.tag('CYCLE ' + k, 72, 266, { bg: C.yellow, s: 2 });
      }
    }
  },

  blueprint(f, t, T) {
    const c = T.cues;
    f.clear(C.blue);
    for (let x = 0; x < W; x += 15) for (let y = 30; y < 316; y += 3) f.set(x, y, C.sky);
    for (let y = 30; y < 316; y += 15) for (let x = 0; x < W; x += 3) f.set(x, y, C.sky);
    // a generic early-jet fuselage section, drawn in outline (not any real drawing)
    const x0 = 22, y0 = 112, w = 226, hh = 96;
    f.frame(x0, y0, w, hh, C.white, 2);
    f.rect(x0, y0 + hh - 22, w, 1, C.pale);
    const wins = [];
    for (let i = 0; i < 5; i++) { const wx = x0 + 16 + i * 42, wy = y0 + 30; wins.push([wx, wy]); f.frame(wx, wy, 22, 22, C.white, 1); }
    f.frame(x0 + 96, y0 - 1, 30, 10, C.white, 1);  // a small cutout in the roof
    for (let x = x0 + 4; x < x0 + w - 2; x += 6) { f.set(x, y0 + 4, C.pale); f.set(x, y0 + hh - 5, C.pale); }
    f.text('FUSELAGE SECTION, ILLUSTRATION', W / 2, y0 - 14, C.pale, { align: 'c' });
    popTag(f, 'LESSON LEARNED', W / 2, 44, t, T.scenes.find(s => s.id === 'blueprint').start + 0.2, { bg: C.white });
    if (t >= c.fifties) {
      const k = t < c.fifties + 0.08 ? 3 : 2;
      f.tag('1950s INVESTIGATION', W / 2, 70, { bg: C.yellow, s: k === 3 ? 2 : 1 });
    }
    // magnifier slides to a cutout corner and shows the fatigue crack
    if (t >= c.traced - 0.3) {
      const [wx, wy] = wins[2];
      const tx = wx + 22, ty = wy + 22;
      const m = ease(span(t, c.traced - 0.3, c.corners));
      const mx = lerp(40, tx + 40, m), my = lerp(260, ty + 46, m);
      f.thick(mx + 24, my + 24, mx + 40, my + 40, C.dark, 6);
      f.disc(mx, my, 32, C.navy);
      // inside the lens: the corner, enlarged, with a crack
      const lx = mx - 8, ly = my - 10;
      for (let y = -31; y <= 31; y++) for (let x = -31; x <= 31; x++) {
        if (x * x + y * y > 31 * 31) continue;
        const px = mx + x, py = my + y;
        if (px > lx && py > ly) continue;
        if (px <= lx && py <= ly) f.set(px, py, C.ink);
      }
      f.rect(lx - 31, ly, 31, 3, C.white); f.rect(lx, ly - 31, 3, 34, C.white);
      if (t >= c.corners) {
        const r = rng(3); let x = lx + 1, y = ly + 1;
        const n = Math.floor(lerp(1, 6, span(t, c.corners, c.corners + 1)));
        for (let i = 0; i < n; i++) { const nx = x + 3 + r() * 3, ny = y + 3 + r() * 3; f.thick(x + 2, y + 2, nx + 2, ny + 2, C.red, 2); x = nx; y = ny; }
      }
      f.ring(mx, my, 34, 3, C.light);
      if (t >= c.corners) popTag(f, 'CRACKS AT CUTOUT CORNERS', W / 2, 286, t, c.corners, { bg: C.red, fg: C.white });
    }
  },

  window_end(f, t, T) {
    const c = T.cues;
    const s0 = T.scenes.find(s => s.id === 'window_end');
    const z = lerp(0.9, 1, ease(span(t, s0.start, s0.start + 1.2)));
    const cx = 135, cy = 170 + Math.round(Math.sin(t * 0.8));
    drawCabinWall(f, cx, cy, z);
    // stress flowing smoothly around the curve, drawn on the wall around the window
    const show = ease(span(t, c.decoration, c.decoration + 0.6)) * (1 - ease(span(t, c.fly, c.fly + 0.6)));
    if (show > 0) {
      const h = { cx, cy, a: 66 * z, b: 92 * z, r: 58 * z, unit: 1.4 };
      for (let i = 1; i <= 18; i++) {
        const y0 = 40 + i * 14 + 0.37;
        let prev = null;
        for (let x = 4; x < W - 4; x++) {
          const y = flowY(y0, x + 0.5, h, 1);
          const k = stressAt(x + 0.5, y, h, 1);
          if (k < 0 || y > CAPTION_TOP - 8 || y < 30) { prev = null; continue; }
          let col = ramp(Math.max(0.05, k));
          if (((x - t * 26 + i * 5) % 14 + 14) % 14 < 3) col = C.white;
          if (show > bayer(x, Math.round(y))) { if (prev !== null) f.line(x - 1, prev, x, y, col); else f.set(x, y, col); }
          prev = y;
        }
      }
    }
    const box = drawWindow(f, cx, cy, z, t);
    if (show > 0.5) popTag(f, 'THE CURVE SPREADS STRESS', W / 2, 44, t, c.handles, { bg: C.yellow });
    // a fingertip follows the curve
    if (t >= c.follow - 0.2) {
      const u = easeOut(span(t, c.follow, c.finger + 0.3));
      const P = (k) => rrectPoint(box.x - 3, box.y - 3, box.w + 6, box.h + 6, box.r + 3, 0.62 + k);
      for (let i = 0; i <= 140 * u; i++) { const [px, py] = P(i / 140); f.rect(Math.round(px) - 1, Math.round(py) - 1, 3, 3, C.yellow); }
      const [fx, fy] = P(u);
      // fingertip: a simple original hand shape pointing at the outline
      f.thick(fx + 3, fy + 3, fx + 30, fy + 30, C.skin, 9);
      f.disc(fx + 2, fy + 2, 5, C.skin);
      f.rect(Math.round(fx), Math.round(fy), 3, 3, C.cream);
      f.thick(fx + 22, fy + 30, fx + 44, fy + 52, C.skin, 14);
    }
  },
};

// ---------------------------------------------------------------- captions

export function drawCaptions(f, t, T) {
  const cap = T.captions.find(k => t >= k.start - 0.04 && t < k.hold);
  if (!cap) return;
  const s = 2, adv = 6 * s, space = adv;
  const widths = cap.words.map(w => textWidth(w.text.toUpperCase().replace('1950S', '1950s'), s));
  const total = widths.reduce((a, b) => a + b, 0) + space * (cap.words.length - 1);
  let x = Math.round(W / 2 - total / 2);
  const y = CAPTION_TOP + 6;
  // a dark band behind the text keeps it readable over any scene
  f.dither(x - 6, y - 5, total + 12, 7 * s + 10, C.ink, 0.62);
  cap.words.forEach((w, i) => {
    const active = t >= w.start - 0.04 && (i === cap.words.length - 1 || t < cap.words[i + 1].start - 0.04);
    const str = w.text.toUpperCase().replace('1950S', '1950s');
    f.text(str, x, y, active ? C.yellow : C.white, { s, outline: C.ink });
    x += widths[i] + space;
  });
}

// ---------------------------------------------------------------- frame assembly

const A = new Frame(), B = new Frame();

export function renderFrame(out, t, T) {
  const sc = T.scenes;
  let i = sc.findIndex(s => t >= s.start && t < s.end);
  if (i < 0) i = t < sc[0].start ? 0 : sc.length - 1;
  const half = T.transition / 2;
  // dithered cut: the next scene appears through a Bayer pattern around each boundary
  let mix = null;
  if (i + 1 < sc.length && t > sc[i].end - half) mix = [i, i + 1, (t - (sc[i].end - half)) / T.transition];
  else if (i > 0 && t < sc[i].start + half) mix = [i - 1, i, (t - (sc[i].start - half)) / T.transition];
  if (mix) {
    SCENES[sc[mix[0]].id](A, t, T);
    SCENES[sc[mix[1]].id](B, t, T);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const p = mix[2] > bayer(x >> 1, y >> 1) ? B : A;
      out.px[y * W + x] = p.px[y * W + x];
    }
  } else SCENES[sc[i].id](out, t, T);
  drawCaptions(out, t, T);
}
