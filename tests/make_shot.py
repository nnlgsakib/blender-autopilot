"""Blender: a drone shot over boxes with a known camera. Truth for the tracking test. Args: folder, frames"""
import json, math, random, sys
import bpy
from mathutils import Vector
out, n = sys.argv[-2], int(sys.argv[-1])
s = bpy.context.scene
for o in list(s.objects): bpy.data.objects.remove(o)
r = random.Random(1)
def mat(name, scale, a, b):
    m = bpy.data.materials.new(name); t = m.node_tree; p = t.nodes["Principled BSDF"]; p.inputs["Roughness"].default_value = 1
    v = t.nodes.new('ShaderNodeTexVoronoi'); v.inputs['Scale'].default_value = scale; c = t.nodes.new('ShaderNodeTexCoord'); k = t.nodes.new('ShaderNodeValToRGB')
    k.color_ramp.elements[0].color = (*a, 1); k.color_ramp.elements[1].color = (*b, 1)
    t.links.new(c.outputs['Object'], v.inputs['Vector']); t.links.new(v.outputs['Color'], k.inputs[0]); t.links.new(k.outputs[0], p.inputs['Base Color']); return m
g, b = mat("g", .12, (.03, .05, .02), (.35, .3, .2)), mat("b", .3, (.1, .1, .12), (.8, .75, .7))
bpy.ops.mesh.primitive_plane_add(size=1200, location=(0, 300, 0)); bpy.context.object.data.materials.append(g)
for i in range(60):
    x, y, h = r.uniform(-160, 160), r.uniform(60, 420), r.uniform(5, 30)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, h / 2)); o = bpy.context.object; o.dimensions = (r.uniform(8, 20), r.uniform(8, 20), h); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); o.data.materials.append(b)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN')); s.collection.objects.link(sun); sun.data.energy = 4; sun.rotation_euler = (.7, .3, 0)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); s.collection.objects.link(cam); s.camera = cam; cam.data.lens = 24; cam.data.clip_end = 3000
truth = {}
s.render.engine = 'BLENDER_EEVEE'; s.eevee.taa_render_samples = 8; s.render.resolution_x, s.render.resolution_y = 1280, 720; s.render.fps = 30; s.frame_end = n
for f in range(1, n + 1):
    t = (f - 1) / 30; cam.location = (-20 + 14 * t, -10 + 8 * t, 60 + 1.5 * t)
    cam.rotation_euler = (math.radians(66), 0, math.radians(4 * math.sin(t * .6)))
    cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
    truth[f] = [list(cam.location), list(cam.rotation_euler)]
json.dump({"lens": 24, "cams": truth}, open(out + "/truth.json", "w"))
s.render.image_settings.file_format = 'JPEG'; s.render.image_settings.quality = 95; s.render.filepath = out + "/f_####"; bpy.ops.render.render(animation=True)
