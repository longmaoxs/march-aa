#!/usr/bin/env python3
"""剖面图：把轴测模型沿一个竖直面剖开，画成正投影剖面（含剖切填充 + 45° 剖面线）。

    python scripts/section.py --json assets/samples/nanchansi.json --out out/section.png
        --axis y --at 0          # 横剖：切在 y=0（明间中线），向 +y 看
        --axis x --at 0          # 纵剖：切在 x=0，向 +x 看

只有剖切面之后的实体被保留；被切开的面画成实填 + 剖面线，没被切到的部分只描轮廓。
"""
import argparse
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import structure_plate as SP

PAPER = (250, 249, 246)
INK = (32, 36, 40)
INK2 = (86, 92, 98)
INK3 = (138, 144, 150)
ACCENT = (168, 62, 48)
CUT_FILL = (236, 229, 216)          # 剖切面填充（比纸色暗一档）
CUT_HATCH = (176, 166, 150)

# 各类构件的剖面线间距（米）
HATCH_STEP = {'body': 0.20, 'mass': 0.13, 'accent': 0.16, 'screen': 0.12, 'fill': 0.20}


# ---------------------------------------------------------------- 几何
def _pt(fac):
    return SP._fs(fac)[0]


def clip_plane(quad, axis, at, keep='ge'):
    """按平面 axis=at 裁剪多边形，保留 keep 侧（ge: 坐标 >= at）。"""
    k = 1 if axis == 'y' else 0

    def inside(p):
        d = p[k] - at
        return d >= -1e-9 if keep == 'ge' else d <= 1e-9

    def inter(a, b):
        da, db = a[k] - at, b[k] - at
        t = 0.0 if abs(da - db) < 1e-12 else da / (da - db)
        return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

    out, n = [], len(quad)
    for i in range(n):
        a, b = quad[i], quad[(i + 1) % n]
        ia, ib = inside(a), inside(b)
        if ia:
            out.append(a)
        if ia != ib:
            out.append(inter(a, b))
    # 去掉退化点
    clean = []
    for p in out:
        if not clean or math.dist(p, clean[-1]) > 1e-6:
            clean.append(p)
    if len(clean) >= 3 and math.dist(clean[0], clean[-1]) < 1e-6:
        clean.pop()
    return clean


def cut_loops(faces, axis, at):
    """把所有面的剖切交线拼成闭合环（实体闭合，环自然闭合）。"""
    k = 1 if axis == 'y' else 0
    segs = []
    for fac in faces:
        q, kind, meta = SP._fs(fac)
        pts = []
        n = len(q)
        for i in range(n):
            a, b = q[i], q[(i + 1) % n]
            da, db = a[k] - at, b[k] - at
            if (da > 1e-9 and db < -1e-9) or (da < -1e-9 and db > 1e-9):
                t = da / (da - db)
                pts.append(tuple(a[j] + (b[j] - a[j]) * t for j in range(3)))
        if len(pts) < 2 and all(abs(p[k] - at) < 1e-9 for p in q):
            pts = list(q)                     # 面正好躺在剖切面上
        if len(pts) >= 2:
            segs.append((pts[0], pts[-1], kind, (meta or {}).get('part') or ''))
    if not segs:
        return []

    def kp(p):
        return (round(p[0], 3), round(p[1], 3), round(p[2], 3))

    pt_of, adj = {}, {}
    for a, b, kind, pn in segs:
        ka, kb = kp(a), kp(b)
        if ka == kb:
            continue
        pt_of[ka], pt_of[kb] = a, b
        adj.setdefault(ka, []).append((kb, kind, pn))
        adj.setdefault(kb, []).append((ka, kind, pn))

    used, loops = set(), []
    for ka in list(adj.keys()):
        for (kb, kind, pn) in adj[ka]:
            e0 = (ka, kb) if ka < kb else (kb, ka)
            if e0 in used:
                continue
            used.add(e0)
            loop = [ka, kb]
            prev, cur = ka, kb
            guard = 0
            while cur != ka and guard < 500:
                guard += 1
                nxt = None
                for (k2, kd, p2) in adj.get(cur, []):
                    if k2 != prev:
                        nxt = (k2, kd, p2)
                        break
                if not nxt:
                    break
                e1 = (cur, nxt[0]) if cur < nxt[0] else (nxt[0], cur)
                if e1 in used:
                    break
                used.add(e1)
                loop.append(nxt[0])
                prev, cur = cur, nxt[0]
            if len(loop) >= 4 and loop[-1] == loop[0]:
                loops.append(([pt_of[q_] for q_ in loop[:-1]], kind, pn))
    return loops


# ---------------------------------------------------------------- 画
def hatch(dr, poly, step_px, col, w=1, angle=45.0):
    """在屏幕坐标多边形内画等距剖面线。"""
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    if not xs:
        return
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    diag = math.hypot(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    n = int(diag / max(2.0, step_px)) + 2
    for i in range(-n, n + 1):
        off = i * step_px
        px, py = cx - sa * off, cy + ca * off          # 线上一点
        dx, dy = ca, sa
        L = diag
        a = (px - dx * L, py - dy * L)
        b = (px + dx * L, py + dy * L)
        # 与多边形求交
        hits = []
        m = len(poly)
        for j in range(m):
            p, q = poly[j], poly[(j + 1) % m]
            d1 = (q[0] - p[0]) * (a[1] - p[1]) - (q[1] - p[1]) * (a[0] - p[0])
            d2 = (q[0] - p[0]) * (b[1] - p[1]) - (q[1] - p[1]) * (b[0] - p[0])
            d3 = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
            d4 = (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])
            if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
                t = d1 / (d1 - d2) if abs(d1 - d2) > 1e-9 else 0.0
                hits.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        hits.sort()
        for j in range(0, len(hits) - 1, 2):
            dr.line([hits[j], hits[j + 1]], fill=col, width=w)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--theme', default=None, help='配色主题（assets/themes/*.json）')
    ap.add_argument('--axis', default='y', choices=['x', 'y'])
    ap.add_argument('--at', type=float, default=0.0)
    ap.add_argument('--size', default='2400x1700')
    ap.add_argument('--title', default='')
    ap.add_argument('--scale', default='1:50')
    ap.add_argument('--near', type=float, default=3.2,
                    help='只画剖切面之后 near 米内的构件（远处山花/撒头会压住剖面线）')
    a = ap.parse_args()

    W, H = [int(v) for v in a.size.lower().split('x')]
    job = json.load(open(a.json, encoding='utf-8'))
    SP.load_theme(SP.theme_path(getattr(a, 'theme', None) or job.get('theme', 'default')))
    model = SP.BUILDERS[job['family']](job.get('params', {}))

    faces = model['faces']
    kx = 1 if a.axis == 'y' else 0            # 剖切轴的坐标分量
    # 视图：axis=y → 向 +y 看，u=x, v=-z；axis=x → 向 +x 看，u=-y, v=-z
    def proj(p):
        return (p[0], -p[2]) if a.axis == 'y' else (-p[1], -p[2])

    kept = []
    for fac in faces:
        q, kind, meta = SP._fs(fac)
        # 脊饰（鸱尾/脊脚/宝顶）在脊的两端，剖面切不到它；
        # 若照画，它会在脊顶投影成一根竖棍，读起来像多长了个构件 → 不参与剖面
        if (meta or {}).get('part') in ('正脊', '脊饰', '宝顶'):
            _xs = [pt[kx] for pt in q]
            if min(_xs) > a.at or max(_xs) < a.at:
                continue
        cq = clip_plane(q, kx, a.at, keep='ge')
        if len(cq) >= 3:
            depth = sum(p[kx] for p in cq) / len(cq)
            if a.near <= 0 or depth <= a.at + a.near:
                kept.append((depth, cq, kind, meta))

    # 视图范围
    us, vs = [], []
    for _, cq, _, _ in kept:
        for p in cq:
            u, v = proj(p)
            us.append(u); vs.append(v)
    if not us:
        raise SystemExit('剖面为空：检查 --at')
    umin, umax, vmin, vmax = min(us), max(us), min(vs), max(vs)

    _vert = H > W * 1.05                    # 竖版（4:3 竖幅）单独一套留白
    if _vert:
        pad_l, pad_r, pad_t, pad_b = int(W * 0.10), int(W * 0.20), int(H * 0.095), int(H * 0.175)
    else:
        pad_l, pad_r, pad_t = int(W * 0.115), int(W * 0.05), int(H * 0.16)
        pad_b = int(H * 0.16)
    k = min((W - pad_l - pad_r) / max(1e-6, umax - umin),
            (H - pad_t - pad_b) / max(1e-6, vmax - vmin))
    ox = pad_l + ((W - pad_l - pad_r) - k * (umax - umin)) * 0.5 - k * umin
    oy = pad_t + ((H - pad_t - pad_b) - k * (vmax - vmin)) * 0.5 - k * vmin

    def S(p):
        u, v = proj(p)
        return (ox + k * u, oy + k * v)

    img = Image.new('RGB', (W, H), PAPER)
    dr = ImageDraw.Draw(img)

    # 1) 被剖到面之后的实体：淡填 + 细轮廓（远→近）
    kept.sort(key=lambda t: -t[0])
    for depth, cq, kind, meta in kept:
        poly = [S(p) for p in cq]
        if kind == 'accent':
            fill = (238, 226, 222)
        elif kind == 'mass':
            fill = (240, 236, 227)
        elif kind == 'screen':
            fill = (244, 241, 233)
        else:
            fill = (245, 242, 235)
        dr.polygon(poly, fill=fill)
        dr.line(poly + [poly[0]], fill=(120, 126, 132), width=2)

    # 2) 剖切：把剖切交线光栅化成掩膜 —— 从边界泛洪得到内部，内部填色 + 45° 剖面线
    #    薄壳（屋面/脊/门窗）只描粗线，填充会变成一块假厚度。
    THIN = ('屋面', '正脊', '脊饰', '宝顶', '门窗')
    seg_thin, seg_solid = [], []
    for fac in faces:
        q, kind, meta = SP._fs(fac)
        pn = (meta or {}).get('part') or ''
        pts = []
        n = len(q)
        for t in range(n):
            p0, p1 = q[t], q[(t + 1) % n]
            da, db = p0[kx] - a.at, p1[kx] - a.at
            if abs(da) <= 1e-9:                     # 顶点正好落在剖切面上（采样点常有 x=0）
                pts.append(p0)
            elif (da > 0) != (db > 0):
                tt = da / (da - db)
                pts.append(tuple(p0[j] + (p1[j] - p0[j]) * tt for j in range(3)))
        # 与剖切面共面的面（零厚度墙板）不参与填充，否则整间屋子会被当成实体
        _u = []
        for _p in pts:
            if not any(abs(_p[j] - _q[j]) < 1e-7 for j in range(3) for _q in _u if
                       all(abs(_p[j] - _q[j]) < 1e-7 for j in range(3))):
                _u.append(_p)
        pts = _u
        if len(pts) < 2:
            continue
        if len(pts) >= 2:
            (seg_thin if pn in THIN else seg_solid).append((pts[0], pts[-1], pn))

    def _fill_mask(segs, w_px):
        m = Image.new('L', (W, H), 255)
        dm = ImageDraw.Draw(m)
        for a3, b3, _pn in segs:
            dm.line([S(a3), S(b3)], fill=0, width=w_px)
        # 从四角泛洪：留在里面的白色就是实体内部
        for pt0 in ((0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1)):
            if m.getpixel(pt0) == 255:
                ImageDraw.floodfill(m, pt0, 128)
        return m

    if seg_solid:
        mask = _fill_mask(seg_solid, 5)
        img.paste(Image.new('RGB', (W, H), CUT_FILL), (0, 0), mask.point(lambda v: 255 if v == 255 else 0))
        hl = Image.new('RGB', (W, H), PAPER)
        dh = ImageDraw.Draw(hl)
        step = max(7.0, k * 0.19)
        for d in range(-H, W + H, int(step)):
            dh.line([(d, 0), (d + H, H)], fill=CUT_HATCH, width=2)
        img.paste(hl, (0, 0), mask.point(lambda v: 255 if v == 255 else 0))
        dr = ImageDraw.Draw(img)
        for a3, b3, _pn in seg_solid:
            dr.line([S(a3), S(b3)], fill=INK, width=4)
    for a3, b3, _pn in seg_thin:
        try:
            dr.line([S(a3), S(b3)], fill=INK, width=max(5, int(k * 0.06)))
        except Exception:
            pass

    # 2.5) 构件标注：按 part 取剖后可见的包围盒，右缘引出
    LAB = [('屋面', '屋面'), ('梁架', '梁架'), ('斗拱', '斗栱'),
           ('柱身', '柱身'), ('台基', '台基')]
    box = {}
    for _, cq, kind, meta in kept:
        pn = (meta or {}).get('part') or ''
        if not pn:
            continue
        xs_ = [q[0] for q in cq]; ys_ = [q[1] for q in cq]; zs_ = [q[2] for q in cq]
        b = box.get(pn)
        cur = (min(xs_), max(xs_), min(ys_), max(ys_), min(zs_), max(zs_))
        box[pn] = cur if b is None else (min(b[0], cur[0]), max(b[1], cur[1]),
                                         min(b[2], cur[2]), max(b[3], cur[3]),
                                         min(b[4], cur[4]), max(b[5], cur[5]))

    # 每个构件的候选落点 = 它「剖切后可见面」的投影顶点：
    # 这样引线起点一定压在构件自己的线上，不会落在两块构件之间的空气里
    cutpts = {}
    for _, cq, _, meta in kept:
        pn = (meta or {}).get('part')
        if not pn:
            continue
        for q3 in cq:
            uq, vq = proj(q3)
            cutpts.setdefault(pn, []).append((uq, vq))
    marks = []
    for pn, txt in LAB:
        pts3 = cutpts.get(pn)
        if not pts3:
            continue
        uvs = list(pts3)
        if pn == '屋面':        # 薄壳：取最靠右、且偏下的点（檐口），不指脊
            u, v = max(uvs, key=lambda t: t[0] * 0.55 - t[1] * 0.45)
        elif pn == '梁架':
            # 梁架要指到「梁」上：取投影包围盒中心最近的点（中段梁身），
            # 不能取最右（那是椽尾/檐口）也不能取最高（那是脊槫，会和屋面标注撞）
            _cu = (max(t[0] for t in uvs) + min(t[0] for t in uvs)) * 0.5
            _cv = (max(t[1] for t in uvs) + min(t[1] for t in uvs)) * 0.5
            u, v = min(uvs, key=lambda t: ((t[0] - _cu) * 0.8) ** 2 + (t[1] - _cv) ** 2)
        elif pn == '柱身':      # 柱身：最右一列里取竖向中点，别标到柱脚（会和柱础混）
            _umax = max(t[0] for t in uvs); _umin = min(t[0] for t in uvs)
            _colm = [t for t in uvs if t[0] > _umax - (_umax - _umin) * 0.35]
            _vmid = (max(t[1] for t in _colm) + min(t[1] for t in _colm)) * 0.5
            u, v = min(_colm, key=lambda t: abs(t[1] - _vmid))
        elif pn == '斗拱':
            # 斗栱：取最右一列里、竖向居中的点（落在那一朵斗栱的斗身/栱身上）
            _umax = max(t[0] for t in uvs); _umin = min(t[0] for t in uvs)
            _col = [t for t in uvs if t[0] > _umax - (_umax - _umin) * 0.28]
            _vlo, _vhi = max(t[1] for t in _col), min(t[1] for t in _col)
            _vmid = _vlo + (_vhi - _vlo) * 0.58     # 略偏上：落在斗栱身上而不是栌斗底
            u, v = min(_col, key=lambda t: abs(t[1] - _vmid))
        else:
            u, v = max(uvs, key=lambda t: t[0])
        marks.append((oy + k * v, ox + k * u, txt))
    marks.sort()
    # 竖向推开，避免重叠
    gap = int(min(H, W * 1.35) * (0.062 if _vert else 0.052))
    prev = None
    placed = []
    for sy, sx_, txt in marks:
        y_ = sy if prev is None else max(sy, prev + gap)
        prev = y_
        placed.append((y_, sx_, txt))
    lx = W - pad_r + int(W * 0.012)
    if placed:
        _ax_max = max(p[1] for p in placed)
        lx = max(lx, int(_ax_max) + int(W * 0.03))
        lx = min(lx, W - int(W * 0.055))
    f_lab = SP.font('hei', max(22, int(W * 0.0155)))
    for y_, sx_, txt in placed:
        _mid = max(sx_ + int(W * 0.022), lx - int(W * 0.075))
        dr.line([(sx_, y_), (_mid, y_)], fill=(150, 120, 112), width=2)   # 斜出台阶
        dr.line([(_mid, y_), (lx - int(W * 0.012), y_)], fill=(150, 120, 112), width=2)
        dr.ellipse([sx_ - 5, y_ - 5, sx_ + 5, y_ + 5], fill=ACCENT)
        dr.text((lx, y_), txt, font=f_lab, fill=INK, anchor='lm')

    # 2.6) 竖向尺寸链：通高 / 柱高 / 斗栱高（取 job 参数，与模型一致）
    def zv(z):
        return oy + k * (-z)
    _ph = float(job.get('params', {}).get('plat_h', 0.0))
    _colh = float(job.get('params', {}).get('col_h', 0.0))
    _bh = float(job.get('params', {}).get('bracket_h', 0.0)) * _colh
    _H = float(model.get('meta', {}).get('height', 0.0))
    dims = []
    if _H > 0:
        dims.append((0.0, _H, '%.2f' % _H, 0))
    if _colh > 0:
        dims.append((_ph, _ph + _colh, '%.2f' % _colh, 1))
    if _bh > 0:
        dims.append((_ph + _colh, _ph + _colh + _bh, '%.2f' % _bh, 2))
    xdim = int(W * 0.060) if _vert else (pad_l + int(W * 0.012))
    f_dim = SP.font('hei', max(15, int(W * 0.0082)))
    for z0_, z1_, txt, slot in dims:
        yy0, yy1 = zv(z0_), zv(z1_)
        xx = xdim + slot * int(W * (0.028 if _vert else 0.062))
        dr.line([(xx, yy0), (xx, yy1)], fill=INK3, width=2)
        for yy in (yy0, yy1):
            dr.line([(xx - 9, yy), (xx + 9, yy)], fill=INK3, width=2)
        if _vert:      # 竖版左边距窄：数字竖排在线的左侧
            _yt = (yy0 + yy1) / 2
            dr.text((xx - 9, _yt), txt, font=f_dim, fill=INK3, anchor='rm')
        else:
            dr.text((xx + 12, (yy0 + yy1) / 2), txt, font=f_dim, fill=INK3, anchor='lm')

    # 2.7) 水平尺寸链：进深（本剖面横向就是进深方向）
    _pv0 = job.get('params', {})
    _dby = int(_pv0.get('depth_bays', 0) or 0)
    _bayd = float(_pv0.get('bayd', 0) or 0)
    if _dby and _bayd:
        _hd = _dby * _bayd * 0.5
        _ybase = zv(0.0) + int(H * 0.062)
        _xa, _xb = ox + k * (-_hd), ox + k * (_hd)
        dr.line([(_xa, _ybase), (_xb, _ybase)], fill=INK3, width=2)
        for _x in (_xa, _xb):
            dr.line([(_x, _ybase - 9), (_x, _ybase + 9)], fill=INK3, width=2)
        dr.text(((_xa + _xb) / 2, _ybase + int(H * 0.020)),
                '进深 %d 架 × %.2f m = %.2f m' % (_dby, _bayd, _dby * _bayd),
                font=f_dim, fill=INK3, anchor='mm')

    # 3) 图面标注：轴名、标题、比例尺
    try:
        f_t = ImageFont.truetype(str(SP._pick_font('kai')), int(H * 0.052))
        f_s = ImageFont.truetype(str(SP._pick_font('hei')), int(H * 0.024))
        f_xs = ImageFont.truetype(str(SP._pick_font('hei')), int(H * 0.019))
        f_n = ImageFont.truetype(str(SP._pick_font('num')), int(H * 0.024))
    except Exception:
        f_t = f_s = f_n = f_xs = ImageFont.load_default()

    ttl = a.title or (job.get('title') or job.get('family', ''))
    axis_name = '纵剖面（切于 y=%g，向 +y 看）' % a.at if a.axis == 'y' else \
                '横剖面（切于 x=%g，向 +x 看）' % a.at
    dr.text((pad_l, int(H * 0.045)), ttl, font=f_t, fill=INK)
    dr.text((pad_l, int(H * 0.045) + int(H * 0.062)), axis_name, font=f_s, fill=INK2)

    # 比例尺 2 m
    sx, sy = pad_l, H - (int(H * 0.055) if _vert else int(H * 0.085))
    L = k * 2.0
    dr.line([(sx, sy), (sx + L, sy)], fill=INK, width=3)
    for xx in (sx, sx + L):
        dr.line([(xx, sy - 8), (xx, sy + 8)], fill=INK, width=3)
    dr.text((sx, sy + 12), '0', font=f_n, fill=INK3)
    dr.text((sx + L - 30, sy + 12), '2 m', font=f_n, fill=INK3)
    if _vert:
        dr.text((W - int(W * 0.045), H - int(H * 0.145)), a.scale,
                font=f_n, fill=INK3, anchor='rm')
        pass
    else:
        dr.text((W - pad_r - 300, H - int(H * 0.072)), 'march-aa · ' + a.scale,
                font=f_s, fill=INK3)
    if _H > 0:
        _pv = job.get('params', {})
        if _vert:
            # 图上已标：通高 / 柱高 / 斗栱高（左）与进深（下）。这里只补量不到的「面阔」+ 单位
            if _pv.get('bays') and _pv.get('bay'):
                dr.text((pad_l, H - int(H * 0.128)),
                        '面阔 %d 间 × %.2f m（垂直纸面，图中量不到）'
                        % (int(_pv['bays']), float(_pv['bay'])),
                        font=f_s, fill=INK3)
            dr.text((pad_l, H - int(H * 0.092)), '单位 m　·　横剖面切于 x=%.2f，向 +x 看' % float(a.at),
                    font=f_s, fill=INK3)
            dr.text((pad_l, H - int(H * 0.150)),
                    '减柱造：明间缝无内柱，六椽栿→四椽栿→平梁 逐级转递',
                    font=f_xs, fill=INK3)
        else:
            _t = '通高 %.2f m' % _H
            if _pv.get('bays') and _pv.get('bay'):
                _t += '　面阔 %d 间 × %.2f m' % (int(_pv['bays']), _pv['bay'])
            if _pv.get('depth_bays') and _pv.get('bayd'):
                _t += '　进深 %d 架 × %.2f m' % (int(_pv['depth_bays']), _pv['bayd'])
            dr.text((sx + L + 110, sy + 14), _t, font=f_s, fill=INK3)

    # logo：与爆炸图同一套（右对齐，图标贴右边界）
    try:
        _mk = Image.open(str(Path(__file__).resolve().parent.parent /
                             'assets/brand/mark.png')).convert('RGBA')
        _seal = int(W * 0.030)
        _S2 = img.width / float(W)
        _mk = _mk.resize((int(_seal * _S2), int(_seal * _S2)), Image.LANCZOS)
        _lgx, _lgy = W - int(W * 0.045) - _seal, H - int(H * 0.175) - _seal
        img.paste(_mk, (int(_lgx * _S2), int(_lgy * _S2)), _mk)
        _dr2 = ImageDraw.Draw(img)
        _dr2.text((_lgx - int(W * 0.012), _lgy + _seal * 0.34), 'march-aa',
                  font=SP.font('hei', max(16, int(W * 0.0125))), fill=INK, anchor='rm')
        _dr2.text((_lgx - int(W * 0.012), _lgy + _seal * 0.86),
                  '古建构造关系轴测 · structure view',
                  font=SP.font('hei', max(13, int(W * 0.0092))), fill=INK3, anchor='rm')
    except Exception as _e:
        print('logo skipped:', _e)

    img.save(a.out)
    print('saved:', a.out, img.size)


if __name__ == '__main__':
    main()
