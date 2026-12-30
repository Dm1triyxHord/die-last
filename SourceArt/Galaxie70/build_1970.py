"""1970 full-size SportsRoof coupe, built from the measured reference photos. Metres, +X forward, +Z up.
Run: blender --background --factory-startup --python build_1970.py
Shares mesh helpers, interior and chassis code with ../Galaxie/build_car.py.
"""
import bpy, math, os, sys
from mathutils import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HERE, '..', 'Galaxie', 'build_car.py'), encoding='utf-8').read()
part = lambda a, b: SRC[SRC.index('- ' + a + '\n'):SRC.index('- ' + b + '\n')].split('\n', 1)[1].rsplit('\n', 1)[0]
exec(SRC[:SRC.index('- body surface\n')].rsplit('\n', 1)[0].replace("os.path.abspath(__file__)", "os.path.join(HERE, 'x')"))


def recolor(n, c, r, me=0.):
    b = next(x for x in M[n].node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = r; b.inputs['Metallic'].default_value = me


recolor('Paint', (.020, .038, .024), .25, .35)
recolor('Vinyl', (.40, .43, .36), .5)
recolor('Carpet', (.03, .045, .03), .95)
M['RoofVinyl'] = mat('RoofVinyl', (.020, .023, .020), .72)
M['Alloy'] = mat('Alloy', (.55, .56, .57), .3, .95)

# ---------------------------------------------------------------- measurements (side photo pixels -> metres)
SPX, WB, RW = 225.5, 3.073, .34
FX, RX, AZ, TRACK = WB / 2, -WB / 2, RW, .80
X = lambda px: WB / 2 - (px - 287) / SPX
Z = lambda px, py: RW + .96 * (690 - .02453 * (px - 287) - py) / SPX
T = lambda pts: sorted((X(a), Z(a, b)) for a, b in pts)
HOODC = T([(35, 575), (60, 567), (100, 560), (118, 553), (135, 546), (200, 535), (300, 522), (380, 517), (430, 516)])
SHOULD = T([(35, 579), (100, 568), (150, 561), (300, 548), (430, 540), (600, 533), (870, 528), (1000, 530), (1150, 534), (1222, 540)])
CREASE = T([(35, 607), (300, 600), (450, 593), (800, 583), (1150, 572), (1222, 572)])
ROOF = T([(520, 467), (560, 444), (585, 435), (650, 431), (780, 431), (850, 436), (900, 451), (950, 469), (1000, 487),
          (1050, 503), (1100, 517), (1150, 527), (1200, 533)])
DLO = [(X(a), Z(a, b)) for a, b in [(534, 528), (556, 500), (578, 466), (594, 449), (620, 446), (700, 446), (790, 448), (825, 452),
       (848, 462), (868, 482), (886, 500), (897, 512), (890, 518), (860, 520), (700, 524), (560, 528)]]
BOTT = sorted([(X(35), .37), (X(180), .335), (X(400), .285), (X(880), .285), (X(1060), .40), (X(1235), .47)])
F, R = X(35), -2.64
WID = sorted([(F, .945), (2.2, .975), (1.2, 1.0), (-1.4, 1.0), (-2.2, .975), (R, .945)])


def tab(t, x):
    if x <= t[0][0]: return t[0][1]
    if x >= t[-1][0]: return t[-1][1]
    for i in range(len(t) - 1):
        (a, p), (b, q) = t[i], t[i + 1]
        if x <= b:
            s0 = (q - p) / (b - a)
            m0 = s0 if i == 0 else (q - t[i - 1][1]) / (b - t[i - 1][0])
            m1 = s0 if i + 2 >= len(t) else (t[i + 2][1] - p) / (t[i + 2][0] - a)
            u, h = (x - a) / (b - a), b - a
            return (2 * u**3 - 3 * u**2 + 1) * p + (u**3 - 2 * u**2 + u) * h * m0 + (3 * u**2 - 2 * u**3) * q + (u**3 - u**2) * h * m1


def smooth(a, b, x):
    t = max(0, min(1, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def warp(p):
    """plan-view V of the nose and rake of the tail panel"""
    x, y, z = p
    if x > 1.9: x -= .10 * min(1, abs(y)) ** 1.35 * smooth(1.9, 2.6, p[0])
    if x < -2.2: x += .10 * max(0, min(1.3, (z - .75) / .16)) * smooth(-2.2, -2.6, p[0])
    return V((x, y, z))


# ---------------------------------------------------------------- lower body
def section(x):
    w, sh, cr, z0 = tab(WID, x), tab(SHOULD, x), tab(CREASE, x), tab(BOTT, x)
    dome = .034 * smooth(2.29, 2.20, x) * smooth(.55, .9, x)
    h = lerp(sh + .028, tab(HOODC, x) - dome, smooth(.55, .95, x))
    yd = lerp(.42, .25, max(0, min(1, (x - .9) / 1.3)))
    e = min(1, min(F - x, x - R) / .09)
    k_ = 1 - math.sqrt(max(0, 1 - (1 - e) ** 2)); r = 1 - .035 * k_
    w *= r; sh -= .030 * k_; h -= .026 * k_
    k = [(0, z0), (.6 * w, z0), (.86 * w, z0 + .004), (.915 * w, z0 + .03), (.94 * w, z0 + .10), (.972 * w, cr - .15),
         (.993 * w, cr - .045), (1.0 * w, cr - .010), (1.0 * w, cr + .010), (.990 * w, cr + .06), (.972 * w, lerp(cr, sh, .65)),
         (.945 * w, sh - .013), (.915 * w, sh), (.86 * w, lerp(sh, h, .10)), (.80 * w, lerp(sh, h, .22)),
         (yd + .06, lerp(sh, h, .82)), (yd + .014, lerp(sh, h, .90)), (yd - .012, lerp(sh, h, .92) + dome),
         (yd * .5, lerp(sh, h, .985) + dome), (0, h + dome)]
    k = [(lerp(a, .972 * w, .7 * k_) if 5 <= i <= 10 else a, c) for i, (a, c) in enumerate(k)]
    return [(p.x, p.y) for p in catmull([(a, c, 0) for a, c in k], 3)]


def side_y(x, z):
    s = section(x)[9:37]
    for (a, p), (b, q) in zip(s, s[1:]):
        if p <= z <= q and q > p: return lerp(a, b, (z - p) / (q - p))
    return s[-1][0] if z > s[-1][1] else s[0][0]


def top_z(x, y):
    s = section(x)[36:]; y = abs(y)
    for (a, p), (b, q) in zip(s, s[1:]):
        if b <= y <= a and a > b: return lerp(q, p, (y - b) / (a - b))
    return s[0][1]


ends = [0, .004, .012, .025, .045, .07]
xs = [R + e for e in ends] + [lerp(R + .1, F - .1, i / 110) for i in range(111)] + [F - e for e in ends[::-1]]
vs, fs = [], []
for x in xs:
    s = section(x)
    vs += [(x, y, z) for y, z in s] + [(x, -y, z) for y, z in s[-2:0:-1]]
K = len(vs) // len(xs)
for i in range(len(xs) - 1):
    fs += [(i * K + j, i * K + (j + 1) % K, (i + 1) * K + (j + 1) % K, (i + 1) * K + j) for j in range(K)]
fs += [tuple(range(K)), tuple(range((len(xs) - 1) * K, len(xs) * K))]
body = add('Body', vs, fs, 'Paint')

# ---------------------------------------------------------------- greenhouse surfaces
sy = lambda z: .895 - .205 * max(0, (z - .96) / .40) ** 1.25
drop = lambda x: .050 * smooth(-1.55, -.95, x)
XA0, XA1, XT = X(500), X(578), -2.51         # A-pillar foot, A-pillar head, end of the sails
U0 = lambda x: tab(ROOF, min(x, XA1)) - drop(x)
U = lambda x: lerp(U0(x), tab(SHOULD, x) - .010, smooth(-2.20, -2.50, x))      # sails melt into the deck
ZW = lambda y: 1.060 - .082 * abs(y / .868) ** 1.4                             # windshield base line
Lw = lambda x: tab(SHOULD, x) - .012
grid = lambda n, m: [(i * (m + 1) + j, i * (m + 1) + j + 1, (i + 1) * (m + 1) + j + 1, (i + 1) * (m + 1) + j) for i in range(n) for j in range(m)]


def thick(o, t, off=-1.):
    s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = t; s.offset = off
    return baked(o)


def flip(L, sg): return [V((p[0], sg * p[1], p[2])) for p in L]


glass = []
nx, nv = 90, 14
for sg in (1, -1):
    vv = []
    for i in range(nx + 1):
        for j in range(nv + 1):
            v = j / nv
            x = lerp(lerp(XA0, XA1, v), XT, (i / nx))
            z = lerp(Lw(x), U(x), v)
            vv.append((x, sg * sy(z), z))
    side = thick(add('side', vv, grid(nx, nv), 'RoofVinyl'), .03, 0)
    n = len(DLO)
    loop = [(p.x, p.y) for p in catmull([(a, b, 0) for a, b in DLO], 4, True)]
    n = len(loop)
    cut(side, add('c', [(x, sg * .5, z) for x, z in loop] + [(x, sg * 1.1, z) for x, z in loop],
                  [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], 'Black'))
    cx, cz = sum(p[0] for p in loop) / n, sum(p[1] for p in loop) / n
    sweep('dlotrim', [(x, sg * (sy(z) + .014), z) for x, z in loop], circ(.010, 8, .007), (0, sg, 0), 'Chrome', True)
    # side glass: same surface, a touch inboard, slightly larger than the opening
    gv, gf, rings = [], [], 6
    for r in range(rings):
        s = 1.02 * (1 - r / rings)
        for x, z in loop:
            q = (cx + (x - cx) * s, cz + (z - cz) * s); gv.append((q[0], sg * (sy(q[1]) - .006), q[1]))
    gv.append((cx, sg * (sy(cz) - .006), cz))
    for r in range(rings - 1):
        gf += [(r * n + i, r * n + (i + 1) % n, (r + 1) * n + (i + 1) % n, (r + 1) * n + i) for i in range(n)]
    gf += [((rings - 1) * n + i, (rings - 1) * n + (i + 1) % n, len(gv) - 1) for i in range(n)]
    glass.append(add('sideglass', gv, gf, 'Glass'))
    xs_ = X(780)
    zs = [lerp(Z(780, 523), Z(780, 448), i / 8) for i in range(9)]
    sweep('split', [(xs_, sg * (sy(z) + .001), z) for z in zs], rect(.014, -.010, .008), (0, sg, 0), 'Chrome')
    # sail: crest and inner wall down to the deck
    vv, m = [], 90
    for i in range(m + 1):
        x = lerp(-1.02, XT, i / m); u = U(x); y = sy(u); d = min(top_z(x, .78) - .03, u - .02)
        vv += [(x, sg * a, b) for a, b in ((y + .012, u - .006), (y + .008, u + .006), (y - .010, u + .010), (y - .034, u + .004),
                                          (y - .046, u - .014), (y - .060, lerp(u, d, .5)), (y - .080, d))]
    add('sail', vv, grid(m, 6), 'RoofVinyl')
    sweep('sailtrim', [(x, sg * (sy(U(x)) - .036), U(x) + .006) for x in [lerp(-1.24, -2.42, i / 40) for i in range(41)]],
          circ(.007, 8), (0, 0, 1), 'Chrome')
    sweep('vinyltrim', [(x, sg * (sy(Lw(x) + .030) + .016), Lw(x) + .030 - .012 * smooth(-2.0, -2.45, x)) for x in [lerp(-1.12, -2.45, i / 40) for i in range(41)]],
          circ(.006, 8), (0, sg, 0), 'Chrome')
    drip = [(x, sg * (sy(U(x)) + .014), U(x) - .004) for x in [lerp(XA1, -1.05, i / 40) for i in range(41)]]
    apil = [(lerp(XA0, XA1, v), sg * (sy(lerp(Lw(XA0), U(XA1), v)) + .012), lerp(Lw(XA0), U(XA1), v)) for v in [i / 12 for i in range(12)]]
    sweep('drip', apil + drip, circ(.008, 8), (0, sg, .3), 'Chrome')

nr, nt = 44, 40
ts = [math.sin(math.pi / 2 * (2 * i / nt - 1)) for i in range(nt + 1)]      # denser toward the edges
wst = lambda t: XA1 + .085 * (1 - t * t)
rre = lambda t: -1.09 - .13 * t * t
vv = []
for i in range(nr + 1):
    for t in ts:
        x = lerp(wst(t), rre(t), i / nr); y = sy(U(x))
        vv.append((x, t * (y + .010), tab(ROOF, min(x, XA1)) - drop(x) * abs(t) ** 2.8))
roof = thick(add('Roof', vv, grid(nr, nt), 'RoofVinyl'), .02)
add('Headliner', [(a, b * .985, c - .024) for a, b, c in vv], grid(nr, nt), 'Vinyl')
roofpt = lambda t, f: (lambda x: V((x, t * sy(U(x)), tab(ROOF, min(x, XA1)) - drop(x) * abs(t) ** 2.8)))(wst(t) if f else rre(t))


def pane(top, bot, bulge, nrm):
    """glass between two edge curves plus chrome reveal"""
    n, m, vv = len(top) - 1, 12, []
    for a, b in zip(top, bot):
        for j in range(m + 1):
            v = j / m; vv.append(a.lerp(b, v) + V(nrm) * bulge * 4 * v * (1 - v))
    o = thick(add('pane', vv, grid(n, m), 'Glass'), .004)
    g = [vv[i * (m + 1):(i + 1) * (m + 1)] for i in range(n + 1)]
    loop = [r[0] for r in g] + g[-1][1:-1] + [r[-1] for r in g[::-1]] + g[0][-2:0:-1]
    sweep('reveal', [p + V(nrm) * .006 for p in loop], circ(.012, 8, .008), nrm, 'Chrome', True)
    return o


wt = [i / 24 * 2 - 1 for i in range(25)]
wsb = lambda t: XA0 + .31 * (1 - abs(t) ** 2.2)
glass.append(pane([roofpt(t * .985, True) + V((.004, 0, -.006)) for t in wt],
                  [V((wsb(t), t * .868, ZW(t * .868) + .002)) for t in wt], .022, (.62, 0, .78)))
BLX = -1.56
glass.append(pane([roofpt(t * .93, False) + V((-.004, 0, -.008)) for t in wt],
                  [V((BLX - .02 * (1 - t * t), t * (sy(U(BLX)) - .085), top_z(BLX, t * .7) + .006)) for t in wt], .012, (-.5, 0, .86)))

# ---------------------------------------------------------------- body cuts
ck = [(wsb(t) - .03, t * .845) for t in [i / 10 for i in range(-10, 11)]] + [(-1.0, .845), (-1.25, .70), (-1.50, .64), (-1.50, -.64), (-1.25, -.70), (-1.0, -.845)]
n = len(ck)
cut(body, add('c', [(x, y, .80) for x, y in ck] + [(x, y, 1.6) for x, y in ck],
              [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], 'Vinyl', False))
cut(body, box('c', (-.96, -.80, .335), (.95, .80, .87), 'Carpet'))
cut(body, box('c', (-1.33, -.59, .43), (-.90, .59, .87), 'Vinyl'))


def arch(xc, half, top, nn, flare, z0=.285):
    p = []
    for i in range(49):
        a = math.pi * i / 48
        c, s = math.cos(a), math.sin(a)
        x = xc + half * math.copysign(abs(c) ** (2 / nn), c); z = z0 + (top - z0) * s ** (2 / nn)
        h = (z - z0) / (top - z0)
        if c * flare > 0: x += flare * (1 - h) ** 2
        p.append((x, z))
    return p


ARCH = [arch(X(282), .465, Z(290, 611), 2.6, -.05), arch(X(971), .405, Z(980, 603), 3.4, .05)]
for sg in (1, -1):
    for a in ARCH:
        r = [(a[0][0], .05)] + a + [(a[-1][0], .05)]; n = len(r)
        cut(body, add('c', [(x, sg * .62, z) for x, z in r] + [(x, sg * 1.1, z) for x, z in r],
                      [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], 'Black', False))
        sweep('lip', [(x, sg * (side_y(x, z) + .001), z) for x, z in a if z > tab(BOTT, x) + .012], circ(.008, 8), (0, sg, 0), 'Chrome')
GRZ = (.532, .772); TLZ = (.640, .762)
cut(body, box('c', (F - .13, -.895, GRZ[0]), (2.9, .895, GRZ[1]), 'Black', .02))
cut(body, box('c', (-2.9, -.905, TLZ[0]), (R + .040, .905, TLZ[1]), 'Black', .012))
GAP = rect(.006, -.016, .014)
XD0, XD1 = X(454), X(783)
for sg in (1, -1):
    zt = .955
    pts = [(XD0 - .02 * (1 - (z - .34) / .6), z) for z in [lerp(zt, .36, i / 26) for i in range(27)]] + \
          [(x, .335) for x in [lerp(XD0 - .05, XD1 + .03, i / 20) for i in range(21)]] + \
          [(XD1, z) for z in [lerp(.36, zt, i / 26) for i in range(27)]]
    cut(body, sweep('c', [(x, sg * side_y(x, z), z) for x, z in pts], GAP, (0, sg, 0), 'Black'))
fc = [(X(1062) + .058 * math.cos(a), .852 + .058 * math.sin(a)) for a in [2 * math.pi * i / 36 for i in range(36)]]
cut(body, sweep('c', [(x, side_y(x, z), z) for x, z in fc], rect(.004, -.010, .010), (0, 1, 0), 'Black', True))


def lid(x0, x1, y0, y1, rc=.03):
    p = []
    for cx, cy, a0 in ((x1 - rc, y1 - rc, 0), (x0 + rc, y0 - rc, 90), (x0 + rc, -y0 + rc, 180), (x1 - rc, -y1 + rc, 270)):
        p += [(cx + rc * math.cos(math.radians(a0 + d)), cy + rc * math.sin(math.radians(a0 + d))) for d in range(0, 91, 18)]
    out = []
    for i, a in enumerate(p):
        b = p[(i + 1) % len(p)]; k = max(1, int(math.dist(a, b) / .05))
        out += [(lerp(a[0], b[0], j / k), lerp(a[1], b[1], j / k)) for j in range(k)]
    return [(x, y, top_z(x, y)) for x, y in out]


cut(body, sweep('c', lid(1.03, F - .035, .80, .775), GAP, (0, 0, 1), 'Black', True))
cut(body, sweep('c', lid(R + .06, -1.66, .70, .70), GAP, (0, 0, 1), 'Black', True))

# ---------------------------------------------------------------- side trim
hw = [(-.0065, -.004), (.0065, -.004), (.005, .004), (0, .006), (-.005, .004)]
for sg in (1, -1):
    up = (0, sg, 0)
    for a, b in ((X(47), XD0 + .005), (XD0 - .005, XD1 + .005), (XD1 - .005, X(1222))):
        sweep('spear', [(x, sg * (side_y(x, tab(CREASE, x)) + .001), tab(CREASE, x)) for x in [lerp(a, b, i / 40) for i in range(41)]], hw, up, 'Chrome')
    sweep('belt', [(x, sg * (sy(Lw(x) + .02) + .018), Lw(x) + .016) for x in [lerp(XA0, -1.10, i / 40) for i in range(41)]], circ(.007, 8), up, 'Chrome')
    # door handle and lock
    zh = Z(757, 553); hy = side_y(X(757), zh)
    for px in (741, 775):
        lathe('hbase', [(sg * (hy - .006), .016), (sg * (hy + .020), .013)], (X(px), 0, zh), 'y', 'Chrome', 20)
    box('handle', (X(779), sg * (hy + .026) - .008, zh - .011), (X(735), sg * (hy + .026) + .008, zh + .011), 'Chrome', .006)
    lathe('lock', [(sg * (hy - .004), .012), (sg * (hy + .009), .010)], (X(772), 0, zh - .055), 'y', 'Chrome', 16)
    # rectangular mirror on a slanted stem
    tube('mstem', (.40, sg * .925, .965), (.43, sg * 1.00, 1.045), .009, 'Chrome')
    box('mfoot', (.355, sg * .925 - .016, .960), (.445, sg * .925 + .016, .978), 'Chrome', .006)
    box('mhead', (.405, sg * 1.045 - .078, 1.035), (.462, sg * 1.045 + .078, 1.120), 'Chrome', .013, 4)
    box('mglass', (.4025, sg * 1.045 - .070, 1.043), (.4055, sg * 1.045 + .070, 1.112), 'LensClear')
    # marker lamps
    for xm, zm, L, H, m in ((X(116), Z(116, 666), .060, .022, 'LensAmber'), (-2.43, .588, .055, .020, 'LensRed')):
        y = side_y(xm, zm)
        box('mk', (xm - L - .008, sg * y - .010, zm - H - .007), (xm + L + .008, sg * y + .006, zm + H + .007), 'Chrome', .004)
        box('mkl', (xm - L, sg * y - .008, zm - H), (xm + L, sg * y + .010, zm + H), m, .004)

tube('antenna', (.80, -.875, .985), (.77, -.885, 1.80), .0028, 'Chrome', 8)
box('antfoot', (.775, -.893, .960), (.825, -.857, .990), 'Chrome', .008)

# cowl grille and wipers
for i in range(45):
    y = -.66 + i * .03
    xc = wsb(y / .868) + .050
    box('vent', (xc - .018, y - .009, top_z(xc, y) - .004), (xc + .022, y + .009, top_z(xc, y) + .0025), 'Black')
for y0, sgn in ((-.04, -1), (.62, -1)):
    xp = wsb(y0 / .868) + .035; zp = ZW(y0) - .010
    lathe('wpiv', [(0, .016), (.001, .016)], (xp, y0, zp + .012), 'x', 'Black', 16)
    pts = []
    for i in range(9):
        y = y0 + sgn * .56 * i / 8; xb = wsb(y / .868)
        pts.append((xb + .006 - .004 * i, y, ZW(y) + .034 + .005 * i))
    sweep('wblade', pts, [(-.004, -.009), (.004, -.009), (.004, .007), (-.004, .007)], (.6, 0, .8), 'Black')
    tube('warm', (xp, y0, zp + .02), tuple(V(pts[4]) + V((.008, 0, .010))), .006, 'Black', 8)

# ---------------------------------------------------------------- front end (V shape comes from warp())
zc = sum(GRZ) / 2
ys = [lerp(-.89, .89, i / 48) for i in range(49)]
for i in range(15):
    z = GRZ[0] + .012 + i * .0155
    sweep('mesh', [(F - .085, y, z) for y in ys], rect(.022, -.0028, .0028), (0, 0, 1), 'Black')
for i in range(75):
    y = -.888 + i * .024
    if abs(y) < .42 or abs(y) > .83: box('meshv', (F - .094, y - .002, GRZ[0]), (F - .080, y + .002, GRZ[1]), 'Black')
for z in (zc + .012, zc - .012 - .0):
    for a, b in ((-.425, -.02), (.02, .425)):
        sweep('gbar', [(F - .062, lerp(a, b, i / 12), z + .012 * (1 if z > zc else -1)) for i in range(13)], rect(.018, -.0045, .0045), (0, 0, 1), 'Chrome')
box('gcentre', (F - .075, -.013, GRZ[0] + .004), (F - .030, .013, GRZ[1] - .004), 'Chrome', .005)


def loopyz(x, y1, z0, z1, rc=.02):
    out = []
    for cy, cz, a0 in ((y1 - rc, z1 - rc, 0), (-y1 + rc, z1 - rc, 90), (-y1 + rc, z0 + rc, 180), (y1 - rc, z0 + rc, 270)):
        a = [(x, cy + rc * math.cos(math.radians(a0 + d)), cz + rc * math.sin(math.radians(a0 + d))) for d in range(0, 91, 18)]
        if out:
            p, q = V(out[-1]), V(a[0]); k = max(1, int((q - p).length / .05))
            out += [tuple(p.lerp(q, j / k)) for j in range(1, k)]
        out += a
    return out


sweep('gframe', loopyz(F - .030, .885, GRZ[0] + .008, GRZ[1] - .008), circ(.008, 8), (1, 0, 0), 'Chrome', True)
sweep('gframe2', loopyz(F + .003, .902, GRZ[0] - .004, GRZ[1] + .006), circ(.010, 8), (1, 0, 0), 'Chrome', True)
sweep('hoodlip', [(F + .001, y, GRZ[1] + .030) for y in ys], [(-.012, -.013), (.008, -.012), (.013, 0), (.008, .010), (-.012, .011)], (0, 0, 1), 'Chrome')
for sg in (1, -1):
    for y in (.735, .520):
        c = (0, sg * y, zc)
        lathe('hlcup', [(F - .10, .104), (F - .020, .106), (F - .008, .102), (F - .006, .095), (F - .020, .090), (F - .045, .087)], c, 'x', 'Chrome', 48)
        lathe('hllens', [(F - .040, .089), (F - .022, .083), (F - .012, .065), (F - .006, .038), (F - .004, .010), (F - .004, .0005)], c, 'x', 'LensClear', 40)

BP = [(-.014, -.078), (.012, -.084), (.034, -.066), (.040, -.030), (.036, .010), (.050, .030), (.054, .050), (.044, .072),
      (.016, .082), (-.014, .078), (-.006, .055), (-.006, -.055)]
fb = [(2.40, -.978), (2.47, -.982), (2.55, -.976), (2.622, -.945), (2.650, -.86), (2.656, -.6), (2.656, -.3), (2.656, 0)]
fb = fb + [(x, -y) for x, y in fb[-2::-1]]
sweep('fbumper', catmull([(x, y, .432) for x, y in fb], 6), BP, (0, 0, 1), 'Chrome')
rb = [(-2.53, .975), (-2.58, .974), (-2.622, .955), (-2.645, .86), (-2.650, .6), (-2.650, .3), (-2.650, 0)]
rb = rb + [(x, -y) for x, y in rb[-2::-1]]
sweep('rbumper', catmull([(x, y, .552) for x, y in rb], 6), BP, (0, 0, 1), 'Chrome')
for sg in (1, -1):      # turn signals in the bumper
    box('tsig', (2.66, sg * .60 - .078, .385), (2.698, sg * .60 + .078, .438), 'Black', .010)
    box('tsigl', (2.67, sg * .60 - .066, .393), (2.702, sg * .60 + .066, .430), 'LensAmber', .008)
box('platewell', (2.62, -.19, .325), (2.698, .19, .430), 'Black', .010)
box('plate', (2.700, -.155, .325), (2.712, .155, .425), 'Gauge', .003)
box('valance', (2.52, -.86, .335), (2.62, .86, .40), 'Paint', .02)

# ---------------------------------------------------------------- tail
sweep('tframe', loopyz(R - .002, .905, TLZ[0], TLZ[1] + .002, .014), circ(.008, 8), (-1, 0, 0), 'Chrome', True)
for sg in (1, -1):
    box('tl', (R + .004, sg * .725 - .160, TLZ[0] + .012), (R + .050, sg * .725 + .160, TLZ[1] - .012), 'LensRed', .010)
    sweep('tlf', [(p[0], p[1] + sg * .725, p[2]) for p in loopyz(R + .002, .164, TLZ[0] + .010, TLZ[1] - .010, .012)], circ(.005, 8), (-1, 0, 0), 'Chrome', True)
    for i in range(1, 4):
        z = lerp(TLZ[0] + .012, TLZ[1] - .012, i / 4)
        box('tlb', (R - .001, sg * .725 - .155, z - .0022), (R + .010, sg * .725 + .155, z + .0022), 'Chrome', .001)
    box('rev', (R - .001, sg * .515 - .030, TLZ[0] + .022), (R + .045, sg * .515 + .030, TLZ[1] - .022), 'LensClear', .006)
box('tpanel', (R + .012, -.475, TLZ[0] + .020), (R + .045, .475, TLZ[1] - .020), 'Alloy', .006)
for i in range(5):
    z = lerp(TLZ[0] + .034, TLZ[1] - .034, i / 4)
    box('trib', (R + .008, -.47, z - .003), (R + .02, .47, z + .003), 'Black', .001)
lathe('tlock', [(R - .010, .004), (R - .008, .016), (R + .012, .017)], (0, 0, .835), 'x', 'Chrome', 20)
box('rplate', (R - .055, -.155, .49), (R - .046, .155, .60), 'Gauge', .003)

for o in list(COL.objects):          # nose V and tail rake
    if o in glass: continue
    for v in o.data.vertices:
        if v.co.x > 1.9 or v.co.x < -2.2: v.co = warp(v.co)

# ---------------------------------------------------------------- chassis and interior from the shared source
before = set(COL.objects)
nx_FX, nx_RX, nx_AZ = FX, RX, AZ
FX, RX, AZ = 1.72, -1.30, .355
exec(part('underbody', 'interior'))
for o in set(COL.objects) - before:
    up = 0 if o.name.split('.')[0] in ('rearaxle', 'diff') else .05
    for v in o.data.vertices:
        x = (v.co.x - .21) * 3.073 / 3.02
        v.co.x = x if x > -2.0 else -2.0 + (x + 2.0) * .68
        v.co.z += up - .015 * (up == 0) + .075 * smooth(-1.75, -2.05, v.co.x) * (up > 0)
FX, RX, AZ = nx_FX, nx_RX, nx_AZ
before = set(COL.objects)
SHIFT = -.15
exec(part('interior', 'group: body / glass'))
for o in set(COL.objects) - before:
    for v in o.data.vertices: v.co.x += SHIFT; v.co.z += .035

exec(part('group: body / glass', 'steering wheel (own pivot, axis = local X)').split('gl = finish')[0])
gl = finish(glass, 'SM_Galaxie70_Glass')
rest = [o for o in COL.objects if o is not gl]
rest.sort(key=lambda o: o is not body)
bd = finish(rest, 'SM_Galaxie70_Body')
exec(part('steering wheel (own pivot, axis = local X)', 'wheel (own pivot, outer face = +Y)').replace('SM_Galaxie_', 'SM_Galaxie70_'))
SW_LOC = (SW_LOC[0] + SHIFT, SW_LOC[1], SW_LOC[2] + .035)

# ---------------------------------------------------------------- wheel: steel rim, trim ring, small cap
parts, tw, k = [], .102, .345 / .355
tyre = [(-tw * .80, .190), (-tw, .232), (-tw * 1.07, .272), (-tw * 1.0, .318), (-tw * .87, .337)]
for i in range(6):
    a, b = lerp(-tw * .82, tw * .82, i / 6), lerp(-tw * .82, tw * .82, (i + 1) / 6)
    tyre += [(a + .003, .3445), (b - .003, .3445)] + ([(b - .0025, .336), (b + .0025, .336)] if i < 5 else [])
tyre += [(tw * .87, .337), (tw, .318), (tw * 1.07, .272), (tw, .232), (tw * .80, .190), (-tw * .80, .190)]
parts.append(lathe('tyre', tyre, (0, 0, 0), 'y', 'Rubber', 96))
for i in range(72):       # shoulder tread blocks
    a = 2 * math.pi * i / 72; c, s = math.cos(a), math.sin(a)
    for sg in (1, -1):
        parts.append(sweep('lug', [(.3425 * c, sg * tw * .70, .3425 * s), (.3385 * c, sg * tw * .90, .3385 * s), (.322 * c, sg * tw * 1.0, .322 * s)],
                           rect(.018, -.004, .0035), (c, 0, s), 'Rubber'))
parts.append(lathe('rim', [(-.085, .196), (-.09, .186), (-.05, .172), (.040, .168)], (0, 0, 0), 'y', 'Steel', 72))
parts.append(lathe('rim', [(.018, .150), (.030, .158), (.052, .163), (.074, .176), (.088, .188), (.092, .197), (.084, .201)], (0, 0, 0), 'y', 'Chrome', 72))
parts.append(lathe('disc', [(.004, .150), (.022, .146), (.036, .128), (.040, .108), (.034, .092), (.032, .070)], (0, 0, 0), 'y', 'Alloy', 72))
parts.append(lathe('cap', [(.030, .078), (.044, .077), (.056, .070), (.064, .054), (.068, .030), (.069, .001)], (0, 0, 0), 'y', 'Chrome', 48))
for i in range(12):       # cooling slots
    a = 2 * math.pi * i / 12; c, s = math.cos(a), math.sin(a)
    parts.append(sweep('slot', [(.146 * math.cos(a + d), .0255, .146 * math.sin(a + d)) for d in (-.10, -.05, 0, .05, .10)], circ(.0075, 8, .004), (0, 1, 0), 'Black'))
for i in range(5):
    a = 2 * math.pi * (i + .5) / 5
    parts.append(lathe('nut', [(.030, .009), (.048, .009), (.050, .006)], (.094 * math.cos(a), 0, .094 * math.sin(a)), 'y', 'Chrome', 6))
parts.append(lathe('drum', [(-.095, .03), (-.095, .135), (-.03, .140), (-.025, .05)], (0, 0, 0), 'y', 'Steel', 48))
wh = finish(parts, 'SM_Galaxie70_Wheel')

# ---------------------------------------------------------------- report, export, save, preview
tail = SRC[SRC.index("print('TRIS'"):SRC.index("for n, p, t, f in")]
exec(tail.replace("'Galaxie.blend'", "'Galaxie70.blend'"))
VIEWS = (('front', (4.9, -3.6, 1.65), (.35, 0, .62), 38), ('side', (0, 9.8, 1.0), (0, 0, .70), 55),
         ('rear', (-5.3, -3.3, 2.0), (-.2, 0, .62), 38), ('nose', (4.4, 1.3, 1.0), (2.3, .1, .62), 36),
         ('interior', (-.62, .05, 1.24), (.6, .22, .80), 20), ('top', (-3.6, 1.9, 2.9), (-1.2, 0, .95), 42))
for n, p, t, f in VIEWS:
    cam.location = p; cam.data.lens = f
    cam.rotation_euler = (V(t) - V(p)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, 'preview', n + '.png')
    bpy.ops.render.render(write_still=True)
# orthographic view registered to the side photo (1280x960)
cam.data.type, cam.data.ortho_scale = 'ORTHO', 1280 / SPX
cam.location = (X(640), 12, RW + (690 - .02453 * 353 - 480) / SPX)
cam.rotation_euler = (math.pi / 2, .02453, math.pi)
sc.render.resolution_x, sc.render.resolution_y = 1280, 960
sc.render.filepath = os.path.join(OUT, 'preview', 'ortho.png')
bpy.ops.render.render(write_still=True)
print('ALL DONE')
