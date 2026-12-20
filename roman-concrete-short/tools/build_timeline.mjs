// build_timeline.mjs - builds timeline/timeline.json from the narration.
//
//   node tools/build_timeline.mjs --provisional          (look tests only: estimated timing)
//   node tools/build_timeline.mjs --voice audio/voice/lines.json
//
// lines.json = [{ text, startSeconds, audioUrl? }] exactly as returned by the voiceover tool
// for scriptLines, plus audio/voice/narration.mp3 (the joined take). Line ends and the
// pauses inside each line come from the real audio (ffmpeg silencedetect); word times inside
// a phrase are distributed by syllable weight between the measured pause boundaries.
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
import path from 'node:path';

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const args = process.argv.slice(2);
const TAIL = 3.6; // seconds after the last word: final push-in + end card

const LINES = fs.readFileSync(path.join(root, 'script/lines.txt'), 'utf8').split('\n').map(s => s.trim()).filter(Boolean);
const clean = s => s.replace(/\[[^\]]*\]\s*/g, '').trim();

function syl(w) {
  w = w.toLowerCase().replace(/[^a-z]/g, '');
  if (!w) return 1;
  const m = w.replace(/e$/, '').match(/[aeiouy]+/g);
  return Math.max(1, m ? m.length : 1);
}
function wordsFor(text, s, e, pauses) {
  // pauses: [[ps,pe]] inside (s,e) measured from audio -> split into phrases at punctuation
  const toks = clean(text).split(/\s+/);
  const phrases = [[]];
  toks.forEach((w, i) => { phrases[phrases.length - 1].push(w); if (/[,.:;?!]$/.test(w) && i < toks.length - 1) phrases.push([]); });
  // map phrases to audio spans: use the largest pauses as phrase gaps when counts allow
  let spans = [[s, e]];
  const ps = pauses.filter(p => p[0] > s + 0.15 && p[1] < e - 0.15).sort((a, b) => (b[1] - b[0]) - (a[1] - a[0]));
  const use = ps.slice(0, phrases.length - 1).sort((a, b) => a[0] - b[0]);
  if (use.length === phrases.length - 1 && use.length > 0) {
    spans = []; let cur = s;
    for (const p of use) { spans.push([cur, p[0]]); cur = p[1]; }
    spans.push([cur, e]);
  } else if (phrases.length > 1) {
    // fallback: proportional by syllables with a short gap at punctuation
    const tot = phrases.reduce((a, p) => a + p.reduce((b, w) => b + syl(w), 0), 0);
    spans = []; let cur = s; const gap = 0.12;
    const avail = (e - s) - gap * (phrases.length - 1);
    for (const p of phrases) { const d = avail * p.reduce((b, w) => b + syl(w), 0) / tot; spans.push([cur, cur + d]); cur += d + gap; }
  }
  const out = [];
  phrases.forEach((p, k) => {
    const [a, b] = spans[k]; const tot = p.reduce((x, w) => x + syl(w) + 0.6, 0);
    let cur = a;
    for (const w of p) { const d = (b - a) * (syl(w) + 0.6) / tot; out.push({ w, s: +cur.toFixed(3), e: +(cur + d).toFixed(3) }); cur += d; }
  });
  return out;
}

let lines = [], duration, source;
if (args.includes('--provisional')) {
  source = 'PROVISIONAL (estimated 2.7 words/s) - for look tests only, not for the final render';
  let t = 0.3;
  for (const text of LINES) {
    const n = clean(text).split(/\s+/).length;
    const d = n / 2.7;
    lines.push({ text: clean(text), start: +t.toFixed(3), end: +(t + d).toFixed(3), words: wordsFor(text, t, t + d, []) });
    t += d + 0.35;
  }
  duration = lines[lines.length - 1].end + TAIL;
} else {
  const vi = args.indexOf('--voice');
  const meta = JSON.parse(fs.readFileSync(path.resolve(vi >= 0 ? args[vi + 1] : path.join(root, 'audio/voice/lines.json')), 'utf8'));
  const mp3 = path.join(root, 'audio/voice/narration.mp3');
  const total = parseFloat(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp3]).toString());
  const log = execFileSync('bash', ['-c', `ffmpeg -hide_banner -nostats -i "${mp3}" -af silencedetect=noise=-38dB:d=0.12 -f null - 2>&1`]).toString();
  const pauses = []; let ps = null;
  for (const l of log.split('\n')) {
    let m;
    if ((m = l.match(/silence_start: ([\d.]+)/))) ps = parseFloat(m[1]);
    if ((m = l.match(/silence_end: ([\d.]+)/)) && ps !== null) { pauses.push([ps, parseFloat(m[1])]); ps = null; }
  }
  if (ps !== null) pauses.push([ps, total]);
  source = 'MEASURED from audio/voice/narration.mp3 (line starts from the voice tool, ends + inner pauses from silencedetect)';
  meta.forEach((m, i) => {
    const s0 = m.startSeconds, nextS = i + 1 < meta.length ? meta[i + 1].startSeconds : total;
    // speech start = end of any leading silence; speech end = start of the trailing silence before next line
    let s = s0, e = nextS;
    for (const p of pauses) {
      if (p[0] <= s0 + 0.05 && p[1] > s0 && p[1] < nextS) s = Math.max(s, p[1]);
      if (p[1] >= nextS - 0.05 && p[0] < nextS && p[0] > s) e = Math.min(e, p[0]);
    }
    lines.push({ text: clean(LINES[i]), start: +s.toFixed(3), end: +e.toFixed(3), words: wordsFor(LINES[i], s, e, pauses) });
  });
  duration = +(lines[lines.length - 1].end + TAIL).toFixed(3);
}
const tl = { title: 'The Ancient Concrete That Refused to Die', fps: 30, width: 1080, height: 1920, internal: [270, 480], timing_source: source, duration: +duration.toFixed(3), lines };
fs.writeFileSync(path.join(root, 'timeline/timeline.json'), JSON.stringify(tl, null, 1));
console.log(source, '\nduration', tl.duration.toFixed(2), 's,', lines.length, 'lines');
for (const l of lines) console.log(l.start.toFixed(2), l.end.toFixed(2), l.text);
