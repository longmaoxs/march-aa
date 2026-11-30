#!/usr/bin/env python3
"""铺作大样：真立面（u=x, v=−z）+ 轴测小图 + 材分° 尺寸 + 构件编号。

用法：
  python scripts/make_puzuo_sheet.py --json assets/samples/nanchansi.json --out out/puzuo.png
"""
import argparse, json, math, os, sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent))
import structure_plate as SP
import zdraw

W, H = 3000, 2120                      # A3 横版 300dpi 近似
FEN_TOTAL = SP.FEN_TOTAL


class Elev:
    """侧样投影：u 取"沿檐面的垂直方向"，v = −z。

    柱头铺作长在四条檐上：前后檐（|y|≈hd）的铺作用 u=−y 才看出跳，
    两山（|x|≈hw）的铺作要用 u=−x —— 取错轴，华栱会被压成一块方板。
    """

    def __init__(self, k, ox, oy, axis='y'):
        self.k, self.ox, self.oy, self.axis = k, ox, oy, axis

    def pt(self, p):
        u = -p[1] if self.axis == 'y' else -p[0]
        return (self.ox + self.k * u, self.oy - self.k * p[2])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--theme', default=None)
    ap.add_argument('--pick', default='斗拱[1]', help='取哪一朵（默认第 1 个实例）')
    ap.add_argument('--size', default='3000x2120')
    ap.add_argument('--no-header', action='store_true')
    ap.add_argument('--no-axo', action='store_true')
    a = ap.parse_args()
    global W, H
    W, H = [int(v) for v in a.size.lower().split('x')]

    job = json.load(open(a.json, encoding='utf-8'))
    SP.load_theme(SP.theme_path(a.theme or job.get('theme', 'default')))
    job['pick'] = a.pick
    model = SP.build_model(job)
    faces = [f for f in model['faces'] if SP._fs(f)[2].get('id') in (SP.KEEP[0] or set())]
    if not faces:
        raise SystemExit('没抽到构件：%s' % a.pick)

    # 材分° 标定：铺作总高 = 95 分°
    zs = [p[2] for f in faces for p in SP._fs(f)[0]]
    xs = [p[0] for f in faces for p in SP._fs(f)[0]]
    ys = [p[1] for f in faces for p in SP._fs(f)[0]]
    z0, z1 = min(zs), max(zs)
    F = (z1 - z0) / FEN_TOTAL

    cv = SP.Canvas(W, H)
    ts = SP._ts(W, H)
    S = cv.img.width / float(cv.w)
    dr = cv.dr

    # ── 标题
    f_t = SP.font('kai', int(96 * ts))
    f_s = SP.font('hei', int(40 * ts))
    f_l = SP.font('hei', int(30 * ts))
    f_n = SP.font('num', int(30 * ts))
    mx = int(150 * ts)
    top = int(120 * ts)
    if not a.no_header:
        cv.poly([(mx, top), (mx + int(14 * ts), top), (mx + int(14 * ts), top + int(120 * ts)),
                 (mx, top + int(120 * ts))], SP.ACCENT, None, 0)
    if not a.no_header:
        cv.text(mx + int(46 * ts), top + int(8 * ts),
                (job.get('title') or '').split('·')[0].strip() + ' · 柱头铺作', f_t, SP.INK)
    if not a.no_header:
        cv.text(mx + int(46 * ts), top + int(112 * ts),
                '五铺作双抄偷心造 · 材厚 10 分°（二等材）· 侧样', f_s, SP.ACCENT)

    # ── 侧样（铺作侧样是看"出跳"的唯一正确视图）：u = −y（檐外向右）、v = −z
    ex0, ex1 = mx, int(W * 0.62)
    ey0, ey1 = int(H * 0.20), int(H * 0.86)
    # 这朵铺作在哪条檐上？决定侧样的投影轴（取错轴华栱会被压成方板）
    _ps = [p for f in faces for p in SP._fs(f)[0]]
    _cx = sum(p[0] for p in _ps) / len(_ps)
    _cy = sum(p[1] for p in _ps) / len(_ps)
    _hw = float((job.get('params') or {}).get('bays', 3)) * \
        float((job.get('params') or {}).get('bay', 3.87)) / 2.0
    _axis = 'y' if abs(_cy) > _hw * 0.5 else 'x'
    _us = [(-p[1] if _axis == 'y' else -p[0]) for p in _ps]
    bw = max(1e-6, (max(_us) - min(_us)))
    bh = max(1e-6, (z1 - z0))
    k = min((ex1 - ex0) / bw * 0.82, (ey1 - ey0) / bh * 0.86)
    # 注意：v = oy − k·z，所以要按 z1（顶）反算 oy，否则 z≈5 m 的构件会跑到画布外
    ox = ex0 + ((ex1 - ex0) - k * bw) * 0.5 - k * min(_us)
    _y_top = ey0 + ((ey1 - ey0) - k * bh) * 0.5
    oy = _y_top + k * z1
    ax = Elev(k, ox, oy, axis=_axis)
    sub = dict(model, faces=faces)
    zdraw.paint(cv, faces, ax, depth_w=((0, -1.0, 0) if _axis == 'y' else (-1.0, 0, 0)))

    # ── 右上：轴测小图
    if not a.no_axo:
        ax0, ax1 = int(W * 0.70), W - int(90 * ts)
        ay0, ay1 = int(H * 0.30), int(H * 0.74)
        umin, vmin, umax, vmax = SP._uv_bbox(sub)
        k2 = min((ax1 - ax0) / max(1e-6, umax - umin),
                 (ay1 - ay0) / max(1e-6, vmax - vmin)) * 0.92
        ax2 = SP.Axo(k=k2, zk=0.95,
                     ox=ax0 - k2 * umin + ((ax1 - ax0) - k2 * (umax - umin)) * 0.5,
                     oy=ay0 - k2 * vmin + ((ay1 - ay0) - k2 * (vmax - vmin)) * 0.5)
        zdraw.paint(cv, faces, ax2, depth_w=(0.62, 0.62, 0.48))
        cv.text((ax0 + ax1) // 2, ay1 + int(26 * ts), '轴测', f_l, SP.INK3, anchor='mt')

    # ── 剖切端面：沿檐面的构件（泥道栱/柱头枋/牛脊枋/橑檐枋）被剖到，端面打 45° 剖面线
    _cut_members = ('泥道栱', '柱头枋', '牛脊枋', '橑檐枋')
    for f in faces:
        q, kd, mt = SP._fs(f)
        if mt.get('member') not in _cut_members:
            continue
        # 只取"正对观察方向"的那张端面（法向≈檐面方向），其余是侧面
        us = [ax.pt(p)[0] for p in q]
        vs = [ax.pt(p)[1] for p in q]
        if max(us) - min(us) > k * 0.30 or max(vs) - min(vs) < 2:
            continue
        x0, x1 = min(us), max(us)
        y0, y1 = min(vs), max(vs)
        _step = max(6.0, k * 0.014)
        yy = y0
        while yy < y1:
            cv.line([(x0, yy), (x1, yy + (x1 - x0) * 0.6)], SP.INK3, 1.1)
            yy += _step

    # ── 构件编号（按 member 归组，取该组在立面里的最右点做锚）
    from collections import OrderedDict
    groups = OrderedDict()
    for f in faces:
        q, kd, mt = SP._fs(f)
        nm = mt.get('member')
        if not nm:
            continue
        for p in q:
            groups.setdefault(nm, []).append(p)
    order = ['栌斗', '泥道栱', '华栱（第一跳）', '交互斗', '华栱（第二跳）',
             '散斗', '橑檐枋', '柱头枋', '驼峰·皿板', '牛脊枋']
    f_mark = SP.font('hei', int(30 * ts))
    f_num = SP.font('num', int(30 * ts))
    lx = int(W * 0.66)
    rows = []
    for nm in order:
        ps = groups.get(nm)
        if not ps:
            continue
        us = [ax.pt(p)[0] for p in ps]
        vs = [ax.pt(p)[1] for p in ps]
        # 锚点：这一组里"最靠右（出跳端）"的那一点
        i = max(range(len(ps)), key=lambda j: us[j])
        rows.append((nm, us[i], vs[i]))
    rows.sort(key=lambda t: t[2])
    last_y = -10 ** 9
    S2 = W / float(W)
    for i, (nm, ux, uy) in enumerate(rows, 1):
        ty = max(uy, last_y + int(46 * ts))
        last_y = ty
        cv.line([(ux, uy), (lx - int(26 * ts), ty)], (150, 120, 112), 2)
        cv.ellipse(ux, uy, 4, 4, fill=SP.ACCENT)
        cv.ellipse(lx, ty, int(22 * ts), int(22 * ts), outline=SP.ACCENT, lw=2.2)
        cv.text(lx, ty, str(i), f_num, SP.ACCENT, anchor='mm')
        cv.text(lx + int(40 * ts), ty, nm, f_mark, SP.INK, anchor='lm')

    # ── 尺寸链（按图上像素反算：1 分° = k * F 像素）
    Fm = (z1 - z0) / 95.0
    pxf = k * Fm
    f_dim2 = SP.font('hei', int(24 * ts))
    _ps2 = [ax.pt(p) for p in _ps]
    u_c = ax.pt((_cx, _cy, 0))[0]             # 这朵铺作的柱心（不是原点！）
    v_bot = max(v for (_, v) in _ps2)
    v_top = min(v for (_, v) in _ps2)
    u_min = min(u for (u, _) in _ps2)
    # 水平：出跳 27 / 20 分°
    yb = min(v_bot + int(34 * ts), int(H * 0.862))
    _u_prev = u_c
    for fen, lbl in ((27, '27 分°'), (47, '20 分°')):
        ux = u_c + pxf * fen
        cv.line([(_u_prev, yb), (ux, yb)], SP.INK3, 2)
        for uu in (_u_prev, ux):
            cv.line([(uu, yb - int(7 * ts)), (uu, yb + int(7 * ts))], SP.INK3, 1.6)
        cv.text((_u_prev + ux) / 2, yb + int(8 * ts), lbl, f_dim2, SP.INK3, anchor='mt')
        _u_prev = ux
    cv.line([(u_c, yb - int(16 * ts)), (u_c, v_top)], SP.INK3, 1.2)
    # 竖直：栌斗 20 / 足材 21 / 单材 15
    xl = u_min - int(46 * ts)
    for (f0, f1, lbl) in ((0, 20, '20'), (20, 41, '足材 21'), (51, 66, '单材 15')):
        y0 = ax.pt((0, 0, z0 + f0 * Fm))[1]
        y1 = ax.pt((0, 0, z0 + f1 * Fm))[1]
        cv.line([(xl, y0), (xl, y1)], SP.INK3, 2)
        for yy in (y0, y1):
            cv.line([(xl - int(7 * ts), yy), (xl + int(7 * ts), yy)], SP.INK3, 1.6)
        cv.text(xl - int(10 * ts), (y0 + y1) / 2, lbl, f_dim2, SP.INK3, anchor='rm')

    # ── 说明 + 比例尺 + logo
    fy = int(H * 0.895)
    notes = ['南禅寺大殿无补间铺作，仅柱头施斗栱：五铺作双抄偷心造，二等材。',
             '材厚 10 分°（165 mm），单材广 15 分°、足材广 21 分°；栌斗 32×20 分°。',
             '第一跳华栱外跳 27 分°、里转 32 分°；第二跳 20 分°，为四椽栿尾伸出檐外砍成。',
             '偷心造：跳头不放横栱。正心泥道栱上叠两层柱头枋，其上驼峰、皿板、散斗托牛脊枋。']
    f_n2 = SP.font('hei', int(26 * ts))
    for i, t in enumerate(notes):
        cv.text(mx, fy + i * int(40 * ts), t, f_n2, SP.INK2)

    # 比例尺：2 m
    sb = 0.5 * k
    sy = int(H * 0.955)
    sx0 = mx
    cv.line([(sx0, sy), (sx0 + sb, sy)], SP.INK, 3)
    cv.text(sx0, sy + int(30 * ts), '0', f_num, SP.INK3, anchor='mt')
    cv.text(sx0 + sb, sy + int(30 * ts), '0.5 m', f_num, SP.INK3, anchor='mt')

    # logo
    lg = os.path.join(SP._HERE, '..', 'assets', 'brand', 'mark.png')
    if os.path.exists(lg):
        mk = Image.open(lg).convert('RGBA')
        s2 = int(W * 0.030)
        mk = mk.resize((s2, int(mk.height * s2 / mk.width)), Image.LANCZOS)
        cv.img.paste(mk, (W - int(W * 0.045) - mk.width, H - int(H * 0.045) - mk.height), mk)
        cv.text(W - int(W * 0.045) - mk.width // 2 - int(20 * ts),
                H - int(H * 0.045) - mk.height // 2,
                'march-aa', SP.font('num', int(34 * ts)), SP.INK2, anchor='rm')

    cv.img.save(a.out)
    print('saved:', a.out, cv.img.size)


if __name__ == '__main__':
    main()
