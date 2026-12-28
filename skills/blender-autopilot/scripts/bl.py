"""Blender from the command line, for VFX shots. Prints JSON. Needs Blender 5 and ffmpeg, nothing else.

  bl.py check                                    Blender, ffmpeg, graphics card, free disk space
  bl.py plate VIDEO                              everything to know about footage before tracking, plus a picture sheet
  bl.py run FILE.blend SCRIPT.py [args]          run a script headless; the kit (track, geo, comp, build, check) can be imported
  bl.py still FILE.blend --frames 1,400,900      test frames and one sheet of them. --percent 50 is quicker
  bl.py render FILE.blend --out DIR [--frames 1-1332] [--jobs 2]     resumable: run it again and it goes on where it stopped
  bl.py verify DIR [--frames 1-1332]             missing, broken, repeated and jumping frames
  bl.py encode DIR --out FILE [--fps 60] [--audio FILE] [--codec h265|h264|prores]
  bl.py sheet OUT.jpg PICTURES... [--cols 3]
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent / "kit"
CONF = Path.home() / ".blender-autopilot.json"          # remembers where Blender is


class Stop(Exception):
    pass


def blender():
    """BLENDER variable, remembered path, PATH, the program Windows opens .blend files with, usual folders, a running Blender."""
    seen = [os.environ.get("BLENDER"), json.loads(CONF.read_text(encoding="utf-8")).get("blender") if CONF.exists() else None, shutil.which("blender")]
    if os.name == "nt":
        import winreg
        for root, key in ((winreg.HKEY_CLASSES_ROOT, r"blendfile\shell\open\command"), (winreg.HKEY_CLASSES_ROOT, r"Applications\blender-launcher.exe\shell\open\command"),
                          (winreg.HKEY_CURRENT_USER, r"Software\Classes\blendfile\shell\open\command")):
            try:
                m = re.match(r'"?([^"]+?\.exe)', winreg.QueryValue(root, key))
                seen.append(m and m.group(1).replace("blender-launcher.exe", "blender.exe"))
            except OSError:
                pass
    pats = [r"C:\Program Files\Blender Foundation\Blender *\blender.exe", "/Applications/Blender.app/Contents/MacOS/Blender", "/opt/blender*/blender", "/snap/bin/blender"]
    seen += [p for q in pats for p in sorted(glob.glob(q), reverse=True)]
    for p in seen:
        if p and Path(p).is_file():
            return str(p)
    if os.name == "nt":
        p = sh("powershell", "-NoProfile", "-Command", "(Get-Process blender -ErrorAction SilentlyContinue | Select-Object -First 1).Path", ok=True).stdout.strip()
    else:
        p = sh("sh", "-c", "readlink -f /proc/$(pgrep -x blender | head -1)/exe", ok=True).stdout.strip()
    if p and Path(p).is_file():
        return remember(p)
    raise Stop("Blender not found. Open Blender once and try again, or run: bl.py check --blender FULL_PATH_OF_BLENDER")


def remember(p):
    if not Path(p).is_file():
        raise Stop("No such file: %s" % p)
    CONF.write_text(json.dumps({"blender": str(p)}), encoding="utf-8")
    return str(p)


def tool(name):
    p = shutil.which(name)
    if not p:
        raise Stop("%s not found. Install ffmpeg and put it on PATH." % name)
    return p


def sh(*cmd, ok=False, **k):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **k)
    if r.returncode and not ok:
        raise Stop("%s failed:\n%s" % (Path(str(cmd[0])).name, (r.stderr or r.stdout)[-1500:]))
    return r


def bl_cmd(blend, script, args=(), python_first=None):
    # Factory startup: the user's add-ons and handlers cannot change or break the run.
    c = [blender(), "-b"] + ([str(blend)] if blend else []) + ["--factory-startup", "--python-exit-code", "1", "--python-expr",
         "import sys; sys.path.insert(0, %r)" % str(KIT) + ("" if blend else "; import bpy; [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]"), "--python", str(script), "--"]
    return c + [str(a) for a in args]


def frames_of(text):
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return sorted(set(out))


def probe(video):
    j = json.loads(sh(tool("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", video).stdout)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    if not v:
        raise Stop("No picture in %s" % video)
    return j, v


def sheet(out, files, cols=3, width=640):
    files = [str(f) for f in files]
    if not files:
        raise Stop("No pictures for the sheet.")
    cols = min(cols, len(files))
    cmd = [tool("ffmpeg"), "-v", "error", "-y"]
    for f in files:
        cmd += ["-i", f]
    chain = ";".join("[%d:v]scale=%d:-2,setsar=1,format=rgb24[v%d]" % (i, width, i) for i in range(len(files)))
    pos = "|".join("%s_%s" % ("+".join(["w0"] * (i % cols)) or "0", "+".join(["h0"] * (i // cols)) or "0") for i in range(len(files)))
    if len(files) == 1:
        sh(*cmd, "-vf", "scale=%d:-2" % width, "-frames:v", 1, "-q:v", 2, out)
    else:
        sh(*cmd, "-filter_complex", chain + ";" + "".join("[v%d]" % i for i in range(len(files))) + "xstack=inputs=%d:fill=black:layout=%s" % (len(files), pos), "-frames:v", 1, "-q:v", 2, out)
    return str(out)


def check():
    out = {"blender": blender()}
    v = sh(out["blender"], "--version").stdout.split("\n")[0]
    out["version"] = v
    m = re.search(r"(\d+)\.(\d+)", v)
    if m and int(m.group(1)) < 5:
        out["warning"] = "The kit is written for Blender 5. Version 4 has another compositor and animation interface."
    out["ffmpeg"] = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
    if shutil.which("nvidia-smi"):
        out["gpu"] = sh("nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader", ok=True).stdout.strip()
    out["free_gb"] = {str(p): round(shutil.disk_usage(p).free / 1e9, 1) for p in ([d + ":\\" for d in "CDEFGH" if os.path.exists(d + ":\\")] if os.name == "nt" else ["/"])}
    out["kit"] = str(KIT)
    return out


def plate(video, out=None):
    j, v = probe(video)
    num = lambda s: (lambda a, b: float(a) / float(b or 1) if float(b or 1) else 0)(*(s.split("/") + ["1"])[:2])
    fps, avg = num(v["r_frame_rate"]), num(v["avg_frame_rate"])
    secs = float(v.get("duration") or j["format"]["duration"])
    n = int(v.get("nb_frames") or 0) or round(secs * avg)
    log = sh(tool("ffmpeg"), "-hide_banner", "-nostats", "-i", video, "-an", "-vf", "scale=480:-2,freezedetect=n=0.0003:d=%.4f,select='gt(scene,0.3)',showinfo" % (1.5 / fps), "-f", "null", "-").stderr
    cuts = [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", log)]
    still = [round(float(x), 2) for x in re.findall(r"freeze_start: ([\d.]+)", log)]
    keys = sh(tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey", "-show_entries", "frame=pts_time", "-of", "csv=p=0", video).stdout.split()
    r = {"size": [v["width"], v["height"]], "fps": round(fps, 3), "frames": n, "seconds": round(secs, 2), "codec": v["codec_name"], "pixels": v.get("pix_fmt"),
         "colour": [v.get("color_primaries"), v.get("color_transfer")], "sound": any(s["codec_type"] == "audio" for s in j["streams"]),
         "cuts": cuts, "repeated_frames_at": still[:20], "frames_between_keyframes": round(n / max(1, len(keys)))}
    notes = []
    if abs(fps - avg) > .01 * fps:
        notes.append("Frame rate is not constant: convert to a constant rate first, or the track slides.")
    if cuts:
        notes.append("There are cuts: track each shot by itself.")
    if still:
        notes.append("Repeated or frozen frames: the solve jumps there. Was the clip slowed down or put into another frame rate? Track the original.")
    if v.get("color_transfer") in ("arib-std-b67", "smpte2084"):
        notes.append("HDR footage: convert to normal Rec.709 first.")
    if r["frames_between_keyframes"] > 90:
        notes.append("Few keyframes: jumping around in the clip is slow. A copy with -g 30 or an image sequence helps.")
    r["notes"] = notes
    out = Path(out or Path(video).with_name(Path(video).stem + "_sheet.jpg"))
    sh(tool("ffmpeg"), "-v", "error", "-y", "-i", video, "-vf", "select='not(mod(n,%d))',scale=640:-2,tile=3x3" % max(1, n // 9 + (n % 9 > 0)), "-frames:v", 1, "-q:v", 3, out)
    r["sheet"] = str(out)
    return r


def info(blend):
    code = "import bpy,json;s=bpy.context.scene;print('INFO'+json.dumps(dict(a=s.frame_start,b=s.frame_end,fps=s.render.fps/s.render.fps_base,w=s.render.resolution_x,h=s.render.resolution_y,p=s.render.resolution_percentage,cam=bool(s.camera))))"
    r = sh(blender(), "-b", blend, "--factory-startup", "--python-exit-code", "1", "--python-expr", code)
    m = re.search(r"INFO(\{.*\})", r.stdout)
    if not m:
        raise Stop("Blender could not open %s:\n%s" % (blend, r.stdout[-800:]))
    i = json.loads(m.group(1))
    if not i["cam"]:
        raise Stop("The scene has no camera.")
    return i


def run_jobs(blend, kind, lists, args):
    ps, logs = [], []
    for i, fr in enumerate(lists):
        log = open(Path(args["out"]) / ("log_%d.txt" % (i + 1)), "w", encoding="utf-8")
        ps.append(subprocess.Popen(bl_cmd(blend, KIT / "job.py", [kind, json.dumps(dict(args, frames=fr))]), stdout=log, stderr=subprocess.STDOUT))
        logs.append(log)
    try:
        codes = [p.wait() for p in ps]
    except KeyboardInterrupt:
        for p in ps:
            p.kill()
        raise Stop("Stopped. The same command goes on from here.")
    finally:
        for f in logs:
            f.close()
    for f, c in zip(logs, codes):
        if c:
            raise Stop("Blender ended with code %s. Last lines of %s:\n%s" % (c, f.name, Path(f.name).read_text(encoding="utf-8")[-1200:]))
    for f in logs:
        os.remove(f.name)


def still(blend, frames, out, percent, samples):
    out = Path(out or Path(blend).with_name(Path(blend).stem + "_stills"))
    out.mkdir(parents=True, exist_ok=True)
    i = info(blend)
    fr = frames_of(frames) if frames else sorted({i["a"], (i["a"] + i["b"]) // 2, i["b"]})
    run_jobs(blend, "still", [fr], {"out": str(out), "percent": percent, "samples": samples})
    files = [out / ("%04d.png" % f) for f in fr]
    return {"frames": [str(f) for f in files], "sheet": sheet(out / "sheet.jpg", files, 2 if len(files) < 5 else 3, 960)}


def render(blend, out, frames, jobs, fmt, depth, percent):
    blend = Path(blend).resolve()
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    i = info(blend)
    want = frames_of(frames) if frames else list(range(i["a"], i["b"] + 1))
    ext = {"png": "png", "exr": "exr"}[fmt]
    stamp, mine = out / "source.json", {"blend": str(blend), "changed": int(blend.stat().st_mtime), "percent": percent, "depth": depth}
    done = [f for f in want if (out / ("%04d.%s" % (f, ext))).exists()]
    if done and stamp.exists() and json.loads(stamp.read_text()) != mine:
        raise Stop("%d frames in %s come from another version of the scene. Mixed versions show as jumps. Use a new folder, or move the old frames away." % (len(done), out))
    todo = [f for f in want if f not in set(done)]
    stamp.write_text(json.dumps(mine))
    if todo:
        # One frame first: it proves the scene, and gives size and speed.
        a = {"out": str(out), "format": {"png": "PNG", "exr": "OPEN_EXR"}[fmt], "depth": depth, "percent": percent}
        run_jobs(blend, "render", [todo[:1]], a)
        size = (out / ("%04d.%s" % (todo[0], ext))).stat().st_size
        need, free = size * (len(todo) - 1) * 1.15, shutil.disk_usage(out).free
        if need > free - 2e9:
            raise Stop("Not enough disk space: needs about %.1f GB, free are %.1f GB on this drive." % (need / 1e9, free / 1e9))
        rest = todo[1:]
        if rest:
            jobs = max(1, min(jobs, len(rest)))
            n = -(-len(rest) // jobs)
            print(json.dumps({"to_render": len(rest), "gb": round(need / 1e9, 1), "jobs": jobs}), file=sys.stderr, flush=True)
            run_jobs(blend, "render", [rest[k:k + n] for k in range(0, len(rest), n)], a)
    return dict(verify(out, ",".join(map(str, want)) if frames else "%d-%d" % (want[0], want[-1])), folder=str(out), skipped=len(done))


def verify(folder, frames=None):
    folder = Path(folder)
    have = {int(p.stem): p for p in folder.iterdir() if re.fullmatch(r"\d{4,}\.(png|exr|jpg)", p.name)}
    if not have:
        raise Stop("No frames like 0001.png in %s" % folder)
    want = frames_of(frames) if frames else list(range(min(have), max(have) + 1))
    missing = [f for f in want if f not in have]
    r = {"frames": len(want) - len(missing), "missing": missing[:50], "missing_count": len(missing), "broken": [], "repeated": [], "jumps": []}
    got = [f for f in want if f in have]
    runs, start = [], 0
    for k in range(1, len(got) + 1):
        if k == len(got) or got[k] != got[k - 1] + 1:
            runs.append((got[start], got[k - 1]))
            start = k
    diff = {}
    for a, b in runs:
        ext = have[a].suffix
        q = sh(tool("ffmpeg"), "-v", "error", "-start_number", a, "-i", folder / ("%04d" + ext), "-frames:v", b - a + 1, "-vf",
               "scale=480:-2,format=yuv420p,signalstats,metadata=print:key=lavfi.signalstats.YDIF:file=-", "-f", "null", "-", ok=True)
        ys = [float(x) for x in re.findall(r"YDIF=([\d.]+)", q.stdout)]
        if q.stderr.strip() or len(ys) != b - a + 1:       # find the bad ones one by one
            for f in range(a, b + 1):
                t = sh(tool("ffmpeg"), "-v", "error", "-i", have[f], "-f", "null", "-", ok=True)
                if t.returncode or t.stderr.strip():
                    r["broken"].append(f)
        else:
            diff.update({a + k: y for k, y in enumerate(ys) if k})
    for f, y in diff.items():
        near = sorted(diff[g] for g in range(f - 6, f + 7) if g in diff and g != f)
        if len(near) >= 4:
            m = near[len(near) // 2]
            if y < .002 and m > .05:
                r["repeated"].append(f)
            elif y > 3 * m + .5:
                r["jumps"].append(f)                        # something pops, or versions are mixed
    r["ok"] = not (missing or r["broken"] or r["repeated"] or r["jumps"])
    return r


def encode(folder, out, fps, audio, codec, crf):
    folder = Path(folder)
    v = verify(folder)
    if v["missing_count"] or v["broken"]:
        raise Stop("Frames are missing or broken: %s" % json.dumps(v))
    files = sorted(p for p in folder.iterdir() if re.fullmatch(r"\d{4,}\.(png|exr|jpg)", p.name))
    if Path(out).exists():
        raise Stop("%s exists already. Choose another name." % out)
    c = {"h265": ["-c:v", "libx265", "-crf", crf, "-preset", "medium", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1", "-x265-params", "log-level=error"],
         "h264": ["-c:v", "libx264", "-crf", crf, "-pix_fmt", "yuv420p"],
         "prores": ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"]}[codec]
    cmd = [tool("ffmpeg"), "-v", "error", "-framerate", fps, "-start_number", int(files[0].stem), "-i", folder / ("%04d" + files[0].suffix)]
    if audio:
        cmd += ["-i", audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "320k", "-t", len(files) / float(fps)]
    # Without the matrix a PNG sequence becomes Rec.601 and the colours shift.
    sh(*cmd, "-vf", "scale=out_color_matrix=bt709:out_range=tv", *c, "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", out)
    n = int(sh(tool("ffprobe"), "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", out).stdout.strip().strip(","))
    if n != len(files):
        raise Stop("The video has %d frames instead of %d." % (n, len(files)))
    return {"video": str(out), "frames": n, "jumps_seen": v["jumps"]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q = p.add_subparsers(dest="cmd", required=True)
    a = q.add_parser("check"); a.add_argument("--blender", help="remember this Blender")
    a = q.add_parser("plate"); a.add_argument("video"); a.add_argument("--out")
    a = q.add_parser("run"); a.add_argument("blend", help="file, or - for an empty scene"); a.add_argument("script"); a.add_argument("args", nargs=argparse.REMAINDER)
    a = q.add_parser("still"); a.add_argument("blend"); a.add_argument("--frames"); a.add_argument("--out"); a.add_argument("--percent", type=int); a.add_argument("--samples", type=int)
    a = q.add_parser("render"); a.add_argument("blend"); a.add_argument("--out", required=True); a.add_argument("--frames"); a.add_argument("--jobs", type=int, default=1)
    a.add_argument("--format", choices=("png", "exr"), default="png"); a.add_argument("--depth", type=int, choices=(8, 16), default=8); a.add_argument("--percent", type=int)
    a = q.add_parser("verify"); a.add_argument("folder"); a.add_argument("--frames")
    a = q.add_parser("encode"); a.add_argument("folder"); a.add_argument("--out", required=True); a.add_argument("--fps", required=True); a.add_argument("--audio")
    a.add_argument("--codec", choices=("h265", "h264", "prores"), default="h265"); a.add_argument("--crf", type=int, default=16)
    a = q.add_parser("sheet"); a.add_argument("out"); a.add_argument("pictures", nargs="+"); a.add_argument("--cols", type=int, default=3)
    o = p.parse_args()
    t = time.time()
    try:
        if o.cmd == "check":
            if o.blender: remember(o.blender)
            r = check()
        elif o.cmd == "plate": r = plate(o.video, o.out)
        elif o.cmd == "run":
            r = subprocess.run(bl_cmd(None if o.blend == "-" else o.blend, o.script, o.args))
            sys.exit(r.returncode)
        elif o.cmd == "still": r = still(o.blend, o.frames, o.out, o.percent, o.samples)
        elif o.cmd == "render": r = render(o.blend, o.out, o.frames, o.jobs, o.format, o.depth, o.percent)
        elif o.cmd == "verify": r = verify(o.folder, o.frames)
        elif o.cmd == "encode": r = encode(o.folder, o.out, o.fps, o.audio, o.codec, o.crf)
        else: r = {"sheet": sheet(o.out, o.pictures, o.cols)}
    except Stop as e:
        print("ERROR", e)
        sys.exit(1)
    r["took_s"] = round(time.time() - t, 1)
    print(json.dumps(r, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
