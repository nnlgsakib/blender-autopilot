"""CG over footage in one call. Builds node group AutopilotComp, replaces only that one. Blender 5.x compositor.

    import comp
    comp.build(haze=620)      # 620 m: distance at which 63 % of a thing is gone in the haze. None: clear air, no haze.

The haze colour is taken from the footage itself (heavily blurred), so CG always sinks into the right colour.
"""
import bpy

NAME = "AutopilotComp"


def build(clip=None, haze=None, low_height=14., low_gain=1.2, veil=.10, base_fade=None, soft=1.7, bloom=.5,
          light=(.01, .30, .38, 1.15), tint=(1., 1., 1.), saturation=1., air_blur=150, samples=24):
    """
    haze        metres, or None
    low_height  thicker haze near the ground: falls off with this height in metres, low_gain times stronger at z = 0
    veil        a little air in front of everything, 0 to .15. Lifts CG blacks to the blacks of the footage
    base_fade   (z0, z1): CG dissolves into the footage between these heights. Hides where buildings meet real streets
    soft        blur in pixels at 3840 wide, so CG is not sharper than the lens
    air_blur    pixels at 3840 wide: how far the haze colour is averaged. More (400) when a bright thing behind CG shines through
    light       (dark, bright, low, high): CG gets low..high times brighter where the blurred footage is dark..bright. None: off
    """
    s = bpy.context.scene
    clip = clip or s.active_clip
    if not clip:
        raise RuntimeError("No clip: call track.setup() or pass clip=.")
    s.render.film_transparent = True
    s.view_settings.view_transform = 'Standard'      # AgX or Filmic would change the footage
    s.view_settings.look, s.view_settings.exposure, s.view_settings.gamma = 'None', 0, 1
    if s.render.engine == 'BLENDER_EEVEE':
        s.eevee.taa_render_samples = samples
        s.eevee.clamp_surface_direct = s.eevee.clamp_surface_indirect = 3      # no sparkling pixels
    vl = s.view_layers[0]
    vl.use_pass_z = vl.use_pass_position = True
    old = bpy.data.node_groups.get(NAME)
    if old:
        bpy.data.node_groups.remove(old)
    g = bpy.data.node_groups.new(NAME, 'CompositorNodeTree')
    g.interface.new_socket(name="Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    s.compositing_node_group = g
    s.render.use_compositing = True
    # GPU compositing gives broken pictures now and then in the first frames of a run (seen in 5.3.1). CPU costs about 0.5 s per 4K frame.
    s.render.compositor_device = 'CPU'
    k = s.render.resolution_x * s.render.resolution_percentage / 100 / 3840
    count = [0]

    def N(kind, label=None, **props):
        n = g.nodes.new(kind)
        n.location = ((count[0] % 12) * 190 - 1100, -(count[0] // 12) * 280)
        count[0] += 1
        n.label = label or ""
        for a, b in props.items():
            setattr(n, a, b)
        return n

    def put(value, socket):
        if hasattr(value, 'node'):
            g.links.new(value, socket)
        else:
            socket.default_value = value

    def M(op, a, b=None, label=None):
        n = N('ShaderNodeMath', label, operation=op)
        put(a, n.inputs[0])
        if b is not None:
            put(b, n.inputs[1])
        return n.outputs[0]

    def mix(a, b, mode='MULTIPLY', label=None):
        n = N('ShaderNodeMix', label, data_type='RGBA', blend_type=mode)
        n.inputs[0].default_value = 1
        put(a, n.inputs[6])
        put(b, n.inputs[7])
        return n.outputs[2]

    def gray(v):
        n = N('CompositorNodeCombineColor')
        for i in range(3):
            put(v, n.inputs[i])
        return n.outputs[0]

    def remap(v, a, b, c=0., d=1., label=None):
        n = N('ShaderNodeMapRange', label)
        n.clamp = True
        for i, q in enumerate((v, a, b, c, d)):
            put(q, n.inputs[i])
        return n.outputs[0]

    def blur(v, px, label=None):
        n = N('CompositorNodeBlur', label)
        put(v, n.inputs[0])
        n.inputs['Size'].default_value = (px * k, px * k)
        return n.outputs[0]

    def grow(v, px):
        n = N('CompositorNodeDilateErode')
        put(v, n.inputs[0])
        n.inputs['Size'].default_value = px
        return n.outputs[0]

    plate = N('CompositorNodeMovieClip', "Footage")
    plate.clip = clip
    fit = N('CompositorNodeScale')
    put(plate.outputs[0], fit.inputs[0])
    fit.inputs['Type'].default_value = 'Render Size'
    P = fit.outputs[0]
    rl = N('CompositorNodeRLayers', "CG")
    alpha, depth = rl.outputs['Alpha'], rl.outputs['Depth']
    z = N('ShaderNodeSeparateXYZ')
    put(rl.outputs['Position'], z.inputs[0])
    # Edge pixels are half CG but carry the depth of the empty background: that draws dark outlines.
    # Empty pixels borrow depth and height from the CG next to them, solid pixels keep their own.
    px = max(1, round(3 * k))
    own = M('LESS_THAN', depth, 1e5)
    none = M('SUBTRACT', 1, own)
    pick = lambda mine, near: M('ADD', M('MULTIPLY', mine, own), M('MULTIPLY', near, none))
    far = M('MINIMUM', depth, 2e5)
    up = M('MAXIMUM', z.outputs[2], 0)
    dist, high = pick(far, grow(far, -px)), pick(up, grow(up, px))
    empty = M('GREATER_THAN', dist, 1e5)
    if haze:
        low = M('MULTIPLY', M('EXPONENT', M('DIVIDE', high, -low_height)), low_gain)
        tau = M('MULTIPLY', M('DIVIDE', dist, -haze), M('ADD', 1, low))
        T = M('MULTIPLY', M('EXPONENT', tau), 1 - veil, "CG that gets through the air")
        T = M('ADD', M('MULTIPLY', T, M('SUBTRACT', 1, empty)), M('MULTIPLY', empty, (1 - veil) * .65))
        T = blur(T, 1.6)
    else:
        T = 1 - veil
    A = alpha
    if base_fade:
        A = M('MULTIPLY', alpha, M('MAXIMUM', remap(high, *base_fade), empty), "Base fade")
    air = blur(P, air_blur, "Colour of the air")
    keep = M('MULTIPLY', T, M('DIVIDE', A, M('MAXIMUM', alpha, 1e-4)))        # CG colour is already multiplied by alpha
    if light:
        bw = N('CompositorNodeRGBToBW')
        put(air, bw.inputs[0])
        keep = M('MULTIPLY', keep, remap(bw.outputs[0], *light, label="Light from footage"))
    cg = blur(mix(rl.outputs['Image'], gray(keep)), soft, "Lens softness")
    fog = mix(air, gray(blur(M('MULTIPLY', M('SUBTRACT', 1, T), A), soft)), label="Haze in front of CG")
    o = mix(mix(mix(P, gray(M('SUBTRACT', 1, blur(A, soft)))), cg, 'ADD'), fog, 'ADD')
    if bloom:
        gl = N('CompositorNodeGlare', "Bloom")
        put(rl.outputs['Image'], gl.inputs[0])
        gl.inputs['Type'].default_value = 'Bloom'
        gl.inputs['Threshold'].default_value, gl.inputs['Strength'].default_value, gl.inputs['Size'].default_value = 1.2, bloom, .35
        o = mix(o, mix(gl.outputs['Glare'], (.6, .6, .6, 1)), 'ADD')
    if tuple(tint) != (1, 1, 1):
        o = mix(o, (*tint, 1), label="Tint")
    if saturation != 1:
        h = N('CompositorNodeHueSat')
        put(o, h.inputs[0])
        h.inputs['Saturation'].default_value = saturation
        o = h.outputs[0]
    out = N('NodeGroupOutput')
    put(o, out.inputs[0])
    return {"nodes": len(g.nodes), "scale": round(k, 3), "note": "Blur sizes fit resolution_percentage %d; call again after changing it" % s.render.resolution_percentage}


def sun(direction, strength=3.2, color=(1, .70, .47), angle=.02, sky=(.52, .47, .46), sky_strength=.42, name="Autopilot_Sun"):
    """Sun from `direction` (vector towards the sun, world space) and plain sky light. Read the direction off the shadows in the footage."""
    from mathutils import Vector
    s = bpy.context.scene
    o = bpy.data.objects.get(name)
    if not o:
        o = bpy.data.objects.new(name, bpy.data.lights.new(name, 'SUN'))
        s.collection.objects.link(o)
    o.data.energy, o.data.color, o.data.angle = strength, color, angle
    o.rotation_euler = Vector(direction).to_track_quat('Z', 'Y').to_euler()
    if not s.world:
        s.world = bpy.data.worlds.new("World")
    bg = next((n for n in s.world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if not bg:
        bg = s.world.node_tree.nodes.new('ShaderNodeBackground')
        w = s.world.node_tree.nodes.new('ShaderNodeOutputWorld')
        s.world.node_tree.links.new(bg.outputs[0], w.inputs[0])
    bg.inputs[0].default_value, bg.inputs[1].default_value = (*sky, 1), sky_strength
    return o
