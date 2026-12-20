#!/usr/bin/env python3
"""Prepare the narration track and its word timings.

Reads the recorded voiceover (audio/vo_george_v1/full.mp3, one take of the nine
script lines), shortens long pauses, applies a gentle tempo change to land on the
target length, and writes:

  audio/voice_final.wav      the narration used in the film (48 kHz mono)
  timeline/voice.json        line and word timings on the film's clock

Word timings are estimated from the audio itself: pauses found with ffmpeg's
silencedetect are matched to the punctuation of the script, and the words between
two pauses share that stretch of speech by their spoken length. They drive scene
cuts, labels and captions.

Usage: python3 tools/prep_voice.py
"""
import json, re, subprocess, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "audio/vo_george_v1/full.mp3"
LINES_JSON = ROOT / "audio/vo_george_v1/lines.json"
OUT_WAV = ROOT / "audio/voice_final.wav"
OUT_JSON = ROOT / "timeline/voice.json"

SR = 48000
LEAD_IN = 0.30          # silence before the first word
TARGET_VOICE_END = 59.6  # wished-for end of the last word (61 s film)
MAX_TEMPO = 1.10         # never speed the voice up by more than 10%: clarity first
PAUSE_CAP = 0.30         # any pause longer than this is shortened to it
BEAT_CAP = 0.40          # a written "..." keeps a slightly longer beat
SIL_DB, SIL_MIN = -40, 0.12


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def silences(path):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
                          f"silencedetect=n={SIL_DB}dB:d={SIL_MIN}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", err)]
    return list(zip(st, en))


def spoken_weight(word):
    w = re.sub(r"[^A-Za-z0-9']", "", word)
    if w == "1950s":
        return len("nineteen fifties")
    return max(2, len(w)) + 1


def main():
    meta = json.loads(LINES_JSON.read_text())
    audio = decode(RAW)
    dur = len(audio) / SR
    sil = silences(RAW)

    # Line spans from the generator's offsets.
    spans = [(l["startSeconds"], l["startSeconds"] + l["durationSeconds"]) for l in meta["lines"]]

    # 1) Compress pauses. Build a list of (orig_start, orig_end, new_len) pieces.
    pieces, t = [], 0.0
    for s, e in sil:
        if s > t:
            pieces.append((t, s, s - t))          # speech, kept as is
        cap = PAUSE_CAP
        # A pause that sits on a written beat ("...") may stay a little longer.
        for li, (a, b) in enumerate(spans):
            if a <= s <= b and "..." in meta["lines"][li]["text"]:
                cap = BEAT_CAP
        if s < 0.05:
            new = 0.0
        elif e >= dur - 0.02:
            new = 0.0
        else:
            new = min(e - s, cap)
        pieces.append((s, e, new))
        t = e
    if t < dur:
        pieces.append((t, dur, dur - t))

    out, mapping, cur = [], [], 0.0
    fade = int(0.008 * SR)
    for s, e, new in pieces:
        i0, i1 = int(round(s * SR)), int(round(e * SR))
        seg = audio[i0:i1]
        if new < (e - s) - 1e-6:            # a shortened pause: keep its middle, fade the joins
            keep = int(round(new * SR))
            if keep <= 0:
                mapping.append((s, e, cur, cur))
                continue
            mid = (len(seg) - keep) // 2
            seg = seg[mid:mid + keep].copy()
            if len(seg) > 2 * fade:
                seg[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
                seg[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        out.append(seg)
        mapping.append((s, e, cur, cur + len(seg) / SR))
        cur += len(seg) / SR
    compact = np.concatenate(out)
    compact_dur = len(compact) / SR

    tempo = compact_dur / (TARGET_VOICE_END - LEAD_IN)
    tempo = min(MAX_TEMPO, max(1.0, tempo))

    tmp = ROOT / "audio/_compact.wav"
    pcm = (np.clip(compact, -1, 1) * 32767).astype("<i2").tobytes()
    import wave
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)
    run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-af",
         f"atempo={tempo:.5f},adelay={int(LEAD_IN*1000)}:all=1", "-ar", str(SR), "-ac", "1",
         "-c:a", "pcm_s16le", str(OUT_WAV)])
    tmp.unlink()

    def to_film(x):
        for s, e, a, b in mapping:
            if s <= x <= e:
                f = 0 if e == s else (x - s) / (e - s)
                return LEAD_IN + (a + f * (b - a)) / tempo
        return LEAD_IN + mapping[-1][3] / tempo

    # 2) Word timings per line, on the original clock first.
    words_out, lines_out = [], []
    for li, (a, b) in enumerate(spans):
        text = meta["lines"][li]["text"]
        # speech region inside the line: trim its leading/trailing silence
        inner = [(max(s, a), min(e, b)) for s, e in sil if e > a and s < b]
        sa, sb = a, b
        for s, e in inner:
            if s <= a + 0.02:
                sa = e
            if e >= b - 0.02:
                sb = s
        pauses = [(s, e) for s, e in inner if s > sa + 0.01 and e < sb - 0.01]
        toks = text.split()
        wts = np.array([spoken_weight(x) for x in toks], dtype=float)
        cum = np.cumsum(wts) / wts.sum()  # fraction of the line spoken after word k
        speech_total = (sb - sa) - sum(e - s for s, e in pauses)
        # candidate boundaries: after punctuation
        cands = [k for k, tk in enumerate(toks[:-1]) if re.search(r"[,.?!…]$", tk)]
        assigned = {}
        used = set()
        spoken_before = 0.0
        prev = sa
        for s, e in pauses:
            spoken_before += s - prev
            prev = e
            frac = spoken_before / speech_total
            pool = [k for k in cands if k not in used and (not used or k > max(used))]
            if not pool or min(abs(cum[k] - frac) for k in pool) > 0.12:
                pool = [k for k in range(len(toks) - 1) if k not in used and (not used or k > max(used))]
            if not pool:
                continue
            k = min(pool, key=lambda k: abs(cum[k] - frac))
            used.add(k)
            assigned[k] = (s, e)
        # chunks of words between assigned boundaries, laid onto speech stretches
        bounds = sorted(assigned)
        starts = [0] + [k + 1 for k in bounds]
        ends = bounds + [len(toks) - 1]
        t0 = sa
        for ci, (w0, w1) in enumerate(zip(starts, ends)):
            t1 = assigned[w1][0] if w1 in assigned else sb
            ws = wts[w0:w1 + 1]
            edges = t0 + np.concatenate([[0], np.cumsum(ws)]) / ws.sum() * (t1 - t0)
            for j in range(w1 - w0 + 1):
                words_out.append({"line": li + 1, "word": toks[w0 + j],
                                  "start": round(to_film(edges[j]), 3),
                                  "end": round(to_film(edges[j + 1]), 3)})
            if w1 in assigned:
                t0 = assigned[w1][1]
        lines_out.append({"line": li + 1, "text": text,
                          "start": round(to_film(sa), 3), "end": round(to_film(sb), 3)})

    final_dur = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                           "-of", "csv=p=0", str(OUT_WAV)]).stdout)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({
        "source": str(RAW.relative_to(ROOT)), "voice": "George (ElevenLabs voice via vidIQ)",
        "raw_seconds": round(dur, 3), "after_pause_trim": round(compact_dur, 3),
        "tempo": round(tempo, 4), "voice_file": str(OUT_WAV.relative_to(ROOT)),
        "voice_seconds": round(final_dur, 3), "lines": lines_out, "words": words_out}, indent=1))
    print(f"raw {dur:.2f}s -> pauses trimmed {compact_dur:.2f}s -> tempo x{tempo:.3f} -> {final_dur:.2f}s")
    for l in lines_out:
        print(f"  line {l['line']}: {l['start']:6.2f} - {l['end']:6.2f}")


if __name__ == "__main__":
    main()
