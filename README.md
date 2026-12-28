# Blender Autopilot

A Claude Code plugin that lets Claude run Blender VFX and CG projects from footage or idea to finished film: track the camera, find the ground and the real scale, model and texture assets, place them into the footage, match light and haze, check the result with numbers, render in 4K and make the title.

It comes from one real project: a 22 second 4K drone shot turned into a science fiction city, with everything that went wrong on the way and how it was fixed.

> Community project. Not made or endorsed by the Blender Foundation or Anthropic. Blender is a registered trademark of the Blender Foundation.

## What is inside

| Part | What it does |
|---|---|
| **Skill** | How to work: plan with gates, tracking, models that do not look fake, light, haze, edges, composition, delivery, and what changed in Blender 5 |
| **`bl.py`** | Command line: footage analysis, headless scripts, test sheets, **resumable parallel render**, frame verification (missing, broken, repeated, jumping), video export |
| **`kit/track.py`** | Camera tracking without the mouse: detect, track, solve in safe steps, ground and real scale |
| **`kit/geo.py`** | Pixel to ground position and back, height of things in the footage |
| **`kit/build.py`** | Procedural textures, materials with wear and dirt, fast hard-surface mesh builder with UVs |
| **`kit/comp.py`** | CG over footage: distance haze in the footage's own colour, clean edges, light match, bloom |
| **`kit/check.py`** | Tracking error, overlay pins and grid, collisions over the whole animation |
| **`kit/safe_track.py`** | A button for tracking by hand without freezing Blender |
| **`title.py`** | Animated film title with transparent background (ProRes 4444) |
| **Agent `shot-critic`** | Looks at frames independently and lists what gives them away as fake |

## You need

- Claude Code
- Blender **5** (made on 5.3)
- `ffmpeg` on PATH, Python 3.10 or newer, [`uv`](https://docs.astral.sh/uv/) for the title tool
- Optional: a Blender MCP connection, so Claude can also work in your open Blender. Everything heavy runs headless without it

## Install

```
/plugin marketplace add nnlgsakib/blender-autopilot
/plugin install blender-autopilot@blender-autopilot
```

## Use

Say what you want:

- "Put a futuristic city into this drone clip, like this picture"
- "Track this video, I flew at about 100 m"
- "The ship near the camera looks cartoonish"
- "Give me the command to render this myself"
- "Make an animated title for it"

Claude asks before a full render and never changes your footage.

## Tested, and not

`python tests/test_all.py` films a made-up scene with a known camera, then tracks, builds, composites, renders and checks it. It takes about a minute and needs Blender and ffmpeg.

| Tested | Not tested yet |
|---|---|
| Moving camera over open ground, haze, EEVEE, Windows, NVIDIA | macOS, Linux, AMD |
| Buildings, vehicles, ships | Characters, cloth, simulations: the guide points to Blender's own tools |
| Compositing without shadows on the footage | Shadow catcher, holdouts, tripod shots: described, try on one frame first |

The kit ignores lens distortion when it converts pixels to positions. Strong wide-angle footage should be undistorted first.

## License

MIT
