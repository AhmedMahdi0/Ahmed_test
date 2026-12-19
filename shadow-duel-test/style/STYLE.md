# Shadow Duel — Style Prompt

Made from a blank page; techniques from 2.5D Pixel Art (hd-2d) in Lemo-Opuscar, with moves borrowed from Silhouette Rhythm (silhouette-rhythm) and Stick-figure Explainer (stick-explainer). Picture rendered in Blender, not in the library's browser engine.
Default size: 1080×1920.

> A toon-shaded low-poly diorama, shot like a stage from the side, where a bone-white hero with an ember scarf fights a smoke-and-teal copy of themself. One idea per screen, one floating word, and a freeze on the beat that decides it.
> References (grammar only): vertical motivational "you vs your old self" shorts (one word per screen, labels over heads, a montage of places as progress); stylised 3D toon films (three-tone ramps, ink outlines, volumetric haze); samurai cinema (the stillness before the cut, the cut after the sound). Copy none of their characters, places, layouts, typefaces or music, and never name them in the film.

## 1. Essence, and what it is not

- **Two of the same person.** The hero (YOU) and the shadow (OLD YOU) share one silhouette and one rig: an egg-shaped head with two short eye dashes, a single-line torso and limbs, wide trousers. Only material separates them. The shadow repeats the hero's motion a few frames late, until the story breaks the mirror.
- **The scarf is the signature.** The hero's long ember scarf is the only saturated warm thing on screen. It trails the motion, shows wind and emotion, and grows longer as the hero grows.
- **A stage, not a world.** Each place is a compact low-poly diorama on a base, seen side-on like theatre, with fog closing the distance. The figures act in the middle third.
- **One word per screen.** A label card over a head, or a single headline of three words at most. The words carry the argument; the picture acts it.
- **The freeze.** On the key beat everything stops (figures, blades, embers in mid-air) except the sky and the haze, which keep drifting.

Not Stick-figure Explainer (it is 3D, lit, and has a costume and a scarf; no paper ground), not a 3D cartoon feature (no faces, no mouths, no subsurface skin), not 2.5D Pixel Art (no pixels or dither; smooth toon ramps), not a game cutscene (no HUD, no health bars).

## 2. Materials & rendering

- **Renderer**: Blender EEVEE (Cycles CPU as fallback), 1080×1920, 30 fps. Everything is built in Python (`bpy`) from primitives: no imported characters or scanned assets.
- **Toon ramp**: every surface goes through a three-step ramp (shadow, mid, light) driven by diffuse light. The steps are hard-edged with a few percent of softness. In EEVEE: Diffuse → Shader to RGB → Color Ramp (constant). In Cycles: the same ramp driven by the light vector dotted with the normal.
- **Outlines**: inverted-hull shells (Solidify, flipped normals, back-face-only ink material), ≈ 1.5–2 % of figure height. Ink is near-black blue (#14161F), never pure black.
- **Hero**: matte bone white with a cool shadow step; trousers indigo; scarf ember, a little emissive so it never goes dull in shadow. The scarf is a chain of bones or a cloth strip, animated with a lagging sine plus wind.
- **Shadow twin**: obsidian body with a Fresnel teal rim (emission), a noise-displaced smoke shell around it, and a torn ash scarf. It glows more as it weakens.
- **Sets**: low-poly primitives with flat or nearly flat shading: stepped rock, box houses with prism roofs, cylinder bamboo, plane water with a reflective satin finish. Lightness jittered a few percent per piece.
- **Air**: a volume with depth fog in every scene, one strong back or rim light, and ember particles (small emissive quads) that rise and drift.
- **Post**: bloom on emissives, a light vignette, and a warm or cool grade per place. No film grain and no chromatic aberration.

## 3. Colour logic

- **Ember belongs to the hero and teal belongs to the shadow.** They never swap, and no set uses either as a large area. The viewer reads who is winning from colour alone.
- The ground of each place is one hue family (dusk violet, canyon rust, cedar green, snow blue, gold summit) at mid to low saturation, darker towards the bottom of the frame.
- Values: figures read in silhouette against their ground: the hero lighter than the set, the shadow darker than it.
- White (bone) is reserved for the hero and for on-screen words.
- Example palette: Ember #FF6B2C, Bone #F2EDE4, Ink #14161F, Indigo #2B2F5C, Ghost teal #38E1D0, Obsidian #0E1016, Dusk rose #E58FA8, Lantern gold #F4C26B, Moss #5E8C61.

## 4. Type & subtitles

- **Headline**: Bebas Neue (OFL), all caps, at most three words, 110–180 px at 1080 wide, bone on the scene, in the top third. It appears with a hard cut, never a typewriter.
- **Label cards**: Bebas Neue 34–44 px on a small rounded card with a pointer, above the head: the hero's card is bone with ink text, and the shadow's is obsidian with teal text and a teal border. Cards follow the head and stay level.
- **Micro text** (day counters, small captions): Inter Medium 28–34 px.
- English on screen. Hold each word for at least max(1.2 s, reading time + 0.4 s); a headline holds through the cut that follows it.
- Watermark: small, bottom centre, 40 % opacity.

## 5. Motion quality

- **Characters animate on twos** (12 drawings a second) for a hand-made feel; the camera, the fog, the embers and the scarf run on ones.
- Easing: quick anticipation, fast action, long settle. Strikes take 3–4 frames; the hold before a strike lasts 8–20 frames.
- **Hit-stop**: 3–4 frames held on contact, with one white flash frame.
- The shadow's delay is 4–8 frames. Shortening it to zero means the two are now equal; breaking it means the hero has moved past it.
- Things appear by stepping into frame or rising from water or smoke, never by fading in from nothing. The shadow leaves by breaking into embers.
- What never moves: the horizon line within a shot, and the label cards relative to their heads.

## 6. Camera grammar

| Move | What it expresses | Can serve |
|---|---|---|
| Side-on locked stage | the facts, plainly | a stand-off; a lesson; a counter ticking |
| Slow push-in (≈ 5 % per second) | pressure building | the hold before a strike; a decision |
| Snap zoom on contact | impact | a hit; a realisation; a word landing |
| Lateral truck with the walker | effort over time | training; a journey; days passing |
| Low angle, sky filling the frame | arrival | a summit; a victory; a new day |
| Pull-back to the whole diorama | perspective | one small person in a big task; an ending |

Framing: figures in the middle third, heads below the label safe zone (top 22 %), nothing important in the bottom 15 % (platform UI). Transitions: hard cuts on the beat, a white flash on hits, and a whip pan between places. No dissolves except into the final loop.

## 7. Sound palette

- **Music**: taiko and low drums, a breathy bamboo-flute lead (synthesised), plucked koto-like strings, and a deep sub on the downbeats. The score is built on a beat grid so cuts and strikes land on it.
- **Silence as a tool**: before the decisive strike, the music cuts to wind plus one heartbeat; the hit brings it back.
- **Foley**: steel draw and ring, whooshes on whip pans, cloth flaps for the scarf, footsteps on wood, stone, snow and water, water drip when the shadow rises, and a soft crackle for embers.
- **Mix**: drums and hits forward, ambience beds per place crossfaded on cuts, −14 LUFS. No voice unless a film asks for one; if it does, a calm low narrator ducked 10 dB under it.

## 8. Native moves

- **The mirror.** The shadow copies the hero a few frames late; the gap is the story. *Fits content like:* a habit you are breaking; comparing this year with last year; a student and the master they will become.
- **The rise from the surface.** The shadow forms out of water, smoke or a puddle under the hero's feet. *Fits content like:* temptation returning; a doubt at night; an old mistake resurfacing.
- **The growing scarf.** The scarf is longer in each new place, which works as a progress bar the viewer never has to read. *Fits content like:* days of practice; savings growing; a streak.
- **The freeze on the key beat.** Everything stops but the sky and the haze, and the headline lands. *Fits content like:* the moment of choice; a lesson's thesis; the last second of a race.
- **The ember break.** The defeated shadow comes apart into embers that rise into the light. *Fits content like:* letting go of an old self; a fear dissolving; finishing a hard chapter.
- **Seasons as progress.** Each cut changes place and season while the duel continues mid-motion. *Fits content like:* a year of training; a project's phases; growing up.

## 9. Pitfalls of the medium

- **Shader to RGB does not exist in Cycles** → drive the ramp from a light-vector dot product, or render with EEVEE.
- **Outlines vanish on thin limbs** → set the hull thickness per object, thicker on limbs than on the body.
- **The shadow disappears in dark scenes** → raise its rim emission and keep the background a step lighter than its body.
- **The ember accent leaks** (orange lanterns, sunsets) → keep set lights gold or rose, never ember; desaturate any warm set colour that comes within 15° of the ember hue.
- **Fog flattens everything** → fog starts behind the figures; the stage plane stays clear.
- **Toon steps flicker on moving lights** → keep key lights static within a shot and animate only the camera and figures.
- **Headless rendering**: EEVEE needs an OpenGL context; in a container without a GPU, fall back to Cycles CPU at a low sample count with denoising.

## 10. Engine

In `demo/`: `sd_lib.py` holds the reusable recipes: `toon()` (three-step ramp, optional Fresnel rim), `flat()` (unlit colour), `outline()` (inverted-hull ink), `build_figure()` with the `POSES` table (the shared figure, eyes, katana, scarf ribbon), `embers()`, `spark()`, `ripples()`, `sky_world()` (the camera sees a gradient, the lighting sees one dim colour), `sun()`, `fog_box()`, `camera()`, and `to_pixels()` (label anchors). `styleframe.py` builds one whole place (Lantern lake) from nothing; `overlay.py` adds bloom, vignette, label cards and the headline. Run with `python` and the `bpy` module (Blender 5.3), or `blender -b -P`. Headless: EEVEE through Mesa's software OpenGL (`libegl1`, `libgl1-mesa-dri`).

## 11. Variation space

Each film decides the places, the order of seasons, how long the mirror holds, the words, the camera path and the ending. Three structures: a single stand-off in one place told in close-ups; a year in six places, cut on the beat; two timelines split left and right that meet in one frame. Three openings: the hero already on the ground; the shadow alone, waiting; a counter at DAY 1 over an empty stage. Three endings: the ember break into sunrise; the two standing side by side, now equal; the hero walking on as the camera pulls back to the whole diorama.

---

How our demo was made (story, shots, score, end card, build): [DEMO.md](DEMO.md). Read it after your treatment exists.
