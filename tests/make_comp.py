"""Blender: assets, placement, composite, collision check on the tracked test shot. Args: folder"""
import json, sys
import bpy
from mathutils import Vector
import build, comp, geo, check
out = sys.argv[-1]; s = bpy.context.scene; mid = s.frame_end // 2
build.library(); b = build.Mesh(7)
b.box(0, 0, 0, 30, 24, 90, "M_Facade", taper=.85); b.truss((0, 0, 90), (0, 0, 120), 4, 4, 5, .4, "M_DarkMetal"); b.lamp(0, 0, 120)
t = b.finish("SM_Tower", "ASSET_Tower", bevel=.05)
h = build.Mesh(8); rings = [build.octagon(y, w, zt, zb) for y, w, zt, zb in ((-9, .8, .2, -.8), (-6, 2, 1.8, -1.4), (5, 2.2, 2, -1.5), (9, 1.6, 1.4, -.2))]
build.hull(h, rings, ["M_Paint", "M_Paint", "M_PaintB"], 1.1, 120); build.nozzle(h, (0, 9, .6), (0, 1, 0), 1.4, 1); h.finish("SM_Ship", "ASSET_Ship", bevel=.012)
foot = geo.hit(640, 250, 0, mid); build.place("Tower_1", "SM_Tower", foot); build.place("Tower_2", "SM_Tower", foot + Vector((90, 60, 0)), scale=.7)
def fly(name, p, v):
    o = build.place(name, "SM_Ship", p, coll="SHIPS")
    for f in (1, s.frame_end): o.location = Vector(p) + Vector(v) * (f - 1) / 30; o.keyframe_insert('location', frame=f)
fly("Ship_ok", (-40, 90, 45), (12, 0, 0)); fly("Ship_bad", foot + Vector((-40, 0, 50)), (20, 0, 0))
for l in s.view_layers[0].layer_collection.children:
    if l.name.startswith("ASSET_"): l.exclude = True
comp.sun((.4, -.6, .7)); print("COMP", comp.build(haze=500, base_fade=(0, 4)))
hits = check.collisions("SHIPS", ["SHOT"], step=5); print("HITS", hits)
top = geo.project(foot + Vector((0, 0, 90)), mid); x, y, _ = geo.project(foot, mid); hh, _ = geo.height(x, y, top[1], mid)
print("RESULT", json.dumps({"hits": [h["a"] for h in hits], "height": hh, "polys": len(bpy.data.objects["SM_Ship"].data.polygons)}))
bpy.ops.wm.save_as_mainfile(filepath=out + "/comp.blend")
