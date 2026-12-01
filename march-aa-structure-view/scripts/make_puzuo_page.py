#!/usr/bin/env python3
"""铺作页（1800×2400 正稿）：三联图 —— 装配轴测 / 侧立面 / 半剖轴测。

为什么是三张图：单朵斗栱的"铺好的样子"要靠轴测看，但内部搭接（泥道栱与两跳
华栱怎么十字交叉、驼峰皿板怎么托牛脊枋）在装配轴测里必然被前面的构件挡住。
测绘报告与《中国古建筑计算机制图》的做法都是「立面 + 剖面 + 必要时轴测」三件套，
用剖面看内部，而不是用半透明把线洗淡。

三张图共用一份编号（①–⑪），同一个构件在三张图上都能找到。

用法：
  python scripts/make_puzuo_page.py --json assets/samples/nanchansi.json \
      --pick '斗拱[5]' --out out/puzuo_page.png
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import structure_plate as SP

W, H = 1800, 2400
HERE = Path(__file__).resolve().parent

# 编号：顺序 = 自下而上的构造顺序
NUMBERS = ['栌斗', '泥道栱', '华栱（第一跳）', '交互斗', '华栱（第二跳）',
           '散斗', '橑檐枋', '柱头枋', '皿板', '驼峰', '牛脊枋']

ap = argparse.ArgumentParser()
ap.add_argument('--json', required=True)
ap.add_argument('--out', required=True)
ap.add_argument('--pick', default='斗拱[5]')
ap.add_argument('--title', default='南禅寺大殿 · 唐')
ap.add_argument('--sub', default='柱头铺作 · 五铺作双抄偷心造 · 材厚 10 分°（二等材）')
ap.add_argument('--fur-cap', type=float, default=60.0,
                help='把四椽栿尾截到多少分°（大样图默认 60，0 = 不截）')
a = ap.parse_args()

job = json.load(open(a.json, encoding='utf-8'))
SP.load_theme(SP.theme_path(job.get('theme', 'default')))
P = job.get('params') or {}
col_h = float(P.get('col_h', 3.9))
bh = float(P.get('bracket_h', 0.402)) * col_h
F = bh / 95.0                                  # 1 分° 的米数

if a.fur_cap:
    SP.FUR_CAP_FEN = a.fur_cap                 # 单朵图里不让栿尾拖出 2.4 m

job['pick'] = a.pick
model = SP.build_model(job)
ids = SP.KEEP[0] or set()
faces = [f for f in model['faces'] if SP._fs(f)[2].get('id') in ids]
if not faces:
    raise SystemExit('没抽到构件：%s' % a.pick)

groups = {}
for f in faces:
    groups.setdefault(SP._fs(f)[2].get('member') or '其他', []).append(f)

C, SN, ZK = 0.866, 0.5, 0.95                   # 30° 轴测
CX = sum(q[0] for f in faces for q in SP._fs(f)[0]) / sum(len(SP._fs(f)[0]) for f in faces)
CY = sum(q[1] for f in faces for q in SP._fs(f)[0]) / sum(len(SP._fs(f)[0]) for f in faces)

img = Image.new('RGB', (W, H), SP.PAPER)
dr = ImageDraw.Draw(img, 'RGBA')
ink, ink2, ink3, acc = SP.INK, SP.INK2, SP.INK3, SP.ACCENT


def ft(kind, size):
    return ImageFont.truetype(str(SP._pick_font(kind)), int(size))


f_t, f_s = ft('kai', 112), ft('hei', 44)
f_l, f_n, f_x = ft('hei', 30), ft('num', 30), ft('hei', 26)


def _nrm(q):
    (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = q[0], q[1], q[2]
    ux, uy, uz = x2 - x1, y2 - y1, z2 - z1
    vx, vy, vz = x3 - x1, y3 - y1, z3 - z1
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    L = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0
    return (nx / L, ny / L, nz / L)


def _shade(nrm, base=(206, 186, 162)):
    t = 0.55 * nrm[2] + 0.35 * ((-nrm[0] - nrm[1]) * 0.7071) + 0.10
    t = max(0.0, min(1.0, t))
    return (int(base[0] + 32 * t), int(base[1] + 38 * t), int(base[2] + 44 * t))


def _depth(p):
    return p[0] * 0.62 + p[1] * 0.62 - p[2] * 0.48


def _hatch(pts, spacing=9, color=(70, 74, 80, 190), width=1):
    """在多边形内画 45° 剖面线（用临时遮罩裁切）。"""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1 = int(min(xs)) - 2, int(max(xs)) + 2
    y0, y1 = int(min(ys)) - 2, int(max(ys)) + 2
    w, h = x1 - x0, y1 - y0
    if w <= 1 or h <= 1:
        return
    mask = Image.new('L', (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(p[0] - x0, p[1] - y0) for p in pts], fill=255)
    lay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for i in range(-h, w + h, spacing):
        ld.line([(i, 0), (i + h, h)], fill=color, width=width)
    img.paste(Image.composite(lay, Image.new('RGBA', (w, h), (0, 0, 0, 0)), mask),
              (x0, y0), Image.composite(lay, Image.new('RGBA', (w, h), (0, 0, 0, 0)), mask))


# ── 页眉 ────────────────────────────────────────────────────────────
dr.rectangle([40, 82, 48, 186], fill=acc)
dr.text((86, 70), a.title, font=f_t, fill=ink)
dr.text((86, 196), a.sub, font=f_s, fill=ink2)
dr.line([(56, 282), (W - 56, 282)], fill=(226, 220, 212), width=2)


def panel_title(x, y, s):
    dr.text((x, y), s, font=f_l, fill=ink2)


# ── 图 1：装配轴测 ──────────────────────────────────────────────────
AX = (56, 336, 880, 760)


def render_axo(box, xtra_labels=True):
    bx, by, bw, bh_ = box
    uv = [((q[0] - q[1]) * C, (q[0] + q[1]) * SN - q[2] * ZK) for f in faces for q in SP._fs(f)[0]]
    umin, umax = min(u for u, v in uv), max(u for u, v in uv)
    vmin, vmax = min(v for u, v in uv), max(v for u, v in uv)
    k = min(bw / (umax - umin), bh_ / (vmax - vmin)) * 0.93
    ox = bx + (bw - k * (umax - umin)) / 2 - k * umin
    oy = by + (bh_ - k * (vmax - vmin)) / 2 - k * vmin

    def pr(p):
        return (ox + k * ((p[0] - p[1]) * C), oy + k * ((p[0] + p[1]) * SN - p[2] * ZK))

    for f in sorted(faces, key=lambda f: sum(_depth(q) for q in SP._fs(f)[0]) / 4.0):
        q, kind, meta = SP._fs(f)
        pts = [pr(p) for p in q]
        dr.polygon(pts, fill=_shade(_nrm(q)))
        dr.line(pts + [pts[0]], fill=(30, 34, 38), width=2 if kind == 'body' else 1)
    return pr, k


pr1, k1 = render_axo(AX)
panel_title(AX[0], AX[1] - 34, '图 1　装配轴测（构件都在原位）')


# ── 图 2：侧立面（正投影 u = −y, v = −z） ────────────────────────────
EL = (1010, 336, 734, 760)


def render_elev(box):
    bx, by, bw, bh_ = box
    uv = [(-q[1], -q[2]) for f in faces for q in SP._fs(f)[0]]
    umin, umax = min(u for u, v in uv), max(u for u, v in uv)
    vmin, vmax = min(v for u, v in uv), max(v for u, v in uv)
    k = min(bw / (umax - umin), bh_ / (vmax - vmin)) * 0.99
    ox = bx + (bw - k * (umax - umin)) / 2 - k * umin
    oy = by + (bh_ - k * (vmax - vmin)) / 2 - k * vmin

    def pr(p):
        return (ox + k * (-p[1]), oy + k * (-p[2]))

    # 远（y 大）先画、近（y 小）后画 —— 正投影下也是画家算法
    for f in sorted(faces, key=lambda f: -sum(q[1] for q in SP._fs(f)[0]) / 4.0):
        q, kind, meta = SP._fs(f)
        pts = [pr(p) for p in q]
        dr.polygon(pts, fill=(238, 230, 216))
        dr.line(pts + [pts[0]], fill=(30, 34, 38), width=2 if kind == 'body' else 1)
    return pr, k, ox


pr2, k2, ox2 = render_elev(EL)
panel_title(EL[0], EL[1] - 34, '图 2　侧立面（正投影，看两跳出跳）')

# 材分° 竖向链（栌斗底 0 → 橑檐枋上皮 95）
_z0 = min(q[2] for f in faces for q in SP._fs(f)[0])
_chain = [(0, '0'), (20, '20'), (41, '41'), (51, '51'), (72, '72'),
          (82, '82'), (95, '95')]
_cx = EL[0] + 16
for fen, lab in _chain:
    yy = _z0 + (fen / 95.0) * bh
    py = (EL[1] + (EL[3] - k2 * ((max(q[2] for f in faces for q in SP._fs(f)[0]) - _z0) * 0 + 95 * F)) / 2
          + k2 * (95 * F) * 0.5) if False else None
for fen, lab in _chain:
    pass

# 用同一投影函数算标高刻度
_yy = lambda fen: pr2((0, 0, _z0 + fen * F))[1]
_xx = EL[0] + 18
dr.line([(_xx, _yy(0)), (_xx, _yy(95))], fill=(150, 44, 38, 200), width=1)
for fen, lab in _chain:
    y = _yy(fen)
    dr.line([(_xx - 5, y), (_xx + 5, y)], fill=(150, 44, 38, 200), width=1)
    dr.text((_xx - 10, y), lab, font=f_x, fill=ink3, anchor='rm')

# 出跳横向链（27 + 20）
_y_datum = pr2((0, 0, _z0))[1] + 26
_x_a = pr2((0, CY, 0))[0]
_x_b = _x_a + 27 * F * k2
_x_c = _x_b + 20 * F * k2
dr.line([(_x_a, _y_datum), (_x_c, _y_datum)], fill=(150, 44, 38, 200), width=1)
for xx in (_x_a, _x_b, _x_c):
    dr.line([(xx, _y_datum - 6), (xx, _y_datum + 6)], fill=(150, 44, 38, 200), width=1)
dr.text((_x_a - 8, _y_datum + 4), '0', font=f_x, fill=ink3, anchor='rm')
mid1 = (_x_a + _x_b) / 2.0
mid2 = (_x_b + _x_c) / 2.0
dr.text((mid1, _y_datum + 10), '27', font=f_x, fill=ink3, anchor='ma')
dr.text((mid2, _y_datum + 10), '20 分°', font=f_x, fill=ink3, anchor='ma')


# ── 图 3：半剖轴测（切掉靠视点的 1/4，露出内部搭接） ─────────────────
CUT = (56, 1200, 1688, 716)
CUT_T = 0.02       # 切平面过柱心、略往近侧让一点：剥掉近侧的面，内部就露出来


def render_half(box):
    bx, by, bw, bh_ = box
    nx, ny = 0.7071, 0.7071                    # 切平面法向；保留 dot ≤ 0 的一侧
    out = []
    sect = {}
    for f in faces:
        q, kind, meta = SP._fs(f)
        poly = [p for p in q]
        d = [(p[0] - CX) * nx + (p[1] - CY) * ny - CUT_T for p in poly]
        if max(d) <= 1e-9:
            out.append((poly, kind, meta))
            continue
        if min(d) >= -1e-9:
            continue
        frag = []
        n = len(poly)
        for i in range(n):
            p_, q_ = poly[i], poly[(i + 1) % n]
            dp, dq = d[i], d[(i + 1) % n]
            if dp <= 0:
                frag.append(p_)
                if abs(dp) < 1e-9:
                    sect.setdefault(meta.get('member') or '其他', []).append(p_)
            if (dp < 0 < dq) or (dq < 0 < dp):
                t = dp / (dp - dq)
                m_ = tuple(p_[k] + (q_[k] - p_[k]) * t for k in range(3))
                frag.append(m_)
                sect.setdefault(meta.get('member') or '其他', []).append(m_)
        if len(frag) >= 3:
            out.append((frag, kind, meta))
    uv = [((p[0] - p[1]) * C, (p[0] + p[1]) * SN - p[2] * ZK) for poly, _, _ in out for p in poly]
    umin, umax = min(u for u, v in uv), max(u for u, v in uv)
    vmin, vmax = min(v for u, v in uv), max(v for u, v in uv)
    k = min(bw / (umax - umin), bh_ / (vmax - vmin)) * 0.94
    ox = bx + (bw - k * (umax - umin)) / 2 - k * umin
    oy = by + (bh_ - k * (vmax - vmin)) / 2 - k * vmin

    def pr(p):
        return (ox + k * ((p[0] - p[1]) * C), oy + k * ((p[0] + p[1]) * SN - p[2] * ZK))

    for poly, kind, meta in sorted(out, key=lambda t: sum(_depth(q) for q in t[0]) / len(t[0])):
        pts = [pr(p) for p in poly]
        dr.polygon(pts, fill=_shade(_nrm(poly)))
        dr.line(pts + [pts[0]], fill=(30, 34, 38), width=2 if kind == 'body' else 1)
    # 断面：把每个构件落在切平面上的点按投影角度排成闭合多边形，填淡色 + 45° 剖面线
    for nm, pts in sect.items():
        pts2 = sorted({pr(p) for p in pts}, key=lambda t: __import__('math').atan2(t[1], t[0]))
        if len(pts2) < 3:
            continue
        dr.polygon(pts2, fill=(232, 210, 200))
        _hatch(pts2, spacing=10, color=(150, 96, 88, 170))
        dr.line(pts2 + [pts2[0]], fill=(150, 44, 38), width=2)
    return pr, k


pr3, k3 = render_half(CUT)
panel_title(CUT[0], CUT[1] - 34, '图 3　剖开轴测（沿 45° 剥去近侧表面，露内部搭接）')

# ── 编号徽标：三张图共用同一份编号 ───────────────────────────────────
f_b = ft('num', 26)
for i, nm in enumerate(NUMBERS):
    if nm not in groups:
        continue
    for pr, box in ((pr1, AX), (pr2, EL), (pr3, CUT)):
        ps = [pr(q) for f in groups[nm] for q in SP._fs(f)[0]]
        cx = sum(p[0] for p in ps) / len(ps)
        cy = sum(p[1] for p in ps) / len(ps)
        if not (box[0] - 6 < cx < box[0] + box[2] + 6 and box[1] - 6 < cy < box[1] + box[3] + 6):
            continue
        r = 18
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(250, 249, 246), outline=acc, width=2)
        dr.text((cx, cy + 1), str(i + 1), font=f_b, fill=acc, anchor='mm')

# ── 编号表（两列） ──────────────────────────────────────────────────
ty = 1900
for i, nm in enumerate(NUMBERS):
    col = i // 6
    row = i % 6
    x = 60 + col * 560
    y = ty + row * 38
    dr.ellipse([x, y + 4, x + 26, y + 30], outline=acc, width=2)
    dr.text((x + 13, y + 17), str(i + 1), font=ft('num', 22), fill=acc, anchor='mm')
    dr.text((x + 38, y), nm.replace('（', '(').replace('）', ')'), font=f_x, fill=ink2)

# ── 注记 / 比例 / logo ─────────────────────────────────────────────
notes = [
    '单位 m　·　铺作总高 95 分° = %.2f m　·　材厚 10 分° = %.0f mm　·　1 分° = %.1f mm'
    % (bh, F * 10 * 1000, F * 1000),
    '双抄偷心造：跳头不放横栱；正心泥道栱上叠两层柱头枋，其上皿板 + 驼峰 + 散斗托牛脊枋。',
    '第一跳出 27 分°、第二跳 20 分°；第二跳华栱由四椽栿尾伸出檐外砍成，图 1、3 中已截断（%.0f 分° 外为栿身）。' % a.fur_cap,
    '卯口未画；斗欹收分按 0.62，栱端卷杀按《法式》分瓣。',
]
for i, t in enumerate(notes):
    dr.text((60, 2146 + i * 34), t, font=f_x, fill=ink2)

sy = H - 74
_px_per_m = k1
L = _px_per_m * 0.5
dr.line([(60, sy), (60 + L, sy)], fill=ink, width=3)
for xx in (60, 60 + L):
    dr.line([(xx, sy - 9), (xx, sy + 9)], fill=ink, width=3)
dr.text((60, sy + 10), '0', font=f_n, fill=ink3)
dr.text((60 + L - 44, sy + 10), '0.5 m', font=f_n, fill=ink3)

mk = Image.open(HERE.parent / 'assets/brand/mark.png').convert('RGBA')
sw = 92
mk = mk.resize((sw, int(mk.height * sw / mk.width)), Image.LANCZOS)
img.paste(mk, (W - 84 - mk.width, H - 176), mk)
dr.text((W - 84 - mk.width - 16, H - 160), 'march-aa', font=f_n, fill=ink2, anchor='rt')
dr.text((W - 84 - mk.width - 16, H - 122), '古建构造关系轴测 · structure view',
        font=f_x, fill=ink3, anchor='rt')
_ratio = 1000.0 / (_px_per_m / (300 / 25.4))
dr.text((W - 84, H - 260), '比例 约 1 : %.0f（按 300 dpi 出图）' % _ratio, font=f_x, fill=ink3, anchor='rt')

img.save(a.out)
print('saved:', a.out, (W, H), 'F=%.2f mm/分°' % (F * 1000))
