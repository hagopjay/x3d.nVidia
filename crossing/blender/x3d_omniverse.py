# SPDX-License-Identifier: GPL-3.0-or-later
"""X3D to Omniverse, through Blender.

Blender's USD exporter writes geometry, materials, cameras and lights, and no physics at all. This add-on adds what is missing
while the file is being written (Blender's own USDHook), so File > Export > Universal Scene Description gives a stage that
Omniverse, Isaac Sim and Newton can simulate:

    Blender rigid bodies          UsdPhysics rigid bodies, colliders, mass, friction, bounce
    Blender rigid body joints     fixed, ball, hinge, slider and six-axis joints, with stops and break forces
    a robot from X3D metadata     one articulation: exact mass, centre of mass and inertia of each link, motors with limits
    building data (IFC) in X3D    GlobalId, class, name, material and density on each element, plus a semantic label

It also reads two kinds of X3D that a mesh importer would flatten: a robot carried as metadata (urn:x3d-robotics:2), and a
building carried as shapes with IFC metadata. Ordinary X3D RigidBodyPhysics scenes come in through x3d-blender-io, which already
makes Blender rigid bodies of them. What cannot cross is listed in `report()`, never dropped in silence.

The readers `read_robot` and `read_building` need no Blender, so a test or another tool can use them.
"""
from __future__ import annotations

import json
import math
import os
import re
import xml.etree.ElementTree as ET

bl_info = {"name": "X3D to Omniverse", "author": "x3d.nVidia", "version": (1, 0, 0), "blender": (5, 0, 0), "category": "Import-Export",
           "location": "File > Import > X3D for simulation; File > Export > Universal Scene Description", "description": "Physics, robots and building data survive Blender's USD export"}

HELPER, X3D_BODY = "x3d_physics_helper", "x3d_rigid_body"      # what x3d-blender-io leaves on the objects of an X3D RigidBodyPhysics scene
SIM = "x3d_sim"          # custom property on an object: JSON with what Blender itself has no field for
LOST: list[str] = []


def report():
    """What the last export could not carry, one line each."""
    return list(LOST)


# ------------------------------------------------------------------------------------------------ reading X3D, no Blender needed
def _floats(s):
    return [float(x) for x in s.replace(",", " ").split()]


def _strings(s):
    q = re.findall(r'"((?:[^"\\]|\\.)*)"', s)
    return [x.replace('\\"', '"') for x in q] if q else ([s] if s else [])


def metadata(node):
    """An X3D MetadataSet as a dict. A repeated name keeps its last value."""
    out = {}
    for c in node:
        n = c.get("name", "")
        if c.tag == "MetadataSet": out[n] = metadata(c)
        elif c.tag == "MetadataString": v = _strings(c.get("value", "")); out[n] = v[0] if len(v) == 1 else v
        elif c.tag in ("MetadataFloat", "MetadataDouble"): v = _floats(c.get("value", "")); out[n] = v[0] if len(v) == 1 else v
        elif c.tag == "MetadataInteger": v = [int(x) for x in c.get("value", "").replace(",", " ").split()]; out[n] = v[0] if len(v) == 1 else v
    return out


def _sets(node, name):
    return [metadata(m) for m in node if m.tag == "MetadataSet" and m.get("name") == name]


def read_robot(path):
    """A robot from X3D metadata: {name, root, links: {name: {...}}, joints: [...]}. Lengths in metres, URDF frames (z up)."""
    root = ET.parse(path).getroot(); links, joints, robot = {}, [], {}

    def walk(node, link):
        for m in _sets(node, "org.x3d.robotics.robot"): robot.update(m)
        for m in _sets(node, "org.x3d.robotics.link"):
            link = m["urdf.link_name"]; I = m.get("urdf.inertial"); links[link] = {"mass": I["mass"] if I else 0.0, "com": I["origin"] if I else [0, 0, 0, 0, 0, 0, 1], "inertia": I["inertia"] if I else [0] * 6, "visual": [], "collision": []}
        for kind in ("visual", "collision"):
            for m in _sets(node, "org.x3d.robotics." + kind):
                colour = None
                for a in node.iter("PhysicalMaterial"): colour = {"rgb": _floats(a.get("baseColor", ".8 .8 .8")), "metal": float(a.get("metallic", 0)), "rough": float(a.get("roughness", .5))}; break
                links[link][kind].append({"name": m.get("urdf.name", f"{link}_{kind}_{len(links[link][kind])}"), "origin": m["urdf.origin"], "geometry": m["urdf.geometry"], "file": m.get("urdf.filename", ""), "size": m.get("urdf.size"), "scale": m.get("urdf.scale", [1, 1, 1]), "colour": colour})
        for m in _sets(node, "org.x3d.robotics.joint"):
            joints.append({"name": m["urdf.joint_name"], "type": m["urdf.joint_type"], "parent": m["urdf.parent_link"], "child": m["urdf.child_link"], "origin": m["urdf.origin"], "axis": m["urdf.axis"],
                           "limit": m.get("urdf.limit"), "dynamics": m.get("urdf.dynamics", {}), "mimic": m.get("urdf.mimic")})
        for c in node:
            if not c.tag.startswith("Metadata"): walk(c, link)
    walk(root.find("Scene"), None)
    if not links: raise ValueError("no org.x3d.robotics.link metadata in " + str(path))
    return {"name": robot.get("robot.name", "robot"), "root": robot.get("robot.root"), "links": links, "joints": joints}


def _turn(M, node):
    """One X3D Transform applied after M (3 rows of 4). T C R S -C, as the standard orders them."""
    g = lambda k, d: _floats(node.get(k, d)); t, c, r, k = g("translation", "0 0 0"), g("center", "0 0 0"), g("rotation", "0 0 1 0"), g("scale", "1 1 1"); n = math.hypot(*r[:3]) or 1.0; x, y, z = (q / n for q in r[:3]); co, si = math.cos(r[3]), math.sin(r[3]); v = 1 - co
    if any(g("scaleOrientation", "0 0 1 0")[3:]) and len(set(k)) > 1: LOST.append(f"{node.get('DEF', 'Transform')}: scaleOrientation is not read")
    R = [[co + x * x * v, x * y * v - z * si, x * z * v + y * si], [y * x * v + z * si, co + y * y * v, y * z * v - x * si], [z * x * v - y * si, z * y * v + x * si, co + z * z * v]]; A = [[R[i][j] * k[j] for j in range(3)] for i in range(3)]; A = [A[i] + [t[i] + c[i] - sum(A[i][j] * c[j] for j in range(3))] for i in range(3)]
    return [[sum(M[i][q] * A[q][j] for q in range(3)) + (M[i][3] if j == 3 else 0) for j in range(4)] for i in range(3)]


def read_building(path):
    """Shapes that carry an Ifc... MetadataSet: [{class, data, points, faces, rgb}], placed in the axes of the file (y up)."""
    root = ET.parse(path).getroot(); out = []

    def walk(node, M):
        if node.tag == "Transform": M = _turn(M, node)
        if node.tag == "Shape": one(node, M); return
        for c in node:
            if not c.tag.startswith("Metadata"): walk(c, M)

    def one(sh, M):
        meta = next((m for m in sh if m.tag == "MetadataSet" and m.get("name", "").startswith("Ifc")), None); g = next((c for c in sh if c.tag in ("IndexedFaceSet", "IndexedTriangleSet")), None)
        if meta is None or g is None: return
        c = g.find("Coordinate"); v = _floats(c.get("point")); points = [tuple(sum(M[i][j] * v[n + j] for j in range(3)) + M[i][3] for i in range(3)) for n in range(0, len(v), 3)]; faces = []
        if g.tag == "IndexedTriangleSet": ix = [int(i) for i in g.get("index").replace(",", " ").split()]; faces = [tuple(ix[i:i + 3]) for i in range(0, len(ix), 3)]
        else:
            f = []
            for i in (int(i) for i in g.get("coordIndex").replace(",", " ").split()):
                if i < 0: faces.append(tuple(f)); f = []
                else: f.append(i)
            if f: faces.append(tuple(f))
        m = next(iter(sh.iter("PhysicalMaterial")), None); d = next(iter(sh.iter("Material")), None); a = m if m is not None else d; rgb = _floats(a.get("baseColor") or a.get("diffuseColor") or ".8 .8 .8") if a is not None else [.8] * 3
        out.append({"class": meta.get("name"), "data": metadata(meta), "points": points, "faces": faces, "rgb": rgb, "transparency": float(a.get("transparency", 0)) if a is not None else 0.0})
    walk(root.find("Scene"), [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]); return out


# ------------------------------------------------------------------------------------------------ Blender
try:
    import bpy
    from mathutils import Matrix, Quaternion, Vector
except ImportError:
    bpy = None


def _pose(o):
    """URDF origin (x y z, quaternion x y z w) as a matrix."""
    return Matrix.Translation(o[:3]) @ Quaternion((o[6], o[3], o[4], o[5])).normalized().to_matrix().to_4x4()


def _material(name, rgb, metal=0.0, rough=.5, alpha=1.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name)
    if m.node_tree is None: m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (*rgb[:3], 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    b.inputs["Alpha"].default_value = alpha; m.diffuse_color = (*rgb[:3], alpha); return m


def _place(ob, M):
    """Put an object at a pose without a trace of scale (matrix_world would leave 1.0000005)."""
    ob.rotation_mode = "QUATERNION"; ob.location = M.translation; ob.rotation_quaternion = M.to_quaternion().normalized(); ob.scale = (1, 1, 1); bpy.context.view_layer.update() if ob.parent else None


def _rigid(ob, kind, shape, mass=1.0):
    sc = bpy.context.scene
    if sc.rigidbody_world is None: bpy.ops.rigidbody.world_add()
    if sc.rigidbody_world.collection is None: sc.rigidbody_world.collection = bpy.data.collections.new("RigidBodyWorld")
    if ob.name not in sc.rigidbody_world.collection.objects: sc.rigidbody_world.collection.objects.link(ob)
    if ob.rigid_body is None:
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]): bpy.ops.rigidbody.object_add(type=kind)
    ob.rigid_body.type = kind; ob.rigid_body.collision_shape = shape; ob.rigid_body.mass = max(mass, 1e-4); return ob.rigid_body


def _stl(path, scale):
    """Binary STL as points and triangles, corners merged."""
    import struct
    b = open(path, "rb").read(); n = struct.unpack_from("<I", b, 80)[0]
    if len(b) < 84 + 50 * n: raise ValueError(f"{path} is not a binary STL")
    at, P, F = {}, [], []
    for i in range(n):
        v = struct.unpack_from("<9f", b, 84 + 50 * i + 12); f = []
        for k in (0, 3, 6):
            p = tuple(v[k:k + 3])
            if p not in at: at[p] = len(P); P.append([p[j] * scale[j] for j in range(3)])
            f.append(at[p])
        if len(set(f)) == 3: F.append(f)
    return P, F


def _glb(path):
    """A GLB's triangles as they are stored (the exporter that made these files kept URDF axes, so nothing is turned)."""
    import struct
    import numpy as np
    b = open(path, "rb").read(); n = struct.unpack_from("<I", b, 12)[0]; js = json.loads(b[20:20 + n]); blob = b[20 + n + 8:]; T = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}; W = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def acc(i):
        a = js["accessors"][i]; v = js["bufferViews"][a["bufferView"]]; o = v.get("byteOffset", 0) + a.get("byteOffset", 0); t = np.dtype(T[a["componentType"]]); w = W[a["type"]]; st = v.get("byteStride") or t.itemsize * w
        return np.ndarray((a["count"], w), t, blob, o, (st, t.itemsize)).copy()
    out = []
    for me in js["meshes"]:
        for p in me["primitives"]:
            P = acc(p["attributes"]["POSITION"]); F = acc(p["indices"]).reshape(-1, 3) if "indices" in p else np.arange(len(P)).reshape(-1, 3); N = acc(p["attributes"]["NORMAL"]) if "NORMAL" in p["attributes"] else None; out.append((P, F, N))
    if any(any(k in nd for k in ("matrix", "translation", "rotation", "scale")) for nd in js.get("nodes", [])): LOST.append(f"{os.path.basename(path)}: node transforms inside the file are not applied")
    return out


def _new_mesh(name, P, F, N=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, p)) for p in P], [], [tuple(map(int, f)) for f in F]); me.validate(); me.update()
    if N is not None and len(me.vertices) == len(P):
        for p in me.polygons: p.use_smooth = True
        me.normals_split_custom_set_from_vertices([tuple(map(float, n)) for n in N])
    return me


def import_robot(path, at=None, drive=None, collection=None):
    """Bring a robot in from X3D metadata. Each link with mass becomes one rigid body; massless marker frames stay plain
    frames (as rigid bodies PhysX would give each of them one kilogram). Returns {link name: object}."""
    R = read_robot(path); col = collection or bpy.data.collections.new(R["name"]); base = Matrix(at) if at else Matrix()
    if collection is None: bpy.context.scene.collection.children.link(col)
    world, body = {R["root"]: base}, {}; J = {j["child"]: j for j in R["joints"]}; objs = {}; folder = os.path.dirname(os.path.abspath(path))

    def frame(l):
        if l not in world: j = J[l]; world[l] = frame(j["parent"]) @ _pose(j["origin"])
        return world[l]

    def carrier(l):
        """The link that carries this one's weight: itself, or the nearest one up through fixed joints."""
        while R["links"][l]["mass"] <= 0 and l in J and J[l]["type"] == "fixed": l = J[l]["parent"]
        return l
    for l, d in R["links"].items():
        M = frame(l)
        if d["mass"] <= 0:
            ob = bpy.data.objects.new(l, None); ob.empty_display_size = .03; col.objects.link(ob); _place(ob, M); ob[SIM] = json.dumps({"frame_of": carrier(l) if R["links"][carrier(l)]["mass"] > 0 else None}); objs[l] = ob; continue
        P, F = [], []
        for c in d["collision"]:
            if c["geometry"] == "mesh": p, f = _stl(os.path.join(folder, c["file"].replace("package://", "")), c["scale"])
            elif c["geometry"] == "box": h = [x / 2 for x in c["size"]]; p = [(sx * h[0], sy * h[1], sz * h[2]) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]; f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
            else: LOST.append(f"{l}: collision shape {c['geometry']} is not read"); continue
            O = _pose(c["origin"]); n = len(P); P += [O @ Vector(q) for q in p]; F += [tuple(i + n for i in q) for q in f]
        ob = bpy.data.objects.new(l, _new_mesh(l + "_collision", P, F)); col.objects.link(ob); _place(ob, M); ob.hide_render = True; ob.display_type = "WIRE"
        _rigid(ob, "ACTIVE", "CONVEX_HULL", d["mass"]); q = d["com"]
        ob[SIM] = json.dumps({"mass": d["mass"], "com": q[:3], "com_quat_xyzw": q[3:], "inertia": d["inertia"], "guide": True}); objs[l] = ob; body[l] = ob
        for v in d["visual"]:
            f = os.path.join(folder, v["file"].replace("package://", "")); mat = _material("robot_%02x%02x%02x" % tuple(int(255 * x) for x in v["colour"]["rgb"]), v["colour"]["rgb"], v["colour"]["metal"], v["colour"]["rough"]) if v["colour"] else None
            for k, (p, t, n) in enumerate(_glb(f)):
                o = bpy.data.objects.new(v["name"] + (f"_{k}" if k else ""), _new_mesh(v["name"], p, t, n)); col.objects.link(o); o.parent = ob; o.matrix_local = _pose(v["origin"]) @ Matrix.Diagonal((*v["scale"], 1))
                if mat: o.data.materials.append(mat)
    for j in R["joints"]:
        a, b = carrier(j["parent"]), j["child"]
        if R["links"][b]["mass"] <= 0: continue
        grounded = R["links"][a]["mass"] <= 0; O = frame(b); ax = Vector(j["axis"]).normalized(); kind = {"revolute": "HINGE", "continuous": "HINGE", "prismatic": "SLIDER", "fixed": "FIXED"}.get(j["type"])
        if kind is None: LOST.append(f"{j['name']}: a {j['type']} joint is not read"); continue
        rot = Vector((0, 0, 1) if kind == "HINGE" else (1, 0, 0)).rotation_difference(ax) if kind != "FIXED" else Quaternion()   # the smallest turn, so a z axis keeps the link's own axes
        e = bpy.data.objects.new(j["name"], None); e.empty_display_size = .06; col.objects.link(e); _place(e, O @ rot.to_matrix().to_4x4())
        with bpy.context.temp_override(object=e, active_object=e, selected_objects=[e]): bpy.ops.rigidbody.constraint_add(type=kind)
        c = e.rigid_body_constraint; c.object1 = None if grounded else body[a]; c.object2 = body[b]; c.disable_collisions = True; L = j["limit"]
        s = {"joint": j["name"], "articulation": R["name"], "grounded": grounded}
        if L and kind == "HINGE" and j["type"] == "revolute": c.use_limit_ang_z = True; c.limit_ang_z_lower, c.limit_ang_z_upper = L["lower"], L["upper"]
        if L and kind == "SLIDER": c.use_limit_lin_x = True; c.limit_lin_x_lower, c.limit_lin_x_upper = L["lower"], L["upper"]
        if L and kind != "FIXED": s |= {"effort": L.get("effort"), "velocity": L.get("velocity")}; s |= dict(zip(("stiffness", "damping"), (drive or {}).get(j["name"], (0, 0)))); s["friction"] = j["dynamics"].get("friction", 0); s["viscous"] = j["dynamics"].get("damping", 0)
        if j["mimic"]: s["mimic"] = j["mimic"]; LOST.append(f"{j['name']}: follows {j['mimic']['joint']}; USD has no neutral way to say so, drive both")
        e[SIM] = json.dumps(s)
    return objs


def _solid(P, faces, rho):
    """Volume, centre of mass and inertia (ixx ixy ixz iyy iyz izz, about the centre of mass) of a closed mesh, exactly, by tetrahedra."""
    import numpy as np
    P = np.asarray(P, float); T = np.array([(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)]); a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]; v = np.einsum("ij,ij->i", a, np.cross(b, c)) / 6; V = v.sum(); s = a + b + c; com = (v[:, None] * s).sum(0) / 4 / V
    C = (np.einsum("i,ij,ik->jk", v, s, s) + sum(np.einsum("i,ij,ik->jk", v, x, x) for x in (a, b, c))) / 20 - V * np.outer(com, com); C *= rho * np.sign(V); J = np.trace(C) * np.eye(3) - C; return abs(V), com.tolist(), [float(J[i, j]) for i, j in ((0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2))]


def import_building(path, dynamic=False, collection=None):
    """Bring a building in from X3D shapes with IFC metadata. Fixed colliders by default; `dynamic` gives every element its weight
    and lets it fall. Weight is volume times the Density in the file. Returns the objects."""
    import bmesh
    name = os.path.splitext(os.path.basename(path))[0]; col = collection or bpy.data.collections.new(name); used, out = set(), []
    if collection is None: bpy.context.scene.collection.children.link(col)
    Z = Matrix.Rotation(math.pi / 2, 4, "X")      # X3D is y up, Blender and Omniverse are z up
    for e in read_building(path):
        d = e["data"]; P = [Z @ Vector(p) for p in e["points"]]; lo = [min(p[k] for p in P) for k in range(3)]; hi = [max(p[k] for p in P) for k in range(3)]; c = Vector([(a + b) / 2 for a, b in zip(lo, hi)])
        n = re.sub(r"[^A-Za-z0-9]+", "_", d.get("Name", e["class"])).strip("_"); n = n if n not in used else f"{n}_{len(used)}"; used.add(n)
        me = _new_mesh(n, [p - c for p in P], e["faces"]); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); vol = abs(bm.calc_volume()); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(n, me); col.objects.link(ob); ob.location = c
        mat = d.get("Material", "unnamed"); me.materials.append(_material(f"{mat}_%02x%02x%02x" % tuple(int(255 * x) for x in e["rgb"]), e["rgb"], alpha=1 - e["transparency"]))
        rho = float(d.get("Density", 0)); mass = vol * rho; _, com, J = _solid([p - c for p in P], e["faces"], rho)
        if not rho: LOST.append(f"{n}: no Density in the file, so no weight")
        _rigid(ob, "ACTIVE" if dynamic else "PASSIVE", "CONVEX_HULL" if dynamic else "MESH", mass or 1)
        ob[SIM] = json.dumps({"mass": mass, "density": rho, "volume": vol, **({"com": com, "com_quat_xyzw": [0, 0, 0, 1], "inertia": J} if mass else {}), "ifc": {"class": e["class"], **{k: v for k, v in d.items() if isinstance(v, (str, int, float))}}, "label": e["class"]}); out.append(ob)
    return out


# ------------------------------------------------------------------------------------------------ writing USD
def _principal(I):
    """Principal moments and axes of ixx ixy ixz iyy iyz izz, as (diagonal, quaternion w x y z)."""
    import numpy as np
    xx, xy, xz, yy, yz, zz = I; w, V = np.linalg.eigh(np.array([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]], float))
    if np.linalg.det(V) < 0: V[:, 0] *= -1
    q = Matrix(V.tolist()).to_quaternion(); return [float(x) for x in w], (q.w, q.x, q.y, q.z)


def _write(stage, prims, scene):
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics, UsdShade
    LOST[:] = [x for x in LOST if "follows" in x or "not read" in x or "Density" in x]; root = stage.GetDefaultPrim() or stage.GetPrimAtPath("/root") or next(iter(stage.GetPseudoRoot().GetChildren())); stage.SetDefaultPrim(root); top = root.GetPath()
    path = {}
    for p, ids in prims.items():
        for i in ids:
            if isinstance(i, bpy.types.Object): path.setdefault(i.name, p)
    UsdPhysics.SetStageKilogramsPerUnit(stage, 1.0); L = UsdGeom.GetStageMetersPerUnit(stage) or 1.0; W = UsdGeom.XformCache()
    ps = UsdPhysics.Scene.Define(stage, top.AppendChild("PhysicsScene")); g = Vector(scene.gravity) if scene.use_gravity else Vector((0, 0, 0)); ps.CreateGravityDirectionAttr(Gf.Vec3f(*(g.normalized() if g.length else (0, 0, -1)))); ps.CreateGravityMagnitudeAttr(g.length / L)
    q = ps.GetPrim(); q.AddAppliedSchema("PhysxSceneAPI"); q.CreateAttribute("physxScene:bounceThreshold", Sdf.ValueTypeNames.Float, False).Set(.01 / L); q.CreateAttribute("physxScene:enableCCD", Sdf.ValueTypeNames.Bool, False).Set(True)   # small fast things must not pass through walls
    if scene.get("x3d_gravity_once_per_step"): q.CreateAttribute("physxScene:enableExternalForcesEveryIteration", Sdf.ValueTypeNames.Bool, False).Set(False)   # the classic step that textbook step-by-step answers assume; Omniverse's own default is finer
    sim = lambda o: json.loads(o[SIM]) if SIM in o else {}
    mats = {}
    for n in ("PhysicsMaterials", "joints"): UsdGeom.Scope.Define(stage, top.AppendChild(n))

    def surface(rb):
        k = (round(rb.friction, 6), round(rb.restitution, 6))
        if k not in mats:
            m = UsdShade.Material.Define(stage, top.AppendChild("PhysicsMaterials").AppendChild(("mu%g_e%g" % k).replace(".", "p").replace("-", "m"))); a = UsdPhysics.MaterialAPI.Apply(m.GetPrim()); a.CreateStaticFrictionAttr(k[0]); a.CreateDynamicFrictionAttr(k[0]); a.CreateRestitutionAttr(k[1]); a.CreateDensityAttr(0.0)
            # Blender multiplies the two surfaces' values at a contact; PhysX averages them unless told otherwise
            q = m.GetPrim(); q.AddAppliedSchema("PhysxMaterialAPI")
            for n in ("frictionCombineMode", "restitutionCombineMode"): q.CreateAttribute("physxMaterial:" + n, Sdf.ValueTypeNames.Token, False, Sdf.VariabilityUniform).Set("multiply")
            mats[k] = m
        return mats[k]
    HOW = {"BOX": "boundingCube", "SPHERE": "boundingSphere", "CONVEX_HULL": "convexHull", "CAPSULE": "convexHull", "CYLINDER": "convexHull", "CONE": "convexHull", "MESH": "none"}

    def collider(ob, moving):
        rb = ob.rigid_body; meshes = [c for c in stage.GetPrimAtPath(path[ob.name]).GetChildren() if c.IsA(UsdGeom.Mesh) and not any(c.GetPath() == q for n, q in path.items())]
        if not meshes: LOST.append(f"{ob.name}: no mesh to collide with"); return
        for m in meshes:
            UsdPhysics.CollisionAPI.Apply(m).CreateCollisionEnabledAttr(not ob.get("x3d_no_collision")); how = HOW[rb.collision_shape]
            if how == "none" and moving: how = "convexDecomposition"; LOST.append(f"{ob.name}: a moving body cannot use its exact mesh; it collides as several convex pieces")
            UsdPhysics.MeshCollisionAPI.Apply(m).CreateApproximationAttr(how); UsdShade.MaterialBindingAPI.Apply(m).Bind(surface(rb), UsdShade.Tokens.weakerThanDescendants, "physics")
            if sim(ob).get("guide"): UsdGeom.Imageable(m).CreatePurposeAttr(UsdGeom.Tokens.guide)
    arts, bodies = {}, {}
    for ob in scene.objects:
        if ob.name not in path or ob.get(HELPER): continue
        P = stage.GetPrimAtPath(path[ob.name]); s = sim(ob); rb = ob.rigid_body
        if "ifc" in s:
            for k, v in s["ifc"].items(): P.CreateAttribute("x3d:ifc:" + re.sub(r"\W", "_", k), Sdf.ValueTypeNames.String if isinstance(v, str) else Sdf.ValueTypeNames.Double, True).Set(v)
        if s.get("label"):
            try:
                from pxr import UsdSemantics
                UsdSemantics.LabelsAPI.Apply(P, "class").CreateLabelsAttr([s["label"]])
            except ImportError: LOST.append("semantic labels need a newer OpenUSD")
        if rb is None or (ob.parent and ob.parent.rigid_body and ob.parent.rigid_body.collision_shape == "COMPOUND"): continue
        moving = rb.type == "ACTIVE" and rb.enabled
        if ob.parent and any(a.rigid_body for a in _up(ob)): LOST.append(f"{ob.name}: a body inside another body; USD does not allow it"); continue
        if moving or rb.kinematic:
            UsdPhysics.RigidBodyAPI.Apply(P); bodies[ob.name] = P
            if rb.kinematic or not moving: UsdPhysics.RigidBodyAPI(P).CreateKinematicEnabledAttr(True)
            m = UsdPhysics.MassAPI.Apply(P); m.CreateMassAttr(s.get("mass", rb.mass))
            if "inertia" in s:
                w, q = _principal(s["inertia"]); r = Quaternion((s["com_quat_xyzw"][3], *s["com_quat_xyzw"][:3])) @ Quaternion(q); m.CreateCenterOfMassAttr(Gf.Vec3f(*[x / L for x in s["com"]])); m.CreateDiagonalInertiaAttr(Gf.Vec3f(*[x / L / L for x in w])); m.CreatePrincipalAxesAttr(Gf.Quatf(r.w, r.x, r.y, r.z))
            if not s.get("guide"):
                put = lambda k, t, v: P.CreateAttribute("physxRigidBody:" + k, t, False).Set(v); F = Sdf.ValueTypeNames.Float; P.AddAppliedSchema("PhysxRigidBodyAPI"); put("linearDamping", F, rb.linear_damping); put("angularDamping", F, rb.angular_damping); put("enableCCD", Sdf.ValueTypeNames.Bool, not rb.kinematic); put("solverPositionIterationCount", Sdf.ValueTypeNames.Int, min(255, max(4, scene.rigidbody_world.solver_iterations)))
                if not rb.use_deactivation: put("sleepThreshold", F, 0.0)
            f = json.loads(ob[X3D_BODY])["fields"] if X3D_BODY in ob else {}; A = Matrix.Rotation(math.pi / 2, 3, "X")     # X3D's start speeds, which Blender has no field for
            for k, call, unit in (("linearVelocity", "CreateVelocityAttr", 1 / L), ("angularVelocity", "CreateAngularVelocityAttr", 180 / math.pi)):
                if any(f.get(k, ())): getattr(UsdPhysics.RigidBodyAPI(P), call)(Gf.Vec3f(*(A @ Vector(f[k]) * unit)))
        elif s.get("mass"):
            for m in P.GetChildren():
                if m.IsA(UsdGeom.Mesh): UsdPhysics.MassAPI.Apply(m).CreateMassAttr(s["mass"]); break
        for o in ([c for c in ob.children if c.rigid_body and c.name in path] if rb.collision_shape == "COMPOUND" else [ob]): collider(o, moving)

    def local(ob, M):
        """The joint frame as seen from a body: position in the prim's own (scaled) space, rotation without scale."""
        if ob is None: return Gf.Vec3f(*(M.translation / L)), Gf.Quatf(*M.to_quaternion())
        # Read the pose from the stage, not from Blender: this is where the exporter actually put the prim
        X = W.GetLocalToWorldTransform(stage.GetPrimAtPath(path[ob.name])); p = X.GetInverse().Transform(Gf.Vec3d(*(M.translation / L))); q = X.RemoveScaleShear().ExtractRotationQuat(); im = q.GetImaginary(); r = Quaternion((q.GetReal(), *im)).normalized().conjugated() @ M.to_quaternion(); return Gf.Vec3f(p), Gf.Quatf(r.w, r.x, r.y, r.z)
    gone = []
    for e in scene.objects:
        c = e.rigid_body_constraint
        if c is None: continue
        if e.get(HELPER) and c.type == "MOTOR": gone.append(e.name); continue      # a stand-in for a start speed, written above as the speed itself
        s = sim(e); a, b = c.object1, c.object2
        if b is None or b.name not in path or (a and a.name not in path): LOST.append(f"{e.name}: a joint without both of its bodies"); continue
        if (a is None or a.name not in bodies) and b.name not in bodies: LOST.append(f"{e.name}: a joint between two things that cannot move"); continue
        jp = top.AppendChild("joints").AppendChild(re.sub(r"\W", "_", e.name)); M = e.matrix_world.normalized(); T = c.type; deg = math.degrees
        if T == "FIXED": j = UsdPhysics.FixedJoint.Define(stage, jp)
        elif T == "POINT": j = UsdPhysics.SphericalJoint.Define(stage, jp); j.CreateAxisAttr("X")
        elif T == "HINGE":
            j = UsdPhysics.RevoluteJoint.Define(stage, jp); j.CreateAxisAttr("Z")
            if c.use_limit_ang_z: j.CreateLowerLimitAttr(deg(c.limit_ang_z_lower)); j.CreateUpperLimitAttr(deg(c.limit_ang_z_upper))
        elif T == "SLIDER":
            j = UsdPhysics.PrismaticJoint.Define(stage, jp); j.CreateAxisAttr("X")
            if c.use_limit_lin_x: j.CreateLowerLimitAttr(c.limit_lin_x_lower / L); j.CreateUpperLimitAttr(c.limit_lin_x_upper / L)
        elif T in ("GENERIC", "GENERIC_SPRING", "PISTON"):
            j = UsdPhysics.Joint.Define(stage, jp)
            for ax in "xyz":
                for kind, usd, k in (("lin", "trans", 1 / L), ("ang", "rot", 180 / math.pi)):
                    if T == "PISTON" and ax != "x": lo, hi, on = 0, 0, True
                    else: lo, hi, on = getattr(c, f"limit_{kind}_{ax}_lower"), getattr(c, f"limit_{kind}_{ax}_upper"), getattr(c, f"use_limit_{kind}_{ax}")
                    if on: q = UsdPhysics.LimitAPI.Apply(j.GetPrim(), usd + ax.upper()); (lo, hi) = (lo, hi) if hi > lo else (1.0, -1.0); q.CreateLowAttr(lo * k if hi > lo else 1.0); q.CreateHighAttr(hi * k if hi > lo else -1.0)
                    if T == "GENERIC_SPRING" and getattr(c, f"use_spring_{'ang_' if kind == 'ang' else ''}{ax}"):
                        q = UsdPhysics.DriveAPI.Apply(j.GetPrim(), usd + ax.upper()); q.CreateTypeAttr("force"); q.CreateStiffnessAttr(getattr(c, f"spring_stiffness_{'ang_' if kind == 'ang' else ''}{ax}") * (math.pi / 180 if kind == "ang" else 1)); q.CreateDampingAttr(getattr(c, f"spring_damping_{'ang_' if kind == 'ang' else ''}{ax}") * (math.pi / 180 if kind == "ang" else 1))
        else: LOST.append(f"{e.name}: a {T} constraint has no USD joint"); gone.append(e.name); continue
        for i, o in ((0, a), (1, b)):
            p, q = local(o, M); getattr(j, f"CreateLocalPos{i}Attr")(p); getattr(j, f"CreateLocalRot{i}Attr")(q)
            if o: getattr(j, f"CreateBody{i}Rel")().SetTargets([path[o.name]])
        j.CreateCollisionEnabledAttr(not c.disable_collisions)
        if c.use_breaking: j.CreateBreakForceAttr(c.breaking_threshold * bpy.context.scene.render.fps * (scene.rigidbody_world.substeps_per_frame if scene.rigidbody_world else 1)); LOST.append(f"{e.name}: Blender breaks on an impulse per step, USD on a force; converted at this scene's step")
        if T in ("HINGE", "SLIDER") and s.get("effort") is not None:
            k = math.pi / 180 if T == "HINGE" else 1.0   # USD counts hinge angles in degrees, so its motor gains are per degree
            d = UsdPhysics.DriveAPI.Apply(j.GetPrim(), "angular" if T == "HINGE" else "linear"); d.CreateTypeAttr("force"); d.CreateStiffnessAttr(s.get("stiffness", 0) * k); d.CreateDampingAttr(s.get("damping", 0) * k); d.CreateMaxForceAttr(s["effort"]); d.CreateTargetPositionAttr(0.0)
            if s.get("velocity"): j.GetPrim().AddAppliedSchema("PhysxJointAPI"); j.GetPrim().CreateAttribute("physxJoint:maxJointVelocity", Sdf.ValueTypeNames.Float, False).Set(s["velocity"] / k if T == "HINGE" else s["velocity"] / L)
        if s.get("articulation"):
            arts.setdefault(s["articulation"], []).append((s, j, b))
            for k in ("friction", "viscous"):
                if s.get(k): j.GetPrim().CreateAttribute("x3d:urdf:" + k, Sdf.ValueTypeNames.Double, True).Set(float(s[k]))
        gone.append(e.name)
    for name, js in arts.items():
        first = next((x for x in js if x[0].get("grounded")), None)
        # A robot bolted to the world: PhysX takes a fixed-base articulation from a root on the bolting joint itself
        UsdPhysics.ArticulationRootAPI.Apply(first[1].GetPrim() if first else stage.GetPrimAtPath(path[js[0][2].name]))
    for n in gone:
        if n in path: stage.RemovePrim(path[n])
    stage.GetRootLayer().customLayerData = {**stage.GetRootLayer().customLayerData, "x3d_omniverse": {"version": ".".join(map(str, bl_info["version"])), "lost": "; ".join(LOST)}}


def _up(ob):
    while ob.parent: ob = ob.parent; yield ob


if bpy:
    class X3D_USDHook(bpy.types.USDHook):
        bl_idname = "X3D_USDHook"; bl_label = "X3D to Omniverse"; bl_description = "Write rigid bodies, joints, robots and building data into the USD file"

        @staticmethod
        def on_export(ctx):
            try: _write(ctx.get_stage(), ctx.get_prim_map(), bpy.context.scene)
            except Exception as e:
                import traceback
                traceback.print_exc(); LOST.append(f"the physics was not written: {e}"); return False
            return True

    class IMPORT_OT_x3d_sim(bpy.types.Operator):
        bl_idname = "import_scene.x3d_simulation"; bl_label = "X3D for simulation (.x3d)"; bl_options = {"REGISTER", "UNDO"}
        filepath: bpy.props.StringProperty(subtype="FILE_PATH"); filter_glob: bpy.props.StringProperty(default="*.x3d", options={"HIDDEN"})
        dynamic: bpy.props.BoolProperty(name="Let the building fall", description="Give every building element its weight instead of fixing it in place", default=False)

        def invoke(self, context, event): context.window_manager.fileselect_add(self); return {"RUNNING_MODAL"}

        def execute(self, context):
            t = open(self.filepath, encoding="utf-8").read()
            if "org.x3d.robotics.link" in t: n = len(import_robot(self.filepath)); self.report({"INFO"}, f"Robot: {n} links and frames")
            elif re.search(r"MetadataSet[^>]*name=[\"']Ifc", t): n = len(import_building(self.filepath, self.dynamic)); self.report({"INFO"}, f"Building: {n} elements")
            else: self.report({"ERROR"}, "No robot or building metadata here. Use File > Import > X3D, then export USD as usual"); return {"CANCELLED"}
            return {"FINISHED"}

    def _menu(self, context): self.layout.operator(IMPORT_OT_x3d_sim.bl_idname)

    def register():
        for c in (X3D_USDHook, IMPORT_OT_x3d_sim): bpy.utils.register_class(c)
        bpy.types.TOPBAR_MT_file_import.append(_menu)

    def unregister():
        bpy.types.TOPBAR_MT_file_import.remove(_menu)
        for c in (IMPORT_OT_x3d_sim, X3D_USDHook): bpy.utils.unregister_class(c)


if __name__ == "__main__" and bpy: register()
