# Why Airplane Windows Are Round (8-bit Short)

Vertical 1080 x 1920, 30 fps, about 63.5 s. Pictures are drawn in code at 270 x 480 and scaled 4x with nearest-neighbor.

- `script/script_v2.md`: approved script (9 lines, 180 words). `script/faa_G-ALYV_extract.txt`: text of the FAA Lessons Learned page used for the fact check.
- `audio/vo_george_v1/`: the recorded narration (ElevenLabs voice "George" via vidIQ).
- `tools/prep_voice.py`: trims long pauses, applies a speed-up of at most 10%, and writes `audio/voice_final.wav` plus `timeline/voice.json` (line and word timings estimated from the pauses).
- `timeline/beats.json`: the one editable timeline (scenes, cues, sound effects). Its cues point at words in the narration.
- `render/`: the pixel renderer (`pixel.js`, `font.js`), scenes (`scenes.js`), timeline resolver (`timeline.js`), and Node entry point (`render.mjs`).
- `audio/mix.py`: generates the effects and an original chiptune bed, then mixes them under the voice and measures loudness (`audio/levels.json`).

Requirements: Node 22, Python 3 with numpy, ffmpeg with libx264.

```bash
python3 tools/prep_voice.py
node render/render.mjs --timeline
python3 audio/mix.py
node render/render.mjs --out renders/v1/_pic.mp4
ffmpeg -i renders/v1/_pic.mp4 -i audio/mix_final.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -movflags +faststart renders/v1/why-airplane-windows-are-round.mp4
```

The stress diagrams are illustrative, not a measured simulation, and say so on screen.
