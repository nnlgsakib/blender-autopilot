"""Camera tracking without the mouse: load, detect, track, solve, orient. Runs in the open Blender or headless.

    import track
    track.setup("C:/shot/plate.mov", lens=24)
    track.auto()                       # slow on long 4K clips: run it headless
    print(track.solve())               # {'error': 0.6, ...}
    track.orient(height=120)           # floor becomes z = 0, camera is 120 m above it on `frame`
"""
import json
import math
import random

import bpy
from mathutils import Matrix, Vector


def _clip():
    clip = bpy.context.scene.active_clip
    if not clip:
        raise RuntimeError("No clip in the scene. Call track.setup(path) first.")
    return clip


def _over(clip, frame=None):
    """Context for clip operators. They need a Clip Editor area, also in background mode."""
    win = bpy.context.window_manager.windows[0]
    area = next((a for a in win.screen.areas if a.type == 'CLIP_EDITOR'), None)
    if not area:
        area = max(win.screen.areas, key=lambda a: a.width * a.height)
        area.type = 'CLIP_EDITOR'
    space = area.spaces.active
    space.clip = clip
    space.mode = 'TRACKING'
    if frame is not None:
        bpy.context.scene.frame_set(frame)
        # Without this the operators work on the first frame, whatever the scene frame is.
        space.clip_user.frame_current = frame
    region = next(r for r in area.regions if r.type == 'WINDOW')
    return bpy.context.temp_override(window=win, area=area, region=region, space_data=space)


def setup(path, lens=None, sensor=36.0, pattern=31, search=101):
    """Load a clip and make the scene match it: size, frame rate, length. lens = real focal length in mm for `sensor`."""
    scene = bpy.context.scene
    clip = bpy.data.movieclips.load(path, check_existing=True)
    scene.active_clip = clip
    w, h = clip.size
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
    fps = clip.fps or 24
    scene.render.fps = math.ceil(fps - 1e-4)
    scene.render.fps_base = scene.render.fps / fps
    scene.frame_start, scene.frame_end = 1, clip.frame_duration
    clip.frame_start = 1
    cam = clip.tracking.camera
    cam.sensor_width = sensor
    if lens:
        cam.units = 'MILLIMETERS'
        cam.focal_length = lens
    k = w / 1920
    st = clip.tracking.settings
    st.default_pattern_size, st.default_search_size = max(11, int(pattern * k)), max(41, int(search * k))
    st.default_motion_model = 'Loc'
    st.default_correlation_min = .8
    st.use_default_normalization = True
    st.default_margin = int(16 * k)
    return {"size": [w, h], "fps": round(fps, 3), "frames": clip.frame_duration}


def live(track, frame):
    m = track.markers.find_frame(frame)
    return m if m and not m.mute else None


def _detect(clip, frame, want, gap):
    """Add features on `frame`, spread over a grid, away from tracks that are already there."""
    tracks = clip.tracking.tracks
    before = {t.name for t in tracks}
    k = clip.size[0] / 1920
    with _over(clip, frame):
        bpy.ops.clip.select_all(action='DESELECT')
        bpy.ops.clip.detect_features(placement='FRAME', margin=int(24 * k), threshold=.02, min_distance=max(8, int(gap * k)))
    aspect = clip.size[1] / clip.size[0]
    pos = lambda t: Vector((live(t, frame).co[0], live(t, frame).co[1] * aspect))
    old = [pos(t) for t in tracks if t.name in before and live(t, frame)]
    new = [t for t in tracks if t.name not in before and live(t, frame)]
    random.Random(frame).shuffle(new)
    cells, keep = {}, []
    for t in new:
        p = pos(t)
        if any((p - q).length < gap / 1920 for q in old):
            continue
        cells.setdefault((int(p.x * 8), int(p.y * 8)), []).append(t.name)
    while len(keep) < want and any(cells.values()):      # one per cell, then the next round
        for names in cells.values():
            if names and len(keep) < want:
                keep.append(names.pop())
    drop = {t.name for t in new} - set(keep)
    if drop:
        for t in tracks:
            t.select = t.name in drop
        with _over(clip, frame):
            bpy.ops.clip.delete_track()
    return keep


def _run(clip, names, frame, backwards):
    for t in clip.tracking.tracks:
        t.select = t.name in names and live(t, frame) is not None
        t.frames_limit = 0
    if any(t.select for t in clip.tracking.tracks):
        with _over(clip, frame):
            bpy.ops.clip.track_markers(backwards=backwards, sequence=True)


def auto(want=70, step=None, gap=60, min_length=None):
    """Detect and track over the whole clip. New features are added where too few are left."""
    clip = _clip()
    first, last = clip.frame_start, clip.frame_start + clip.frame_duration - 1
    step = step or max(12, min(90, clip.frame_duration // 6))
    for f in list(range(first, last + 1, step)) + [last]:
        alive = sum(1 for t in clip.tracking.tracks if live(t, f))
        print("track: frame %d of %d, %d points alive" % (f, last, alive), flush=True)
        if alive < want * .7:
            names = _detect(clip, f, want - alive, gap)
            _run(clip, names, f, False)
            _run(clip, names, f, True)
    least = min_length or max(8, step // 2)
    clean(lambda t: sum(1 for m in t.markers if not m.mute) < least)
    return report()


def clean(bad):
    clip = _clip()
    n = 0
    for t in clip.tracking.tracks:
        t.select = bool(bad(t))
        n += t.select
    if n:
        with _over(clip):
            bpy.ops.clip.delete_track()
    return n


def report(parts=8):
    """How many tracks are alive along the clip. Under 8 anywhere: the solve will break there."""
    clip = _clip()
    first, last = clip.frame_start, clip.frame_start + clip.frame_duration - 1
    frames = sorted({round(first + (last - first) * i / parts) for i in range(parts + 1)})
    r = clip.tracking.reconstruction
    return {"tracks": len(clip.tracking.tracks), "alive": {f: sum(1 for t in clip.tracking.tracks if live(t, f)) for f in frames},
            "solved": r.is_valid, "error_px": round(r.average_error, 3) if r.is_valid else None,
            "focal_mm": round(clip.tracking.camera.focal_length, 2)}


def solve(refine_focal=True, refine_distortion=False, limits=(3, 1.5), keep=20, keyframes=None, good=1.0):
    """Solve in safe steps. One blind solve can explode (error 100 px, wrong lens) on tracks that are fine.

    1. lens held at the value from setup(), several keyframe pairs, the best one wins
    2. worst tracks removed, solved again
    3. lens refined, kept only if the error falls and the lens stays within 25 %
    Without a known lens step 3 is needed for a usable result: then look at the focal length it finds.
    """
    clip = _clip()
    st, obj, cam = clip.tracking.settings, clip.tracking.objects[0], clip.tracking.camera
    lens, dist = cam.focal_length, (cam.k1, cam.k2, cam.k3)
    first, last = clip.frame_start, clip.frame_start + clip.frame_duration - 1
    k = clip.size[0] / 1920

    def go(pair, focal=False, radial=False, start=None):
        cam.focal_length = start or lens
        cam.k1, cam.k2, cam.k3 = dist
        st.use_keyframe_selection = pair is None
        if pair:
            obj.keyframe_a, obj.keyframe_b = pair
        st.refine_intrinsics_focal_length, st.refine_intrinsics_radial_distortion = focal, radial
        try:
            with _over(clip):
                bpy.ops.clip.solve_camera()
        except RuntimeError:                      # "not enough tracks" and the like
            return 1e9
        r = clip.tracking.reconstruction
        return r.average_error + 1000 * (clip.frame_duration - len(r.cameras)) / clip.frame_duration if r.is_valid else 1e9

    def shared(a, b):
        return sum(1 for t in clip.tracking.tracks if live(t, a) and live(t, b))
    pairs = [keyframes] if keyframes else []
    if not keyframes:
        n = last - first
        spans = [(first + int(n * a), first + int(n * b)) for a, b in ((.1, .5), (0, .25), (.3, .6), (.4, .8), (.6, .9), (0, .5), (.5, 1), (0, .12), (.2, .3), (.7, .8))]
        pairs = [p for p in spans if p[1] > p[0] and shared(*p) >= 16] + [None]      # None: Blender chooses, 5 times slower on long clips
    best, pair = 1e9, None
    for p in pairs:
        e = go(p)
        if e < best:
            best, pair = e, p
        print("solve: keyframes %s, error %.2f" % (p or "auto", e), flush=True)
        if best < good * k * 4:                   # before cleaning; an exploded solve is far above
            break
    if best > 1e8 and refine_focal:               # the lens given may be far off
        for f in (lens * .7, lens * 1.4):
            for p in pairs:
                e = go(p, True, start=f)
                if e < best:
                    best, pair = e, p
    if best > 1e8:
        raise RuntimeError("Solve failed. Look at report(): too few tracks somewhere, or no sideways camera movement (use a tripod solve).")
    go(pair)
    for limit in limits:
        r = clip.tracking.reconstruction
        cut = max(limit * k, 2.5 * r.average_error)            # while the solve is poor, remove only the worst
        bad = {t.name for t in clip.tracking.tracks if not t.has_bundle or t.average_error > cut}
        if bad and len(clip.tracking.tracks) - len(bad) >= keep:
            clean(lambda t: t.name in bad)
            go(pair)
    held = clip.tracking.reconstruction.average_error
    if refine_focal or refine_distortion:
        e = go(pair, refine_focal, refine_distortion)
        if e > held or not .75 < cam.focal_length / lens < 1.34:
            go(pair)
    r = clip.tracking.reconstruction
    out = report()
    out.update(cameras=len(r.cameras), complete=len(r.cameras) == clip.frame_duration, held_lens_error=round(held, 3), keyframes=pair or "auto")
    out["verdict"] = "good" if out["complete"] and r.average_error < good * k * 1.5 else "NOT usable for a picture: see references/tracking.md"
    return out


def _floor(points, eye, rounds=600, seed=3):
    """Floor plane by RANSAC. The camera is on its upper side."""
    rng = random.Random(seed)
    size = sorted((p - eye).length for p in points)[len(points) // 2]
    best, normal, dist = [], None, 0
    for _ in range(rounds):
        a, b, c = rng.sample(points, 3)
        n = (b - a).cross(c - a)
        if n.length < 1e-9:
            continue
        n.normalize()
        if n.dot(eye - a) < 0:
            n = -n
        hits = [p for p in points if abs(n.dot(p - a)) < size * .012]
        # few points far below the plane: roofs also make planes, the floor is the lowest one
        below = sum(1 for p in points if n.dot(p - a) < -size * .03)
        if len(hits) - 2 * below > len(best) or not best:
            best, normal, dist = hits, n, n.dot(a)
    import numpy as np
    q = np.array([p[:] for p in best])
    m = q.mean(0)
    n = Vector(np.linalg.svd(q - m)[2][2])
    if n.dot(normal) < 0:
        n = -n
    return n, n.dot(Vector(m)), len(best)


def orient(height=None, frame=None, floor=None, distance=None, name="Camera_Tracked"):
    """Turn the solve into a usable world: floor at z = 0, camera looks along +Y on `frame`, real metres.

    height    camera height above the floor on `frame`, in metres
    distance  or: ("Track.001", "Track.007", metres) for a known length in the picture
    floor     names of tracks that lie on the floor; without it the floor is found by itself. CHECK it with check.overlay()
    """
    scene, clip = bpy.context.scene, _clip()
    tr = clip.tracking
    if not tr.reconstruction.is_valid:
        raise RuntimeError("Solve first.")
    frame = frame or (scene.frame_start + scene.frame_end) // 2
    cams = {c.frame: c.matrix.copy() for c in tr.reconstruction.cameras}
    if frame not in cams:
        raise RuntimeError("Frame %d has no solved camera." % frame)
    cam_m = cams[frame]
    eye = cam_m.translation
    has = {t.name: t.bundle.copy() for t in tr.tracks if t.has_bundle}
    if floor:
        missing = [n for n in floor if n not in has]
        if missing or len(floor) < 3:
            raise RuntimeError("Need 3 or more solved floor tracks. Not solved: %s" % missing)
    points = [has[n] for n in floor] if floor else list(has.values())
    n, d, used = _floor(points, eye)
    up = eye.dot(n) - d
    if distance:
        k = distance[2] / (has[distance[0]] - has[distance[1]]).length
    elif height:
        k = height / up
    else:
        raise RuntimeError("Give height= or distance=, a solve has no real size of its own.")
    fwd = -(cam_m.to_3x3().col[2])
    fwd = fwd - n * fwd.dot(n)
    if fwd.length < 1e-3:                     # straight down: use the top of the picture
        fwd = cam_m.to_3x3().col[1] - n * cam_m.to_3x3().col[1].dot(n)
    fwd.normalize()
    rot = Matrix((fwd.cross(n), fwd, n)).to_4x4()
    base = Matrix.Scale(k, 4) @ rot @ Matrix.Translation(-(eye - n * up))
    cam = bpy.data.objects.get(name)
    if not cam:
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        scene.collection.objects.link(cam)
    cam.constraints.clear()
    cam.matrix_world = base
    data = cam.data
    data.sensor_fit, data.sensor_width, data.lens = 'HORIZONTAL', tr.camera.sensor_width, tr.camera.focal_length
    data.shift_x = data.shift_y = 0
    data.clip_start, data.clip_end = max(.01, up * k / 200), max(1000, up * k * 300)
    con = cam.constraints.new('CAMERA_SOLVER')
    con.use_active_clip = True
    if not data.background_images:
        bg = data.background_images.new()
        bg.source, bg.clip, bg.alpha = 'MOVIE_CLIP', clip, 1
    data.show_background_images = True
    scene.camera = cam
    scene["solve_base"] = [x for row in base for x in row]
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    return {"camera": name, "height_m": round(up * k, 2), "floor_points": used, "of": len(points), "lens": round(data.lens, 2)}


def world_points():
    """Solved track positions in scene space, {track name: Vector}. Call after orient()."""
    v = bpy.context.scene.get("solve_base")
    if not v:
        raise RuntimeError("Call orient() first.")
    base = Matrix([v[i:i + 4] for i in range(0, 16, 4)])
    return {t.name: base @ t.bundle for t in _clip().tracking.tracks if t.has_bundle}


if __name__ == "__main__":
    print(json.dumps(report()))
