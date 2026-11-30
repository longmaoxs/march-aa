"""转角放大：复用 render() 的投影参数，把成图裁到转角并放大 2 倍。

用法：python scripts/corner_zoom.py
产物：out/march-aa/v093_corner.jpg（干净裁切）、v093_corner_label.jpg（带引线标注）

注意：标注锚点 A 里的 3D 坐标是按 nanchansi 的体量手写的，换样本要跟着改；
正轴测下 u=(x−y)c、v=(x+y)s−z·zk，左前角是 (x=−hw, y=+hd)。
"""
import sys, json
sys.path.insert(0, 'scripts')
import structure_plate as SP
from PIL import Image, ImageDraw, ImageFont

j = json.load(open('assets/samples/nanchansi.json', encoding='utf-8'))
cap = {}
_orig = SP.Axo
class _Cap(_orig):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        cap.update(k=self.k, ox=self.ox, oy=self.oy, zk=self.zk, c=self.c, s=self.s)
SP.Axo = _Cap
ret = SP.render(j)
img = ret[0] if isinstance(ret, tuple) else ret
if hasattr(img, 'img'): img = img.img
SP.Axo = _orig
k, ox, oy, zk, c, s = cap['k'], cap['ox'], cap['oy'], cap['zk'], cap['c'], cap['s']
print('k=%.1f ox=%.1f oy=%.1f zk=%.2f c=%.3f s=%.3f' % (k, ox, oy, zk, c, s))

def px(p):
    u = (p[0] - p[1]) * c
    v = (x2 := (p[0] + p[1]) * s) - p[2] * zk
    return (ox + k * u, oy + k * v)

p = j['params']; bays = p['bays']; bay = p['bay']; hd = p['depth_bays'] * p['bayd'] / 2.0
hw = bays * bay / 2.0; ph = p['plat_h']; colh = p['col_h']
bh = p.get('bracket_h', 0.402) * colh
F = bh / 95.0
z1 = ph + colh
ex = p.get('eave_out', 0.13) * bays * bay
lift = p.get('eave_lift', 0.55) * ph

m = SP.build_model(j)
zmax = max(pt[2] for f in m['faces'] for pt in SP._fs(f)[0])
ridge = z1 + bh + (hd + ex) * p.get('pitch', 0.56)

A = [
    ('檐柱（角柱）', (-hw, hd, ph + colh * 0.45)),
    ('转角铺作', (-hw, hd, z1 + bh * 0.55)),
    ('递角栿', (-hw + 0.85, hd - 0.85, z1 + bh * 0.62)),
    ('角替', (-hw + 0.28, hd - 0.28, z1 + bh * 0.68)),
    ('大角梁', (-hw - ex * 0.55, hd + ex * 0.55, z1 + lift * 0.75)),
    ('橑檐枋／柱头枋', (-hw + 1.1, hd - 0.15, z1 + bh * 0.90)),
]
pts = [(n, px(q)) for n, q in A]
xs = [q[0] for _, q in pts]; ys = [q[1] for _, q in pts]
cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
R = 620
box = (max(0, int(cx - R)), max(0, int(cy - R * 0.95)), int(cx + R * 0.55), int(cy + R * 0.75))
crop = img.crop(box).resize((int(R * 2.2), int(R * 1.6 * 2.2)), Image.LANCZOS)
dr = ImageDraw.Draw(crop)
font = None
for fp in ('assets/fonts/LXGWWenKai-Regular.ttf', '/System/Library/Fonts/Supplemental/Songti.ttc'):
    try:
        font = ImageFont.truetype(fp, 34); break
    except Exception:
        pass
if font is None:
    font = ImageFont.load_default()
sc = crop.width / float(R * 2)
col_x = crop.width - 24
y0 = int(crop.height * 0.12)
step = int((crop.height * 0.56) / max(1, len(pts) - 1))
for i, (n, q) in enumerate(pts):
    x = (q[0] - box[0]) * sc; y = (q[1] - box[1]) * sc
    ly = y0 + i * step
    dr.line([(x, y), (col_x - 16, ly)], fill=(150, 40, 34), width=3)
    dr.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(150, 40, 34))
    tw = dr.textlength(n, font=font)
    dr.text((col_x - tw, ly - 20), n, font=font, fill=(32, 32, 32))
crop.save('/Users/louis/workspace/ai-pic/out/march-aa/v093_corner_label.jpg', quality=93)
clean = img.crop(box).resize((int((box[2]-box[0])*2.0), int((box[3]-box[1])*2.0)), Image.LANCZOS)
clean.save('/Users/louis/workspace/ai-pic/out/march-aa/v093_corner.jpg', quality=93)
print('saved', crop.size)
