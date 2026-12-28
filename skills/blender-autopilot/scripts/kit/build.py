"""Procedural hard-surface kit: tileable textures, layered materials, and a fast mesh builder with automatic UVs.

    import build
    build.library()                                   # textures and materials M_* (about 15 s once, then saved in the .blend)
    b = build.Mesh(seed=7)
    b.box(0, 0, 0, 30, 24, 120, "M_Facade", taper=.85)      # centre x, y, bottom z, size x, y, top z
    b.truss((0, 0, 120), (0, 0, 150), 4, 4, 5, .3, "M_DarkMetal")
    b.finish("SM_Tower", "ASSET_Tower", bevel=.05)

Units are metres. Everything is one mesh per asset, UVs are box-projected at real size, each part gets a random "rnd" value
that the materials use, so no two panels look the same.
"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector

pi = math.pi

# ---------- textures (tileable, numpy) ----------
def noise(n, beta, seed, ax=1, ay=1):
    r = np.random.default_rng(seed)
    f = np.fft.fftfreq(n) * n
    d = np.sqrt((f[None, :] * ax) ** 2 + (f[:, None] * ay) ** 2); d[0, 0] = 1
    s = np.fft.fft2(r.standard_normal((n, n))) / d ** beta; s[0, 0] = 0
    o = np.real(np.fft.ifft2(s)); o /= o.std()
    return np.clip(o * .2 + .5, 0, 1).astype(np.float32)

def image(name, rgb, data):
    old = bpy.data.images.get(name)
    if old: bpy.data.images.remove(old)
    n = rgb.shape[0]
    im = bpy.data.images.new(name, n, n, alpha=False)
    if data: im.colorspace_settings.name = 'Non-Color'
    px = np.ones((n, n, 4), np.float32); px[..., :3] = np.clip(rgb, 0, 1)
    im.pixels.foreach_set(px.ravel()); im.update(); im.pack()
    im.use_fake_user = True

def texset(name, alb, rough, emit, metal, h, strength):
    if alb.ndim == 2: alb = np.repeat(alb[..., None], 3, 2)
    image("T_%s_Color" % name, alb, False)
    image("T_%s_REM" % name, np.dstack([rough, emit, metal]), True)
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    l = np.sqrt(dx * dx + dy * dy + 1)
    image("T_%s_Normal" % name, np.dstack([-dx / l * .5 + .5, -dy / l * .5 + .5, 1 / l * .5 + .5]), True)

def rects(n, mn, rng, stop=.12):
    out = []; st = [(0, 0, n, n, 0)]
    while st:
        x0, y0, x1, y1, d = st.pop(); w, h = x1 - x0, y1 - y0
        if (w < mn * 2 and h < mn * 2) or (d > 4 and rng.random() < stop):
            out.append((x0, y0, x1, y1)); continue
        c = rng.uniform(.3, .7)
        if (w > h * rng.uniform(.6, 1.2) and w >= mn * 2) or h < mn * 2:
            m = x0 + int(w * c); st += [(x0, y0, m, y1, d + 1), (m, y0, x1, y1, d + 1)]
        else:
            m = y0 + int(h * c); st += [(x0, y0, x1, m, d + 1), (x0, m, x1, y1, d + 1)]
    return out

def tex_panel(name, n, mn, seed, var, wear, vents):
    rng = random.Random(seed)
    alb = np.full((n, n), .5, np.float32); h = np.ones((n, n), np.float32); ro = np.full((n, n), .5, np.float32)
    edge = np.zeros((n, n), np.float32)
    for x0, y0, x1, y1 in rects(n, mn, rng):
        v = rng.uniform(-var, var)
        alb[y0:y1, x0:x1] += v; ro[y0:y1, x0:x1] += rng.uniform(-.12, .12); h[y0:y1, x0:x1] = rng.uniform(.75, 1)
        e = 7; edge[y0:y0 + e, x0:x1] = edge[y1 - e:y1, x0:x1] = 1; edge[y0:y1, x0:x0 + e] = edge[y0:y1, x1 - e:x1] = 1
        g = 2
        for s in ((slice(y0, y0 + g), slice(x0, x1)), (slice(y0, y1), slice(x0, x0 + g))):
            h[s] = 0; alb[s] = .12
        if rng.random() < vents and x1 - x0 > 40 and y1 - y0 > 40:
            a, b, c, d = x0 + 12, y0 + 12, x1 - 12, y1 - 12
            for yy in range(b, d - 5, 10): h[yy:yy + 5, a:c] = .2; alb[yy:yy + 5, a:c] *= .45
        elif rng.random() < .3 and x1 - x0 > 30 and y1 - y0 > 30:
            for bx, by in ((x0 + 9, y0 + 9), (x1 - 13, y0 + 9), (x0 + 9, y1 - 13), (x1 - 13, y1 - 13)):
                h[by:by + 4, bx:bx + 4] = 1.3
    fine = noise(n, 1.0, seed + 1); streak = noise(n, 1.1, seed + 2, 1, 14); big = noise(n, 1.8, seed + 3)
    alb *= .72 + .3 * streak + .25 * big
    w = np.clip((edge * .35 + fine - .92) * 6, 0, 1) * wear
    alb = alb * (1 - w) + .8 * w
    ro = np.clip(ro + (fine - .5) * .4 + (.5 - streak) * .3 - w * .2, .15, 1)
    texset(name, alb, ro, np.zeros_like(alb), np.clip(.4 + w, 0, 1), h + fine * .06, 1.6)

def tex_facade(n=2048, seed=5):
    rng = random.Random(seed)
    alb = np.full((n, n), .42, np.float32); h = np.ones((n, n), np.float32)
    ro = np.full((n, n), .6, np.float32); em = np.zeros((n, n), np.float32); me = np.full((n, n), .3, np.float32)
    F, C = 8, 16; fh, cw = n // F, n // C
    for j in range(F):
        y = j * fh; h[y:y + 26, :] = 1.25; alb[y:y + 26] = .5; alb[y:y + 4] = .15
        for i in range(C):
            x = i * cw
            if rng.random() < .16:
                alb[y + 30:y + fh, x + 4:x + cw - 4] = rng.uniform(.3, .5); h[y + 30:y + fh, x + 4:x + cw - 4] = .9
                if rng.random() < .5:
                    for k in range(y + 50, y + fh - 30, 16): h[k:k + 8, x + 16:x + cw - 16] = .5; alb[k:k + 8, x + 16:x + cw - 16] = .16
                continue
            s = (slice(y + 66, y + fh - 26), slice(x + 12, x + cw - 12))
            h[s] = .3; alb[s] = rng.uniform(.04, .12); ro[s] = .12; me[s] = 0
            if rng.random() < .045: em[s] = rng.uniform(.35, 1); 
            m = x + cw // 2; h[y + 66:y + fh - 26, m - 3:m + 3] = .9; em[y + 66:y + fh - 26, m - 3:m + 3] = 0
        if j % 4 == 0: h[y + 30:y + 56] = .6
    for i in range(0, C, 4): h[:, i * cw:i * cw + 14] = 1.4; alb[:, i * cw:i * cw + 14] = .36; em[:, i * cw:i * cw + 14] = 0
    fine = noise(n, 1, 21); st = noise(n, 1.1, 22, 1, 14)
    alb *= .6 + .7 * st; ro = np.clip(ro + (fine - .5) * .35, .06, 1)
    texset("Facade", alb, ro, em, me, h, 1.8)

def tex_concrete(n=2048):
    fine = noise(n, .8, 31); big = noise(n, 1.7, 32); st = noise(n, 1.15, 33, 1, 18); pit = noise(n, .45, 34)
    a = .40 + .10 * (big - .5) + .10 * (fine - .5); a *= .68 + .5 * st
    h = 1 + fine * .12
    q = n // 4
    for i in range(4):
        for s in ((slice(i * q, i * q + 4), slice(None)), (slice(None), slice(i * q, i * q + 4))): a[s] *= .5; h[s] = .7
        for j in range(4):
            for ox, oy in ((60, 60), (q - 70, 60), (60, q - 70), (q - 70, q - 70)):
                s = (slice(j * q + oy, j * q + oy + 9), slice(i * q + ox, i * q + ox + 9)); a[s] *= .4; h[s] = .6
    p = pit > .97; a[p] *= .6; h[p] -= .2
    rgb = np.dstack([a * 1.01, a, a * .98])
    texset("Concrete", rgb, np.clip(.82 + (fine - .5) * .3, 0, 1), np.zeros_like(a), np.zeros_like(a), h, 1.6)

def textures():
    tex_panel("Panel", 2048, 150, 11, .07, .35, .1)
    tex_panel("Hull", 2048, 110, 17, .07, .8, .06)
    tex_panel("Clean", 2048, 330, 29, .012, .12, .02)
    tex_facade(); tex_concrete()

# ---------- materials ----------
def mat(name, tex=None, tint=(1, 1, 1), gain=1., rough=1., metal=None, tile=16., emit=0., emitcol=(1, .62, .28),
        var=.35, grime=.5, nstr=1., gscale=.05, coat=0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m['tile'] = float(tile); m.use_fake_user = True
    nt = m.node_tree; N = nt.nodes; L = nt.links; N.clear()
    out = N.new('ShaderNodeOutputMaterial'); out.location = (900, 0)
    b = N.new('ShaderNodeBsdfPrincipled'); b.location = (600, 0); L.new(b.outputs[0], out.inputs[0])
    b.inputs['Coat Weight'].default_value = coat
    col = tuple(c * gain for c in tint) + (1,)
    m.diffuse_color = tuple(min(1, c * .5) for c in col[:3]) + (1,)
    if not tex:
        b.inputs['Base Color'].default_value = col; b.inputs['Roughness'].default_value = rough
        b.inputs['Metallic'].default_value = metal or 0
        if emit:
            b.inputs['Emission Color'].default_value = (*emitcol, 1); b.inputs['Emission Strength'].default_value = emit
        return m
    def img(s, y):
        t = N.new('ShaderNodeTexImage'); t.image = bpy.data.images["T_%s_%s" % (tex, s)]; t.location = (-700, y); return t
    def mul(a, bb, y, x=0):
        k = N.new('ShaderNodeMix'); k.data_type = 'RGBA'; k.blend_type = 'MULTIPLY'; k.inputs[0].default_value = 1; k.location = (x, y)
        for s, i in ((a, 6), (bb, 7)):
            if isinstance(s, tuple): k.inputs[i].default_value = s
            else: L.new(s, k.inputs[i])
        return k.outputs[2]
    c = img("Color", 300); r = img("REM", 0); nm = img("Normal", -300)
    x = mul(c.outputs[0], col, 300, -350)
    at = N.new('ShaderNodeAttribute'); at.attribute_name = "rnd"; at.location = (-700, 600)
    mr = N.new('ShaderNodeMapRange'); mr.location = (-350, 600); mr.inputs['To Min'].default_value = 1 - var; mr.inputs['To Max'].default_value = 1 + var
    L.new(at.outputs['Fac'], mr.inputs['Value']); x = mul(x, mr.outputs[0], 300, -100)
    # large scale vertical grime in object space breaks tiling
    tc = N.new('ShaderNodeTexCoord'); tc.location = (-1100, 900)
    mp = N.new('ShaderNodeMapping'); mp.location = (-900, 900); mp.inputs['Scale'].default_value = (gscale, gscale, gscale * .18)
    ns = N.new('ShaderNodeTexNoise'); ns.location = (-700, 900); ns.inputs['Detail'].default_value = 6; ns.inputs['Scale'].default_value = 1
    g = N.new('ShaderNodeMapRange'); g.location = (-350, 900); g.inputs['From Min'].default_value = .35; g.inputs['From Max'].default_value = .62
    g.inputs['To Min'].default_value = 1 - grime; g.inputs['To Max'].default_value = 1
    L.new(tc.outputs['Object'], mp.inputs[0]); L.new(mp.outputs[0], ns.inputs['Vector']); L.new(ns.outputs[0], g.inputs['Value'])
    x = mul(x, g.outputs[0], 300, 150); L.new(x, b.inputs['Base Color'])
    sp = N.new('ShaderNodeSeparateColor'); sp.location = (-350, 0); L.new(r.outputs[0], sp.inputs[0])
    k = N.new('ShaderNodeMath'); k.operation = 'MULTIPLY'; k.use_clamp = True; k.inputs[1].default_value = rough; k.location = (100, 50)
    L.new(sp.outputs[0], k.inputs[0]); L.new(k.outputs[0], b.inputs['Roughness'])
    if metal is None: L.new(sp.outputs[2], b.inputs['Metallic'])
    else: b.inputs['Metallic'].default_value = metal
    nn = N.new('ShaderNodeNormalMap'); nn.location = (-350, -300); nn.inputs['Strength'].default_value = nstr
    L.new(nm.outputs[0], nn.inputs['Color']); L.new(nn.outputs[0], b.inputs['Normal'])
    if emit:
        e = N.new('ShaderNodeMath'); e.operation = 'MULTIPLY'; e.inputs[1].default_value = emit; e.location = (100, -150)
        e2 = N.new('ShaderNodeMath'); e2.operation = 'MULTIPLY'; e2.location = (300, -150)
        L.new(sp.outputs[1], e.inputs[0]); L.new(e.outputs[0], e2.inputs[0]); L.new(at.outputs['Fac'], e2.inputs[1])
        L.new(e2.outputs[0], b.inputs['Emission Strength']); b.inputs['Emission Color'].default_value = (*emitcol, 1)
    return m

def flame_mat():
    m = bpy.data.materials.get("M_ThrustGlow") or bpy.data.materials.new("M_ThrustGlow")
    m.use_fake_user = True; m['tile'] = 1.
    N = m.node_tree.nodes; L = m.node_tree.links; N.clear()
    o = N.new('ShaderNodeOutputMaterial'); o.location = (600, 0)
    mx = N.new('ShaderNodeMixShader'); mx.location = (400, 0)
    tr = N.new('ShaderNodeBsdfTransparent'); tr.location = (200, 0)
    em = N.new('ShaderNodeEmission'); em.location = (200, -120); em.inputs[0].default_value = (1, .55, .22, 1); em.inputs[1].default_value = 6
    at = N.new('ShaderNodeAttribute'); at.attribute_name = "glow"; at.location = (-400, 0)
    pw = N.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 2.2; pw.location = (-200, 0)
    lw = N.new('ShaderNodeLayerWeight'); lw.location = (-400, 200)
    iv = N.new('ShaderNodeMath'); iv.operation = 'SUBTRACT'; iv.inputs[0].default_value = 1; iv.location = (-200, 200)
    ml = N.new('ShaderNodeMath'); ml.operation = 'MULTIPLY'; ml.location = (0, 100)
    ga = N.new('ShaderNodeMath'); ga.operation = 'MULTIPLY'; ga.inputs[1].default_value = .55; ga.location = (100, 200)
    L.new(at.outputs['Fac'], pw.inputs[0]); L.new(lw.outputs['Facing'], iv.inputs[1]); L.new(pw.outputs[0], ml.inputs[0]); L.new(iv.outputs[0], ml.inputs[1])
    L.new(ml.outputs[0], ga.inputs[0]); L.new(ga.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], o.inputs[0])
    m.surface_render_method = 'BLENDED'

def library(textures_too=True):
    """Ready materials. Change or add with mat(). Real things are matt, dirty and uneven: keep grime above .3 and metal low."""
    if textures_too and not bpy.data.images.get("T_Concrete_Color"): textures()
    mat("M_Panel", "Panel", (.68, .74, .84), 1.7, 1, .15, 30, var=.3, grime=.4, gscale=.03)
    mat("M_PanelDark", "Panel", (.62, .68, .8), .85, 1, .15, 24, var=.35, grime=.4, gscale=.03)
    mat("M_Facade", "Facade", (.74, .8, .92), 1.7, 1, .1, 22, emit=3, var=.25, grime=.4, gscale=.03)
    mat("M_DarkMetal", "Panel", (.55, .59, .68), .5, .9, .4, 12, var=.4)
    mat("M_Concrete", "Concrete", (.97, .99, 1.03), 1.75, 1, 0, 12, var=.1, grime=.35)
    mat("M_ConcreteDark", "Concrete", (.85, .9, 1), .85, 1, 0, 12, var=.15)
    mat("M_Paint", "Hull", (.82, .82, .80), .95, 1.25, .05, 3.2, var=.22, grime=.55, gscale=.8, nstr=.8)
    mat("M_PaintB", "Hull", (.64, .68, .72), .62, 1.25, .08, 2.6, var=.28, grime=.55, gscale=.8, nstr=.8)
    mat("M_PaintAccent", "Hull", (.62, .20, .09), .8, 1.25, .05, 3.2, var=.2, grime=.55, gscale=.8)
    mat("M_HullDark", "Hull", (.55, .57, .6), .16, 1.2, .2, 2.0, var=.45, grime=.4, gscale=.9)
    mat("M_Gunmetal", "Hull", (.7, .68, .66), .28, .95, .7, 1.8, var=.4, grime=.5, gscale=.9)
    mat("M_Clean", "Clean", (.86, .93, 1), 1.5, .5, .35, 8, var=.05, grime=.2, gscale=.3, coat=.4, nstr=.3)
    mat("M_Steel", None, (.45, .43, .42), 1, .28, 1, 1)
    mat("M_Glass", None, (.015, .02, .028), 1, .06, 0, 1, coat=1)
    mat("M_LightRed", None, (1, .05, .02), 1, .5, 0, 1, 9, (1, .05, .02))
    mat("M_LightWarm", None, (1, .7, .4), 1, .5, 0, 1, 7, (1, .55, .2))
    mat("M_LightCool", None, (.6, .85, 1), 1, .5, 0, 1, 10, (.55, .85, 1))
    mat("M_EngineHot", None, (.2, .08, .03), 1, .6, 0, 1, 5, (1, .42, .14))
    flame_mat()

# ---------- mesh builder ----------
class Mesh:
    def __init__(s, seed=1): s.v = []; s.f = []; s.m = []; s.r = []; s.sm = []; s.mats = []; s.g = []; s.R = random.Random(seed)
    def add(s, vs, fs, mt, smooth=False, glow=None):
        o = len(s.v); s.v += [tuple(p) for p in vs]; s.g += glow or [0] * len(vs)
        if mt not in s.mats: s.mats.append(mt)
        k = s.mats.index(mt); r = s.R.random()
        for i, f in enumerate(fs):
            s.f.append([o + a for a in f]); s.m.append(k); s.r.append(r)
            s.sm.append(smooth[i] if isinstance(smooth, list) else smooth)
    BF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    def box(s, cx, cy, z0, sx, sy, z1, mt, taper=1, tapery=None, rz=0):
        ty = taper if tapery is None else tapery; c, n = math.cos(rz), math.sin(rz); vs = []
        for z, tx, tt in ((z0, 1, 1), (z1, taper, ty)):
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                x, y = a * sx / 2 * tx, b * sy / 2 * tt; vs.append((cx + x * c - y * n, cy + x * n + y * c, z))
        s.add(vs, s.BF, mt)
    def beam(s, p0, p1, w, h, mt, w1=None, h1=None, up=(0, 0, 1)):
        p0, p1 = Vector(p0), Vector(p1); d = (p1 - p0).normalized(); u = Vector(up)
        if abs(d.dot(u)) > .98: u = Vector((0, 1, 0))
        x = d.cross(u).normalized(); y = x.cross(d); vs = []
        for p, a, b in ((p0, w, h), (p1, w1 or w, h1 or h)):
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)): vs.append(p + x * i * a / 2 + y * j * b / 2)
        s.add(vs, s.BF, mt)
    def loft(s, rings, mt, smooth=False, cap=True, glow=None):
        n = len(rings[0]); vs = [p for r in rings for p in r]; fs = []
        for i in range(len(rings) - 1):
            for j in range(n): k = (j + 1) % n; fs.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
        sm = [smooth] * len(fs)
        if cap: fs += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]; sm += [False, False]
        s.add(vs, fs, mt, sm, glow)
    def ring(s, c, d, r, n, ph=0):
        d = Vector(d).normalized(); u = Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((0, 1, 0))
        x = d.cross(u).normalized(); y = x.cross(d); c = Vector(c)
        return [c + x * math.cos(2 * pi * i / n + ph) * r + y * math.sin(2 * pi * i / n + ph) * r for i in range(n)]
    def cyl(s, p0, p1, r, mt, r1=None, n=12, smooth=True):
        d = Vector(p1) - Vector(p0); s.loft([s.ring(p0, d, r, n), s.ring(p1, d, r if r1 is None else r1, n)], mt, smooth)
    def lathe(s, p, d, prof, mt, n=24):
        d = Vector(d).normalized(); s.loft([s.ring(Vector(p) + d * t, d, max(r, .001), n) for t, r in prof], mt, True)
    def prism(s, poly, axis, a, b, mt):  # poly 2D extruded along axis 'x','y','z'
        f = {'x': lambda p, t: (t, p[0], p[1]), 'y': lambda p, t: (p[0], t, p[1]), 'z': lambda p, t: (p[0], p[1], t)}[axis]
        s.loft([[f(p, a) for p in poly], [f(p, b) for p in poly]], mt)
    def truss(s, p0, p1, w, h, bay, t, mt, up=(0, 0, 1)):
        p0, p1 = Vector(p0), Vector(p1); D = p1 - p0; L = D.length; d = D / L; u = Vector(up)
        if abs(d.dot(u)) > .98: u = Vector((0, 1, 0))
        x = d.cross(u).normalized() * w / 2; y = x.normalized().cross(d) * h / 2; C = [-x - y, x - y, x + y, y - x]
        for c in C: s.beam(p0 + c, p1 + c, t, t, mt)
        n = max(1, round(L / bay))
        for i in range(n + 1):
            q = p0 + D * i / n
            for j in range(4):
                a, b = C[j], C[(j + 1) % 4]; s.beam(q + a, q + b, t * .7, t * .7, mt)
                if i < n:
                    if i % 2: a, b = b, a
                    s.beam(q + a, q + D / n + b, t * .55, t * .55, mt)
    def flame(s, p, d, r, l, spread=1.6):
        d = Vector(d).normalized(); K = 7; rs = []; g = []
        for i in range(K):
            t = i / (K - 1); rs.append(s.ring(Vector(p) + d * l * t, d, r * (1 + (spread - 1) * t), 20)); g += [1 - t] * 20
        s.loft(rs, "M_ThrustGlow", True, False, g)
    def lamp(s, x, y, z, r=1, mt="M_LightRed"): s.box(x, y, z, r, r, z + r, mt)
    def finish(s, name, coll, loc=(0, 0, 0), bevel=0, parent=None):
        old = bpy.data.objects.get(name)
        if old:
            om = old.data; bpy.data.objects.remove(old)
            if om and om.users == 0: bpy.data.meshes.remove(om)
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f)
        for m in s.mats: me.materials.append(bpy.data.materials[m])
        me.polygons.foreach_set('material_index', s.m); me.polygons.foreach_set('use_smooth', s.sm)
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        me.attributes.new("rnd", 'FLOAT', 'FACE').data.foreach_set('value', s.r)
        if any(s.g): me.attributes.new("glow", 'FLOAT', 'POINT').data.foreach_set('value', [float(a) for a in s.g])
        nl = len(me.loops); np_ = len(me.polygons)
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        vi = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', vi)
        no = np.empty(np_ * 3, np.float32); me.polygons.foreach_get('normal', no); no = np.abs(no.reshape(-1, 3))
        tot = np.empty(np_, np.int32); me.polygons.foreach_get('loop_total', tot); pid = np.repeat(np.arange(np_), tot)
        P = co[vi]; A = no[pid]; ti = np.array([float(bpy.data.materials[m].get('tile', 4)) for m in s.mats], np.float32)[np.array(s.m)][pid]
        off = np.floor(np.array(s.r) * 997) % 8 / 8; off = off[pid]
        z = (A[:, 2] > A[:, 0]) & (A[:, 2] > A[:, 1]); xx = (A[:, 0] >= A[:, 1]) & ~z
        u = np.where(xx, P[:, 1], P[:, 0]) / ti + off; v = np.where(z, P[:, 1], P[:, 2]) / ti + off
        uv = me.uv_layers.new(name="UVMap"); uv.data.foreach_set('uv', np.stack([u, v], 1).astype(np.float32).ravel())
        me.update(); me.validate()
        o = bpy.data.objects.new(name, me); o.location = loc
        c = bpy.data.collections.get(coll)
        if not c: c = bpy.data.collections.new(coll); bpy.context.scene.collection.children.link(c)
        c.objects.link(o); c.instance_offset = loc if not parent else c.instance_offset
        if parent: o.parent = parent; o.location = (0, 0, 0)
        if bevel:
            b = o.modifiers.new("Bevel", 'BEVEL'); b.width = bevel; b.segments = 2; b.limit_method = 'ANGLE'; b.angle_limit = .7
        return o

# ---------- hard-surface detail: armour plates, small parts, hulls, nozzles ----------
SP_, SB_, SD_, GM_ = "M_Paint", "M_PaintB", "M_HullDark", "M_Gunmetal"
def quads(rings):
    n = len(rings[0]); return [[Vector(rings[i][j]), Vector(rings[i][(j + 1) % n]), Vector(rings[i + 1][(j + 1) % n]), Vector(rings[i + 1][j])] for i in range(len(rings) - 1) for j in range(n)]
def point_on(q, u, v): return (q[0] * (1 - u) + q[1] * u) * (1 - v) + (q[3] * (1 - u) + q[2] * u) * v
def normal(q, c):
    n = (q[1] - q[0]).cross(q[3] - q[0]) + (q[2] - q[1]).cross(q[3] - q[2])
    if n.length < 1e-6: return Vector((0, 0, 1))
    n.normalize(); m = point_on(q, .5, .5); return n if n.dot(m - c) > 0 else -n
def plate(b, q, n, h, mt, inset=.03):
    """raised plate on quad q with chamfered rim"""
    c = sum(q, Vector()) / 4; top = [p + (c - p).normalized() * min(inset, (c - p).length * .3) + n * h for p in q]; b.add([p - n * .04 for p in q] + top, b.BF, mt)
def panels(b, q, n, size, mts, h=.05, gap=.025):
    """split a face into irregular armour plates with real gaps"""
    U = ((q[1] - q[0]).length + (q[2] - q[3]).length) / 2; V = ((q[3] - q[0]).length + (q[2] - q[1]).length) / 2
    if U < .15 or V < .15: return
    def cuts(L):
        k = max(1, round(L / size)); c = [0] + [min(.97, max(.03, (i + b.R.uniform(-.28, .28)) / k)) for i in range(1, k)] + [1]; return c
    for v0, v1 in (lambda c: list(zip(c, c[1:])))(cuts(V)):
        cu = cuts(U)
        for u0, u1 in zip(cu, cu[1:]):
            gu, gv = gap / U, gap / V
            if u1 - u0 < 3 * gu or v1 - v0 < 3 * gv: continue
            s = [point_on(q, u0 + gu, v0 + gv), point_on(q, u1 - gu, v0 + gv), point_on(q, u1 - gu, v1 - gv), point_on(q, u0 + gu, v1 - gv)]; plate(b, s, n, h * b.R.choice([.5, .8, 1, 1, 1.35]), b.R.choice(mts))
def scatter(b, qs, c, n, big=1., mts=(SD_, GM_, SD_, SB_)):
    """small hatches, pipes, vents and boxes on faces, area weighted"""
    ar = [((q[1] - q[0]).cross(q[3] - q[0])).length + 1e-6 for q in qs]
    for q in b.R.choices(qs, ar, k=n):
        nn = normal(q, c(q) if callable(c) else c); u, v = b.R.uniform(.08, .92), b.R.uniform(.08, .92); p = point_on(q, u, v); d = (point_on(q, u, min(1, v + .05)) - point_on(q, u, max(0, v - .05)))
        if d.length < 1e-6: continue
        d.normalize(); k = b.R.random()
        if k < .45: l, w, h = b.R.uniform(.12, .5), b.R.uniform(.1, .35), b.R.uniform(.05, .16)
        elif k < .75: l, w, h = b.R.uniform(.7, 2.0), b.R.uniform(.05, .1), b.R.uniform(.06, .12)
        else:
            for i in range(4): e = p + d * (i * .11 * big); b.beam(e + nn * .05, e + nn * .05 + d * .05 * big, b.R.uniform(.35, .6) * big, .1 * big, SD_, up=nn)
            continue
        l *= big; w *= big; h *= big; b.beam(p - d * l / 2 + nn * h / 2, p + d * l / 2 + nn * h / 2, w, h * 1.3, b.R.choice(mts), up=nn)
def octagon(y, w, zt, zb, ct=.5, cb=.6, x=0): return [Vector((x + a, y, z)) for a, z in ((w, zb + cb), (w, zt - ct), (w - ct * 1.1, zt), (-w + ct * 1.1, zt), (-w, zt - ct), (-w, zb + cb), (-w + cb, zb), (w - cb, zb))]
def hull(b, rings, mts, size, det, big=1., skip=(), base=SD_):
    b.loft([[tuple(p) for p in r] for r in rings], base); qs = quads(rings); n = len(rings[0]); out = []
    for i, q in enumerate(qs):
        if (i // n, i % n) in skip: continue
        c = (sum(rings[i // n], Vector()) + sum(rings[i // n + 1], Vector())) / (2 * n); panels(b, q, normal(q, c), size, mts); out.append(q)
    cen = sum((sum(r, Vector()) for r in rings), Vector()) / (n * len(rings)); scatter(b, out, lambda q: Vector((cen.x, point_on(q, .5, .5).y, cen.z)), det, big)
def nozzle(b, c, d, w, h, L=.9, vanes=5):
    """rectangular vectoring nozzle, glow sits deep behind vanes"""
    c, d = Vector(c), Vector(d).normalized(); up = Vector((0, 0, 1)) if abs(d.z) < .8 else Vector((0, 1, 0)); x = d.cross(up).normalized(); y = x.cross(d)
    for s in (-1, 1):
        b.beam(c + y * s * h / 2, c + y * s * (h / 2 - .06) + d * L, w + .16, .12, GM_, w * .9, .09, up=y); b.beam(c + x * s * w / 2, c + x * s * (w / 2 - .06) + d * L, .12, h + .16, GM_, .09, h * .9, up=y)
        for k in (.25, .6): b.beam(c + y * s * (h / 2 + .05) + d * L * k, c + y * s * (h / 2 + .05) + d * L * (k + .08), w + .26, .08, SD_, up=y)
    b.beam(c - d * .1, c + d * .02, w * .98, h * .98, SD_, up=y); b.beam(c + d * .02, c + d * .05, w * .72, h * .55, "M_EngineHot", up=y)
    for i in range(vanes): t = (i / (vanes - 1) - .5) * h * .85; b.beam(c + y * t + d * .25, c + y * t + d * (L * .72), w * .95, .035, SD_, up=y)

def place(name, mesh, loc=(0, 0, 0), rot=(0, 0, 0), scale=1., coll="SHOT"):
    """Another copy of an asset that shares its mesh (cheap in memory). Bevel is copied from the original."""
    src = mesh if isinstance(mesh, bpy.types.Object) else bpy.data.objects[mesh]
    c = bpy.data.collections.get(coll)
    if not c: c = bpy.data.collections.new(coll); bpy.context.scene.collection.children.link(c)
    old = bpy.data.objects.get(name)
    if old: bpy.data.objects.remove(old)
    o = bpy.data.objects.new(name, src.data); c.objects.link(o)
    o.location = loc; o.rotation_euler = rot; o.scale = scale if hasattr(scale, '__len__') else (scale,) * 3
    for m in src.modifiers:
        if m.type == 'BEVEL':
            n = o.modifiers.new("Bevel", 'BEVEL'); n.width, n.segments, n.limit_method, n.angle_limit = m.width, m.segments, m.limit_method, m.angle_limit
    return o
