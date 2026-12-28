# Render and delivery

## Before

Test sheet seen by the user, scene saved, `BL check` shows space. A 4K PNG has about 8 MB: 60 frames per second is 0.5 GB per second of film. `BL render` measures the first frame and stops if the drive is too small. Output on another drive than the system if possible. Ask where the user wants it.

## Render

`BL render FILE.blend --out DIR --jobs 2`, in the background. Report the measured speed, not a guess.
- Resumable: same command again. A frame gets its real name only when complete, so a stopped render leaves no half frames.
- `--jobs 2` helps when the graphics card is not at its limit (EEVEE, light scenes). Close the open Blender to free memory. Heavy Cycles scenes: 1.
- Changed the scene? New folder.
- 16 bit (`--depth 16`) or `--format exr` when the user grades strongly.

Users who want to start it themselves get this, tested by you with two frames (`-s 1 -e 2` before `-a`):
```
& "PATH\blender.exe" -b "FILE.blend" --factory-startup -a
```
`-a` must be last, everything after it is ignored. For it to be resumable set in the file: `render.use_overwrite = False`, output path `DIR/####.png`. After a hard stop the newest image can be half written: delete it. PowerShell needs the `&`, cmd must not have it.

`--factory-startup` also means factory preferences: Cycles would render on the CPU. `BL render` turns the graphics card on; the plain command does not, so for Cycles leave `--factory-startup` out.

## Verify

`BL verify DIR`: missing, broken, repeated, jumping frames. A jump is something that pops or a frame from another version: look at the frame and its neighbours. Real cuts and flashes are reported too.

## Video

`BL encode DIR --out film.mp4 --fps 60 --audio sound.wav`. H.265 10 bit; `prores` for editing. It sets Rec.709, otherwise colours shift slightly. Never over the user's file.

## Title

```
uv run SCRIPTS/title.py still "NAME" --sub 2126 --at 12 --hold 6 --over FRAME.png --out look.jpg
uv run SCRIPTS/title.py make  "NAME" --sub 2126 --at 12 --hold 6 --length 38.8 --fps 60 --out title.mov
```
Once, big, on the strongest hit of the music, over a calm dark part of the picture, away from the subject. Look at the still first. The .mov is as long as the film: it goes on the track above at 0. 4K is about 200 MB per second of visible title.
In Resolve: grade below the title; black background or dark edges: Clip Attributes, Alpha mode **Straight**. Other alphabets need `--font` with a font that has the letters; scripts that join or stack letters (Bangla, Arabic, Hindi) come out wrong here, make those in the editing program.

## Sound

If the `sfx-autopilot` skill is installed, use it. What made a shot sound like a film:
- Music first. Find its strongest hit by measuring, then **move the music** so that the hit falls on the strongest moment of the picture (something enters, a reveal). Everything else is placed around that.
- Quiet beginning, biggest moment last, then a tail. Keep a longer version for a black end title.
- Effects well below the music where the music is full; deep rumble eats loudness. Tune horns and drones to the key of the music.
- You cannot hear: say so, and give separate music and effects tracks.

## Words that go with it

Say truthfully what was made how. Real footage with 3D is not an AI-generated video, but if models, music or sound were made with AI, "no AI used" is false. Suggest wording that is true and still sells the work.
