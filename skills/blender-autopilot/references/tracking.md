# Tracking

## Footage first

`BL plate VIDEO`, read `notes`, open the sheet. Then ask the user for what the file does not tell: **camera and lens** (drone models have a fixed one), was it **slowed down, stabilised or cropped**, and one **real size**: flight height, height of a building, distance.

- Focal length for `setup(lens=)`: the 35 mm equivalent, with `sensor=36`. DJI wide cameras are 24 mm. Cropped or stabilised footage: longer, let the solve refine it.
- Tracks must come from the original clip, not from a version in another frame rate.
- Stabilised footage (gyro, warp) breaks the geometry. Ask for the unstabilised file.

## Automatic, headless

```python
import track, check
print(track.setup(r"C:/shot/plate.mov", lens=24))
print(track.auto())                      # detects, follows forwards and backwards, adds new points where few are left
print(track.solve())                     # verdict: good
print(track.orient(height=120))          # metres above the ground on the middle frame
print(check.track_error())
bpy.ops.wm.save_as_mainfile(filepath=r"C:/shot/shot.blend")
```
`BL run - my_track.py`, in the background: 1332 frames at 1920 took 4 minutes to track and 1 to solve. Long 4K clips: track a 1920 copy first; the solve is the same, then swap the clip for the full one (`clip.filepath`) after changing nothing else.

If the user wants to do it: `import safe_track; safe_track.install()`. The normal Ctrl+T over a long 4K clip can freeze Blender for minutes, people close it and lose the work. Safe Track goes in steps of 5 frames, saves in between, Esc stops.

## Read the result

| See | Means | Do |
|---|---|---|
| Error under 1 px (at 1920), complete | Good | `orient` |
| Error over 3 px, or lens far from the real one | Exploded solve | `solve(keyframes=(a, b))` with two frames that share many points and show clear sideways movement |
| Not complete | Too few points somewhere | `report()` shows where; `auto(want=120, step=20)` |
| Good error, but things slide | Points on moving things (cars, water, clouds, leaves), or wrong distortion | Delete those tracks. `refine_distortion=True` for wide action cameras |
| Camera only turns, does not travel | No depth in the clip | `clip.tracking.settings.use_tripod_solver = True`; place things by direction, only far objects will hold |
| Small jump at one frame | Repeated frame in the clip, or many tracks end there | Check `repeated_frames_at`; add tracks across the spot |

A low error alone proves nothing: it is measured on the same points. Always do `check.overlay()`, render first, middle and last, and look whether the pins stick to their corners and the grid lies on the ground. Then `check.remove_overlay()`.

## Ground and scale

`orient()` finds the lowest flat plane that most points share. That is the ground in open views, but can be a roof level in a dense city or a table indoors. Safer: `orient(floor=["Track.003", "Track.017", ...])` with 3 or more tracks you have seen lying on the ground, far apart from each other.

Check the scale with a second thing you know: `geo.height(x, y_foot, y_top)`. A normal floor is 3 m, a car 4.5 m, a street light 8 m. If it is 20 % off, everything you add will feel like a toy or a giant.

## Where things stand

- `geo.hit(x, y, frame=f)` gives the ground position under a pixel. Near the horizon one pixel is tens of metres: read far positions from a frame where the camera is closest.
- Project every base on first, middle and last frame and draw it on the footage. Raise the contrast of the footage for this (haze hides rivers and roads).
- Real things in front of CG need a holdout: simple boxes at the real buildings' places with `obj.is_holdout = True`, or accept it where haze hides it, and tell the user.
