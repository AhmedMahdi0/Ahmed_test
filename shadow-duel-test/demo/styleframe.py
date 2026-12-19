"""Shadow Duel style frame: Lantern lake at dusk, the clash between YOU and OLD YOU.

    python styleframe.py [out.png] [scale] [samples]
Writes the raw render and <out>.json with the label anchors, for overlay.py.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import sd_lib as sd

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath('styleframe_raw.png')
SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
SAMPLES = int(sys.argv[3]) if len(sys.argv) > 3 else 48

s = sd.reset_scene(int(1080 * SCALE), int(1920 * SCALE), SAMPLES)

# ---------------------------------------------------------------- light and air
sd.sky_world([(0.0, '#F2A7A0'), (0.06, '#E58FA8'), (0.22, '#9A6AA8'), (0.5, '#4A3A78'), (0.85, '#2B2F5C')],
             ground_light='#5A4A80')
sd.sun((52, 0, -38), 4.2, '#FFE9D6')           # key: front-left, high
sd.sun((-70, 0, 170), 2.2, '#FFB3C0', shadow=False)  # rose back light from the sunset
sd.fog_box((0, 34, 6), (90, 52, 16), '#D9A5C4', 0.018)

# ---------------------------------------------------------------- the set: Lantern lake
water = sd.box((0, 25, 0.0), (120, 80, 0.12))
wm = bpy.data.materials.new('water'); wm.use_nodes = True
bsdf = wm.node_tree.nodes.get('Principled BSDF')
bsdf.inputs['Base Color'].default_value = sd.hexc('#2A2046')
bsdf.inputs['Roughness'].default_value = 0.025
water.data.materials.append(wm)
WATER_Z = 0.06

# sunset disc and its halo, far behind the clash
bpy.ops.mesh.primitive_circle_add(vertices=64, radius=7.5, fill_type='NGON', location=(0.4, 70, 8.5), rotation=(math.pi / 2, 0, 0))
bpy.context.object.data.materials.append(sd.flat('sundisc', '#FFE2C2', 1.15))
bpy.ops.mesh.primitive_circle_add(vertices=64, radius=12, fill_type='NGON', location=(0.4, 70.5, 8.5), rotation=(math.pi / 2, 0, 0))
bpy.context.object.data.materials.append(sd.flat('sunhalo', '#FFC6B8', 1.0, 0.25))

# far hills: three flat stage layers, lighter with distance
random.seed(7)
for y, col, n, hmax in ((60, '#B98AB8', 7, 9), (45, '#7E5C9C', 8, 7), (32, '#4B3A70', 7, 5)):
    mat = sd.flat('hill%d' % y, col)
    for i in range(n):
        x = -30 + i * (60 / (n - 1)) + random.uniform(-3, 3)
        if abs(x) < 6 and y == 60:
            continue  # keep the sun clear
        bpy.ops.mesh.primitive_cone_add(vertices=random.choice((5, 6, 7)), radius1=random.uniform(6, 10), radius2=0,
                                        depth=random.uniform(hmax * 0.6, hmax), location=(x, y, 0))
        o = bpy.context.object
        o.scale = (1, 0.4, 1)
        o.data.materials.append(mat)

# the pier the hero stands on
wood = sd.toon('wood', '#3A2632', '#6B4A50', '#9A6E64')
PIER_TOP = 0.32
deck = []
for i in range(9):
    deck.append(sd.box((-4.6 + i * 0.42, 0.2, PIER_TOP - 0.05), (0.38, 2.2, 0.1)))
pier = sd.join(deck, 'deck'); sd.give(pier, wood, 0.015, smooth=False)
posts = [sd.tube((x, y, -0.3), (x, y, PIER_TOP - 0.08), 0.07) for x in (-4.4, -2.7, -1.0) for y in (-0.8, 1.2)]
sd.give(sd.join(posts, 'posts'), wood, 0.015)

# stone lantern on the pier (gold, never ember)
stone = sd.toon('stone', '#4A4460', '#7A7290', '#A8A0B8')
sl = [sd.box((-3.3, 0.9, PIER_TOP + 0.25), (0.14, 0.14, 0.5)), sd.box((-3.3, 0.9, PIER_TOP + 0.55), (0.34, 0.34, 0.1)),
      sd.box((-3.3, 0.9, PIER_TOP + 0.95), (0.46, 0.46, 0.08))]
sd.give(sd.join(sl, 'stonelantern'), stone, 0.015, smooth=False)
bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.4, depth=0.25, location=(-3.3, 0.9, PIER_TOP + 1.12), rotation=(0, 0, math.pi / 4))
sd.give(bpy.context.object, stone, 0.015, smooth=False)
glow = sd.box((-3.3, 0.9, PIER_TOP + 0.75), (0.26, 0.26, 0.3)); glow.data.materials.append(sd.flat('lampglow', sd.GOLD, 5))
pl = bpy.data.lights.new('lamp', 'POINT'); pl.energy = 60; pl.color = sd.hexc(sd.GOLD)[:3]
po = bpy.data.objects.new('lamp', pl); bpy.context.collection.objects.link(po); po.location = (-3.3, 0.6, PIER_TOP + 0.8)

# a twisted plum tree behind the shadow's side
bark = sd.toon('bark', '#1E1428', '#33223F', '#4A3358')
leaf = sd.toon('leaf', '#2A1A3A', '#4E2F62', '#7A4C8C')
pts = [(3.6, 5.0, 0.0), (3.4, 5.0, 1.6), (2.7, 5.0, 3.0), (1.6, 5.0, 4.0)]
tr = [sd.tube(pts[i], pts[i + 1], 0.22 - i * 0.05) for i in range(3)] + [sd.ball(pts[i], 0.22 - i * 0.05) for i in (1, 2)] + [sd.tube((3.2, 5, 2.2), (4.6, 5, 3.6), 0.09)]
sd.give(sd.join(tr, 'trunk'), bark, 0.02)
for c, r in (((1.3, 5.2, 4.2), 1.0), ((2.4, 5.0, 4.5), 0.9), ((0.4, 5.3, 3.8), 0.7), ((4.7, 5.0, 3.9), 0.8), ((3.6, 5.2, 4.8), 0.7)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=c)
    o = bpy.context.object; o.scale = (1.0, 0.65, 0.55)
    sd.give(o, leaf, 0.025, smooth=False)

# floating lanterns on the lake (gold)
lmat = sd.flat('lantern', sd.GOLD, 5)
random.seed(11)
for i in range(26):
    y = random.uniform(3, 34)
    x = random.uniform(-7, 7) * (1 + y / 25)
    lb = sd.box((x, y, WATER_Z + 0.08), (0.22, 0.22, 0.18))
    lb.data.materials.append(lmat)

# ---------------------------------------------------------------- the cast
hero_body = sd.toon('hero_body', '#A9A3BE', '#DED7CE', sd.BONE)
hero_cloth = sd.toon('hero_cloth', '#191B38', sd.INDIGO, '#424A86')
scarf = sd.toon('scarf', '#B5400F', sd.EMBER, '#FF9A5C', emit=1.25)
steel = sd.toon('steel', '#7A8298', '#C3CAD8', '#F6F8FB')
grip = sd.toon('grip', '#8A2E08', '#D2541F', sd.EMBER)
ink = sd.ink_mat()

sh_body = sd.toon('shadow_body', sd.OBSIDIAN, '#161A26', '#20263A', rim=sd.TEAL, rim_strength=2.2)
sh_cloth = sd.toon('shadow_cloth', sd.OBSIDIAN, '#131622', '#1C2132', rim=sd.TEAL, rim_strength=1.6)
ash = sd.toon('ash', '#24272F', '#3A3E48', '#555A66')
sh_eye = sd.flat('shadow_eye', sd.TEAL, 5)
sh_blade = sd.flat('shadow_blade', '#9FF6EC', 4)

HERO_ROOT = (-1.18, 0.0, PIER_TOP)
SHADOW_ROOT = (1.18, 0.0, WATER_Z - 0.06)
hero_scarf = [(0.10, 1.50, 0.04), (-0.25, 1.58, 0.10), (-0.62, 1.47, 0.14), (-0.98, 1.64, 0.12),
              (-1.34, 1.52, 0.06), (-1.66, 1.70, 0.0), (-1.95, 1.60, -0.04)]
shadow_scarf = [(0.10, 1.50, 0.04), (-0.22, 1.40, 0.10), (-0.48, 1.28, 0.12), (-0.70, 1.33, 0.10)]

hero = sd.build_figure('hero', HERO_ROOT, +1, hero_body, hero_cloth, ink, steel, grip,
                       scarf_mat=scarf, scarf_pts=hero_scarf)
shadow = sd.build_figure('shadow', SHADOW_ROOT, -1, sh_body, sh_cloth, sh_eye, sh_blade, sh_body,
                         scarf_mat=ash, scarf_pts=shadow_scarf)

# where the blades cross (x-z plane)
P = sd.POSES['clash']['blade']
def line(root, facing):
    a = Vector((root[0] + facing * P[0][0], root[2] + P[0][1]))
    b = Vector((root[0] + facing * P[1][0], root[2] + P[1][1]))
    return a, b
(a1, b1), (a2, b2) = line(HERO_ROOT, 1), line(SHADOW_ROOT, -1)
d1, d2 = b1 - a1, b2 - a2
t = ((a2 - a1).x * d2.y - (a2 - a1).y * d2.x) / (d1.x * d2.y - d1.y * d2.x)
X = a1 + d1 * t
CLASH = (X.x, -0.08, X.y)
sd.spark(CLASH, 0.42)

# effects: embers around the hero, teal motes and smoke off the shadow, ripples at its feet
sd.embers(80, ((-3.2, 0.9), (-1.2, 1.2), (0.4, 4.2)), seed=3)
sd.embers(30, ((-1.0, 0.6), (-0.6, 0.4), (1.2, 2.4)), seed=5, rmin=0.008, rmax=0.018, strength=2.2, name='sparks', color='#FFD9A0')
sd.embers(40, ((0.6, 2.6), (-0.4, 1.0), (0.3, 3.4)), color=sd.TEAL, seed=9, rmin=0.008, rmax=0.02, strength=1.6, name='motes')
sd.ripples((SHADOW_ROOT[0], 0.0, WATER_Z + 0.07), (0.45, 0.85, 1.3), strength=1.0, alpha=0.45)

# ---------------------------------------------------------------- camera and render
sd.camera((0.0, -13.0, 2.3), (0.0, 0.0, 2.55), lens=50)
s.render.filepath = OUT
bpy.ops.render.render(write_still=True)

anchors = sd.to_pixels([hero['head_top'], shadow['head_top'], CLASH])
with open(os.path.splitext(OUT)[0] + '.json', 'w') as f:
    json.dump({'you': anchors[0], 'old_you': anchors[1], 'clash': anchors[2],
               'size': [s.render.resolution_x, s.render.resolution_y]}, f)
print('done', OUT)
