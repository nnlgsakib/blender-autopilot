"""Blender: track the synthetic shot and compare with the truth. Args: folder"""
import json, math, sys
import bpy
import track, geo, check
out = sys.argv[-1]; T = json.load(open(out + "/truth.json"))
print("SETUP", track.setup(out + "/shot.mp4", lens=24))
print("AUTO", track.auto()); r = track.solve(); print("SOLVE", r)
mid = bpy.context.scene.frame_end // 2; h = T["cams"][str(mid)][0][2]
print("ORIENT", track.orient(height=h, frame=mid))
from mathutils import Vector, Euler
cam = bpy.context.scene.camera; s = bpy.context.scene; path = {}
for f in (1, mid, s.frame_end): s.frame_set(f); bpy.context.view_layer.update(); path[f] = cam.matrix_world.copy()
true = lambda f: Vector(T["cams"][str(f)][0])
d, dt = (path[s.frame_end].translation - path[1].translation).length, (true(s.frame_end) - true(1)).length
down = lambda m: math.degrees(math.asin(-(m.to_3x3().normalized() @ Vector((0, 0, -1))).z)); tilt = max(abs(down(path[f]) - 24) for f in path)
climb = path[s.frame_end].translation.z - path[1].translation.z
print("ERR", check.track_error())
x, y, _ = geo.project((5, 200, 0), mid); back = geo.hit(x, y, 0, mid)
res = {"error_px": r["error_px"], "complete": r["complete"], "focal": r["focal_mm"], "path_ratio": d / dt, "tilt_deg": tilt, "climb": climb, "climb_true": true(s.frame_end).z - true(1).z, "roundtrip": (back - Vector((5, 200, 0))).length, "median": max(v["median"] for v in check.track_error().values())}
print("RESULT", json.dumps(res)); bpy.ops.wm.save_as_mainfile(filepath=out + "/tracked.blend")
