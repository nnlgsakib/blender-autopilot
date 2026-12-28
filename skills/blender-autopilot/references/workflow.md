# From idea to finished film

## 1. Understand the picture

With a reference picture, write down before anything else:
- What the eye sees first, second, third. Everything else is background and gets a tenth of the work.
- Horizon height, camera height, lens feeling, direction of the sun, how far one can see.
- Every object, with size in metres, how many, how close to the camera, moving or not.
- What the user really wants: the exact picture, or its mood? Ask if it is not clear; it changes the work a lot.

## 2. Plan file

Write `PLAN.md` beside the .blend for anything over an hour of work. One table, one line per piece:

| # | Piece | Kind | Nearest distance, size on screen | Detail | Check | State |
|---|---|---|---|---|---|---|
| 1 | Main tower | model | 700 m, 900 px | medium | floors are 3 m high, base on land in frames 1, 666, 1332 | done |

Detail follows size on screen (`geo.pixels_per_metre`): under 50 px a simple shape, 50 to 300 px silhouette and big parts, over 300 px bevels, panels, dirt, small parts. Over 1000 px it is a hero: own afternoon, own turntable.

Then the project's decisions: frame size, frame rate, frame range, unit scale, which file is the main file, output folder.

## 3. Order of work, with gates

Do not pass a gate that fails. Everything after it would be done twice.

| Step | Gate |
|---|---|
| Footage analysis (`BL plate`) | Constant frame rate, one shot, no repeated frames |
| Track, solve, orient | `verdict: good`, `track_error` median under 2 px at 4K, overlay pins stick, a known thing has its real size |
| **Grey layout**: plain boxes at real size, all movement | User has seen it. Composition, speed and timing are decided here, cheaply |
| Assets, one by one | Each one looks right alone, near and at the size it has in the shot |
| Replace boxes, light, composite | Test sheet of 6 to 12 frames over the whole clip, crops at 100 % |
| Checks | Collisions empty, bases on the ground, no pops |
| Low-quality moving preview | User has seen it in motion |
| Final render | `BL verify` is `ok` |
| Title, sound, grade, delivery | `references/delivery.md` |

## 4. Big projects

- **Files**: one .blend per asset family, linked or appended into one .blend per shot. Never two shots in one file. Names: `ASSET_x`, `SHOT_x`, `SM_x` meshes, `M_x` materials, `T_x` textures.
- **Several shots**: same scale, same sun direction in the world, same haze distance, one shared assets file. Put the shared numbers into one small Python file that every shot script imports.
- **Repeat, do not copy**: `build.place()` shares meshes. Over a few thousand copies use geometry nodes instances or a collection instance.
- **Scripts are the source.** Keep `layout.py`, `look.py` in the project folder. A layout that is a script can be changed after the client's tenth remark; hand-moved objects cannot be repeated.
- **Heavy parts** (simulation, crowds, forests): bake or cache them in their own file, render them as their own layer (EXR with depth), put together in the composite. Then one mistake does not cost the whole render.
- **Characters and cloth**: this kit has no rigging tools. Use Blender's own (Rigify, cloth) or bought animation, and plan a test shot first.
- **Memory**: the scene must fit the graphics card. Textures 2K for everything under 500 px on screen. Hidden collections with `exclude` cost nothing.

## 5. Composition

- One subject. The strongest contrast, the sharpest edge and the brightest light belong to it.
- Overlap in depth: something near, something middle, something far, each paler than the one before. That is where size comes from.
- Known sizes make giants: a train, a window row, a person next to the big thing.
- Movement: big things move slowly. A 60 m ship at 20 m/s looks huge, at 100 m/s it is a toy. Different speeds and directions, never all at once, and something enters the frame at the moment the music turns.
- Leave a calm area for the title.
- Lines (bridge, river, road) should lead to the subject.
- Two moving things that nearly touch on screen look like a mistake: look for it in the test sheet and move one.
