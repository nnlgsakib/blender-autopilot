# Making CG belong to the footage

```python
import comp
comp.sun((.35, .93, .36), strength=3.2, color=(1, .70, .47))     # vector TOWARDS the sun, world space
comp.build(haze=620, base_fade=(1, 9), tint=(.93, 1.035, 1.08), saturation=.8)
```

Order: exposure and black level, then sun direction, haze, edges, colour, and only then glow and grade.

## Light

- Sun direction: a shadow in the footage. `geo.hit()` on the foot and on the tip of the shadow gives its direction on the ground, height divided by shadow length gives the angle.
- No visible shadows: soft light, big sun angle (.3 to 1), most light from the sky colour. Take the sky colour from the footage.
- Sun in the picture or behind haze: CG turns its dark side to us. Do not brighten it until it looks lit from the front. A weak fill light only for the hero, linked to it (light linking), is allowed.
- `light=` in `comp.build` makes CG brighter where the footage is bright. Turn it off (`None`) for clear air and even light.

## Haze

Haze is the strongest tool for size and for hiding mistakes. Measure it: find real things at known distances (`geo.hit`), see how much contrast is left.
- `haze` metres: 300 thick morning, 600 hazy city, 2000 light haze, `None` clear.
- `low_height`, `low_gain`: ground mist. `base_fade`: the first metres dissolve, so the base needs no perfect contact with real streets. In clear air set it to `None` and make real contact instead.
- The haze colour comes from the blurred footage, so it is right in every corner. A bright spot shines through dark CG? Raise `air_blur`.

## Edges

- Dark dashed outlines in haze: edge pixels carry the depth of the empty background. `comp.build` handles it; in your own graph, spread depth outward by some pixels, only into empty pixels.
- CG edges must be as soft as the footage: compare a CG roof line with a real one at 100 %. `soft` 1 to 2.5.
- Add grain last, in the editing program, over everything. Clean CG in grainy footage is visible at once.
- Motion blur: match the shutter of the footage (180 degrees is `motion_blur_shutter = .5`). Bright daylight drone footage often has almost none.

## Contact (clear air, near objects)

The thing touches the ground or it floats. Needs: exact base height, a contact shadow, light bounced back.
- Cycles: a plane or simple copy of the ground at the real place with `obj.is_shadow_catcher = True`. EEVEE has no shadow catcher: render shadow separately on a white plane and multiply it.
- Real things in front: `obj.is_holdout = True` on stand-in boxes, or a mask.
- Reflections in water and glass: a mirrored copy, faded and blurred, is often enough.

These three were not needed in the projects this kit was tested on. Test on one frame first.

## Colour

- View transform **Standard** when footage goes through the compositor. AgX and Filmic change the footage and make it grey.
- Match blacks, then middle, then highlights: compare average colours of a CG wall and a real wall at the same distance.
- Leave the strong grade to the editing program. Check there: sky not burnt out, dark parts still show something, saturation not like a filter. Judge a 100 % frame, not a thumbnail.

## Before the full render

Sheet of 6 to 12 frames over the whole clip, plus crops of: hero, nearest object, farthest object, a base on the ground, an edge against the sky, every place where two things pass. Then `check.collisions(movers, statics)`.
