"""
Export each character (every costume, a few expressions) to .glb for the web
preview page. Renders nothing; the .blend files are opened read-only.

  blender -b --factory-startup -P export_preview_glb.py
Output: ../Characters/Preview/<Name>_<costume>_<expression>.glb
"""
import glob
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
CH = os.path.normpath(os.path.join(HERE, "..", "Characters"))
OUT = os.path.join(CH, "Preview")
os.makedirs(OUT, exist_ok=True)

# expression presets: rig control values (see wip_charkit.CONTROLS)
EXPRESSIONS = {
    "default": {},
    "surprised": {"mouth": 3, "lid": 0.0, "brow_angle": -0.15, "brow_raise": 0.8, "eye_mode": 0},
    "angry": {"mouth": 4, "lid": 0.15, "brow_angle": 0.45, "brow_raise": -0.3, "eye_mode": 0},
    "laugh": {"mouth": 5, "eye_mode": 1, "blush": 1.0, "tears": 1.0, "brow_raise": 0.4, "brow_angle": -0.1},
    "worried": {"mouth": 2, "lid": 0.0, "brow_angle": -0.35, "brow_raise": 0.3, "eye_mode": 0},
}

bad_drivers = 0
for path in sorted(glob.glob(os.path.join(CH, "CH_*.blend"))):
    bpy.ops.wm.open_mainfile(filepath=path)
    rig = next(o for o in bpy.data.objects if o.name.startswith("RIG_"))
    name = rig.name[4:]
    for ob in bpy.data.objects:
        if ob.animation_data:
            for fc in ob.animation_data.drivers:
                if not fc.driver.is_valid:
                    bad_drivers += 1
                    print("INVALID DRIVER", ob.name, fc.data_path, fc.driver.expression)
    base = {k: rig[k] for k in ("mouth", "lid", "brow_angle", "brow_raise", "eye_mode", "blush", "tears")}
    costumes = [c.split("=")[1] for c in rig["costume_names"].split(", ")]
    for ci, cname in enumerate(costumes):
        for ename, vals in EXPRESSIONS.items():
            if ename != "default" and ci != 0:
                continue  # expressions only for the first costume
            for k, v in base.items():
                rig[k] = v
            rig["costume"] = ci
            for k, v in vals.items():
                rig[k] = v
            # touch the rig so drivers re-evaluate
            rig.update_tag()
            bpy.context.view_layer.update()
            bpy.context.scene.frame_set(1)
            out = os.path.join(OUT, f"{name}_{cname}_{ename}.glb")
            bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_visible=True,
                                      export_apply=True, export_animations=False,
                                      export_skins=False, export_yup=True,
                                      export_rest_position_armature=False,
                                      export_morph=False)  # bake current shape-key mix
            print("exported", out)
print("invalid drivers:", bad_drivers)
