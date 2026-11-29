"""九脊顶（歇山）原型：减法构造，三面共边，无重叠。"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import structure_plate as SP
from PIL import Image

A, B, H = 6.2, 4.6, 3.3      # 檐口半阔 / 半深 / 举高
XG      = 5.0                # 山花平面 x（= 正脊半长，收山 A-XG = 1.2）
HS      = H * 0.32           # 山花底边标高
BG      = B * (1 - HS/H)     # 山花底边半宽（由坡线导出）

INK=(28,28,28); ACC=(150,40,32); SOFT=(196,150,140)
C_MAIN=(234,228,218); C_SKIRT=(220,212,200); C_GABLE=(243,238,228)

def F(q, kind='mass', **kw): return SP._F(tuple(q), kind, **kw)

faces, lines = [], []
for sgn in (-1, 1):
    y = sgn*B
    # 主坡（被戗脊切掉两角）
    if sgn < 0:
        main = [(-A, y, 0), (-XG, y*BG/B, HS), (-XG, 0, H), (XG, 0, H), (XG, y*BG/B, HS), (A, y, 0)]
    else:
        main = [(-A, y, 0), (-XG, y*BG/B, HS), (-XG, 0, H), (XG, 0, H), (XG, y*BG/B, HS), (A, y, 0)]
    faces.append(F(main, alpha=26))
    for j in range(1, 26):
        x = -A + 2*A*j/26.0
        if abs(x) >= XG:
            z = HS*(A-abs(x))/(A-XG); yy = sgn*B
        else:
            z = HS + (H-HS)*(1-abs(x)/XG); yy = sgn*BG*(1-(z-HS)/(H-HS))
        lines.append((((x, yy, z+0.012), (x, sgn*0.05, max(z+0.06, H-0.06))), SOFT, 0.5, None))
# 撒头
for sgn in (1, -1):
    xe, xi = sgn*A, sgn*XG
    q = [(xe, -B, 0), (xe, B, 0), (xi, BG, HS), (xi, -BG, HS)]
    faces.append(F(q, alpha=30))
    for j in range(1, 6):
        t = j/6.0
        xx = xe + (xi-xe)*t; zz = HS*t; yy = B + (BG-B)*t
        lines.append((((xx, -yy, zz+0.012), (xx, yy, zz+0.012)), SOFT, 0.55, None))
    lines.append((((xe, -B, 0), (xi, -BG, HS)), ACC, 1.7, True))
    lines.append((((xe,  B, 0), (xi,  BG, HS)), ACC, 1.7, True))
    lines.append((((xe, -B, 0), (xe,  B, 0)), ACC, 2.0, True))
    # 撒头瓦垄：沿坡向（eave→山花底），自檐口向脊方向均布
    for i in range(1, 7):
        t = i / 7.0
        yy0 = -B + 2 * B * t
        yy1 = yy0 * (BG / B)
        lines.append((((xe, yy0, 0.012), (xi, yy1, HS + 0.012)), SOFT, 0.55, None))
# 山花 + 博风板 + 悬鱼
for xi in (-XG, XG):
    faces.append(F([(xi, -BG, HS), (xi, BG, HS), (xi, 0, H)], alpha=34))
    for k in range(1, 5):
        z = HS + (H-HS)*k/5.0; w = BG*(1-k/5.0)
        lines.append((((xi, -w, z), (xi, w, z)), INK, 0.5, True))
    s = -1 if xi < 0 else 1
    gA, gB = xi - 0.09*s, xi + 0.09*s
    for yy in (-BG, BG):
        faces.append(F([(gA, yy, HS), (gB, yy, HS), (gB, 0, H), (gA, 0, H)], kind='body', alpha=40))
        lines.append((((gA, yy, HS), (gA, 0, H)), ACC, 3.0, True))
    faces.append(F([(gA, -0.18, HS+0.46), (gA, 0.18, HS+0.46), (gA, 0, HS+0.05)], alpha=44))
    lines.append((((xi, -BG, HS), (xi, BG, HS)), INK, 1.9, True))
lines.append((((-XG, 0, H), (XG, 0, H)), INK, 2.0, True))

model = {'faces': faces, 'lines': lines}
W, Hh = 1600, 1200
for tag, (C, S) in {'axo': (0.90, 0.46), 'front': (0.86, 0.16), 'plan': (0.55, 0.45)}.items():
    cv = SP.Canvas(W, Hh)
    umin, vmin, umax, vmax = SP._uv_bbox(model, 1.0, C, S)
    bw, bh = max(1e-6, umax-umin), max(1e-6, vmax-vmin)
    k = min((W-140)/bw, (Hh-140)/bh)*0.95
    ox = 70 - k*umin + ((W-140) - k*bw)*0.5
    oy = 70 - k*vmin + ((Hh-140) - k*bh)*0.5
    SP.draw_model(cv, model, SP.Axo(k=k, zk=1.0, ox=ox, oy=oy, c=C, s=S))
    cv.img.convert('RGB').save('/tmp/ns/r9_%s.png' % tag)
print('ok')
