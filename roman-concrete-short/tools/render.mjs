// render.mjs - renders frames with headless Chromium (Canvas 2D, code-drawn pixels) and pipes
// them to ffmpeg. Internal 270x480 -> 1080x1920 with nearest-neighbour scaling.
//
//   node tools/render.mjs --stills 1.5,8,20 --out renders/v1/stills
//   node tools/render.mjs --from 0 --to 6 --out renders/v1/test.mp4         (silent video)
//   node tools/render.mjs --out renders/v1/video_noaudio.mp4                 (whole film)
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const a = process.argv.slice(2);
const opt = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 ? a[i + 1] : d; };
const TLP = opt('timeline', path.join(root, 'timeline/timeline.json'));
const tl = JSON.parse(fs.readFileSync(TLP, 'utf8'));
const FPS = tl.fps;
const out = path.resolve(root, opt('out', 'renders/out.mp4'));
fs.mkdirSync(path.dirname(out), { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage();
await page.setContent('<html><body style="margin:0;background:#000"><canvas id="c" width="270" height="480"></canvas></body></html>');
await page.addScriptTag({ path: path.join(root, 'src/pixel.js') });
await page.addScriptTag({ path: path.join(root, 'src/film.js') });
await page.evaluate((tl) => {
  const mk = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  FILM.init(document.getElementById('c'), mk);
  FILM.setTimeline(tl);
  window.__grab = (t) => {
    FILM.renderFrame(t);
    const d = document.getElementById('c').getContext('2d').getImageData(0, 0, 270, 480).data;
    let s = ''; const CH = 0x8000;
    for (let i = 0; i < d.length; i += CH) s += String.fromCharCode.apply(null, d.subarray(i, i + CH));
    return btoa(s);
  };
}, tl);

async function frame(t) { return Buffer.from(await page.evaluate((t) => window.__grab(t), t), 'base64'); }

function ffmpeg(argv) {
  const p = spawn('ffmpeg', argv, { stdio: ['pipe', 'ignore', 'inherit'] });
  return p;
}

if (opt('stills')) {
  fs.mkdirSync(out, { recursive: true });
  for (const ts of opt('stills').split(',').map(Number)) {
    const raw = await frame(ts);
    const f = path.join(out, `still_${ts.toFixed(2).padStart(6, '0')}.png`);
    await new Promise((res, rej) => {
      const p = ffmpeg(['-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', '270x480', '-i', '-', '-vf', 'scale=1080:1920:flags=neighbor', '-frames:v', '1', f]);
      p.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg ' + c)));
      p.stdin.end(raw);
    });
    console.log('wrote', path.relative(root, f));
  }
} else {
  const from = parseFloat(opt('from', '0')), to = parseFloat(opt('to', String(tl.duration)));
  const n0 = Math.round(from * FPS), n1 = Math.round(to * FPS);
  const p = ffmpeg(['-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', '270x480', '-r', String(FPS), '-i', '-',
    '-vf', 'scale=1080:1920:flags=neighbor', '-c:v', 'libx264', '-preset', 'medium', '-crf', '14', '-pix_fmt', 'yuv420p', '-r', String(FPS), out]);
  const done = new Promise((res, rej) => p.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg ' + c))));
  const t0 = Date.now();
  for (let n = n0; n < n1; n++) {
    const raw = await frame(n / FPS);
    if (!p.stdin.write(raw)) await new Promise(r => p.stdin.once('drain', r));
    if (n % 90 === 0) console.log(`frame ${n}/${n1}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  p.stdin.end();
  await done;
  console.log('wrote', path.relative(root, out), `${n1 - n0} frames`);
}
await browser.close();
