"""Proof instead of opinion: does the track stick, does anything collide, does anything leave the ground."""
import statistics

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import geo


def track_error(frames=None):
    """Distance in pixels between solved points seen through the scene camera and the tracked markers. Median under 2 at 4K is good."""
    import track
    s = bpy.context.scene
    clip = s.active_clip
    a, b = s.frame_start, s.frame_end
    pts = track.world_points()
    w, h = s.render.resolution_x, s.render.resolution_y
    out = {}
    for f in frames or [a, (3 * a + b) // 4, (a + b) // 2, (a + 3 * b) // 4, b]:
        e = []
        for t in clip.tracking.tracks:
            m = track.live(t, f)
            if m and t.name in pts:
                x, y, depth = geo.project(pts[t.name], f)
                if depth > 0:
                    e.append(((x - m.co[0] * w) ** 2 + (y - (1 - m.co[1]) * h) ** 2) ** .5)
        out[f] = {"points": len(e), "median": round(statistics.median(e), 2), "max": round(max(e), 2)} if e else {"points": 0}
    return out


def overlay(size=None, grid=None):
    """Adds collection CHECK_Overlay: pins on solved points and a floor grid. Render some frames, look, then remove_overlay()."""
    import track
    remove_overlay()
    s = bpy.context.scene
    pts = list(track.world_points().values())
    far = statistics.median((p - s.camera.matrix_world.translation).length for p in pts)
    size = size or far * .02
    grid = grid or 10 ** round(__import__("math").log10(far / 4))
    c = bpy.data.collections.new("CHECK_Overlay")
    s.collection.children.link(c)

    def mat(name, col):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.node_tree.nodes.clear()
        e, o = m.node_tree.nodes.new('ShaderNodeEmission'), m.node_tree.nodes.new('ShaderNodeOutputMaterial')
        e.inputs[0].default_value = (*col, 1)
        m.node_tree.links.new(e.outputs[0], o.inputs[0])
        return m

    def mesh(name, v, f, m):
        me = bpy.data.meshes.new(name)
        me.from_pydata(v, [], f)
        me.materials.append(m)
        c.objects.link(bpy.data.objects.new(name, me))
    v, f = [], []
    for p in pts:
        i, r = len(v), size * .18
        v += [p[:], (p.x - r, p.y - r, p.z + size), (p.x + r, p.y - r, p.z + size), (p.x + r, p.y + r, p.z + size), (p.x - r, p.y + r, p.z + size)]
        f += [(i, i + 1, i + 2), (i, i + 2, i + 3), (i, i + 3, i + 4), (i, i + 4, i + 1), (i + 1, i + 4, i + 3, i + 2)]
    mesh("CHECK_Pins", v, f, mat("CHECK_Pin", (1, .02, .6)))
    v, f, r, n = [], [], grid * .012, 12
    for i in range(-n, n + 1):
        for q in ([(i * grid - r, -grid), (i * grid + r, -grid), (i * grid + r, 2 * n * grid), (i * grid - r, 2 * n * grid)],
                  [(-n * grid, (i + n) * grid - r), (n * grid, (i + n) * grid - r), (n * grid, (i + n) * grid + r), (-n * grid, (i + n) * grid + r)]):
            k = len(v)
            v += [(x, y, 0) for x, y in q]
            f.append((k, k + 1, k + 2, k + 3))
    mesh("CHECK_Grid", v, f, mat("CHECK_Grid", (0, 1, .3)))
    return {"pins": len(pts), "grid_m": grid}


def remove_overlay():
    c = bpy.data.collections.get("CHECK_Overlay")
    if c:
        for o in list(c.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(c)


FACES = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def collisions(movers, statics, step=10, start=None, end=None):
    """Boxes of moving objects against real meshes of still ones, and against each other. Objects with the same parent are one thing.

    Takes objects or collection names. A step longer than the object's own length per step can miss a hit: lower it for fast things.
    """
    def objs(x):
        if isinstance(x, str):
            return [o for o in bpy.data.collections[x].all_objects if o.type == 'MESH']
        return [o for y in x for o in (objs(y) if isinstance(y, str) else [y])]
    s = bpy.context.scene
    keep = s.frame_current
    movers = objs(movers)
    dg = bpy.context.evaluated_depsgraph_get()
    still = []
    for o in objs(statics):
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        if me.polygons:
            w = [e.matrix_world @ v.co for v in me.vertices]
            still.append((o.name, BVHTree.FromPolygons(w, [p.vertices[:] for p in me.polygons]), *_span(w)))
        e.to_mesh_clear()
    found = {}
    group = lambda o: group(o.parent) if o.parent else o
    for f in range(start or s.frame_start, (end or s.frame_end) + 1, step):
        s.frame_set(f)
        boxes = []
        for o in movers:
            w = [o.matrix_world @ Vector(c) for c in o.bound_box]
            t, (lo, hi) = BVHTree.FromPolygons(w, FACES), _span(w)
            for name, tree, a, b in still:
                if all(lo[i] <= b[i] and hi[i] >= a[i] for i in range(3)) and t.overlap(tree):
                    found.setdefault((o.name, name), f)
            for p, q, a, b in boxes:
                if group(p) != group(o) and all(lo[i] <= b[i] and hi[i] >= a[i] for i in range(3)) and t.overlap(q):
                    found.setdefault((p.name, o.name), f)
            boxes.append((o, t, lo, hi))
    s.frame_set(keep)
    return [{"a": a, "b": b, "first_frame": f} for (a, b), f in found.items()]


def _span(w):
    return [min(p[i] for p in w) for i in range(3)], [max(p[i] for p in w) for i in range(3)]
