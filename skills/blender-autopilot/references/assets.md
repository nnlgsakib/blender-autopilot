# Models and materials

## The kit

```python
import build
build.library()
b = build.Mesh(seed=7)
b.box(0, 0, 0, 30, 24, 120, "M_Facade", taper=.85)          # centre x, y, bottom z, size x, size y, top z
b.beam((0, 0, 120), (0, 0, 140), .6, .6, "M_DarkMetal")     # from, to, width, height
b.cyl((8, 0, 120), (8, 0, 126), 1.2, "M_Gunmetal")
b.truss((0, 0, 120), (0, 0, 150), 4, 4, 5, .3, "M_DarkMetal")
b.lathe((0, 0, 150), (0, 0, 1), [(0, 2), (1, 2.2), (2, .3)], "M_PaintB")     # (distance, radius)
b.finish("SM_Tower", "ASSET_Tower", bevel=.05)

s = build.Mesh(8)
rings = [build.octagon(y, half_width, top, bottom) for y, half_width, top, bottom in ((-9, .8, .2, -.8), (-6, 2, 1.8, -1.4), (5, 2.2, 2, -1.5), (9, 1.6, 1.4, -.2))]
build.hull(s, rings, ["M_Paint", "M_Paint", "M_PaintB"], 1.1, 120)           # panel size in metres, number of small parts
build.nozzle(s, (0, 9, .6), (0, 1, 0), 1.4, 1)
s.finish("SM_Ship", "ASSET_Ship", bevel=.012)
```
Ships look along -Y. `mat()` makes new materials; `tile` is metres per texture repeat, `grime` how dirty, `var` how different the panels are.
Organic shapes, terrain, plants, characters: use sculpting, geometry nodes or real assets, not this builder.

## Why it looks fake, and the cure

Look in this order. The first ones matter most.

| Fault | Cure |
|---|---|
| **Shape** round, smooth, symmetric like a toy | Flat faces with bevels, broken outline, big-medium-small parts, something not symmetric. Take real machines as models: helicopters, cargo planes, ship cranes |
| **Scale** unclear | Things of known size: hatches .6 m, windows 1.2 m, ladders, rails, floors 3 m. Panels on a 25 m ship are about 1 m, not 5 |
| **Shiny** like plastic | Real paint is matt: roughness .6 to .9, metal nearly 0. Only glass and worn edges shine |
| **Lamps** instead of engines | No light cones in daylight. Small hot glow deep inside a dark nozzle, behind vanes. Emission 2 to 5, not 45 |
| **Clean and one colour** | Panels differ by 20 to 30 %, streaks run down, edges are worn, one small accent colour on under 5 % of the surface |
| **Too sharp and too black** against the footage | `soft` and `veil` in `comp.build`. The darkest CG pixel must not be darker than the footage at that distance |
| **Too close** | A thing filling a third of the frame needs film-studio detail. Moving it to twice the distance is honest and quick |
| **Moves like a toy** | Slower, with a small slow sway and bank (under 1 m, under 3 degrees) |

Judge an asset at the size and light it has in the shot, not on a turntable alone. When the user says "cartoonish", crop the thing at 100 % from the final frame, name the faults from this table, then change shape first and material second.

## Technical

- Bevel on everything near: real edges catch light. Bevel modifier with angle limit, 1 to 5 cm on vehicles, 5 to 20 cm on buildings.
- Scaling an asset scales its windows too. Scale the UVs back or build it at the right size: floors must stay 3 m.
- Check normals of lofted shapes: a black or see-through underside is a flipped face. `finish()` recalculates them.
- `build.library()` makes 2K textures and packs them into the file: about 70 MB. Do it once in the assets file.
- Bought or downloaded models: note the licence in the plan, check real size and polygon count, replace shiny default materials.
