"""Video 2's thumbnail pictures: <python with bpy> scenes3d.py <flat|bricks|phone|sold|team> out.png [samples]. Words: ../001-big-four/words.py."""
from pathlib import Path
kit = Path(__file__).resolve().parent.parent / '001-big-four/scenes3d.py'
exec(kit.read_text().split('\nif which ==')[0])  # the shared helpers
def rod(a, b, r, m):
    from mathutils import Vector
    a, b = Vector(a), Vector(b); bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=(b - a).length, location=(a + b) / 2, rotation=(b - a).to_track_quat('Z', 'Y').to_euler()); o = bpy.context.object; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o
def disc(x, y, z, r, d, m, rot): bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r, depth=d, location=(x, y, z), rotation=rot); o = bpy.context.object; o.data.materials.append(m); return o

if which == 'flat':   # a proud tower that is only a painted front, held up with planks
    sky((.03, .04, .06), (.004, .005, .01), 1); box(0, 0, -.1, 200, 200, .2, mat('road', (.02, .02, .025), .3)); e = bpy.data.objects.new('e', None); S.collection.objects.link(e)
    card, plank, tape = mat('card', (.62, .36, .15), .85), mat('plank', (.75, .45, .16), .7), mat('tape', (.85, .75, .5), .5); W, H = 6.4, 11.5
    parts = [box(0, 0, H / 2, W, .1, H, windows('w', (1, .66, .22), .5, 1.6)), box(0, .14, H / 2, W + .06, .18, H + .06, card), box(0, -.12, H - 1.3, W, .12, 1.7, mat('b', (.01, .03, .09), .3)), word('HQ', 0, -.2, H - 1.3, 1, mat('sign', (1, 1, 1), emit=1.8), width=2.4)]
    for x in (-2.4, 0, 2.4): parts += [rod((x, .3, 9), (x, 6.4, 0), .24, plank), rod((x, .3, 4.6), (x, 3.4, 0), .2, plank), box(x, .27, 9, .9, .05, .5, tape, rot=(0, .3, 0))]
    parts += [box(0, .3, z, W, .12, .4, plank) for z in (2.2, 5.6, 9)]
    for p in parts: p.parent = e
    e.location = (2.3, 0, 0); e.rotation_euler = (0, 0, R(-50))
    for i in range(6): h = random.uniform(4, 8); box(-16 + i * 6, 26, h / 2, 3.4, 3, h, windows('f%d' % i, (1, .7, .4), .2, .8))
    light('AREA', (15, -5, 8), 5200, (1, .8, .55), 5, (5, 3, 4)); light('AREA', (-10, -12, 10), 1500, (.5, .7, 1), 6, (2, 0, 6)); camera((1.2, -19, 2.6), (.5, 0, 5.7), 29)
elif which == 'bricks':   # the box says hard drives
    sky((.02, .025, .035), (.004, .005, .008), 1); box(0, 0, -.1, 60, 60, .2, mat('fl', (.03, .032, .04), .25)); card = mat('card', (.66, .4, .17), .8); brick = [mat('k%d' % i, c, .75, emit=.12) for i, c in enumerate([(.85, .1, .03), (.75, .07, .02), (.95, .16, .05)])]; dark = mat('dk', (.12, .015, .008), .9); a = R(-14)
    e = bpy.data.objects.new('e', None); S.collection.objects.link(e); X, Y, Z = 6.6, 4.4, 3.6; P = [box(0, -Y / 2, Z / 2, X, .12, Z, card), box(0, Y / 2, Z / 2, X, .12, Z, card), box(-X / 2, 0, Z / 2, .12, Y, Z, card), box(X / 2, 0, Z / 2, .12, Y, Z, card)]
    P += [box(0, -Y / 2 - .75, Z + .1, X, .1, 1.5, card, rot=(R(80), 0, 0)), box(-X / 2 - .8, 0, Z + .35, 1.8, Y, .1, card, rot=(0, R(25), 0)), box(X / 2 + .8, 0, Z + .35, 1.8, Y, .1, card, rot=(0, R(-25), 0)), box(0, Y / 2 + .5, Z + .75, X, .1, 1.8, card, rot=(R(-32), 0, 0))]
    P += [box(0, -Y / 2 - .09, 1.6, 5.8, .06, 1.9, mat('lab', (.95, .95, .92), .6, emit=.25)), word('HARD DRIVES', 0, -Y / 2 - .13, 1.6, 1, mat('ink', (.02, .02, .025), .9), width=5.2)]
    def one(x, y, z, r): 
        b = [box(x, y, z, 1.9, .95, .66, random.choice(brick), rot=r, bevel=.05)]
        if abs(r[0]) + abs(r[1]) < .3: b += [disc(x + k * .55, y, z + .34, .17, .05, dark, r) for k in (-1, 0, 1)]
        return b
    for i in range(3):
        for j in range(4): P += one(-2.05 + i * 2.05, -1.55 + j * 1.03, Z - .15 + random.uniform(-.08, .1), (0, 0, random.uniform(-.06, .06)))
    P += one(-.9, -.4, Z + .62, (0, 0, .35)) + one(1.3, .3, Z + .6, (0, 0, -.3)) + one(.3, .1, Z + 1.3, (.1, 0, .1))
    for p in P: p.parent = e
    e.rotation_euler = (0, 0, a); e.location = (-2.5, 0, 0); light('AREA', (-5, -9, 11), 1900, (1, .93, .85), 3, (-2, 0, 3)); light('AREA', (8, 5, 7), 1300, (.4, .65, 1), 4, (-2, 0, 3)); camera((.2, -14, 8.6), (.55, 0, 2.35), 31)
elif which == 'sold':   # one ordinary brick, treated like a treasure
    sky((.012, .016, .025), (.003, .004, .007), 1); box(0, 0, -.1, 80, 80, .2, mat('fl', (.03, .032, .04), .15)); box(0, 9, 8, 80, .3, 16, mat('wl', (.035, .05, .09), .8)); velvet, gold = mat('velvet', (.02, .025, .06), .9), mat('gold', (1, .62, .12), .2, 1); red = mat('brick', (.62, .035, .012), .85); dark = mat('dk', (.05, .006, .003), .9); X = -2.7
    box(X, 0, .75, 4.6, 3.4, 1.5, velvet, bevel=.08); box(X, 0, 1.6, 4.9, 3.7, .2, gold, bevel=.05); e = bpy.data.objects.new('e', None); S.collection.objects.link(e); P = [box(0, 0, 0, 3.7, 1.75, 1.25, red, bevel=.07)] + [disc(k * 1.05, 0, .64, .34, .06, dark, (0, 0, 0)) for k in (-1, 0, 1)]
    for p in P: p.parent = e
    e.location = (X, 0, 2.36); e.rotation_euler = (0, 0, R(-16))
    tag = bpy.data.objects.new('tag', None); S.collection.objects.link(tag); T = [box(0, 0, 0, 4.9, .06, 1.15, mat('tag', (1, .98, .9), .6, emit=.35), bevel=.03), word('$1,000,000,000', 0, -.06, 0, 1, mat('green', (0, .33, .06), .6), width=4.6)]
    for q in T: q.parent = tag
    tag.location = (X, -1.95, .82)
    light('SPOT', (X - 1, -4, 11), 9000, (1, .93, .8), 34, (X, 0, 2.4)); light('AREA', (-9, 5, 6), 1300, (.3, .5, 1), 4, (X, 0, 2.6)); light('AREA', (-8, -10, 5), 700, (1, .9, .8), 4, (X, 0, 1.8)); camera((-.4, -13, 4.6), (.2, 0, 2.05), 33)
elif which == 'team':   # an office where every worker is a cardboard cut-out
    sky((.02, .028, .045), (.004, .006, .012), 1); box(0, 0, -.1, 80, 80, .2, mat('fl', (.03, .035, .05), .3)); box(0, 15, 6, 80, .3, 12, mat('wl', (.05, .08, .16), .8)); card = mat('card', (.66, .4, .17), .85); wood = mat('desk', (.3, .13, .05), .4); white = mat('wh', (.95, .95, .92), .5); redp = mat('ph', (.85, .02, .01), .2); skin = [mat('s%d' % i, c, .7) for i, c in enumerate([(.95, .62, .42), (.5, .26, .14), (.8, .47, .28)])]; suit = [mat('u%d' % i, c, .7, emit=.08) for i, c in enumerate([(.03, .2, .75), (.75, .03, .03), (.02, .45, .2), (.85, .4, .02), (.35, .08, .5)])]; hair = mat('hair', (.03, .02, .02), .8); ink = mat('ink', (.02, .02, .025), .7)
    def person(x, y, k, i, turn):
        e = bpy.data.objects.new('p', None); S.collection.objects.link(e); up = (R(90), 0, 0)
        def layer(d, m, g=0): return [disc(0, d, 3.55, .78 + g, .07, m[0], up), box(0, d, 1.35, 2.3 + g * 2, .07, 2.7 + g * 2, m[1], bevel=.03), box(0, d, 2.75, .6 + g * 2, .07, .5, m[0])]
        P = layer(.1, (card, card), .13) + layer(0, (skin[i % 3], suit[i % 5])); P += [box(0, -.05, 4.12, 1.15, .06, .42, hair, bevel=.02), box(0, -.06, 2.0, .55, .05, 1.4, white), box(0, -.1, 1.9, .2, .05, 1.2, mat('tie', (.02, .02, .03), .6))] + [disc(a, -.06, 3.6, .1, .05, ink, up) for a in (-.27, .27)] + [box(0, -.06, 3.2, .5, .05, .09, ink), rod((0, .15, 3.1), (0, 2.1, 0), .1, wood), rod((.7, .15, 2.2), (.7, 1.6, 0), .08, wood)]
        for p in P: p.parent = e
        e.location = (x, y, 0); e.rotation_euler = (0, 0, R(turn)); e.scale = (k, k, k)
    n = 0
    for row, y in enumerate((0, 4.6, 9)):
        for x in (-5.9, -1.9, 2.1, 6.1): person(x + row * .5, y, 1, n * 2 + row, -34); n += 1
    for x in (-5.9, -1.9, 2.1, 6.1): box(x - .5, -1.5, .62, 2.6, 1.2, 1.25, wood, bevel=.05); box(x - .5, -1.5, 1.42, 1.0, .6, .3, redp, bevel=.1); rod((x - 1.15, -1.5, 1.72), (x + .15, -1.5, 1.72), .13, redp)
    light('AREA', (-7, -10, 9), 1900, (1, .95, .88), 4, (0, 0, 2)); light('AREA', (12, 3, 8), 2400, (1, .65, .3), 4, (0, 3, 2)); camera((.6, -14.5, 5.6), (.2, 0, 3.15), 30)
else:   # the phone nobody should pick up
    sky((.012, .016, .025), (.003, .004, .007), 1); box(0, 3, -.12, 60, 34, .24, mat('table', (.05, .055, .07), .18)); red = mat('red', (.85, .015, .01), .16, emit=.12); blk = mat('blk', (.012, .012, .015), .3); cream = mat('cream', (.95, .93, .86), .35); chrome = mat('ch', (.8, .8, .82), .15, 1)
    e = bpy.data.objects.new('e', None); S.collection.objects.link(e); bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.35)); b = bpy.context.object; b.data.materials.append(red)
    for v in b.data.vertices: up = v.co.z > 0; v.co = (v.co.x * (3.1 if up else 5.6), (.75 if up else -2.1) if v.co.y < 0 else (2.1 if up else 2.3), v.co.z * 2.7)
    m = b.modifiers.new('b', 'BEVEL'); m.width = .38; m.segments = 8; bpy.ops.object.shade_smooth(); t = math.atan2(2.7, 2.85); P = [b]; n = (0, -math.sin(t), math.cos(t)); c = (0, -.72, 1.3); at = lambda x, u, k: (c[0] + x, c[1] + u * math.cos(t) + n[1] * k, c[2] + u * math.sin(t) + n[2] * k); rot = (t, 0, 0)
    P += [disc(*at(0, 0, .12), 1.42, .22, cream, rot), disc(*at(0, 0, .28), 1.3, .14, chrome, rot), disc(*at(0, 0, .38), .5, .1, red, rot)]
    for i in range(10): q = R(60 + i * 30); P.append(disc(*at(math.cos(q) * .92, math.sin(q) * .92, .36), .2, .05, blk, rot))
    P += [box(x, 1.4, 2.95, .35, .9, .8, blk, bevel=.1) for x in (-1.1, 1.1)]
    for p in P: p.parent = e
    h = bpy.data.objects.new('h', None); S.collection.objects.link(h); Q = [rod((-2.3, 0, .15), (2.3, 0, .15), .42, red), rod((-2.5, 0, .3), (-2.5, -.15, -.75), .85, red), rod((2.5, 0, .3), (2.5, -.15, -.75), .85, red), disc(-2.5, -.15, -.78, .7, .1, blk, (0, 0, 0)), disc(2.5, -.15, -.78, .7, .1, blk, (0, 0, 0))]
    for q in Q:
        q.parent = h; k = q.modifiers.new('b', 'BEVEL'); k.width = .12; k.segments = 4
    h.parent = e; h.location = (0, 1.3, 4.3); h.rotation_euler = (0, R(-11), 0)
    glow = mat('ring', (1, .8, .05), emit=5)
    for s in (-1, 1):
        for i in range(3): a = R(-24 + i * 24); r1, r2 = 4.0, 5.0 + (i == 1) * .35; P.append(rod((s * r1 * math.cos(a), 1.3, 4.3 + r1 * math.sin(a)), (s * r2 * math.cos(a), 1.3, 4.3 + r2 * math.sin(a)), .11, glow)); P[-1].parent = e
    e.location = (-3.1, 0, 0); e.rotation_euler = (0, 0, R(10)); light('AREA', (-7, -8, 9), 1500, (1, .95, .9), 3, (-3, 0, 2)); light('AREA', (5, 6, 7), 1700, (1, .2, .08), 4, (-3, 0, 3)); light('AREA', (-10, 5, 5), 900, (.3, .55, 1), 3, (-3, 0, 3)); camera((0, -15.5, 5), (.3, 0, 2.7), 32)
bpy.ops.render.render(write_still=True)
