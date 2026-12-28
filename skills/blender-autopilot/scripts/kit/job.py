"""Runs inside headless Blender for bl.py. Args after --: render|still JSON"""
import json
import os
import sys
import time

import bpy

kind, a = sys.argv[-2], json.loads(sys.argv[-1])
s = bpy.context.scene
if a.get("percent"):
    s.render.resolution_percentage = a["percent"]
    g = s.compositing_node_group
    if g and g.name == "AutopilotComp":            # blur sizes are pixels
        k = a["percent"] / 100
        for n in g.nodes:
            if n.bl_idname == 'CompositorNodeBlur':
                n.inputs['Size'].default_value = [v * k for v in n.inputs['Size'].default_value]
s.render.compositor_device = 'CPU'                  # see comp.py: the GPU one breaks frames at random
if a.get("samples") and s.render.engine == 'BLENDER_EEVEE':
    s.eevee.taa_render_samples = a["samples"]
if s.render.engine == 'CYCLES':
    p = bpy.context.preferences.addons['cycles'].preferences      # factory settings render on the CPU
    for d in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            p.compute_device_type = d
        except TypeError:
            continue
        p.get_devices()
        if any(x.type == d for x in p.devices):
            for x in p.devices:
                x.use = x.type == d
            s.cycles.device = 'GPU'
            break
s.render.image_settings.media_type = 'IMAGE'
s.render.image_settings.file_format = a.get("format", 'PNG')
if a.get("format", 'PNG') == 'PNG':
    s.render.image_settings.compression = 20
    s.render.image_settings.color_depth = str(a.get("depth", 8))
elif a["format"] == 'OPEN_EXR':
    s.render.image_settings.color_depth = '16'
s.render.use_file_extension = False
ext = {'PNG': 'png', 'OPEN_EXR': 'exr'}[a.get("format", 'PNG')]
for f in a["frames"]:
    out = os.path.join(a["out"], "%04d.%s" % (f, ext))
    if kind == "render" and os.path.exists(out):
        continue
    t = time.time()
    tmp = os.path.join(a["out"], "part_%04d.%s" % (f, ext))
    s.frame_set(f)
    s.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    os.replace(tmp, out)                           # a frame with its final name is always complete
    print("FRAME", f, round(time.time() - t, 2), flush=True)
