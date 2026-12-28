# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "opencv-python-headless"]
# ///
"""Animated film title with transparent background (ProRes 4444), as long as the film, so it is dropped in at 0.

  uv run title.py still "NEO TOKYO" --sub 2126 --at 12 --hold 6 --over FRAME.png --out look.jpg     look first
  uv run title.py make  "NEO TOKYO" --sub 2126 --at 12 --hold 6 --length 38.8 --out title.mov

--at is the music hit. The light streak and the letters start there, the line below 1 s later. Fades 1.4 s after --hold.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

cv2.setNumThreads(2)
SS = 2
FONTS = [r"C:\Windows\Fonts\bahnschrift.ttf", "/System/Library/Fonts/HelveticaNeue.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans-ExtraLight.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]


def ease(x):
    return 1 - (1 - np.clip(x, 0, 1)) ** 3


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], "f4")


class Title:
    def __init__(s, o):
        s.o, s.W, s.H = o, *map(int, o.size.lower().split("x"))
        s.k = s.H / 2160 if s.W >= s.H else s.W / 2160            # everything below is in pixels of a 4K frame
        s.warm, s.accent = rgb(o.color), rgb(o.accent)
        cap = 300 * o.scale
        s.big = s.glyphs(o.text, cap * s.k, o.weight)
        s.gap, s.gap2 = 150 * o.scale * s.k, 66 * o.scale * s.k
        room = s.W * .84
        wide = s.width(s.big, s.gap + 64 * s.k)
        if wide > room:                                       # long names: smaller, same proportions
            f = room / wide
            s.big, s.gap, cap = s.glyphs(o.text, cap * s.k * f, o.weight), s.gap * f, cap * f
        s.small = s.glyphs(o.sub, cap * .35 * s.k, o.weight + 100) if o.sub else []
        s.pad = int(300 * s.k)
        base = o.y * s.H + cap * s.k / 2
        s.y0 = max(0, int(base - cap * s.k - s.pad))
        s.sub_base = base + cap * .61 * s.k
        y1 = min(s.H, int((s.sub_base if o.sub else base) + s.pad))
        s.h, s.base, s.sub_base, s.cap = y1 - s.y0, base - s.y0, s.sub_base - s.y0, cap * s.k
        s.yy, s.xx = np.arange(s.h, dtype="f4")[:, None], np.arange(s.W, dtype="f4")[None]
        soft = 160 * s.k
        e = np.clip(s.yy / soft, 0, 1) * np.clip((s.h - 1 - s.yy) / soft, 0, 1)
        s.edge = e * e * (3 - 2 * e)
        n = len(o.text)
        s.order = [abs(i - (n - 1) / 2) for i in range(n)]    # from the middle outwards

    def font(s, size, weight):
        path = s.o.font or next((f for f in FONTS if os.path.exists(f)), None)
        if not path:
            sys.exit("ERROR No font found. Give one with --font FILE.ttf")
        f = ImageFont.truetype(path, size)
        try:
            ax = f.get_variation_axes()
            f.set_variation_by_axes([min(max(weight, a["minimum"]), a["maximum"]) if i == 0 else a["default"] for i, a in enumerate(ax)])
        except (OSError, AttributeError):
            pass
        return f

    def glyphs(s, text, cap, weight):
        f = s.font(1000, weight)
        f = s.font(max(4, round(1000 * cap * SS / -f.getbbox("H", anchor="ls")[1])), weight)
        out, p = [], 8
        for c in text:
            if c == " ":
                out.append((None, cap * .28, 0, 0))
                continue
            b = f.getbbox(c, anchor="ls")
            if b[2] <= b[0]:
                sys.exit("ERROR The font has no letter %r. Give another one with --font." % c)
            im = Image.new("L", (b[2] - b[0] + 2 * p, b[3] - b[1] + 2 * p))
            ImageDraw.Draw(im).text((p - b[0], p - b[1]), c, 255, font=f, anchor="ls")
            out.append((np.asarray(im, "f4") / 255, (b[2] - b[0]) / SS, (b[1] - p) / SS, p / SS))
        return out

    @staticmethod
    def width(g, gap):
        return sum(q[1] for q in g) + gap * (len(g) - 1)

    def line(s, g, gap, base, scale, alpha):
        x = s.W / 2 - (sum(q[1] for q in g) * scale + gap * (len(g) - 1)) / 2
        out = np.zeros((s.h, s.W), "f4")
        for (im, w, top, p), a in zip(g, alpha):
            if im is not None and a > 0:
                x0, x1 = max(0, int(x) - 20), min(s.W, int(x + w * scale) + 20)
                if x1 > x0:
                    m = np.array([[scale / SS, 0, x - p * scale - x0], [0, scale / SS, base + top * scale]], "f4")
                    out[:, x0:x1] = np.maximum(out[:, x0:x1], a * cv2.warpAffine(im, m, (x1 - x0, s.h), flags=cv2.INTER_LINEAR))
            x += w * scale + gap
        return out

    def blur(s, a, px):
        px *= s.k
        if px < .3:
            return a
        q = 4 if px > 12 else 1
        if q == 1:
            return cv2.GaussianBlur(a, (0, 0), px)
        b = cv2.GaussianBlur(cv2.resize(a, (s.W // q, s.h // q), interpolation=cv2.INTER_AREA), (0, 0), px / q)
        return cv2.resize(b, (s.W, s.h), interpolation=cv2.INTER_CUBIC).clip(0)

    def frame(s, t):
        """The strip s.y0 .. s.y0 + s.h as straight-alpha RGBA, 0..1."""
        o, k, u = s.o, s.k, t - s.o.at
        out = 1 - smooth((u - o.hold) / 1.4)
        drift = ease(u / 2.2) * .6 + .4 * np.clip(u / (o.hold + 1), 0, 1)
        lag = min(.09, .45 / max(1, len(s.order) / 2))
        big = s.line(s.big, s.gap + 64 * k * drift * s.cap / (300 * k), s.base, 1 + .018 * np.clip(u / (o.hold + 1), 0, 1), [smooth((u + .05 - q * lag) / .4) for q in s.order])
        big = s.blur(big, 9 * (1 - ease(u / .9)) + 10 * (1 - out))
        small, rule = np.zeros_like(big), np.zeros_like(big)
        if s.small:
            small = s.line(s.small, s.gap2 * s.cap / (300 * k * o.scale) + 10 * k * drift, s.sub_base, 1, [smooth((u - 1 - i * .13) / .5) for i in range(len(s.small))])
            small = s.blur(small, 7 * (1 - ease(u - 1)) + 6 * (1 - out))
            g = ease((u - .75) / 1.3)
            if g > 0:
                r0 = s.width(s.small, s.gap2) / 2 + 110 * k
                d = np.abs(s.xx - s.W / 2)
                rule = np.clip(np.minimum(d - r0, r0 + 640 * k * g - d) + .5, 0, 1) * np.clip(2 * k - np.abs(s.yy - (s.sub_base - s.cap * .175)) + .5, 0, 1) * np.clip((r0 + 660 * k - d) / (420 * k), 0, 1) * .8
        flash = np.exp(-max(u, 0) / .55) * smooth((u + .05) / .08)
        streak = np.exp(-((s.yy - (s.base - s.cap / 2)) / ((5 + 10 * flash) * k)) ** 2) * np.exp(-((s.xx - s.W / 2) / ((500 + 1300 * ease(u / .5)) * k)) ** 2) * flash * .75
        both = np.maximum(big, small)
        shade = np.clip(s.blur(both, 14) * .45 + s.blur(both, 70) * 1.25, 0, .62) * s.edge * o.shade
        glow = np.clip(s.blur(big, 26) * (.2 + flash) + s.blur(big, 80) * (.22 + 1.2 * flash) + s.blur(small, 18) * .3, 0, .85) * s.edge
        A, C = np.zeros((s.h, s.W), "f4"), np.zeros((s.h, s.W, 3), "f4")
        for a, col in ((shade, np.zeros(3, "f4")), (glow, s.accent), (streak, s.warm), (np.maximum(small, rule), s.accent), (big * .97, s.warm)):
            a = np.clip(a * out, 0, 1)
            C = C * (1 - a[..., None]) + col * a[..., None]
            A = A * (1 - a) + a
        A[A < 1 / 2048] = 0
        return np.dstack([np.clip(np.where(A[..., None] > 0, C / np.maximum(A, 1e-6)[..., None], 0), 0, 1), A])


CODEC = ["-c:v", "prores_ks", "-profile:v", "4444", "-alpha_bits", "16", "-vendor", "apl0", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]


def write(o, i0, i1, path):
    """Frames i0..i1 into one file, straight from memory."""
    t = Title(o)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba64le", "-s", "%dx%d" % (t.W, t.H), "-r", str(o.fps), "-i", "-",
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuva444p10le", *CODEC, "-threads", "4", path], stdin=subprocess.PIPE)
    f = np.zeros((t.H, t.W, 4), "<u2")
    for i in range(i0, i1):
        f[t.y0:t.y0 + t.h] = (t.frame(i / o.fps) * 65535 + .5).astype("<u2")
        p.stdin.write(f.data)
    p.stdin.close()
    return p.wait()


def empty(o, n, path):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black@0:s=%s:r=%s,format=yuva444p10le" % (o.size, o.fps), "-frames:v", str(n), *CODEC, path], check=True)


def make(o):
    total = round(o.length * o.fps)
    a, b = max(0, int((o.at - .06) * o.fps)), min(total, int((o.at + o.hold + 1.45) * o.fps) + 1)
    if b <= a:
        sys.exit("ERROR --at lies after the end (--length).")
    jobs = min(o.jobs, b - a)
    cut = [a + (b - a) * i // jobs for i in range(jobs + 1)]
    with tempfile.TemporaryDirectory(dir=Path(o.out).resolve().parent) as d:
        parts = [("a.mov", 0, a)] + [("t%02d.mov" % i, cut[i], cut[i + 1]) for i in range(jobs)] + [("z.mov", b, total)]
        parts = [p for p in parts if p[2] > p[1]]

        def one(p):
            path = os.path.join(d, p[0])
            if p[0] in ("a.mov", "z.mov"):
                empty(o, p[2] - p[1], path)
            else:
                subprocess.run([sys.executable, __file__, "part", *sys.argv[2:], "--range", str(p[1]), str(p[2]), "--part", path], check=True)
        with ThreadPoolExecutor(len(parts)) as ex:
            list(ex.map(one, parts))
        lst = os.path.join(d, "l.txt")
        Path(lst).write_text("".join("file '%s'\n" % p[0] for p in parts))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-tag:v", "ap4h", o.out], check=True)
    n = int(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", o.out], capture_output=True, text=True).stdout.strip().strip(","))
    if n != total:
        sys.exit("ERROR The file has %d frames instead of %d" % (n, total))
    print('{"file": "%s", "frames": %d, "title_from": %.2f, "title_to": %.2f, "mb": %d}' % (Path(o.out).as_posix(), n, a / o.fps, b / o.fps, os.path.getsize(o.out) / 1e6))


def still(o):
    t = Title(o)
    bg = np.full((t.H, t.W, 3), .25, "f4")
    if o.over:
        bg = cv2.resize(cv2.cvtColor(cv2.imread(o.over, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB), (t.W, t.H)).astype("f4") / 255
    tiles = []
    for u in (.1, .4, 1.3, o.hold * .7):
        x, f = bg.copy(), t.frame(o.at + u)
        q = x[t.y0:t.y0 + t.h]
        q[:] = q * (1 - f[..., 3:]) + f[..., :3] * f[..., 3:]
        tiles.append(cv2.resize(x, (t.W * 960 // max(t.W, t.H), t.H * 960 // max(t.W, t.H)), interpolation=cv2.INTER_AREA))
    im = np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])])
    cv2.imwrite(o.out, cv2.cvtColor((im * 255).astype("u1"), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
    print('{"file": "%s"}' % Path(o.out).as_posix())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=("still", "make", "part"))
    p.add_argument("text")
    p.add_argument("--sub", default="")
    p.add_argument("--at", type=float, default=0.1)
    p.add_argument("--hold", type=float, default=6)
    p.add_argument("--length", type=float, default=10, help="length of the film in seconds")
    p.add_argument("--size", default="3840x2160")
    p.add_argument("--fps", type=float, default=60)
    p.add_argument("--y", type=float, default=.69, help="height of the title in the picture, 0 top, 1 bottom. Put it on a calm, dark part")
    p.add_argument("--scale", type=float, default=1)
    p.add_argument("--color", default="FFF4E3")
    p.add_argument("--accent", default="FFBD6B")
    p.add_argument("--weight", type=int, default=300)
    p.add_argument("--shade", type=float, default=1, help="dark halo behind the letters, 0 to 1.5")
    p.add_argument("--font")
    p.add_argument("--jobs", type=int, default=6)
    p.add_argument("--over", help="still: picture to put it on")
    p.add_argument("--out", required=True)
    p.add_argument("--range", type=int, nargs=2, help=argparse.SUPPRESS)
    p.add_argument("--part", help=argparse.SUPPRESS)
    o = p.parse_args()
    if o.what == "part":
        sys.exit(write(o, *o.range, o.part))
    (make if o.what == "make" else still)(o)


if __name__ == "__main__":
    main()
