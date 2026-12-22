# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Turn the downloaded layers into Blender objects (in Blender, after the child process ends).

1 unit = 1 m, +Y north, the site point at 0,0,0 and z = 0 at its terrain height.
"""
import datetime
import os

import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from .download.site_data import geo

TERRAIN_STEP = 5.0
SINK = 0.5
CREDITS_NAME = "Entorno - creditos.txt"
TERRACOTTA = (0.658, 0.098, 0.023, 1.0)  # #d4572a in linear


# ---------------------------------------------------------------- geometry

def _ring_xy(plane, ring):
    pts = []
    for lat, lon in ring:
        p = plane.xy(lat, lon)
        if not pts or abs(p[0] - pts[-1][0]) > 1e-4 or abs(p[1] - pts[-1][1]) > 1e-4:
            pts.append(p)
    if len(pts) > 1 and abs(pts[0][0] - pts[-1][0]) < 1e-4 and abs(pts[0][1] - pts[-1][1]) < 1e-4:
        pts.pop()
    return pts


def _height(grid, plane, z0):
    if grid is None:
        return lambda x, y: 0.0

    def h(x, y):
        lat, lon = plane.latlon(x, y)
        return grid.at(lat, lon) - z0
    return h


def _ground_min(height, half, step):
    """Lowest terrain-mesh node under a footprint box, so walls never float on slopes."""
    n = int(round(2 * half / step)) + 1
    d = 2 * half / (n - 1)
    memo = {}

    def node(r, c):
        z = memo.get((r, c))
        if z is None:
            z = memo[(r, c)] = height(-half + c * d, -half + r * d)
        return z

    def low(x1, y1, x2, y2):
        c1 = max(0, int((x1 + half) // d))
        c2 = min(n - 1, int((x2 + half) // d) + 1)
        r1 = max(0, int((y1 + half) // d))
        r2 = min(n - 1, int((y2 + half) // d) + 1)
        return min(node(r, c) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1))
    return low


def prism_data(parts, plane, height, floor_h, half, step=TERRAIN_STEP):
    """Flat lists for one mesh: verts, faces, face floors, face material (0 wall, 1 roof)."""
    verts, faces, floors, mats = [], [], [], []
    ground = _ground_min(height, half, step)
    for part in parts:
        for ext, ints in part["polys"]:
            rings = []
            for k, ring in enumerate([ext] + ints):
                pts = _ring_xy(plane, ring)
                if len(pts) < 3:
                    if k == 0:
                        break
                    continue
                area = geo.polygon_area(pts)
                if (k == 0 and area < 0) or (k > 0 and area > 0):
                    pts.reverse()
                rings.append(pts)
            if not rings:
                continue
            ext_xy = rings[0]
            cx = sum(p[0] for p in ext_xy) / len(ext_xy)
            cy = sum(p[1] for p in ext_xy) / len(ext_xy)
            if abs(cx) > half or abs(cy) > half:
                continue
            zs = [height(x, y) for x, y in ext_xy]
            xs = [p[0] for p in ext_xy]
            ys = [p[1] for p in ext_xy]
            bottom = min(min(zs), ground(min(xs), min(ys), max(xs), max(ys))) - SINK
            top = sum(zs) / len(zs) + part["floors"] * floor_h
            tops = []
            for pts in rings:
                n = len(pts)
                base = len(verts)
                verts.extend((x, y, bottom) for x, y in pts)
                verts.extend((x, y, top) for x, y in pts)
                for i in range(n):
                    j = (i + 1) % n
                    faces.append((base + i, base + j, base + n + j, base + n + i))
                    floors.append(part["floors"])
                    mats.append(0)
                tops.extend(range(base + n, base + 2 * n))
            try:
                tris = tessellate_polygon([[Vector((x, y, 0)) for x, y in pts] for pts in rings])
            except Exception:
                tris = []
            for a, b, c in tris:
                ia, ib, ic = tops[a], tops[b], tops[c]
                pa, pb, pc = verts[ia], verts[ib], verts[ic]
                cross = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0])
                faces.append((ia, ib, ic) if cross >= 0 else (ia, ic, ib))
                floors.append(part["floors"])
                mats.append(1)
    return verts, faces, floors, mats


def terrain_data(height, half, step=TERRAIN_STEP):
    n = int(round(2 * half / step)) + 1
    d = 2 * half / (n - 1)
    verts, uvs = [], []
    for r in range(n):
        y = -half + r * d
        for c in range(n):
            x = -half + c * d
            verts.append((x, y, height(x, y)))
    faces = [(r * n + c, r * n + c + 1, (r + 1) * n + c + 1, (r + 1) * n + c)
             for r in range(n - 1) for c in range(n - 1)]
    return verts, faces, n


# ---------------------------------------------------------------- blender data

def _mesh(name, verts, faces, coll, mat_idx=None, floors=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    # Per-face data goes in before validate(), which may drop a degenerate face.
    if mat_idx is not None:
        me.polygons.foreach_set("material_index", mat_idx)
    if floors is not None:
        me.attributes.new("plantas", "INT", "FACE").data.foreach_set("value", floors)
    me.validate(clean_customdata=False)
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def _planar_uv(me, half, name="UVMap"):
    uv = me.uv_layers.new(name=name)
    co = [0.0] * (len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    vi = [0] * len(me.loops)
    me.loops.foreach_get("vertex_index", vi)
    s = 2 * half
    flat = []
    for v in vi:
        flat.append((co[3 * v] + half) / s)
        flat.append((co[3 * v + 1] + half) / s)
    uv.data.foreach_set("uv", flat)


def _material(name, color, rough=0.8, image=None, emission=None):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    if emission:
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = emission
        em.inputs["Strength"].default_value = 6.0
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        mat.diffuse_color = emission
        return mat
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rough
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    if image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.location = (-400, 0)
        tex.extension = "EXTEND"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    mat.diffuse_color = color
    return mat


def _curve(name, rings, plane, height, coll, depth, mat):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = depth
    cu.bevel_resolution = 2
    for ring in rings:
        pts = _ring_xy(plane, ring)
        if len(pts) < 2:
            continue
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        flat = []
        for x, y in pts:
            flat.extend((x, y, height(x, y) + 0.05, 1.0))
        sp.points.foreach_set("co", flat)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    ob.data.materials.append(mat)
    coll.objects.link(ob)
    return ob


def _buildings_object(name, parts, plane, height, floor_h, half, coll, mats, roof_uv):
    verts, faces, floors, mat_idx = prism_data(parts, plane, height, floor_h, half)
    if not faces:
        return None
    ob = _mesh(name, verts, faces, coll, mat_idx, floors)
    me = ob.data
    for m in mats:
        me.materials.append(m)
    if roof_uv:
        _planar_uv(me, half)
    for p in me.polygons:
        p.use_smooth = False
    return ob


def credits_text(layers, when=None):
    when = when or datetime.date.today()
    lines = ["Entorno, importado el {}.".format(when.strftime("%d/%m/%Y"))]
    if "buildings" in layers or "plot" in layers or "parcels" in layers:
        lines.append("Edificios y parcelas: Dirección General del Catastro (sedecatastro.gob.es).")
    if "terrain" in layers:
        lines.append("Terreno: Obra derivada de MDT05 CC-BY 4.0 scne.es")
    if "photo" in layers:
        lines.append("Foto aérea: Obra derivada de PNOA máxima actualidad CC-BY 4.0 scne.es")
    if "address" in layers:
        lines.append("Búsqueda de direcciones: CartoCiudad CC-BY 4.0 scne.es")
    return "\n".join(lines) + "\n"


def remove_collection(coll):
    for ob in list(coll.all_objects):
        data = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Curve):
                bpy.data.curves.remove(data)
    bpy.data.collections.remove(coll)


def collection_name(site):
    short = (site.get("address") or site.get("ref") or "").split(",")[0].strip()
    return "Entorno · " + (short[:40] or "{:.4f}, {:.4f}".format(site["lat"], site["lon"]))


def build(data, opts, photo_dir=None):
    """Create the collection from fetch() data. Returns a summary dict."""
    site, half = data["site"], data["half"]
    plane = geo.Plane(site["lat"], site["lon"])
    grid = data.get("grid")
    z0 = grid.at(site["lat"], site["lon"]) if grid is not None else 0.0
    height = _height(grid, plane, z0)
    floor_h = opts.get("floor_height", 3.0)
    scene = bpy.context.scene

    name = collection_name(site)
    old = bpy.data.collections.get(name)
    if old is not None:
        remove_collection(old)
    coll = bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    summary = {"collection": name, "z0": z0, "buildings": 0, "layers": list(data["done"])}

    image = roof_img = None

    fachadas = _material("Entorno Fachadas", (0.86, 0.82, 0.76, 1.0), 0.8)
    cubiertas = _material("Entorno Cubiertas", (0.88, 0.86, 0.82, 1.0), 0.85, image=roof_img)
    terreno_mat = _material("Entorno Terreno", (0.72, 0.72, 0.70, 1.0), 0.95, image=image)

    if grid is not None:
        verts, faces, n = terrain_data(height, half)
        t = _mesh("Terreno", verts, faces, coll)
        t.data.materials.append(terreno_mat)
        _planar_uv(t.data, half)
        summary["terrain_n"] = n

    parts = data.get("parts") or []
    plot_ref = site.get("ref", "")
    own = [p for p in parts if plot_ref and p["ref"] == plot_ref]
    rest = [p for p in parts if not (plot_ref and p["ref"] == plot_ref)]
    mats = (fachadas, cubiertas)
    one_each = False
    if one_each:
        sub = bpy.data.collections.new("Edificios")
        coll.children.link(sub)
        groups = {}
        for p in rest:
            groups.setdefault(p["ref"] or p["id"], []).append(p)
        for ref, ps in groups.items():
            if _buildings_object(ref, ps, plane, height, floor_h, half, sub, mats, roof_img is not None):
                summary["buildings"] += 1
    elif rest:
        if _buildings_object("Edificios", rest, plane, height, floor_h, half, coll, mats, roof_img is not None):
            summary["buildings"] = len({p["ref"] or p["id"] for p in rest})
    if own:
        _buildings_object("Edificios de la parcela", own, plane, height, floor_h, half, coll, mats,
                          roof_img is not None)
        summary["buildings"] += 1
    summary["parts"] = len(parts)
    summary["skipped"] = data.get("skipped", 0)

    plot = data.get("plot")
    if plot:
        mat = _material("Entorno Mi parcela", None, emission=TERRACOTTA)
        _curve("Mi parcela", [e for e, _ in plot["polys"]], plane, height, coll, 0.4, mat)
        summary["plot_area"] = plot.get("area")
    scene["entorno_cota"] = z0
    scene["entorno_lat"] = site["lat"]
    scene["entorno_lon"] = site["lon"]

    layers = list(data["done"])
    if site.get("source") == "address":
        layers.append("address")
    text = credits_text(layers)
    tb = bpy.data.texts.get(CREDITS_NAME) or bpy.data.texts.new(CREDITS_NAME)
    tb.clear()
    tb.write(text)
    scene["entorno_creditos"] = text
    summary["credits"] = text
    return summary
