#!/usr/bin/env python3
"""Synthesise the sound effects and an original chiptune music bed, then mix them under
the narration. Every sound here is generated from code (no samples, no licensed music).

Reads   timeline/timeline.json (sound cues, scene times), audio/voice_final.wav
Writes  audio/stems/{voice,music,sfx}.wav, audio/mix_final.wav, audio/levels.json

Usage: python3 audio/mix.py
"""
import json, re, subprocess, wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SR = 48000
VOICE_LUFS = -15.0       # narration level in the final mix
MUSIC_BELOW = 18.0       # music sits this many LU under the voice
SFX_BELOW = 9.0          # effects, measured on their own, sit this far under the voice
rng = np.random.default_rng(1954)


# ------------------------------------------------------------------ helpers
def read_wav(p):
    with wave.open(str(p)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
        assert w.getframerate() == SR
        return a.reshape(-1, w.getnchannels()).mean(1)


def write_wav(p, a):
    p.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(a, -1, 1) * 32767).astype("<i2")
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def lufs(p):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=peak=true",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    summary = err[err.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[0-9.]+) LUFS", summary).group(1))
    tp = re.search(r"Peak:\s+(-?[0-9.inf]+) dBFS", summary)
    return i, (float(tp.group(1)) if tp else None)


def t(n): return np.arange(int(n * SR)) / SR
def env(n, a=0.005, r=0.1):
    x = np.ones(int(n * SR), np.float32)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    x[:na] *= np.linspace(0, 1, na); x[-nr:] *= np.linspace(1, 0, nr)
    return x
def sq(f, n, duty=0.5):
    ph = np.cumsum(np.broadcast_to(f, int(n * SR)) / SR) % 1
    return np.where(ph < duty, 1.0, -1.0).astype(np.float32)
def tri(f, n):
    ph = np.cumsum(np.broadcast_to(f, int(n * SR)) / SR) % 1
    return (4 * np.abs(ph - 0.5) - 1).astype(np.float32)
def noise(n): return rng.standard_normal(int(n * SR)).astype(np.float32)
def lowpass(x, fc):
    fc = np.broadcast_to(fc, x.shape)
    a = 1 - np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x); s = 0.0
    for i in range(len(x)):
        s += a[i] * (x[i] - s); y[i] = s
    return y
def lp_fast(x, fc):     # fixed cutoff, vectorised enough for long beds
    from itertools import accumulate
    a = 1 - np.exp(-2 * np.pi * fc / SR)
    return np.fromiter(accumulate(x, lambda s, v: s + a * (v - s), initial=0.0), np.float32, len(x) + 1)[1:]
def note(n):  # MIDI -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)


# ------------------------------------------------------------------ sound effects
def sfx_cabin_hum(dur):
    x = lp_fast(noise(dur), 180) * 3.0 + 0.15 * np.sin(2 * np.pi * 110 * t(dur))
    return x * env(dur, 0.6, 0.5) * 0.5
def sfx_sparkle(_):
    out = []
    for m in [84, 88, 91, 96, 100]:
        out.append(sq(note(m), 0.07, 0.25) * env(0.07, 0.002, 0.05) * 0.25)
    return np.concatenate(out)
def sfx_pop(_):
    n = 0.09; f = np.linspace(900, 480, int(n * SR))
    return sq(f, n, 0.5) * env(n, 0.001, 0.06) * 0.3
def sfx_whoosh(_):
    n = 0.9; fc = 300 + 2500 * np.sin(np.linspace(0, np.pi, int(n * SR))) ** 2
    return lowpass(noise(n), fc) * env(n, 0.25, 0.45) * 1.1
def sfx_wind(dur):
    x = noise(dur); x = x - lp_fast(x, 900); x = lp_fast(x, 3000)
    return x * (0.6 + 0.4 * np.sin(2 * np.pi * 0.35 * t(dur))) * env(dur, 0.5, 0.5) * 0.5
def sfx_hiss(_):
    n = 1.4; x = noise(n); x = x - lp_fast(x, 2500)
    return x * env(n, 0.5, 0.7) * 0.35
def sfx_creak(_):
    n = 0.45; f = 70 + 12 * np.sin(2 * np.pi * 9 * t(n))
    return (sq(f, n, 0.3) * 0.5 + lp_fast(noise(n), 400)) * env(n, 0.01, 0.3) * 0.35
def sfx_ticks(dur):
    out = np.zeros(int(dur * SR), np.float32); s = 0.0; gap = 0.22
    while s < dur - 0.05:
        i = int(s * SR); b = sq(1800, 0.012, 0.5) * env(0.012, 0.001, 0.008) * 0.18
        out[i:i + len(b)] += b[:len(out) - i]
        s += gap; gap = max(0.06, gap * 0.88)
    return out
def sfx_cut(_):
    n = 0.35; f = np.linspace(1400, 250, int(n * SR))
    return (sq(f, n, 0.25) * 0.4 + noise(n) * 0.25) * env(n, 0.003, 0.2) * 0.4
def sfx_hot(_):
    a = sq(220, 0.16, 0.5) * env(0.16, 0.004, 0.06); b = sq(185, 0.2, 0.5) * env(0.2, 0.004, 0.1)
    return np.concatenate([a, b]) * 0.18
def sfx_smooth(_):
    n = 0.55; f = np.linspace(420, 640, int(n * SR))
    return np.sin(2 * np.pi * np.cumsum(f) / SR).astype(np.float32) * env(n, 0.06, 0.3) * 0.3
def sfx_click():
    n = 0.03; return (sq(2600, n, 0.5) * 0.5 + noise(n) * 0.5) * env(n, 0.0005, 0.02) * 0.3
def sfx_stamp(_):
    n = 0.35; x = np.sin(2 * np.pi * 58 * t(n)) * np.exp(-t(n) * 14) + lp_fast(noise(n), 600) * np.exp(-t(n) * 30)
    return x.astype(np.float32) * 0.7
def sfx_chime(_):
    a = tri(note(88), 0.5) * np.exp(-t(0.5) * 5); b = tri(note(95), 0.9) * np.exp(-t(0.9) * 3.5)
    out = np.zeros(int(1.2 * SR), np.float32); out[:len(a)] += a; out[int(0.18 * SR):int(0.18 * SR) + len(b)] += b
    return out * 0.25

SFX = {k[4:]: v for k, v in globals().items() if k.startswith("sfx_") and k != "sfx_click"}


# ------------------------------------------------------------------ music bed (original)
def music(dur, scenes):
    bpm = 96; beat = 60 / bpm; step = beat / 4
    major = [(62, [62, 66, 69, 74]), (59, [59, 62, 66, 71]), (55, [55, 59, 62, 67]), (57, [57, 61, 64, 69])]   # D Bm G A
    tense = [(59, [59, 62, 66, 71]), (55, [55, 59, 62, 67]), (54, [54, 57, 61, 66]), (57, [57, 61, 64, 69])]   # Bm G F#m A
    t_tense0 = next(s["start"] for s in scenes if s["id"] == "panel")
    t_tense1 = next(s["start"] for s in scenes if s["id"] == "blueprint")
    out = np.zeros(int((dur + 1) * SR), np.float32)
    n_steps = int(dur / step)
    for k in range(n_steps):
        tk = k * step
        prog = tense if t_tense0 <= tk < t_tense1 else major
        bass, chord = prog[(k // 16) % 4]
        i = int(tk * SR)
        if k % 4 == 0:   # bass on each beat
            b = tri(note(bass - 24), beat * 0.9) * env(beat * 0.9, 0.005, 0.15) * 0.55
            out[i:i + len(b)] += b
        a = sq(note(chord[k % 4] + 12), step * 0.8, 0.125) * env(step * 0.8, 0.002, 0.05) * 0.12  # soft arpeggio
        out[i:i + len(a)] += a
    out = out[:int(dur * SR)]
    fade_in, fade_out = int(1.5 * SR), int(2.0 * SR)
    out[:fade_in] *= np.linspace(0, 1, fade_in); out[-fade_out:] *= np.linspace(1, 0, fade_out)
    return lp_fast(out, 5000)


# ------------------------------------------------------------------ mix
def main():
    tl = json.loads((ROOT / "timeline/timeline.json").read_text())
    dur = tl["duration"]; N = int(dur * SR)
    voice = read_wav(ROOT / "audio/voice_final.wav")
    v = np.zeros(N, np.float32); v[:min(N, len(voice))] = voice[:N]

    sfx = np.zeros(N, np.float32)
    for e in tl["sfx"]:
        length = (e["until"] - e["t"]) if e.get("until") else None
        if e["sound"] == "crackle":
            crack = next(s for s in tl["scenes"] if s["id"] == "crack")
            t0, t_end, steps = e["t"], crack["end"] - 0.5, 9
            for k in range(steps):
                i = int((t0 + k * (t_end - t0) / steps) * SR); c = sfx_click()
                sfx[i:i + len(c)] += c[:N - i]
            continue
        x = SFX[e["sound"]](length) * e.get("gain", 1)
        i = int(e["t"] * SR); sfx[i:i + len(x)] += x[:max(0, N - i)]

    mus = music(dur, tl["scenes"])

    stems = ROOT / "audio/stems"
    for name, a in [("voice", v), ("music", mus), ("sfx", sfx)]:
        write_wav(stems / f"{name}.wav", a / max(1e-6, np.abs(a).max()) * 0.5)

    def gain_to(path, arr, target):
        cur, _ = lufs(path)
        return arr / max(1e-6, np.abs(arr).max()) * 0.5 * 10 ** ((target - cur) / 20)

    v2 = gain_to(stems / "voice.wav", v, VOICE_LUFS)
    m2 = gain_to(stems / "music.wav", mus, VOICE_LUFS - MUSIC_BELOW)
    s2 = gain_to(stems / "sfx.wav", sfx, VOICE_LUFS - SFX_BELOW)
    for name, a in [("voice", v2), ("music", m2), ("sfx", s2)]:
        write_wav(stems / f"{name}.wav", a)
    mix = (v2 + m2 + s2).astype("<f4")
    # A gentle peak limiter (ffmpeg alimiter) keeps true peaks near -1.5 dBFS without
    # turning the whole mix down.
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-af", "alimiter=limit=0.82:attack=3:release=60:level=false", "-c:a", "pcm_s16le",
                    str(ROOT / "audio/mix_final.wav")], input=mix.tobytes(), check=True)

    rep = {}
    for name in ["voice", "music", "sfx"]:
        i, p = lufs(stems / f"{name}.wav"); rep[name] = {"lufs": i, "true_peak_dbfs": p}
    i, p = lufs(ROOT / "audio/mix_final.wav"); rep["mix"] = {"lufs": i, "true_peak_dbfs": p}
    rep["music_below_voice_lu"] = round(rep["voice"]["lufs"] - rep["music"]["lufs"], 1)
    (ROOT / "audio/levels.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
