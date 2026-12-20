"""
What If Physics - Character Kit (Blender 5.0)
=============================================
The character construction system rebuilt from the reference video
"What If Friction Suddenly Disappeared?".

Design language measured from the reference:
  * one body = one rounded primitive (rounded box, tapered box, sphere/egg, cone),
    no neck, no arms, no legs: the body IS the head;
  * floating sphere hands in skin colour;
  * a flat "printed" cartoon face: black-rimmed white eyes, black pupils,
    thick brows, mouth decals that swap per expression;
  * smooth, slightly glossy toy-plastic shading;
  * a constant black ink outline around every 3D part;
  * costume = bands that follow the body (vest, fur trim, stripes) + headwear
    + one accessory.

Everything here is procedural; the module renders nothing.

Structure of a built character:
    RIG_<Name>   armature: root > body > hat, root > hand.L / hand.R
                 custom properties = the animator's controls (see CONTROLS)
    CH_<Name>    collection
      ├── <Name>_Base         body, hands, face (identity: never changes)
      ├── <Name>_Face         face decals (eyes, brows, mouths, features)
      └── <Name>_Costume_<k>  one collection per costume, switched by "costume"
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

# --------------------------------------------------------------------------- colour

def hex_to_linear(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


INK = "#160D12"          # outline + face ink (measured, purple-black)
EYE_WHITE = "#FAF8F4"
OUTLINE_PX_AT_1M = 0.022  # outline shell thickness for a 1 m character

CONTROLS = {
    # name: (default, min, max, description)
    "costume": (0, 0, 9, "Costume index (see the character's costume list)"),
    "mouth": (0, 0, 9, "Mouth decal: 0 neutral, 1 smile, 2 worried, 3 O, 4 teeth, 5 laugh"),
    "eye_mode": (0, 0, 1, "0 open eyes, 1 happy-closed (> <)"),
    "lid": (0.0, 0.0, 1.0, "Upper lid: 0 open, 0.45 smug/sleepy, 1 closed"),
    "blink": (0.0, 0.0, 1.0, "Blink (adds to lid)"),
    "brow_angle": (0.0, -0.6, 0.6, "Brows: + angry (inner ends down), - worried (inner ends up)"),
    "brow_raise": (0.0, -1.0, 1.0, "Brows up/down"),
    "pupil_x": (0.0, -1.0, 1.0, "Look left/right"),
    "pupil_y": (0.0, -1.0, 1.0, "Look up/down"),
    "squash": (0.0, -0.5, 0.8, "Squash (-) / stretch (+), volume preserved"),
    "blush": (0.0, 0.0, 1.0, "Cheek blush"),
    "tears": (0.0, 0.0, 1.0, "Tears of laughter / crying (on when > 0.5)"),
}

MOUTHS = ["neutral", "smile", "worried", "O", "teeth", "laugh"]


# --------------------------------------------------------------------------- materials

def material(name, hexcol, rough=0.5, spec=0.35, emit=0.0):
    """Toy-plastic surface (Principled), as measured in the reference: smooth
    shading, soft highlight. Kept Principled so it also exports to glTF."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    col = hex_to_linear(hexcol)
    p.inputs["Base Color"].default_value = col
    p.inputs["Roughness"].default_value = rough
    p.inputs["Specular IOR Level"].default_value = spec
    if emit:
        p.inputs["Emission Color"].default_value = col
        p.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = col
    m["wip_hex"] = hexcol
    return m


def outline_material():
    m = bpy.data.materials.get("MAT_Outline_Ink")
    if m:
        return m
    m = material("MAT_Outline_Ink", INK, rough=1.0, spec=0.0)
    m.use_backface_culling = True          # inverted hull: only the back shell shows
    m.use_backface_culling_shadow = True
    return m


# --------------------------------------------------------------------------- mesh builders

def _new_obj(name, bm, mat, coll, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    coll.objects.link(ob)
    return ob


def lathe(name, profile, mat, coll, segs=64):
    """Surface of revolution around Z from [(radius, z), ...] (bottom to top)."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-5:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / segs),
                                        r * math.sin(2 * math.pi * i / segs), z))
                          for i in range(segs)])
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        for i in range(segs):
            j = (i + 1) % segs
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], b[0], a[j]))
            else:
                bm.faces.new((a[i], b[i], b[j], a[j]))
    if len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _new_obj(name, bm, mat, coll)


def ellipsoid_profile(rx, h, n=32, z0=0.0, flat_bottom=0.0):
    """Egg/sphere profile sitting on z0. flat_bottom (0..1) flattens the base."""
    pts = []
    for i in range(n + 1):
        t = math.pi * i / n
        r = rx * math.sin(t)
        z = z0 + h * 0.5 * (1 - math.cos(t))
        pts.append((r, z))
    if flat_bottom:
        pts = [(r, max(z, z0 + flat_bottom * h * 0.12)) for r, z in pts]
    return pts


def cone_profile(r_base, h, r_tip=0.1, round_base=0.12, n=40):
    pts = [(0.0, 0.0)]
    # rounded base edge
    for i in range(9):
        a = -math.pi / 2 + (math.pi / 2) * i / 8
        pts.append((r_base - round_base + round_base * math.cos(a),
                    round_base + round_base * math.sin(a)))
    # straight flank
    for i in range(1, n):
        t = i / n
        pts.append((r_base + (r_tip - r_base) * t, round_base + (h - round_base - r_tip) * t))
    # rounded tip
    zc = h - r_tip
    for i in range(1, 10):
        a = (math.pi / 2) * i / 9
        pts.append((r_tip * math.cos(a), zc + r_tip * math.sin(a)))
    pts[-1] = (0.0, h)
    return pts


def rounded_box(name, w, d, h, r, mat, coll, top_scale=1.0, segs=8, top_scale_y=None, top_shift_y=0.0,
                smooth_iter=0):
    """Rounded box standing on z=0. top_scale < 1 tapers it (king, vizier pyramid);
    top_scale_y tapers depth separately; top_shift_y moves the top backwards (+y)
    so the front face slopes (the king's loaf). smooth_iter softens it further."""
    sy = top_scale if top_scale_y is None else top_scale_y
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        x, y, z = v.co
        top = z > 0
        v.co = Vector((x * w * (top_scale if top else 1.0),
                       y * d * (sy if top else 1.0) + (top_shift_y if top else 0.0),
                       (z + 0.5) * h))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=r, segments=segs, profile=0.5,
                    affect="EDGES", clamp_overlap=True)
    # one subdivision pass rounds the faces a little (toy look)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True,
                              use_smooth_even=False, smooth=0.0)
    if smooth_iter:
        bottom = [v for v in bm.verts if v.co.z > 1e-4]
        bmesh.ops.smooth_vert(bm, verts=bottom, factor=0.5, repeat=smooth_iter,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
    return _new_obj(name, bm, mat, coll)


def tube(name, pts, radius, mat, coll, res=6):
    """A thin round tube along a 3D polyline (tassel cord, spear shaft...)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    cu.resolution_u = res
    tmp = bpy.data.objects.new(name + "_tmp", cu)
    coll.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.name = name
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    coll.objects.link(ob)
    return ob


def uv_ball(name, radius, mat, coll, scale=(1, 1, 1), segs=32, rings=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    return _new_obj(name, bm, mat, coll)


def shell_band(name, body, z0, z1, inflate, mat, coll):
    """A costume band that follows the body: the body surface between z0 and z1,
    pushed out along its normals (vest, fur trim, stripes, cap crown)."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    if z0 is not None:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z0), plane_no=(0, 0, 1),
                               clear_inner=True)
    if z1 is not None:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z1), plane_no=(0, 0, 1),
                               clear_outer=True)
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * inflate
    ob = _new_obj(name, bm, mat, coll)
    ob.matrix_world = body.matrix_world.copy()
    return ob


def inverted_hull_group():
    """Geometry Nodes outline: push the surface out along its normals and flip
    the faces. Only the shell is produced (no copy of the original surface, so
    nothing z-fights with the body)."""
    ng = bpy.data.node_groups.get("WIP_InvertedHull")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("WIP_InvertedHull", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    th = ng.interface.new_socket("Thickness", in_out="INPUT", socket_type="NodeSocketFloat")
    th.default_value, th.min_value = 0.02, 0.0
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = ng.nodes
    gi, go = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    nrm = n.new("GeometryNodeInputNormal")
    sc = n.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    sp = n.new("GeometryNodeSetPosition")
    flip = n.new("GeometryNodeFlipFaces")
    L = ng.links
    L.new(nrm.outputs[0], sc.inputs[0])
    L.new(gi.outputs["Thickness"], sc.inputs["Scale"])
    L.new(gi.outputs["Geometry"], sp.inputs["Geometry"])
    L.new(sc.outputs[0], sp.inputs["Offset"])
    L.new(sp.outputs[0], flip.inputs[0])
    L.new(flip.outputs[0], go.inputs["Geometry"])
    for i, nd in enumerate((gi, nrm, sc, sp, flip, go)):
        nd.location = (i * 200, 0)
    return ng


def add_outline(ob, coll, thickness):
    """Inverted-hull outline as its own object (so face decals never land on it)."""
    me = ob.data.copy()
    me.materials.clear()
    me.materials.append(outline_material())
    ol = bpy.data.objects.new(ob.name + "_OL", me)
    coll.objects.link(ol)
    ol.matrix_world = ob.matrix_world.copy()
    mod = ol.modifiers.new("Outline", "NODES")
    mod.node_group = inverted_hull_group()
    sock = next(s for s in mod.node_group.interface.items_tree
                if getattr(s, "name", "") == "Thickness")
    mod[sock.identifier] = thickness
    ol.visible_shadow = False
    ol["wip_outline_of"] = ob.name
    return ol


# --------------------------------------------------------------------------- face decals

def _surface_frame(body, x, z, push=0.0):
    """Ray from the front (-Y) onto the body: returns a world matrix whose local
    -Y axis is the surface normal, origin on the surface (+push)."""
    dg = bpy.context.evaluated_depsgraph_get()
    inv = body.matrix_world.inverted()
    o = inv @ Vector((x, -10.0, z))
    dvec = (inv.to_3x3() @ Vector((0, 1, 0))).normalized()
    ok, loc, nrm, _ = body.evaluated_get(dg).ray_cast(o, dvec)
    if not ok:
        raise RuntimeError(f"face ray missed {body.name} at x={x} z={z}")
    loc = body.matrix_world @ loc
    nrm = (body.matrix_world.to_3x3() @ nrm).normalized()
    rot = Vector((0, -1, 0)).rotation_difference(nrm).to_matrix().to_4x4()
    return Matrix.Translation(loc + nrm * push) @ rot


def _flat_shape(name, pts2d, mat, coll, geom=None, cuts=3):
    """Flat decal mesh in the local XZ plane (facing -Y).
    pts2d: a closed outline, filled and subdivided so it can wrap curved skin.
    geom:  (verts2d, faces) with fixed topology (needed for shape keys)."""
    bm = bmesh.new()
    if geom:
        verts2d, faces = geom
        vs = [bm.verts.new((x, 0.0, z)) for x, z in verts2d]
        for f in faces:
            bm.faces.new([vs[i] for i in f])
    else:
        vs = [bm.verts.new((x, 0.0, z)) for x, z in pts2d]
        f = bm.faces.new(vs)
        bmesh.ops.triangulate(bm, faces=[f], quad_method="BEAUTY", ngon_method="BEAUTY")
        if cuts:
            bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts, use_grid_fill=True)
    return _new_obj(name, bm, mat, coll, smooth=False)


def stroke_strip(path, width, n=24, taper=(1.0, 1.0)):
    """Same stroke as stroke_pts, as a quad strip (fixed topology for shape keys)."""
    outline = stroke_pts(path, width, n, taper)
    m = len(outline) // 2
    left, right = outline[:m], outline[m:][::-1]
    verts, faces = [], []
    for i in range(m):
        verts += [left[i], right[i]]
    for i in range(m - 1):
        faces.append((2 * i + 1, 2 * i + 3, 2 * i + 2, 2 * i))
    return verts, faces


def offset_poly(pts, d):
    """Grow a closed 2D polygon outward by d (mitred corners): ink rims for decals."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sgn = 1.0 if area > 0 else -1.0          # counter-clockwise -> outward normal is (dy, -dx)
    out = []
    for i in range(n):
        p0, p1, p2 = Vector((*pts[i - 1], 0)), Vector((*pts[i], 0)), Vector((*pts[(i + 1) % n], 0))
        e1, e2 = (p1 - p0).normalized(), (p2 - p1).normalized()
        n1 = Vector((e1.y, -e1.x, 0)) * sgn
        n2 = Vector((e2.y, -e2.x, 0)) * sgn
        m = (n1 + n2)
        if m.length < 1e-6:
            m = n1
        m.normalize()
        k = d / max(0.35, m.dot(n1))
        out.append((p1.x + m.x * k, p1.y + m.y * k))
    return out


def rotate2d(pts, ang, cx=0.0, cz=0.0):
    c, s_ = math.cos(ang), math.sin(ang)
    return [(cx + (x - cx) * c - (z - cz) * s_, cz + (x - cx) * s_ + (z - cz) * c) for x, z in pts]


def ellipse_pts(rx, rz, n=40, cx=0.0, cz=0.0, a0=0.0, a1=2 * math.pi):
    full = abs(a1 - a0 - 2 * math.pi) < 1e-6
    cnt = n if full else n + 1
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n), cz + rz * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(cnt)]


def stroke_pts(path, width, n=24, taper=(1.0, 1.0)):
    """A thick stroke (brow, mustache, mouth line) as a closed outline polygon.
    path: list of (x, z) control points, sampled as a Catmull-Rom curve."""
    def cr(p0, p1, p2, p3, t):
        t2, t3 = t * t, t * t * t
        return tuple(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 +
                            (-a + 3 * b - 3 * c + d) * t3)
                     for a, b, c, d in zip(p0, p1, p2, p3))
    P = [path[0]] + list(path) + [path[-1]]
    samples = []
    for i in range(1, len(P) - 2):
        for k in range(n):
            samples.append(cr(P[i - 1], P[i], P[i + 1], P[i + 2], k / n))
    samples.append(path[-1])
    left, right = [], []
    m = len(samples)
    for i, (x, z) in enumerate(samples):
        xa, za = samples[max(i - 1, 0)]
        xb, zb = samples[min(i + 1, m - 1)]
        tx, tz = xb - xa, zb - za
        ln = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / ln, tx / ln
        u = i / (m - 1)
        w = width * 0.5 * (taper[0] + (taper[1] - taper[0]) * u) * math.sin(math.pi * min(1, 0.15 + u * 0.85)) ** 0.25
        left.append((x + nx * w, z + nz * w))
        right.append((x - nx * w, z - nz * w))
    return left + right[::-1]


class Face:
    """Places flat decals on a body and wires them to the rig's controls."""

    def __init__(self, body, coll, rig, scale=1.0, prefix=""):
        self.body, self.coll, self.rig, self.s = body, coll, rig, scale
        self.prefix = prefix
        self.layer = 0

    def decal(self, name, pts, hexcol, at, depth, parent_bone="body", target=None, coll=None,
              geom=None, keys=None):
        """at=(x, z) on the face, depth = stacking order (0 = closest to skin).
        target: the surface it is printed on (default: the body).
        keys: {shape_key_name: [(x, z), ...]} alternative vertex positions (needs geom)."""
        target = target or self.body
        m = material("MAT_Decal_" + hexcol.strip("#"), hexcol, rough=0.55, spec=0.2)
        ob = _flat_shape(self.prefix + name, pts, m, coll or self.coll, geom=geom)
        if keys:
            ob.shape_key_add(name="Basis")
            for kname, kpts in keys.items():
                kb = ob.shape_key_add(name=kname)
                for v, (x, z) in zip(kb.data, kpts):
                    v.co = (x, 0.0, z)
        frame = _surface_frame(target, at[0], at[1])
        ob.matrix_world = frame
        sw = ob.modifiers.new("OnSkin", "SHRINKWRAP")
        sw.target = target
        sw.wrap_method = "PROJECT"
        sw.use_project_y = True
        sw.use_negative_direction = True
        sw.use_positive_direction = True
        sw.wrap_mode = "OUTSIDE_SURFACE"
        sw.offset = (0.004 + 0.0035 * depth) * self.s
        # shade like the skin underneath: copy the surface's normals onto the decal,
        # so flat decals (and skin-coloured lids) don't show as darker patches
        dt = ob.modifiers.new("SkinNormals", "DATA_TRANSFER")
        dt.object = target
        dt.use_loop_data = True
        dt.data_types_loops = {"CUSTOM_NORMAL"}
        dt.loop_mapping = "POLYINTERP_NEAREST"
        ob.visible_shadow = False
        parent_to_bone(ob, self.rig, parent_bone)
        return ob

    # ---------------------------------------------------------------- features
    def eye(self, side, x, z, rx, rz, pupil=0.42, lid_col="#000000", rim_w=0.018, look=(0.0, 0.0)):
        """look=(dx, dz): rest offset of the pupil as a fraction of the eye (-1..1)."""
        s = self.s
        tag = f"Eye.{side}"
        rim = self.decal(f"{tag}_Rim", ellipse_pts(rx + rim_w * s, rz + rim_w * s), INK, (x, z), 0)
        white = self.decal(f"{tag}_White", ellipse_pts(rx, rz), EYE_WHITE, (x, z), 1)
        pr = min(rx, rz) * pupil
        px, pz = look[0] * (rx - pr) * 0.8, look[1] * (rz - pr) * 0.8
        pup = self.decal(f"{tag}_Pupil", ellipse_pts(pr, pr * 1.08, cx=px, cz=pz), INK, (x, z), 2)
        hl = self.decal(f"{tag}_Glint", ellipse_pts(pr * 0.32, pr * 0.32, cx=px + pr * 0.35, cz=pz + pr * 0.4),
                        EYE_WHITE, (x, z), 3)
        for ob in (pup, hl):
            self.drive_offset(ob, {"pupil_x": (rx - pr) * 0.75, "pupil_y": (rz - pr) * 0.6})
        # upper lid (shape key "close"): a skin-coloured cover whose lower edge
        # slides from the top of the eye to the bottom, with an ink edge under it;
        # both stay inside the eye's outline at every value.
        rxl, rzl, w = rx + (rim_w + 0.006) * s, rz + (rim_w + 0.006) * s, max(0.02, rim_w * 1.3) * s
        n = 24
        xs = [rxl * math.cos(math.pi * i / n) for i in range(n + 1)]          # right -> left
        top = [rzl * math.sin(math.pi * i / n) for i in range(n + 1)]
        P = list(zip(xs, top))
        Q_open = [(x_, t - 0.002 * s) for x_, t in P]
        Q_shut = [(x_, -t) for x_, t in P]
        quads = [(i, i + 1, n + 1 + i + 1, n + 1 + i) for i in range(n)]
        lid = self.decal(f"{tag}_Lid", None, lid_col, (x, z), 5, geom=(P + Q_open, quads),
                         keys={"close": P + Q_shut})
        R_open = [(x_, t - w) for x_, t in Q_open]
        R_shut = [(x_, t - w) for x_, t in Q_shut]
        lid_rim = self.decal(f"{tag}_LidRim", None, INK, (x, z), 5, geom=(Q_open + R_open, quads),
                             keys={"close": Q_shut + R_shut})
        # the lid is skin: same material as the body so it disappears into it
        lid.data.materials[0] = self.body.data.materials[0]
        for ob in (lid, lid_rim):
            kb = ob.data.shape_keys.key_blocks["close"]
            drv = kb.driver_add("value").driver
            self._vars(drv, ["lid", "blink"])
            drv.expression = "min(1.0, lid + blink)"
            self.hide_when(ob, "eye_mode != 0 or lid + blink < 0.02")
        for ob in (rim, white, pup, hl):
            self.hide_when(ob, "eye_mode != 0")
        # happy-closed eye: a chevron "<" or ">"
        sign = 1 if side == "L" else -1
        # two separate strokes: one bent stroke fills in at the sharp corner
        tip = (-sign * rx * 0.7, 0.0)
        for k, end in enumerate(((sign * rx * 0.8, rz * 0.7), (sign * rx * 0.8, -rz * 0.7))):
            ch = self.decal(f"{tag}_Happy{k}", stroke_pts([end, tip], 0.034 * s, n=6), INK, (x, z), 1 + k)
            self.hide_when(ch, "eye_mode != 1")
        return white

    def brow(self, side, x, z, length, width, arch=0.25, hexcol=INK, max_angle=0.6):
        """Brow with shape keys "angry" (inner end down) and "worried" (inner end up),
        driven by brow_angle; brow_raise slides it along the face."""
        s = self.s
        L = length / 2
        path = [(-L, 0.0), (0.0, arch * length * 0.35), (L, 0.0)]
        verts, faces = stroke_strip(path, width * s, taper=(0.75, 1.0) if side == "L" else (1.0, 0.75))
        sign = 1 if side == "L" else -1        # L brow: inner end is its left (-x) end
        keys = {"angry": rotate2d(verts, sign * max_angle), "worried": rotate2d(verts, -sign * max_angle)}
        ob = self.decal(f"Brow.{side}", None, hexcol, (x, z), 6, geom=(verts, faces), keys=keys)
        for kname, expr in (("angry", f"max(0.0, brow_angle) / {max_angle}"),
                            ("worried", f"max(0.0, -brow_angle) / {max_angle}")):
            drv = ob.data.shape_keys.key_blocks[kname].driver_add("value").driver
            self._vars(drv, ["brow_angle"])
            drv.expression = expr
        self.drive_offset(ob, {"brow_raise": 0.06 * s}, axis_only="z")
        return ob

    def mouth_set(self, x, z, w, kinds=None, teeth_rows=2, teeth_cols=4, teeth_h=0.2):
        s = self.s
        kinds = kinds or MOUTHS
        made = []
        for i, kind in enumerate(MOUTHS):
            if kind not in kinds:
                continue
            if kind == "neutral":
                pts = stroke_pts([(-w * 0.35, 0), (0, -0.005 * s), (w * 0.35, 0)], 0.028 * s)
                obs = [self.decal("Mouth_neutral", pts, INK, (x, z), 2)]
            elif kind == "smile":
                pts = stroke_pts([(-w * 0.45, 0.03 * s), (0, -0.045 * s), (w * 0.45, 0.03 * s)], 0.032 * s)
                obs = [self.decal("Mouth_smile", pts, INK, (x, z), 2)]
            elif kind == "worried":
                zz = [(-w * 0.45 + w * 0.9 * k / 6, (0.018 if k % 2 else -0.018) * s) for k in range(7)]
                obs = [self.decal("Mouth_worried", stroke_pts(zz, 0.024 * s, n=4), INK, (x, z), 2)]
            elif kind == "O":
                obs = [self.decal("Mouth_O", ellipse_pts(w * 0.27, w * 0.34), INK, (x, z), 2),
                       self.decal("Mouth_O_Inner", ellipse_pts(w * 0.15, w * 0.13, cz=-w * 0.14), "#7A1E2A", (x, z), 3)]
            elif kind == "teeth":
                hw, hh = w * 0.42, w * teeth_h
                box = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
                obs = [self.decal("Mouth_teeth", box, INK, (x, z), 2)]
                cols = teeth_cols
                tw, th = (2 * hw - 0.02 * s) / cols, (2 * hh - 0.02 * s) / teeth_rows
                for r in range(teeth_rows):
                    for c in range(cols):
                        cx = -hw + 0.01 * s + tw * (c + 0.5)
                        cz = -hh + 0.01 * s + th * (r + 0.5)
                        tooth = [(cx - tw * 0.38, cz - th * 0.32), (cx + tw * 0.38, cz - th * 0.32),
                                 (cx + tw * 0.38, cz + th * 0.32), (cx - tw * 0.38, cz + th * 0.32)]
                        obs.append(self.decal(f"Mouth_teeth_{r}{c}", tooth, EYE_WHITE, (x, z), 3))
            elif kind == "laugh":
                # big open "D" laugh, as in the reference (kid at 27 s, 36 s)
                d = ellipse_pts(w * 0.62, w * 0.5, n=30, cz=0.03 * s, a0=math.pi, a1=2 * math.pi)
                obs = [self.decal("Mouth_laugh", d, INK, (x, z), 2),
                       self.decal("Mouth_laugh_Tongue", ellipse_pts(w * 0.3, w * 0.13, cz=-w * 0.32),
                                  "#E0566A", (x, z), 3)]
            for ob in obs:
                self.hide_when(ob, f"mouth != {i}")
            made += obs
        return made

    def cheeks(self, x, z, r, hexcol="#F29AA0"):
        out = []
        for side, sx in (("L", x), ("R", -x)):
            ob = self.decal(f"Cheek.{side}", ellipse_pts(r, r * 0.6), hexcol, (sx, z), 1)
            self.hide_when(ob, "blush < 0.05")
            out.append(ob)
        return out

    def tears(self, x, z, r, hexcol="#5DB7F0"):
        """Blue tear drops at the outer corners of the eyes (laughing / crying)."""
        out = []
        # classic teardrop: point on top, round at the bottom
        drop = [(r * math.sin(t) * math.sin(t / 2), r * math.cos(t))
                for t in [2 * math.pi * k / 28 for k in range(28)]]
        for side, sx in (("L", x), ("R", -x)):
            ob = self.decal(f"Tear.{side}", drop, hexcol, (sx, z), 7)
            self.hide_when(ob, "tears < 0.5")
            out.append(ob)
        return out

    # ---------------------------------------------------------------- drivers
    def _vars(self, drv, names):
        for n in names:
            v = drv.variables.new()
            v.name = n
            v.type = "SINGLE_PROP"
            v.targets[0].id = self.rig
            v.targets[0].data_path = f'["{n}"]'

    def hide_when(self, ob, expr):
        names = [n for n in CONTROLS if n in expr]
        for path in ("hide_viewport", "hide_render"):
            drv = ob.driver_add(path).driver
            self._vars(drv, names)
            drv.expression = expr

    def drive_offset(self, ob, coeffs, axis_only=None):
        """delta_location in the bone's space so that a control moves the decal
        along the face's own right (pupil_x) / up (pupil_y, brow_raise) axes."""
        pm = ob.matrix_world.to_3x3()
        right_w = pm @ Vector((1, 0, 0))
        up_w = pm @ Vector((0, 0, 1))
        # parent (bone) rotation in world:
        pb = self.rig.pose.bones[ob.parent_bone]
        bone_rot_w = (self.rig.matrix_world @ pb.matrix).to_3x3().normalized()
        inv = bone_rot_w.inverted()
        right_b, up_b = inv @ right_w, inv @ up_w
        for i in range(3):
            terms = []
            for n, k in coeffs.items():
                vec = right_b if n == "pupil_x" else up_b
                if axis_only == "z" and n != "brow_raise":
                    continue
                if abs(vec[i]) > 1e-6:
                    terms.append(f"{n} * {k * vec[i]:.6f}")
            if not terms:
                continue
            drv = ob.driver_add("delta_location", i).driver
            self._vars(drv, list(coeffs))
            drv.expression = " + ".join(terms)


# --------------------------------------------------------------------------- rig

def build_rig(name, coll, height, hand_x, hand_z):
    arm = bpy.data.armatures.new("RIG_" + name)
    rig = bpy.data.objects.new("RIG_" + name, arm)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    root = eb.new("root")
    root.head, root.tail = (0, 0, 0), (0, -0.4 * height, 0)
    body = eb.new("body")
    body.head, body.tail = (0, 0, 0), (0, 0, height)
    body.parent = root
    hat = eb.new("hat")
    hat.head, hat.tail = (0, 0, height * 0.95), (0, 0, height * 1.2)
    hat.parent = body
    for side, sx in (("L", hand_x), ("R", -hand_x)):
        h = eb.new(f"hand.{side}")
        h.head, h.tail = (sx, 0, hand_z), (sx, 0, hand_z + 0.12 * height)
        h.parent = root
    bpy.ops.object.mode_set(mode="OBJECT")
    for key, (dflt, lo, hi, desc) in CONTROLS.items():
        rig[key] = dflt
        ui = rig.id_properties_ui(key)
        ui.update(min=lo, max=hi, description=desc)
    # squash & stretch with preserved volume on the body bone
    pb = rig.pose.bones["body"]
    for i in range(3):
        drv = pb.driver_add("scale", i).driver
        v = drv.variables.new()
        v.name, v.type = "squash", "SINGLE_PROP"
        v.targets[0].id = rig
        v.targets[0].data_path = '["squash"]'
        # bone Y axis is the body's height axis
        drv.expression = "1 + squash" if i == 1 else "1 / sqrt(max(0.2, 1 + squash))"
    return rig


def parent_to_bone(ob, rig, bone):
    mw = ob.matrix_world.copy()
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    bpy.context.view_layer.update()
    ob.matrix_world = mw


def costume_switch(objs, rig, index):
    for ob in objs:
        for path in ("hide_viewport", "hide_render"):
            drv = ob.driver_add(path).driver
            v = drv.variables.new()
            v.name, v.type = "costume", "SINGLE_PROP"
            v.targets[0].id = rig
            v.targets[0].data_path = '["costume"]'
            drv.expression = f"costume != {index}"
