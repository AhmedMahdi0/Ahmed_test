"""Shadow Duel: shared Blender recipes (materials, figure rig, effects, shot set-up).

Everything is built from primitives with bpy, so a scene can be made from nothing:
    python styleframe.py            (with the bpy module)   or   blender -b -P styleframe.py
"""
import math
import random
import bpy
from mathutils import Vector

# ---------------------------------------------------------------- palette
def hexc(h, a=1.0):
    h = h.lstrip('#')
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, a)

EMBER, BONE, INK, INDIGO = '#FF6B2C', '#F2EDE4', '#14161F', '#2B2F5C'
TEAL, OBSIDIAN, ROSE, GOLD, MOSS = '#38E1D0', '#0E1016', '#E58FA8', '#F4C26B', '#5E8C61'


# ---------------------------------------------------------------- scene
def reset_scene(w=1080, h=1920, samples=48):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'BLENDER_EEVEE'
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.fps = 30
    s.view_settings.view_transform = 'Standard'
    s.view_settings.look = 'None'
    s.eevee.taa_render_samples = samples
    s.eevee.use_shadows = True
    s.eevee.volumetric_tile_size = '8'
    s.eevee.volumetric_samples = 48
    s.eevee.volumetric_end = 80
    try:
        s.eevee.use_raytracing = True
    except AttributeError:
        pass
    return s


# ---------------------------------------------------------------- materials
def _nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return nt, nt.nodes, nt.links


def toon(name, shadow, mid, light, steps=(0.0, 0.16, 0.62), emit=1.0, rim=None, rim_strength=2.5):
    """Three-step toon ramp driven by diffuse light (EEVEE Shader to RGB)."""
    mat = bpy.data.materials.new(name)
    nt, N, L = _nodes(mat)
    out = N.new('ShaderNodeOutputMaterial')
    dif = N.new('ShaderNodeBsdfDiffuse')
    s2r = N.new('ShaderNodeShaderToRGB')
    bw = N.new('ShaderNodeRGBToBW')
    ramp = N.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'CONSTANT'
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = steps[0], hexc(shadow)
    els[1].position, els[1].color = steps[1], hexc(mid)
    e = els.new(steps[2]); e.color = hexc(light)
    em = N.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = emit
    L.new(dif.outputs[0], s2r.inputs[0]); L.new(s2r.outputs[0], bw.inputs[0])
    L.new(bw.outputs[0], ramp.inputs[0]); L.new(ramp.outputs[0], em.inputs['Color'])
    final = em.outputs[0]
    if rim:
        lw = N.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
        rr = N.new('ShaderNodeValToRGB'); rr.color_ramp.interpolation = 'CONSTANT'
        rr.color_ramp.elements[0].color = (0, 0, 0, 1)
        rr.color_ramp.elements[1].position = 0.55; rr.color_ramp.elements[1].color = (1, 1, 1, 1)
        rem = N.new('ShaderNodeEmission'); rem.inputs['Color'].default_value = hexc(rim)
        rem.inputs['Strength'].default_value = rim_strength
        mix = N.new('ShaderNodeMixShader')
        L.new(lw.outputs['Facing'], rr.inputs[0]); L.new(rr.outputs[0], mix.inputs[0])
        L.new(final, mix.inputs[1]); L.new(rem.outputs[0], mix.inputs[2])
        final = mix.outputs[0]
    L.new(final, out.inputs['Surface'])
    return mat


def flat(name, color, strength=1.0, alpha=1.0):
    """Unlit colour (emissive), for ink, glows, sky cards and particles."""
    mat = bpy.data.materials.new(name)
    nt, N, L = _nodes(mat)
    out = N.new('ShaderNodeOutputMaterial')
    em = N.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = hexc(color)
    em.inputs['Strength'].default_value = strength
    if alpha < 1.0:
        tr = N.new('ShaderNodeBsdfTransparent'); mix = N.new('ShaderNodeMixShader')
        mix.inputs[0].default_value = alpha
        L.new(tr.outputs[0], mix.inputs[1]); L.new(em.outputs[0], mix.inputs[2])
        L.new(mix.outputs[0], out.inputs['Surface'])
        mat.surface_render_method = 'BLENDED'
    else:
        L.new(em.outputs[0], out.inputs['Surface'])
    return mat


def ink_mat():
    m = bpy.data.materials.get('ink') or flat('ink', INK)
    m.use_backface_culling = True
    return m


def outline(obj, thickness=0.018):
    """Inverted-hull ink outline: a flipped Solidify shell drawn only from the back."""
    obj.data.materials.append(ink_mat())
    mod = obj.modifiers.new('ink', 'SOLIDIFY')
    mod.thickness = -thickness
    mod.use_flip_normals = True
    mod.material_offset = len(obj.data.materials) - 1
    mod.use_rim = False
    mod.offset = 1.0
    return obj


def give(obj, mat, ink=0.018, smooth=True):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    if smooth and hasattr(obj.data, 'polygons'):
        for p in obj.data.polygons:
            p.use_smooth = True
    if ink:
        outline(obj, ink)
    return obj


# ---------------------------------------------------------------- primitives
def tube(p1, p2, r, r2=None, verts=14):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d.length, location=(p1 + p2) / 2)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r2, depth=d.length, location=(p1 + p2) / 2)
    o = bpy.context.object
    o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    return o


def ball(p, r, scale=(1, 1, 1), seg=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r, location=p)
    o = bpy.context.object
    o.scale = scale
    return o


def box(p, size, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=p, rotation=rot)
    o = bpy.context.object
    o.scale = size
    return o


def join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return o


def ribbon(points, width, name, twist=0.0):
    """A flat cloth strip along points (for scarves): curve extrusion turned into a mesh."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('NURBS')
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (*p, 1)
        sp.points[i].tilt = twist * i
    sp.use_endpoint_u = True
    sp.order_u = 3
    cu.extrude = width / 2
    cu.resolution_u = 16
    ob = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target='MESH')
    ob = bpy.context.object
    sol = ob.modifiers.new('thick', 'SOLIDIFY'); sol.thickness = 0.02
    bpy.ops.object.modifier_apply(modifier='thick')
    return ob


# ---------------------------------------------------------------- the figure
# One pose table for both figures, in the figure's own side plane: x forward, z up (metres).
# y is depth: + away from camera. Every figure faces +x; mirror with facing=-1.
POSES = {
    'clash': dict(
        hip=(0.0, 0.95), chest=(0.13, 1.42), head=(0.21, 1.73),
        sh_f=(0.15, 1.40), el_f=(0.40, 1.18), ha_f=(0.60, 1.22),
        sh_b=(0.07, 1.41), el_b=(0.27, 1.06), ha_b=(0.50, 1.18),
        kn_f=(0.40, 0.56), ft_f=(0.60, 0.03), kn_b=(-0.24, 0.52), ft_b=(-0.58, 0.03),
        blade=((0.47, 1.18), (1.52, 1.86)),
    ),
}


def build_figure(name, root, facing, body_mat, cloth_mat, eye_mat, blade_mat, grip_mat,
                 pose='clash', scarf_mat=None, scarf_pts=None, ink=0.02, eyes_glow=False):
    P = POSES[pose]
    rx, ry, rz = root

    def W(p, depth=0.0):
        return Vector((rx + facing * p[0], ry + depth, rz + p[1]))

    parts = []
    # torso, neck
    parts.append(tube(W(P['hip']), W(P['chest']), 0.075))
    parts.append(ball(W(P['chest']), 0.075))
    parts.append(tube(W(P['chest']), W(P['head']), 0.05))
    # arms (front arm nearer the camera)
    for s, dy in (('f', -0.12), ('b', 0.12)):
        a, b, c = W(P['sh_' + s], dy), W(P['el_' + s], dy), W(P['ha_' + s], dy * 0.3)
        parts += [tube(a, b, 0.045), ball(b, 0.045), tube(b, c, 0.042), ball(c, 0.055)]
    body = give(join(parts, name + '_body'), body_mat, ink)

    # head: egg, tilted forward
    head = ball(W(P['head']), 0.2, scale=(1.0, 0.95, 1.28), seg=32)
    head.rotation_euler = (0, facing * -0.25, 0)
    head.name = name + '_head'
    give(head, body_mat, ink)

    # trousers: one wide cone per leg, hip to ankle, plus the waist band
    legs = []
    for s, dy in (('f', -0.1), ('b', 0.1)):
        hip, knee, foot = W(P['hip'], dy), W(P['kn_' + s], dy), W(P['ft_' + s], dy)
        legs += [tube(hip, knee, 0.12, 0.13), ball(knee, 0.13), tube(knee, foot + Vector((0, 0, 0.02)), 0.13, 0.175)]
    legs.append(tube(W(P['hip']) + Vector((0, 0, -0.08)), W(P['hip']) + Vector((0, 0, 0.1)), 0.14, 0.12))
    trousers = give(join(legs, name + '_trousers'), cloth_mat, ink)

    # eyes: two short dashes on the camera side of the head, turned toward facing
    hp = W(P['head'])
    eyes = []
    for k in (-1, 1):
        e = box(hp + Vector((facing * (0.09 + 0.06 * k), -0.19, 0.03)), (0.075, 0.02, 0.028))
        eyes.append(e)
    eo = join(eyes, name + '_eyes')
    give(eo, eye_mat, 0, smooth=False)

    # katana: grip, guard, blade (blade is a thin flattened box along the pose line)
    g0, g1 = W(P['blade'][0], -0.05), W(P['blade'][1], -0.05)
    d = (g1 - g0).normalized()
    grip_end = g0 + d * 0.26
    grip = tube(g0 - d * 0.04, grip_end, 0.022, verts=10)
    give(grip, grip_mat, 0.01)
    guard = tube(grip_end - d * 0.01, grip_end + d * 0.02, 0.055, verts=12)
    give(guard, bpy.data.materials.get('ink') or ink_mat(), 0, smooth=False)
    blade = tube(grip_end + d * 0.02, g1, 0.03, 0.008, verts=4)
    blade.scale = (1.0, 0.45, 1.0)
    give(blade, blade_mat, 0.014, smooth=False)

    objs = dict(body=body, head=head, trousers=trousers, eyes=eo, blade=blade, grip=grip)
    if scarf_mat is not None and scarf_pts:
        pts = [tuple(W((p[0], p[1]), p[2])) for p in scarf_pts]
        sc = ribbon(pts, 0.13, name + '_scarf', twist=0.25)
        give(sc, scarf_mat, 0.012)
        ring = tube(W((0.15, 1.50)) + Vector((0, 0, -0.04)), W((0.17, 1.50)) + Vector((0, 0, 0.07)), 0.1, 0.085)
        give(ring, scarf_mat, 0.012)
        objs['scarf'] = sc
    objs['head_top'] = hp + Vector((0, 0, 0.34))
    return objs


# ---------------------------------------------------------------- effects
def embers(n, region, color=EMBER, seed=3, rmin=0.012, rmax=0.03, strength=1.8, name='embers'):
    random.seed(seed)
    mat = flat(name, color, strength)
    obs = []
    (x0, x1), (y0, y1), (z0, z1) = region
    for i in range(n):
        p = (random.uniform(x0, x1), random.uniform(y0, y1), random.uniform(z0, z1))
        r = random.uniform(rmin, rmax)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=p)
        obs.append(bpy.context.object)
    o = join(obs, name)
    o.data.materials.append(mat)
    return o


def spark(p, size=0.35, color='#FFFFFF'):
    """The clash: a four-point star of flat light, facing the camera (x-z plane)."""
    mat = flat('spark', color, 8.0)
    arms = []
    for ang, ln, w in ((0, size, 0.025), (math.pi / 2, size * 0.8, 0.025),
                       (math.pi / 4, size * 0.45, 0.015), (-math.pi / 4, size * 0.45, 0.015)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=p, rotation=(0, ang, 0))
        o = bpy.context.object
        o.scale = (ln * 2, 0.01, w)
        arms.append(o)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, location=p)
    arms.append(bpy.context.object)
    o = join(arms, 'spark')
    o.data.materials.append(mat)
    return o


def ripples(center, radii, color=TEAL, strength=1.5, alpha=0.8):
    mat = flat('ripple', color, strength, alpha)
    out = []
    for r in radii:
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.012, location=center,
                                         major_segments=64, minor_segments=6)
        o = bpy.context.object
        o.scale = (1, 0.45, 1)
        o.data.materials.append(mat)
        out.append(o)
    return out


# ---------------------------------------------------------------- shot
def sky_world(stops, ground_light='#3A2F55', strength=1.0):
    """Camera sees a vertical gradient; the lighting sees one dim colour (so toon steps stay clean)."""
    w = bpy.data.worlds.new('sky'); bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree; N = nt.nodes; L = nt.links
    for n in list(N):
        N.remove(n)
    out = N.new('ShaderNodeOutputWorld')
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ')
    ramp = N.new('ShaderNodeValToRGB')
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = stops[0][0], hexc(stops[0][1])
    els[1].position, els[1].color = stops[1][0], hexc(stops[1][1])
    for pos, c in stops[2:]:
        e = els.new(pos); e.color = hexc(c)
    bg_cam = N.new('ShaderNodeBackground'); bg_cam.inputs['Strength'].default_value = strength
    bg_amb = N.new('ShaderNodeBackground'); bg_amb.inputs['Color'].default_value = hexc(ground_light)
    bg_amb.inputs['Strength'].default_value = 0.35
    lp = N.new('ShaderNodeLightPath'); mix = N.new('ShaderNodeMixShader')
    L.new(tc.outputs['Generated'], sep.inputs[0]); L.new(sep.outputs['Z'], ramp.inputs[0])
    L.new(ramp.outputs[0], bg_cam.inputs['Color'])
    L.new(lp.outputs['Is Camera Ray'], mix.inputs[0])
    L.new(bg_amb.outputs[0], mix.inputs[1]); L.new(bg_cam.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs['Surface'])
    return w


def sun(rot_deg, energy, color='#FFFFFF', shadow=True, angle=2.0):
    d = bpy.data.lights.new('sun', 'SUN')
    d.energy = energy; d.color = hexc(color)[:3]; d.use_shadow = shadow
    d.angle = math.radians(angle)
    o = bpy.data.objects.new('sun', d); bpy.context.collection.objects.link(o)
    o.rotation_euler = [math.radians(a) for a in rot_deg]
    return o


def fog_box(center, size, color, density):
    o = box(center, size)
    o.name = 'fog'
    mat = bpy.data.materials.new('fog'); nt, N, L = _nodes(mat)
    out = N.new('ShaderNodeOutputMaterial'); v = N.new('ShaderNodeVolumePrincipled')
    v.inputs['Color'].default_value = hexc(color); v.inputs['Density'].default_value = density
    L.new(v.outputs[0], out.inputs['Volume'])
    o.data.materials.append(mat)
    return o


def camera(loc, target, lens=50):
    cd = bpy.data.cameras.new('cam'); cd.lens = lens; cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 36
    cd.clip_end = 300
    c = bpy.data.objects.new('cam', cd); bpy.context.collection.objects.link(c)
    c.location = loc
    c.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = c
    return c


def to_pixels(points):
    from bpy_extras.object_utils import world_to_camera_view
    s = bpy.context.scene
    out = []
    for p in points:
        v = world_to_camera_view(s, s.camera, Vector(p))
        out.append((v.x * s.render.resolution_x, (1 - v.y) * s.render.resolution_y))
    return out
