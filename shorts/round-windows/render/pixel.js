// Tiny deterministic pixel rasterizer. Everything is drawn into a 270 x 480 indexed
// framebuffer with integer pixel operations only (no anti-aliasing), so the film keeps a
// crisp pixel grid when it is scaled up 4x with nearest-neighbor filtering.
// Runs unchanged in Node (render.mjs) and in a browser (preview.html).

import { GLYPHS } from './font.js';

export const W = 270, H = 480;

// One limited palette for the whole film (index -> RGB).
export const PAL = [
  [13, 16, 32],     // 0 ink
  [28, 37, 65],     // 1 navy
  [46, 79, 134],    // 2 blue
  [76, 139, 208],   // 3 sky
  [168, 220, 242],  // 4 pale
  [246, 242, 230],  // 5 white
  [207, 200, 182],  // 6 light
  [139, 134, 118],  // 7 grey
  [77, 74, 68],     // 8 dark
  [255, 209, 77],   // 9 yellow
  [255, 140, 66],   // 10 orange
  [229, 65, 59],    // 11 red
  [69, 179, 127],   // 12 green
  [42, 138, 140],   // 13 teal
  [232, 217, 176],  // 14 cream
  [224, 167, 125],  // 15 skin
];
export const C = {
  ink: 0, navy: 1, blue: 2, sky: 3, pale: 4, white: 5, light: 6, grey: 7, dark: 8,
  yellow: 9, orange: 10, red: 11, green: 12, teal: 13, cream: 14, skin: 15,
};
// Stress colour ramp used by every diagram: low -> high.
export const RAMP = [C.blue, C.teal, C.green, C.yellow, C.orange, C.red];

const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
export const bayer = (x, y) => (BAYER[(y & 3) * 4 + (x & 3)] + 0.5) / 16;

export class Frame {
  constructor() { this.px = new Uint8Array(W * H); }
  clear(c) { this.px.fill(c); }
  set(x, y, c) {
    x |= 0; y |= 0;
    if (x >= 0 && y >= 0 && x < W && y < H) this.px[y * W + x] = c;
  }
  get(x, y) { return (x >= 0 && y >= 0 && x < W && y < H) ? this.px[y * W + x] : -1; }
  rect(x, y, w, h, c) {
    const x0 = Math.max(0, Math.round(x)), y0 = Math.max(0, Math.round(y));
    const x1 = Math.min(W, Math.round(x + w)), y1 = Math.min(H, Math.round(y + h));
    for (let j = y0; j < y1; j++) this.px.fill(c, j * W + x0, j * W + Math.max(x0, x1));
  }
  frame(x, y, w, h, c, t = 1) {
    this.rect(x, y, w, t, c); this.rect(x, y + h - t, w, t, c);
    this.rect(x, y, t, h, c); this.rect(x + w - t, y, t, h, c);
  }
  // Vertical two-colour dithered gradient between rows y0..y1 (f = 0 at y0, 1 at y1).
  vgrad(y0, y1, cA, cB, x0 = 0, x1 = W) {
    for (let y = Math.max(0, y0 | 0); y < Math.min(H, y1); y++) {
      const f = (y - y0) / Math.max(1, y1 - y0);
      for (let x = x0; x < x1; x++) this.set(x, y, f > bayer(x, y) ? cB : cA);
    }
  }
  line(x0, y0, x1, y1, c) {
    x0 = Math.round(x0); y0 = Math.round(y0); x1 = Math.round(x1); y1 = Math.round(y1);
    const dx = Math.abs(x1 - x0), dy = -Math.abs(y1 - y0);
    const sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1;
    let err = dx + dy;
    for (;;) {
      this.set(x0, y0, c);
      if (x0 === x1 && y0 === y1) break;
      const e2 = 2 * err;
      if (e2 >= dy) { err += dy; x0 += sx; }
      if (e2 <= dx) { err += dx; y0 += sy; }
    }
  }
  thick(x0, y0, x1, y1, c, w = 2) {
    const n = Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0)));
    for (let i = 0; i <= n; i++) {
      const x = x0 + (x1 - x0) * i / n, y = y0 + (y1 - y0) * i / n;
      this.rect(Math.round(x - w / 2), Math.round(y - w / 2), w, w, c);
    }
  }
  disc(cx, cy, r, c) {
    const rr = r * r;
    for (let y = Math.floor(cy - r); y <= Math.ceil(cy + r); y++)
      for (let x = Math.floor(cx - r); x <= Math.ceil(cx + r); x++) {
        const dx = x + 0.5 - cx, dy = y + 0.5 - cy;
        if (dx * dx + dy * dy <= rr) this.set(x, y, c);
      }
  }
  ring(cx, cy, r, w, c) {
    const ro = r * r, ri = (r - w) * (r - w);
    for (let y = Math.floor(cy - r); y <= Math.ceil(cy + r); y++)
      for (let x = Math.floor(cx - r); x <= Math.ceil(cx + r); x++) {
        const dx = x + 0.5 - cx, dy = y + 0.5 - cy, d = dx * dx + dy * dy;
        if (d <= ro && d > ri) this.set(x, y, c);
      }
  }
  ellipse(cx, cy, rx, ry, c) {
    for (let y = Math.floor(cy - ry); y <= Math.ceil(cy + ry); y++)
      for (let x = Math.floor(cx - rx); x <= Math.ceil(cx + rx); x++) {
        const dx = (x + 0.5 - cx) / rx, dy = (y + 0.5 - cy) / ry;
        if (dx * dx + dy * dy <= 1) this.set(x, y, c);
      }
  }
  // Filled rounded rectangle (r = corner radius; 0 gives sharp corners).
  rrect(x, y, w, h, r, c) {
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    for (let j = Math.floor(y); j < Math.ceil(y + h); j++)
      for (let i = Math.floor(x); i < Math.ceil(x + w); i++)
        if (inRRect(i + 0.5, j + 0.5, x, y, w, h, r)) this.set(i, j, c);
  }
  // Rounded-rectangle outline of thickness t.
  rrectLine(x, y, w, h, r, t, c) {
    for (let j = Math.floor(y); j < Math.ceil(y + h); j++)
      for (let i = Math.floor(x); i < Math.ceil(x + w); i++) {
        const px = i + 0.5, py = j + 0.5;
        if (inRRect(px, py, x, y, w, h, r) &&
            !inRRect(px, py, x + t, y + t, w - 2 * t, h - 2 * t, Math.max(0, r - t))) this.set(i, j, c);
      }
  }
  poly(pts, c) {   // even-odd scanline fill
    let y0 = Infinity, y1 = -Infinity;
    for (const [, y] of pts) { y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
    for (let y = Math.floor(y0); y <= Math.ceil(y1); y++) {
      const py = y + 0.5, xs = [];
      for (let i = 0; i < pts.length; i++) {
        const [ax, ay] = pts[i], [bx, by] = pts[(i + 1) % pts.length];
        if ((ay <= py && by > py) || (by <= py && ay > py)) xs.push(ax + (py - ay) / (by - ay) * (bx - ax));
      }
      xs.sort((a, b) => a - b);
      for (let k = 0; k + 1 < xs.length; k += 2)
        for (let x = Math.round(xs[k]); x < Math.round(xs[k + 1]); x++) this.set(x, y, c);
    }
  }
  // Dithered fill of a rectangle at a coverage between 0 and 1 (fades, shadows).
  dither(x, y, w, h, c, cover) {
    for (let j = Math.max(0, y | 0); j < Math.min(H, y + h); j++)
      for (let i = Math.max(0, x | 0); i < Math.min(W, x + w); i++)
        if (cover > bayer(i, j)) this.px[j * W + i] = c;
  }
  // Pixel text. s = scale. align: 'l' | 'c' | 'r'. outline: palette index or -1.
  text(str, x, y, c, { s = 1, align = 'l', outline = -1, shadow = -1 } = {}) {
    const adv = 6 * s, width = textWidth(str, s);
    let cx = align === 'c' ? Math.round(x - width / 2) : align === 'r' ? Math.round(x - width) : Math.round(x);
    const draw = (ox, oy, col) => {
      let px = cx;
      for (const ch of str) {
        const g = GLYPHS[ch] || GLYPHS[ch.toUpperCase()] || GLYPHS['?'];
        for (let r = 0; r < 7; r++)
          for (let k = 0; k < 5; k++)
            if (g[r][k] === '#') this.rect(px + k * s + ox, y + r * s + oy, s, s, col);
        px += adv;
      }
    };
    if (outline >= 0) for (const [ox, oy] of [[-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]])
      draw(ox * Math.max(1, s / 2 | 0), oy * Math.max(1, s / 2 | 0), outline);
    if (shadow >= 0) draw(s, s, shadow);
    draw(0, 0, c);
    return width;
  }
  // Short label in a box.
  tag(str, x, y, { fg = C.ink, bg = C.yellow, s = 1, align = 'c', pad = 2 } = {}) {
    const w = textWidth(str, s) + pad * 2, h = 7 * s + pad * 2;
    const bx = align === 'c' ? Math.round(x - w / 2) : align === 'r' ? Math.round(x - w) : Math.round(x);
    this.rect(bx - 1, y - 1, w + 2, h + 2, C.ink);
    this.rect(bx, y, w, h, bg);
    this.text(str, bx + pad, y + pad, fg, { s });
    return { x: bx, y, w, h };
  }
  copy(other) { this.px.set(other.px); }
  toRGBA(out) {
    for (let i = 0, j = 0; i < this.px.length; i++, j += 4) {
      const p = PAL[this.px[i]];
      out[j] = p[0]; out[j + 1] = p[1]; out[j + 2] = p[2]; out[j + 3] = 255;
    }
    return out;
  }
}

export function inRRect(px, py, x, y, w, h, r) {
  if (px < x || py < y || px > x + w || py > y + h) return false;
  if (r <= 0) return true;
  const cx = Math.min(Math.max(px, x + r), x + w - r), cy = Math.min(Math.max(py, y + r), y + h - r);
  const dx = px - cx, dy = py - cy;
  return dx * dx + dy * dy <= r * r;
}

export function textWidth(str, s = 1) { return Math.max(0, [...str].length * 6 * s - s); }

// Deterministic pseudo-random numbers (seeded once per use).
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
export const lerp = (a, b, f) => a + (b - a) * f;
export const ease = f => { f = clamp(f); return f * f * (3 - 2 * f); };
export const easeOut = f => { f = clamp(f); return 1 - (1 - f) * (1 - f) * (1 - f); };
export const span = (t, a, b) => clamp((t - a) / Math.max(1e-6, b - a));
// Snap to the pixel grid so moving objects step whole pixels.
export const snap = v => Math.round(v);
