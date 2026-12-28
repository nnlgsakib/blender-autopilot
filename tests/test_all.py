"""End-to-end test on a made-up drone shot whose camera is known exactly. About a minute.   python tests/test_all.py [folder]"""
import json, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent / "skills/blender-autopilot/scripts"
BL = [sys.executable, str(S / "bl.py")]


def run(*c, fail=False):
    r = subprocess.run([str(x) for x in c], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert (r.returncode != 0) == fail, "%s\n%s\n%s" % (c, r.stdout[-2500:], r.stderr[-1500:])
    return r.stdout


def result(text):
    return json.loads(re.search(r"^RESULT (.*)$", text, re.M).group(1))


def main(d):
    t = time.time()
    say = lambda m: print("ok  %5.1f s  %s" % (time.time() - t, m), flush=True)
    run(*BL, "run", "-", HERE / "make_shot.py", d, 120)
    run("ffmpeg", "-v", "error", "-y", "-framerate", 30, "-i", d / "f_%04d.jpg", "-c:v", "libx264", "-crf", 12, "-pix_fmt", "yuv420p", "-g", 30, d / "shot.mp4")
    p = json.loads(run(*BL, "plate", d / "shot.mp4"))
    assert p["frames"] == 120 and p["size"] == [1280, 720] and not p["cuts"] and not p["repeated_frames_at"], p
    # a clip with a cut and a frozen part must be noticed
    run("ffmpeg", "-v", "error", "-y", "-i", d / "shot.mp4", "-f", "lavfi", "-i", "testsrc=s=1280x720:r=30:d=1", "-filter_complex", "[0]tpad=stop_mode=clone:stop=20,format=yuv420p[a];[1]format=yuv420p[b];[a][b]concat", d / "bad.mp4")
    q = json.loads(run(*BL, "plate", d / "bad.mp4"))
    assert q["cuts"] and q["repeated_frames_at"], q
    say("plate: sees cuts and frozen frames")
    r = result(run(*BL, "run", "-", HERE / "track_shot.py", d))
    assert r["complete"] and r["error_px"] < 1 and abs(r["focal"] - 24) < 1.2 and abs(r["path_ratio"] - 1) < .05 and r["tilt_deg"] < 1 and r["roundtrip"] < .01 and r["median"] < 1.5, r
    say("track: %s" % r)
    r = result(run(*BL, "run", d / "tracked.blend", HERE / "make_comp.py", d))
    assert r["hits"] == ["Ship_bad"] and abs(r["height"] - 90) < .1, r
    say("build, geo, comp, collisions: %s" % r)
    run(*BL, "still", d / "comp.blend", "--frames", "1,60,120", "--out", d / "st")
    out = d / "seq"
    r = json.loads(run(*BL, "render", d / "comp.blend", "--out", out, "--frames", "1-24", "--jobs", 2))
    assert r["ok"] and r["frames"] == 24, r
    before = (out / "0003.png").stat().st_mtime_ns
    (out / "0010.png").unlink()
    r = json.loads(run(*BL, "render", d / "comp.blend", "--out", out, "--frames", "1-24"))
    assert r["ok"] and r["skipped"] == 23 and (out / "0003.png").stat().st_mtime_ns == before, r
    say("render: parallel, goes on where it stopped")
    v = json.loads(run(*BL, "encode", out, "--out", d / "film.mp4", "--fps", 30))
    assert v["frames"] == 24
    shutil.copytree(out, d / "faults")
    f = d / "faults"
    shutil.copy(f / "0007.png", f / "0008.png")                       # repeated
    shutil.copy(d / "st" / "0120.png", f / "0015.png")                # frame from elsewhere
    v = json.loads(run(*BL, "verify", f))
    assert v["repeated"] == [8] and 15 in v["jumps"] and not v["ok"], v
    (f / "0020.png").write_bytes((f / "0020.png").read_bytes()[:40000])      # half written
    (f / "0012.png").unlink()
    v = json.loads(run(*BL, "verify", f))
    assert v["missing"] == [12] and v["broken"] == [20], v
    assert "missing or broken" in run(*BL, "encode", f, "--out", d / "no.mp4", "--fps", 30, fail=True)
    say("verify: finds missing, broken, repeated and wrong frames")
    b = d / "comp.blend"
    b.touch()
    assert "another version" in run(*BL, "render", b, "--out", out, "--frames", "1-30", fail=True)
    say("render: refuses to mix scene versions")
    j = json.loads(run("uv", "run", S / "title.py", "make", "KEPLER BAY", "--sub", 2140, "--at", 1, "--hold", 1, "--length", 5, "--fps", 30, "--size", "1280x720", "--jobs", 3, "--out", d / "title.mov"))
    a = lambda sec: int(float(re.search(r"YMAX=([\d.]+)", run("ffmpeg", "-v", "error", "-ss", sec, "-i", d / "title.mov", "-frames:v", 1, "-vf", "alphaextract,format=gray,signalstats,metadata=print:key=lavfi.signalstats.YMAX:file=-", "-f", "null", "-")).group(1)))
    assert j["frames"] == 150 and a(.3) <= 1 and a(1.9) > 200 and a(4.5) <= 1, (j, a(.3), a(1.9), a(4.5))
    say("title: transparent before and after")
    print("ALL PASSED")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
        main(Path(sys.argv[1]).resolve())
    else:
        with tempfile.TemporaryDirectory() as x:
            main(Path(x))
