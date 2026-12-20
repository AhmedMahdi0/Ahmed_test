// pixel.js - low-level pixel drawing helpers, bitmap font (original 5x7 glyphs), dither, RNG.
// (The palette object P here is unused by the Roman film; film.js defines its own palette.)
// Everything is drawn with integer-aligned fillRect calls so the 270x480
// internal frame stays perfectly crisp before nearest-neighbour upscaling.
(function (G) {
  'use strict';

  // ---- Palette (original, limited) ---------------------------------------
  const P = {
    sky0: '#6ec3f0', sky1: '#8fd2f5', sky2: '#b6e3fa', sky3: '#d6f0fd',
    sun: '#ffe36b', sunCore: '#fff6c4', sunRay: '#ffd04a',
    cloud: '#ffffff', cloudSh: '#d3ebfa',
    far0: '#9db7d8', far1: '#86a2c8', farWin: '#c3d4ec',
    wallA: '#f1c98e', wallAd: '#d9ac6f', wallB: '#ec9e7b', wallBd: '#cf7f5d',
    wallC: '#a8d0b2', wallCd: '#86b393', trim: '#7a4b37', cornice: '#fbe9cf',
    glass: '#4f73a3', glassHi: '#a6d9f2', frame: '#3a2f45',
    awnR: '#d9484c', awnW: '#f7efe2', awnG: '#3f8f6b', door: '#6b4634', doorKnob: '#ffd04a',
    pave: '#d9d1c3', paveLn: '#bcb3a4', curb: '#a29a8c', curbD: '#7f786d',
    road: '#5a5d6d', roadD: '#4b4e5d', roadLn: '#ebe5d6',
    hedge: '#5fa456', hedgeD: '#468a44', hedgeL: '#86c46d',
    ink: '#1d1a2c', white: '#ffffff',
    skin: '#f6c7a0', skinD: '#dba27c', jumper: '#e4484e', jumperD: '#b8353c',
    trousers: '#2b4a7c', hair: '#6a3e21', shoe: '#2a2434',
    coat: '#f2b23b', coatD: '#c98a1a', skin2: '#c98c68', hair2: '#2b2838', paper: '#f4f1e6', paperLn: '#b9b4a6',
    metal: '#3b4256', metalL: '#5d667f', lamp: '#fff1a6',
    leaf: '#4f9b55', leafD: '#3a7b45', leafL: '#78bf63', trunk: '#7a5133', planter: '#a0644a', planterD: '#7f4c37',
    dog: '#c3884f', dogD: '#8d5d33', dogL: '#e2b07a',
    bench: '#8a5a3a', benchD: '#6a4229', bin: '#4c7f68', binD: '#3a6553', hydrant: '#d24b3c', hydrantD: '#a33427',
    bird: '#2d2b3d',
    shade: '#6f72ad',          // multiply colour for cast shadows
    shadowSolid: '#2a2740',    // living shadow (detached) base
    capBg: '#1d1a2c', capTx: '#ffffff', capHi: '#ffe36b',
  };

  // ---- Seeded RNG ----------------------------------------------------------
  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // ---- Bayer 4x4 for ordered dither ---------------------------------------
  const BAYER4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map(v => (v + 0.5) / 16);
  function bayer(x, y) { return BAYER4[((y & 3) << 2) | (x & 3)]; }

  // ---- Primitive drawing ----------------------------------------------------
  function rect(c, x, y, w, h, col) {
    if (col) c.fillStyle = col;
    c.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
  }
  function px(c, x, y, col) { rect(c, x, y, 1, 1, col); }

  // filled pixel circle (disc)
  function disc(c, cx, cy, r, col) {
    c.fillStyle = col;
    cx = Math.round(cx); cy = Math.round(cy);
    for (let dy = -r; dy <= r; dy++) {
      const hw = Math.floor(Math.sqrt(r * r - dy * dy) + 0.35);
      c.fillRect(cx - hw, cy + dy, hw * 2 + 1, 1);
    }
  }

  // thick pixel line (square brush)
  function line(c, x0, y0, x1, y1, th, col) {
    c.fillStyle = col;
    const dx = x1 - x0, dy = y1 - y0;
    const n = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy))));
    const o = Math.floor(th / 2);
    for (let i = 0; i <= n; i++) {
      const x = Math.round(x0 + dx * i / n) - o;
      const y = Math.round(y0 + dy * i / n) - o;
      c.fillRect(x, y, th, th);
    }
  }

  // horizontal-scanline filled polygon (pixel exact)
  function poly(c, pts, col) {
    c.fillStyle = col;
    let minY = Infinity, maxY = -Infinity;
    for (const p of pts) { minY = Math.min(minY, p[1]); maxY = Math.max(maxY, p[1]); }
    minY = Math.round(minY); maxY = Math.round(maxY);
    for (let y = minY; y < maxY; y++) {
      const sy = y + 0.5, xs = [];
      for (let i = 0; i < pts.length; i++) {
        const a = pts[i], b = pts[(i + 1) % pts.length];
        if ((a[1] <= sy && b[1] > sy) || (b[1] <= sy && a[1] > sy)) {
          xs.push(a[0] + (sy - a[1]) * (b[0] - a[0]) / (b[1] - a[1]));
        }
      }
      xs.sort((p, q) => p - q);
      for (let i = 0; i + 1 < xs.length; i += 2) {
        const xa = Math.round(xs[i]), xb = Math.round(xs[i + 1]);
        if (xb > xa) c.fillRect(xa, y, xb - xa, 1);
      }
    }
  }

  // ---- Bitmap font (original 5x7, proportional) -----------------------------
  const GLYPHS = {
    'A': ['.###.', '#...#', '#...#', '#####', '#...#', '#...#', '#...#'],
    'B': ['####.', '#...#', '#...#', '####.', '#...#', '#...#', '####.'],
    'C': ['.###.', '#...#', '#....', '#....', '#....', '#...#', '.###.'],
    'D': ['####.', '#...#', '#...#', '#...#', '#...#', '#...#', '####.'],
    'E': ['#####', '#....', '#....', '####.', '#....', '#....', '#####'],
    'F': ['#####', '#....', '#....', '####.', '#....', '#....', '#....'],
    'G': ['.###.', '#...#', '#....', '#.###', '#...#', '#...#', '.####'],
    'H': ['#...#', '#...#', '#...#', '#####', '#...#', '#...#', '#...#'],
    'I': ['###', '.#.', '.#.', '.#.', '.#.', '.#.', '###'],
    'J': ['..###', '...#.', '...#.', '...#.', '#..#.', '#..#.', '.##..'],
    'K': ['#...#', '#..#.', '#.#..', '##...', '#.#..', '#..#.', '#...#'],
    'L': ['#....', '#....', '#....', '#....', '#....', '#....', '#####'],
    'M': ['#...#', '##.##', '#.#.#', '#.#.#', '#...#', '#...#', '#...#'],
    'N': ['#...#', '#...#', '##..#', '#.#.#', '#..##', '#...#', '#...#'],
    'O': ['.###.', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'],
    'P': ['####.', '#...#', '#...#', '####.', '#....', '#....', '#....'],
    'Q': ['.###.', '#...#', '#...#', '#...#', '#.#.#', '#..#.', '.##.#'],
    'R': ['####.', '#...#', '#...#', '####.', '#.#..', '#..#.', '#...#'],
    'S': ['.####', '#....', '#....', '.###.', '....#', '....#', '####.'],
    'T': ['#####', '..#..', '..#..', '..#..', '..#..', '..#..', '..#..'],
    'U': ['#...#', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'],
    'V': ['#...#', '#...#', '#...#', '#...#', '#...#', '.#.#.', '..#..'],
    'W': ['#...#', '#...#', '#...#', '#.#.#', '#.#.#', '#.#.#', '.#.#.'],
    'X': ['#...#', '#...#', '.#.#.', '..#..', '.#.#.', '#...#', '#...#'],
    'Y': ['#...#', '#...#', '.#.#.', '..#..', '..#..', '..#..', '..#..'],
    'Z': ['#####', '....#', '...#.', '..#..', '.#...', '#....', '#####'],
    '0': ['.###.', '#...#', '#..##', '#.#.#', '##..#', '#...#', '.###.'],
    '1': ['.#.', '##.', '.#.', '.#.', '.#.', '.#.', '###'],
    '2': ['.###.', '#...#', '....#', '...#.', '..#..', '.#...', '#####'],
    '3': ['####.', '....#', '....#', '.###.', '....#', '....#', '####.'],
    '4': ['...#.', '..##.', '.#.#.', '#..#.', '#####', '...#.', '...#.'],
    '5': ['#####', '#....', '####.', '....#', '....#', '#...#', '.###.'],
    '6': ['.###.', '#....', '#....', '####.', '#...#', '#...#', '.###.'],
    '7': ['#####', '....#', '...#.', '..#..', '.#...', '.#...', '.#...'],
    '8': ['.###.', '#...#', '#...#', '.###.', '#...#', '#...#', '.###.'],
    '9': ['.###.', '#...#', '#...#', '.####', '....#', '....#', '.###.'],
    ':': ['..', '##', '##', '..', '##', '##', '..'],
    '+': ['.....', '..#..', '..#..', '#####', '..#..', '..#..', '.....'],
    '=': ['....', '....', '####', '....', '####', '....', '....'],
    '~': ['.....', '.....', '.#..#', '#.##.', '.....', '.....', '.....'],
    '.': ['..', '..', '..', '..', '..', '##', '##'],
    ',': ['..', '..', '..', '..', '##', '.#', '#.'],
    '?': ['.###.', '#...#', '....#', '...#.', '..#..', '.....', '..#..'],
    '!': ['##', '##', '##', '##', '##', '..', '##'],
    "'": ['##', '.#', '#.', '..', '..', '..', '..'],
    '-': ['....', '....', '....', '####', '....', '....', '....'],
  };
  const SPACE_W = 3;
  function glyphW(ch) { const g = GLYPHS[ch]; return g ? g[0].length : SPACE_W; }
  function textWidth(str, s) {
    let w = 0;
    for (const ch of str) w += (glyphW(ch) + 1) * s;
    return Math.max(0, w - s);
  }
  function text(c, str, x, y, s, col) {
    c.fillStyle = col;
    let cx = Math.round(x);
    for (const ch of str) {
      const g = GLYPHS[ch];
      if (g) {
        for (let r = 0; r < 7; r++) for (let q = 0; q < g[r].length; q++)
          if (g[r][q] === '#') c.fillRect(cx + q * s, Math.round(y) + r * s, s, s);
      }
      cx += (glyphW(ch) + 1) * s;
    }
  }

  // ---- easing / utils -------------------------------------------------------
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const ease = t => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
  const easeOut = t => { t = clamp(t, 0, 1); return 1 - (1 - t) * (1 - t); };
  const easeIn = t => { t = clamp(t, 0, 1); return t * t; };
  const step = (t, fps) => Math.floor(t * fps) / fps; // stepped animation time
  function hexToRgb(h) { const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }

  G.PX = { P, mulberry32, bayer, rect, px, disc, line, poly, text, textWidth, clamp, lerp, ease, easeOut, easeIn, step, hexToRgb };
})(typeof window !== 'undefined' ? window : globalThis);
