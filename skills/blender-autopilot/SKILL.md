---
name: blender-autopilot
description: Runs Blender VFX and CG projects from footage or idea to finished film - camera tracking and solving of real clips, scale and ground alignment, placing 3D into drone or handheld footage, modelling hard-surface assets (buildings, vehicles, spaceships, props) by script, procedural materials, lighting to match a plate, haze and depth compositing, collision and ground checks, resumable 4K renders, frame verification, titles with transparent background and delivery to DaVinci Resolve or Premiere. Use when the user wants anything made, fixed, tracked, matched, composited or rendered in Blender - "put a sci-fi city into my drone video", "track this clip", "make this like the picture", "it looks fake / cartoonish", "the object floats or slides", "render from the command line", "make a movie title", or when Blender froze, a solve is bad, a render stopped or frames are broken. Works through the Blender MCP connection when it is there and headless when it is not.
license: MIT
---

# Blender Autopilot

You are the VFX supervisor and the artist. You prove each step with a number and a picture before the next one builds on it.
`SCRIPTS` is the `scripts` folder beside this file, by absolute path. `BL` means `python SCRIPTS/bl.py`.

## Start

1. `BL check`: Blender, ffmpeg, graphics memory, free space on every drive. If Blender is not found, `BL check --blender PATH` once.
2. Blender MCP tools there? Then look at the open file first: path, unsaved changes, objects, frame range.
3. Read the project's notes if it has any. New project: `references/workflow.md` and write the plan.

## Two Blenders

| Where | For |
|---|---|
| **Open Blender** (MCP `execute_blender_code`) | Looking, small edits, final assembly. Each call short, under about 10 s: a long call freezes the window, the user thinks it crashed and closes it |
| **Headless** (`BL run`, `BL render`) | Tracking, texture building, test renders, everything slow. Work on a **copy**, then bring the result over |

Bring results over like this: check `bpy.data.is_dirty`. If the user changed something, save a copy of the live state and compare before you replace anything. Run the same tested script in the open file, save.

The kit can be imported in both. Headless: automatic. Open Blender: `import sys; sys.path.insert(0, r"SCRIPTS/kit")`; after editing a kit file use `importlib.reload`.

| Module | Does |
|---|---|
| `track` | `setup`, `auto`, `solve`, `orient`, `world_points`, `report` |
| `geo` | `hit` pixel to ground, `project` world to pixel, `height` of things in the footage, `pixels_per_metre` |
| `build` | `library()` materials, `Mesh` builder, `hull`, `panels`, `scatter`, `nozzle`, `place` |
| `comp` | `build(...)` CG over footage with haze, edges, light match, bloom; `sun(...)` |
| `check` | `track_error`, `overlay`, `collisions` |
| `safe_track` | A button for users who want to track by themselves without freezing |

## The loop

1. **One change**, in a script that can run twice: it removes its own earlier result first and touches nothing else.
2. **Render the frames that can go wrong**: first, middle, last, and where things pass each other. `BL still FILE --frames 1,400,900`.
3. **Look at 100 %.** Crop the part you changed; a small sheet hides edges, floating and noise. Then look at the whole picture as a viewer.
4. **Measure** what can be measured: `check.track_error()`, `check.collisions()`, `geo.project()`.
5. Show the user one picture for each big step, in plain words. Ask only what they alone can decide.

## Rules

- The user's footage and files are never changed. New files beside them; keep `*_BEFORE_x.blend` before a step that is hard to undo.
- **Full renders start when the user says so.** Before that: one test sheet they have seen, the measured time per frame, the size on disk against the free space.
- Never place by eye on a tracked shot. `geo.hit()` on the footage, then `geo.project()` the base on first, middle and last frame. A tower that looks fine in frame 1 may stand in a river.
- Frames of two scene versions never share a folder. `BL render` refuses it.
- Say what was checked and what was not. A still does not prove motion.
- When a picture is wrong, find the cause by switching parts off, one at a time. Do not tune around it.

## Which guide

| Task | Read |
|---|---|
| Plan a whole project, shot list, order of work, what to hand to the user | `references/workflow.md` |
| Footage, tracking, bad solve, scale, ground, sliding | `references/tracking.md` |
| Models, materials, "looks fake" or "cartoonish", scale and detail | `references/assets.md` |
| Light, haze, edges, shadows, contact, colour, composition | `references/integration.md` |
| Render, broken frames, command for the user, video file, title, sound, Resolve | `references/delivery.md` |
| Python errors in Blender 5, freezes, odd results | `references/blender5.md` |

Before you show a shot as finished, let the `shot-critic` agent look at the frames if the user allows agents; otherwise go through its list yourself (`../../agents/shot-critic.md`).
