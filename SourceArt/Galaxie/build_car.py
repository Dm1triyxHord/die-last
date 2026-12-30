"""Procedural 1964-style full-size two-door hardtop. Metres, +X forward, +Z up.
Run: blender --background --factory-startup --python build_car.py
"""
import bpy, math, os
from mathutils import Vector as V

OUT = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True)
COL = bpy.context.scene.collection
FX, RX, AZ, TRACK, TR = 1.72, -1.30, 0.355, 0.775, 0.355   # axles, tyre radius


# ---------------------------------------------------------------- materials
def mat(name, col, rough=.5, metal=0., alpha=1., coat=0., emit=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Alpha'].default_value = alpha
    b.inputs['Coat Weight'].default_value = coat
    if emit:
        b.inputs['Emission Color'].default_value = (*col, 1)
        b.inputs['Emission Strength'].default_value = emit
    m.diffuse_color = (*col, alpha)
    return m


M = {
    'Paint': mat('Paint', (.32, .012, .015), .28, .0, coat=1),
    'Chrome': mat('Chrome', (.82, .83, .85), .09, 1),
    'Glass': mat('Glass', (.04, .06, .06), .03, 0, .28),
    'LensClear': mat('LensClear', (.85, .88, .9), .08, .3),
    'LensRed': mat('LensRed', (.55, .005, .005), .12, 0, emit=.15),
    'LensAmber': mat('LensAmber', (.8, .25, .01), .15),
    'Rubber': mat('Rubber', (.018, .018, .018), .85),
    'Whitewall': mat('Whitewall', (.75, .74, .7), .7),
    'Black': mat('Black', (.012, .012, .013), .7),
    'Vinyl': mat('Vinyl', (.20, .02, .022), .5),
    'Carpet': mat('Carpet', (.05, .012, .013), .95),
    'Steel': mat('Steel', (.22, .22, .23), .5, .9),
    'Gauge': mat('Gauge', (.8, .8, .75), .4),
}


# ---------------------------------------------------------------- helpers
def add(name, verts, faces, m, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(M[m])
    me.validate()
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    COL.objects.link(o)
    return o


def lerp(a, b, t):
    return a + (b - a) * t


def curve(keys, x):
    """smooth interpolation through (x, value) keys"""
    keys = sorted(keys)
    if x <= keys[0][0]: return keys[0][1]
    if x >= keys[-1][0]: return keys[-1][1]
    for (x0, a), (x1, b) in zip(keys, keys[1:]):
        if x <= x1:
            t = (x - x0) / (x1 - x0)
            return lerp(a, b, t * t * (3 - 2 * t))


def catmull(pts, n, closed=False):
    pts = [V(p) for p in pts]
    N, out = len(pts), []
    for i in range(N if closed else N - 1):
        g = lambda k: pts[k % N] if closed else pts[max(0, min(N - 1, k))]
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for k in range(n):
            t = k / n
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                             + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed: out.append(pts[-1])
    return out


def sweep(name, path, prof, up, m, closed=False):
    """prof: closed list of (side, up). side = tangent x up"""
    path = [V(p) for p in path]
    n, k, vs, fs = len(path), len(prof), [], []
    for i, p in enumerate(path):
        a = path[(i - 1) % n] if closed else path[max(i - 1, 0)]
        b = path[(i + 1) % n] if closed else path[min(i + 1, n - 1)]
        t = (b - a).normalized()
        u = V(up[i] if isinstance(up, list) else up)
        s = t.cross(u).normalized(); u = s.cross(t)
        vs += [p + s * c + u * d for c, d in prof]
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        fs += [(i * k + q, i * k + (q + 1) % k, j * k + (q + 1) % k, j * k + q) for q in range(k)]
    if not closed:
        fs += [tuple(range(k)), tuple(range((n - 1) * k, n * k))]
    return add(name, vs, fs, m)


def circ(r, n=10, rb=None):
    return [(r * math.cos(2 * math.pi * i / n), (rb or r) * math.sin(2 * math.pi * i / n)) for i in range(n)]


def rect(w, lo, hi):
    return [(-w / 2, lo), (w / 2, lo), (w / 2, hi), (-w / 2, hi)]


def tube(name, a, b, r, m, n=12):
    d = V(b) - V(a)
    up = V((0, 0, 1)) if abs(d.normalized().z) < .9 else V((1, 0, 0))
    return sweep(name, [a, b], circ(r, n), up, m)


OPEN = {'ww', 'rim', 'disc', 'cap', 'tyre', 'tlring', 'tllens', 'hlcup', 'hllens', 'gring', 'mhead'}   # no end caps


def lathe(name, prof, centre, axis, m, n=48):
    """prof: (axial, radius); axis 'x' or 'y', sign via axial values"""
    vs, fs, c = [], [], V(centre)
    for ax, r in prof:
        for i in range(n):
            a = 2 * math.pi * i / n
            p, q = r * math.cos(a), r * math.sin(a)
            vs.append(c + (V((ax, p, q)) if axis == 'x' else V((p, ax, q))))
    for j in range(len(prof) - 1):
        for i in range(n):
            k = (i + 1) % n
            fs.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
    if name not in OPEN: fs.append(tuple(range(n)))
    if name not in OPEN: fs.append(tuple(range((len(prof) - 1) * n, len(prof) * n)))
    return add(name, vs, fs, m)


def baked(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    o.modifiers.clear(); o.data = me
    return o


def box(name, lo, hi, m, bev=0., seg=3, rot=None):
    lo, hi = V(lo), V(hi); c, h = (lo + hi) / 2, (hi - lo) / 2
    vs = [V((sx * h.x, sy * h.y, sz * h.z)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    if rot:
        from mathutils import Euler
        R = Euler(rot).to_matrix(); vs = [R @ v for v in vs]
    o = add(name, [v + c for v in vs],
            [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m, bev > 0)
    if bev:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bev; b.segments = seg
        baked(o)
    return o


def cut(o, cutter):
    b = o.modifiers.new('c', 'BOOLEAN')
    b.operation, b.solver, b.object = 'DIFFERENCE', 'EXACT', cutter
    b.material_mode = 'TRANSFER'
    baked(o)
    bpy.data.objects.remove(cutter)


# ---------------------------------------------------------------- body surface
F, R = 2.58, -2.58
W = [(R, .945), (-2.45, .965), (-1.3, .995), (0, 1.0), (1.2, .995), (2.45, .965), (F, .95)]
BELT = [(R, .895), (-2.35, .925), (-1.2, .925), (.8, .925), (2.0, .915), (F, .875)]
HOOD = [(R, .885), (-2.35, .945), (-1.6, .975), (.9, .985), (1.8, .955), (2.4, .905), (F, .87)]
BOT = [(R, .36), (-2.2, .27), (-1.7, .22), (2.1, .22), (F, .34)]


def section(x):
    w, b, h, z0 = curve(W, x), curve(BELT, x), curve(HOOD, x), curve(BOT, x)
    e = min(1, min(F - x, x - R) / .10)            # round off nose and tail
    r = 1 - .040 * (1 - math.sqrt(max(0, 1 - (1 - e) ** 2)))
    w *= r; b -= (1 - r) * .9; h -= (1 - r) * .7; q = (1 - r) / .040 * .8    # q flattens the side sculpt
    k = [(0, z0), (.6 * w, z0), (.88 * w, z0 + .004), (.935 * w, z0 + .03), (.955 * w, z0 + .10),
         (.978 * w, .46), (.994 * w, .58), (.998 * w, .635), (.985 * w, .660), (.968 * w, .685),
         (.965 * w, .76), (.975 * w, .82), (.990 * w, .848), (.986 * w, .868), (.962 * w, b - .012),
         (.935 * w, b), (.87 * w, lerp(b, h, .12)), (.80 * w, lerp(b, h, .30)), (.55 * w, lerp(b, h, .78)),
         (.25 * w, lerp(b, h, .97)), (0, h)]
    k = [(lerp(a, .965 * w, q) if 6 <= i <= 14 else a, c) for i, (a, c) in enumerate(k)]
    return [(p.x, p.y) for p in catmull([(a, c, 0) for a, c in k], 3)]


def side_y(x, z):
    s = section(x)
    for (a, p), (b, q) in zip(s[9:], s[10:]):
        if p <= z <= q and q > p: return lerp(a, b, (z - p) / (q - p))
    return s[45][0]


def top_z(x, y):
    s = section(x)[42:]; y = abs(y)
    for (a, p), (b, q) in zip(s, s[1:]):
        if b <= y <= a and a > b: return lerp(q, p, (y - b) / (a - b))
    return s[0][1]


xs = [R, R + .008, R + .02, R + .04, R + .07] + [lerp(R + .1, F - .1, i / 84) for i in range(85)] + \
     [F - .07, F - .04, F - .02, F - .008, F]
vs, fs = [], []
for x in xs:
    s = section(x)
    vs += [(x, y, z) for y, z in s] + [(x, -y, z) for y, z in s[-2:0:-1]]
K = len(vs) // len(xs)
for i in range(len(xs) - 1):
    fs += [(i * K + j, i * K + (j + 1) % K, (i + 1) * K + (j + 1) % K, (i + 1) * K + j) for j in range(K)]
fs += [tuple(range(K)), tuple(range((len(xs) - 1) * K, len(xs) * K))]
body = add('Body', vs, fs, 'Paint')

# ---------------------------------------------------------------- greenhouse loops
ZB, ZT = .918, 1.335
SEG = [  # name, bottom pts, top pts, subdivisions
    ('ws', [(1.00, 0), (.95, .42), (.74, .79)], [(.30, 0), (.27, .36), (.17, .60)], 14),
    ('a', [(.74, .79), (.67, .855)], [(.17, .60), (.12, .640)], 3),
    ('door', [(.67, .855), (.1, .875), (-.44, .875)], [(.12, .640), (-.15, .660), (-.44, .662)], 10),
    ('gap', [(-.44, .875), (-.455, .875)], [(-.44, .662), (-.455, .662)], 1),
    ('qtr', [(-.455, .875), (-.75, .872), (-1.02, .862)], [(-.455, .662), (-.60, .660), (-.74, .652)], 6),
    ('c', [(-1.02, .862), (-1.30, .835), (-1.50, .74)], [(-.74, .652), (-.86, .635), (-.96, .575)], 8),
    ('bl', [(-1.50, .74), (-1.60, .40), (-1.63, 0)], [(-.96, .575), (-1.03, .32), (-1.05, 0)], 14),
]


def bez(p, t):
    """curve through three points (or a line through two)"""
    if len(p) == 2: return (lerp(p[0][0], p[1][0], t), lerp(p[0][1], p[1][1], t))
    a, b, c = p
    L = lambda i: a[i] * (1 - t) * (1 - 2 * t) + 4 * b[i] * t * (1 - t) + c[i] * t * (2 * t - 1)
    return (L(0), L(1))


def shell(bp, tp, t, v, off=0.):
    b, c = bez(bp, t), bez(tp, t)
    q = V((lerp(b[0], c[0], v), lerp(b[1], c[1], v), lerp(ZB, ZT, v)))
    bulge = .028 * 4 * v * (1 - v) + off
    d = V((q.x + .38, q.y * 1.6, 0))
    if d.length: q += d.normalized() * bulge
    return q


top_half, bot_half = [], []
for name, bp, tp, n in SEG:
    for i in range(n):
        top_half.append(shell(bp, tp, i / n, 1)); bot_half.append(shell(bp, tp, i / n, 0))
top_half.append(shell(SEG[-1][1], SEG[-1][2], 1, 1)); bot_half.append(shell(SEG[-1][1], SEG[-1][2], 1, 0))
mir = lambda L: L + [V((p.x, -p.y, p.z)) for p in L[-2:0:-1]]
TOP, BOTL = mir(top_half), mir(bot_half)

glass, trim = [], []
for name, bp, tp, n in SEG:
    nv = 10
    for sgn in ((1,) if name in ('ws', 'bl') else (1, -1)):
        ts = [i / n for i in range(n + 1)]
        g = [[shell(bp, tp, t, j / nv, -.006 if name not in ('a', 'c') else 0) for j in range(nv + 1)] for t in ts]
        if name in ('ws', 'bl'):
            m_ = [[V((p.x, -p.y, p.z)) for p in r] for r in g]
            g = (m_[:0:-1] + g) if name == 'ws' else (g + m_[-2::-1])
        elif sgn < 0:
            g = [[V((p.x, -p.y, p.z)) for p in r] for r in g]
        vv = [p for r in g for p in r]
        ff = [(i * (nv + 1) + j, i * (nv + 1) + j + 1, (i + 1) * (nv + 1) + j + 1, (i + 1) * (nv + 1) + j)
              for i in range(len(g) - 1) for j in range(nv)]
        kind = 'Paint' if name in 'ac' else ('Black' if name == 'gap' else 'Glass')
        o = add('gh_' + name, vv, ff, kind)
        s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = .022 if kind == 'Paint' else .004; s.offset = 0
        baked(o)
        (glass if kind == 'Glass' else trim).append(o)
        if name in ('ws', 'bl'):       # chrome reveal moulding around front and rear glass
            loop = [r[0] for r in g] + g[-1][1:-1] + [r[-1] for r in g[::-1]] + g[0][-2:0:-1]
            ctr = sum(loop, V()) / len(loop)
            nrm = V((.55, 0, .83)) if name == 'ws' else V((-.55, 0, .83))
            sweep('reveal', loop, circ(.011, 8, .009), nrm, 'Chrome', True)

# roof dome
c0 = V((-.40, 0, 0)); rings = [1, .985, .96, .92, .86, .78, .68, .56, .42, .28, .14]
vv = []
for s in rings:
    for p in TOP:
        q = c0 + (V((p.x, p.y, 0)) - c0) * s
        vv.append(V((q.x, q.y, ZT + .068 * (1 - s ** 3.2))))
N = len(TOP); vv.append(V((c0.x, 0, ZT + .068)))
ff = [(r * N + i, r * N + (i + 1) % N, (r + 1) * N + (i + 1) % N, (r + 1) * N + i)
      for r in range(len(rings) - 1) for i in range(N)]
ff += [((len(rings) - 1) * N + i, (len(rings) - 1) * N + (i + 1) % N, len(vv) - 1) for i in range(N)]
roof = add('Roof', vv, ff, 'Paint')
s = roof.modifiers.new('s', 'SOLIDIFY'); s.thickness = .024; s.offset = -1; baked(roof)
liner = add('Headliner', [p - V((0, 0, .027)) for p in vv], ff, 'Vinyl')

# ---------------------------------------------------------------- body cuts
prism = lambda L, z0, z1, m: add('cut', [(p.x, p.y, z0) for p in L] + [(p.x, p.y, z1) for p in L],
                                 [tuple(range(len(L))), tuple(range(len(L), 2 * len(L)))] +
                                 [(i, (i + 1) % len(L), len(L) + (i + 1) % len(L), len(L) + i) for i in range(len(L))], m, False)
cc = V((-.35, 0, 0))
cut(body, prism([cc + (V((p.x, p.y, 0)) - cc) * .955 for p in BOTL], .80, 1.5, 'Vinyl'))
cut(body, box('c', (-.86, -.80, .30), (1.20, .80, .86), 'Carpet'))
cut(body, box('c', (-1.16, -.61, .42), (-.80, .61, .86), 'Vinyl'))
for sg in (1, -1):
    for ax, rx, rz in ((FX, .425, .415), (RX, .435, .375)):
        n = 64
        ring = [(ax + rx * math.cos(2 * math.pi * i / n), AZ + rz * math.sin(2 * math.pi * i / n)) for i in range(n)]
        v2 = [(x, sg * .63, z) for x, z in ring] + [(x, sg * 1.1, z) for x, z in ring]
        cut(body, add('c', v2, [tuple(range(n)), tuple(range(n, 2 * n))] +
                      [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], 'Black'))
cut(body, box('c', (2.44, -.875, .495), (2.8, .875, .775), 'Black', .02))
cut(body, box('c', (-2.8, -.875, .535), (-2.535, .875, .785), 'Paint', .02))

GAP = rect(.006, -.016, .012)
for sg in (1, -1):    # doors
    pts = [(.66, z) for z in [lerp(.915, .34, i / 24) for i in range(25)]] + \
          [(.655 - .02 * (1 - math.cos(a)) - .0, .325 - .0) for a in (1.2,)] + \
          [(x, .315) for x in [lerp(.62, -.42, i / 16) for i in range(17)]] + \
          [(-.45, z) for z in [lerp(.34, .915, i / 24) for i in range(25)]]
    cut(body, sweep('c', [(x, sg * side_y(x, z), z) for x, z in pts], GAP, (0, sg, 0), 'Black'))


def lid(x0, x1, y0, y1, rc=.06):
    """rounded rectangle on the upper body surface"""
    p = []
    for cx, cy, a0 in ((x1 - rc, y1 - rc, 0), (x0 + rc, y0 - rc, 90), (x0 + rc, -y0 + rc, 180), (x1 - rc, -y1 + rc, 270)):
        p += [(cx + rc * math.cos(math.radians(a0 + d)), cy + rc * math.sin(math.radians(a0 + d))) for d in range(0, 91, 15)]
    out = []
    for i, a in enumerate(p):
        b = p[(i + 1) % len(p)]
        n = max(1, int(math.dist(a, b) / .06))
        out += [(lerp(a[0], b[0], k / n), lerp(a[1], b[1], k / n)) for k in range(n)]
    return [(x, y, top_z(x, y)) for x, y in out]


cut(body, sweep('c', lid(1.06, 2.50, .80, .77), GAP, (0, 0, 1), 'Black', True))
cut(body, sweep('c', lid(-2.50, -1.70, .77, .77), GAP, (0, 0, 1), 'Black', True))

# ---------------------------------------------------------------- exterior trim
for sg in (1, -1):
    up = (0, sg, 0)
    run = lambda z, x0, x1, n=60: [(x, sg * (side_y(x, z) + .001), z) for x in [lerp(x0, x1, i / n) for i in range(n + 1)]]
    hw = [(-.009, -.004), (.009, -.004), (.007, .005), (0, .008), (-.007, .005)]
    sweep('spear_hi', run(.846, -2.50, 2.50), hw, up, 'Chrome')
    sweep('spear_lo', run(.655, -.985, 1.36), hw, up, 'Chrome')
    sweep('spear_lo', run(.655, -2.50, -1.615, 30), hw, up, 'Chrome')
    sweep('rocker', run(.262, -.84, 1.27), [(-.022, -.004), (.022, -.004), (.018, .007), (-.018, .007)], up, 'Chrome')
    for ax, rx, rz in ((FX, .427, .417), (RX, .437, .377)):   # arch lips
        arc = []
        for d in range(-14, 195, 4):
            x, z = ax + rx * math.cos(math.radians(d)), AZ + rz * math.sin(math.radians(d))
            if z > .262: arc.append((x, sg * side_y(x, z), z))
        sweep('lip', arc, circ(.007, 8), up, 'Chrome')
    # belt moulding, drip rail
    a, b = SEG[2], SEG[4]
    belt = [shell(a[1], a[2], i / 14, .012, .006) for i in range(15)] + [shell(b[1], b[2], i / 8, .012, .006) for i in range(9)]
    sweep('belt', [(p.x, sg * p.y, p.z + .006) for p in belt], circ(.009, 8), (0, 0, 1), 'Chrome')
    drip = [shell(SEG[k][1], SEG[k][2], i / 8, v / 8 if k == 1 else 1, .008)
            for k, v in ((1, 8), (2, 8), (4, 8), (5, 8)) for i in range(8)]
    sweep('drip', [(p.x, sg * p.y, p.z) for p in drip], circ(.008, 8), (0, 0, 1), 'Chrome')
    apil = [shell(SEG[1][1], SEG[1][2], 1, i / 10, .008) for i in range(11)]
    sweep('apillar', [(p.x, sg * p.y, p.z) for p in apil], circ(.009, 8), up, 'Chrome')
    # door handle
    hy = side_y(-.30, .775)
    for x in (-.24, -.37):
        lathe('hbase', [(sg * (hy - .005), .017), (sg * (hy + .018), .015), (sg * (hy + .026), .009)], (x, 0, .775), 'y', 'Chrome', 20)
    box('handle', (-.385, sg * (hy + .030) - .008, .764), (-.225, sg * (hy + .030) + .008, .786), 'Chrome', .006)
    lathe('lock', [(sg * (hy - .004), .011), (sg * (hy + .006), .010)], (-.36, 0, .735), 'y', 'Chrome', 16)
    # mirror
    tube('mstem', (.50, sg * .925, .90), (.51, sg * .985, .985), .009, 'Chrome')
    lathe('mhead', [(.05, .012), (.045, .035), (.025, .054), (0, .060), (-.018, .060), (-.020, .054), (-.014, .053)],
          (.515, sg * 1.0, 1.02), 'x', 'Chrome', 28)
    lathe('mface', [(-.012, .054), (-.015, .053)], (.515, sg * 1.0, 1.02), 'x', 'Chrome', 28)
    # wiper
    wb = [(1.03, sg * .10 - .02), (.93, sg * .10 + .40 * 1 - .02)]
    tube('wpivot', (1.045, wb[0][1], .965), (1.045, wb[0][1], 1.0), .012, 'Chrome')
    bl = [shell(SEG[0][1], SEG[0][2], t, .10, .010) for t in [i / 10 for i in range(1, 7)]]
    side_ = 1 if sg > 0 else -1
    sweep('wblade', [(p.x, side_ * p.y, p.z) for p in bl], [(-.003, -.008), (.003, -.008), (.004, .006), (-.004, .006)], (.6, 0, .8), 'Rubber')
    m3 = bl[3]
    tube('warm', (1.045, wb[0][1], .998), (m3.x + .008, side_ * m3.y, m3.z + .008), .005, 'Chrome', 8)

tube('antenna', (1.12, -.86, .92), (1.02, -.88, 1.72), .0028, 'Chrome', 8)
lathe('antbase', [(-.0, .016), (.0, .016)], (1.12, -.86, .93), 'x', 'Chrome', 12)
sweep('hoodrib', [(x, 0, top_z(x, 0) + .001) for x in [lerp(1.10, 2.47, i / 30) for i in range(31)]],
      [(-.012, -.006), (.012, -.006), (.005, .009), (-.005, .009)], (0, 0, 1), 'Chrome')
for y0 in (-.42, .42):   # cowl vents
    for i in range(9):
        y = y0 + (i - 4) * .035
        box('vent', (1.02, y - .010, top_z(1.035, y) - .004), (1.05, y + .010, top_z(1.035, y) + .002), 'Black')

# ---------------------------------------------------------------- front face
for i in range(9):
    z = .515 + i * .030
    sweep('bar', [(2.500 - .02 * math.cos(y / .87 * math.pi / 2), y, z) for y in [lerp(-.865, .865, k / 24) for k in range(25)]],
          [(-.012, -.0035), (.010, -.0045), (.014, 0), (.010, .0045), (-.012, .0035)], (0, 0, 1), 'Chrome')
for i in range(27):
    y = -.845 + i * .065
    box('gbar', (2.462, y - .003, .50), (2.484, y + .003, .77), 'Chrome')
frame = []
for cy, cz, a0 in ((.855, .755, 0), (-.855, .755, 90), (-.855, .515, 180), (.855, .515, 270)):
    frame += [(2.575, cy + .02 * math.cos(math.radians(a0 + d)), cz + .02 * math.sin(math.radians(a0 + d))) for d in (0, 30, 60, 90)]
sweep('gframe', frame, circ(.011, 8), (1, 0, 0), 'Chrome', True)
for sg in (1, -1):
    for y in (.765, .555):
        c = (0, sg * y, .635)
        lathe('hlcup', [(2.46, .100), (2.555, .100), (2.565, .096), (2.565, .088), (2.545, .084), (2.52, .080)], c, 'x', 'Chrome', 48)
        lathe('hllens', [(2.525, .083), (2.545, .078), (2.556, .060), (2.562, .035), (2.564, .010), (2.564, 0.0005)], c, 'x', 'LensClear', 40)
    lathe('fpark', [(2.60, .042), (2.708, .042), (2.716, .034), (2.719, .012)], (0, sg * .66, .405), 'x', 'LensAmber', 28)

# ---------------------------------------------------------------- bumpers
BP = [(-.012, -.075), (.020, -.080), (.045, -.055), (.054, -.020), (.050, .012), (.058, .030), (.050, .060),
      (.022, .076), (-.012, .072), (-.004, .05), (-.004, -.05)]
fb = [(2.20, -1.005), (2.40, -.990), (2.555, -.955), (2.625, -.86), (2.650, -.60), (2.662, -.3), (2.665, 0)]
fb = fb + [(x, -y) for x, y in fb[-2::-1]]
sweep('fbumper', catmull([(x, y, .415) for x, y in fb], 7), BP, (0, 0, 1), 'Chrome')
rb = [(-2.12, 1.005), (-2.38, .990), (-2.555, .955), (-2.620, .86), (-2.640, .60), (-2.648, .3), (-2.65, 0)]
rb = rb + [(x, -y) for x, y in rb[-2::-1]]
sweep('rbumper', catmull([(x, y, .435) for x, y in rb], 7), BP, (0, 0, 1), 'Chrome')
for x, y, z, s in ((2.70, .36, .41, 1), (2.70, -.36, .41, 1), (-2.68, .42, .43, -1), (-2.68, -.42, .43, -1)):
    box('guard', (x - .035, y - .028, z - .105), (x + .035, y + .028, z + .10), 'Chrome', .018, 4)
for x, s in ((2.722, 1), (-2.708, -1)):     # blank plates
    box('plate', (x - .004, -.155, .345), (x + .004, .155, .50), 'Gauge', .003)
    box('plateframe', (x - .010, -.163, .337), (x + .001, .163, .508), 'Chrome', .003)

# ---------------------------------------------------------------- tail
for sg in (1, -1):
    c = (0, sg * .715, .66)
    lathe('tlring', [(-2.52, .122), (-2.600, .122), (-2.612, .116), (-2.612, .104), (-2.590, .100)], c, 'x', 'Chrome', 48)
    lathe('tllens', [(-2.58, .102), (-2.604, .098), (-2.622, .080), (-2.632, .050), (-2.634, .046)], c, 'x', 'LensRed', 48)
    lathe('tlback', [(-2.60, .046), (-2.638, .046), (-2.646, .030), (-2.648, .001)], c, 'x', 'LensClear', 32)
    lathe('tlhub', [(-2.60, .052), (-2.639, .052), (-2.641, .045)], c, 'x', 'Chrome', 32)
for i in range(7):
    sweep('tbar', [(-2.548, y, .575 + i * .028) for y in (-.57, 0, .57)], [(-.01, -.004), (.008, -.004), (.008, .004), (-.01, .004)], (0, 0, 1), 'Chrome')
lathe('fuel', [(-2.54, .060), (-2.566, .060), (-2.572, .050), (-2.574, .012)], (0, 0, .66), 'x', 'Chrome', 36)

# ---------------------------------------------------------------- underbody
for sg in (1, -1):
    sweep('rail', catmull([(2.45, sg * .46, .33), (1.9, sg * .46, .30), (1.2, sg * .58, .20), (-.7, sg * .60, .20), (-1.0, sg * .50, .27),
                           (-1.35, sg * .48, .40), (-1.8, sg * .48, .32), (-2.4, sg * .48, .33)], 6), rect(.07, -.045, .045), (0, 0, 1), 'Black')
    sweep('exhaust', catmull([(1.35, sg * .28, .22), (.6, sg * .30, .185), (-.2, sg * .33, .18), (-.9, sg * .36, .20),
                              (-1.4, sg * .40, .30), (-1.9, sg * .56, .24), (-2.58, sg * .58, .235)], 8), circ(.026, 14), (0, 0, 1), 'Steel')
    sweep('muffler', [(x, sg * .33, .185) for x in (-.72, -.70, -.22, -.20)], circ(.085, 20, .05), (0, 0, 1), 'Steel')
    sweep('leaf', catmull([(-.72, sg * .56, .27), (-1.30, sg * .56, .29), (-1.95, sg * .56, .30)], 6), rect(.06, -.014, .014), (0, 0, 1), 'Steel')
    tube('arm', (1.72, sg * .28, .25), (1.72, sg * .66, .29), .024, 'Steel')
    tube('shock', (1.76, sg * .52, .28), (1.76, sg * .56, .58), .026, 'Black')
    tube('rshock', (-1.42, sg * .50, .33), (-1.50, sg * .42, .58), .024, 'Black')
tube('rearaxle', (RX, -.68, AZ), (RX, .68, AZ), .040, 'Steel', 16)
lathe('diff', [(-.13, .04), (-.09, .12), (0, .145), (.09, .12), (.13, .04)], (RX, 0, AZ), 'y', 'Steel', 28)
tube('driveshaft', (RX + .13, 0, AZ - .01), (.62, 0, .285), .040, 'Steel', 16)
box('gearbox', (.55, -.13, .20), (1.15, .13, .30), 'Steel', .03)
box('oilpan', (1.15, -.17, .165), (1.75, .17, .30), 'Black', .03)
box('crossmember', (1.60, -.48, .225), (1.82, .48, .275), 'Black', .015)
box('tank', (-2.32, -.40, .23), (-1.88, .40, .34), 'Steel', .03)

# ---------------------------------------------------------------- interior
def seat(x, z, w, tilt, back_h, rear=False):
    n = 14
    for i in range(n):
        y0, y1 = lerp(-w, w, i / n), lerp(-w, w, (i + 1) / n)
        box('cush', (x - .02, y0 + .001, z), (x + .50, y1 - .001, z + .15), 'Vinyl', .022, 3, (0, -.08, 0))
        box('back', (x - .125, y0 + .001, z + .10), (x + .005, y1 - .001, z + .10 + back_h), 'Vinyl', .026, 3, (0, -tilt, 0))
    box('seatbase', (x, -w + .03, .30), (x + .44, w - .03, z + .02), 'Carpet', .01)
    sweep('piping', [(x - .118 - (back_h - .1) * .16, y, z + .10 + back_h - .005) for y in (-w + .03, 0, w - .03)], circ(.008, 8), (0, 0, 1), 'Chrome')


seat(-.28, .40, .70, .20, .50)
seat(-.93, .42, .58, .20, .44)
dash = [(-.05, -.09), (.03, -.10), (.055, -.05), (.05, .02), (.075, .05), (.06, .075), (-.02, .085), (-.16, .08), (-.16, -.02)]
sweep('dash', [(.70 - .03 * abs(y) , -y, .80) for y in [lerp(-.775, .775, i / 16) for i in range(17)]], dash, (0, 0, 1), 'Vinyl')
box('dashpanel', (0.5960, -.70, .765), (0.6120, .70, .815), 'Chrome', .005)
DY = .37   # left-hand drive: +Y is left
for i, (dy, r) in enumerate(((-.17, .038), (-.055, .052), (.06, .052), (.17, .038))):
    c = (0, DY + dy, .80)
    lathe('gring', [(0.6090, r + .007), (0.5920, r + .007), (0.5880, r)], c, 'x', 'Chrome', 28)
    lathe('gface', [(0.5980, r), (0.5915, r)], c, 'x', 'Black', 28)
    for k in range(9):
        a = math.radians(-120 + 30 * k)
        box('tick', (0.5895, DY + dy + r * .78 * math.sin(a) - .002, .80 + r * .78 * math.cos(a) - .004),
            (0.5912, DY + dy + r * .78 * math.sin(a) + .002, .80 + r * .78 * math.cos(a) + .004), 'Gauge')
    tube('needle', (0.5890, DY + dy, .80), (0.5890, DY + dy - r * .6, .80 + r * .35), .0012, 'LensRed', 6)
box('radio', (0.5860, -.10, .775), (0.6040, .10, .83), 'Black', .004)
for y in (-.08, .08):
    lathe('knob', [(0.5940, .012), (0.5690, .012), (0.5660, .008)], (0, y, .80), 'x', 'Chrome', 16)
box('glovebox', (0.5940, -0.5640, .72), (0.6040, -.24, .765), 'Vinyl', .004)
for i, y in enumerate((.29, .40, .50)):
    tube('pedarm', (.98, y, .62), (.90, y, .43), .008, 'Steel', 8)
    box('pedal', (.872, y - .032, .385), (.888, y + .032, .455), 'Rubber', .005)
tube('column', (.80, DY, .70), (.43, DY, .845), .026, 'Vinyl', 16)
tube('shifter', (.52, DY, .815), (.50, DY - .20, .875), .006, 'Chrome', 8)
lathe('shiftknob', [(-.018, .004), (-.01, .014), (.006, .015), (.016, .006)], (.50, DY - .20, .875), 'y', 'Black', 16)
for sg in (1, -1):
    box('doorcard', (-.42, sg * .795 - .012, .36), (.62, sg * .795 + .012, .80), 'Vinyl', .008)
    box('armrest', (-.28, sg * .755 - .035, .60), (.16, sg * .755 + .035, .645), 'Vinyl', .014)
    for z in (.47, .72):
        box('cardtrim', (-.40, sg * .780 - .004, z), (.60, sg * .780 + .004, z + .010), 'Chrome', .003)
    for x, a in ((.30, 1), (-.62, 1)):
        lathe('crankhub', [(sg * .775, .018), (sg * .755, .014)], (x, 0, .66), 'y', 'Chrome', 16)
        tube('crank', (x, sg * .757, .66), (x + .07, sg * .752, .625), .006, 'Chrome', 8)
    box('visor', (.06, sg * .33 - .19, 1.295), (.20, sg * .33 + .19, 1.312), 'Vinyl', .006, 3, (0, .35, 0))
    box('sill', (-.42, sg * .81 - .02, .30), (.62, sg * .81 + .02, .325), 'Chrome', .004)
tube('rvstem', (.24, 0, 1.33), (.27, 0, 1.27), .006, 'Chrome', 8)
box('rvmirror', (.262, -.115, 1.225), (.282, .115, 1.275), 'Chrome', .008)
box('tunnel', (-.86, -.13, .30), (1.18, .13, .385), 'Carpet', .035)

# ---------------------------------------------------------------- group: body / glass
def finish(objs, name, ang=32):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(ang), keep_sharp_edges=False)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002)
    bpy.ops.object.mode_set(mode='OBJECT')
    return o


gl = finish(glass, 'SM_Galaxie_Glass')
rest = [o for o in COL.objects if o is not gl]
rest.sort(key=lambda o: o is not body)
bd = finish(rest, 'SM_Galaxie_Body')

# ---------------------------------------------------------------- steering wheel (own pivot, axis = local X)
parts = []
ring = [(0, .205 * math.cos(a), .205 * math.sin(a)) for a in [2 * math.pi * i / 64 for i in range(64)]]
parts.append(sweep('sw', ring, circ(.0125, 12), (1, 0, 0), 'Vinyl', True))
hr = [(-.006, .125 * math.cos(a), .125 * math.sin(a)) for a in [math.radians(180 + 180 * i / 24) for i in range(25)]]
parts.append(sweep('horn', hr, circ(.005, 8), (1, 0, 0), 'Chrome'))
for a in (0, math.pi, -math.pi / 2):
    parts.append(tube('spoke', (.02, .03 * math.cos(a), .03 * math.sin(a)), (0, .200 * math.cos(a), .200 * math.sin(a)), .010, 'Chrome'))
parts.append(lathe('hub', [(.06, .028), (.02, .045), (-.015, .045), (-.028, .030), (-.032, .005)], (0, 0, 0), 'x', 'Vinyl', 32))
sw = finish(parts, 'SM_Galaxie_SteeringWheel')
SW_LOC, SW_ROT = (.42, DY, .85), (0, math.radians(21.4), 0)

# ---------------------------------------------------------------- wheel (own pivot, outer face = +Y)
parts = []
tw = .098
tyre = [(-tw * .82, .195), (-tw, .235), (-tw * 1.06, .275), (-tw, .322), (-tw * .86, .345)]
for i in range(5):     # tread ribs
    a, b = lerp(-tw * .80, tw * .80, i / 5), lerp(-tw * .80, tw * .80, (i + 1) / 5)
    tyre += [(a + .004, .353 + .002 * (i in (1, 2, 3))), (b - .004, .353 + .002 * (i in (1, 2, 3)))]
    if i < 4: tyre += [(b - .003, .345), (b + .003, .345)]
tyre += [(tw * .86, .345), (tw, .322), (tw * 1.06, .275), (tw, .235), (tw * .82, .195)]
parts.append(lathe('tyre', tyre + [(-tw * .82, .195)], (0, 0, 0), 'y', 'Rubber', 96))
parts.append(lathe('ww', [(tw * 1.045, .287), (tw * 1.085, .283), (tw * 1.085, .262), (tw * 1.03, .256)], (0, 0, 0), 'y', 'Whitewall', 96))
parts.append(lathe('rim', [(-.080, .200), (-.085, .192), (-.05, .175), (.045, .172), (.062, .186), (.082, .190), (.086, .200), (.078, .204)],
                   (0, 0, 0), 'y', 'Chrome', 72))
parts.append(lathe('disc', [(-.02, .02), (.030, .05), (.046, .10), (.040, .15), (.048, .176)], (0, 0, 0), 'y', 'Paint', 64))
parts.append(lathe('cap', [(.050, .168), (.074, .166), (.080, .155), (.070, .140), (.068, .085), (.080, .070), (.094, .055),
                           (.104, .030), (.107, .004)], (0, 0, 0), 'y', 'Chrome', 72))
for i in range(24):    # wheel-cover fins
    a = 2 * math.pi * i / 24
    c, s_ = math.cos(a), math.sin(a)
    parts.append(sweep('fin', [(.088 * c, .070, .088 * s_), (.115 * c, .080, .115 * s_), (.143 * c, .073, .143 * s_)],
                       [(-.004, -.006), (.004, -.006), (.002, .006), (-.002, .006)], (0, 1, 0), 'Chrome'))
parts.append(lathe('drum', [(-.095, .03), (-.095, .135), (-.03, .140), (-.025, .05)], (0, 0, 0), 'y', 'Steel', 48))
wh = finish(parts, 'SM_Galaxie_Wheel')

print('TRIS', {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in COL.objects})
for o in COL.objects:
    c = [V(b) for b in o.bound_box]
    print('BOUNDS', o.name, [round(min(p[i] for p in c), 3) for i in range(3)], [round(max(p[i] for p in c), 3) for i in range(3)],
          'mats', [m.name for m in o.data.materials])

# ---------------------------------------------------------------- export at origin
for o in (bd, gl, sw, wh):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, o.name + '.fbx'), use_selection=True, object_types={'MESH'},
                             mesh_smooth_type='FACE', use_tspace=False, apply_unit_scale=True, bake_anim=False,
                             axis_forward='-Z', axis_up='Y')

# ---------------------------------------------------------------- assemble for preview, save, render
sw.location, sw.rotation_euler = SW_LOC, SW_ROT
wh.location = (FX, TRACK, AZ)
for n, x, y in (('FR', FX, -TRACK), ('RL', RX, TRACK), ('RR', RX, -TRACK)):
    d = wh.copy(); d.name = 'Wheel_' + n; COL.objects.link(d)
    d.location = (x, y, AZ); d.rotation_euler = (0, 0, math.pi if y < 0 else 0)
sc = bpy.context.scene
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
tc, sp, cr = nt.nodes.new('ShaderNodeTexCoord'), nt.nodes.new('ShaderNodeSeparateXYZ'), nt.nodes.new('ShaderNodeValToRGB')
nt.links.new(tc.outputs['Generated'], sp.inputs[0]); nt.links.new(sp.outputs['Z'], cr.inputs[0]); nt.links.new(cr.outputs[0], bg.inputs[0])
e = cr.color_ramp.elements
e[0].position, e[0].color = .0, (.10, .095, .09, 1); e[1].position, e[1].color = .6, (.35, .5, .8, 1)
k = e.new(.03); k.color = (.85, .88, .92, 1)
ld = bpy.data.lights.new('sun', 'SUN'); ld.energy, ld.angle = 3.5, .05
lo = bpy.data.objects.new('sun', ld); COL.objects.link(lo); lo.rotation_euler = (.7, .35, .4)
M['Ground'] = mat('Ground', (.16, .16, .16), .9)
add('ground', [(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [(0, 1, 2, 3)], 'Ground')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'Galaxie.blend'))
sc.render.engine = 'BLENDER_EEVEE'; sc.render.resolution_x, sc.render.resolution_y = 1400, 800
sc.view_settings.view_transform = 'AgX'
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); COL.objects.link(cam); sc.camera = cam
cam.data.clip_start = .02
for n, p, t, f in (('front', (5.6, 3.9, 1.7), (.1, 0, .6), 42), ('side', (0, 9.5, 1.1), (0, 0, .68), 55),
                   ('rear', (-5.6, 3.7, 1.8), (-.1, 0, .6), 42), ('nose', (4.6, 1.0, .95), (2.2, .1, .6), 40),
                   ('interior', (-.45, .05, 1.22), (.75, .22, .78), 20), ('wheel', (2.5, 2.6, .7), (1.6, .8, .45), 45)):
    cam.location = p; cam.data.lens = f
    cam.rotation_euler = (V(t) - V(p)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, 'preview', n + '.png')
    bpy.ops.render.render(write_still=True)
print('ALL DONE')
