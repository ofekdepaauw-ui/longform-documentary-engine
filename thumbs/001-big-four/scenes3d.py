"""Realistic thumbnail pictures: <python with bpy> scenes3d.py <down|fine|gone> out.png [samples]. Words are added by words.py."""
import bpy, sys, random, math
from math import radians as R
which, out = sys.argv[1], sys.argv[2]; SAMPLES = int(sys.argv[3]) if len(sys.argv) > 3 else 48
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; random.seed(4)
S.render.engine = 'CYCLES'; S.cycles.samples = SAMPLES; S.cycles.use_denoising = True; S.render.resolution_x, S.render.resolution_y = 1280, 720; S.render.filepath = out; S.cycles.max_bounces = 4; S.view_settings.view_transform = 'Standard'
FONT = bpy.data.fonts.load(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '../fonts/archivo-black.ttf'))

def mat(name, col, rough=.5, metal=0, emit=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit: b.inputs['Emission Color'].default_value = (*col, 1); b.inputs['Emission Strength'].default_value = emit
    return m
def windows(name, tint, lit=.3, strength=1.1):
    m = mat(name, (.02, .03, .045), .16, .5); N, L = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']
    c = N.new('ShaderNodeTexCoord'); br = N.new('ShaderNodeTexBrick'); br.offset = 0; br.inputs['Scale'].default_value = 1; br.inputs['Brick Width'].default_value = .27; br.inputs['Row Height'].default_value = .36; br.inputs['Mortar Size'].default_value = .045
    br.inputs['Color1'].default_value = (0, 0, 0, 1); br.inputs['Color2'].default_value = (1, 1, 1, 1); br.inputs['Mortar'].default_value = (0, 0, 0, 1)
    sep = N.new('ShaderNodeSeparateXYZ'); com = N.new('ShaderNodeCombineXYZ'); add = N.new('ShaderNodeMath'); L.new(c.outputs['Object'], sep.inputs[0]); L.new(sep.outputs[0], add.inputs[0]); L.new(sep.outputs[1], add.inputs[1]); L.new(add.outputs[0], com.inputs[0]); L.new(sep.outputs[2], com.inputs[1]); L.new(com.outputs[0], br.inputs['Vector'])
    gt = N.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 1 - lit; L.new(br.outputs['Color'], gt.inputs[0]); mu = N.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = strength; L.new(gt.outputs[0], mu.inputs[0]); L.new(mu.outputs[0], b.inputs['Emission Strength']); b.inputs['Emission Color'].default_value = (*tint, 1)
    return m
def box(x, y, z, sx, sy, sz, m, rot=(0, 0, 0), bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z), rotation=rot); o = bpy.context.object; o.scale = (sx, sy, sz); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); o.data.materials.append(m)
    if bevel: b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 3
    return o
def word(s, x, y, z, size, m, rot=(R(90), 0, 0), width=0, parent=None):
    d = bpy.data.curves.new(s, 'FONT'); d.body = s; d.font = FONT; d.size = size; d.align_x = 'CENTER'; d.align_y = 'CENTER'; d.extrude = .06; o = bpy.data.objects.new(s, d); S.collection.objects.link(o); d.materials.append(m); o.location = (x, y, z); o.rotation_euler = rot; bpy.context.view_layer.update()
    if width: k = width / o.dimensions.x; o.scale = (k, k, k)
    if parent: o.parent = parent
    return o
def light(kind, loc, e, col, size=2, look=None):
    d = bpy.data.lights.new('l', kind); d.energy = e; d.color = col; o = bpy.data.objects.new('l', d); S.collection.objects.link(o); o.location = loc
    if kind == 'AREA': d.size = size
    if kind == 'SPOT': d.spot_size = R(size); d.spot_blend = .5
    if look: aim(o, look)
    return o
def aim(o, p): t = bpy.data.objects.new('t', None); S.collection.objects.link(t); t.location = p; c = o.constraints.new('TRACK_TO'); c.target = t; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
def camera(loc, look, lens): d = bpy.data.cameras.new('c'); d.lens = lens; o = bpy.data.objects.new('c', d); S.collection.objects.link(o); o.location = loc; aim(o, look); S.camera = o; return o
def sky(low, high, k=1):
    w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; c = N.new('ShaderNodeTexCoord'); s = N.new('ShaderNodeSeparateXYZ'); r = N.new('ShaderNodeValToRGB'); L.new(c.outputs['Generated'], s.inputs[0]); L.new(s.outputs[2], r.inputs[0]); L.new(r.outputs[0], N['Background'].inputs[0]); r.color_ramp.elements[0].color = (*low, 1); r.color_ramp.elements[1].color = (*high, 1); r.color_ramp.elements[1].position = .55; N['Background'].inputs[1].default_value = k
def cloud(loc, size, col, density, fire=0, seed=0, scale=1.6, thr=.5):
    """A noise cloud: smoke, or fire when `fire` is above 0."""
    m = bpy.data.materials.new('v'); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear(); o = N.new('ShaderNodeOutputMaterial'); v = N.new('ShaderNodeVolumePrincipled'); L.new(v.outputs[0], o.inputs['Volume'])
    c = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Location'].default_value = (seed, seed * 2, 0); mp.inputs['Scale'].default_value = (1, 1, .55 if fire else 1); n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 5; n.inputs['Distortion'].default_value = 1.2 if fire else .4; L.new(c.outputs['Object'], mp.inputs[0]); L.new(mp.outputs[0], n.inputs['Vector'])
    g = N.new('ShaderNodeTexGradient'); g.gradient_type = 'SPHERICAL'; m2 = N.new('ShaderNodeMapping'); m2.inputs['Scale'].default_value = tuple(2 / s for s in size); L.new(c.outputs['Object'], m2.inputs[0]); L.new(m2.outputs[0], g.inputs[0])
    a = N.new('ShaderNodeMath'); a.operation = 'ADD'; L.new(n.outputs[0], a.inputs[0]); L.new(g.outputs[1], a.inputs[1]); r = N.new('ShaderNodeMapRange'); r.inputs[1].default_value = thr + .35; r.inputs[2].default_value = thr + .75; r.inputs[4].default_value = density; L.new(a.outputs[0], r.inputs[0]); L.new(r.outputs[0], v.inputs['Density']); v.inputs['Color'].default_value = (*col, 1)
    if fire:
        q = N.new('ShaderNodeMath'); q.operation = 'MULTIPLY'; q.inputs[1].default_value = fire / density; L.new(r.outputs[0], q.inputs[0]); L.new(q.outputs[0], v.inputs['Emission Strength']); cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (.85, .06, .0, 1); cr.color_ramp.elements[1].color = (1, .36, .02, 1); nr = N.new('ShaderNodeMath'); nr.operation = 'DIVIDE'; nr.inputs[1].default_value = density; L.new(r.outputs[0], nr.inputs[0]); L.new(nr.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], v.inputs['Emission Color'])
    b = box(*loc, *size, m); return b

if which == 'down':   # the fifth giant has fallen and is hitting the other four
    sky((1, .17, .03), (.03, .012, .03), .9); box(0, 0, -.1, 200, 200, .2, mat('road', (.02, .02, .025), .25))
    white = mat('sign', (1, 1, 1), emit=1.6); H = 13
    for i, (n, tint) in enumerate([('Deloitte', (1, .75, .4)), ('PwC', (1, .75, .4)), ('EY', (1, .75, .4)), ('KPMG', (1, .75, .4))]):
        x = -1.2 + i * 5.1; box(x, 0, H / 2, 3.5, 3.5, H, windows('w%d' % i, tint)); box(x, -1.8, H - 1.5, 3.5, .14, 1.9, mat('b%d' % i, (.01, .012, .02), .3)); word(n, x, -1.93, H - 1.5, 1, white, width=min(3.1, .8 * len(n)))
    a = R(33); L = 13; bx = -10.6; t = box(bx + math.sin(a) * L / 2, 0, math.cos(a) * L / 2 + .3, 3.5, 3.5, L, windows('dead', (1, .12, .03), .22, 3), rot=(0, a, 0))
    c = math.sin(a), math.cos(a); d = L - 3.6; box(bx + c[0] * d, -1.85, c[1] * d + .3, 3.5, .2, 1.7, mat('plate', (.45, .0, .0), .6, emit=.25), rot=(0, a, 0)); word('ANDERSEN', bx + c[0] * d, -2.02, c[1] * d + .3, 1, white, rot=(R(90), a, 0), width=3.25)
    dark = mat('rub', (.05, .045, .045), .9)
    for _ in range(230): s = random.uniform(.08, .7) ** 1.3; box(random.gauss(-9.5, 2.6), random.gauss(-1.5, 1.8), random.uniform(0, 1.3), s, s, s * .7, dark, rot=(random.random() * 3, random.random() * 3, 0))
    for _ in range(90): s = random.uniform(.05, .28); box(random.gauss(-3.6, 1), random.gauss(-1.6, .8), random.uniform(7, 13), s, s, s, dark, rot=(random.random() * 3, random.random() * 3, 0))
    cloud((-10, -1, 1.6), (13, 7, 5.5), (.35, .2, .15), 1.1, seed=3, scale=.55); cloud((-3.4, -1.2, 10.6), (4.4, 3.4, 4.4), (.3, .16, .1), 2.2, fire=4, seed=9, scale=1.1)
    light('POINT', (-9, -4, 2), 5000, (1, .25, .05)); light('POINT', (-3.4, -3.5, 10), 2500, (1, .4, .1)); light('AREA', (8, -22, 16), 5200, (.55, .7, 1), 10, (6, 0, 6)); camera((.8, -27, 1.6), (.7, 0, 5.9), 30)
elif which == 'fine':   # the approval, while the client burns
    sky((.035, .045, .06), (.004, .005, .008), 1); box(0, 0, -.1, 200, 200, .2, mat('road', (.02, .02, .025), .3)); white = mat('sign', (1, 1, 1), emit=1.6)
    box(4.6, 6, 5.6, 6, 6, 11.2, windows('w', (1, .5, .15), .5, 2)); box(4.6, 2.9, 8.6, 6, .2, 2.2, mat('b', (.01, .01, .015), .3)); word('ENRON', 4.6, 2.75, 8.6, 1, white, width=5.5)
    cloud((4.6, 3.2, 13.6), (9.5, 5, 13), (.16, .07, .03), 1.5, fire=3.2, seed=2, scale=.62, thr=.44); cloud((1.7, 2.1, 6.2), (3, 1.6, 6), (.16, .07, .03), 1.8, fire=3.2, seed=7, scale=1, thr=.46); cloud((7.4, 2.1, 5.2), (3, 1.6, 6.4), (.16, .07, .03), 1.8, fire=3.2, seed=13, scale=1, thr=.46); cloud((5, 9, 19), (20, 8, 14), (.05, .04, .04), .7, seed=4, scale=.3, thr=.4)
    for i in range(3): light('POINT', (2 + i * 2.6, -1.5, 5 + i * 4), 1800, (1, .33, .06))
    for i in range(7): h = random.uniform(5, 10); box(-14 + i * 4 + (12 if i > 3 else 0), 22, h / 2, 3.2, 3, h, windows('f%d' % i, (1, .7, .4), .2, 1))
    paper = mat('paper', (.92, .9, .84), .7); wood = mat('clip', (.16, .07, .03), .45); steel = mat('steel', (.8, .8, .82), .2, 1); ink = mat('ink', (.25, .27, .3), .8); green = mat('ok', (.01, .62, .09), .35, emit=.9); e = bpy.data.objects.new('e', None); S.collection.objects.link(e); parts = []
    parts += [box(0, 0, 0, 3.5, .1, 4.7, wood, bevel=.05), box(0, -.08, -.12, 3.15, .04, 4.2, paper), box(0, -.16, 2.2, 1.3, .16, .42, steel, bevel=.06)]
    for k in range(4): parts.append(box(-.15, -.115, 1.45 - k * .28, 2.4 - .35 * (k % 2), .015, .09, ink))
    parts += [box(-.62, -.17, -.95, .34, .1, 1.05, green, rot=(0, R(-42), 0), bevel=.04), box(.38, -.17, -.55, .34, .1, 2.35, green, rot=(0, R(38), 0), bevel=.04)]
    for p in parts: p.parent = e
    e.location = (-2.35, -9.5, 2.75); e.rotation_euler = (R(-6), R(-7), R(12)); light('AREA', (-6, -16, 7), 700, (1, .97, .92), 4, (-2.4, -9.5, 2.6)); camera((0, -17, 2.2), (.5, 0, 4.9), 30)
else:   # the vault is open and empty
    sky((.004, .006, .01), (.004, .006, .01), 1); steel = mat('st', (.42, .47, .52), .28, 1); dark = mat('dk', (.05, .06, .075), .4, .8); brass = mat('br', (.9, .55, .14), .22, 1); wall = mat('wl', (.12, .14, .17), .45, .6)
    box(0, 0, -.1, 60, 60, .2, mat('fl', (.05, .055, .065), .12)); bpy.ops.mesh.primitive_torus_add(location=(1.6, 0, 3.4), rotation=(R(90), 0, 0), major_radius=3.15, minor_radius=.34, major_segments=96); bpy.context.object.data.materials.append(steel); bpy.ops.object.shade_smooth()
    w = box(1.6, .5, 5, 40, 1, 14, wall); bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=3, depth=3, location=(1.6, .5, 3.4), rotation=(R(90), 0, 0)); h = bpy.context.object; h.hide_render = True; b = w.modifiers.new('h', 'BOOLEAN'); b.object = h; b.solver = 'EXACT'
    for x in (-1.9, 5.1):
        box(x, 6, 3.4, .3, 10, 8, dark)
        for z in range(6): box(x + (.7 if x < 0 else -.7), 6, .9 + z * 1.05, 1.3, 9.6, .07, steel)
    box(1.6, 11, 3.4, 8, .3, 8, dark); box(1.6, 6, 7.3, 8, 10, .2, dark); box(1.6, 5.5, .02, 6.6, 11, .1, dark)
    d = bpy.data.objects.new('door', None); S.collection.objects.link(d); d.location = (5.1, -.4, 3.4)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=3, depth=.9, location=(3.1, 0, 0), rotation=(R(90), 0, 0)); o = bpy.context.object; o.data.materials.append(steel); o.modifiers.new('b', 'BEVEL').width = .12; P = [o]
    for i in range(12): a = i * math.pi / 6; bpy.ops.mesh.primitive_cylinder_add(radius=.17, depth=.7, location=(3.1 + math.cos(a) * 3.1, 0, math.sin(a) * 3.1), rotation=(0, R(90) - a, 0)); bpy.context.object.data.materials.append(brass); P.append(bpy.context.object)
    bpy.ops.mesh.primitive_torus_add(location=(3.1, .75, 0), rotation=(R(90), 0, 0), major_radius=1.1, minor_radius=.11); bpy.context.object.data.materials.append(brass); P.append(bpy.context.object)
    for p in P: p.parent = d
    d.rotation_euler = (0, 0, R(-52))
    gold = mat('coin', (1, .66, .12), .2, 1); bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=.42, depth=.09, location=(1.5, 2.2, .46), rotation=(R(78), 0, R(15))); bpy.context.object.data.materials.append(gold)
    light('SPOT', (1.6, 3.4, 7.1), 5500, (1, .8, .45), 80, (1.5, 2.6, 0)); light('AREA', (1.6, 9, 6.9), 1500, (1, .8, .5), 4, (1.6, 8, 0)); light('AREA', (-7, -9, 8), 1700, (.45, .7, 1), 5, (1, 0, 3)); light('AREA', (9, -8, 5), 1500, (1, .55, .25), 3, (4, 0, 3)); camera((-1.6, -13.5, 3.3), (-1.5, 0, 3.5), 29)
bpy.ops.render.render(write_still=True)
