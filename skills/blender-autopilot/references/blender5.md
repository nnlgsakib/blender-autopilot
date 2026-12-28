# Blender 5: what changed and what bites

Tested on 5.3. When something is missing, ask Blender: `[p.identifier for p in x.bl_rna.properties]`, `[i.name for i in node.inputs]`.

## Interface

- Compositor: `scene.compositing_node_group = bpy.data.node_groups.new(name, 'CompositorNodeTree')`, with an interface socket "Image" and a `NodeGroupOutput`. `scene.node_tree` and the Composite node are gone. (Marked as "to be removed in 6.0": check again there.)
- Compositor nodes: many settings are input sockets now: Blur `inputs['Size']`, Glare `inputs['Type']`, Scale `inputs['Type'] = 'Render Size'`, Dilate `inputs['Size']`. Math, Mix, Map Range, Separate XYZ are the `ShaderNode...` ones.
- `ShaderNodeMix` with `data_type='RGBA'`: colour inputs are 6 and 7, output is 2.
- Animation: `action.layers[..].strips[..].channelbags[..].fcurves`. `action.fcurves` is gone.
- EEVEE is `'BLENDER_EEVEE'`; samples in `scene.eevee.taa_render_samples`. Transparent materials: `material.surface_render_method = 'BLENDED'`.
- Materials and worlds always have nodes. `use_nodes = True` only gives a warning.
- Output: set `image_settings.media_type = 'IMAGE'` before the file format.

## Traps

| Symptom | Cause | Cure |
|---|---|---|
| Parts of the picture black or with strange pale boxes, only in some frames at the start | GPU compositor, at random | `render.compositor_device = 'CPU'`, about half a second more per 4K frame. The kit does it |
| Clip operators work on frame 1 | They use the editor's own frame | `space.clip_user.frame_current = frame` as well as `scene.frame_set` |
| Clip operator: "context is incorrect" | Needs a Clip Editor area, also headless | `temp_override(window, area, region, space_data)`; see `track._over` |
| Blender window dead, user closes it | A long call through MCP or a long operator | Headless copy, or a modal timer with small steps |
| Object placed by script renders at the old place | View layer not updated | `bpy.context.view_layer.update()` before reading `matrix_world` |
| Mesh vanished after a script removed an object | Data without users was purged | Reuse the mesh, `use_fake_user = True` for library materials and textures |
| Collection hidden, still in the render, or the other way round | Four different switches | `layer_collection.exclude`, `hide_viewport`, `hide_render`, `hide_set`: check all |
| Object invisible to the camera | `clip_end` | Set it to 3 times the farthest object |
| Ship hull black below | Flipped faces | Recalculate normals |
| Rotation spins the wrong way once | Angle passes from 180 to -180 | Unwrap: keep each key within half a turn of the last one |
| Animated thing starts and stops softly | Bezier keys | Linear keys for constant speed |
| White sparkling pixels | Tiny bright reflections | `eevee.clamp_surface_direct = 3` |
| Startup cube, lamp and camera in the shot | Factory start | `BL run -` starts empty |
| Script in the .blend does not run headless | Scripts disabled for files | Run it with `--python`, not from the file |
| Result differs from the user's window | Their add-ons and preferences | `--factory-startup` |

## Windows

- Git Bash changes `/c/...` paths only in arguments, not inside scripts: write `C:/...` in Python.
- `bpy.path.abspath("//")` for paths beside the .blend. Copying the file to another folder breaks relative clip paths: `save_as_mainfile(..., relative_remap=True)`.
- Not enough space shows up as broken images, not as an error. exFAT and nearly full drives are the usual victims.
