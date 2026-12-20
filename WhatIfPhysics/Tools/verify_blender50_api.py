"""
What If Physics - Blender 5.0 API check (renders nothing).

Checks that every Blender feature the production system relies on exists in
the Blender build it runs in. Run it on your own machine before the first
production script:

  Windows (PowerShell):
    & "C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe" -b --factory-startup -P verify_blender50_api.py

  Linux / bpy module:
    blender -b --factory-startup -P verify_blender50_api.py
    python -c "exec(open('verify_blender50_api.py').read())"   # with `pip install bpy==5.0.1` on Python 3.11

It never calls render.render() and never writes a file.
"""
import bpy

results = []


def check(label, fn):
    try:
        val = fn()
        ok = val is not False and val is not None
        results.append(("OK " if ok else "ERR", label, val))
    except Exception as e:  # noqa: BLE001 - we want every failure listed
        results.append(("ERR", label, f"{type(e).__name__}: {e}"))


s = bpy.context.scene
r = s.render

check("Blender version", lambda: bpy.app.version_string)
check("Eevee engine id (expected BLENDER_EEVEE)",
      lambda: [i.identifier for i in r.bl_rna.properties["engine"].enum_items])
check("Eevee raytracing + method",
      lambda: (hasattr(s.eevee, "use_raytracing"),
               [i.identifier for i in s.eevee.bl_rna.properties["ray_tracing_method"].enum_items]))
check("Eevee fast GI / shadows / TAA",
      lambda: all(hasattr(s.eevee, p) for p in (
          "use_fast_gi", "fast_gi_method", "use_shadows", "shadow_ray_count",
          "shadow_step_count", "shadow_resolution_scale", "taa_render_samples",
          "volumetric_tile_size", "use_volumetric_shadows")))
check("Motion blur lives in scene.render (Eevee Next)",
      lambda: (hasattr(r, "use_motion_blur"), hasattr(r, "motion_blur_shutter")))
check("Video output (media_type VIDEO + FFMPEG)",
      lambda: ([i.identifier for i in r.image_settings.bl_rna.properties["media_type"].enum_items],
               "FFMPEG" in [i.identifier for i in
                            r.image_settings.bl_rna.properties["file_format"].enum_items]))
# Informational: the bpy pip module can list only 'NONE' here (no OCIO config
# loaded); the Blender app lists AgX, Standard, Filmic, Khronos PBR Neutral ...
check("Colour management view transforms (informational)",
      lambda: [i.identifier for i in s.view_settings.bl_rna.properties["view_transform"].enum_items] or "n/a")


def _compositor():
    ng = bpy.data.node_groups.new("WIP_API_Check", "CompositorNodeTree")
    try:
        s.compositing_node_group = ng
        made = []
        for t in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeLensdist",
                  "CompositorNodeEllipseMask", "CompositorNodeColorBalance", "NodeGroupOutput"):
            ng.nodes.new(t)
            made.append(t)
        return made
    finally:
        s.compositing_node_group = None
        bpy.data.node_groups.remove(ng)


check("Compositor as node group (scene.compositing_node_group)", _compositor)


def _toon():
    m = bpy.data.materials.new("WIP_API_Check")
    try:
        if m.node_tree is None:  # Blender 5.0 creates node materials by default
            m.use_nodes = True
        m.node_tree.nodes.new("ShaderNodeShaderToRGB")
        return (hasattr(m, "use_backface_culling"),
                [i.identifier for i in m.bl_rna.properties["surface_render_method"].enum_items])
    finally:
        bpy.data.materials.remove(m)


check("Toon shading (Shader to RGB) + backface culling", _toon)


def _lineart():
    gp = bpy.data.grease_pencils.new("WIP_API_Check")
    o = bpy.data.objects.new("WIP_API_Check", gp)
    try:
        m = o.modifiers.new("LineArt", "LINEART")
        return type(gp).__name__, m.type
    finally:
        bpy.data.objects.remove(o)
        bpy.data.grease_pencils.remove(gp)


check("Grease Pencil v3 Line Art modifier", _lineart)
check("Solidify (inverted-hull outline)",
      lambda: "SOLIDIFY" in [i.identifier for i in
                             bpy.types.Modifier.bl_rna.properties["type"].enum_items])
check("Asset marking (asset library)",
      lambda: "asset_mark" in bpy.types.ID.bl_rna.functions)
check("F-curve Noise modifier (camera shake)",
      lambda: "NOISE" in [i.identifier for i in
                          bpy.types.FModifier.bl_rna.properties["type"].enum_items])
check("Camera depth of field", lambda: hasattr(bpy.types.CameraDOFSettings, "bl_rna"))

width = max(len(l) for _, l, _ in results)
for status, label, val in results:
    print(f"{status} {label:<{width}}  {val}")
fails = sum(1 for st, _, _ in results if st == "ERR")
print(f"\n{len(results) - fails}/{len(results)} checks passed")
