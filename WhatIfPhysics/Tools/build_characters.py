"""
What If Physics - build the core cast (Blender 5.0). Renders nothing.

Rebuilt from the reference video "What If Friction Suddenly Disappeared?":
measured shapes, proportions and colours (see Brand/01_Reference_Analysis.md).
These are RECONSTRUCTIONS from a 720x1278 video, not the original files.

Each character = identity (body shape, skin, face) that never changes
               + costumes that change with the episode's world.
Costume 0 = "Kingdom" (as in the reference), costume 1 = "City" (civilian).
Every costume keeps the character's signature colour.

Usage (Windows):
  "C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe" -b --factory-startup -P build_characters.py
  (optional) ... -P build_characters.py -- Merchant King
Output: ../Characters/CH_<Name>.blend
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wip_charkit as K  # noqa: E402

OUT = os.path.normpath(os.path.join(HERE, "..", "Characters"))

GOLD = "#D9A93E"
WHITE_CLOTH = "#F3EFE6"


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    scn.render.engine = "BLENDER_EEVEE"
    scn.unit_settings.system = "METRIC"


def collections(name, costumes):
    root = bpy.data.collections.new("CH_" + name)
    bpy.context.scene.collection.children.link(root)
    base = bpy.data.collections.new(name + "_Base")
    face = bpy.data.collections.new(name + "_Face")
    root.children.link(base)
    root.children.link(face)
    cos = []
    for c in costumes:
        cc = bpy.data.collections.new(f"{name}_Costume_{c}")
        root.children.link(cc)
        cos.append(cc)
    return root, base, face, cos


def outlined(ob, coll, rig, bone, t):
    ol = K.add_outline(ob, coll, t)
    K.parent_to_bone(ob, rig, bone)
    K.parent_to_bone(ol, rig, bone)
    return ob, ol


def hands(name, coll, rig, skin, r, x, z, t):
    out = []
    for side, sx in (("L", x), ("R", -x)):
        h = K.uv_ball(f"{name}_Hand.{side}", r, skin, coll)
        h.location = (sx, -0.02, z)
        bpy.context.view_layer.update()
        out += outlined(h, coll, rig, f"hand.{side}", t)
    return out


def band(name, body, z0, z1, inflate, hexcol, coll, rig, t, rough=0.6):
    m = K.material("MAT_" + name, hexcol, rough=rough)
    b = K.shell_band(name, body, z0, z1, inflate, m, coll)
    return outlined(b, coll, rig, "body", t)


def costume_objects(coll):
    return list(coll.all_objects)


def finish(name, rig, costume_colls, defaults, costume_names):
    for i, cc in enumerate(costume_colls):
        K.costume_switch(costume_objects(cc), rig, i)
    for k, v in defaults.items():
        rig[k] = v
    rig["costume_names"] = ", ".join(f"{i}={n}" for i, n in enumerate(costume_names))
    rig["wip_note"] = "Reconstructed from the reference video; not the original asset."
    bpy.context.view_layer.update()
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"CH_{name}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print("saved", path)


# ============================================================================ helpers

def pose_hand(rig, side, target):
    """Hold a hand at a position (armature space) in the saved pose."""
    pb = rig.pose.bones[f"hand.{side}"]
    pb.matrix = Matrix.Translation(Vector(target)) @ pb.bone.matrix_local.to_3x3().to_4x4()
    bpy.context.view_layer.update()


def on_face(body, x, z, out):
    """A point in front of the body's surface at face coordinates (x, z)."""
    fr = K._surface_frame(body, x, z)
    n = fr.to_3x3() @ Vector((0, -1, 0))
    return fr.translation + n * out


def top_z(ob):
    return max((ob.matrix_world @ v.co).z for v in ob.data.vertices)


# ============================================================================ cast
# Measurements: Reference/analysis (frames at 5.9 s, 9.6 s, 15.4 s, 31.4 s,
# 36.1 s, 37.4 s, 38.9 s), relative to each body's height.

def build_merchant():
    """Merchant: rounded cube, short fez with black tassel, handlebar mustache,
    burgundy vest under a gold ring, white placket with gold buttons."""
    N, H = "Merchant", 1.0
    t = K.OUTLINE_PX_AT_1M * H
    root, base, face_c, (kng, city) = collections(N, ["Kingdom", "City"])
    rig = K.build_rig(N, root, H, 0.66, 0.30)
    skin = K.material("MAT_Merchant_Skin", "#E4A97C", rough=0.4)
    body = K.rounded_box(f"{N}_Body", 1.02, 0.88, H, 0.24, skin, base)
    bpy.context.view_layer.update()
    F = K.Face(body, face_c, rig, H, prefix=f"{N}_")
    for side, sx in (("L", 0.17), ("R", -0.17)):
        F.eye(side, sx, 0.57, 0.122, 0.084, pupil=0.55, lid_col="#E4A97C", rim_w=0.02, look=(0.0, 0.3))
        F.brow(side, sx * 1.05, 0.705, 0.14, 0.056, arch=0.14)
    stache = lambda sg: [(0.0, 0.0), (sg * 0.07, 0.006), (sg * 0.14, -0.022), (sg * 0.185, -0.045),
                         (sg * 0.205, -0.022)]
    for side, sg in (("L", 1), ("R", -1)):
        F.decal(f"Mustache.{side}", K.stroke_pts(stache(sg), 0.072, taper=(1.0, 0.45)), K.INK, (0.0, 0.43), 4)
    F.mouth_set(0.0, 0.365, 0.13)
    F.tears(0.30, 0.50, 0.03)
    outlined(body, base, rig, "body", t)
    hands(N, base, rig, skin, 0.1, 0.66, 0.30, t * 0.8)

    # --- costume 0: Kingdom (as in the reference)
    vest, _ = band(f"{N}_K_Vest", body, None, 0.30, 0.018, "#9C1B33", kng, rig, t)
    band(f"{N}_K_GoldRing", body, 0.285, 0.335, 0.034, GOLD, kng, rig, t, rough=0.3)
    Fk = K.Face(vest, kng, rig, H, prefix=f"{N}_K_")
    Fk.decal("Shirt", [(-0.05, -0.135), (0.05, -0.135), (0.05, 0.135), (-0.05, 0.135)], WHITE_CLOTH,
             (0.0, 0.15), 1, target=vest)
    for i, z in enumerate((0.08, 0.15, 0.22)):
        Fk.decal(f"Button{i}", K.ellipse_pts(0.014, 0.014), GOLD, (0.0, z), 2, target=vest)
    fez_m = K.material("MAT_Merchant_Fez", "#C42B44", rough=0.55)
    fez = K.lathe(f"{N}_K_Fez", [(0, 0), (0.15, 0), (0.15, 0.01), (0.135, 0.19), (0.126, 0.198), (0, 0.2)],
                  fez_m, kng)
    fez.location = (0, 0.05, H - 0.012)
    ink = K.material("MAT_Ink_Solid", K.INK, rough=0.6)
    cord = K.tube(f"{N}_K_FezTassel", [(0.0, 0.05, H + 0.19), (0.09, 0.03, H + 0.195), (0.15, 0.0, H + 0.15),
                                       (0.16, -0.02, H + 0.08)], 0.012, ink, kng)
    tip = K.uv_ball(f"{N}_K_FezTasselEnd", 0.024, ink, kng, scale=(1, 1, 1.5))
    tip.location = (0.16, -0.02, H + 0.065)
    bpy.context.view_layer.update()
    outlined(fez, kng, rig, "hat", t * 0.8)
    K.parent_to_bone(cord, rig, "hat")
    K.parent_to_bone(tip, rig, "hat")

    # --- costume 1: City shopkeeper (white shirt, burgundy apron, flat cap)
    shirt, _ = band(f"{N}_C_Shirt", body, None, 0.34, 0.016, WHITE_CLOTH, city, rig, t)
    Fc = K.Face(shirt, city, rig, H, prefix=f"{N}_C_")
    Fc.decal("Apron", [(-0.22, -0.15), (0.22, -0.15), (0.19, 0.15), (-0.19, 0.15)], "#9C1B33", (0.0, 0.16), 1,
             target=shirt)
    Fc.decal("ApronPocket", [(-0.08, -0.04), (0.08, -0.04), (0.08, 0.04), (-0.08, 0.04)], "#741528", (0.0, 0.11), 2,
             target=shirt)
    cap_m = K.material("MAT_Merchant_FlatCap", "#5E626B", rough=0.8)
    cap = K.lathe(f"{N}_C_FlatCap", [(0, 0), (0.33, 0), (0.33, 0.03), (0.29, 0.09), (0.17, 0.12), (0, 0.125)],
                  cap_m, city)
    cap.location = (0, 0.03, H - 0.01)
    brim = K.uv_ball(f"{N}_C_CapBrim", 0.2, cap_m, city, scale=(1.0, 0.65, 0.12))
    brim.location = (0, -0.30, H + 0.02)
    capband = K.lathe(f"{N}_C_CapBand", [(0, 0), (0.335, 0), (0.335, 0.03), (0, 0.03)],
                      K.material("MAT_Merchant_CapBand", "#9C1B33"), city)
    capband.location = (0, 0.03, H - 0.006)
    bpy.context.view_layer.update()
    for o in (cap, brim, capband):
        outlined(o, city, rig, "hat", t * 0.7)

    finish(N, rig, [kng, city], {"lid": 0.38, "mouth": 0}, ["Kingdom", "City"])


def build_king():
    """King: pale bread-loaf body (front slopes back), small gold crown with red
    jewels on its points, thick ermine roll with ink dashes, purple hem, front gem."""
    N, H = "King", 1.12
    t = K.OUTLINE_PX_AT_1M * 1.0
    root, base, face_c, (kng, city) = collections(N, ["Kingdom", "City"])
    rig = K.build_rig(N, root, H, 0.62, 0.36)
    skin = K.material("MAT_King_Skin", "#F4CFAE", rough=0.4)
    body = K.rounded_box(f"{N}_Body", 1.1, 0.95, H, 0.38, skin, base, top_scale=0.8, top_scale_y=0.5,
                         top_shift_y=0.2)
    bpy.context.view_layer.update()
    F = K.Face(body, face_c, rig, 1.0, prefix=f"{N}_")
    for side, sx in (("L", 0.145), ("R", -0.145)):
        F.eye(side, sx, 0.41, 0.095, 0.1, pupil=0.5, lid_col="#F4CFAE", rim_w=0.02)
        F.brow(side, sx * 1.05, 0.555, 0.15, 0.07, arch=0.0)
    F.mouth_set(0.0, 0.27, 0.24, teeth_cols=5, teeth_h=0.2)
    F.tears(0.21, 0.40, 0.028)
    outlined(body, base, rig, "body", t)
    hands(N, base, rig, skin, 0.1, 0.62, 0.36, t * 0.8)

    # --- costume 0: Kingdom
    hem, _ = band(f"{N}_K_Hem", body, None, 0.065, 0.024, "#4E2A86", kng, rig, t)
    fur, _ = band(f"{N}_K_Ermine", body, 0.05, 0.19, 0.055, "#FCFAF1", kng, rig, t, rough=0.85)
    Fk = K.Face(fur, kng, rig, 1.0, prefix=f"{N}_K_")
    for i, x in enumerate((-0.40, -0.30, -0.20, -0.10, 0.0, 0.10, 0.20, 0.30, 0.40)):
        Fk.decal(f"ErmineDash{i}", K.ellipse_pts(0.008, 0.02), K.INK, (x, 0.10 + 0.015 * (i % 2)), 1, target=fur)
    Fh = K.Face(hem, kng, rig, 1.0, prefix=f"{N}_K_")
    Fh.decal("HemGem", K.ellipse_pts(0.022, 0.026), "#E0642C", (0.0, 0.032), 2, target=hem)
    gold = K.material("MAT_Gold", GOLD, rough=0.28, spec=0.6)
    ruby = K.material("MAT_Ruby", "#E02A2A", rough=0.2, spec=0.6)
    tz = top_z(body)
    crown = K.lathe(f"{N}_K_Crown", [(0, 0), (0.115, 0), (0.125, 0.05), (0, 0.05)], gold, kng)
    cy = 0.2
    crown.location = (0, cy, tz - 0.02)
    parts = [crown]
    for i in range(6):
        a = 2 * math.pi * i / 6 - math.pi / 2
        pt = K.lathe(f"{N}_K_CrownPoint{i}", [(0, 0), (0.03, 0), (0, 0.1)], gold, kng, segs=16)
        pt.location = (0.105 * math.cos(a), cy + 0.105 * math.sin(a), tz + 0.025)
        jw = K.uv_ball(f"{N}_K_CrownJewel{i}", 0.02, ruby, kng)
        jw.location = (0.105 * math.cos(a), cy + 0.105 * math.sin(a), tz + 0.13)
        parts += [pt, jw]
    bpy.context.view_layer.update()
    for o in parts:
        outlined(o, kng, rig, "hat", t * 0.5)

    # --- costume 1: City "boss" (navy suit, white collar, purple tie, gold medal)
    suit, _ = band(f"{N}_C_Suit", body, None, 0.24, 0.022, "#22304F", city, rig, t)
    Fc = K.Face(suit, city, rig, 1.0, prefix=f"{N}_C_")
    Fc.decal("Collar", [(-0.11, 0.05), (0.11, 0.05), (0.0, -0.08)], WHITE_CLOTH, (0.0, 0.19), 1, target=suit)
    Fc.decal("Tie", [(-0.025, 0.04), (0.025, 0.04), (0.04, -0.1), (0.0, -0.14), (-0.04, -0.1)], "#4E2A86",
             (0.0, 0.17), 2, target=suit)
    Fc.decal("Medal", K.ellipse_pts(0.035, 0.035), GOLD, (0.24, 0.16), 1, target=suit)
    finish(N, rig, [kng, city], {"brow_angle": 0.4, "mouth": 4}, ["Kingdom", "City"])


def build_vizier():
    """Vizier: brown rounded four-sided pyramid with a lumpy white top, grey brows,
    sleepy eyes, white beard with a smirk and a green drop gem, green hem with a
    gold band; one hand strokes the beard (it is a hand, not a nose)."""
    N, H = "Vizier", 1.0
    t = K.OUTLINE_PX_AT_1M
    root, base, face_c, (kng, city) = collections(N, ["Kingdom", "City"])
    rig = K.build_rig(N, root, H, 0.62, 0.30)
    skin = K.material("MAT_Vizier_Skin", "#8A5B41", rough=0.42)
    body = K.rounded_box(f"{N}_Body", 1.3, 1.15, H, 0.24, skin, base, top_scale=0.3)
    bpy.context.view_layer.update()
    F = K.Face(body, face_c, rig, 1.0, prefix=f"{N}_")
    for side, sx in (("L", 0.15), ("R", -0.15)):
        F.eye(side, sx, 0.46, 0.1, 0.082, pupil=0.55, lid_col="#8A5B41", rim_w=0.018, look=(0.0, 0.2))
        F.brow(side, sx * 1.08, 0.6, 0.14, 0.058, arch=0.05, hexcol="#9A9590")
    hem_top = 0.2

    def rel(pts, cz):
        return [(x, z - cz) for x, z in pts]

    bw = 0.18
    upper = [(-bw, hem_top), (bw, hem_top), (bw, 0.335), (0.09, 0.355), (0.0, 0.33), (-0.09, 0.355),
             (-bw, 0.335)]
    # both beard pieces are anchored on the hem line so their edges meet exactly
    F.decal("BeardInk", rel(K.offset_poly(upper, 0.014), hem_top), K.INK, (0.0, hem_top), 0)
    F.decal("Beard", rel(upper, hem_top), "#F1ECE4", (0.0, hem_top), 1)
    F.mouth_set(0.0, 0.3, 0.19)
    F.tears(0.22, 0.40, 0.026)
    outlined(body, base, rig, "body", t)
    hands(N, base, rig, K.material("MAT_Vizier_Hand", "#8A5B41"), 0.085, 0.62, 0.30, t * 0.8)
    # rest pose from the reference: right hand at the beard, left hand raised
    pose_hand(rig, "R", on_face(body, -0.17, 0.22, 0.085))
    pose_hand(rig, "L", (0.55, -0.05, 0.82))
    tz = top_z(body)

    def tip_lumps(prefix, hexcol, coll):
        m = K.material(f"MAT_{prefix}", hexcol, rough=0.75)
        lumps = [((0.0, 0.0, 0.0), 0.10), ((0.075, -0.035, -0.06), 0.075), ((-0.08, -0.02, -0.055), 0.078),
                 ((0.0, -0.075, -0.05), 0.07), ((0.04, 0.07, -0.05), 0.07), ((-0.05, 0.06, -0.06), 0.068)]
        k = 1.4  # the top is wider than a sharp cone's: scale the cluster to it
        lumps = [((o[0] * k, o[1] * k, o[2] * k), r * k) for o, r in lumps]
        for i, (off, r) in enumerate(lumps):
            b_ = K.uv_ball(f"{N}_{prefix}{i}", r, m, coll)
            b_.location = (off[0], off[1], tz - 0.035 + off[2])
            bpy.context.view_layer.update()
            outlined(b_, coll, rig, "body", t * 0.6)

    def lower_beard(cos_band, coll, pre):
        Fb = K.Face(cos_band, coll, rig, 1.0, prefix=pre)
        lower = [(-bw, hem_top + 0.02), (-bw, 0.11), (0.0, 0.02), (bw, 0.11), (bw, hem_top + 0.02)]
        ink_lo = K.offset_poly(lower, 0.014)
        ink_lo = [(x, min(z, hem_top + 0.02)) for x, z in ink_lo]
        Fb.decal("BeardLowerInk", rel(ink_lo, hem_top), K.INK, (0.0, hem_top), 2, target=cos_band)
        Fb.decal("BeardLower", rel(lower, hem_top), "#F1ECE4", (0.0, hem_top), 3, target=cos_band)
        drop = [(0.022 * math.sin(a) * math.sin(a / 2), 0.032 * math.cos(a))
                for a in [2 * math.pi * k / 24 for k in range(24)]]
        Fb.decal("Gem", [(x, -z - (hem_top - 0.09)) for x, z in drop], "#1F6B47", (0.0, hem_top), 4,
                 target=cos_band)

    # --- costume 0: Kingdom (lumpy white turban top, green hem with gold band)
    tip_lumps("K_Turban", "#EFEAE3", kng)
    hem, _ = band(f"{N}_K_Hem", body, None, hem_top, 0.026, "#2F6E4D", kng, rig, t)
    band(f"{N}_K_GoldBand", body, hem_top - 0.045, hem_top, 0.029, GOLD, kng, rig, t, rough=0.3)
    lower_beard(hem, kng, f"{N}_K_")

    # --- costume 1: City advisor (white hair top, green sweater, round glasses)
    tip_lumps("C_Hair", "#DAD7D2", city)
    sw, _ = band(f"{N}_C_Sweater", body, None, hem_top, 0.026, "#2F6E4D", city, rig, t, rough=0.9)
    lower_beard(sw, city, f"{N}_C_")
    Fc = K.Face(body, city, rig, 1.0, prefix=f"{N}_C_")
    for side, sx in (("L", 0.15), ("R", -0.15)):
        ring = [(0.11 * math.cos(2 * math.pi * k / 24), 0.085 * math.sin(2 * math.pi * k / 24)) for k in range(25)]
        Fc.decal(f"Glasses.{side}", K.stroke_pts(ring, 0.017, n=3), K.INK, (sx, 0.46), 7)
    Fc.decal("GlassesBridge", K.stroke_pts([(-0.035, 0.0), (0.0, 0.012), (0.035, 0.0)], 0.016), K.INK,
             (0.0, 0.48), 7)
    finish(N, rig, [kng, city], {"lid": 0.42, "mouth": 1}, ["Kingdom", "City"])


def build_porter():
    """Porter: round brown body, flat blue cap, ink belt line over an orange and
    white striped shirt, worried face looking up."""
    N, H = "Porter", 0.85
    t = K.OUTLINE_PX_AT_1M
    root, base, face_c, (kng, city) = collections(N, ["Kingdom", "City"])
    rig = K.build_rig(N, root, H, 0.62, 0.34)
    skin = K.material("MAT_Porter_Skin", "#7E4B33", rough=0.4)
    body = K.lathe(f"{N}_Body", K.ellipsoid_profile(0.52, H, flat_bottom=0.4), skin, base)
    bpy.context.view_layer.update()
    F = K.Face(body, face_c, rig, 1.0, prefix=f"{N}_")
    for side, sx, lx in (("L", 0.16, -0.15), ("R", -0.16, 0.15)):
        F.eye(side, sx, 0.47, 0.106, 0.135, pupil=0.47, lid_col="#7E4B33", rim_w=0.02, look=(lx, 0.3))
        F.brow(side, sx * 1.02, 0.64, 0.1, 0.032, arch=0.15)
    F.mouth_set(0.0, 0.335, 0.19)
    F.tears(0.27, 0.42, 0.03)
    outlined(body, base, rig, "body", t)
    hands(N, base, rig, skin, 0.095, 0.62, 0.34, t * 0.8)
    blue = "#3F74BB"
    orange, white = "#D9823F", "#F6EEE4"

    # --- costume 0: Kingdom (flat blue cap, striped shirt)
    band(f"{N}_K_Cap", body, 0.66, None, 0.04, blue, kng, rig, t)
    stripes = [(None, 0.06, orange), (0.06, 0.12, white), (0.12, 0.18, orange), (0.18, 0.24, white),
               (0.24, 0.30, orange)]
    for i, (z0, z1, c) in enumerate(stripes):
        band(f"{N}_K_Stripe{i}", body, z0, z1, 0.02, c, kng, rig, t * 0.35)
    band(f"{N}_K_Belt", body, 0.295, 0.312, 0.024, K.INK, kng, rig, t * 0.2)

    # --- costume 1: City courier (blue baseball cap with brim, hi-vis vest)
    capm = K.material("MAT_Porter_BlueCap", blue)
    band(f"{N}_C_Cap", body, 0.66, None, 0.04, blue, city, rig, t)
    brim = K.uv_ball(f"{N}_C_CapBrim", 0.22, capm, city, scale=(1.0, 0.75, 0.1))
    brim.location = (0, -0.40, 0.70)
    brim.rotation_euler = Euler((math.radians(-12), 0, 0))
    bpy.context.view_layer.update()
    outlined(brim, city, rig, "hat", t * 0.7)
    band(f"{N}_C_HiVis", body, None, 0.30, 0.02, "#F2A33A", city, rig, t)
    band(f"{N}_C_Reflect", body, 0.13, 0.17, 0.03, "#E8ECEF", city, rig, t, rough=0.2)
    finish(N, rig, [kng, city], {"mouth": 2, "brow_angle": -0.35}, ["Kingdom", "City"])


def build_kid():
    """Kid: pale egg with huge eyes, no brows, red panelled beanie with a white
    roll and pompom, blue shirt with a navy band and a white button."""
    N, H = "Kid", 0.95
    t = K.OUTLINE_PX_AT_1M
    root, base, face_c, (kng, city) = collections(N, ["Kingdom", "City"])
    rig = K.build_rig(N, root, H, 0.58, 0.28)
    skin = K.material("MAT_Kid_Skin", "#EFD6C0", rough=0.4)
    body = K.lathe(f"{N}_Body", K.ellipsoid_profile(0.49, H, flat_bottom=0.4), skin, base)
    bpy.context.view_layer.update()
    F = K.Face(body, face_c, rig, 1.0, prefix=f"{N}_")
    for side, sx in (("L", 0.18), ("R", -0.18)):
        F.eye(side, sx, 0.45, 0.135, 0.145, pupil=0.42, lid_col="#EFD6C0", rim_w=0.024)
    F.cheeks(0.30, 0.30, 0.05)
    F.mouth_set(0.0, 0.27, 0.2)
    F.tears(0.30, 0.38, 0.035)
    outlined(body, base, rig, "body", t)
    hands(N, base, rig, skin, 0.085, 0.58, 0.28, t * 0.8)
    red = "#C8313F"

    # --- costume 0: Kingdom (red beanie, white roll, pompom, blue shirt)
    hat, _ = band(f"{N}_K_Beanie", body, 0.56, None, 0.04, red, kng, rig, t, rough=0.7)
    Fh = K.Face(hat, kng, rig, 1.0, prefix=f"{N}_K_")
    seams = [[(0.0, 0.66), (0.0, 0.93)], [(0.0, 0.80), (0.15, 0.70), (0.30, 0.65)],
             [(0.0, 0.80), (-0.15, 0.70), (-0.30, 0.65)]]
    for i, path in enumerate(seams):
        Fh.decal(f"BeanieSeam{i}", K.stroke_pts([(x, z - 0.76) for x, z in path], 0.016, n=10), "#9E2232",
                 (0.0, 0.76), 1, target=hat)
    band(f"{N}_K_BeanieRoll", body, 0.52, 0.60, 0.06, WHITE_CLOTH, kng, rig, t, rough=0.85)
    pom = K.uv_ball(f"{N}_K_Pompom", 0.06, K.material("MAT_Kid_Pompom", WHITE_CLOTH, rough=0.9), kng)
    pom.location = (0, 0, H + 0.08)
    bpy.context.view_layer.update()
    outlined(pom, kng, rig, "hat", t * 0.6)
    shirt, _ = band(f"{N}_K_Shirt", body, None, 0.2, 0.02, "#1F4C86", kng, rig, t)
    band(f"{N}_K_ShirtBand", body, 0.17, 0.215, 0.026, "#14284A", kng, rig, t * 0.5)
    Fs = K.Face(shirt, kng, rig, 1.0, prefix=f"{N}_K_")
    Fs.decal("Button", K.ellipse_pts(0.02, 0.02), WHITE_CLOTH, (0.0, 0.1), 1, target=shirt)

    # --- costume 1: City (red hoodie with white drawstrings, no hat)
    hood, _ = band(f"{N}_C_Hoodie", body, None, 0.26, 0.025, red, city, rig, t, rough=0.9)
    Fc = K.Face(hood, city, rig, 1.0, prefix=f"{N}_C_")
    for side, sx in (("L", 0.06), ("R", -0.06)):
        Fc.decal(f"String.{side}", K.stroke_pts([(0, 0.0), (0, -0.1)], 0.014, n=4), WHITE_CLOTH,
                 (sx, 0.23), 1, target=hood)
    finish(N, rig, [kng, city], {"mouth": 3}, ["Kingdom", "City"])


CAST = {
    "Merchant": build_merchant,
    "King": build_king,
    "Vizier": build_vizier,
    "Porter": build_porter,
    "Kid": build_kid,
}

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for name in (argv or CAST):
        reset()
        CAST[name]()
