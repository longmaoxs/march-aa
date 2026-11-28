"""axo_detail —— 单件详图的轴测渲染：不透明面 + 画家算法 = 真正的隐藏线消除。

为什么不用 structure_plate.draw_model：那张是整建筑的「玻璃罩」画法，面是半透明的
（FILL_BODY=30），所有背面的棱都会透出来。单件详图要的恰恰相反：近处的面把远处的
棱挡住，读者才看得出谁压着谁——这正是「结构特征」能不能看出来的分水岭。

坐标：模型 (x, y, z)，z 向上；页面坐标 mm，原点左上、y 向下。
"""
import math

import archdraw as A

# ── 三档面灰（无渐变、无阴影，只靠三档明度分开朝向）────────────────────
FACE_TOP = (247, 242, 232)     # 朝上的面：最亮
FACE_SIDE = (238, 231, 218)    # 朝前/朝右（面向观者）
FACE_SIDE2 = (228, 219, 204)   # 朝后/朝左（背光）
FACE_DARK = (215, 205, 188)    # 内凹、遮挡面


class Axo(object):
    """30° 等测。k 是 mm/模型单位；zk 是竖向压缩（1.0 = 不压）。"""

    def __init__(self, k, ox, oy, zk=1.0, c=math.cos(math.radians(30)),
                 s=math.sin(math.radians(30))):
        self.k, self.ox, self.oy = k, ox, oy
        self.zk, self.c, self.s = zk, c, s

    def pt(self, p):
        x, y, z = p
        u = (x - y) * self.c
        v = (x + y) * self.s - z * self.zk
        return (self.ox + u * self.k, self.oy + v * self.k)


def _normal(quad):
    (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = quad[0], quad[1], quad[2]
    ax, ay, az = x1 - x0, y1 - y0, z1 - z0
    bx, by, bz = x2 - x0, y2 - y0, z2 - z0
    n = (ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx)
    m = math.sqrt(sum(t * t for t in n)) or 1.0
    return (n[0] / m, n[1] / m, n[2] / m)


def face_color(quad, lit=(-0.55, 0.45, 0.70)):
    """按外法向与光向的点积分三档——只用明度，不画阴影。"""
    nx, ny, nz = _normal(quad)
    d = nx * lit[0] + ny * lit[1] + nz * lit[2]
    if nz > 0.55:
        return FACE_TOP
    if d > 0.30:
        return FACE_SIDE
    if d > -0.25:
        return FACE_SIDE2
    return FACE_DARK


def render(sh, parts, ax, w_out=A.LW_OUT, w_mid=A.LW_MID, cut_parts=()):
    """Axo 用 z 深；Ortho 用视图深度。两者同一套绘制流程。"""
    """parts: [{'faces': [(quad, kind, meta), ...], 'dz': 0.0}]，按 z 抬升后统一排序。

    返回 [(part, (u, v))]：每个 part 的屏幕形心，供编号用。
    """
    flat = []
    for p in parts:
        dz = p.get('dz', 0.0)
        name = p.get('name', '')
        for f in p['faces']:
            quad = f[0]
            q = [(x, y, z + dz) for (x, y, z) in quad]
            depth = (ax.depth(q) if hasattr(ax, 'depth')
                     else sum(u + v + z for (u, v, z) in q) / float(len(q)))
            flat.append((depth, q, name, f[1] if len(f) > 1 else 'body'))
    flat.sort(key=lambda t: t[0])            # 远的先画

    cent = {}
    for depth, q, name, kind in flat:
        pts = [ax.pt(v) for v in q]
        if name in cut_parts:
            sh.cut(pts, w=w_out, spacing_mm=1.0, col=A.INK)
        else:
            sh.face(pts, face_color(q), w=w_mid, col=A.INK)
        c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        cent.setdefault(name, []).append(c)

    return [(n, (sum(c[0] for c in v) / len(v), sum(c[1] for c in v) / len(v)))
            for n, v in cent.items()]


class Ortho(object):
    """正投影：view = front / side / plan，同一套 (x,y,z) 直接压平。"""

    def __init__(self, view, k, ox, oy):
        self.view, self.k, self.ox, self.oy = view, k, ox, oy

    def pt(self, p):
        x, y, z = p
        if self.view == 'front':      # 看 -y 方向（正立面）
            u, v = x, -z
        elif self.view == 'side':     # 看 -x 方向（侧立面）
            u, v = y, -z
        else:                          # 俯视
            u, v = x, y
        return (self.ox + u * self.k, self.oy + v * self.k)

    def depth(self, q):
        x = sum(t[0] for t in q) / len(q)
        y = sum(t[1] for t in q) / len(q)
        z = sum(t[2] for t in q) / len(q)
        if self.view == 'front':
            return -y          # y 大的先画（在后面）
        if self.view == 'side':
            return -x
        return z


def bounds(parts):
    lo = [1e9] * 2
    hi = [-1e9] * 2
    ax = Axo(1.0, 0.0, 0.0)
    for p in parts:
        dz = p.get('dz', 0.0)
        for f in p['faces']:
            for (x, y, z) in f[0]:
                u, v = ax.pt((x, y, z + dz))
                lo[0], hi[0] = min(lo[0], u), max(hi[0], u)
                lo[1], hi[1] = min(lo[1], v), max(hi[1], v)
    return lo, hi


def fit(parts, x0, y0, w, h, zk=1.0):
    """把整组构件装进页面矩形（mm），返回可用的 Axo。"""
    lo, hi = bounds(parts)
    bw, bh = max(1e-6, hi[0] - lo[0]), max(1e-6, hi[1] - lo[1])
    k = min(w / bw, h / bh)
    ox = x0 + (w - bw * k) / 2.0 - lo[0] * k
    oy = y0 + (h - bh * k) / 2.0 - lo[1] * k
    return Axo(k=k, ox=ox, oy=oy, zk=zk)


def cube(x0, y0, z0, x1, y1, z1, name='box'):
    """自测用：一个立方体的 6 个面。"""
    q = [((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)),
         ((x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (x1, y0, z1)),
         ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),
         ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)),
         ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)),
         ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1))]
    return {'name': name, 'faces': [(qq, 'body', {}) for qq in q], 'dz': 0.0}
