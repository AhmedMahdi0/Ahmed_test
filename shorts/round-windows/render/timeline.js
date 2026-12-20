// Resolves timeline/beats.json against the measured narration (timeline/voice.json).
// The same resolved timeline drives pictures, labels, captions and sound effects.

const norm = s => s.toLowerCase().replace(/[^a-z0-9']/g, '');

export function buildTimeline(voice, beats) {
  const duration = beats.duration;

  function resolve(expr) {
    if (expr === 'END') return duration;
    let m = /^([^+-]*)([+-][0-9.]+)?$/.exec(expr.trim());
    if (!m) throw new Error('bad cue ' + expr);
    let [, base, off] = m;
    const shift = off ? parseFloat(off) : 0;
    if (/^[0-9.]+$/.test(base)) return parseFloat(base) + shift;
    const end = base.endsWith('>');
    if (end) base = base.slice(0, -1);
    const lm = /^L(\d+)(?::([^#]+)(?:#(\d+))?)?$/.exec(base);
    if (!lm) throw new Error('bad cue ' + expr);
    const line = +lm[1];
    if (!lm[2]) {
      const L = voice.lines[line - 1];
      return (end ? L.end : L.start) + shift;
    }
    const want = norm(lm[2]), nth = lm[3] ? +lm[3] : 1;
    let k = 0;
    for (const w of voice.words) {
      if (w.line === line && norm(w.word) === want && ++k === nth) return (end ? w.end : w.start) + shift;
    }
    throw new Error(`cue not found: ${expr}`);
  }

  const scenes = beats.scenes.map(s => ({ ...s, start: resolve(s.from), end: resolve(s.to) }));
  const cues = {};
  for (const [k, v] of Object.entries(beats.cues)) cues[k] = resolve(v);
  const sfx = beats.sfx.map(e => ({ ...e, t: resolve(e.at), until: e.until ? resolve(e.until) : null }));
  return { duration, fps: beats.fps, transition: beats.transition_seconds, scenes, cues, sfx,
           captions: buildCaptions(voice.words), lines: voice.lines };
}

// Short caption chunks: at most 4 words and 17 characters, broken after punctuation.
export function buildCaptions(words) {
  const out = [];
  let cur = [];
  const flush = () => {
    if (!cur.length) return;
    out.push({ start: cur[0].start, end: cur[cur.length - 1].end,
               words: cur.map(w => ({ text: cleanWord(w.word), start: w.start, end: w.end })) });
    cur = [];
  };
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    if (cur.length && cur[0].line !== w.line) flush();
    const len = cur.reduce((n, x) => n + cleanWord(x.word).length + 1, 0) + cleanWord(w.word).length;
    if (cur.length >= 4 || len > 17) flush();
    cur.push(w);
    if (/[.,?!]$/.test(w.word)) flush();
  }
  flush();
  // Each chunk stays up until the next one starts (or a short hold after a line ends).
  for (let i = 0; i < out.length; i++) {
    const next = out[i + 1];
    out[i].hold = next ? Math.min(next.start, out[i].end + 0.45) : out[i].end + 0.6;
  }
  return out;
}

export function cleanWord(w) {
  return w.replace(/\.\.\.$/, '').replace(/[.,]$/, '').replace(/^"|"$/g, '');
}

export function toSRT(captions) {
  const ts = t => {
    const ms = Math.round(t * 1000), h = Math.floor(ms / 3600000), m = Math.floor(ms / 60000) % 60,
      s = Math.floor(ms / 1000) % 60, r = ms % 1000;
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')},${String(r).padStart(3, '0')}`;
  };
  return captions.map((c, i) => `${i + 1}\n${ts(c.start)} --> ${ts(c.hold)}\n${c.words.map(w => w.text).join(' ')}\n`).join('\n');
}
