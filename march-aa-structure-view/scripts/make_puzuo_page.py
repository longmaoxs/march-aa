#!/usr/bin/env python3
"""铺作页（1800×2400 正稿）：页眉 + 侧样大图（材分° 尺寸）+ 注记 + 比例尺 + logo。

侧样本身由 make_puzuo_sheet.py 画（同一几何、同一材分° 标定），这里只做页面合成。
用法：
  python scripts/make_puzuo_page.py --json assets/samples/nanchansi.json --pick '斗拱[5]' --out out/puzuo_page.png
"""
import argparse, json, os, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent))
import structure_plate as SP

W, H = 1800, 2400
HERE = Path(__file__).resolve().parent

ap = argparse.ArgumentParser()
ap.add_argument('--json', required=True)
ap.add_argument('--out', required=True)
ap.add_argument('--pick', default='斗拱[5]')
ap.add_argument('--title', default='南禅寺大殿 · 唐')
ap.add_argument('--sub', default='柱头铺作 · 五铺作双抄偷心造 · 材厚 10 分°（二等材）')
a = ap.parse_args()

job = json.load(open(a.json, encoding='utf-8'))
SP.load_theme(SP.theme_path(job.get('theme', 'default')))
P = job.get('params') or {}
col_h = float(P.get('col_h', 3.9))
bh = float(P.get('bracket_h', 0.402)) * col_h
F = bh / 95.0

# 主图：X 光式线稿（白底、实线、半透明面）
# —— 透明风格在这里的落地方式：面只用极淡填充给体量，所有棱线一律实线画出，
#    不画虚线、不做遮挡剔除，因此「结构透得过去、也不会有断线」。
job['pick'] = a.pick
model = SP.build_model(job)
ids = SP.KEEP[0] or set()
faces = [f for f in model['faces'] if SP._fs(f)[2].get('id') in ids]
if not faces:
    raise SystemExit('没抽到构件：%s' % a.pick)

C, SN, ZK = 0.866, 0.5, 0.95
_uv = [((q[0] - q[1]) * C, (q[0] + q[1]) * SN - q[2] * ZK) for f in faces for q in SP._fs(f)[0]]
umin = min(u for u, v in _uv); umax = max(u for u, v in _uv)
vmin = min(v for u, v in _uv); vmax = max(v for u, v in _uv)

img = Image.new('RGB', (W, H), SP.PAPER)
dr = ImageDraw.Draw(img, 'RGBA')
ink, ink2, ink3, acc = SP.INK, SP.INK2, SP.INK3, SP.ACCENT


def ft(kind, size):
    return ImageFont.truetype(str(SP._pick_font(kind)), int(size))


f_t = ft('kai', 118); f_s = ft('hei', 46)
f_l = ft('hei', 34); f_n = ft('num', 32); f_x = ft('hei', 27)

# ── 页眉
dr.rectangle([40, 86, 48, 190], fill=acc)
dr.text((86, 74), a.title, font=f_t, fill=ink)
dr.text((86, 200), a.sub, font=f_s, fill=ink2)

BX, BY, BW, BH = 60, 286, 1500, 1560        # 主图区域
k = min(BW / (umax - umin), BH / (vmax - vmin)) * 0.94
ox = BX + (BW - k * (umax - umin)) / 2 - k * umin
oy = BY + (BH - k * (vmax - vmin)) / 2 - k * vmin


def P(p):
    u = (p[0] - p[1]) * C
    v = (p[0] + p[1]) * SN - p[2] * ZK
    return (ox + k * u, oy + k * v)


# 远→近排序，近的后画（线压线更清楚），面只给极淡底
def depth(p):
    return p[0] * 0.62 + p[1] * 0.62 - p[2] * 0.48


# ── 装配轴测：不移动构件（铺好的样子），画家算法 + 逐面「先填后描」
#    填 = 木色（按朝向三档明度），描 = 墨色实线；因为顺序是远→近，
#    近面的填充会盖住远面的描边 → 自然的遮挡剔除，线不乱、结构清楚。
_uv = []
for f in faces:
    for q in SP._fs(f)[0]:
        _uv.append(((q[0] - q[1]) * C, (q[0] + q[1]) * SN - q[2] * ZK))
umin = min(u for u, v in _uv); umax = max(u for u, v in _uv)
vmin = min(v for u, v in _uv); vmax = max(v for u, v in _uv)

BBX, BBY, BBW, BBH = 60, 292, 1230, 1520
k2 = min(BBW / (umax - umin), BBH / (vmax - vmin)) * 0.94
ox2 = BBX + (BBW - k2 * (umax - umin)) / 2 - k2 * umin
oy2 = BBY + (BBH - k2 * (vmax - vmin)) / 2 - k2 * vmin


def P2(p3):
    u = (p3[0] - p3[1]) * C
    v = (p3[0] + p3[1]) * SN - p3[2] * ZK
    return (ox2 + k2 * u, oy2 + k2 * v)


def _d(p3):
    return p3[0] * 0.62 + p3[1] * 0.62 - p3[2] * 0.48


# 顶面最亮、侧面中等、底面最暗（等测三点明度）
def _shade(nrm):
    n = nrm
    t = 0.55 * n[2] + 0.35 * ((-n[0] - n[1]) * 0.7071) + 0.10
    t = max(0.0, min(1.0, t))
    return (int(206 + 34 * t), int(186 + 40 * t), int(162 + 44 * t))


def _nrm(q):
    (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = q[0], q[1], q[2]
    ux, uy, uz = x2 - x1, y2 - y1, z2 - z1
    vx, vy, vz = x3 - x1, y3 - y1, z3 - z1
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    L = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0
    return (nx / L, ny / L, nz / L)


groups = {}
for f in faces:
    groups.setdefault(SP._fs(f)[2].get('member') or '其他', []).append(f)

for f in sorted(faces, key=lambda f: sum(_d(q) for q in SP._fs(f)[0]) / 4.0):
    q, kind, meta = SP._fs(f)
    pts = [P2(pp) for pp in q]
    dr.polygon(pts, fill=_shade(_nrm(q)))
    dr.line(pts + [pts[0]], fill=(30, 34, 38), width=2 if kind == 'body' else 1)

# ── 构件标注
items = []
for nm in groups:
    qs = [P2(q) for f in groups[nm] for q in SP._fs(f)[0]]
    qs.sort(key=lambda t: t[0])
    items.append((sum(t[0] for t in qs) / len(qs), sum(t[1] for t in qs) / len(qs),
                  nm.replace('（', '(').replace('）', ')')))
items.sort(key=lambda t: t[1])
xr = W - 40
for i, (cx, cy, tx) in enumerate(items):
    ty = 360 + i * 118
    dr.line([(cx, cy), (xr - 300, ty)], fill=(150, 44, 38, 210), width=2)
    dr.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=acc)
    dr.text((xr, ty), tx, font=f_l, fill=ink, anchor='rm')

# ── 注记
notes = ['装配轴测　·　构件都在原位（未拆开），按视深逐面遮挡，明暗分三层看出前后关系',
         '单位 m　·　铺作总高 95 分° = %.2f m　·　材厚 10 分° = %.0f mm　·　1 分° = %.1f mm'
         % (bh, bh / 95.0 * 10 * 1000, F * 1000),
         '双抄偷心造：跳头不放横栱；正心泥道栱上叠两层柱头枋，其上驼峰、皿板、散斗托牛脊枋。',
         '第一跳出 27 分°、第二跳 20 分°；第二跳华栱由四椽栿尾伸出檐外砍成；偷心造，跳头不放横栱。']
ny = 1960
for i, t in enumerate(notes):
    dr.text((70, ny + i * 40), t, font=f_x, fill=ink2)

# ── 比例尺（按底图 0.5 m 度量：底图 2400 宽时 0.5 m 的像素长 × 缩放比）
sy = H - 118
_px_per_m = k * (BH / (vmax - vmin)) / (95 * F) * 95 * F / 95 / F if False else k  # 页面上 1 m 的像素
L = _px_per_m * 0.5
dr.line([(70, sy), (70 + L, sy)], fill=ink, width=3)
for xx in (70, 70 + L):
    dr.line([(xx, sy - 9), (xx, sy + 9)], fill=ink, width=3)
dr.text((70, sy + 14), '0', font=f_n, fill=ink3)
dr.text((70 + L - 40, sy + 14), '0.5 m', font=f_n, fill=ink3)

# ── logo + 比例
mk = Image.open(HERE.parent / 'assets/brand/mark.png').convert('RGBA')
sw = 96
mk = mk.resize((sw, int(mk.height * sw / mk.width)), Image.LANCZOS)
img.paste(mk, (W - 90 - mk.width, H - 200), mk)
dr.text((W - 90 - mk.width - 16, H - 186), 'march-aa', font=f_n, fill=ink2, anchor='rt')
dr.text((W - 90 - mk.width - 16, H - 144), '古建构造关系轴测 · structure view',
        font=f_x, fill=ink3, anchor='rt')
_mm_per_m = (bh / (95 * F)) and 0
_g = k   # 页面上 1 m 的像素（Axo 的 k）
_ratio = 1000.0 / (_g / (300 / 25.4))               # 300 dpi 出图时的比例
dr.text((70, 2200), '比例 约 1 : %.0f（按 300 dpi 出图）' % _ratio, font=f_x, fill=ink3)

img.save(a.out)
print('saved:', a.out, (W, H), 'F=%.2f mm/分°' % (F * 1000))
