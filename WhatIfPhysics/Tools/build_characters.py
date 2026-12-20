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


# ============================================================================ cast

def build_merchant():
    """Merchant: rounded cube, fez, handlebar mustache, burgundy vest with gold trim."""
    N, H = "Merchant", 1.0
    t = K.OUTLINE_PX_AT_1M * H
    root, base, face_c, (kng, city) = collections(N, ["Kingdom", "City"])
    rig = K.build_rig(N, root, H, 0.70, 0.33)
    skin = K.material("MAT_Merchant_Skin", "#E2A477", rough=0.42)
    body = K.rounded_box(f"{N}_Body", 1.10, 0.90, H, 0.25, skin, base)
    bpy.context.view_layer.update()
    F = K.Face(body, face_c, rig, H, prefix=f"{N}_")
    for side, sx in (("L", 0.21), ("R", -0.21)):
        F.eye(side, sx, 0.60, 0.11, 0.078, lid_col="#E2A477")
        F.brow(side, sx, 0.73, 0.21, 0.048, arch=0.15)
    stache = lambda sg: [(0.0, 0.0), (sg * 0.07, 0.012), (sg * 0.15, -0.012), (sg * 0.175, -0.05)]
    for side, sg in (("L", 1), ("R", -1)):
        F.decal(f"Mustache.{side}", K.stroke_pts(stache(sg), 0.06, taper=(1.0, 0.45)), K.INK, (0.0, 0.485), 4)
    F.mouth_set(0.0, 0.415, 0.16)
    outlined(body, base, rig, "body", t)
    hands(N, base, rig, skin, 0.105, 0.70, 0.33, t * 0.8)

    # --- costume 0: Kingdom (as in the reference)
    vest, _ = band(f"{N}_K_Vest", body, None, 0.34, 0.018, "#8E1F2F", kng, rig, t)
    band(f"{N}_K_GoldTrim", body, 0.31, 0.37, 0.028, GOLD, kng, rig, t, rough=0.3)
    Fk = K.Face(vest, kng, rig, H, prefix=f"{N}_K_")
    Fk.decal("Shirt", [(-0.085, -0.15), (0.085, -0.15), (0.085, 0.15), (-0.085, 0.15)], WHITE_CLOTH,
             (0.0, 0.17), 1, target=vest)
    for i, z in enumerate((0.10, 0.17, 0.24)):
        Fk.decal(f"Button{i}", K.ellipse_pts(0.017, 0.017), GOLD, (0.0, z), 2, target=vest)
    fez_m = K.material("MAT_Merchant_Fez", "#B8243A", rough=0.55)
    fez = K.lathe(f"{N}_K_Fez", [(0, 0), (0.15, 0), (0.15, 0.01), (0.125, 0.19), (0.11, 0.205), (0, 0.21)], fez_m, kng)
    fez.location = (0, 0.04, H - 0.012)
    nub = K.uv_ball(f"{N}_K_FezNub", 0.035, fez_m, kng)
    nub.location = (0, 0.04, H + 0.215)
    bpy.context.view_layer.update()
    outlined(fez, kng, rig, "hat", t * 0.8)
    outlined(nub, kng, rig, "hat", t * 0.6)

    # --- costume 1: City shopkeeper (white shirt, burgundy apron, flat cap)
    shirt, _ = band(f"{N}_C_Shirt", body, None, 0.38, 0.016, WHITE_CLOTH, city, rig, t)
    Fc = K.Face(shirt, city, rig, H, prefix=f"{N}_C_")
    Fc.decal("Apron", [(-0.24, -0.16), (0.24, -0.16), (0.21, 0.17), (-0.21, 0.17)], "#8E1F2F", (0.0, 0.18), 1,
             target=shirt)
    Fc.decal("ApronPocket", [(-0.08, -0.04), (0.08, -0.04), (0.08, 0.04), (-0.08, 0.04)], "#6E1624", (0.0, 0.12), 2,
             target=shirt)
    cap_m = K.material("MAT_Merchant_FlatCap", "#5E626B", rough=0.8)
    cap = K.lathe(f"{N}_C_FlatCap", [(0, 0), (0.34, 0), (0.34, 0.03), (0.30, 0.09), (0.18, 0.12), (0, 0.125)],
                  cap_m, city)
    cap.location = (0, 0.03, H - 0.01)
    brim = K.uv_ball(f"{N}_C_CapBrim", 0.2, cap_m, city, scale=(1.0, 0.65, 0.12))
    brim.location = (0, -0.30, H + 0.005)
    capband = K.lathe(f"{N}_C_CapBand", [(0, 0), (0.345, 0), (0.345, 0.03), (0, 0.03)],
                      K.material("MAT_Merchant_CapBand", "#8E1F2F"), city)
    capband.location = (0, 0.03, H - 0.008)
    bpy.context.view_layer.update()
    for o in (cap, brim, capband):
        outlined(o, city, rig, "hat", t * 0.7)

    finish(N, rig, [kng, city], {"lid": 0.4, "mouth": 0}, ["Kingdom", "City"])


def build_king():
    """King: tall tapered rounded block, tiny crown, ermine trim, purple hem, scepter."""
    N, H = "King", 1.25
    t = K.OUTLINE_PX_AT_1M * 1.0
    root, base, face_c, (kng, city) = collections(N, ["Kingdom", "City"])
    rig = K.build_rig(N, root, H, 0.62, 0.42)
    skin = K.material("MAT_King_Skin", "#F0C8A3", rough=0.42)
    body = K.rounded_box(f"{N}_Body", 1.00, 0.82, H, 0.27, skin, base, top_scale=0.62)
    bpy.context.view_layer.update()
    F = K.Face(body, face_c, rig, 1.0, prefix=f"{N}_")
    for side, sx in (("L", 0.16), ("R", -0.16)):
        F.eye(side, sx, 0.62, 0.085, 0.088, pupil=0.46, lid_col="#F0C8A3")
        F.brow(side, sx, 0.75, 0.17, 0.045, arch=0.05)
    F.mouth_set(0.0, 0.43, 0.20)
    outlined(body, base, rig, "body", t)
    hands(N, base, rig, skin, 0.11, 0.62, 0.42, t * 0.8)

    # --- costume 0: Kingdom
    hem, _ = band(f"{N}_K_Hem", body, None, 0.07, 0.022, "#4B2A7C", kng, rig, t)
    fur, _ = band(f"{N}_K_Ermine", body, 0.06, 0.21, 0.05, "#FBF8F0", kng, rig, t, rough=0.85)
    Fk = K.Face(fur, kng, rig, 1.0, prefix=f"{N}_K_")
    for i, x in enumerate((-0.36, -0.24, -0.12, 0.0, 0.12, 0.24, 0.36)):
        Fk.decal(f"ErmineDot{i}", K.ellipse_pts(0.012, 0.018), K.INK, (x, 0.12 + 0.02 * (i % 2)), 1, target=fur)
    gold = K.material("MAT_Gold", GOLD, rough=0.28, spec=0.6)
    ruby = K.material("MAT_Ruby", "#D3243A", rough=0.2, spec=0.6)
    crown = K.lathe(f"{N}_K_Crown", [(0, 0), (0.13, 0), (0.14, 0.06), (0, 0.06)], gold, kng)
    crown.location = (0, 0.02, H - 0.015)
    parts = [crown]
    for i in range(5):
        a = 2 * math.pi * i / 5 - math.pi / 2
        pt = K.lathe(f"{N}_K_CrownPoint{i}", [(0, 0), (0.035, 0), (0, 0.075)], gold, kng, segs=16)
        pt.location = (0.12 * math.cos(a), 0.02 + 0.12 * math.sin(a), H + 0.04)
        jw = K.uv_ball(f"{N}_K_CrownJewel{i}", 0.018, ruby, kng)
        jw.location = (0.12 * math.cos(a), 0.02 + 0.12 * math.sin(a), H + 0.125)
        parts += [pt, jw]
    bpy.context.view_layer.update()
    for o in parts:
        outlined(o, kng, rig, "hat", t * 0.5)
    rod = K.lathe(f"{N}_K_ScepterRod", [(0, 0), (0.016, 0), (0.016, 0.55), (0, 0.55)], gold, kng, segs=16)
    orb = K.uv_ball(f"{N}_K_ScepterOrb", 0.05, ruby, kng)
    rod.location = (-0.62, -0.08, 0.30)
    orb.location = (-0.62, -0.08, 0.88)
    bpy.context.view_layer.update()
    outlined(rod, kng, rig, "hand.R", t * 0.5)
    outlined(orb, kng, rig, "hand.R", t * 0.5)

    # --- costume 1: City "boss" (navy suit, white collar, purple tie, gold medal)
    suit, _ = band(f"{N}_C_Suit", body, None, 0.40, 0.02, "#22304F", city, rig, t)
    Fc = K.Face(suit, city, rig, 1.0, prefix=f"{N}_C_")
    Fc.decal("Collar", [(-0.13, 0.1), (0.13, 0.1), (0.0, -0.1)], WHITE_CLOTH, (0.0, 0.26), 1, target=suit)
    Fc.decal("Tie", [(-0.03, 0.07), (0.03, 0.07), (0.045, -0.14), (0.0, -0.19), (-0.045, -0.14)], "#4B2A7C",
             (0.0, 0.26), 2, target=suit)
    Fc.decal("Medal", K.ellipse_pts(0.04, 0.04), GOLD, (0.24, 0.27), 1, target=suit)
    finish(N, rig, [kng, city], {"brow_angle": 0.35, "mouth": 4}, ["Kingdom", "City"])


def build_vizier():
    """Vizier: brown cone, white tip, big round nose, white beard, green+gold hem."""
    N, H = "Vizier", 1.05
    t = K.OUTLINE_PX_AT_1M
    root, base, face_c, (kng, city) = collections(N, ["Kingdom", "City"])
    rig = K.build_rig(N, root, H, 0.66, 0.30)
    skin = K.material("MAT_Vizier_Skin", "#8C5A3E", rough=0.45)
    body = K.lathe(f"{N}_Body", K.cone_profile(0.72, H, r_tip=0.17, round_base=0.1), skin, base)
    bpy.context.view_layer.update()
    F = K.Face(body, face_c, rig, 1.0, prefix=f"{N}_")
    for side, sx in (("L", 0.14), ("R", -0.14)):
        F.eye(side, sx, 0.50, 0.085, 0.066, lid_col="#8C5A3E")
        F.brow(side, sx, 0.60, 0.17, 0.05, arch=0.05, hexcol="#9A9590")
    F.decal("Beard", [(-0.19, 0.0), (0.19, 0.0), (0.15, -0.12), (0.0, -0.21), (-0.15, -0.12)], "#F1ECE4",
            (0.0, 0.37), 1)
    F.decal("Gem", K.ellipse_pts(0.022, 0.03), "#2F8A5A", (0.0, 0.25), 3)
    F.mouth_set(0.0, 0.35, 0.13)
    nose = K.uv_ball(f"{N}_Nose", 0.075, K.material("MAT_Vizier_Nose", "#7A4A31", rough=0.4), base)
    loc = K._surface_frame(body, 0.0, 0.43).translation
    nose.location = loc + Vector((0, -0.03, 0))
    bpy.context.view_layer.update()
    outlined(nose, base, rig, "body", t * 0.7)
    outlined(body, base, rig, "body", t)
    hands(N, base, rig, K.material("MAT_Vizier_Hand", "#8C5A3E"), 0.10, 0.66, 0.30, t * 0.8)
    tip_m = "#EFEAE3"

    # --- costume 0: Kingdom (white turban tip, green hem with gold trim)
    band(f"{N}_K_TurbanTip", body, 0.80, None, 0.03, tip_m, kng, rig, t)
    band(f"{N}_K_Hem", body, None, 0.12, 0.025, "#2F6E4D", kng, rig, t)
    band(f"{N}_K_GoldTrim", body, 0.105, 0.155, 0.032, GOLD, kng, rig, t, rough=0.3)

    # --- costume 1: City advisor (white hair tip, green sweater vest, round glasses)
    band(f"{N}_C_HairTip", body, 0.82, None, 0.02, "#D9D6D0", city, rig, t, rough=0.8)
    band(f"{N}_C_Sweater", body, None, 0.24, 0.025, "#2F6E4D", city, rig, t, rough=0.9)
    Fc = K.Face(body, city, rig, 1.0, prefix=f"{N}_C_")
    for side, sx in (("L", 0.14), ("R", -0.14)):
        ring = [(0.105 * math.cos(2 * math.pi * k / 24), 0.09 * math.sin(2 * math.pi * k / 24)) for k in range(25)]
        Fc.decal(f"Glasses.{side}", K.stroke_pts(ring, 0.018, n=3), K.INK, (sx, 0.50), 7)
    Fc.decal("GlassesBridge", K.stroke_pts([(-0.04, 0.0), (0.0, 0.012), (0.04, 0.0)], 0.016), K.INK, (0.0, 0.52), 7)
    finish(N, rig, [kng, city], {"lid": 0.5, "mouth": 1}, ["Kingdom", "City"])


def build_porter():
    """Porter: round brown body, blue cap, white/orange striped hem, worried face."""
    N, H = "Porter", 0.85
    t = K.OUTLINE_PX_AT_1M
    root, base, face_c, (kng, city) = collections(N, ["Kingdom", "City"])
    rig = K.build_rig(N, root, H, 0.64, 0.34)
    skin = K.material("MAT_Porter_Skin", "#7B4A33", rough=0.42)
    body = K.lathe(f"{N}_Body", K.ellipsoid_profile(0.52, H, flat_bottom=0.4), skin, base)
    bpy.context.view_layer.update()
    F = K.Face(body, face_c, rig, 1.0, prefix=f"{N}_")
    for side, sx in (("L", 0.16), ("R", -0.16)):
        F.eye(side, sx, 0.44, 0.10, 0.11, pupil=0.44, lid_col="#7B4A33")
        F.brow(side, sx, 0.585, 0.11, 0.035, arch=0.1)
    F.mouth_set(0.0, 0.28, 0.20)
    outlined(body, base, rig, "body", t)
    hands(N, base, rig, skin, 0.10, 0.64, 0.34, t * 0.8)
    blue = "#3F72B8"

    # --- costume 0: Kingdom (blue beret-cap, striped hem)
    band(f"{N}_K_Cap", body, 0.60, None, 0.03, blue, kng, rig, t)
    for i, (z0, z1, c) in enumerate([(None, 0.07, "#D9773D"), (0.07, 0.13, WHITE_CLOTH), (0.13, 0.19, "#D9773D")]):
        band(f"{N}_K_Stripe{i}", body, z0, z1, 0.02, c, kng, rig, t)

    # --- costume 1: City courier (blue baseball cap with brim, hi-vis vest)
    capm = K.material("MAT_Porter_BlueCap", blue)
    band(f"{N}_C_Cap", body, 0.62, None, 0.03, blue, city, rig, t)
    brim = K.uv_ball(f"{N}_C_CapBrim", 0.22, capm, city, scale=(1.0, 0.75, 0.1))
    brim.location = (0, -0.42, 0.66)
    brim.rotation_euler = Euler((math.radians(-12), 0, 0))
    bpy.context.view_layer.update()
    outlined(brim, city, rig, "hat", t * 0.7)
    vest, _ = band(f"{N}_C_HiVis", body, None, 0.24, 0.02, "#F2A33A", city, rig, t)
    band(f"{N}_C_Reflect", body, 0.10, 0.14, 0.03, "#E8ECEF", city, rig, t, rough=0.2)
    finish(N, rig, [kng, city], {"mouth": 2, "brow_angle": -0.3}, ["Kingdom", "City"])


def build_kid():
    """Kid: pale egg, red knitted beanie with white roll and pompom, blue shirt."""
    N, H = "Kid", 0.95
    t = K.OUTLINE_PX_AT_1M
    root, base, face_c, (kng, city) = collections(N, ["Kingdom", "City"])
    rig = K.build_rig(N, root, H, 0.58, 0.30)
    skin = K.material("MAT_Kid_Skin", "#ECD3BC", rough=0.42)
    body = K.lathe(f"{N}_Body", K.ellipsoid_profile(0.48, H, flat_bottom=0.4), skin, base)
    bpy.context.view_layer.update()
    F = K.Face(body, face_c, rig, 1.0, prefix=f"{N}_")
    for side, sx in (("L", 0.15), ("R", -0.15)):
        F.eye(side, sx, 0.45, 0.10, 0.105, pupil=0.42, lid_col="#ECD3BC")
        F.brow(side, sx, 0.585, 0.10, 0.03, arch=0.2)
    F.cheeks(0.27, 0.33, 0.055)
    F.mouth_set(0.0, 0.29, 0.18)
    outlined(body, base, rig, "body", t)
    hands(N, base, rig, skin, 0.09, 0.58, 0.30, t * 0.8)
    red = "#C8303E"

    # --- costume 0: Kingdom (red beanie, white roll, pompom, blue shirt)
    band(f"{N}_K_Beanie", body, 0.62, None, 0.035, red, kng, rig, t, rough=0.85)
    band(f"{N}_K_BeanieRoll", body, 0.57, 0.66, 0.055, WHITE_CLOTH, kng, rig, t, rough=0.85)
    pom = K.uv_ball(f"{N}_K_Pompom", 0.065, K.material("MAT_Kid_Pompom", WHITE_CLOTH, rough=0.9), kng)
    pom.location = (0, 0, H + 0.075)
    bpy.context.view_layer.update()
    outlined(pom, kng, rig, "hat", t * 0.6)
    band(f"{N}_K_Shirt", body, None, 0.18, 0.02, "#1F4C86", kng, rig, t)

    # --- costume 1: City (red hoodie with white drawstrings, no hat)
    hood, _ = band(f"{N}_C_Hoodie", body, None, 0.30, 0.025, red, city, rig, t, rough=0.9)
    Fc = K.Face(hood, city, rig, 1.0, prefix=f"{N}_C_")
    for side, sx in (("L", 0.06), ("R", -0.06)):
        Fc.decal(f"String.{side}", K.stroke_pts([(0, 0.0), (0, -0.12)], 0.014, n=4), WHITE_CLOTH,
                 (sx, 0.27), 1, target=hood)
    finish(N, rig, [kng, city], {"mouth": 1}, ["Kingdom", "City"])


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
