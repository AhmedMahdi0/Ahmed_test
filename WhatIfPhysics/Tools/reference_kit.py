#!/usr/bin/env python3
"""
What If Physics - Reference Analysis Kit
=========================================
Pulls everything needed for the character / colour / camera / pacing analysis
out of a reference video (e.g. "What If Friction Suddenly Disappeared?").

It renders nothing in Blender. It only reads the video with ffmpeg.

Usage:
    python3 reference_kit.py <video.mp4> [--out <folder>] [--step 0.25]

Output (<out>/):
    meta.json            duration, size, fps, audio info, loudness
    frames/              one frame every --step seconds (t_000.00.jpg ...)
    cuts/                the first frame of every detected shot
    cuts.json            shot list: start, end, length
    sheets/              contact sheets (every frame, and the shot starts)
    palette.json         global palette + per-shot palettes (HEX, share)
    palette.png          palette swatches
    audio.wav            the soundtrack (for the voice/music/SFX analysis)
    REPORT_TEMPLATE.md   the analysis form, pre-filled with the measurements

Needs: ffmpeg/ffprobe on PATH, Python 3.9+, Pillow, numpy.
"""
import argparse
import json
import os
import re
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(video):
    r = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", video])
    if r.returncode != 0:
        sys.exit("ffprobe failed: " + r.stderr)
    info = json.loads(r.stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    num, den = (int(x) for x in v["r_frame_rate"].split("/"))
    return {
        "duration": float(info["format"]["duration"]),
        "width": v["width"],
        "height": v["height"],
        "fps": round(num / den, 3),
        "video_codec": v["codec_name"],
        "audio": None if a is None else {
            "codec": a["codec_name"],
            "sample_rate": a.get("sample_rate"),
            "channels": a.get("channels"),
        },
    }


def loudness(video):
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-af", "ebur128", "-f", "null", "-"])
    m = re.search(r"Integrated loudness:\s+I:\s+(-?[\d.]+) LUFS.*?LRA:\s+(-?[\d.]+) LU", r.stderr, re.S)
    return None if not m else {"integrated_lufs": float(m.group(1)), "lra_lu": float(m.group(2))}


def extract_frames(video, out, step):
    os.makedirs(out, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", f"fps=1/{step}", "-q:v", "3",
         os.path.join(out, "f_%05d.jpg")])
    files = sorted(f for f in os.listdir(out) if f.startswith("f_"))
    named = []
    for i, f in enumerate(files):
        t = i * step + step / 2  # ffmpeg's fps filter samples the middle of each window
        new = f"t_{t:07.2f}.jpg"
        os.replace(os.path.join(out, f), os.path.join(out, new))
        named.append((t, new))
    return named


def detect_cuts(video, out, threshold, duration):
    os.makedirs(out, exist_ok=True)
    r = run(["ffmpeg", "-hide_banner", "-i", video, "-vf",
             f"select='gt(scene,{threshold})',showinfo", "-vsync", "vfr", "-q:v", "3",
             os.path.join(out, "c_%04d.jpg")])
    times = [float(x) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]
    starts = [0.0] + times
    run(["ffmpeg", "-v", "error", "-y", "-ss", "0", "-i", video, "-frames:v", "1", "-q:v", "3",
         os.path.join(out, "c_0000.jpg")])
    shots = []
    for i, t0 in enumerate(starts):
        t1 = starts[i + 1] if i + 1 < len(starts) else duration
        shots.append({"shot": i + 1, "start": round(t0, 3), "end": round(t1, 3),
                      "length": round(t1 - t0, 3), "frame": f"c_{i:04d}.jpg"})
    return shots


def contact_sheet(images, labels, path, cols=6, w=300):
    if not images:
        return
    first = Image.open(images[0])
    h = int(w * first.height / first.width)
    rows = (len(images) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * (h + 22)), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for i, (img, lab) in enumerate(zip(images, labels)):
        im = Image.open(img).convert("RGB").resize((w, h))
        x, y = (i % cols) * w, (i // cols) * (h + 22)
        sheet.paste(im, (x, y))
        d.text((x + 4, y + h + 4), lab, fill=(235, 235, 235))
    sheet.save(path, quality=90)


def kmeans_palette(pixels, k=8, iters=12, seed=7):
    rng = np.random.default_rng(seed)
    px = pixels.astype(np.float32)
    centers = px[rng.choice(len(px), k, replace=False)]
    for _ in range(iters):
        d = ((px[:, None, :] - centers[None, :, :]) ** 2).sum(-1)
        lab = d.argmin(1)
        for c in range(k):
            sel = px[lab == c]
            if len(sel):
                centers[c] = sel.mean(0)
    counts = np.bincount(lab, minlength=k)
    order = np.argsort(-counts)
    return [{"hex": "#%02X%02X%02X" % tuple(int(v) for v in centers[i]),
             "share": round(float(counts[i] / counts.sum()), 4)} for i in order]


def sample_pixels(paths, per_image=4000, seed=1):
    rng = np.random.default_rng(seed)
    chunks = []
    for p in paths:
        a = np.asarray(Image.open(p).convert("RGB").resize((160, 284))).reshape(-1, 3)
        chunks.append(a[rng.choice(len(a), min(per_image, len(a)), replace=False)])
    return np.concatenate(chunks)


def palette_png(palettes, path, sw=60):
    rows = len(palettes)
    img = Image.new("RGB", (sw * 10 + 160, rows * (sw + 8)), (255, 255, 255))
    d = ImageDraw.Draw(img)
    for r, (name, pal) in enumerate(palettes):
        y = r * (sw + 8)
        d.text((4, y + sw // 2 - 6), name, fill=(0, 0, 0))
        for i, c in enumerate(pal[:10]):
            x = 160 + i * sw
            d.rectangle([x, y, x + sw - 2, y + sw], fill=c["hex"])
            d.text((x + 2, y + sw - 12), c["hex"], fill=(255, 255, 255))
    img.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", default=None)
    ap.add_argument("--step", type=float, default=0.25, help="seconds between analysis frames")
    ap.add_argument("--scene", type=float, default=0.30, help="ffmpeg scene-change threshold")
    a = ap.parse_args()

    out = a.out or os.path.splitext(a.video)[0] + "_analysis"
    os.makedirs(out, exist_ok=True)
    meta = probe(a.video)
    meta["loudness"] = loudness(a.video) if meta["audio"] else None
    print(f"[1/5] {meta['width']}x{meta['height']} @ {meta['fps']} fps, {meta['duration']:.2f}s")

    frames = extract_frames(a.video, os.path.join(out, "frames"), a.step)
    print(f"[2/5] {len(frames)} analysis frames")

    shots = detect_cuts(a.video, os.path.join(out, "cuts"), a.scene, meta["duration"])
    json.dump(shots, open(os.path.join(out, "cuts.json"), "w"), indent=2)
    lengths = [s["length"] for s in shots]
    meta["shots"] = {"count": len(shots), "avg_len": round(float(np.mean(lengths)), 2),
                     "min_len": min(lengths), "max_len": max(lengths)}
    print(f"[3/5] {len(shots)} shots, average {meta['shots']['avg_len']}s")

    os.makedirs(os.path.join(out, "sheets"), exist_ok=True)
    fpaths = [os.path.join(out, "frames", f) for _, f in frames]
    for i in range(0, len(fpaths), 36):
        contact_sheet(fpaths[i:i + 36], [f"{t:.2f}s" for t, _ in frames[i:i + 36]],
                      os.path.join(out, "sheets", f"frames_{i // 36 + 1:02d}.jpg"))
    contact_sheet([os.path.join(out, "cuts", s["frame"]) for s in shots],
                  [f"#{s['shot']} {s['start']:.2f}s ({s['length']:.2f}s)" for s in shots],
                  os.path.join(out, "sheets", "shots.jpg"))
    print("[4/5] contact sheets")

    glob_pal = kmeans_palette(sample_pixels(fpaths), k=10)
    per_shot = []
    for s in shots:
        p = os.path.join(out, "cuts", s["frame"])
        if os.path.exists(p):
            per_shot.append((f"shot {s['shot']}", kmeans_palette(sample_pixels([p]), k=6)))
    json.dump({"global": glob_pal, "per_shot": {n: p for n, p in per_shot}},
              open(os.path.join(out, "palette.json"), "w"), indent=2)
    palette_png([("GLOBAL", glob_pal)] + per_shot, os.path.join(out, "palette.png"))

    if meta["audio"]:
        run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-ac", "1", "-ar", "48000",
             os.path.join(out, "audio.wav")])
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=2)
    print("[5/5] palette + audio")

    tpl = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Brand",
                       "01_Reference_Analysis.md")
    with open(os.path.join(out, "REPORT_TEMPLATE.md"), "w") as f:
        f.write("# Measurements\n\n```json\n" + json.dumps(meta, indent=2) + "\n```\n\n")
        f.write("Global palette: " + ", ".join(c["hex"] for c in glob_pal) + "\n\n")
        if os.path.exists(tpl):
            f.write(open(tpl, encoding="utf-8").read())
    print("done ->", out)


if __name__ == "__main__":
    main()
