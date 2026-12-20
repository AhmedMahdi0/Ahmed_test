// Renders the film's pictures with Node: each frame is drawn at 270 x 480 from its time
// alone, then ffmpeg scales it 4x with nearest-neighbor to 1080 x 1920.
//
//   node render/render.mjs --out renders/v1/video.mp4            whole film (pictures only)
//   node render/render.mjs --out test.mp4 --from 0 --to 8        a part
//   node render/render.mjs --still 5.5 --out still.png           one frame
//   node render/render.mjs --timeline                            write timeline/timeline.json + captions.srt
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Frame, W, H } from './pixel.js';
import { renderFrame } from './scenes.js';
import { buildTimeline, toSRT } from './timeline.js';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const args = Object.fromEntries(process.argv.slice(2).reduce((a, x, i, all) => {
  if (x.startsWith('--')) a.push([x.slice(2), all[i + 1] && !all[i + 1].startsWith('--') ? all[i + 1] : true]);
  return a;
}, []));

const voice = JSON.parse(readFileSync(`${ROOT}/timeline/voice.json`, 'utf8'));
const beats = JSON.parse(readFileSync(`${ROOT}/timeline/beats.json`, 'utf8'));
const T = buildTimeline(voice, beats);

if (args.timeline) {
  writeFileSync(`${ROOT}/timeline/timeline.json`, JSON.stringify({ duration: T.duration, fps: T.fps,
    scenes: T.scenes.map(({ id, start, end, narration, camera }) => ({ id, start: +start.toFixed(3), end: +end.toFixed(3), narration, camera })),
    cues: Object.fromEntries(Object.entries(T.cues).map(([k, v]) => [k, +v.toFixed(3)])),
    sfx: T.sfx.map(e => ({ sound: e.sound, t: +e.t.toFixed(3), until: e.until && +e.until.toFixed(3), gain: e.gain ?? 1 })),
    captions: T.captions.map(c => ({ start: c.start, end: c.hold, text: c.words.map(w => w.text).join(' ') })) }, null, 1));
  writeFileSync(`${ROOT}/captions/captions.srt`, toSRT(T.captions));
  console.log('wrote timeline/timeline.json and captions/captions.srt');
  process.exit(0);
}

const out = resolve(args.out || `${ROOT}/renders/test.mp4`);
mkdirSync(dirname(out), { recursive: true });
const f = new Frame(), rgba = new Uint8Array(W * H * 4);
const fps = T.fps;

if (args.still !== undefined) {
  const t = parseFloat(args.still);
  renderFrame(f, t, T);
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${W}x${H}`, '-i', '-',
    '-vf', 'scale=1080:1920:flags=neighbor', '-frames:v', '1', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  ff.stdin.end(Buffer.from(f.toRGBA(rgba)));
  ff.on('close', code => { console.log(`still ${t}s -> ${out}`); process.exit(code); });
} else {
  const from = parseFloat(args.from ?? 0), to = parseFloat(args.to ?? T.duration);
  const n0 = Math.round(from * fps), n1 = Math.round(to * fps);
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${W}x${H}`, '-r', String(fps), '-i', '-',
    '-vf', 'scale=1080:1920:flags=neighbor', '-c:v', 'libx264', '-preset', 'medium', '-crf', '14', '-pix_fmt', 'yuv420p',
    '-r', String(fps), out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const write = buf => new Promise(r => ff.stdin.write(buf) ? r() : ff.stdin.once('drain', r));
  const t0 = Date.now();
  for (let n = n0; n < n1; n++) {
    renderFrame(f, n / fps, T);
    await write(Buffer.from(f.toRGBA(rgba)));
    if ((n - n0) % 300 === 0) process.stdout.write(`frame ${n - n0}/${n1 - n0}\n`);
  }
  ff.stdin.end();
  ff.on('close', code => { console.log(`${n1 - n0} frames in ${((Date.now() - t0) / 1000).toFixed(1)}s -> ${out}`); process.exit(code); });
}
