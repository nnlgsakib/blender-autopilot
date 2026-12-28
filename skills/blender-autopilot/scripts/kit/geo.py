"""Pixel to world and back, through the scene camera. Pixels count from the top left of the full-size picture.

Placing by eye fails on tracked shots: a tower that looks right in one frame can stand in a river. Always place by hit(),
then test with project() on the first, middle and last frame. Lens distortion is ignored (fine after an undistorted solve).
"""
import bpy
from mathutils import Vector


def _cam(frame):
    s = bpy.context.scene
    if frame is not None and s.frame_current != frame:
        s.frame_set(frame)
    bpy.context.view_layer.update()
    c = s.camera
    return c.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.normalized(), c.data, s.render.resolution_x, s.render.resolution_y


def _focal(data, w, h):
    portrait = data.sensor_fit == 'VERTICAL' or (data.sensor_fit == 'AUTO' and h > w)
    if portrait:
        return data.lens / (data.sensor_height if data.sensor_fit == 'VERTICAL' else data.sensor_width) * h
    return data.lens / data.sensor_width * w


def ray(x, y, frame=None):
    m, d, w, h = _cam(frame)
    f = _focal(d, w, h)
    big = max(w, h)
    v = Vector(((x - w / 2 + d.shift_x * big) / f, (h / 2 - y + d.shift_y * big) / f, -1))
    return m.translation.copy(), (m.to_3x3() @ v).normalized()


def hit(x, y, z=0.0, frame=None):
    """Where the pixel meets the horizontal plane at height z. None when it looks at the sky."""
    o, d = ray(x, y, frame)
    if abs(d.z) < 1e-9 or (z - o.z) / d.z <= 0:
        return None
    return o + d * ((z - o.z) / d.z)


def project(point, frame=None):
    """(x, y, depth). depth <= 0 means behind the camera."""
    m, d, w, h = _cam(frame)
    p = m.inverted() @ Vector(point)
    if p.z >= 0:
        return None, None, -p.z
    f, big = _focal(d, w, h), max(w, h)
    return w / 2 + f * p.x / -p.z - d.shift_x * big, h / 2 - f * p.y / -p.z + d.shift_y * big, -p.z


def height(x, y_foot, y_top, frame=None, z=0.0):
    """Real height of an upright thing in the picture, from its foot and top pixel."""
    foot = hit(x, y_foot, z, frame)
    if foot is None:
        raise RuntimeError("The foot is above the horizon.")
    o, d = ray(x, y_top, frame)
    flat = (foot - o).to_2d().length
    return o.z + d.z * flat / d.to_2d().length - z, foot


def pixels_per_metre(point, frame=None):
    """Use it to decide how much detail a model needs: under 2 px a detail is wasted."""
    m, d, w, h = _cam(frame)
    depth = -(m.inverted() @ Vector(point)).z
    return _focal(d, w, h) / depth if depth > 0 else 0
