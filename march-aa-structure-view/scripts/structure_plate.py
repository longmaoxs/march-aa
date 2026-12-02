#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
march-aa-structure-view — 古建构造关系图（透明轴测）

同一套参数化建模，画法从「分层爆炸 + 白模填色」换成「整栋透明 + 被遮线降级」：
  · 面：极浅纸色填充（多重叠加自然加深），保留体量感
  · 线：可见段实线、被遮段浅灰虚线（逐段做深度可见性判定，不是"全画上去"）
  · 朱红：只给传力路径与关键节点
不生成位图、不写 AI 文字。
"""

import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ------------------------------------------------------------------ 基本常量

S = 2                                   # 超采样倍数
PAPER = (250, 249, 246)

INK = (38, 42, 46)
INK2 = (88, 97, 103)
INK3 = (152, 157, 160)
INK4 = (188, 192, 194)
WIRE = (146, 151, 155)

BODY_TOP = (253, 253, 252)
BODY_SIDE = (250, 250, 248)
BODY_SIDE2 = (247, 247, 245)
BODY_BOT = (237, 237, 235)
SCREEN = (246, 244, 238)
MASS = (229, 228, 224)

ACCENT = (174, 52, 47)
ACCENT_DEEP = (146, 38, 34)
ACCENT_MID = (188, 100, 94)
ACCENT_SOFT = (203, 128, 122)

FILL_BODY = 30                          # 面的基础透明度（叠加后自然加深）
FILL_ACC = 30

VIEW = (0.57735, 0.57735, 0.57735)

_KIND_W = {'body': 1.0, 'screen': 0.8, 'accent': 1.2}


# ------------------------------------------------------------------ 主题（C0）

# 颜色不再是"写死的常量"，而是一份可替换的 token：
#   assets/themes/<name>.json → load_theme() 直接改本模块的全局量
# 这样同一座建筑能一条命令切配色（纸本 / 素墨 / 青灰…），
# 也才有可能做「按传力角色上色」的体系图（C1）。
_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_THEME_DIR = os.path.join(_HERE, 'assets', 'themes')

# token 名 → 模块全局名
_THEME_MAP = {
    'paper': 'PAPER', 'ink': 'INK', 'ink2': 'INK2', 'ink3': 'INK3', 'ink4': 'INK4',
    'wire': 'WIRE', 'body_top': 'BODY_TOP', 'body_side': 'BODY_SIDE',
    'body_side2': 'BODY_SIDE2', 'body_bot': 'BODY_BOT', 'screen': 'SCREEN',
    'mass': 'MASS', 'accent': 'ACCENT', 'accent_deep': 'ACCENT_DEEP',
    'accent_mid': 'ACCENT_MID', 'accent_soft': 'ACCENT_SOFT',
    'fill_body': 'FILL_BODY', 'fill_acc': 'FILL_ACC',
}


def _hex2rgb(s):
    s = s.lstrip('#')
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def theme_path(spec):
    if not spec:
        return None
    if spec.endswith('.json'):
        return spec if os.path.isabs(spec) else os.path.join(_HERE, spec)
    return os.path.join(_THEME_DIR, spec + '.json')


def load_theme(spec=None):
    """按名字或路径载入主题，返回生效的主题 dict；None = 保持现状。"""
    import json
    path = theme_path(spec)
    if not path:
        return None
    if not os.path.exists(path):
        raise SystemExit('主题不存在：%s（可用：%s）' % (spec, ', '.join(list_themes())))
    th = json.load(open(path, encoding='utf-8'))
    for k, gname in _THEME_MAP.items():
        if k not in th:
            continue
        v = th[k]
        globals()[gname] = _hex2rgb(v) if isinstance(v, str) else v
    return th


def list_themes():
    if not os.path.isdir(_THEME_DIR):
        return []
    return sorted(f[:-5] for f in os.listdir(_THEME_DIR) if f.endswith('.json'))


# ------------------------------------------------------------------ 字体

FONT_CANDIDATES = {
    'kai': ['assets/fonts/LXGWWenKai-Regular.ttf',
            '~/.cache/march-aa/LXGWWenKai-Regular.ttf',
            '/System/Library/Fonts/Supplemental/Songti.ttc',
            '/usr/share/fonts/truetype/arphic/ukai.ttc'],
    'hei': ['/System/Library/Fonts/STHeiti Medium.ttc',
            '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
            '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
            '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
            'C:/Windows/Fonts/msyh.ttc'],
    'num': ['/System/Library/Fonts/HelveticaNeue.ttc',
            '/Library/Fonts/Arial.ttf',
            'C:/Windows/Fonts/arial.ttf',
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'],
}
_FONTS = {}


def _pick_font(kind):
    if kind in _FONTS:
        return _FONTS[kind]
    for path in FONT_CANDIDATES.get(kind, []):
        if path.startswith('~'):
            cand = os.path.expanduser(path)
        elif os.path.isabs(path):
            cand = path
        else:
            cand = os.path.join(_HERE, path)
        if os.path.exists(cand):
            _FONTS[kind] = cand
            return cand
    _FONTS[kind] = None
    return None


def font(kind, size):
    path = _pick_font(kind) or _pick_font('hei') or _pick_font('num')
    if path:
        try:
            return ImageFont.truetype(path, size * S)
        except Exception:
            pass
    return ImageFont.load_default()


# ------------------------------------------------------------------ 画布

class Canvas(object):
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.img = Image.new('RGB', (w * S, h * S), PAPER)
        self.dr = ImageDraw.Draw(self.img, 'RGBA')

    def poly(self, pts, fill=None, outline=None, lw=1.0, alpha=None):
        p = [(x * S, y * S) for x, y in pts]
        if fill is None and outline is None:
            return
        f = None
        if fill is not None:
            a = 255 if alpha is None else int(alpha)
            f = tuple(fill) + (a,)
        o = None
        if outline is not None and lw:
            width = max(1, int(round(lw * S)))
            if width <= 1:
                o = tuple(outline) + (255,)
            else:
                self.dr.line(p + [p[0]], fill=tuple(outline) + (255,), width=width, joint='curve')
        self.dr.polygon(p, fill=f)
        if o is not None:
            self.dr.line(p + [p[0]], fill=o, width=1)

    def line(self, pts, color, lw=1.0, alpha=255):
        p = [(x * S, y * S) for x, y in pts]
        self.dr.line(p, fill=tuple(color) + (int(alpha),),
                     width=max(1, int(round(lw * S))), joint='curve')

    def dash(self, pts, color, lw=1.0, on=5.0, off=4.0, alpha=255):
        p = [(x * S, y * S) for x, y in pts]
        on *= S
        off *= S
        for i in range(len(p) - 1):
            x0, y0 = p[i]
            x1, y1 = p[i + 1]
            L = math.hypot(x1 - x0, y1 - y0)
            if L < 0.01:
                continue
            ux, uy = (x1 - x0) / L, (y1 - y0) / L
            t = 0.0
            while t < L:
                t2 = min(L, t + on)
                self.dr.line([(x0 + ux * t, y0 + uy * t), (x0 + ux * t2, y0 + uy * t2)],
                             fill=tuple(color) + (int(alpha),),
                             width=max(1, int(round(lw * S))))
                t = t2 + off

    def ellipse(self, cx, cy, rx, ry, outline=None, fill=None, lw=1.0, alpha=None):
        box = [(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S]
        f = None
        if fill is not None:
            f = tuple(fill) + (255 if alpha is None else int(alpha),)
        o = None
        if outline is not None:
            o = tuple(outline) + (255,)
        self.dr.ellipse(box, fill=f, outline=o, width=max(1, int(round(lw * S))))

    def text(self, x, y, s, fnt, color, anchor='la', alpha=255):
        self.dr.text((x * S, y * S), s, font=fnt, fill=tuple(color) + (int(alpha),), anchor=anchor)

    def finish(self, noise=3):
        out = self.img.resize((self.w, self.h), Image.LANCZOS)
        a = np.asarray(out).astype(np.int16)
        rng = np.random.default_rng(7)
        n = rng.integers(-noise, noise + 1, size=(self.h, self.w, 1))
        a = np.clip(a + n, 0, 255).astype(np.uint8)
        return Image.fromarray(a)


# ------------------------------------------------------------------ 三维 → 屏幕

class Axo(object):
    def __init__(self, k=100.0, zk=0.95, ox=1200.0, oy=1600.0, c=0.866, s=0.5):
        self.k, self.zk, self.ox, self.oy, self.c, self.s = k, zk, ox, oy, c, s

    def pt(self, p):
        x, y, z = p
        return (self.ox + (x - y) * self.c * self.k,
                self.oy + ((x + y) * self.s - z * self.zk) * self.k)

    def at(self, k=None, ox=None, oy=None):
        return Axo(self.k if k is None else k, self.zk,
                   self.ox if ox is None else ox, self.oy if oy is None else oy,
                   self.c, self.s)


def _norm(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    L = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / L, ny / L, nz / L)


ROOF_ALPHA = 1.0        # 屋面整体透明度系数（第三张图剖看时调低，让梁架透出来）
ROOF_LINES = True       # 是否画瓦垄/椽条细线（剖看图里关掉，玻璃罩才干净）
HALO = ()               # 需要白描边的 part 名（压在玻璃罩下的梁架/檩椽）
HIDDEN_LINES = 1        # 0 = 被遮挡的线段整段不画（大玻璃屋面下更干净）


def _shade(n):
    if n[2] > 0.55:
        return BODY_TOP
    if n[2] < -0.55:
        return BODY_BOT
    return BODY_SIDE if (n[0] + n[1]) >= 0 else BODY_SIDE2


_PART = [None]
_PART_TARGET = [None]

# 构造层：1 台基 · 2 柱网墙体 · 3 铺作额枋 · 4 梁架檩椽 · 5 屋面脊饰
# 爆炸图按 layer 切，不再按 z 标高硬切（斗栱与额枋因此能分开）
_LAYER = {
    '台基': 1, '踏道': 1, '桥台': 1, '桥面': 1,
    '柱础': 2, '柱身': 2, '墙体': 2, '门窗': 2, '栏杆': 2, '栏板望柱': 2, '砖石': 2,
    '额枋': 3, '斗拱': 3,
    '梁架': 4, '檩椽': 4, '天花': 4,
    '屋面': 5, '正脊': 5, '脊饰': 5, '宝顶': 5, '拱券': 3,
}


_IDC = {}

# A3 群高亮 / A2 单体抽取：都是"只让一部分面正常画"，其余降级
FOCUS = [None]        # None 或 构件名（如 '斗拱'）
KEEP = [None]         # None 或 set(面 id)——只画这些面（--pick）
GHOST = [0.0]         # 未选中的面画成多淡（0=完全不画）
SOLID = [1.0]         # 抽取单件时把面加深一点，别只剩线框
OPAQUE = [False]      # 明细模式：全不透明，按深度遮挡（用于构件大样）
DETAIL_WOOD = (214, 188, 158)   # 明细模式的木色（透明模式下 fill 近纸色，不能拿来当材质）


def reset_ids():
    """每座建筑重建前清空构件编号，保证同一 job 出同一套 id。"""
    _IDC.clear()


def part(name):
    """设定当前正在生成的构件名，随后 _F 生成的面都会带上它。"""
    _PART[0] = name
    return name


def _F(quad, kind='body', **kw):
    meta = dict(n=_norm(quad[0], quad[1], quad[2]) if len(quad) >= 3 else (0, 0, 1))
    meta.update(kw)
    if MEMBER[0]:
        meta.setdefault('member', MEMBER[0])
    if _PART[0] and 'part' not in meta:
        meta['part'] = _PART[0]
        _ly = _LAYER.get(_PART[0])
        if _ly and 'layer' not in meta:
            meta['layer'] = _ly
    if _PART[0]:
        # 构件级稳定 id：<构件名>@<构造层>#<序号>，SVG/DXF/JSON 三处共用（H3）
        _IDC[_PART[0]] = _IDC.get(_PART[0], 0) + 1
        meta.setdefault('id', '%s@%s#%d' % (
            _PART[0], _LAYER.get(_PART[0], 0), _IDC[_PART[0]]))
    return (tuple(quad), kind, meta)


def _fs(fac):
    if len(fac) == 3 and isinstance(fac[2], dict):
        return fac[0], fac[1], fac[2]
    if len(fac) == 2:
        return fac[0], fac[1], {}
    return fac, 'body', {}


def _plane_tag(quad):
    cen = sum(p[0] + p[1] + p[2] for p in quad) / len(quad)
    n = _norm(quad[0], quad[1], quad[2])
    if n[0] + n[1] + n[2] < 0:
        n = (-n[0], -n[1], -n[2])
    return {'n': n, 'plane': cen}


# ------------------------------------------------------------------ 基础体

def box(x0, y0, z0, x1, y1, z1, kind='body'):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    z0, z1 = min(z0, z1), max(z0, z1)
    q = [
        ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)),
        ((x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)),
        ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),
        ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)),
        ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)),
        ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
    ]
    return [_F(t, kind) for t in q]


def extrude(pts2d, z0, z1, kind='body'):
    out = [[(p[0], p[1], z1) for p in pts2d],
           [(p[0], p[1], z0) for p in reversed(pts2d)]]
    n = len(pts2d)
    for i in range(n):
        a, b = pts2d[i], pts2d[(i + 1) % n]
        out.append([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)])
    return [_F(tuple(q), kind) for q in out]


def prism(cx, cy, r, z0, z1, n=12, rot=math.pi / 12, kind='body', r_top=None, slim=False):
    _prev = _PART[0]
    rt = r if r_top is None else r_top
    pts = [(cx + r * math.cos(rot + 2 * math.pi * i / n),
            cy + r * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]
    top = [(cx + rt * math.cos(rot + 2 * math.pi * i / n),
            cy + rt * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]
    out = [_F(tuple((p[0], p[1], z1) for p in top), kind),
           _F(tuple((p[0], p[1], z0) for p in reversed(pts)), kind)]
    for i in range(n):
        j = (i + 1) % n
        q = ((pts[i][0], pts[i][1], z0), (pts[j][0], pts[j][1], z0),
             (top[j][0], top[j][1], z1), (top[i][0], top[i][1], z1))
        out.append(_F(q, kind, edge=0.0 if slim else None))
    _PART[0] = _prev
    return out


def prism_lean(cx, cy, r, z0, z1, lean=(0.0, 0.0), n=12, rot=math.pi / 12,
               kind='body', r_top=None, slim=False):
    """柱身：柱脚在 (cx,cy)，柱头偏移 lean —— 用于侧脚（柱头内倾）。"""
    rt = r if r_top is None else r_top
    lx, ly = float(lean[0]), float(lean[1])
    bot = [(cx + r * math.cos(rot + 2 * math.pi * i / n),
            cy + r * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]
    top = [(cx + lx + rt * math.cos(rot + 2 * math.pi * i / n),
            cy + ly + rt * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]
    out = [_F(tuple((p[0], p[1], z1) for p in top), kind),
           _F(tuple((p[0], p[1], z0) for p in reversed(bot)), kind)]
    for i in range(n):
        j = (i + 1) % n
        out.append(_F(((bot[i][0], bot[i][1], z0), (bot[j][0], bot[j][1], z0),
                       (top[j][0], top[j][1], z1), (top[i][0], top[i][1], z1)),
                      kind, edge=0.0 if slim else None))
    return out


def column(cx, cy, z0, z1, r=0.13, base=True, kind='body', base_type='fupen',
           shaft='round', lean=(0.0, 0.0)):
    """柱 + 柱础。base_type 见 components.md；shaft: round|octagon|square|suo

    lean: 柱头相对柱脚的偏移 (dx,dy)，用于侧脚（柱头内倾）。
    """
    _prev = _PART[0]; part('柱身')
    if shaft == 'octagon':
        out = prism_lean(cx, cy, r * 1.06, z0, z1, lean, n=8, kind=kind, slim=True)
    elif shaft == 'square':
        out = prism_lean(cx, cy, r * 1.18, z0, z1, lean, n=4, kind=kind, slim=True)
    elif shaft == 'suo':          # 梭柱：下粗上细，中段略鼓
        zb = z0 + (z1 - z0) * 0.42
        k = (zb - z0) / max(1e-6, z1 - z0)
        out = prism_lean(cx, cy, r * 1.07, z0, zb, (lean[0] * k, lean[1] * k),
                         n=12, kind=kind, slim=True)
        out += prism_lean(cx + lean[0] * k, cy + lean[1] * k, r * 0.99, zb, z1,
                          (lean[0] * (1 - k), lean[1] * (1 - k)), n=12, kind=kind, slim=True)
    else:
        out = prism_lean(cx, cy, r, z0, z1, lean, n=12, kind=kind, slim=True)
    if not base:
        _PART[0] = _prev
        return out
    part('柱础')
    if base_type == 'plain':
        out += box(cx - r * 0.95, cy - r * 0.95, z0, cx + r * 0.95, cy + r * 0.95,
                   z0 + 0.09, kind)
    elif base_type == 'drum':
        out += prism(cx, cy, r * 1.32, z0, z0 + 0.15, n=12, kind=kind, slim=True)
        out += box(cx - r * 1.38, cy - r * 1.38, z0 - 0.02, cx + r * 1.38,
                   cy + r * 1.38, z0 + 0.03, kind)
    elif base_type == 'xumizuo':
        out += box(cx - r * 1.55, cy - r * 1.55, z0, cx + r * 1.55, cy + r * 1.55,
                   z0 + 0.09, kind)
        out += prism(cx, cy, r * 1.18, z0 + 0.09, z0 + 0.19, n=12, kind=kind, slim=True)
        out += box(cx - r * 1.45, cy - r * 1.45, z0 + 0.19, cx + r * 1.45,
                   cy + r * 1.45, z0 + 0.26, kind)
    else:  # fupen / lianban：倒扣的浅盆（下宽上窄）
        prof = [(r * 1.52, z0), (r * 1.44, z0 + 0.05), (r * 1.20, z0 + 0.11),
                (r * 1.02, z0 + 0.15)]
        for i in range(len(prof) - 1):
            r0, zz0 = prof[i]
            r1, zz1 = prof[i + 1]
            out += prism(cx, cy, (r0 + r1) * 0.5, zz0, zz1, n=12, kind=kind, slim=True)
        if base_type == 'lianban':
            for k in range(12):
                a = 2 * math.pi * k / 12.0
                px, py = cx + math.cos(a) * r * 1.28, cy + math.sin(a) * r * 1.28
                out += _plank(px, py, math.cos(a), math.sin(a), 0.10, 0.05,
                              z0 + 0.03, z0 + 0.13, kind)
    _PART[0] = _prev
    return out


def _plank(cx, cy, ux, uy, length, width, z0, z1, kind='body'):
    n = math.hypot(ux, uy) or 1.0
    ux, uy = ux / n, uy / n
    px, py = -uy * width * 0.5, ux * width * 0.5
    ax, ay = cx - ux * length * 0.5, cy - uy * length * 0.5
    bx, by = cx + ux * length * 0.5, cy + uy * length * 0.5
    quad = [(ax + px, ay + py), (bx + px, by + py), (bx - px, by - py), (ax - px, ay - py)]
    return extrude(quad, z0, z1, kind)


def _beam3(a, b, w=0.16, kind='body'):
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    px, py = -dy, dx
    n = math.hypot(px, py) or 1.0
    px, py = px / n * w * 0.5, py / n * w * 0.5
    h = w * 0.5
    ca = [(a[0] + px, a[1] + py, a[2] + h), (a[0] + px, a[1] + py, a[2] - h),
          (a[0] - px, a[1] - py, a[2] - h), (a[0] - px, a[1] - py, a[2] + h)]
    cb = [(b[0] + px, b[1] + py, b[2] + h), (b[0] + px, b[1] + py, b[2] - h),
          (b[0] - px, b[1] - py, b[2] - h), (b[0] - px, b[1] - py, b[2] + h)]
    quads = [tuple(cb[::-1]), tuple(ca)]
    for i in range(4):
        j = (i + 1) % 4
        quads.append((ca[i], ca[j], cb[j], cb[i]))
    return [_F(q, kind) for q in quads]


def _square(cx, cy, r):
    return [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]


def _perimeter(half, cps=2):
    """正方形周长上的柱子点：按「下→右→上→左」顺序环行，保证相邻点是一条边。
    （旧写法把四个边按 t 交错输出，连起来是横跨平面的锯齿，梁与棂条会画成对角线）"""
    cps = max(2, cps)
    out = []
    for i in range(cps):                                   # 下边：左 → 右
        out.append((-half + 2 * half * i / (cps - 1), -half))
    for i in range(1, cps):                                # 右边：下 → 上
        out.append((half, -half + 2 * half * i / (cps - 1)))
    for i in range(cps - 2, -1, -1):                       # 上边：右 → 左
        out.append((-half + 2 * half * i / (cps - 1), half))
    for i in range(cps - 2, 0, -1):                        # 左边：上 → 下
        out.append((-half, -half + 2 * half * i / (cps - 1)))
    return out


def platform(cx, cy, hx, hy, h=0.45, steps=3, kind='mass', front='+y',
             step_style='chuídai'):
    """台基：一块方台 + 正面中点的踏跺（front 指定朝 +x / +y）。"""
    _prev = _PART[0]; part('台基')
    out = box(cx - hx, cy - hy, 0.0, cx + hx, cy + hy, h, kind)
    sw = min((hx if front == '+y' else hy) * 0.62, 1.35)
    for i in range(steps):
        zz = h - h * (i + 1) / float(steps)
        t0 = 0.15 + 0.34 * i
        if front == '+y':
            wdt = sw - i * (0.10 if step_style == 'chuídai' else 0.16)
            out += box(cx - wdt, cy + hy + t0, 0.0, cx + wdt, cy + hy + t0 + 0.34,
                       zz + 0.02, kind)
            if step_style == 'yulu':      # 御路：中间一整条斜石
                out += box(cx - 0.62, cy + hy + t0, zz + 0.02,
                           cx + 0.62, cy + hy + t0 + 0.34, zz + 0.10, kind)
        else:
            out += box(cx + hx + t0, cy - sw + i * 0.10, 0.0,
                       cx + hx + t0 + 0.34, cy + sw - i * 0.10, zz + 0.02, kind)
    _PART[0] = _prev
    return out


def efang_set(pts2d, zt, eh, style='lan_e_pupai', kind='body'):
    """额枋体系。style: lan_e(只阑额)|lan_e_pupai(阑额+普拍枋)|e_fang(额枋+由额)|di_fu(加地栿)"""
    _prev = _PART[0]; part('额枋')
    out = beam_ring(pts2d, zt, zt + eh, 0.12, kind)
    if style == 'lan_e_pupai':
        out += beam_ring(pts2d, zt + eh, zt + eh + 0.10, 0.17, kind)   # 普拍枋：更宽更扁
    elif style == 'e_fang':
        out += beam_ring(pts2d, zt - 0.30, zt - 0.12, 0.10, kind)     # 由额
        out += beam_ring(pts2d, zt + eh, zt + eh + 0.09, 0.15, kind)
    if style == 'di_fu':
        out += beam_ring(pts2d, zt - 0.55, zt - 0.45, 0.09, kind)     # 地栿
    _PART[0] = _prev
    return out


def railing(pts2d, z0, h=0.75, n=None, kind='body'):
    _prev = _PART[0]; part('栏杆')
    out = []
    for i in range(len(pts2d)):
        a, b = pts2d[i], pts2d[(i + 1) % len(pts2d)]
        L = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        if L < 0.2:
            continue
        m = n or max(2, int(L / 1.6) + 1)
        for k in range(m + 1):
            t = k / float(m)
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            out += box(x - 0.10, y - 0.10, z0, x + 0.10, y + 0.10, z0 + h, kind)
        out += box(min(a[0], b[0]) - 0.06, min(a[1], b[1]) - 0.06, z0 + h * 0.92,
                   max(a[0], b[0]) + 0.06, max(a[1], b[1]) + 0.06, z0 + h, kind)
        out += box(min(a[0], b[0]) - 0.06, min(a[1], b[1]) - 0.06, z0 + 0.10,
                   max(a[0], b[0]) + 0.06, max(a[1], b[1]) + 0.06, z0 + h * 0.26, kind)
    _PART[0] = _prev
    return out


def beam_ring(pts2d, z0, z1, w=0.09, kind='body'):
    """沿多边形顶点依次连梁（额枋）。"""
    _prev = _PART[0]; part('额枋')
    out = []
    m = len(pts2d)
    for i in range(m):
        a, b = pts2d[i], pts2d[(i + 1) % m]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        if L < 1e-6:
            continue
        nx, ny = -dy / L * w, dx / L * w
        quad = [(a[0] + nx, a[1] + ny, z0), (a[0] - nx, a[1] - ny, z0),
                (b[0] - nx, b[1] - ny, z0), (b[0] + nx, b[1] + ny, z0)]
        out += extrude(quad, z0, z1, kind)
    _PART[0] = _prev
    return out


def lattice_panel(pts2d, z0, z1, step=0.22, kind='body'):
    """槛窗 / 楣子：薄板 + 竖棂 + 一道横披。"""
    faces, lines = [], []
    m = len(pts2d)
    for i in range(m):
        a, b = pts2d[i], pts2d[(i + 1) % m]
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6:
            continue
        n_out = _norm((a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1))
        quad = [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]
        faces.append(_F(tuple(quad), 'screen', n=n_out))
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        plane = sum(q[0] + q[1] + q[2] for q in quad) / 4.0
        tag = {'n': n_out, 'plane': plane}
        cnt = max(2, int(L / step))
        for j in range(1, cnt):
            u = j / cnt
            x = a[0] + (b[0] - a[0]) * u
            y = a[1] + (b[1] - a[1]) * u
            lines.append((((x, y, z0 + 0.02), (x, y, z1 - 0.02), INK3, 0.9), tag))
        zr = z0 + (z1 - z0) * 0.62
        lines.append((((a[0], a[1], zr), (b[0], b[1], zr), INK3, 1.0), tag))
    return faces, lines


def wall_ring(pts2d, z0, z1, sill=0.55, step=0.24, kind='body'):
    """墙体环：下段实墙 + 上段槛窗棂花。"""
    _prev = _PART[0]; part('墙体')
    faces, lines = [], []
    m = len(pts2d)
    for i in range(m):
        a, b = pts2d[i], pts2d[(i + 1) % m]
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6:
            continue
        zm = z0 + (z1 - z0) * sill
        faces.append(_F(((a[0], a[1], z0), (b[0], b[1], z0),
                         (b[0], b[1], zm), (a[0], a[1], zm)), kind))
        pf, pl = lattice_panel([a, b], zm, z1, step=step, kind=kind)
        faces += pf
        lines += pl
    return faces, lines


# ------------------------------------------------------------------ 屋面 / 砖纹 / 斗拱（重建段）

BRICK = (152, 160, 164)
BRICK_DEEP = (120, 128, 133)


def _uv(p, zk=0.95, c=0.866, s=0.5):
    """轴测投影到图纸坐标。c/s 由视角决定（axo 0.866/0.5，front 1/0）——
    取景 bbox 必须用同一个投影，否则正立面会按轴测的进深撑大、主体被压小。"""
    x, y, z = p
    return ((x - y) * c, (x + y) * s - z * zk)


def _uv_bbox(model, zk=0.95, c=0.866, s=0.5):
    us, vs = [], []
    for fac in model['faces']:
        for p in _fs(fac)[0]:
            u, v = _uv(p, zk, c, s)
            us.append(u); vs.append(v)
    for e in model.get('lines', []):
        seg = _line_parts(e)[0]
        for p in seg:
            u, v = _uv(p, zk, c, s)
            us.append(u); vs.append(v)
    for co in model.get('callouts', []):
        u, v = _uv(co['at'], zk, c, s)
        us.append(u); vs.append(v)
    if not us:
        return (0.0, 0.0, 1.0, 1.0)
    return (min(us), min(vs), max(us), max(vs))


def brick_quad(p0, u, v, nu, nv, color=BRICK, w=0.62, stagger=True):
    """一块矩形面上的青灰砖缝：水平通缝 + 错缝竖缝。返回线表。"""
    _prev = _PART[0]; part('砖石')
    lu = math.sqrt(u[0] ** 2 + u[1] ** 2 + u[2] ** 2) or 1.0
    lv = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2) or 1.0
    u = (u[0] / lu, u[1] / lu, u[2] / lu)
    v = (v[0] / lv, v[1] / lv, v[2] / lv)

    def P(a, b):
        return (p0[0] + u[0] * a + v[0] * b,
                p0[1] + u[1] * a + v[1] * b,
                p0[2] + u[2] * a + v[2] * b)
    cen = P(0.5, 0.5)
    n = _norm(p0, P(1.0, 0.0), P(0.0, 1.0))
    if n[0] + n[1] + n[2] < 0:
        n = (-n[0], -n[1], -n[2])
    tag = {'n': n, 'plane': cen[0] + cen[1] + cen[2]}
    out = []
    nc = max(2, int(round(nv / 0.20)))
    for i in range(1, nc):
        b = nv * i / nc
        out.append(((P(0, b), P(nu, b), color, 0.5), tag))
    nr = max(1, int(round(nu / w)))
    for i in range(nc):
        b0, b1 = nv * i / nc, nv * (i + 1) / nc
        off = (w * 0.5) if (stagger and i % 2) else 0.0
        for j in range(nr + 1):
            a = off + nu * j / nr
            if a <= 0.02 or a >= nu - 0.02:
                continue
            out.append(((P(a, b0), P(a, b1), color, 0.42), tag))
    _PART[0] = _prev
    return out


def brick_box_sides(x0, y0, x1, y1, z0, z1, color=BRICK):
    """方体四个侧面贴砖缝。"""
    out = []
    out += brick_quad((x0, y0, z0), (1, 0, 0), (0, 0, 1), x1 - x0, z1 - z0, color)
    out += brick_quad((x1, y0, z0), (0, 1, 0), (0, 0, 1), y1 - y0, z1 - z0, color)
    out += brick_quad((x0, y1, z0), (1, 0, 0), (0, 0, 1), x1 - x0, z1 - z0, color)
    out += brick_quad((x0, y0, z0), (0, 1, 0), (0, 0, 1), y1 - y0, z1 - z0, color)
    return out


def brick_tri(gx, ys, shz, ridge_z, course=0.24, color=BRICK):
    """山花的砖缝：逐皮收窄的水平线。"""
    out = []
    H = ridge_z - shz
    if H <= 0:
        return out
    n = max(2, int(H / course))
    for i in range(1, n):
        z = shz + H * i / n
        w = ys * (1 - i / float(n))
        if w < 0.08:
            continue
        out.append((((gx, -w, z), (gx, w, z), color, 0.5), {'n': (1, 0, 0), 'plane': gx}))
    return out


def _band_half(x, y, tx, ty, pts):
    """横栱半长：取同一排相邻斗拱间距的一半，使整排横栱首尾相接成连续横带。

    不讲切线——切向在转角处是斜的，按切线筛选会把同排点滤掉。直接取
    「最近邻距离」当柱距/补间距：同排最近，跨排（两个檐线之间）远得多。
    """
    d = [math.hypot(px - x, py - y) for (px, py) in pts]
    d = [v for v in d if v > 0.25]
    if not d:
        return 0.44
    return max(0.44, min(2.4, min(d) * 0.50))


def _slab(base, dxy, txy, prof, w, kind='body'):
    """竖向平面内的多边形 prof=[(u,z)] 沿 txy 方向拉伸出厚度 w 的板。

    用于下昂：u 沿出跳方向、z 为高度，剖面自带昂嘴尖角。
    """
    bx, by = base
    dx, dy = dxy
    tx, ty = txy
    L = [(bx + dx * u - tx * w * 0.5, by + dy * u - ty * w * 0.5, z) for (u, z) in prof]
    R = [(bx + dx * u + tx * w * 0.5, by + dy * u + ty * w * 0.5, z) for (u, z) in prof]
    out = [_F(tuple(reversed(L)), kind), _F(tuple(R), kind)]
    n = len(prof)
    for i in range(n):
        j = (i + 1) % n
        out.append(_F((L[i], L[j], R[j], R[i]), kind))
    return out



def _frustum(cx, cy, hw0, hw1, z0, z1, kind='body'):
    """方台（上下不同宽的方柱）——斗的「欹」就是这种收分。"""
    b = [(cx - hw1, cy - hw1, z0), (cx + hw1, cy - hw1, z0),
         (cx + hw1, cy + hw1, z0), (cx - hw1, cy + hw1, z0)]
    t = [(cx - hw0, cy - hw0, z1), (cx + hw0, cy - hw0, z1),
         (cx + hw0, cy + hw0, z1), (cx - hw0, cy + hw0, z1)]
    out = [_F(tuple(t), kind), _F(tuple(reversed(b)), kind)]
    for i in range(4):
        j = (i + 1) % 4
        out.append(_F((b[i], b[j], t[j], t[i]), kind))
    return out


def _frustum_rect(cx, cy, hx0, hy0, hx1, hy1, z0, z1, kind='body'):
    """方台（上下不同宽的长方台）——斗有长有广，不总是正方形。"""
    b = [(cx - hx1, cy - hy1, z0), (cx + hx1, cy - hy1, z0),
         (cx + hx1, cy + hy1, z0), (cx - hx1, cy + hy1, z0)]
    t = [(cx - hx0, cy - hy0, z1), (cx + hx0, cy - hy0, z1),
         (cx + hx0, cy + hy0, z1), (cx - hx0, cy + hy0, z1)]
    out = [_F(tuple(t), kind), _F(tuple(reversed(b)), kind)]
    for i in range(4):
        j = (i + 1) % 4
        out.append(_F((b[i], b[j], t[j], t[i]), kind))
    return out


def _bar(cx, cy, ux, uy, L, w, z0, z1, kind='body'):
    """直方梁：栿（乳栿/四椽栿/抹角栿）与角梁用它——梁端不卷杀，是齐头。"""
    prof = [(-L / 2.0, z0), (L / 2.0, z0), (L / 2.0, z1), (-L / 2.0, z1)]
    tx, ty = -uy, ux
    return _slab((cx, cy), (ux, uy), (tx, ty), prof, w, kind)


def _dou3(cx, cy, z0, half, hz, kind='body', ear=0.30, ping=0.20, cont=0.50,
          taper=0.62, hy=None):
    """斗：耳（上）／平（中）／欹（下，向下收分）。三段的水平投影不一样。

    真实斗的断面是「上面是斗耳（垂直）、中间是斗平（略收）、下面是斗欹（收分）」
    ——一段方柱会看成小方块，三段才看得出是斗。
    """
    out = []
    z_ear = z0 + hz * (1.0 - ear)          # 斗耳底
    z_ping = z0 + hz * cont                # 斗平底
    if hy is None:
        out += _frustum(cx, cy, half, half, z_ear, z0 + hz, kind)
        out += _frustum(cx, cy, half * 0.99, half * 0.99, z_ping, z_ear, kind)
        out += _frustum(cx, cy, half * 0.99, half * taper, z0, z_ping, kind)
    else:
        out += _frustum_rect(cx, cy, half, hy, half, hy, z_ear, z0 + hz, kind)
        out += _frustum_rect(cx, cy, half * 0.99, hy * 0.99, half * 0.99, hy * 0.99,
                             z_ping, z_ear, kind)
        out += _frustum_rect(cx, cy, half * 0.99, hy * 0.99, half * taper, hy * taper,
                             z0, z_ping, kind)
    return out


def _gong_prof(L, z0, hh, juan=0.16):
    """栱的立面轮廓：两端「卷杀」——下缘向端部收进去几个小台阶，端头不是齐口。

    这是斗栱最容易被画成一根方棍的地方：真栱的两端是砍出来的卷杀，立面看是
    阶梯状收进，不是一个直角。
    """
    j = min(L * 0.20, hh * 3.2)
    bot = [(-L / 2.0, z0 + hh * 0.52),
           (-L / 2.0 + j / 3.0, z0 + hh * 0.34),
           (-L / 2.0 + j * 2 / 3.0, z0 + hh * 0.16),
           (-L / 2.0 + j, z0),
           (L / 2.0 - j, z0),
           (L / 2.0 - j * 2 / 3.0, z0 + hh * 0.16),
           (L / 2.0 - j / 3.0, z0 + hh * 0.34),
           (L / 2.0, z0 + hh * 0.52)]
    top = [(L / 2.0, z0 + hh), (-L / 2.0, z0 + hh)]
    return bot + top


def _arm(cx, cy, ux, uy, length, width, z0, hh, kind='body', zref=None):
    """栱：立面按卷杀轮廓、沿厚度方向拉伸。

    (ux,uy) 是栱身方向；宽度 width 是垂直于栱身的厚度（斗栱的「材厚」方向）。
    """
    z = z0 if zref is None else zref
    prof = _gong_prof(length, z, hh)
    tx, ty = -uy, ux
    return _slab((cx, cy), (ux, uy), (tx, ty), prof, width, kind)


def _dou(cx, cy, z0, half, hz, kind='body'):
    """斗（方形小木块）。"""
    return box(cx - half, cy - half, z0, cx + half, cy + half, z0 + hz, kind)


def _ang_profile(u0, z0, u1, z1, th, tip=0.15):
    """下昂剖面：内尾高、外端低，外端削成昂嘴尖。"""
    return [(u0, z0), (u1, z1), (u1 + tip, z1 - th * 0.45),
            (u1 - tip * 0.20, z1 + th), (u0, z0 + th)]


FEN_TOTAL = 95.0     # 栌斗底皮 → 橑檐槫上皮 = 95 分°（南禅寺大殿实测值）
MEMBER = [None]      # 当前在画哪个构件（写进 meta['member']，供大样图编号用）
FUR_CAP_FEN = None   # 非 None 时把四椽栿尾（华栱第二跳里段）截到该分°数，供大样图用


def bracket_caifen(pts, z0, z1, kind='body', mode='zt', fur_in=None, ring=False,
                   fur_in_cap=None):
    """按《营造法式》材分°建造的铺作：南禅寺大殿柱头 = **五铺作双抄偷心造**。

    材厚 10 分°、单材广 15 分°、足材广 21 分°；栌斗 32×20 分°（耳 8/平 4/欹 8）；
    交互斗 18×16×10；散斗 16×14×10；泥道栱长 62 分°；出跳 27 + 20 分°（外跳）。

    mode='zt' 柱头铺作：正心泥道栱 + 两跳华栱（足材），跳头偷心不放横栱，
              正心叠两层柱头枋，第二层上小驼峰 + 皿板 + 散斗托牛脊枋。
    mode='zj' 转角铺作：同上，另加 45° 角华栱（出跳 ×√2），正心两向各一组。
    """
    _prev = _PART[0]
    part('斗拱')
    h = z1 - z0
    F = h / FEN_TOTAL                 # 1 分° = 多少米
    HOUD = 32 * F                     # 栌斗方 32 分°
    MAT = 10 * F                      # 材厚（栱厚）
    TSU = 11 * F                      # 足材栱加厚 11 分°
    DAN = 15 * F                      # 单材广
    ZU = 21 * F                       # 足材广
    Z = lambda fen: z0 + fen * F

    out = []
    cx = sum(q[0] for q in pts) / float(len(pts))
    cy = sum(q[1] for q in pts) / float(len(pts))

    # 每朵的出跳方向：贴檐面那条边朝外（同旧逻辑）
    _xs = [q[0] for q in pts]
    _ys = [q[1] for q in pts]
    _x0, _x1, _y0, _y1 = min(_xs), max(_xs), min(_ys), max(_ys)

    def _dir(x, y):
        _tol = 1e-6
        if abs(y - _y0) < _tol or abs(y - _y1) < _tol:
            return 0.0, (1.0 if y > (_y0 + _y1) * 0.5 else -1.0)
        if abs(x - _x0) < _tol or abs(x - _x1) < _tol:
            return (1.0 if x > (_x0 + _x1) * 0.5 else -1.0), 0.0
        vx, vy = x - cx, y - cy
        L = math.hypot(vx, vy) or 1.0
        return vx / L, vy / L

    def _mk(name):
        MEMBER[0] = name

    kw_fur_in = fur_in

    def _one(x, y, vx, vy, sgn_scale=1.0):
        """一朵（柱头）。vx,vy = 出跳方向；fur_in = 栿尾内伸长度（米）。"""
        tx, ty = -vy, vx                    # 沿檐面方向
        o = []
        # 栌斗：32×32×20 分°，耳 8 / 平 4 / 欹 8，欹收分到 0.62
        _mk('栌斗')
        o += _dou3(x, y, Z(0), HOUD * 0.5, 20 * F, kind,
                   ear=8 / 20.0, ping=4 / 20.0, cont=8 / 20.0, taper=0.62)
        # 泥道栱（正心，单材）：长 62 分°，坐于栌斗口
        _mk('泥道栱')
        o += _arm(x, y, tx, ty, 62 * F, MAT, Z(20), DAN, kind)
        # 第一跳华栱（足材，厚 11 分°）：里 32 / 外 27 分°
        _mk('华栱（第一跳）')
        r1_out, r1_in = 27 * F, 32 * F
        u1 = (r1_out - r1_in) * 0.5
        o += _arm(x + vx * u1, y + vy * u1, vx, vy, r1_out + r1_in, TSU,
                  Z(20), ZU, kind)
        # 第一跳头交互斗（偷心造：跳头不放横栱）
        _mk('交互斗')
        _ly_ = abs(vy) > abs(vx)      # 交互斗 18（长，沿出跳）×16（广）×10
        o += _dou3(x + vx * r1_out, y + vy * r1_out, Z(41),
                   8 * F if _ly_ else 9 * F, 10 * F, kind,
                   ear=4 / 10.0, ping=2 / 10.0, cont=4 / 10.0, taper=0.66,
                   hy=9 * F if _ly_ else 8 * F)
        # 第二跳华栱（足材）：外 20 分°，里段接四椽栿
        _mk('华栱（第二跳）')
        r2_out = r1_out + 20 * F
        # 里端：四椽栿尾穿出檐外砍成华栱，里段一直伸到梁架内缘（由 fur_in 传进来）
        r2_in = max(10 * F, float(kw_fur_in or 0.0))
        # 大样图里把四椽栿尾截断，否则单朵图上会拖出一根 147 分° 长杆（见 FUR_CAP_FEN）
        _cap = fur_in_cap if fur_in_cap is not None else FUR_CAP_FEN
        if _cap:
            r2_in = min(r2_in, _cap * F)
        u2 = (r2_out - r2_in) * 0.5
        o += _arm(x + vx * u2, y + vy * u2, vx, vy, r2_out + r2_in, TSU,
                  Z(51), ZU, kind)
        # 第二跳头散斗 + 橑檐枋（替木）
        _mk('散斗')                    # 散斗 16（长）×14（广）×10
        o += _dou3(x + vx * r2_out, y + vy * r2_out, Z(72),
                   7 * F if _ly_ else 8 * F, 10 * F, kind,
                   ear=4 / 10.0, ping=2 / 10.0, cont=4 / 10.0, taper=0.66,
                   hy=8 * F if _ly_ else 7 * F)
        # 橑檐槫（替木）：长 96 分°、径 13 分° —— 顶落在 95 分°
        # ring=True 时这些沿檐通长的构件由 build_dian 整圈画（不再是每朵一截）
        if not ring:
            _mk('橑檐枋')
            o += _arm(x + vx * (r2_out - 6 * F), y + vy * (r2_out - 6 * F), tx, ty,
                      96 * F, MAT, Z(82), 13 * F, kind)
            _mk('柱头枋')
            # 两层各 15 分°，接缝留 0.6 分°：共面时画出来是一整块 30 分° 高的方梁，
            # 加缝之后才看得出「叠两层柱头枋」
            _GAP = 0.3 * F
            o += _arm(x, y, tx, ty, 96 * F, MAT, Z(35), DAN - _GAP, kind)
            o += _arm(x, y, tx, ty, 96 * F, MAT, Z(50) + _GAP, DAN - _GAP, kind)
        # 第二层柱头枋上：皿板（薄板）+ 驼峰（垫木）+ 散斗 → 牛脊枋
        # 原来合成一个 8 分° 的斗形块，看不出是两件；按法式拆开：
        #   皿板 = 薄板 20×20×1.5 分°，压在柱头枋上
        #   驼峰 = 架在皿板上的垫木 14（广）×16（长）×6.5 分°
        _mk('皿板')
        o += _plank(x, y, tx, ty, 20 * F, 20 * F, Z(65), Z(66.5), kind)
        _mk('驼峰')
        o += _dou3(x, y, Z(66.5), 7 * F, 6.5 * F, kind,
                   ear=3 / 6.5, ping=2 / 6.5, cont=3 / 6.5, taper=0.70,
                   hy=8 * F)
        if not ring:
            _mk('牛脊枋')
            o += _arm(x, y, tx, ty, 84 * F, MAT, Z(73), DAN, kind)
        MEMBER[0] = None
        return o

    if mode == 'zj':
        sgx = 1.0 if cx >= 0 else -1.0
        sgy = 1.0 if cy >= 0 else -1.0
        out += _one(cx, cy, sgx, 0.0)
        out += _one(cx, cy, 0.0, sgy)
        # 45° 角华栱：外跳 = 正向出跳 × √2；里跳同理 ×√2，
        # 长度 = (外 + 里)，中心从角柱心沿对角线偏移 (外−里)/2 —— 端头正落在角梁下
        for (o_f, i_f, zf) in ((27, 32, 20), (47, 42, 51)):
            _out, _in = o_f * 1.4142 * F, i_f * 1.4142 * F
            _d = (sgx * 0.7071, sgy * 0.7071)
            _u = (_out - _in) * 0.5
            _mk('角华栱')
            out += _arm(cx + _d[0] * _u, cy + _d[1] * _u,
                        _d[0], _d[1], _out + _in, TSU, Z(zf), ZU, kind)
        _PART[0] = _prev
        return out

    for (x, y) in pts:
        vx, vy = _dir(x, y)
        out += _one(x, y, vx, vy)
    _PART[0] = _prev
    return out


def bracket_set(pts, z0, z1, proj=0.32, kind='body', style='jixin', mode='zt',
                chong=True):
    """斗拱（铺作）。

    mode='zt' 柱头铺作：只朝檐外一个方向出跳
    mode='zj' 转角铺作：角柱上，正面/山面双向 + 45° 角华栱/角昂
    style:
      jixin       计心重栱造（泥道栱 + 泥道慢栱 + 瓜子栱 + 令栱 + 慢栱）
      dan         单栱造（只有泥道栱 + 令栱）
      touxin      偷心造（跳头不放横栱）
      ang         下昂（唐辽）：两跳都用斜昂，昂嘴外伸，耍头压在令栱上
      yidou3sheng 一斗三升（最简单的承托）
      xiegong     斜栱（45° 斜出）
    chong: True 重栱造（慢栱叠在瓜子栱/泥道栱上）
    """
    _prev = _PART[0]
    part('斗拱')
    h = max(1e-6, z1 - z0)
    cx = sum(q[0] for q in pts) / float(len(pts))
    cy = sum(q[1] for q in pts) / float(len(pts))
    TH = h * 0.13                      # 栱/昂的标准厚度
    Z = lambda f: z0 + h * f

    if style == 'xiegong':
        # 斜拱（金代做法）：正心泥道栱 + 慢栱，两跳华栱各带一对 60° 斜栱，
        # 斜栱出跳比正出更长，跳头坐斗——远看就是「一朵花」。
        out = []
        TH2 = h * 0.13
        for (x, y) in pts:
            vx, vy = x - cx, y - cy
            L = math.hypot(vx, vy) or 1.0
            vx, vy = vx / L, vy / L                 # 出跳方向（朝檐外）
            tx, ty = -vy, vx                        # 正心方向
            # 栌斗
            out += _dou3(x, y, z0, 0.17 * h, 0.20 * h, kind,
                         ear=0.34, ping=0.30, cont=0.36, taper=0.68)
            # 正心泥道栱 + 慢栱
            out += _plank(x, y, tx, ty, 0.62 * h, 0.16 * h, Z(0.20), Z(0.20) + TH2, kind)
            out += _plank(x, y, tx, ty, 0.78 * h, 0.16 * h, Z(0.20) + TH2, Z(0.20) + 2 * TH2, kind)
            # 两跳：正出华栱 + 一对 60° 斜栱
            reach = proj
            for i in range(2):
                zz = Z(0.20 + i * 0.30)
                r = reach * (0.62 - 0.16 * i)
                out += _plank(x + vx * r * 0.45, y + vy * r * 0.45, vx, vy,
                              r * 0.9, 0.18 * h, zz, zz + TH2, kind)
                out += _dou3(x + vx * r, y + vy * r, zz + TH2, 0.13 * h, 0.15 * h, kind,
                             ear=0.34, ping=0.30, cont=0.36, taper=0.70)
                for sg in (-1.0, 1.0):
                    a = math.radians(60.0) * sg
                    dx = vx * math.cos(a) - vy * math.sin(a)
                    dy = vx * math.sin(a) + vy * math.cos(a)
                    rr = r * 1.16
                    out += _plank(x + dx * rr * 0.45, y + dy * rr * 0.45, dx, dy,
                                  rr * 0.9, 0.17 * h, zz, zz + TH2, kind)
                    out += _dou3(x + dx * rr, y + dy * rr, zz + TH2, 0.12 * h, 0.14 * h, kind,
                                 ear=0.34, ping=0.30, cont=0.36, taper=0.70)
        _PART[0] = _prev
        return out

    if style == 'yidou3sheng':
        out = []
        for (x, y) in pts:
            out += _dou3(x, y, z0, 0.16, h * 0.58, kind)
            vx, vy = x - cx, y - cy
            L = math.hypot(vx, vy) or 1.0
            vx, vy = vx / L, vy / L
            tx, ty = -vy, vx
            for d in (-0.30, 0.0, 0.30):
                out += _arm(x + tx * d, y + ty * d, tx, ty, 0.26, 0.11,
                            Z(0.58), TH, kind)
        _PART[0] = _prev
        return out

    out = []

    # ────────────────────────────── 转角铺作
    if mode == 'zj':
        sgx = 1.0 if cx >= 0 else -1.0
        sgy = 1.0 if cy >= 0 else -1.0
        out += _dou(cx, cy, z0, 0.26, h * 0.38, kind)
        # 正、山两面首层横栱（泥道栱）＋其上慢栱
        for (dx, dy) in ((sgx, 0.0), (0.0, sgy)):
            tx, ty = -dy, dx
            out += _plank(cx + tx * 0.0, cy + ty * 0.0, tx, ty, 0.92, 0.18,
                          Z(0.38), Z(0.38) + TH, kind)
            if chong and style not in ('dan', 'touxin'):
                out += _plank(cx, cy, tx, ty, 1.10, 0.18, Z(0.38) + TH, Z(0.38) + 2 * TH, kind)
        # 三个方向：正面（±x）、山面（±y）、45° 角华栱（或角昂）；45° 出得最长
        dirs = [(sgx, 0.0, 1.00), (0.0, sgy, 1.00), (sgx * 0.7071, sgy * 0.7071, 1.34)]
        for (dx, dy, mul) in dirs:
            tx, ty = -dy, dx
            diag = abs(mul - 1.34) < 1e-6
            for i in range(2):
                reach = proj * (0.46 + 0.34 * i) * mul
                if style == 'ang' and (diag or i == 1):
                    zt_ = Z(0.38 + i * 0.30)
                    prof = _ang_profile(-0.28, zt_ + h * 0.20, reach, zt_, TH, tip=TH * 1.1)
                    out += _slab((cx, cy), (dx, dy), (tx, ty), prof, 0.24, kind)
                    zz = zt_
                else:
                    zz = Z(0.38 + i * 0.28)
                    out += _plank(cx + dx * reach * 0.5, cy + dy * reach * 0.5,
                                  dx, dy, reach, 0.24, zz, zz + TH * 1.2, kind)
                out += _dou(cx + dx * reach, cy + dy * reach, zz + TH * 1.2, 0.13, h * 0.18, kind)
                if style not in ('touxin',) and (i == 1 or style == 'jixin'):
                    out += _plank(cx + dx * reach, cy + dy * reach, tx, ty,
                                  0.66 if i == 0 else 0.92, 0.18,
                                  zz + TH * 1.2 + h * 0.18, zz + TH * 1.2 + h * 0.18 + TH, kind)
        _PART[0] = _prev
        return out

    # ────────────────────────────── 柱头铺作
    _xs = [q[0] for q in pts]
    _ys = [q[1] for q in pts]
    _x0, _x1, _y0, _y1 = min(_xs), max(_xs), min(_ys), max(_ys)
    for (x, y) in pts:
        # 出跳方向 = 该柱所在檐面朝外的法向（朝质心会让山面中柱斜着出跳）
        _tol = 1e-6
        if abs(y - _y0) < _tol or abs(y - _y1) < _tol:
            vx, vy = 0.0, (1.0 if y > (_y0 + _y1) * 0.5 else -1.0)
        elif abs(x - _x0) < _tol or abs(x - _x1) < _tol:
            vx, vy = (1.0 if x > (_x0 + _x1) * 0.5 else -1.0), 0.0
        else:
            vx, vy = x - cx, y - cy
            L = math.hypot(vx, vy) or 1.0
            vx, vy = vx / L, vy / L
        tx, ty = -vy, vx
        if abs(tx) >= abs(ty):
            tx, ty = (1.0 if tx >= 0 else -1.0), 0.0
        else:
            tx, ty = 0.0, (1.0 if ty >= 0 else -1.0)
        out += _dou3(x, y, z0, 0.20, h * 0.28, kind)         # 栌斗（耳/平/欹三段）
        # 泥道栱（横向，压在栌斗上）+ 泥道慢栱
        # 泥道栱 / 泥道慢栱：真实长度，不按柱距拉满（拉满会让每朵宽达 3.7 m，把整排糊成一条带）
        _bh_ = _band_half(x, y, tx, ty, pts)          # 相邻朵距的一半，用作上限
        _ning = min(0.62 * h, _bh_ * 1.35)
        _man = min(0.74 * h, _bh_ * 1.60)
        out += _arm(x, y, tx, ty, _ning, 0.19, Z(0.24), TH, kind)      # 泥道栱（卷杀）
        if chong and style not in ('dan', 'touxin'):
            out += _arm(x, y, tx, ty, _man, 0.19, Z(0.24) + TH, TH, kind)  # 泥道慢栱

        if style == 'ang':
            # 双下昂：两跳都是斜昂，内尾高、外端削昂嘴
            tips = []
            for i, (f_in, f_out, mul) in enumerate(((0.62, 0.30, 0.80), (0.88, 0.50, 1.15))):
                reach = proj * mul
                prof = _ang_profile(-0.30, Z(f_in), reach, Z(f_out), TH, tip=TH * 1.15)
                out += _slab((x, y), (vx, vy), (tx, ty), prof, 0.22, kind)
                out += _dou3(x + vx * reach, y + vy * reach, Z(f_out), 0.145,
                             h * 0.22, kind)                   # 交互斗
                tips.append((reach, Z(f_out)))
            # 瓜子栱（第一跳头，短）+ 慢栱；令栱（最外跳，长）
            if style not in ('touxin',):
                r0, zz0 = tips[0]
                out += _arm(x + vx * r0, y + vy * r0, tx, ty, 0.66, 0.19,
                            zz0 + h * 0.22, TH, kind)                  # 瓜子栱
                if chong:
                    out += _arm(x + vx * r0, y + vy * r0, tx, ty, 0.84, 0.19,
                                zz0 + h * 0.22 + TH, TH, kind)          # 慢栱
                r1, zz1 = tips[1]
                out += _arm(x + vx * r1, y + vy * r1, tx, ty, 1.00, 0.19,
                            zz1 + h * 0.22, TH, kind)                  # 令栱
                # 耍头：压在令栱上、再向外挑出一截（蚂蛔头）
                out += _plank(x + vx * (reach * 0.55), y + vy * (reach * 0.55), vx, vy,
                              reach * 1.10, 0.16, Z(0.66), Z(0.66) + TH * 0.8, kind)
            continue      # 下一朵（这里曾误写成 return，导致全排只画最角上那一朵）

        # 华栱两跳（水平）
        for i in range(2):
            reach = proj * (0.55 + 0.34 * i)
            zz = Z(0.24 + i * 0.30)
            out += _arm(x + vx * reach * 0.5, y + vy * reach * 0.5, vx, vy,
                        reach, 0.21, zz, TH, kind)                       # 华栱（卷杀）
            out += _dou3(x + vx * reach, y + vy * reach, zz + TH, 0.125,
                         h * 0.20, kind)                                 # 交互斗
            if style == 'jixin' and i == 0:                  # 瓜子栱（第一跳头）
                out += _arm(x + vx * reach, y + vy * reach, tx, ty, 0.64, 0.19,
                            zz + TH + h * 0.20, TH, kind)
                if chong:                                    # 慢栱
                    out += _arm(x + vx * reach, y + vy * reach, tx, ty, 0.82, 0.19,
                                zz + TH + h * 0.20 + TH, TH, kind)
        if style != 'touxin':                                # 令栱（最外跳，比瓜子栱长）
            zz = Z(0.86)
            out += _arm(x + vx * proj * 0.72, y + vy * proj * 0.72, tx, ty,
                        0.96 if style == 'jixin' else 0.66, 0.19, zz, TH, kind)
    _PART[0] = _prev
    return out


def bracket_lines(pts, z0, z1, proj=0.42, mode='zt', kind='body'):
    """线描斗栱（方案 A）：只画骨架线，不画体块。

    每朵 = 坐斗方 + 出跳双线 + 跳头小斗；同类斗栱的跳头再用一条通长「撩檐枋」串起来。
    mode='zt' 柱头铺作：单向出跳
    mode='zj' 转角铺作：正面 / 山面 / 45° 三个方向
    """
    out = []
    h = z1 - z0
    cx = sum(q[0] for q in pts) / float(len(pts))
    cy = sum(q[1] for q in pts) / float(len(pts))
    tips = []

    def _sq(x, y, r, z):
        return [(x - r, y - r, z), (x + r, y - r, z), (x + r, y + r, z), (x - r, y + r, z)]

    def _add(ptlist, col=INK, w=0.7):
        # 渲染器只吃两点的线段，多点拆开
        for i in range(len(ptlist) - 1):
            out.append(([ptlist[i], ptlist[i + 1]], col, w, None))
        if len(ptlist) > 2:
            out.append(([ptlist[-1], ptlist[0]], col, w, None))

    for (x, y) in pts:
        vx, vy = x - cx, y - cy
        L = math.hypot(vx, vy) or 1.0
        vx, vy = vx / L, vy / L
        if abs(vx) >= abs(vy):
            vx, vy = (1.0 if vx >= 0 else -1.0), 0.0
        else:
            vx, vy = 0.0, (1.0 if vy >= 0 else -1.0)
        tx, ty = -vy, vx
        r = 0.20 if mode == 'zt' else 0.26
        # 坐斗：底方 + 顶方 + 四竖
        _add(_sq(x, y, r, z0)); _add(_sq(x, y, r, z0 + h * 0.30))
        for k in range(4):
            a = _sq(x, y, r, z0)[k]; b = _sq(x, y, r, z0 + h * 0.30)[k]
            _add([a, b], INK, 0.6)
        dirs = [(vx, vy)]
        if mode == 'zj':
            sgx = 1.0 if x >= 0 else -1.0
            sgy = 1.0 if y >= 0 else -1.0
            dirs = [(sgx, 0.0), (0.0, sgy), (sgx * 0.7071, sgy * 0.7071)]
        for (dx, dy) in dirs:
            ex, ey2 = dx, dy
            reach = proj * (0.62 if mode == 'zt' else 0.55)
            zz = z0 + h * 0.34
            # 出跳：双线（一跳）
            for sg in (-1.0, 1.0):
                ox, oy = -dy * 0.075 * sg, dx * 0.075 * sg
                _add([(x + ox, y + oy, zz), (x + ex * reach + ox, y + ey2 * reach + oy, zz)], INK, 0.75)
            # 跳头小斗
            _add(_sq(x + ex * reach, y + ey2 * reach, 0.11, zz))
            _add(_sq(x + ex * reach, y + ey2 * reach, 0.11, zz + h * 0.16))
            tips.append((x + ex * reach, y + ey2 * reach, zz + h * 0.16))
        # 横栱：斗口上一道短线
        _add([(x + tx * 0.34, y + ty * 0.34, z0 + h * 0.56),
              (x - tx * 0.34, y - ty * 0.34, z0 + h * 0.56)], INK, 0.7)

    # 撩檐枋：把同一排（同 hd 或同 hw 且同高度）的跳头串起来
    if tips:
        for axis, idx in ((0, 1), (1, 0)):
            groups = {}
            for t in tips:
                key = round(t[idx], 1)
                groups.setdefault(key, []).append(t)
            for key, ts in groups.items():
                if len(ts) < 2:
                    continue
                ts.sort(key=lambda q: q[axis])
                for i in range(len(ts) - 1):
                    _add([ts[i], ts[i + 1]], ACCENT, 1.0)
    return out


BASE_NAME = {'plain': '素平', 'fupen': '覆盆式', 'lianban': '宝装莲瓣', 'drum': '鼓镜', 'xumizuo': '须弥座'}
BRACKET_NAME = {'caifen': '五铺作双抄偷心造', 'qipuzuo': '七铺作双杪双下昂', 'jixin': '重栱计心造', 'dan': '单栱造', 'touxin': '偷心造',
                'ang': '双下昂（唐辽）', 'yidou3sheng': '一斗三升', 'xiegong': '斜拱'}
RIDGE_NAME = {'chiwei': '鸱尾（唐式）', 'chiwen': '鸱吻（宋式）', 'zhengwen': '正吻（明清式）', 'none': ''}


ROOF_TINT = 30          # 坡面统一浓淡：不按朝向分深浅，四个坡面一律同值（要更淡就调小）

def _ral(nx, ny):
    """坡面浓淡：**各坡同一值**。按朝向取值会让几个坡面深浅不一，读起来像两种材质。"""
    return ROOF_TINT


def roof_pyramid(pts, eave_z, apex_z, apex=(0.0, 0.0), lift=0.62, bands=3, seg=8,
                 chu=0.34, kind='accent'):
    """任意边数攒尖：檐口中段平直、只在外端 48% 起翘。"""
    _prev = _PART[0]; part('屋面')
    n = len(pts)
    ring, normals = [], []
    for i in range(n):
        a = pts[i]
        b = pts[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        nx, ny = dy / L, -dx / L
        if (nx * (a[0] + b[0]) + ny * (a[1] + b[1])) < 0:
            nx, ny = -nx, -ny
        normals.append((nx, ny))
        row = []
        for j in range(seg + 1):
            u = j / seg
            k = abs(2 * u - 1)
            kk = max(0.0, (k - 0.52) / 0.48)
            e = kk ** 1.9
            out = chu * e
            row.append((a[0] + dx * u + nx * out, a[1] + dy * u + ny * out,
                        eave_z + lift * e))
        ring.append(row)

    def pt_at(i, j, t):
        x, y, z = ring[i][j]
        ax_, ay_ = apex
        return (x + (ax_ - x) * t, y + (ay_ - y) * t, z + (apex_z - z) * (t ** 1.15))

    faces, lines = [], []
    for i in range(n):
        nx, ny = normals[i]
        al = _ral(nx, ny)
        for j in range(seg):
            for bi in range(bands):
                t0, t1 = bi / bands, (bi + 1) / bands
                q = (pt_at(i, j, t0), pt_at(i, j + 1, t0), pt_at(i, j + 1, t1), pt_at(i, j, t1))
                faces.append(_F(q, kind, alpha=al))
            for bi in range(1, bands):
                t = bi / bands
                lines.append(((pt_at(i, j, t), pt_at(i, j + 1, t)), ACCENT_SOFT, 0.6, None))
        for j in range(1, seg):
            lines.append(((ring[i][j], pt_at(i, j, 1.0)), ACCENT_SOFT, 0.55, None))
        # 戗脊
        hip = [ring[i][0]] + [pt_at(i, 0, t) for t in (0.25, 0.5, 0.75)] + [pt_at(i, 0, 1.0)]
        hx, hy = ring[i][0][0] - apex[0], ring[i][0][1] - apex[1]
        far = (hx + hy) < 0
        hc, hw = (ACCENT_SOFT, 0.9) if far else (ACCENT, 1.5)
        for k in range(len(hip) - 1):
            lines.append(((hip[k], hip[k + 1]),
                          hc if k < 1 else (ACCENT_SOFT if far else ACCENT_MID),
                          hw if k < 1 else (0.8 if far else 1.1), None))
        # 檐口封边
        dep = 0.17
        for j in range(seg):
            x0, y0, z0 = ring[i][j]
            x1, y1, z1 = ring[i][j + 1]
            faces.append(_F(((x0, y0, z0 - dep), (x1, y1, z1 - dep), (x1, y1, z1), (x0, y0, z0)),
                            kind, alpha=60))
        eave_top = list(ring[i])
        eave_bot = [(p[0], p[1], p[2] - dep) for p in ring[i]]
        for k in range(len(eave_top) - 1):
            lines.append(((eave_top[k], eave_top[k + 1]), ACCENT, 1.5, None))
            lines.append(((eave_bot[k], eave_bot[k + 1]), ACCENT, 1.0, None))
        # 套兽
        cx, cy, cz = ring[i][0]
        vx, vy = cx - apex[0], cy - apex[1]
        vd = math.hypot(vx, vy) or 1.0
        vx, vy = vx / vd, vy / vd
        bx, by, bz = cx - vx * 0.05, cy - vy * 0.05, cz + 0.02
        faces.append(_F(((bx - 0.075, by - 0.075, bz), (bx + 0.075, by - 0.075, bz),
                         (bx + 0.075, by + 0.075, bz), (bx - 0.075, by + 0.075, bz)),
                        'accent', alpha=180, edge=0.9, edge_color=ACCENT_DEEP))
        faces.append(_F(((bx - 0.06, by - 0.06, bz), (bx + 0.06, by - 0.06, bz),
                         (bx + 0.06, by + 0.06, bz + 0.13), (bx - 0.06, by + 0.06, bz + 0.13)),
                        'accent', alpha=180, edge=0.9, edge_color=ACCENT_DEEP))
    return faces, lines


def roof_hip(x0, x1, yh, eave_z, tx0, tx1, ty, tz, bands=5, kind='accent', curve=1.65):
    """庑殿屋面（重写版）。

    几何用「等参数矩形」描述：t=0 是檐口矩形 [x0,x1]×[-yh,yh]，t=1 收到脊（ty=0 即一条线）。
    任意 t 处的水平截面是矩形 [x0t,x1t]×[-yt,yt]，四坡各由自家方向的边拼成，
    因此带与带之间天然连续；举折用 z = eave + (tz-eave)*t**curve（凹曲）。
    """
    _prev = _PART[0]; part('屋面')
    faces, lines = [], []

    def L(a, b, t):
        return a + (b - a) * t

    def zt_(t):
        return eave_z + (tz - eave_z) * (t ** curve)

    def XL(t):
        return L(x0, tx0, t)

    def XR(t):
        return L(x1, tx1, t)

    def Y(t):
        return L(yh, ty, t)

    rows = [i / float(bands) for i in range(bands + 1)]
    al_f = int(_ral(0, -1) * 0.86 * ROOF_ALPHA)   # 前排坡（朝观察者）最重
    al_b = int(_ral(0, 1) * 0.50 * ROOF_ALPHA)
    al_e = int(_ral(-1, 0) * 0.66 * ROOF_ALPHA)

    for i in range(bands):
        t0, t1 = rows[i], rows[i + 1]
        z0, z1 = zt_(t0), zt_(t1)
        xa0, xb0, ya0 = XL(t0), XR(t0), Y(t0)
        xa1, xb1, ya1 = XL(t1), XR(t1), Y(t1)

        # 前坡（y 负侧）
        faces.append(_F(((xa0, -ya0, z0), (xb0, -ya0, z0),
                         (xb1, -ya1, z1), (xa1, -ya1, z1)), kind, alpha=al_f))
        # 后坡（y 正侧）
        faces.append(_F(((xa0, ya0, z0), (xa1, ya1, z1),
                         (xb1, ya1, z1), (xb0, ya0, z0)), kind, alpha=al_b))
        # 左山面（x = xa(t)）
        faces.append(_F(((xa0, -ya0, z0), (xa1, -ya1, z1),
                         (xa1, ya1, z1), (xa0, ya0, z0)), kind, alpha=al_e))
        # 右山面
        faces.append(_F(((xb0, ya0, z0), (xb1, ya1, z1),
                         (xb1, -ya1, z1), (xb0, -ya0, z0)), kind, alpha=al_e))

    # 瓦垄：沿坡向的曲线，前坡/后坡各画一套
    nt = max(6, int((x1 - x0) / 0.26)) if ROOF_LINES else 0
    for j in range(1, nt):
        u = float(j) / nt
        xe = L(x0, x1, u)
        xr = min(max(xe, tx0), tx1)                 # 到了脊段就收到脊，否则收到山面
        pts_f, pts_b = [], []
        for k in range(9):
            t = k / 8.0
            xx = L(xe, xr, t)
            yy = Y(t)
            zz = zt_(t) + 0.01
            pts_f.append((xx, -yy, zz))
            pts_b.append((xx, yy, zz))
        lines.append(((pts_f[0], pts_f[-1]), ACCENT_SOFT, 0.5, None))
        lines.append(((pts_b[0], pts_b[-1]), ACCENT_SOFT, 0.5, None))
        # 用折线补齐曲面（三点以上拆段画）
        for pts in (pts_f, pts_b):
            for k in range(len(pts) - 1):
                lines.append(((pts[k], pts[k + 1]), ACCENT_SOFT, 0.5, None))

    # 檐口封边：一圈 0.20 深的竖面带（唐构檐口是一条厚带）
    corners = [(XL(0), -Y(0), zt_(0)), (XR(0), -Y(0), zt_(0)),
               (XR(0), Y(0), zt_(0)), (XL(0), Y(0), zt_(0))]
    for i in range(4):
        p_, q_ = corners[i], corners[(i + 1) % 4]
        faces.append(_F(((p_[0], p_[1], p_[2] - 0.16), (q_[0], q_[1], q_[2] - 0.16),
                         (q_[0], q_[1], q_[2] + 0.02), (p_[0], p_[1], p_[2] + 0.02)),
                        kind, alpha=int(62 * ROOF_ALPHA)))
        lines.append(((p_, q_), ACCENT, 1.6, None))

    # 戗脊：四条，从檐角沿角弧收向脊端
    for sgn, xe_init, x_ridge in ((1, XL, tx0), (-1, XR, tx1)):
        for ys in (-1, 1):
            hip = []
            for k in range(9):
                t = k / 8.0
                hip.append((xe_init(t), ys * Y(t), zt_(t) + 0.015))
            for k in range(len(hip) - 1):
                lines.append(((hip[k], hip[k + 1]), ACCENT, 1.4 if k < 4 else 1.0, None))

    # 正脊
    lines.append((((tx0, ty, tz), (tx1, ty, tz)), INK, 1.7, True))
    return faces, lines


def roof_xieshan(x0, x1, yh, eave_z, rx0, rx1, ridge_z, sh=0.55, bands=4,
                 kind='accent', lift=0.0, curve=1.0):
    """歇山：主坡（缺角梯形）+ 撒头 + 山花，三组面共用戗脊与山花底边，互不重叠。"""
    _prev = _PART[0]; part('屋面')
    faces, lines = [], []
    XG0, XG1 = rx0, rx1                     # 山花所在 x（= 正脊两端）
    # 举折：整条坡面用同一个 t（0=檐口 → 1=正脊）的幂函数 z = eave + (ridge-eave)·t^P，
    # 「主坡」与「上段坡」共用这条曲线，接缝处标高与斜率都连续，剖面不会出现折角。
    P = float(curve)
    # sh 是「山花底边在总举高里的位置」（0.55 = 上面 55% 是山花），反解出对应的 t，再定 BG
    _t1 = sh ** (1.0 / P)
    BG = yh * (1.0 - _t1)                    # 山花底边半宽
    HS = eave_z + (ridge_z - eave_z) * sh    # 山花底边标高
    A0, A1 = x0, x1

    # 屋面高程 z(x, y)：举折曲线 + 翼角起翘（两个方向各自衰减，坡面与撒头/山花共用同一函数，接缝不裂）
    _AX = max(abs(A0), abs(A1), 1e-6)
    _AY = max(abs(yh), 1e-6)
    P = float(curve)
    # sh 是「山花底边在总举高里的位置」，反解出对应的 s，再定 BG
    _t1 = sh ** (1.0 / P)
    BG = yh * (1.0 - _t1)
    HS = eave_z + (ridge_z - eave_z) * sh
    _D = ridge_z - eave_z

    def _zof(sv, x, y):
        """sv: 0=檐口 → 1=正脊；起翘按 |x| 与 |y| 双衰减，脊处归零。"""
        z = eave_z + _D * (min(1.0, max(0.0, sv)) ** P)
        if lift:
            z += lift * (min(1.0, abs(x) / _AX) ** 2.6) * (min(1.0, abs(y) / _AY) ** 1.6)
        return z

    def _yof(sv):
        return yh * (1.0 - sv)

    def _xl(sv):
        return A0 + (XG0 - A0) * (sv / _t1 if _t1 > 0 else 0.0)

    def _xr(sv):
        return A1 + (XG1 - A1) * (sv / _t1 if _t1 > 0 else 0.0)

    NB = max(2, int(bands))
    _NS = 10                                  # 每条边采样点数（相邻带共用同一组点，才不会有缝）
    _norm = BG

    # 主坡（前后各一片）：s 从 0 到 _t1，x 由檐口宽度收到山花宽度
    for sgn in (-1, 1):
        al = _ral(0, sgn)
        for i in range(NB):
            s0, s1 = (i / float(NB)) * _t1, ((i + 1) / float(NB)) * _t1
            low, up = [], []
            for k in range(_NS + 1):
                u = k / float(_NS)
                x0 = _xl(s0) + (_xr(s0) - _xl(s0)) * u
                x1 = _xl(s1) + (_xr(s1) - _xl(s1)) * u
                low.append((x0, _yof(s0) * sgn, _zof(s0, x0, _yof(s0))))
                up.append((x1, _yof(s1) * sgn, _zof(s1, x1, _yof(s1))))
            faces.append(_F(tuple(low + up[::-1]), kind, alpha=al, edge=0.0))

    # 上段坡（山花底 → 正脊）：x 不再收缩
    _nb2 = max(2, NB // 2 + 1)
    for sgn in (-1, 1):
        al = _ral(0, sgn)
        for i in range(_nb2):
            s0 = _t1 + (1.0 - _t1) * i / float(_nb2)
            s1 = _t1 + (1.0 - _t1) * (i + 1) / float(_nb2)
            low, up = [], []
            for k in range(_NS + 1):
                u = k / float(_NS)
                x0 = XG0 + (XG1 - XG0) * u
                low.append((x0, _yof(s0) * sgn, _zof(s0, x0, _yof(s0))))
                up.append((x0, _yof(s1) * sgn, _zof(s1, x0, _yof(s1))))
            faces.append(_F(tuple(low + up[::-1]), kind, alpha=al, edge=0.0))

    # 瓦垄：沿同一条曲线采样，x 随坡收缩
    for sgn in (-1, 1):
        nt = max(3, int((A1 - A0) / 0.36)) if ROOF_LINES else 0
        for j in range(1, nt):
            u = float(j) / nt
            pts = []
            for k in range(9):
                sv = k / 8.0 * _t1
                xx = _xl(sv) + (_xr(sv) - _xl(sv)) * u
                pts.append((xx, _yof(sv) * sgn, _zof(sv, xx, _yof(sv)) + 0.012))
            for k in range(len(pts) - 1):
                lines.append((pts[k], pts[k + 1], ACCENT_SOFT, 0.5, None))

    # 撒头：两端都画，远端压淡；外缘与主坡共用 z(x,y)
    for sgn in (-1, 1):
        xe = A1 if sgn > 0 else A0
        xi = XG1 if sgn > 0 else XG0
        _nb3 = 8
        _zb = _zof(_t1, xi, BG)
        # 外缘（檐口线，跟着起翘走）
        q = [(xe, -yh + 2.0 * yh * k / _nb3, 0.0) for k in range(_nb3 + 1)]
        q = [(x_, y_, _zof(0.0, x_, y_)) for (x_, y_, _) in q]
        # +y 侧戗脊：按主坡的曲线采样（主坡边界是曲线，直连会裂一道缝）
        for k in range(1, _nb3 + 1):
            sv = _t1 * k / float(_nb3)
            xx = xe + (xi - xe) * (sv / _t1 if _t1 else 1.0)
            yy = _yof(sv)
            q.append((xx, yy, _zof(sv, xx, yy)))
        # 山花底边：+BG → -BG
        q.append((xi, -BG, _zb))
        # -y 侧戗脊：回程
        for k in range(_nb3 - 1, 0, -1):
            sv = _t1 * k / float(_nb3)
            xx = xe + (xi - xe) * (sv / _t1 if _t1 else 1.0)
            yy = -_yof(sv)
            q.append((xx, yy, _zof(sv, xx, yy)))
        # 两端都填：远端不用那么浓（28 左右），否则与屋面叠成红斑；
        # 但必须填——只描线会让戗脊浮在屋面外，看着像檐口没合拢。
        faces.append(_F(tuple(q), kind, alpha=(_ral(0, sgn) if sgn > 0 else 22)))
        for i in range(1, 7):
            t = i / 7.0
            y0 = -yh + 2 * yh * t
            y1 = y0 * BG / yh
            lines.append((((xe, y0, _zof(0.0, xe, y0) + 0.012),
                           (xi, y1, _zof(_t1, xi, abs(y1)) + 0.012)), ACCENT_SOFT, 0.5, None))
        # 戗脊 + 檐口封边
        lines.append((((xe, -yh, _zof(0.0, xe, -yh)), (xi, -BG, _zb)), ACCENT_DEEP, 1.7, True))
        lines.append((((xe, yh, _zof(0.0, xe, yh)), (xi, BG, _zb)), ACCENT_DEEP, 1.7, True))
        _ep = [(-yh + 2.0 * yh * k / 8.0) for k in range(9)]
        for k in range(8):
            _a, _b = _ep[k], _ep[k + 1]
            lines.append((((xe, _a, _zof(0.0, xe, _a)), (xe, _b, _zof(0.0, xe, _b))),
                          ACCENT_DEEP, 2.0, True))

    # 山花：只画**近端**（山花是实墙，本来就该不透明；远端是透过屋面的另一面，画了只会叠出深红）
    gx = XG1 if XG1 > 0 else XG0          # 近端在 +x（本轴测里 +x 靠前）
    sgn = 1 if gx > 0 else -1
    gA, gB = gx - 0.09 * sgn, gx + 0.09 * sgn
    # 山花：两面都要填（不填，屋面在这两个三角处就是两个洞 → 透出纸色像"缺角"）。
    # 用与屋面同一色系（accent），近端实、远端淡；这样既不缺口也不出现异色斑块。
    # 山花必须填（不填=屋面透出纸色，是个洞）；填色与坡面同值，不额外加深
    faces.append(_F(((gx, -BG, HS), (gx, BG, HS), (gx, 0.0, ridge_z)),
                    'accent', alpha=ROOF_TINT))
    _gx2 = XG0 if gx == XG1 else XG1
    # 远端山花不用填：远端撒头已经把它下面的开口封住，再填只会在屋面上多一块淡红
    lines.append((((_gx2, -BG, HS), (_gx2, 0.0, ridge_z)), ACCENT_DEEP, 1.2, True))
    lines.append((((_gx2, BG, HS), (_gx2, 0.0, ridge_z)), ACCENT_DEEP, 1.2, True))
    lines += brick_tri(gx - 0.01 * sgn, BG, HS, ridge_z)
    faces.append(_F(((gA, -BG, HS), (gB, -BG, HS), (gB, 0.0, ridge_z), (gA, 0.0, ridge_z)),
                    'body', alpha=150, fill=(206, 176, 152)))
    lines.append((((gA, -BG, HS), (gA, 0.0, ridge_z)), ACCENT_DEEP, 3.0, True))
    lines.append((((gA, BG, HS), (gA, 0.0, ridge_z)), ACCENT_DEEP, 3.0, True))
    lines.append((((gx, -BG, HS), (gx, BG, HS)), INK, 1.7, True))
    faces.append(_F(((gA - 0.02 * sgn, -0.16, HS + 0.42), (gA - 0.02 * sgn, 0.16, HS + 0.42),
                     (gA - 0.02 * sgn, 0.0, HS + 0.10)), 'mass', alpha=235, fill=(198, 150, 132)))
    # 远端山花只留一条细线闭合轮廓（不填充、不画博风）
    gx2 = XG0 if gx == XG1 else XG1
    lines.append((((gx2, -BG, HS), (gx2, 0.0, ridge_z)), INK3, 1.2, True))
    lines.append((((gx2, BG, HS), (gx2, 0.0, ridge_z)), INK3, 1.2, True))
    lines.append((((gx2, -BG, HS), (gx2, BG, HS)), INK3, 1.2, True))

    lines.append((((XG0, 0.0, ridge_z), (XG1, 0.0, ridge_z)), INK, 2.0, True))
    return faces, lines


def roof_gable(x0, x1, yh, eave_z, ridge_z, bands=3, kind='accent'):
    """两坡顶（硬山/悬山共用）。"""
    _prev = _PART[0]; part('屋面')
    faces, lines = [], []
    rows = [i / bands for i in range(bands + 1)]
    for i in range(bands):
        t0, t1 = rows[i], rows[i + 1]
        y0, y1 = -yh * (1 - t0), -yh * (1 - t1)
        z0 = eave_z + (ridge_z - eave_z) * (t0 ** 1.12)
        z1 = eave_z + (ridge_z - eave_z) * (t1 ** 1.12)
        faces.append(_F(((x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)),
                        kind, alpha=_ral(0, 1)))
        faces.append(_F(((x0, -y0, z0), (x1, -y0, z0), (x1, -y1, z1), (x0, -y1, z1)),
                        kind, alpha=_ral(0, -1)))
        nt = max(2, int((x1 - x0) / 0.36))
        for j in range(1, nt):
            xa = x0 + (x1 - x0) * j / nt
            lines.append((((xa, -y0, z0 + 0.004), (xa, -y1, z1 + 0.004)), ACCENT_SOFT, 0.5, None))
            lines.append((((xa, y0, z0 + 0.004), (xa, y1, z1 + 0.004)), ACCENT_SOFT, 0.5, None))
    for gx in (x0, x1):
        faces.append(_F(((gx, -yh, eave_z), (gx, yh, eave_z), (gx, 0, ridge_z)), 'body'))
        lines.append((((gx, -yh, eave_z), (gx, 0, ridge_z)), INK, 1.0, True))
        lines.append((((gx, yh, eave_z), (gx, 0, ridge_z)), INK, 1.0, True))
    lines.append((((x0, 0, ridge_z), (x1, 0, ridge_z)), INK, 1.5, True))
    for cy in (-yh, yh):
        lines.append((((x0, cy, eave_z), (x1, cy, eave_z)), ACCENT, 1.4, None))
    return faces, lines


def roof_barrel(x0, x1, half, eave_z, rise, seg=8, kind='accent'):
    """卷棚：筒瓦两坡（无正脊）。"""
    _prev = _PART[0]; part('屋面')
    faces, lines = [], []
    for i in range(seg):
        t0, t1 = i / seg, (i + 1) / seg
        a0, a1 = -half + 2 * half * t0, -half + 2 * half * t1
        z0 = eave_z + rise * (1 - (abs(a0) / half) ** 2)
        z1 = eave_z + rise * (1 - (abs(a1) / half) ** 2)
        faces.append(_F(((x0, a0, z0), (x1, a0, z0), (x1, a1, z1), (x0, a1, z1)),
                        kind, alpha=_ral(0, 1 if a0 < 0 else -1)))
        nt = max(2, int((x1 - x0) / 0.36))
        for j in range(1, nt):
            xa = x0 + (x1 - x0) * j / nt
            lines.append((((xa, a0, z0 + 0.004), (xa, a1, z1 + 0.004)), ACCENT_SOFT, 0.55, None))
    for xx in (x0, x1):
        prof = [(xx, -half + 2 * half * i / seg,
                 eave_z + rise * (1 - (abs(-half + 2 * half * i / seg) / half) ** 2))
                for i in range(seg + 1)]
        for i in range(seg):
            lines.append(((prof[i], prof[i + 1]), ACCENT, 1.3, None))
    return faces, lines


def ridge_box(x0, x1, z, h=0.30, chiwen=True, kind='body', orn=None, orn_scale=1.0):
    """正脊 + 脊饰。orn: none|chiwei(唐,鱼尾内卷)|chiwen(宋,兽头吞脊)|zhengwen(明清,带剑把)"""
    _prev = _PART[0]; part('正脊')
    if orn is None:
        orn = 'chiwei' if chiwen else 'none'
    out = box(x0, -0.11, z, x1, 0.11, z + h, kind)
    if orn == 'none':
        return out
    H = (h * 3.1 if orn != 'zhengwen' else h * 2.6) * orn_scale
    for rx, sgn in ((x0, -1.0), (x1, 1.0)):
        if orn == 'chiwei':      # 唐：鱼尾形，尾尖向内卷，无兽头
            prof = [(0.00, 0.00), (0.30, 0.14), (0.46, 0.46), (0.44, 0.80),
                    (0.26, 1.00), (0.04, 0.94), (-0.10, 0.72), (-0.12, 0.34)]
        elif orn == 'chiwen':    # 宋元：兽头张口吞脊，尾仍上卷、比头短
            prof = [(0.00, 0.00), (0.05, 0.30), (0.02, 0.48), (0.16, 0.52),
                    (0.34, 0.44), (0.44, 0.62), (0.36, 0.84), (0.16, 0.92),
                    (-0.02, 0.76), (-0.08, 0.40)]
        else:                    # 明清：龙形正吻，尾外卷、背上剑把
            prof = [(0.00, 0.00), (0.18, 0.10), (0.34, 0.26), (0.40, 0.52),
                    (0.34, 0.74), (0.20, 0.86), (0.04, 0.80), (-0.06, 0.56),
                    (-0.04, 0.24)]
        xa, xb = rx - 0.065, rx + 0.065
        _xs = 0.86      # 轮廓横向收窄：实测鸱尾比原来这版瘦
        if orn in ('chiwei', 'chiwen'):      # 尾根扎进脊身：基部从脊顶 z 起算，并在脊上补一段脊脚
            zbase = z
            out += box(rx - 0.09, -0.135, z, rx + 0.09, 0.135, z + h * 0.34, kind)
        else:
            zbase = z + h * 0.30
        # 脊饰的宽面在 **x-z 平面**（沿正脊方向展开、厚度在 y 方向）：
        # 这样从正面看到的是鱼尾剪影，剖面（切于 x=0 沿 +x 看）里看到的是它的一片端面厚度，
        # 不会像原来那样在剖面上横出一块斜鳍。
        pts = [(rx - sgn * yy * _xs, zbase + zz * H) for yy, zz in prof]
        ya, yb = -0.062, 0.062
        out.append(_F(tuple((px, ya, pz) for px, pz in pts), kind))
        out.append(_F(tuple((px, yb, pz) for px, pz in reversed(pts)), kind))
        for i in range(len(pts)):
            a2, b2 = pts[i], pts[(i + 1) % len(pts)]
            out.append(_F(((a2[0], ya, a2[1]), (b2[0], ya, b2[1]),
                           (b2[0], yb, b2[1]), (a2[0], yb, a2[1])), kind))
        if orn == 'zhengwen':    # 剑把
            out += box(rx - 0.03, sgn * 0.02 - 0.02, z + h * 0.30 + H * 0.66,
                       rx + 0.03, sgn * 0.02 + 0.02, z + h * 0.30 + H * 1.06, kind)
    _PART[0] = _prev
    return out


def finial(cx, cy, z, scale=1.0, kind='body'):
    """宝顶：座 + 钵 + 相轮 + 宝珠。"""
    _prev = _PART[0]; part('宝顶')
    s = scale
    out = box(cx - 0.30 * s, cy - 0.30 * s, z, cx + 0.30 * s, cy + 0.30 * s, z + 0.18 * s, kind)
    out += prism(cx, cy, 0.26 * s, z + 0.18 * s, z + 0.52 * s, n=14, r_top=0.13 * s, kind=kind)
    out += prism(cx, cy, 0.10 * s, z + 0.52 * s, z + 0.92 * s, n=12, kind=kind)
    out += prism(cx, cy, 0.13 * s, z + 0.92 * s, z + 1.06 * s, n=12, r_top=0.02 * s, kind=kind)
    _PART[0] = _prev
    return out


# ------------------------------------------------------------------ 透明绘制

def _tri_fill(buf, a, b, c):
    """按重心坐标插值深度，写入半分辨率 z-buffer（大 = 近）。"""
    bh, bw = buf.shape
    minx = max(0, int(min(a[0], b[0], c[0])))
    maxx = min(bw - 1, int(max(a[0], b[0], c[0])) + 1)
    miny = max(0, int(min(a[1], b[1], c[1])))
    maxy = min(bh - 1, int(max(a[1], b[1], c[1])) + 1)
    if minx > maxx or miny > maxy:
        return
    (x1, y1, d1), (x2, y2, d2), (x3, y3, d3) = a, b, c
    den = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
    if abs(den) < 1e-9:
        return
    ys = np.arange(miny, maxy + 1)
    xs = np.arange(minx, maxx + 1)
    px, py = np.meshgrid(xs, ys)
    w1 = ((y2 - y3) * (px - x3) + (x3 - x2) * (py - y3)) / den
    w2 = ((y3 - y1) * (px - x3) + (x1 - x3) * (py - y3)) / den
    w3 = 1.0 - w1 - w2
    m = (w1 >= -1e-6) & (w2 >= -1e-6) & (w3 >= -1e-6)
    if not m.any():
        return
    d = w1 * d1 + w2 * d2 + w3 * d3
    sub = buf[miny:maxy + 1, minx:maxx + 1]
    np.maximum(sub, np.where(m, d, -1e9), out=sub)


def _zbuffer(faces, ax, bw, bh, sc):
    """半分辨率 z-buffer：逐三角形按顶点真实深度插值（大 = 近）。"""
    buf = np.full((bh, bw), -1e9, dtype=np.float32)
    for fac in faces:
        quad, kind, meta = _fs(fac)
        if kind == 'accent':
            continue                       # 屋面是玻璃罩，不参与遮挡
        pts2 = [ax.pt(p) for p in quad]
        pts3 = [(p[0] + p[1] + p[2]) for p in quad]
        n = len(pts2)
        trip = [[0, 1, 2]] if n == 3 else [[0, i, i + 1] for i in range(1, n - 1)]
        for t in trip:
            v = [(pts2[i][0] / sc, pts2[i][1] / sc, pts3[i]) for i in t]
            _tri_fill(buf, v[0], v[1], v[2])
    return buf


def _runs(a, b, ax, buf, sc, n=12, tol=0.10):
    """把三维线段切成可见/被遮连续段。"""
    pa, pb = a, b
    out, cur, state = [], [pa], None
    for i in range(1, n + 1):
        t = i / float(n)
        p = (pa[0] + (pb[0] - pa[0]) * t, pa[1] + (pb[1] - pa[1]) * t, pa[2] + (pb[2] - pa[2]) * t)
        sx, sy = ax.pt(p)
        d = p[0] + p[1] + p[2]
        ix, iy = int(sx / sc), int(sy / sc)
        bh, bw = buf.shape
        vis = True
        if 0 <= ix < bw and 0 <= iy < bh:
            vis = buf[iy, ix] <= d + tol
        if state is None:
            state = vis
        if vis != state:
            out.append((cur + [p], state))
            cur = [p]
            state = vis
        else:
            cur.append(p)
    out.append((cur, state))
    return out


def draw_model(cv, model, ax, lw=1.0):
    if OPAQUE[0]:                       # 明细模式：走 z-buffer，画家算法在这儿一定会错
        import zdraw
        fs = [f for f in model['faces']
              if not (FOCUS[0] and _fs(f)[2].get('part') != FOCUS[0])
              and (KEEP[0] is None or _fs(f)[2].get('id') in KEEP[0])]
        zdraw.paint(cv, fs, ax)
        return
    """面 + 线同一条深度序列（远→近），线做逐段可见性判定。"""
    faces = model.get('faces', [])
    lines = model.get('lines', [])
    sc = 2.0
    bw, bh = max(16, cv.w // 2), max(16, cv.h // 2)
    buf = _zbuffer(faces, ax, bw, bh, sc)

    items = []
    _foc = FOCUS[0]
    _keep = KEEP[0]
    for fac in faces:
        quad, kind, meta = _fs(fac)
        _pn = meta.get('part')
        _on = True
        if _foc and _pn != _foc:
            _on = False
        if _keep is not None and meta.get('id') not in _keep:
            _on = False
        pts2 = [ax.pt(p) for p in quad]
        area = 0.0
        for i in range(len(pts2)):
            x0, y0 = pts2[i]
            x1, y1 = pts2[(i + 1) % len(pts2)]
            area += x0 * y1 - x1 * y0
        if abs(area * 0.5) < 0.8:
            continue
        depth = sum(p[0] + p[1] + p[2] for p in quad) / float(len(quad))
        meta = dict(meta, _on=_on)
        items.append((depth, pts2, kind, meta))
        if _on and meta.get('edge', 1) != 0.0:          # 棱边（slim 柱身不描内缝）
            # 按面角色给默认线重：骨（body）/ 皮（mass、screen）/ 饰（accent）
            _dw = {'body': 1.30, 'mass': 0.88, 'screen': 0.80,
                   'accent': 0.70, 'fill': 0.70}.get(kind, 0.95)
            ew_ = meta.get('edge') or _dw
            for i2 in range(len(quad)):
                a3 = quad[i2]
                b3 = quad[(i2 + 1) % len(quad)]
                items.append((depth + 0.05, (a3, b3), 'line',
                              {'col': meta.get('edge_color', INK), 'w': ew_ * lw, 'key': None}))
    for e in lines:
        seg, col, w, key = _line_parts(e)
        if (_foc or _keep is not None) and not key:
            continue                      # 高亮/抽取时只保留作者线（檐口、戗脊这类轮廓）
        if (_foc or _keep is not None) and key:
            # 作者线没有 part 信息：只有高亮屋面系统时才留着（否则是几根飘在空中的红线）
            if (_foc or '') not in ('屋面', '正脊', '脊饰', '宝顶'):
                continue
        depth = sum(p[0] + p[1] + p[2] for p in seg) / float(len(seg))
        items.append((depth + 0.06, seg, 'line', {'col': col, 'w': w, 'key': key}))
    items.sort(key=lambda t: t[0])

    for depth, pts2, kind, meta in items:
        if kind == 'line':
            _draw_seg(cv, pts2, ax, buf, sc, meta['col'], meta['w'] * lw, meta['key'])
            continue
        n = meta.get('n') or (0, 0, 1)
        if kind == 'body' and n[0] * VIEW[0] + n[1] * VIEW[1] + n[2] * VIEW[2] < -0.02:
            continue
        _on = meta.get('_on', True)
        if not _on:
            if GHOST[0] <= 0:
                continue
            cv.poly(pts2, ACCENT if kind == 'accent' else BODY_SIDE, None, 0,
                    max(1, int(255 * GHOST[0])))
            continue                        # 只对实心体做背面剔除；屋面/砖石/板片是玻璃罩，两面都画
        _mk = SOLID[0]
        if OPAQUE[0]:
            # 明细模式：用真实木质色，按法向做一个最简光照明暗（顶面亮、侧面暗）
            if kind == 'accent':
                _base = ACCENT
            else:
                _lum = 0.72 + 0.28 * max(0.0, min(1.0, 0.5 + 0.5 * (n[2] * 0.8 + n[0] * 0.35 - n[1] * 0.25)))
                _base = tuple(max(0, min(255, int(c * _lum))) for c in DETAIL_WOOD)
            cv.poly(pts2, _base, None, 0, 250)
            if abs(n[0] * VIEW[0] + n[1] * VIEW[1] + n[2] * VIEW[2]) < 0.26:
                cv.poly(pts2, None, INK, 1.1)
            continue
        if kind == 'accent':
            col = ACCENT
            _a = meta.get('alpha', FILL_ACC)
            cv.poly(pts2, col, None, 0, min(255, int(_a * _mk)))
        else:
            base = meta.get('fill') or {"body": _shade(n), "screen": SCREEN,
                                        "mass": MASS}.get(kind, BODY_SIDE)
            _al = meta.get('alpha', 150 if kind == 'mass' else FILL_BODY)   # 砖石要比木构实
            cv.poly(pts2, base, None, 0, min(255, int(_al * _mk)))
        # 轮廓线：法向接近垂直视线 → 描边（柱身/体量侧面靠它成形）
        if abs(n[0] * VIEW[0] + n[1] * VIEW[1] + n[2] * VIEW[2]) < 0.26:
            cv.poly(pts2, None, INK, 0.95)


def _line_parts(e):
    """统一三种线写法：
       ((p0, p1, color, w), tag)        —— 贴面线（带平面 tag）
       ((p0, p1), color, w[, key])      —— 普通线
       (p0, p1, color, w[, key])        —— 扁平写法
    """
    if len(e) == 2 and isinstance(e[1], dict):
        seg = e[0]
        return (seg[0], seg[1]), seg[2], seg[3], None
    if isinstance(e[0], (tuple, list)) and len(e[0]) == 2 \
            and isinstance(e[0][0], (tuple, list)) and len(e[0][0]) == 3:
        return (e[0][0], e[0][1]), e[1], e[2], (e[3] if len(e) > 3 else None)
    return (e[0], e[1]), e[2], e[3], (e[4] if len(e) > 4 else None)


# 三档线重：骨（柱梁斗拱）/ 皮（墙面门窗台基）/ 饰（瓦垄脊饰门钉天花）
_TIER = ((1.20, 1.30), (0.95, 1.00), (0.75, 0.85), (0.60, 0.65), (0.0, 0.50))


def _tier_w(w):
    for lo, nw in _TIER:
        if w >= lo:
            return nw
    return w


def _draw_seg(cv, seg, ax, buf, sc, col, w, key):
    if key:
        cv.line([ax.pt(seg[0]), ax.pt(seg[1])], col, w)
        return
    w = _tier_w(w)
    _halo = bool(HALO) and _PART[0] in HALO
    for pts, vis in _runs(seg[0], seg[1], ax, buf, sc):
        if len(pts) < 2:
            continue
        p2 = [ax.pt(p) for p in pts]
        if vis:
            if _halo:                       # 垫一道纸色：线在玻璃罩下也立得住
                cv.line(p2, PAPER, w + 2.4)
            cv.line(p2, col, w)
        elif HIDDEN_LINES:
            cv.dash(p2, INK4, max(0.6, w * 0.85), 3.4, 3.2, 128)


# ------------------------------------------------------------------ 构件拓扑
def graph_from_faces(faces, tol=None):
    """从面的 part/layer 聚成构件节点，并按「上表面贴着下构件上表面」推 rests_on。

    不做人工标注：只看包围盒。返回 {nodes:[{part,layer,box,rests_on}], order:[...]}。
    """
    # 同名构件可能分成上下两段（如额枋与撩檐枋都叫「额枋」）：
    # 先按 (layer, part) 收集面盒，再按 z 聚成互不相连的节点
    raw = {}
    for f in faces:
        q, kind, m = _fs(f)
        pn = m.get('part')
        if not pn:
            continue
        key = (m.get('layer', 0), pn)
        b = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]
        for p in q:
            b[0] = min(b[0], p[0]); b[1] = min(b[1], p[1]); b[2] = min(b[2], p[2])
            b[3] = max(b[3], p[0]); b[4] = max(b[4], p[1]); b[5] = max(b[5], p[2])
        raw.setdefault(key, []).append(b)

    lst = []
    for (lay, pn), bxs in raw.items():
        bxs.sort(key=lambda b: b[2])
        cur = list(bxs[0])
        for b in bxs[1:]:
            if b[2] - cur[5] <= 0.55:            # 竖向相连 → 同一段
                cur = [min(cur[0], b[0]), min(cur[1], b[1]), min(cur[2], b[2]),
                       max(cur[3], b[3]), max(cur[4], b[4]), max(cur[5], b[5])]
            else:
                lst.append({'part': pn, 'layer': lay, 'box': cur})
                cur = list(b)
        lst.append({'part': pn, 'layer': lay, 'box': cur})
    if tol is None:
        _z = max((n['box'][5] - n['box'][2]) for n in lst) if lst else 1.0
        tol = max(0.22, _z * 0.06)

    def _ov(a, b):
        return (min(a[3], b[3]) - max(a[0], b[0]) > -0.05) and \
               (min(a[4], b[4]) - max(a[1], b[1]) > -0.05)

    for n in lst:
        best, bd = None, 1e9
        for m in lst:
            if m is n or m['layer'] >= n['layer']:
                continue
            dz = n['box'][2] - m['box'][5]
            if abs(dz) <= tol and _ov(n['box'], m['box']):
                d = abs(dz) + abs((n['box'][0] + n['box'][3]) * 0.5
                                  - (m['box'][0] + m['box'][3]) * 0.5) * 0.2
                if d < bd:
                    best, bd = m, d
        n['rests_on'] = best['part'] if best else None
    return {'nodes': lst}


def auto_chain(model):
    """从构造层推传力链：每层取标高最高的那一件，串成中轴自顶向下的折线。

    不再手写坐标——换一座建筑，链自动跟着标高走。
    """
    g = model.get('graph')
    if not g or not g.get('nodes'):
        return None, None, None
    by = {}
    for n in g['nodes']:
        L = int(n['layer'] or 0)
        if L <= 0:
            continue
        if L not in by or n['box'][5] > by[L]['box'][5]:
            by[L] = n
    if not by:
        return None, None, None
    levels = sorted(by, reverse=True)
    zs, names = [], []
    for L in levels:
        z = by[L]['box'][5]
        if zs and z >= zs[-1] - 1e-6:      # 保证单调向下
            continue
        zs.append(z); names.append(by[L]['part'])
    if len(zs) < 2:
        return None, None, None
    chain = [(0.0, 0.0, z) for z in zs] + [(0.0, 0.0, 0.0)]
    return chain, (0.0, 0.0), '→'.join(names)



def bracket_qipuzuo(pts, z0, z1, kind='body', mode='zt'):
    """七铺作双杪双下昂（佛光寺东大殿式）：四跳——两跳华栱 + 两跳下昂。

    **比例是结构示意，不是逐件考据**：佛光寺的材分°（材厚/栔广/各跳分位）
    没有像南禅寺那样核到三源一致，这里只保证"四跳、双杪在下双昂在上、
    计心造跳头放横栱、昂嘴朝下"的构造关系对；数值待考后再改。
    """
    _prev = _PART[0]
    part('斗拱')
    h = z1 - z0
    F = h / 116.0                     # 示意模数：栌斗 20 + 四跳 84 + 昂尾 12
    HOUD = 32 * F
    MAT = 10 * F
    TSU = 11 * F
    DAN = 15 * F
    ZU = 21 * F
    Z = lambda fen: z0 + fen * F

    out = []
    cx = sum(q[0] for q in pts) / float(len(pts))
    cy = sum(q[1] for q in pts) / float(len(pts))
    _xs = [q[0] for q in pts]
    _ys = [q[1] for q in pts]
    _x0, _x1, _y0, _y1 = min(_xs), max(_xs), min(_ys), max(_ys)

    def _dir(x, y):
        _t = 1e-6
        if abs(y - _y0) < _t or abs(y - _y1) < _t:
            return 0.0, (1.0 if y > (_y0 + _y1) * 0.5 else -1.0)
        if abs(x - _x0) < _t or abs(x - _x1) < _t:
            return (1.0 if x > (_x0 + _x1) * 0.5 else -1.0), 0.0
        vx, vy = x - cx, y - cy
        L = math.hypot(vx, vy) or 1.0
        return vx / L, vy / L

    def _mk(nm):
        MEMBER[0] = nm

    def _one(x, y, vx, vy):
        tx, ty = -vy, vx
        o = []
        _mk('栌斗')
        o += _dou3(x, y, Z(0), HOUD * 0.5, 20 * F, kind,
                   ear=8 / 20.0, ping=4 / 20.0, cont=8 / 20.0, taper=0.62)
        _mk('泥道栱')
        o += _arm(x, y, tx, ty, 62 * F, MAT, Z(20), DAN, kind)
        # 第一跳华栱（足材）
        _mk('华栱（第一跳）')
        o1 = 27 * F
        i1 = 32 * F
        _mk('华栱（第一跳）')
        o += _arm(x + vx * (o1 - i1) * 0.5, y + vy * (o1 - i1) * 0.5,
                  vx, vy, o1 + i1, TSU, Z(20), ZU, kind)
        _mk('交互斗')
        _ly_ = abs(vy) > abs(vx)
        o += _dou3(x + vx * o1, y + vy * o1, Z(41),
                   8 * F if _ly_ else 9 * F, 10 * F, kind,
                   ear=4 / 10.0, ping=2 / 10.0, cont=4 / 10.0, taper=0.66,
                   hy=9 * F if _ly_ else 8 * F)
        # 跳头计心：横栱一道（令栱）
        _mk('令栱')
        o += _arm(x + vx * o1, y + vy * o1, tx, ty, 72 * F, MAT, Z(41), DAN, kind)
        # 第二跳华栱（足材）
        _mk('华栱（第二跳）')
        o2 = o1 + 20 * F
        i2 = i1 + 16 * F
        o += _arm(x + (vx * (o2 - i2) * 0.5), y + (vy * (o2 - i2) * 0.5),
                  vx, vy, o2 + i2, TSU, Z(62), ZU, kind)
        _mk('交互斗')
        o += _dou3(x + vx * o2, y + vy * o2, Z(83), 9 * F, 10 * F, kind,
                   ear=4 / 10.0, ping=2 / 10.0, cont=4 / 10.0, taper=0.66)
        # 第三、四跳：下昂（斜出，昂嘴朝下）
        for (o_f, i_f, zf, tagnm) in ((24, 34, 83, '下昂（第一跳）'),
                                      (26, 30, 104, '下昂（第二跳）')):
            _mk(tagnm)
            _out, _in = o_f * F, i_f * F
            prof = _ang_profile(_in, Z(zf + 21), _out, Z(zf), TSU, tip=0.16)
            o += _slab((x, y), (vx, vy), (tx, ty), prof, TSU, kind)
            _mk('交互斗')
            o += _dou3(x + vx * _out, y + vy * _out, Z(zf + 6), 9 * F, 10 * F, kind,
                       ear=4 / 10.0, ping=2 / 10.0, cont=4 / 10.0, taper=0.66)
        # 正心：两层柱头枋 + 驼峰 + 牛脊枋
        _mk('柱头枋')
        o += _arm(x, y, tx, ty, 96 * F, MAT, Z(35), DAN, kind)
        o += _arm(x, y, tx, ty, 96 * F, MAT, Z(56), DAN, kind)
        _mk('橑檐枋')
        o += _arm(x + vx * (o2 + 26 * F - 6 * F), y + vy * (o2 + 26 * F - 6 * F),
                  tx, ty, 96 * F, MAT, Z(104), DAN, kind)
        return o

    if mode == 'zj':
        sgx = 1.0 if cx >= 0 else -1.0
        sgy = 1.0 if cy >= 0 else -1.0
        out += _one(cx, cy, sgx, 0.0)
        out += _one(cx, cy, 0.0, sgy)
        _PART[0] = _prev
        return out
    for (x, y) in pts:
        vx, vy = _dir(x, y)
        out += _one(x, y, vx, vy)
    _PART[0] = _prev
    return out

def draw_chain(cv, model, ax, f_small):
    """传力链：朱红粗线 + 节点圆 + 箭头。"""
    chain = list(model.get('chain') or [])
    axis = model.get('chainAxis')
    if axis:
        chain = [(axis[0], axis[1], q[2]) for q in chain]
    if len(chain) < 2:
        return
    pts = [ax.pt(p) for p in chain]
    cv.line(pts, ACCENT, 2.3, alpha=200)
    for (x, y) in pts:
        cv.ellipse(x, y, 6.0, 6.0, fill=PAPER)
        cv.ellipse(x, y, 4.2, 4.2, fill=ACCENT)
    (x0, y0), (x1, y1) = pts[-2], pts[-1]
    ang = math.atan2(y1 - y0, x1 - x0)
    for sgn in (-0.42, 0.42):
        cv.line([(x1, y1), (x1 - 15 * math.cos(ang - sgn), y1 - 15 * math.sin(ang - sgn))],
                ACCENT, 2.0)


def draw_callouts(cv, model, ax, f_name, f_num, x_col=118, row_h=52, top=None,
                  r_leg=21, r_mark=26, ts=1.0, marks_only=False):
    """图上编号标记（图例由 _legend_strip 画）。"""
    cals = list(model.get('callouts', []))
    # 同名构件只编号一次（否则图例会同时出现「金柱（减柱造）」「金柱」两条）
    _seen_lab, _uniq = set(), []
    for c in cals:
        lab = str(c.get('label', '')).split('（')[0]
        if lab in _seen_lab:
            if lab == '斗拱':
                for _q in _uniq:
                    if str(_q.get('label', '')).startswith('斗拱'):
                        _q['label'] = '斗拱（六铺作单抄双下昂·次间斜拱）'
            continue
        _seen_lab.add(lab)
        _uniq.append(c)
    cals = _uniq
    for c in cals:
        pn = _part_of(c.get('label'))
        if pn:
            hit, vis = _vis_anchor(model, ax, cv.w, cv.h, pn, c['at'])
            if hit:
                c['_pxy'] = hit
            else:
                c['lead'] = True          # 该构件被完全遮住：标记外移 + 引线
    def _pp(c):
        if c.get('xy'):
            return [c['xy'][0] * cv.w, c['xy'][1] * cv.h]
        if c.get('_pxy'):
            return list(c['_pxy'])
        return list(ax.pt(c['at']))
    num_of = {id(c): i for i, c in enumerate(cals)}   # 编号按 callout 原始顺序，与图例一致
    cals.sort(key=lambda c: -_pp(c)[1])
    placed = [_pp(c) for c in cals]
    # 带引线的构件：把标记先拖到构件上方，再说避让
    for i, c in enumerate(cals):
        if c.get('lead'):
            px0, py0 = placed[i]
            cx0, cy0 = cv.w * 0.5, cv.h * 0.46
            dx, dy = px0 - cx0, py0 - cy0
            n = math.hypot(dx, dy) or 1.0
            placed[i][0] = px0 + dx / n * r_mark * 2.4
            placed[i][1] = py0 + dy / n * r_mark * 2.4
    rr = r_mark * 1.25      # 只做轻微避让：宁可挤一点，也不能离开构件
    for _ in range(60):
        moved = False
        for i in range(len(placed)):
            for j in range(i + 1, len(placed)):
                dx = placed[j][0] - placed[i][0]
                dy = placed[j][1] - placed[i][1]
                d = math.hypot(dx, dy)
                if d < rr:
                    if d < 1e-3:
                        dx, dy, d = 0.0, rr, rr
                    push = (rr - d) * 0.30
                    ux, uy = dx / d, dy / d
                    placed[j][0] += ux * push
                    placed[j][1] += uy * push
                    placed[i][0] -= ux * push
                    placed[i][1] -= uy * push
                    moved = True
        if not moved:
            break
    for idx, c in enumerate(cals, 1):
        sx, sy = placed[idx - 1]
        if c.get('_lead_to'):
            anchor = [c['_lead_to'][0] * cv.w, c['_lead_to'][1] * cv.h]
        elif c.get('xy'):
            anchor = [sx, sy]            # 人工指定坐标：徽标就压在构件上，不画引线
        else:
            anchor = list(c['_pxy']) if c.get('_pxy') else list(ax.pt(c['at']))
        if math.hypot(anchor[0]-sx, anchor[1]-sy) > r_mark * 1.15:   # 被避让挤开 → 画引线指回去
            ex, ey = anchor
            d = math.hypot(ex - sx, ey - sy)
            if d > 1e-3:
                ux, uy = (ex - sx) / d, (ey - sy) / d
                # 虚线引到构件，末端点一个小红点
                seg = 9
                n = int(max(1, (d - r_mark) / (seg * 1.7)))
                for k in range(n):
                    a = r_mark + k * seg * 1.7
                    b = min(d - 2, a + seg)
                    cv.line([(sx + ux * a, sy + uy * a), (sx + ux * b, sy + uy * b)], INK3, 0.9)
                cv.ellipse(ex, ey, 3.4, 3.4, fill=ACCENT)
        cv.ellipse(sx, sy, r_mark, r_mark, fill=PAPER, outline=ACCENT, lw=1.7, alpha=238)
        cv.text(sx, sy + 2, '%02d' % (num_of[id(c)] + 1), f_num, ACCENT_DEEP, anchor='mm')
    return None





_PART_KEYS = (('桥面', '桥面'), ('栏板', '栏板望柱'), ('望柱', '栏板望柱'), ('桥台', '桥台'),
              ('台基', '台基'), ('踏跺', '台基'), ('踏道', '台基'), ('柱础', '柱础'),
              ('直棂窗', '门窗'), ('槛窗', '门窗'), ('支摘窗', '门窗'), ('漏窗', '门窗'),
              ('窗', '门窗'), ('板门', '门窗'), ('门', '门窗'),
              ('额枋', '额枋'), ('阑额', '额枋'), ('平板枋', '额枋'),
              ('斗拱', '斗拱'), ('铺作', '斗拱'),
              ('墙', '墙体'), ('金柱', '柱身'), ('角柱', '柱身'), ('檐柱', '柱身'), ('柱', '柱身'),
              ('屋面', '屋面'), ('四坡', '屋面'), ('翼角', '屋面'), ('正脊', '正脊'),
              ('鸱尾', '正脊'), ('梁架', '梁架'), ('檩', '梁架'), ('椽', '梁架'),
              ('宝顶', '宝顶'), ('栏杆', '栏杆'), ('拱券', '拱券'))


def _part_of(label):
    for k, v in _PART_KEYS:
        if k in (label or ''):
            return v
    return None


def _anchor_for(model, at):
    """把标注点落到该构件自身「最近且朝向相机的一个面」的形心。"""
    import math as _m
    best, bd = None, 1e9
    for fac in model.get('faces', []):
        quad, kind, meta = _fs(fac)
        pn = meta.get('part')
        if not pn:
            continue
        if pn not in (_PART_TARGET[0],):
            continue
        n = meta.get('n') or _norm(quad[0], quad[1], quad[2])
        if (n[0] + n[1] + n[2]) <= 0.10:      # 背对相机
            continue
        cx_ = sum(q[0] for q in quad) / len(quad)
        cy_ = sum(q[1] for q in quad) / len(quad)
        cz_ = sum(q[2] for q in quad) / len(quad)
        d = _m.dist((cx_, cy_, cz_), at)
        if d < bd:
            bd, best = d, (cx_, cy_, cz_)
    return best




def _id_map(model, ax, W, H, sc=0.3, include_accent=False):
    """按画家顺序把每个面画进 id 图：像素值 = 面序号+1，最终留下的是真正可见的面。"""
    from PIL import Image as _I, ImageDraw as _D
    w, h = max(32, int(W * sc)), max(32, int(H * sc))
    im = _I.new('I', (w, h), 0)
    dr = _D.Draw(im)
    order = []
    for idx, fac in enumerate(model.get('faces', [])):
        quad, kind, meta = _fs(fac)
        pts2 = [ax.pt(q) for q in quad]
        area = 0.0
        for i2 in range(len(pts2)):
            x0, y0 = pts2[i2]
            x1, y1 = pts2[(i2 + 1) % len(pts2)]
            area += x0 * y1 - x1 * y0
        if abs(area * 0.5) < 0.8:
            continue
        if kind == 'accent' and not include_accent:
            continue
        depth = sum(q[0] + q[1] + q[2] for q in quad) / float(len(quad))
        order.append((depth, idx, pts2, kind, meta))
    order.sort(key=lambda t: t[0])
    for depth, idx, pts2, kind, meta in order:
        n = meta.get('n')
        if kind == 'body' and n and (n[0] * VIEW[0] + n[1] * VIEW[1] + n[2] * VIEW[2]) < -0.02:
            continue
        dr.polygon([(x * sc, y * sc) for x, y in pts2], fill=idx + 1)
    return im, sc



def _vis_anchor(model, ax, W, H, part_name, at):
    """在该构件的面里找「确实露在最前」的位置：面内多点取样，取首个可见点。
    返回 ((x, y), visible)。"""
    im, sc = _id_map(model, ax, W, H, include_accent=True)
    px = im.load()
    w, h = im.size
    best, bd = None, 1e9
    for idx, fac in enumerate(model.get('faces', [])):
        quad, kind, meta = _fs(fac)
        if meta.get('part') != part_name:
            continue
        cx_ = sum(q[0] for q in quad) / len(quad)
        cy_ = sum(q[1] for q in quad) / len(quad)
        cz_ = sum(q[2] for q in quad) / len(quad)
        # 面内取样：中心 + 朝每个顶点收 45%
        pts = [(cx_, cy_, cz_)]
        for q in quad:
            pts.append((cx_ + (q[0] - cx_) * 0.45,
                        cy_ + (q[1] - cy_) * 0.45,
                        cz_ + (q[2] - cz_) * 0.45))
        for cand in pts:
            sx, sy = ax.pt(cand)
            ix, iy = int(sx * sc), int(sy * sc)
            if not (0 <= ix < w and 0 <= iy < h):
                continue
            if px[ix, iy] != idx + 1:      # 该点看到的是别的面 → 被挡
                continue
            d = math.dist(cand, at)
            if d < bd:
                bd, best = d, (sx, sy)
    if best is None:
        return None, False
    # 该构件露出的面积太小（基本被遮住）→ 也算「看不见」，改为外移标记
    cnt = 0
    ids = set()
    for i2, fac in enumerate(model.get('faces', [])):
        if _fs(fac)[2].get('part') == part_name:
            ids.add(i2 + 1)
    if ids:
        for yy in range(h):
            for xx in range(w):
                if px[xx, yy] in ids:
                    cnt += 1
                    if cnt >= 500:
                        break
            if cnt >= 500:
                break
    return (best, True) if cnt >= 500 else (None, False)

def _part_anchor(model, ax, W, H, part_name):
    """该构件在画面上真正可见像素的重心（逻辑坐标）；完全被挡则返回 None。"""
    im, sc = _id_map(model, ax, W, H)
    want = set()
    for idx, fac in enumerate(model.get('faces', [])):
        if _fs(fac)[2].get('part') == part_name:
            want.add(idx + 1)
    if not want:
        return None
    px = im.load()
    w, h = im.size
    xs = ys = n = 0
    for y in range(h):
        row = [px[x, y] for x in range(w)]
        for x, v in enumerate(row):
            if v in want:
                xs += x
                ys += y
                n += 1
    if n < 12:
        return None
    return (xs / float(n) / sc, ys / float(n) / sc, n)


def _snap_visible(model, p, reach=3.2):
    """把标记点吸附到「最近的、朝向相机的面」的形心，保证标在看得见的一面。"""
    import math as _m
    view = (1.0, 1.0, 1.0)
    best, bd = None, 1e9
    for fac in model.get('faces', []):
        quad = _fs(fac)[0]
        if len(quad) < 3:
            continue
        # 面法向（取前三点）
        ax_, ay_, az_ = quad[0]
        bx_, by_, bz_ = quad[1]
        cx_, cy_, cz_ = quad[2]
        u1 = (bx_ - ax_, by_ - ay_, bz_ - az_)
        u2 = (cx_ - ax_, cy_ - ay_, cz_ - az_)
        nx = u1[1] * u2[2] - u1[2] * u2[1]
        ny = u1[2] * u2[0] - u1[0] * u2[2]
        nz = u1[0] * u2[1] - u1[1] * u2[0]
        nl = _m.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        if (nx + ny + nz) / nl <= 0.12:      # 背对相机
            continue
        cxm = sum(q[0] for q in quad) / len(quad)
        cym = sum(q[1] for q in quad) / len(quad)
        czm = sum(q[2] for q in quad) / len(quad)
        d = _m.dist((cxm, cym, czm), p)
        if d < bd:
            bd, best = d, (cxm, cym, czm)
    if best is not None and bd <= reach:
        return best
    return p

def truss_frame(xs, yh, z0, ridge_z, bw=0.15, kind='body', apex_of=None, z_base=None,
                y_posts=None):
    """屋架：下弦 + 两斜撑 + 脊瓜柱（任意 x 位置的排架）。

    apex_of(x) 给该榀的脊高：庑殿两山面那两榀不到脊，要收到撒头面上；
    不给就一律到 ridge_z。
    """
    _prev = _PART[0]; part('梁架')
    out = []
    for x in xs:
        zt = ridge_z if apex_of is None else apex_of(x)
        out += _beam3((x, -yh, z0), (x, yh, z0), bw, kind)          # 下弦
        out += _beam3((x, -yh, z0), (x, 0, zt), bw, kind)            # 南斜撑
        out += _beam3((x, yh, z0), (x, 0, zt), bw, kind)             # 北斜撑
        out += _beam3((x, 0, z0), (x, 0, zt), bw * 0.8, kind)        # 脊瓜柱
        if z_base is not None and z_base < z0 - 1e-6:
            # 下弦到栿顶之间的瓜柱：不做就悬空（栿在斗栱 51–72 分°，屋架在 95 分° 之上）
            # 瓜柱必须落在有栿的位置：檐柱线 ±hd（不是屋面出挑的 ±yh），否则悬空
            for _yy in (y_posts if y_posts else (-yh, 0.0, yh)):
                out += _beam3((x, _yy, z_base), (x, _yy, z0), bw * 0.7, kind)
    _PART[0] = _prev
    return out



def beam_frame_layered(xs, hd, z_tie, ridge_z, kind='body', bw=0.17, roof=None, rafters=False, anchor_beams=False):
    """层叠梁架（减柱/移柱殿用）：六椽栿 → 蜀柱 → 四椽栿 → 蜀柱 → 平梁 → 脊瓜柱。

    落地柱被减掉之后，跨度全靠这几层栿逐级缩短转递，剖面里能直接读出「哪根柱被减了」。
    """
    _prev = _PART[0]
    part('梁架')
    out = []
    h6 = 0.55                                   # 六椽栿 截面高
    h4 = 0.45
    h2 = 0.38
    # 屋面剖面曲线：梁架/檩/椽都要"贴"着它，否则各画一套标高就会互相穿插
    def _zroof(y):
        if not roof:
            return None
        _x0, _x1, _yh, _tx0, _tx1, _tz, _eave, _curve = roof
        _t = max(0.0, 1.0 - abs(y) / max(_yh, 1e-6))
        return _eave + (_tz - _eave) * (_t ** _curve)

    def _ridge_at(x):
        """该榀的脊顶标高：庑殿推山后，端榀的屋脊比中央低，脊瓜柱不能一律顶到 ridge_z，否则穿出屋面。"""
        if not roof:
            return ridge_z
        _x0, _x1, _yh, _tx0, _tx1, _tz, _eave, _curve = roof
        _xt = min(abs(_tx0), abs(_tx1))
        _xb = max(abs(_x0), abs(_x1))
        if abs(x) <= _xt + 1e-6 or _xb <= _xt + 1e-6:
            return ridge_z
        _t = min(1.0, (abs(x) - _xt) / (_xb - _xt))
        return _tz - (_tz - _eave) * _t

    for x in xs:
        _rz = _ridge_at(x)
        y6 = hd + 0.12                          # 六椽栿：压过前后檐柱线（0.97hd 会差 0.29 m 搭不上，看着像悬空）
        out += _beam3((x, -y6, z_tie), (x, y6, z_tie), bw, kind)
        y4 = hd * 0.50                          # 四椽栿：端头落在内金柱（±hd*0.5）上
        y2 = hd * 0.25                          # 平梁：收进一架（hd*0.25）
        # 栿顶标高按屋面反算（椽 0.16 + 檩 0.20 的净距），保证「椿 - 檩 - 栿」层层贴合
        _zr4, _zr2 = (_zroof(y4), _zroof(y2)) if anchor_beams else (None, None)
        z4 = (_zr4 - 0.36) if _zr4 else (z_tie + h6 + 1.55)
        out += _beam3((x, -y4, z4), (x, y4, z4), bw * 0.94, kind)
        z2 = (_zr2 - 0.36) if _zr2 else (z4 + h4 + 1.35)
        out += _beam3((x, -y2, z2), (x, y2, z2), bw * 0.88, kind)
        for _y in (-y4 - 0.10, y4 + 0.10):      # 下层瓜柱（加粗到 0.20，否则支不住上面的栿，看着飘）
            out += _beam3((x, _y, z_tie + h6), (x, _y, z4), 0.34, kind)
        for _y in (-y2 - 0.10, y2 + 0.10):      # 上层瓜柱
            out += _beam3((x, _y, z4 + h4), (x, _y, z2), 0.34, kind)
        out += _beam3((x, 0.0, z2), (x, 0.0, _rz), 0.30, kind)   # 脊瓜柱（端榀按推山后的脊高收头）
        for _y in (-hd, hd):                     # 栿端垫木：压在檐柱头斗栱上，避免端榀看着悬空
            out += _beam3((x, _y, z_tie - 0.42), (x, _y, z_tie), bw * 0.72, kind)
        for _y in (-y2, y2):                     # 叉手
            out += _beam3((x, _y, z2), (x, 0.0, ridge_z - 0.35), bw * 0.40, kind)
    # 檩（槫）：沿面阔方向贯通，把各榀在进深方向串起来 —— 缺这一层，梁架之间是“断”的，端榀自然显飘。
    # 但檩不能一根通到柱网两端：庑殿屋面在标高 z 处的 x 轮廓已经收坡，
    # 通长的檩会从屋面两侧探出去（正立面里就是「屋顶外面挂了三根横栏杆」）。按屋面反算 x 界。
    def _xlim(z):
        if not roof:
            return xs[0] - 0.35, xs[-1] + 0.35
        x0, x1, yh, tx0, tx1, tz, eave, curve = roof
        if tz <= eave + 1e-6:
            return x0 + 0.1, x1 - 0.1
        t = ((z - eave) / (tz - eave)) ** (1.0 / max(curve, 1e-6))
        t = min(1.0, max(0.0, t))
        return x0 + (tx0 - x0) * t + 0.12, x1 + (tx1 - x1) * t - 0.12

    _pur = 0.20
    _xa, _xb = _xlim(ridge_z)
    out += _beam3((_xa, 0.0, ridge_z - _pur * 0.5), (_xb, 0.0, ridge_z - _pur * 0.5), _pur, kind)   # 脊檩
    for _y in (-hd * 0.25, hd * 0.25):
        _xa, _xb = _xlim(z2)
        out += _beam3((_xa, _y, z2 - _pur), (_xb, _y, z2 - _pur), _pur, kind)                       # 上金檩
    for _y in (-hd * 0.50, hd * 0.50):
        _xa, _xb = _xlim(z4)
        out += _beam3((_xa, _y, z4 - _pur), (_xb, _y, z4 - _pur), _pur, kind)                       # 下金檩
    # 椽：贴屋面内侧、沿坡密排，一头搭檩、一头挑出檐口。
    # 之前只画梁架与檩，进深方向仍是空的 —— 梁看起来就"悬"了；椽把屋面与檩串起来。
    if roof and rafters:                        # 椽默认不画（真实椽距 0.3 m，画满会盖住梁架）
        x0, x1, yh, tx0, tx1, tz, eave, curve = roof
        _pur = ((0.0, ridge_z), (hd * 0.25, z2), (-hd * 0.25, z2), (hd * 0.50, z4), (-hd * 0.50, z4))
        # 椽只铺脊长范围内：更靠外的檐口段在庑殿里由山面坡的椽接手，画多了会穿出屋面轮廓。
        _xa, _xb = max(x0, tx0) + 0.35, min(x1, tx1) - 0.35
        _span = _xb - _xa
        _n = max(2, int(_span / 1.70))
        for _i in range(_n + 1):
            _x = _xa + _span * _i / _n
            for _s in (-1, 1):
                _pts = []
                for _k in range(11):                    # 采样要密：举折是凹曲线，两点连线会从屋面穿出去
                    _y = _s * yh * (1.0 - _k / 10.0)
                    _z = _zroof(_y) - 0.16              # 椽恒贴屋面，不再按檩顶抬高（会形成波浪）
                    _pts.append((_x, _y, _z))
                for _a, _b in zip(_pts, _pts[1:]):
                    out += _beam3(_a, _b, 0.065, 'screen')
    _PART[0] = _prev
    return out


def _edge_cols(pts, cps=2):
    """沿多边形每条边均布柱子（含两端，去重）。"""
    out = []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        m = max(1, cps - 1)
        for j in range(m):
            t = j / float(m)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    seen, uniq = set(), []
    for q in out:
        key = (round(q[0], 3), round(q[1], 3))
        if key not in seen:
            seen.add(key)
            uniq.append(q)
    return uniq


def _poly_platform(pts, k=0.0, h=0.45, n=3):
    """多边形台基：外扩 k 的棱柱 + 每面砖缝。"""
    import math as _m
    npts = []
    cx = sum(q[0] for q in pts) / len(pts)
    cy = sum(q[1] for q in pts) / len(pts)
    for q in pts:
        dx, dy = q[0] - cx, q[1] - cy
        d = _m.hypot(dx, dy) or 1.0
        npts.append((q[0] + dx / d * k, q[1] + dy / d * k))
    f = extrude(npts, 0.0, h, 'mass')
    ln = []
    for i in range(len(npts)):
        a, b = npts[i], npts[(i + 1) % len(npts)]
        L = _m.hypot(b[0] - a[0], b[1] - a[1])
        ln += brick_quad((a[0], a[1], 0.0), (b[0] - a[0], b[1] - a[1], 0.0), (0.0, 0.0, h),
                         max(1, int(L / 0.62)), max(1, int(h / 0.20)))
    return f, ln


def build_ting(p):
    side = float(p.get('side', 4.2))
    n = int(p.get('sides', 4))
    eaves = int(p.get('eaves', 2))
    cps = int(p.get('col_per_side', 2))
    br = bool(p.get('brackets', True))
    fin = bool(p.get('finial', True))
    lat = bool(p.get('lattice', True))

    if n <= 4:
        half = side / 2.0
        ring = lambda r: _square(0, 0, r)
        eave_r = half + 0.96
    else:
        half = side / (2.0 * math.sin(math.pi / n))          # 外接圆半径
        ring = lambda r: poly_ring(r, n, rot=math.pi / 2)
        eave_r = half + 0.72

    f, ln, cal = [], [], []
    if n <= 4:
        f += platform(0, 0, half + 0.70, half + 0.70, 0.45, 3)
        ln += brick_box_sides(-half - 0.70, -half - 0.70, half + 0.70, half + 0.70, 0.0, 0.45)
    else:
        pf, pl = _poly_platform(ring(half + 0.70), 0.0, 0.45, 3)
        f += pf
        ln += pl
    cal.append({'at': (half + 0.95, -0.7, 0.34), 'label': '台基踏跺'})
    cal.append({'at': (0.9, -(half + 0.70), 0.26), 'label': '台明'})

    zt = 0.45 + (2.60 if eaves > 1 else 2.75)
    pts = _edge_cols(ring(half), cps)
    for (x, y) in pts:
        f += column(x, y, 0.45, zt)
    f += beam_ring(pts, zt, zt + 0.26, 0.10)
    cal.append({'at': (-half * 0.42, -half, zt + 0.13), 'label': '额枋'})
    if lat:
        pf, pl = lattice_panel(ring(half), zt - 0.30, zt, 0.24)
        f += pf
        ln += pl
        cal.append({'at': (half * 0.46, -half, zt - 0.16), 'label': '挂落'})

    z1 = zt + 0.26
    if br:
        f += bracket_set(_edge_cols(ring(half + 0.16), cps), z1, z1 + 0.44, proj=0.34)
        cal.append({'at': (-half * 0.52, -half - 0.16, z1 + 0.22), 'label': '斗拱'})
        z1 += 0.44
    z1 += 0.12                                                # 檩：屋面从斗拱顶之上起坡

    if eaves > 1:
        h2 = half * 0.60
        rf, rl = roof_ring(ring(eave_r), z1, ring(h2 + 0.20), z1 + 0.92, alpha=int(24 * ROOF_ALPHA))
        f += rf
        ln += rl
        cal.append({'at': (0, -eave_r * 0.92, z1 + 0.34), 'label': '下檐屋面'})
        zb = z1 + 0.92
        f += extrude(ring(h2 + 0.12), zb - 0.16, zb, 'body')          # 平坐楼板
        zc = zb + 2.05
        p2 = _edge_cols(ring(h2), cps)
        for (x, y) in p2:
            f += column(x, y, zb, zc)
        pf, pl = lattice_panel(ring(h2 - 0.06), zb + 0.30, zc - 0.16, 0.22)
        f += pf
        ln += pl
        f += beam_ring(p2, zc - 0.16, zc, 0.09)
        cal.append({'at': (-h2 * 0.5, -h2, zb + 1.0), 'label': '上层柱窗'})
        cal.append({'at': (0, -(h2 + 0.12), zb - 0.08), 'label': '平坐'})
        z1 = zc
        if br:
            f += bracket_set(_edge_cols(ring(h2 + 0.16), cps), z1, z1 + 0.42, proj=0.30)
            z1 += 0.42
        z1 += 0.10
        ur = h2 + 0.80
        apex = z1 + max(1.86, 0.82 * ur)
        rf, rl = roof_pyramid(ring(ur), z1, apex, lift=0.17 * ur, chu=0.07 * ur)
        f += rf
        ln += rl
        cal.append({'at': (-h2 * 0.4, -ur, z1 + 0.30), 'label': '上檐屋面'})
        top = apex
    else:
        apex = z1 + max(2.05, 0.78 * eave_r)
        rf, rl = roof_pyramid(ring(eave_r), z1, apex, lift=0.135 * eave_r, chu=0.060 * eave_r)
        f += rf
        ln += rl
        cal.append({'at': (0, -eave_r, z1 + 0.14), 'label': '屋面'})
        top = apex

    eh = eave_r if eaves == 1 else half * 0.60 + 0.80
    cal.append({'at': (-eh * 0.55, -eh, z1 + 0.34), 'label': '翼角起翘'})
    if fin:
        f += finial(0, 0, top - 0.05, 1.0)
        cal.append({'at': (0, 0, top + 0.30), 'label': '宝顶'})

    chain = [(0, 0, top + 0.55), (0, 0, top), (0, 0, z1), (0, 0, zt), (0, 0, 0.45), (0, 0, 0.0)]
    meta = {'span': eave_r * 2, 'height': top + 0.55, 'axis': (0.0, 0.0)}
    return {'faces': f, 'lines': ln, 'callouts': cal, 'chain': chain, 'chainAxis': (0.0, 0.0),
            'chainLabel': '荷载自上而下', 'meta': meta, 'chainAxis': (0.0, 0.0)}


# ------------------------------------------------------------------ 二、廊

def build_lang(p):
    bays = int(p.get('bays', 3))
    bay = float(p.get('bay', 2.6))
    depth = float(p.get('depth', 2.2))
    gap = float(p.get('gap', 0.0))
    hy = depth / 2.0
    L = bays * bay + (bays - 1) * 0 + (bays) * 0.0

    f, ln, cal = [], [], []
    x_end = bays * bay
    f += extrude([(-0.1, -hy - 0.55), (x_end + 0.1, -hy - 0.55),
                  (x_end + 0.1, hy + 0.55), (-0.1, hy + 0.55)], 0.0, 0.45)
    zt = 0.45 + 2.45
    xs = [i * bay for i in range(bays + 1)]
    for x in xs:
        for y in (-hy, hy):
            f += column(x, y, 0.45, zt)
    for y in (-hy, hy):
        f += beam_ring([(x, y) for x in xs], zt, zt + 0.24, 0.10)
    for x in (xs[0], xs[-1]):
        f += beam_ring([(x, -hy), (x, hy)], zt, zt + 0.24, 0.10)
    for x in xs[1:-1]:
        f += _plank(x, 0, 0, 1, hy * 2, 0.10, zt, zt + 0.24)     # 横枋
    # 坐凳楣子 / 倒挂楣子
    for i in range(bays):
        x0, x1 = xs[i], xs[i + 1]
        for y in (-hy, hy):
            pf, pl = lattice_panel([(x0, y), (x1, y)], 0.88, 1.24, 0.30)
            f += pf
            ln += pl
            pf2, pl2 = lattice_panel([(x0, y), (x1, y)], zt - 0.52, zt - 0.06, 0.30)
            f += pf2
            ln += pl2
    cal.append({'at': (0, -hy, 1.06), 'label': '坐凳楣子'})
    cal.append({'at': (0, -hy, zt - 0.30), 'label': '倒挂楣子'})
    cal.append({'at': (bay * 0.5, hy, 1.4), 'label': '柱列'})
    rf, rl = roof_barrel(-0.55, x_end + 0.55, hy + 0.50, zt + 0.24, 0.72, seg=10)
    f += rf
    ln += rl
    cal.append({'at': (bay * 1.2, 0, zt + 0.24 + 0.72), 'label': '卷棚顶'})
    cal.append({'at': (0, 0, 0.30), 'label': '台基'})
    chain = [(x_end * 0.5, 0, zt + 0.98), (x_end * 0.5, 0, zt), (x_end * 0.5, 0, 0.45), (x_end * 0.5, 0, 0.0)]
    meta = {'span': x_end + 1.1, 'height': zt + 1.1}
    return {'faces': f, 'lines': ln, 'callouts': cal, 'chain': chain, 'chainAxis': (0.0, 0.0),
            'chainLabel': '逐间传递', 'meta': meta}


def extrude_y(pts_xz, y0, y1, kind='body'):
    out = [[(p[0], y1, p[1]) for p in pts_xz],
           [(p[0], y0, p[1]) for p in reversed(pts_xz)]]
    n = len(pts_xz)
    for i in range(n):
        a, b = pts_xz[i], pts_xz[(i + 1) % n]
        out.append([(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])])
    return [_F(tuple(q), kind) for q in out]


def arch_ring(cx, cz, R, t, a0, y0, y1, segs=18, alpha=74, kind='accent'):
    """券脸石环：按券石分块做成一个个四边形（PIL 填不了带洞的多边形，
    旧写法 `extrude_y(outer+reversed(inner))` 的端面会被填成实心圆盘，把券洞糊住）。"""
    _prev = _PART[0]; part('拱券')
    faces, lines = [], []
    ang = [-a0 + 2.0 * a0 * j / segs for j in range(segs + 1)]
    def P(a, r, y):
        return (cx + r * math.sin(a), y, cz + r * math.cos(a))
    for j in range(segs):
        a1, a2 = ang[j], ang[j + 1]
        for yy in (y0, y1):
            faces.append(_F((P(a1, R, yy), P(a2, R, yy), P(a2, R + t, yy), P(a1, R + t, yy)),
                            kind, alpha=alpha, edge=1.1, edge_color=ACCENT))
        faces.append(_F((P(a1, R + t, y0), P(a2, R + t, y0), P(a2, R + t, y1), P(a1, R + t, y1)),
                        kind, alpha=int(alpha * 0.7)))
        faces.append(_F((P(a1, R, y0), P(a2, R, y0), P(a2, R, y1), P(a1, R, y1)),
                        kind, alpha=int(alpha * 0.55)))
        for yy in (y0, y1):
            lines.append(((P(a1, R, yy), P(a1, R + t, yy)), ACCENT, 1.0, True))
    for yy in (y0, y1):
        for rr in (R, R + t):
            pts = [P(a, rr, yy) for a in ang]
            for j in range(len(pts) - 1):
                lines.append(((pts[j], pts[j + 1]), ACCENT, 1.5 if rr == R else 1.2, True))
    return faces, lines


def poly_ring(r, n=8, cx=0.0, cy=0.0, rot=math.pi / 8):
    return [(cx + r * math.cos(rot + 2 * math.pi * i / n),
             cy + r * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]


def roof_ring(outer, z_out, inner, z_in, kind='accent', alpha=34):
    """腰檐：外圈檐口 → 内圈（收进并抬高）的环状坡。"""
    _prev = _PART[0]; part('屋面')
    faces, lines = [], []
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        q = ((outer[i][0], outer[i][1], z_out), (outer[j][0], outer[j][1], z_out),
             (inner[j][0], inner[j][1], z_in), (inner[i][0], inner[i][1], z_in))
        ex_, ey_ = outer[j][0] - outer[i][0], outer[j][1] - outer[i][1]
        el_ = math.hypot(ex_, ey_) or 1.0
        faces.append(_F(q, kind, alpha=_ral(ey_ / el_, -ex_ / el_)))
        lines.append((((outer[i][0], outer[i][1], z_out), (outer[j][0], outer[j][1], z_out)),
                      ACCENT, 1.4, None))
        faces.append(_F(((outer[i][0], outer[i][1], z_out - 0.15),
                         (outer[j][0], outer[j][1], z_out - 0.15),
                         (outer[j][0], outer[j][1], z_out),
                         (outer[i][0], outer[i][1], z_out)), kind, alpha=52,
                        edge=0.6, edge_color=ACCENT_SOFT))
        lines.append((((outer[i][0], outer[i][1], z_out - 0.15),
                       (outer[j][0], outer[j][1], z_out - 0.15)), ACCENT, 1.3, None))

        # 瓦垄：沿檐口方向分条，从外檐口拉到内圈
        seg_len = math.hypot(outer[j][0] - outer[i][0], outer[j][1] - outer[i][1])
        nt = max(2, int(round(seg_len / 0.36)))
        for t in range(1, nt):
            u = t / nt
            p0 = (outer[i][0] + (outer[j][0] - outer[i][0]) * u,
                  outer[i][1] + (outer[j][1] - outer[i][1]) * u, z_out + 0.004)
            p1 = (inner[i][0] + (inner[j][0] - inner[i][0]) * u,
                  inner[i][1] + (inner[j][1] - inner[i][1]) * u, z_in + 0.004)
            lines.append(((p0, p1), ACCENT_MID, 0.6, None))
        # 板瓦横缝
        for fr in (0.62,):
            q0 = (outer[i][0] + (inner[i][0] - outer[i][0]) * fr,
                  outer[i][1] + (inner[i][1] - outer[i][1]) * fr, z_out + (z_in - z_out) * fr + 0.004)
            q1 = (outer[j][0] + (inner[j][0] - outer[j][0]) * fr,
                  outer[j][1] + (inner[j][1] - outer[j][1]) * fr, z_out + (z_in - z_out) * fr + 0.004)
            lines.append(((q0, q1), ACCENT_MID, 0.5, None))
    return faces, lines


# ------------------------------------------------------------------ 三、殿堂

def build_dian(p):
    style = p.get('style', 'xieshan')
    cb = str(p.get('components', {}).get('column_base', 'fupen'))
    bk = str(p.get('components', {}).get('bracket', 'jixin'))
    ro = str(p.get('components', {}).get('ridge_orn', 'chiwei'))
    sh = str(p.get('components', {}).get('column_shaft', 'round'))
    ab = str(p.get('components', {}).get('arch_beam', 'lan_e_pupai'))
    ss = str(p.get('components', {}).get('steps', 'chuídai'))
    win = str(p.get('components', {}).get('window', 'zhiling'))
    pb = str(p.get('components', {}).get('platform_base', 'plain'))
    rl = str(p.get('components', {}).get('railing', 'none'))
    bays = int(p.get('bays', 5))
    bay = float(p.get('bay', 3.6))
    dbays = int(p.get('depth_bays', 3))
    bayd = float(p.get('bayd', 3.1))
    br = bool(p.get('brackets', True))

    hw, hd = bays * bay / 2.0, dbays * bayd / 2.0
    xs = [-hw + 2 * hw * i / bays for i in range(bays + 1)]
    f, ln, cal = [], [], []
    ph = float(p.get('plat_h', 0.55))
    _po = float(p.get('plat_out', 1.55))
    if pb == 'xumizuo':
        b = ph / 5.0
        f += box(-(hw + _po), -(hd + _po), 0.0, hw + _po, hd + _po, b, 'mass')
        f += box(-(hw + _po) + 0.12, -(hd + _po) + 0.12, b, hw + _po - 0.12, hd + _po - 0.12, b * 2, 'mass')
        f += box(-(hw + _po) + 0.36, -(hd + _po) + 0.36, b * 2, hw + _po - 0.36, hd + _po - 0.36, b * 3, 'mass')
        f += box(-(hw + _po) + 0.12, -(hd + _po) + 0.12, b * 3, hw + _po - 0.12, hd + _po - 0.12, b * 4, 'mass')
        f += box(-(hw + _po), -(hd + _po), b * 4, hw + _po, hd + _po, ph, 'mass')
    else:
        f += platform(0, 0, hw + _po, hd + _po, ph, 5, step_style=ss)
    ln += brick_box_sides(-hw - _po, -hd - _po, hw + _po, hd + _po, 0.0, ph)
    # 前月台：殿身坐在一个更大的台面上，前面还留出一段平台，再落踏步
    # 台阶直接落在主台基上（南禅寺照片里就是一整片台面，没有第二级月台）
    cal.append({'at': (hw + 0.9, -1.0, ph * 0.6), 'label': '台基踏跺'})
    cal.append({'at': (xs[1], hd, ph + 0.14), 'label': '柱础（' + BASE_NAME.get(cb, '覆盆式') + '）', 'lead': True})

    colh = float(p.get('col_h', 4.10))
    zt = ph + colh
    xs = [-hw + 2 * hw * i / bays for i in range(bays + 1)]
    ring = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
    # 柱头枋/橑檐枋/牛脊枋：整幅图里通长画；抽取单件或大样时按"一朵"画（否则看不到端面）
    _bring = bool(p.get('_bracket_ring', True))
    # 侧脚（柱头内倾）与生起（角柱升高）
    _lean = float(p.get('cejiao', 0.0)) * colh
    _rise = float(p.get('shengqi', 0.0))

    def _lv(x, y):
        L = math.hypot(x, y) or 1.0
        return (-x / L * _lean, -y / L * _lean)

    def _rv(x, y):
        if _rise <= 0:
            return 0.0
        u = max(abs(x) / max(hw, 1e-6), abs(y) / max(hd, 1e-6))
        return _rise * (u ** 1.2)

    def _col(x, y, r=0.16):
        return column(x, y, ph, zt + _rv(x, y), r, base_type=cb, shaft=sh, lean=_lv(x, y))

    for x in xs:
        for y in (-hd, hd):
            f += _col(x, y)
    # 注：xs 已含 ±hw，角柱在上面那轮就画过了，不要再补一遍（否则角柱重复、柱数统计对不上）
    # 山面（短边）进深方向的中间柱：进深 n 架就有 n-1 根中柱
    for i in range(1, dbays):
        yy = -hd + 2.0 * hd * i / dbays
        f += _col(-hw, yy, 0.15)
        f += _col(hw, yy, 0.15)
    # 殿内柱子：默认不画（厅堂本可空通）；'jianzhu' = 减柱造，
    # 只留后槽两缝的四根金柱（三圣殿做法），其余内柱全撤
    _inner = str(p.get('inner_cols', 'none'))
    if _inner == 'jianzhu':
        _yj = hd * 0.50          # 进深第二缝：四椽栿端头正落在金柱上，减柱移柱才读得出来
        for xi in (xs[1], xs[-2]):
            for _sy in (-_yj, _yj):
                f += _col(xi, _sy, 0.17)
        cal.append({'at': (xs[1], _yj, ph + colh * 0.55), 'label': '金柱（减柱造，仅四根）'})
    _eh = float(p.get('efang_h', 0.32))
    f += efang_set(ring, zt, _eh, ab)
    wf, wl = wall_ring(ring, ph, zt, sill=0.52, step=0.30)
    f += wf
    ln += wl
    cal.append({'at': (0, hd, zt + 0.16), 'label': '额枋'})
    cal.append({'at': (-hw * 0.55, -hd, ph + 1.4),
                    'label': '墙体' + {'zhiling': '直棂窗', 'jian': '槛窗',
                                     'zhizhai': '支摘窗', 'lou': '漏窗'}.get(win, '槛窗')})

    # 当心间板门、两梢间直棂窗（正面 y=-hd 外贴一层）
    yf = hd + 0.03          # 相机在 (+x,+y) 侧，门要开在朝观察者的长边上
    ci = bays // 2
    dx0, dx1 = xs[ci] + 0.30, xs[ci + 1] - 0.30
    dz0, dz1 = ph + 0.10, zt - 0.45
    f.append(_F(((dx0, yf, dz0), (dx1, yf, dz0), (dx1, yf, dz1), (dx0, yf, dz1)),
                'mass', alpha=232, edge=1.2, edge_color=INK, fill=(126, 112, 104)))
    _dfw = 0.09
    for (ax0, az0, ax1, az1) in ((dx0 - _dfw, dz0, dx0, dz1), (dx1, dz0, dx1 + _dfw, dz1),
                                 (dx0 - _dfw, dz1, dx1 + _dfw, dz1 + _dfw)):
        f += box(ax0, yf - 0.05, az0, ax1, yf + 0.06, az1, 'body')
    if str((p.get('components') or {}).get('door', 'plain')) == 'studs':
        for i in range(5):
            for j in range(5):
                sx = dx0 + (dx1 - dx0) * (0.16 + 0.17 * i)
                sz = dz0 + (dz1 - dz0) * (0.60 + 0.09 * j)
                ln.append((((sx - 0.045, yf + 0.02, sz), (sx + 0.045, yf + 0.02, sz)), INK3, 1.5, None))
                ln.append((((sx, yf + 0.02, sz - 0.045), (sx, yf + 0.02, sz + 0.045)), INK3, 1.5, None))
        cxd = (dx0 + dx1) / 2.0
        for rr2 in (0.10, 0.16):
            for k in range(13):
                ang = 3.14159 * 2 * k / 12.0
                ax1 = cxd + rr2 * __import__('math').cos(ang)
                az1 = (dz0 + dz1) / 2.0 + rr2 * __import__('math').sin(ang)
                if k == 0:
                    px, pz = ax1, az1
                    continue
                ln.append((((px, yf + 0.03, pz), (ax1, yf + 0.03, az1)), ACCENT_SOFT, 1.2, None))
                px, pz = ax1, az1
    part('门窗')
    for bx in (ci - 1, ci + 1):
        if 0 <= bx < bays:
            wx0, wx1 = xs[bx] + 0.45, xs[bx + 1] - 0.45
            wz0, wz1 = ph + 1.20, zt - 0.70
            f.append(_F(((wx0, yf, wz0), (wx1, yf, wz0), (wx1, yf, wz1), (wx0, yf, wz1)),
                        'mass', alpha=200, edge=0.9, edge_color=INK3, fill=(214, 208, 196)))
            if win == 'jian':
                zz = wz0 + (wz1 - wz0) * 0.35
                ln.append((((wx0, yf, zz), (wx1, yf, zz)), INK3, 1.1, None))
                ln.append((((wx0, yf, zz + (wz1 - zz) * 0.5), (wx1, yf, zz + (wz1 - zz) * 0.5)), INK3, 0.8, None))
                for k in range(1, 5):
                    xx = wx0 + (wx1 - wx0) * k / 5.0
                    ln.append((((xx, yf, zz), (xx, yf, wz1)), INK3, 0.8, None))
                    ln.append((((xx, yf, wz0), (xx, yf, zz)), INK3, 0.6, None))
            elif win == 'lou':
                for i in range(4):
                    for j in range(5):
                        x0 = wx0 + (wx1 - wx0) * i / 4.0
                        x1 = wx0 + (wx1 - wx0) * (i + 1) / 4.0
                        z0 = wz0 + (wz1 - wz0) * j / 5.0
                        z1b = wz0 + (wz1 - wz0) * (j + 1) / 5.0
                        cx0, cz0 = (x0 + x1) / 2.0, (z0 + z1b) / 2.0
                        for pa, pb in (((x0, z0), (cx0, z1b)), ((cx0, z1b), (x1, z0)),
                                       ((x0, z1b), (cx0, z0)), ((cx0, z0), (x1, z1b))):
                            ln.append((((pa[0], yf, pa[1]), (pb[0], yf, pb[1])), INK3, 0.7, None))
            elif win == 'zhizhai':
                zz = wz0 + (wz1 - wz0) * 0.55
                ln.append((((wx0, yf, zz), (wx1, yf, zz)), INK3, 1.3, None))
                for k in range(1, 4):
                    xx = wx0 + (wx1 - wx0) * k / 4.0
                    ln.append((((xx, yf, zz), (xx, yf, wz1)), INK3, 0.9, None))
                    ln.append((((xx, yf, wz0), (xx, yf, zz)), INK3, 0.6, None))
            else:
                # 直棂窗：棂条要做成细方料（实几何），只画线在立面上几乎看不见
                _bw = 0.062
                for k in range(1, 9):
                    xx = wx0 + (wx1 - wx0) * k / 9.0
                    f += box(xx - _bw / 2, yf - 0.035, wz0 + 0.03,
                             xx + _bw / 2, yf + 0.045, wz1 - 0.03, 'body')
                # 窗框：上下左右四根
                _fw = 0.075
                for (ax0, az0, ax1, az1) in (
                        (wx0, wz0, wx1, wz0 + _fw), (wx0, wz1 - _fw, wx1, wz1),
                        (wx0, wz0, wx0 + _fw, wz1), (wx1 - _fw, wz0, wx1, wz1)):
                    f += box(ax0, yf - 0.045, az0, ax1, yf + 0.05, az1, 'body')

    if rl != 'none':
        f += railing([(-hw - _po + 0.18, -hd - _po + 0.18), (hw + _po - 0.18, -hd - _po + 0.18),
                      (hw + _po - 0.18, hd + _po - 0.18), (-hw - _po + 0.18, hd + _po - 0.18)],
                     ph, 0.78)
    z1 = zt + _eh
    ceil = str((p.get('components') or {}).get('ceiling', 'none'))
    if ceil != 'none':
        cz = zt - 0.28
        if ceil == 'jingkou':
            for i in range(bays + 1):
                xx = xs[0] + (xs[-1] - xs[0]) * i / float(bays)
                ln.append((((xx, -hd + 0.10, cz), (xx, hd - 0.10, cz)), INK3, 0.7, None))
            for j in range(4):
                yy = -hd + 0.10 + (2 * hd - 0.20) * (j + 0.5) / 4.0
                ln.append((((-hw + 0.10, yy, cz), (hw - 0.10, yy, cz)), INK3, 0.7, None))
            cal.append({'at': (0, -hd * 0.4, cz), 'label': '井口天花'})
        else:
            for k in range(4):
                rr3 = min(hw, hd) * (0.62 - 0.14 * k)
                pts = _square(0, 0, rr3)
                pts.append(pts[0])
                ln.append(([(x, y, cz + 0.06 * k) for x, y in pts], INK3, 0.7, None))
            cal.append({'at': (0, 0, cz + 0.30), 'label': '藻井'})
    if br:
        bh = float(p.get('bracket_h', 0.42)) * colh      # 唐式斗拱：柱高的 3-4 成
        _proj = float(p.get('bracket_proj', 0.42))
        # 柱头铺作：长边每根檐柱一朵 + 山面每根柱一朵（含刚补的中柱）
        bpts = [(x, -hd) for x in xs] + [(x, hd) for x in xs]
        bpts += [(hw, -hd + 2.0 * hd * i / dbays) for i in range(1, dbays)]
        bpts += [(-hw, -hd + 2.0 * hd * i / dbays) for i in range(1, dbays)]
        _xj_bays = p.get('xiegong_bays') or []
        _mid_all = [(xs[i] + xs[i + 1]) / 2.0 for i in range(bays)]
        if bool(p.get('bujian', False)):
            bpts += [(x, -hd) for x in _mid_all] + [(x, hd) for x in _mid_all]
            # 山面补间：进深每间一朵（前后檐与山面都要有，否则侧立面只剩柱头铺作）
            _mid_y = [-hd + 2.0 * hd * (i + 0.5) / dbays for i in range(dbays)]
            bpts += [(hw, y) for y in _mid_y] + [(-hw, y) for y in _mid_y]
        _bd = str(p.get('bracket_draw', 'block'))
        if _bd == 'line':
            # 方案 A：线描斗栱带
            ln += bracket_lines(bpts, z1, z1 + bh, proj=_proj, mode='zt')
            for (cx0, cy0) in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)):
                ln += bracket_lines([(cx0, cy0)], z1, z1 + bh * 1.05, proj=_proj * 1.05, mode='zj')
        else:
            _chong = bool(p.get('chong_gong', True))
            if bk in ('caifen', 'qipuzuo'):
                # 材分°制：尺寸全部由铺作总高按分° 推出
                if bk == 'qipuzuo':
                    f += bracket_qipuzuo(bpts, z1, z1 + bh, mode='zt')
                else:
                    # 斜拱次间：这些补间铺作用 45° 斜出的臂（形如花朵），其余仍按材分°画
                    _xj_bays = p.get('xiegong_bays') or []
                    _xj = set()
                    for _bi in _xj_bays:
                        if 0 <= int(_bi) < len(_mid_all):
                            _xj.add(round(_mid_all[int(_bi)], 3))
                    _b1 = [q for q in bpts if round(q[0], 3) in _xj and abs(abs(q[1]) - hd) < 1e-6]
                    _b2 = [q for q in bpts if not (round(q[0], 3) in _xj and abs(abs(q[1]) - hd) < 1e-6)]
                    if _b1:
                        f += bracket_set(_b1, z1, z1 + bh, proj=_proj * 1.10,
                                         mode='zt', style='xiegong', chong=True)
                    if _b2:
                        f += bracket_caifen(_b2, z1, z1 + bh, mode='zt', ring=_bring,
                                        fur_in=max(0.0, hd - max(0.0, hd - bayd * 0.5)))
                _fj = bracket_qipuzuo if bk == 'qipuzuo' else bracket_caifen
                for (cx0, cy0) in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)):
                    if bk == 'qipuzuo':
                        f += _fj([(cx0, cy0)], z1, z1 + bh * 1.02, mode='zj', ring=_bring)
                    else:
                        f += _fj([(cx0, cy0)], z1, z1 + bh * 1.02, mode='zj',
                                 fur_in=max(0.0, hd - max(0.0, hd - bayd * 0.5)))
            else:
                if bk == 'xiegong' and _xj_bays:
                    _xj = set()
                    for _bi in _xj_bays:
                        if 0 <= int(_bi) < len(_mid_all):
                            _xj.add(round(_mid_all[int(_bi)], 3))
                    _b1 = [q for q in bpts if round(q[0], 3) in _xj and abs(abs(q[1]) - hd) < 1e-6]
                    _b2 = [q for q in bpts if not (round(q[0], 3) in _xj and abs(abs(q[1]) - hd) < 1e-6)]
                    if _b1:
                        f += bracket_set(_b1, z1, z1 + bh, proj=_proj * 1.08,
                                         mode='zt', style='xiegong', chong=_chong)
                    if _b2:
                        f += bracket_set(_b2, z1, z1 + bh, proj=_proj,
                                         mode='zt', style='jixin', chong=_chong)
                else:
                    f += bracket_set(bpts, z1, z1 + bh, proj=_proj, mode='zt', style=bk, chong=_chong)
                for (cx0, cy0) in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)):
                    f += bracket_set([(cx0, cy0)], z1, z1 + bh * 1.05, proj=_proj * 1.05,
                                     mode='zj', style=bk, chong=_chong)
            # 撩檐枋：斗栱跳头之上的通长圆木，把整排串起来、也托住檐口
            _pr = _proj * 0.95
            f += beam_ring([(-hw - _pr, -hd - _pr), (hw + _pr, -hd - _pr),
                            (hw + _pr, hd + _pr), (-hw - _pr, hd + _pr)],
                           z1 + bh, z1 + bh + 0.20, 0.13)
        # 柱头枋、橑檐枋、牛脊枋：沿整栋檐圈通长（不是每朵一截 96 分°）
        if bk in ('caifen', 'qipuzuo') and bh > 1e-6 and _bring:
            _F4 = bh / (95.0 if bk == 'caifen' else 116.0)
            _prev4 = _PART[0]; part('斗拱')
            MEMBER[0] = '柱头枋'
            f += beam_ring(ring, z1 + 35 * _F4, z1 + 50 * _F4, 10 * _F4)
            f += beam_ring(ring, z1 + 50 * _F4, z1 + 65 * _F4, 10 * _F4)
            MEMBER[0] = '牛脊枋'
            f += beam_ring([(x, -hd) for x in xs], z1 + 73 * _F4, z1 + 88 * _F4, 10 * _F4)
            f += beam_ring([(x, hd) for x in xs], z1 + 73 * _F4, z1 + 88 * _F4, 10 * _F4)
            MEMBER[0] = None
            part(_prev4)
        _bk_lab = BRACKET_NAME.get(bk, '计心造')
        if bk == 'xiegong':
            _bk_lab = '六铺作单抄双下昂'
            if (p.get('xiegong_bays') or []):
                _bk_lab += ' · 次间斜拱'
        elif bk == 'caifen' and (p.get('xiegong_bays') or []):
            _bk_lab = '五铺作双抄 · 次间斜拱'
        cal.append({'at': (bay * 0.5, -hd, z1 + bh * 0.5), 'label': '斗拱（' + _bk_lab + '）'})
        z1 += bh

    # 金柱与梁架
    ihw, ihd = hw - bay, hd - bayd * 0.5
    ip = [(-ihw, -ihd), (ihw, -ihd), (ihw, ihd), (-ihw, ihd)]
    # 厅堂做法的金柱要顶到「四椽栿底皮」——栿在斗栱 51 分° 处，柱头也升到那里
    _zcol_top = z1
    if bk in ('caifen', 'qipuzuo') and bh > 1e-6:
        _zcol_top = z1 + 51 * (bh / (95.0 if bk == 'caifen' else 116.0))
    if str(p.get('inner_cols', 'none')) != 'jianzhu':
        for (x, y) in ip:
            f += column(x, y, ph, _zcol_top, 0.17, base_type=cb, shaft=sh)
        cal.append({'at': (xs[1], hd, ph + colh * 0.55), 'label': '金柱'})

    # 乳栿 / 四椽栿：栿头就是「第二跳华栱」的里端（南禅寺：四椽栿尾伸出檐外砍成华栱）。
    # 栿顶与华栱二同高（51–72 分°），所以图上栿与华栱二自然咬在一起，不再各画各的。
    if bk in ('caifen', 'qipuzuo') and bh > 1e-6:
        _F2 = bh / (95.0 if bk == 'caifen' else 116.0)
        _fz0, _fz1 = z1 + 51 * _F2, z1 + 72 * _F2
        _prev = _PART[0]; part('梁架')
        _fw = 11 * _F2                                  # 栿厚 = 材厚 11 分°
        for x in xs:
            for _sg in (-1, 1):
                _yc = _sg * (hd + ihd) * 0.5
                f += _bar(x, _yc, 0.0, float(_sg), abs(hd - ihd), _fw, _fz0, _fz1)
            if ihd > 0.05:
                f += _bar(x, 0.0, 0.0, 1.0, 2.0 * ihd, _fw, _fz0, _fz1)
        # 抹角栿：转角处把两根相邻的檐柱头斜着连起来（斜栿，45° 方向）
        for _sx in (-1, 1):
            for _sy in (-1, 1):
                _ax_, _ay_ = _sx * (hw - bay * 0.5), _sy * hd
                _bx_, _by_ = _sx * hw, _sy * (hd - bayd * 0.5)
                _dx, _dy = _bx_ - _ax_, _by_ - _ay_
                _L = ( _dx ** 2 + _dy ** 2) ** 0.5
                if _L < 0.05:
                    continue
                f += _bar((_ax_ + _bx_) * 0.5, (_ay_ + _by_) * 0.5,
                          _dx / _L, _dy / _L, _L, _fw, _fz0, _fz1)
        part(_prev)

    # 大角梁：从角柱头（转角铺作处）斜出到檐角，是歇山转角唯一承托翼角的构件。
    # 简化：单根直梁，未画子角梁/续角梁与生头木。
    if bk in ('caifen', 'qipuzuo') and bh > 1e-6:
        _F3 = bh / (95.0 if bk == 'caifen' else 116.0)
        _pr3 = float(p.get('eave_out', 0.19)) * bays * bay
        # 檐角平面位置：必须与屋面同用 eave_out（eave_out_x 是竖向尺寸参数，
        # 用到这里会让角梁外端跑到 ±12 m，屋面只有 ±8 m —— 两立面里那根斜木探出屋面就是这个
        _ex3 = float(p.get('eave_out', 0.19)) * bays * bay
        _prev = _PART[0]; part('梁架')
        for _sx in (-1, 1):
            for _sy in (-1, 1):
                # 角梁要沿屋面的戗脊（hip）走：外端落在檐角（与屋面同高 z1），
                # 内端顺坡升到山花底。原来写成「角柱 72 分° → 檐角 6 分°」，
                # 两端都浮在屋面上方 0.1~1.2 m，看着就是一根悬空的斜木。
                _ss = float(p.get('shoushan', 2.8))
                _P_ = float(p.get('juzhe', 1.0))
                _sh_ = 0.55
                _t1_ = _sh_ ** (1.0 / _P_) if _P_ > 0 else _sh_
                _ey_ = hd + _pr3
                _BG_ = _ey_ * (1.0 - _t1_)
                _xg_ = max(0.4, hw - _ss)
                _ridge_ = z1 + (hd + _pr3) * float(p.get('pitch', 0.56))
                _zzb = z1 + (_ridge_ - z1) * _sh_
                _lift3 = float(p.get('eave_lift', 0.55)) * ph   # 檐角起翘的高度
                _p0 = (_sx * (hw + _ex3), _sy * _ey_, z1 + _lift3 + 0.02)
                _p1 = (_sx * _xg_, _sy * _BG_, _zzb)
                # 用直方梁画（_beam3 已被栿/枋验证过）；先前用 _slab 手搭剖面，
                # 剖面法向与拉伸方向一错，梁体就会翻到屋面之外成为一根"悬空斜木"
                f += _beam3(_p0, _p1, 15 * _F3, 'body')
        # 角替：转角处填在「角梁 ↔ 递角栿」夹缝里的三角垫木（唐构转角常见做法）
        # 剖面是直角三角形：长边贴着递角栿顶，短边贴着角梁底
        for _sx in (-1, 1):
            for _sy in (-1, 1):
                _ux, _uy = -_sx * 0.7071, -_sy * 0.7071
                _Lk = min(abs(ihw), abs(ihd))
                if _Lk < 0.3:
                    _Lk = min(hw, hd) * 0.45
                _Lk = min(_Lk * 0.34, 0.55)
                _px, _py = _sx * hw + _ux * _Lk * 0.5, _sy * hd + _uy * _Lk * 0.5
                _zk0 = z1 + 51 * _F3
                _zk1 = z1 + 72 * _F3
                _prof = [(0.0, _zk0), (_Lk, _zk0), (0.0, _zk1)]
                f += _slab((_px - _ux * _Lk * 0.5, _py - _uy * _Lk * 0.5), (_ux, _uy),
                           (-_uy, _ux), _prof, 13 * _F3)

        # 递角栿：从角柱头沿 45° 斜向屋内，托住大角梁的后尾（否则角梁内端无支承）
        for _sx in (-1, 1):
            for _sy in (-1, 1):
                _ux, _uy = -_sx * 0.7071, -_sy * 0.7071
                _L = min(abs(ihw), abs(ihd)) if min(abs(ihw), abs(ihd)) > 0.3 else min(hw, hd) * 0.45
                _cx2 = _sx * hw + _ux * _L * 0.5
                _cy2 = _sy * hd + _uy * _L * 0.5
                f += _bar(_cx2, _cy2, _ux, _uy, _L, 15 * _F3, z1 + 51 * _F3, z1 + 72 * _F3)
        part(_prev)

    # 檐椽：透明屋面下无法用「画在屋面上」的方式表达（会成条纹），暂缺，见 CHANGELOG
    # 檐椽：3/4 轴测 + 半透明屋面这个组合下画不准（试过线/直板/随坡板三版），
    # 一律变成"屋面上一道道条纹"。留给剖面图或檐口大样，不在本图出现。
    ey = hd + float(p.get('eave_out', 0.18)) * bays * bay
    _ex_roof = float(p.get('eave_out', 0.18)) * bays * bay   # 屋面沿 x 的同量出檐
    if style == 'barrel':                       # 卷棚：无正脊的圆脊
        ridge = z1 + hd * float(p.get('pitch', 0.52))
        rf, rl = roof_barrel(-hw - 0.55, hw + 0.55, ey, z1, ridge - z1, seg=10)
        f += rf
        ln += rl
        cal.append({'at': (hw * 0.3, -ey * 0.5, z1 + 0.45), 'label': '卷棚屋面'})
        rr = ridge
    elif style == 'luding':                     # 盝顶：四坡收到一圈，顶上平
        ridge = z1 + ey * float(p.get('pitch', 0.40))
        _rr = float(p.get('ridge_ratio', 0.30))
        rf, rl = roof_hip(-hw - _ex_roof, hw + _ex_roof, ey, z1, -hw * _rr, hw * _rr, 0.0, ridge, bands=3)
        f += rf
        ln += rl
        f += box(-hw * _rr, -hw * _rr * 0.42, ridge, hw * _rr, hw * _rr * 0.42, ridge + 0.10, 'accent')
        cal.append({'at': (hw * 0.3, -ey * 0.55, z1 + 0.5), 'label': '盝顶屋面'})
        cal.append({'at': (0, 0, ridge + 0.30), 'label': '平顶'})
        rr = ridge + 0.10
    elif style == 'yingshan':
        ridge = z1 + hd * float(p.get('pitch', 0.62))
        rf, rl = roof_gable(-hw, hw, ey, z1, ridge, bands=4)
        f += rf
        ln += rl
        f += ridge_box(-hw, hw, ridge, 0.26, orn=ro if p.get('chiwen', True) else 'none')
        cal.append({'at': (hw * 0.35, -ey * 0.5, z1 + 0.5), 'label': '两坡屋面'})
        cal.append({'at': (-hw, 0, ridge + 0.8), 'label': '正脊' + RIDGE_NAME.get(ro, '鸱尾')})
        # 博风板（沿山面两坡的斜边）+ 悬鱼（脊端小三角），悬山最典型的收头
        for sgn in (-1.0, 1.0):
            gx = sgn * hw
            for sgn2 in (-1.0, 1.0):
                ln.append((((gx, sgn2 * ey, z1), (gx, 0.0, ridge)), ACCENT, 2.0, True))
            tri = ((gx, -0.55, ridge - 0.55), (gx, 0.55, ridge - 0.55), (gx, 0.0, ridge - 0.12))
            f.append(_F(tri, 'accent', alpha=150))
        cal.append({'at': (hw, 0, ridge - 0.5), 'label': '博风板 · 悬鱼'})
        rr = ridge
    elif style == 'wudian':
        ridge = z1 + ey * float(p.get('pitch', 0.34))
        _rr = float(p.get('ridge_ratio', 0.55))
        # 推山：正脊向两山推出，山面坡随之变陡（宋《营造法式》庑殿推山做法）
        _tui = float(p.get('tuishan', 0.0))
        _tx = hw * _rr + _tui
        rf, rl = roof_hip(-hw - _ex_roof, hw + _ex_roof, ey, z1, -_tx, _tx, 0.0, ridge,
                          bands=4, curve=float(p.get('juzhe', 1.65)))
        f += rf
        ln += rl
        f += ridge_box(-_tx, _tx, ridge, float(p.get('ridge_h', 0.26)), orn=ro if p.get('chiwen', True) else 'none')
        cal.append({'at': (hw * 0.3, -ey * 0.55, z1 + 0.6), 'label': '四坡屋面'})
        cal.append({'at': (-hw, -ey, z1), 'label': '翼角'})
        cal.append({'at': (-hw * 0.92, 0, ridge + 0.42), 'label': '正脊' + RIDGE_NAME.get(ro, '鸱尾')})
        rr = ridge
    else:
        ridge = z1 + ey * float(p.get('pitch', 0.56))
        _ss = float(p.get('shoushan', 1.75))
        _ex = float(p.get('eave_out_x', 0.55)) * bays * bay
        rf, rl = roof_xieshan(-hw - _ex, hw + _ex, ey, z1, -hw + _ss, hw - _ss, ridge,
                              bands=int(p.get('roof_bands', 4)),
                              lift=float(p.get('eave_lift', 0.55)) * ph,
                              curve=float(p.get('juzhe', 1.0)))
        f += rf
        ln += rl
        f += ridge_box(-hw + _ss, hw - _ss, ridge, float(p.get('ridge_h', 0.26)), orn=ro if p.get('chiwen', True) else 'none',
                       orn_scale=float(p.get('orn_scale', 0.82)))
        cal.append({'at': (hw * 0.32, -ey * 0.5, z1 + 0.55), 'label': '歇山屋面'})
        cal.append({'at': (hw - 1.75, 0, z1 + 1.4), 'label': '山花'})
        cal.append({'at': (-hw * 0.72, 0, ridge + 0.42), 'label': '正脊' + RIDGE_NAME.get(ro, '鸱尾')})
        rr = ridge

    if int(p.get('eaves', 1)) >= 2:             # 重檐：檐下再挑一圈腰檐
        zw = ph + (zt - ph) * 0.62
        rf2, rl2 = roof_ring(_square(0, 0, hw + _po + 0.55), zw,
                             _square(0, 0, hw + _po - 0.10), zw + 0.55, alpha=40)
        f += rf2
        ln += rl2
        cal.append({'at': (hw + _po + 0.30, -hd * 0.5, zw), 'label': '腰檐'})

    # 屋架
    _tx = hw * 0.55
    _ey = ey

    def _apex(x):
        u = min(1.0, abs(x) / max(_tx, 1e-6))          # 0 在脊、1 在檐
        return rr - (rr - (z1 + _ey * 0.0)) * (u ** 1.65) * 0.0 - (rr - z1) * (u ** 1.65)
    if str(p.get('truss', 'tailiang')) == 'chuandou':
        for x in xs:
            f += column(x, 0.0, ph, rr - 0.15, 0.13, base_type='plain', shaft='round')
        for zz in (z1 + 0.35, rr - 0.55):
            f += beam_ring([(xs[0], -hd * 0.55), (xs[-1], -hd * 0.55)], zz, zz + 0.13, 0.10)
            f += beam_ring([(xs[0], hd * 0.55), (xs[-1], hd * 0.55)], zz, zz + 0.13, 0.10)
    else:
        _ztop_beam = None
        if bk in ('caifen', 'qipuzuo') and bh > 1e-6:
            _ztop_beam = z1 - bh + 72 * (bh / (95.0 if bk == 'caifen' else 116.0))
        if str(p.get('truss')) == 'layered':
            _rf = (-hw - _ex_roof, hw + _ex_roof, ey, -_tx, _tx, rr, z1,
                   float(p.get('juzhe', 1.65)))
            f += beam_frame_layered(xs, hd, z1 - bh + 72 * (bh / 95.0) if bh > 1e-6 else z1, rr,
                                    roof=_rf)
        else:
            f += truss_frame(xs, hd + 0.16, z1, rr, bw=0.15, apex_of=_apex, z_base=_ztop_beam,
                             y_posts=(hd, 0.0, -hd))
    cal.append({'at': (xs[1] + (xs[2]-xs[1])*0.5, -hd * 0.42, z1 - 1.35), 'label': '梁架'})

    # 传力链：从构件拓扑自动推（不再手写坐标）；推不出来再退回固定链
    graph = graph_from_faces(f)
    chain, _ax, _lb = auto_chain({'graph': graph})
    if not chain:
        chain = [(0, 0, rr + 0.38), (0, 0, z1), (0, 0, zt + 0.16), (0, 0, 2.2),
                 (0, 0, 0.55), (0, 0, 0.0)]
        _lb = '屋架→斗拱→额枋→柱'
    meta = {'span': hw * 2 + 1.1, 'height': rr + 0.5}
    return {'faces': f, 'lines': ln, 'callouts': cal, 'chain': chain,
            'chainAxis': _ax or (0.0, 0.0), 'chainLabel': _lb or '传力', 'meta': meta,
            'graph': graph}


# ------------------------------------------------------------------ 四、楼阁

def build_lou(p):
    side = float(p.get('side', 7.0))
    floors = int(p.get('floors', 2))
    br = bool(p.get('brackets', True))
    half = side / 2.0

    f, ln, cal = [], [], []
    f += platform(0, 0, half + 0.85, half + 0.85, 0.55, 3)
    ln += brick_box_sides(-half - 0.85, -half - 0.85, half + 0.85, half + 0.85, 0.0, 0.55)
    cal.append({'at': (half + 1.0, -1.2, 0.35), 'label': '台基踏跺'})

    z = 0.55
    r = half
    for i in range(floors):
        zt = z + 2.55
        pts = _perimeter(r, max(2, int(p.get('col_per_side', 3))))
        for (x, y) in pts:
            f += column(x, y, z, zt, 0.15)
        f += beam_ring(pts, zt, zt + 0.28, 0.11)
        pf, pl = lattice_panel(pts, z + 0.55, zt - 0.10, 0.26)
        f += pf
        ln += pl
        if i == 0:
            cal.append({'at': (r, -r * 0.5, z + 1.5), 'label': '首层柱窗'})
        z1 = zt + 0.28
        if br:
            f += bracket_set(_perimeter(r + 0.26, max(2, int(p.get('col_per_side', 3)))),
                             z1, z1 + 0.44, proj=0.34)
            z1 += 0.44
        if i < floors - 1:
            # 腰檐 + 平坐
            out = _perimeter(r + 0.72, max(2, int(p.get('col_per_side', 3))))
            inn = _perimeter(r * 0.86, max(2, int(p.get('col_per_side', 3))))
            rf, rl = roof_ring(out, z1, inn, z1 + 0.62)
            f += rf
            ln += rl
            zp = z1 + 0.62
            f += box(-r * 0.86, -r * 0.86, zp - 0.20, r * 0.86, r * 0.86, zp)
            f += beam_ring(inn, zp, zp + 0.16, 0.10)
            if i == 0:
                cal.append({'at': (r + 0.5, -r * 0.4, z1 + 0.3), 'label': '腰檐'})
                cal.append({'at': (r * 0.9, r * 0.9, zp - 0.10), 'label': '平坐'})
            z = zp + 0.16
            r *= 0.82
        else:
            apex = z1 + 2.10
            rf, rl = roof_pyramid(_square(0, 0, r + 0.60), z1, apex, lift=0.30, chu=0.20)
            f += rf
            ln += rl
            f += finial(0, 0, apex - 0.05, 0.95)
            cal.append({'at': (r + 0.55, 0, z1 + 0.12), 'label': '顶檐屋面'})
            cal.append({'at': (0, 0, apex + 0.28), 'label': '宝顶'})
            top = apex
    chain = [(0, 0, top + 0.5), (0, 0, z1), (0, 0, z1 - 0.9), (0, 0, 0.55), (0, 0, 0.0)]
    meta = {'span': half * 2 + 1.9, 'height': top + 0.6}
    return {'faces': f, 'lines': ln, 'callouts': cal, 'chain': chain, 'chainAxis': (0.0, 0.0),
            'chainLabel': '层层上传', 'meta': meta}


# ------------------------------------------------------------------ 五、塔

def build_ta(p):
    style = p.get('style', 'louge')
    n = 8
    storeys = int(p.get('storeys', 5))
    r0 = float(p.get('radius', 4.2))

    f, ln, cal = [], [], []
    f += prism(0, 0, r0 * 1.22, 0.0, 0.85, n=n, kind='body')
    cal.append({'at': (r0 * 1.2, -r0 * 0.5, 0.4), 'label': '台基'})

    z = 0.85
    r = r0
    hstep = 2.35 if style == 'louge' else 1.30
    for i in range(storeys):
        zt = z + hstep
        body = prism(0, 0, r * 0.80, z, zt, n=n, kind='body')
        f += body
        pts = poly_ring(r * 0.80, n)
        part('门窗')
    # 门窗：每面一个内凹的板（门在下层、窗在上层），塔身才不是光筒
        rr = r * 0.80
        for j in range(n):
            a1 = math.pi / 8 + 2 * math.pi * j / n
            a2 = a1 + 2 * math.pi / n
            m1 = a1 + (a2 - a1) * 0.30
            m2 = a1 + (a2 - a1) * 0.70
            hz0, hz1 = z + hstep * 0.12, z + hstep * 0.78
            q = ((rr * math.cos(m1), rr * math.sin(m1), hz0),
                 (rr * math.cos(m2), rr * math.sin(m2), hz0),
                 (rr * math.cos(m2), rr * math.sin(m2), hz1),
                 (rr * math.cos(m1), rr * math.sin(m1), hz1))
            f.append(_F(q, 'screen', alpha=168))
            ln.append((((rr * math.cos(m1), rr * math.sin(m1), hz0),
                        (rr * math.cos(m2), rr * math.sin(m2), hz0)), INK3, 0.9, None))
            ln.append((((rr * math.cos(m1), rr * math.sin(m1), hz1),
                        (rr * math.cos(m2), rr * math.sin(m2), hz1)), INK3, 0.9, None))
            ln.append((((rr * math.cos(m1), rr * math.sin(m1), hz0),
                        (rr * math.cos(m1), rr * math.sin(m1), hz1)), INK3, 0.9, None))
            ln.append((((rr * math.cos(m2), rr * math.sin(m2), hz0),
                        (rr * math.cos(m2), rr * math.sin(m2), hz1)), INK3, 0.9, None))
        if style == 'louge':
            f += bracket_set(poly_ring(r * 0.80 + 0.02, n), zt - 0.02, zt + 0.20, proj=0.17)
            cal0 = zt + 0.30
        else:
            cal0 = zt
        # 腰檐：内圈贴塔身顶，外圈向外、向下垂 —— 檐是「挂」在塔身上的
        out = poly_ring(r * 0.80 + 0.66, n)
        inn = poly_ring(r * 0.80 + 0.02, n)
        drop = 0.78 if style == 'louge' else 0.50
        rf, rl = roof_ring(out, cal0 - drop, inn, cal0, alpha=40)
        f += rf
        ln += rl
        # 檐口封边
        zf = cal0 - drop
        for (x, y) in out:
            pass
        for i2 in range(n):
            a2, b2 = out[i2], out[(i2 + 1) % n]
            f.append(_F(((a2[0], a2[1], zf - 0.14), (b2[0], b2[1], zf - 0.14),
                         (b2[0], b2[1], zf), (a2[0], a2[1], zf)), 'accent', alpha=52,
                        edge=0.6, edge_color=ACCENT_SOFT))
        if i == 0:
            cal.append({'at': (r * 0.8, -r * 0.8, z + 1.2), 'label': '塔身'})
            cal.append({'at': (r * 0.8 + 0.55, -r * 0.30, zf + 0.20),
                        'label': '斗拱挑檐' if style == 'louge' else '密檐叠出'})
        z = cal0
        r *= 0.90 if style == 'louge' else 0.955

    # 塔刹
    f += prism(0, 0, r * 0.62, z, z + 0.28, n=n, kind='body')
    f += finial(0, 0, z + 0.24, 1.5)
    cal.append({'at': (0, 0, z + 1.1), 'label': '塔刹'})
    for (x, y) in poly_ring(r + 0.6, n):
        ln.append((((x, y, z), (0, 0, z + 1.0)), ACCENT_MID, 0.8, None))

    chain = [(0, 0, z + 1.4), (0, 0, z), (0, 0, z * 0.55), (0, 0, 0.85), (0, 0, 0.0)]
    meta = {'span': (r0 + 1.2) * 2, 'height': z + 1.6}
    return {'faces': f, 'lines': ln, 'callouts': cal, 'chain': chain, 'chainAxis': (0.0, 0.0),
            'chainLabel': '塔刹→塔身→台基', 'meta': meta}


# ------------------------------------------------------------------ 六、门

def build_men(p):
    style = p.get('style', 'chenglou')
    f, ln, cal = [], [], []

    if style == 'pailou':
        bays = int(p.get('bays', 3))
        bay = float(p.get('bay', 3.0))
        h = float(p.get('height', 6.2))
        xs = [(-bays / 2.0 + i) * bay for i in range(bays + 1)]
        f += extrude([(xs[0] - 0.7, -0.9), (xs[-1] + 0.7, -0.9),
                      (xs[-1] + 0.7, 0.9), (xs[0] - 0.7, 0.9)], 0.0, 0.40)
        for x in xs:
            f += column(x, 0, 0.40, h, 0.19, base=False)
            f += box(x - 0.32, -0.5, 0.40, x + 0.32, 0.5, 0.95)
            for y in (-0.34, 0.34):
                f += column(x, y, 2.9, 3.5, 0.09, base=False)
        for i in range(bays):
            x0, x1 = xs[i], xs[i + 1]
            f += _plank((x0 + x1) / 2, 0, 1, 0, abs(x1 - x0), 0.16, 3.55, 3.85)
            f += _plank((x0 + x1) / 2, 0, 1, 0, abs(x1 - x0), 0.14, 4.55, 4.80)
            rf, rl = roof_gable(x0 - 0.18, x1 + 0.18, 1.15, 4.95, 5.55, bands=2)
            f += rf
            ln += rl
        mid = (xs[bays // 2] + xs[bays // 2 + 1]) / 2
        rf, rl = roof_gable(xs[bays // 2] - 0.22, xs[bays // 2 + 1] + 0.22, 1.3, 5.62, 6.55, bands=2)
        f += rf
        ln += rl
        cal.append({'at': (xs[-1], 0, h - 0.4), 'label': '柱头'})
        cal.append({'at': (mid, 0.6, 3.7), 'label': '额枋'})
        cal.append({'at': (mid, 0.8, 6.1), 'label': '主楼屋帽'})
        cal.append({'at': (0, 0, 0.2), 'label': '夹杆石台基'})
        chain = [(mid, 0, 6.6), (mid, 0, 3.7), (mid, 0, 0.4), (mid, 0, 0.0)]
        meta = {'span': abs(xs[-1] - xs[0]) + 2.0, 'height': 7.0}
        return {'faces': f, 'lines': ln, 'callouts': cal, 'chain': chain, 'chainAxis': (0.0, 0.0),
                'chainLabel': '额枋→夹杆石', 'meta': meta}

    # 城门楼：城台 + 拱门 + 城楼
    HW, HD, H = 16.0, 7.0, 8.2
    ow = 3.0
    f += box(-HW, -HD, 0.0, -ow, HD, H, 'mass')
    f += box(ow, -HD, 0.0, HW, HD, H, 'mass')
    f += box(-ow, -HD, 6.0, ow, HD, H, 'mass')
    # 城台贴青灰砖缝：券门两侧各一整片，端头两面，门券以上一条
    wL = HW - ow
    nvT = int(round(H / 0.20))
    for yy in (-HD, HD):
        ln += brick_quad((-HW, yy, 0.0), (wL, 0.0, 0.0), (0.0, 0.0, H), wL, H)
        ln += brick_quad((ow, yy, 0.0), (wL, 0.0, 0.0), (0.0, 0.0, H), wL, H)
        ln += brick_quad((-ow, yy, 6.0), (2 * ow, 0.0, 0.0), (0.0, 0.0, H - 6.0),
                         2 * ow, H - 6.0)
    for xx in (-HW, HW):
        ln += brick_quad((xx, -HD, 0.0), (0.0, 2 * HD, 0.0), (0.0, 0.0, H), 2 * HD, H)
    for yy in (-HD, HD):
        R, t = ow, 0.55
        arc = []
        for k in range(19):
            a = math.pi * k / 18
            arc.append((R * math.cos(a), 5.35 + R * math.sin(a)))
        outer = [((R + t) * math.cos(math.pi * k / 18), 5.35 + (R + t) * math.sin(math.pi * k / 18))
                 for k in range(19)]
        af, al = arch_ring(0.0, 5.35, R, 0.55, math.pi / 2.0, yy - 0.18, yy + 0.18,
                           segs=18, alpha=78)
        f += af
        ln += al
        ln.append(((( -R, yy, 5.35), (R, yy, 5.35)), ACCENT, 1.6, None))
    cal.append({'at': (HW - 1.0, -HD, 4.0), 'label': '城台'})
    cal.append({'at': (ow + 0.1, -HD, 5.0), 'label': '券门'})

    # 城楼（五间歇山）
    z0 = H
    hw2, hd2 = 9.0, 4.4
    f += box(-hw2 - 0.6, -hd2 - 0.6, z0, hw2 + 0.6, hd2 + 0.6, z0 + 0.22)
    xs = [-hw2 + 2 * hw2 * i / 5 for i in range(6)]
    zt = z0 + 3.0
    for x in xs:
        for y in (-hd2, hd2):
            f += column(x, y, z0 + 0.22, zt, 0.15)
    f += beam_ring([(-hw2, -hd2), (hw2, -hd2), (hw2, hd2), (-hw2, hd2)], zt, zt + 0.28, 0.11)
    f += bracket_set([(x, -hd2) for x in xs] + [(x, hd2) for x in xs], zt + 0.28, zt + 0.66, proj=0.34)
    cal.append({'at': (0, -hd2, zt + 0.20), 'label': '城楼斗拱'})
    ridge = zt + 0.66 + hd2 * 1.20
    rf, rl = roof_xieshan(-hw2 - 0.5, hw2 + 0.5, hd2 + 0.62, zt + 0.66,
                          -hw2 + 1.5, hw2 - 1.5, ridge, bands=3)
    f += rf
    ln += rl
    f += ridge_box(-hw2 + 1.55, hw2 - 1.55, ridge, 0.24, chiwen=True)
    cal.append({'at': (0, -hd2 - 0.6, zt + 1.0), 'label': '城楼屋面'})

    chain = [(0, 0, ridge + 0.4), (0, 0, zt), (0, 0, z0), (0, 0, 3.0), (0, 0, 0.0)]
    meta = {'span': HW * 2 + 1.0, 'height': ridge + 0.6}
    return {'faces': f, 'lines': ln, 'callouts': cal, 'chain': chain, 'chainAxis': (0.0, 0.0),
            'chainLabel': '屋面→城楼→城台', 'meta': meta}


# ------------------------------------------------------------------ 七、桥

def build_qiao(p):
    span = float(p.get('span', 14.0))
    rise = float(p.get('rise', 1.15))
    width = float(p.get('width', 4.6))
    n = int(p.get('arches', 1))
    f, ln, cal = [], [], []

    W = width / 2.0
    segs = 16
    deck = []
    for i in range(segs + 1):
        x = -span / 2 + span * i / segs
        u = 2 * x / span
        deck.append((x, (rise + 1.20) * (1 - u * u) ** 1.0))

    f += box(-span / 2 - 1.2, -W - 0.4, 0.0, span / 2 + 1.2, W + 0.4, 0.55, 'mass')   # 桥台

    # 券洞参数先算出来：侧墙要按「拱背」留洞，否则会糊住券洞
    base = 0.55
    arches = []
    for k in range(n):
        cx = -span / 2 + span * (k + 0.5) / n
        hspan = span / (2.0 * n)
        R = (hspan ** 2 + rise ** 2) / (2.0 * rise)
        cz = base + rise - R
        arches.append((cx, hspan, R, cz))

    def _wall_bottom(x):
        for (cx, hspan, R, cz) in arches:
            dx = x - cx
            if abs(dx) <= hspan:
                rz = (R + 0.46) ** 2 - dx ** 2
                return cz + math.sqrt(max(0.0, rz))
        return base

    for i in range(segs):
        x0, z0 = deck[i]
        x1, z1 = deck[i + 1]
        f.append(_F(((x0, -W, z0), (x1, -W, z1), (x1, W, z1), (x0, W, z0)), 'mass', alpha=126))
        for yy in (-W, W):
            f.append(_F(((x0, yy, _wall_bottom(x0)), (x1, yy, _wall_bottom(x1)),
                         (x1, yy, z1 - 0.38), (x0, yy, z0 - 0.38)), 'mass'))
        f.append(_F(((x0, -W, z0 - 0.42), (x0, W, z0 - 0.42), (x1, W, z1 - 0.42), (x1, -W, z1 - 0.42)), 'body'))
        for yy in (-W, W):
            f.append(_F(((x0, yy, z0 - 0.42), (x1, yy, z1 - 0.42), (x1, yy, z1), (x0, yy, z0)), 'body'))

    # 拱券：弓形券，起拱点落在两端桥台上，券顶贴着桥面底
    for k in range(n):
        cx, hspan, R, cz = arches[k]
        a0 = math.asin(min(1.0, hspan / R))
        outer, inner = [], []
        for j in range(21):
            a = -a0 + 2.0 * a0 * j / 20.0
            outer.append((cx + (R + 0.46) * math.sin(a), cz + (R + 0.46) * math.cos(a)))
            inner.append((cx + R * math.sin(a), cz + R * math.cos(a)))
        af, al = arch_ring(cx, cz, R, 0.46, a0, -W, W, segs=18, alpha=72)
        f += af
        ln += al
        for yy in (-W, W):
            ln.append((((cx - hspan, yy, base), (cx + hspan, yy, base)), ACCENT, 1.4, None))
            for j in range(0, 21, 2):                 # 券石：径向缝，从内弧拉到外弧
                a = -a0 + 2.0 * a0 * j / 20.0
                pi = (cx + R * math.sin(a), cz + R * math.cos(a))
                po = (cx + (R + 0.46) * math.sin(a), cz + (R + 0.46) * math.cos(a))
                ln.append((((pi[0], yy, pi[1]), (po[0], yy, po[1])), ACCENT, 1.0, None))
        for j in range(21):
            a = -a0 + 2.0 * a0 * j / 20.0
            px = cx + R * math.sin(a)
            pz = cz + R * math.cos(a)
            ln.append((((px, -W, pz), (px, W, pz)), ACCENT_SOFT, 0.7, None))
        # 券边线（沿弧）
        for j in range(20):
            a1 = -a0 + 2.0 * a0 * j / 20.0
            a2 = -a0 + 2.0 * a0 * (j + 1) / 20.0
            for yy in (-W, W):
                ln.append((((cx + R * math.sin(a1), yy, cz + R * math.cos(a1)),
                            (cx + R * math.sin(a2), yy, cz + R * math.cos(a2))), ACCENT, 1.4, None))

    # 栏板 + 望柱
    _pv = _PART[0]; part('栏板望柱')
    for yy in (-W, W):
        for i in range(segs):
            x0, z0 = deck[i]
            x1, z1 = deck[i + 1]
            f.append(_F(((x0, yy - 0.08, z0), (x1, yy - 0.08, z1),
                         (x1, yy + 0.08, z1), (x0, yy + 0.08, z0)), 'screen'))
            f.append(_F(((x0, yy - 0.08, z0 + 0.55), (x1, yy - 0.08, z1 + 0.55),
                         (x1, yy + 0.08, z1 + 0.55), (x0, yy + 0.08, z0 + 0.55)), 'screen'))
        for i in range(0, segs + 1, 2):
            x, z = deck[i]
            f += box(x - 0.10, yy - 0.11, z, x + 0.10, yy + 0.11, z + 0.78)

    cal.append({'at': (0, -W, rise + 0.35), 'label': '桥面'})
    cal.append({'at': (0, -W, 0.9), 'label': '拱券'})
    cal.append({'at': (span / 2 - 1.2, W, rise * 0.3), 'label': '栏板望柱'})
    cal.append({'at': (-span / 2 - 0.9, -W * 0.6, 0.3), 'label': '桥台'})
    chain = [(0, 0, rise + 0.6), (0, 0, 1.2), (0, 0, 0.4), (0, 0, 0.0)]
    meta = {'span': span + 2.4, 'height': rise + 1.4}
    return {'faces': f, 'lines': ln, 'callouts': cal, 'chain': chain, 'chainAxis': (0.0, 0.0),
            'chainLabel': '桥面→拱券→桥台', 'meta': meta}


def build_qiao5(p):
    """多孔石拱桥（默认五孔：一中孔 + 每侧两小孔，驼峰桥面）。"""
    L = float(p.get('span', 40.0))       # 全长
    width = float(p.get('width', 6.0))
    W = width / 2.0
    base = 0.0
    spr = 0.60                            # 起拱线高度
    ops = p.get('openings') or [[0.0, 0.33, 0.42], [0.235, 0.105, 0.50],
                                [-0.235, 0.105, 0.50], [0.390, 0.090, 0.46],
                                [-0.390, 0.090, 0.46]]
    arches = []
    for (cf, sf, hr) in ops:
        cx = cf * L
        s = sf * L
        h = hr * s
        R = ((s / 2.0) ** 2 + h ** 2) / (2.0 * h)
        cz = spr + h - R
        arches.append((cx, s / 2.0, R, cz, h))
    f, ln, cal = [], [], []

    # 驼峰桥面：贴着各孔拱背走（拱顶 +0.42），在墩上做「闭运算」保持连续
    N = 96
    xs = [-L / 2.0 + L * i / N for i in range(N + 1)]
    env = []
    for x in xs:
        e = 0.0
        for (cx, hspan, R, cz, h) in arches:
            dx = x - cx
            if abs(dx) <= hspan + 0.15:
                e = max(e, cz + math.sqrt(max(0.0, R * R - dx * dx)) + 0.78)
        env.append(e)
    win = max(4, N // 9)
    deck = []
    for i, x in enumerate(xs):
        lo, hi = max(0, i - win), min(N, i + win)
        deck.append((x, max(1.05, max(env[lo:hi + 1]))))
    # 收头：两端落到 1.05
    for i in range(N + 1):
        x, d = deck[i]
        edge = max(0.0, (abs(x) - 0.40 * L) / (0.08 * L))
        deck[i] = (x, d + (1.05 - d) * min(1.0, edge))

    def wall_bottom(x):
        for (cx, hspan, R, cz, h) in arches:
            dx = x - cx
            if abs(dx) <= hspan:
                return cz + math.sqrt(max(0.0, R * R - dx * dx))
        return spr

    # 桥台：两端实体，顶面与桥面收头齐平
    _pv = _PART[0]; part('桥台')
    f += box(-L / 2.0 - 2.2, -W - 1.3, base - 0.8, -L / 2.0 + 1.0, W + 1.3, 1.05, 'mass')
    f += box(L / 2.0 - 1.0, -W - 1.3, base - 0.8, L / 2.0 + 2.2, W + 1.3, 1.05, 'mass')
    _PART[0] = _pv

    # 侧墙（拱背以上到桥面），挨着每个开孔留洞
    segs = len(deck) - 1
    for i in range(segs):
        x0, d0 = deck[i]
        x1, d1 = deck[i + 1]
        for yy in (-W, W):
            b0, b1 = wall_bottom(x0), wall_bottom(x1)
            t0 = max(d0 - 0.34, b0 + 0.26)   # 拱顶附近保证墙身有厚度，避免四边形反转出缺口
            t1 = max(d1 - 0.34, b1 + 0.26)
            f.append(_F(((x0, yy, b0), (x1, yy, b1), (x1, yy, t1), (x0, yy, t0)), 'mass'))
        # 桥面板 + 檐口
        _pv = _PART[0]; part('桥面')
        f.append(_F(((x0, -W, d0 - 0.34), (x1, -W, d1 - 0.34),
                     (x1, W, d1 - 0.34), (x0, W, d0 - 0.34)), 'body'))
        for yy in (-W, W):
            f.append(_F(((x0, yy, d0 - 0.34), (x0, yy, d0), (x1, yy, d1), (x1, yy, d1 - 0.34)), 'body'))
        _PART[0] = _pv

    # 拱券（券脸石环 + 券石缝）
    for (cx, hspan, R, cz, h) in arches:
        a0 = math.asin(min(1.0, hspan / R))
        af, al = arch_ring(cx, cz, R, 0.42, a0, -W - 0.12, W + 0.12, segs=16, alpha=76)
        f += af
        ln += al
        for yy in (-W, W):
            for j in range(0, 17, 2):
                a = -a0 + 2.0 * a0 * j / 16.0
                pi = (cx + R * math.sin(a), yy, cz + R * math.cos(a))
                po = (cx + (R + 0.42) * math.sin(a), yy, cz + (R + 0.42) * math.cos(a))
                ln.append(((pi, po), ACCENT, 1.0, None))
            for j in range(16):
                a1 = -a0 + 2.0 * a0 * j / 16.0
                a2 = -a0 + 2.0 * a0 * (j + 1) / 16.0
                ln.append((((cx + (R + 0.42) * math.sin(a1), yy, cz + (R + 0.42) * math.cos(a1)),
                            (cx + (R + 0.42) * math.sin(a2), yy, cz + (R + 0.42) * math.cos(a2))),
                           ACCENT, 1.3, None))
        for j in range(0, 17, 2):
            a = -a0 + 2.0 * a0 * j / 16.0
            px = cx + R * math.sin(a)
            pz = cz + R * math.cos(a)
            ln.append((((px, -W, pz), (px, W, pz)), ACCENT_SOFT, 0.7, None))

    # 桥墩分水尖（迎水面做尖）
    pier_x = []
    for i in range(len(arches) - 1):
        pier_x.append((arches[i][0] + arches[i + 1][0]) / 2.0)
    for px in pier_x:
        for yy in (-W, W):
            ln.append((((px, yy, spr), (px, yy, spr - 0.5)), ACCENT_SOFT, 0.8, None))

    # 栏板 + 望柱
    for yy in (-W, W):
        for i in range(segs):
            x0, d0 = deck[i]
            x1, d1 = deck[i + 1]
            f.append(_F(((x0, yy - 0.07, d0), (x1, yy - 0.07, d1),
                         (x1, yy + 0.07, d1), (x0, yy + 0.07, d0)), 'screen'))
            f.append(_F(((x0, yy - 0.07, d0 + 0.62), (x1, yy - 0.07, d1 + 0.62),
                         (x1, yy + 0.07, d1 + 0.62), (x0, yy + 0.07, d0 + 0.62)), 'screen'))
        for i in range(0, segs + 1, 3):
            x, d = deck[i]
            f += box(x - 0.09, yy - 0.10, d, x + 0.09, yy + 0.10, d + 0.86)
    _PART[0] = _pv

    zc = max(d for _, d in deck)
    cal.append({'at': (0, -W, zc + 0.2), 'label': '桥面'})
    cal.append({'at': (0, -W, spr + 1.2), 'label': '拱券'})
    _i33 = min(len(deck) - 1, int((0.33 * L + L / 2.0) / L * N))
    cal.append({'at': (deck[_i33][0], W, deck[_i33][1] + 0.5), 'label': '栏板望柱'})
    cal.append({'at': (-L / 2.0 - 1.4, W * 0.5, spr * 0.6), 'label': '桥台'})
    chain = [(0, 0, zc + 0.3), (0, 0, spr + 1.0), (0, 0, spr - 0.3), (0, 0, base)]
    meta = {'span': L + 4.0, 'height': zc + 1.6}
    return {'faces': f, 'lines': ln, 'callouts': cal, 'chain': chain,
            'chainAxis': (0.0, 0.0), 'chainLabel': '桥面→拱券→桥台', 'meta': meta}


BUILDERS = {'ting': build_ting, 'lang': build_lang, 'dian': build_dian,
            'lou': build_lou, 'ta': build_ta, 'men': build_men, 'qiao': build_qiao, 'qiao5': build_qiao5}


def count_parts(faces, eps=0.03):
    """按「同名构件在空间上是否相连」数实例数（A4）。

    一个构件（一朵铺作、一根柱）由许多面组成，这些面互相贴在一起；
    不同实例之间有缝。所以：同 part 的面按包围盒相交（容差 eps）做并查集，
    连通块数 = 实例数。台基/屋面天然是一整块，会算成 1。
    """
    from collections import defaultdict
    by = defaultdict(list)
    for f in faces:
        q, kind, m = _fs(f)
        pn = m.get('part')
        if not pn or len(q) < 3:
            continue
        xs = [p[0] for p in q]
        ys = [p[1] for p in q]
        zs = [p[2] for p in q]
        by[pn].append((min(xs) - eps, min(ys) - eps, min(zs) - eps,
                       max(xs) + eps, max(ys) + eps, max(zs) + eps))
    out = {}
    for pn, boxes in by.items():
        n = len(boxes)
        par = list(range(n))

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a

        def hit(a, b):
            return not (a[3] < b[0] or b[3] < a[0] or a[4] < b[1] or
                        b[4] < a[1] or a[5] < b[2] or b[5] < a[2])
        for i in range(n):
            for j in range(i + 1, n):
                if hit(boxes[i], boxes[j]):
                    ri, rj = find(i), find(j)
                    if ri != rj:
                        par[ri] = rj
        roots = {find(i) for i in range(n)}
        out[pn] = {'faces': n, 'instances': len(roots)}
    return out


def instances(faces, eps=0.03):
    """把同 part 的面聚成"构件实例"，返回 {part: [[face_idx, ...], ...]}。

    排序规则（让 --pick 的下标可预期）：先按实例中心 x 升序、再 y 升序、再 z。
    """
    from collections import defaultdict
    by = defaultdict(list)
    boxes = {}
    for i, f in enumerate(faces):
        q, kind, m = _fs(f)
        pn = m.get('part')
        if not pn or len(q) < 3:
            continue
        xs = [p[0] for p in q]
        ys = [p[1] for p in q]
        zs = [p[2] for p in q]
        box = (min(xs) - eps, min(ys) - eps, min(zs) - eps,
               max(xs) + eps, max(ys) + eps, max(zs) + eps)
        by[pn].append(i)
        boxes[i] = box
    out = {}
    for pn, idxs in by.items():
        n = len(idxs)
        par = list(range(n))

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for ii in range(n):
            for jj in range(ii + 1, n):
                A, B = boxes[idxs[ii]], boxes[idxs[jj]]
                if not (A[3] < B[0] or B[3] < A[0] or A[4] < B[1] or
                        B[4] < A[1] or A[5] < B[2] or B[5] < A[2]):
                    ra, rb = find(ii), find(jj)
                    if ra != rb:
                        par[ra] = rb
        groups = {}
        for ii in range(n):
            groups.setdefault(find(ii), []).append(idxs[ii])
        gl = list(groups.values())

        def ctr(g):
            xs = [boxes[i][0] for i in g] + [boxes[i][3] for i in g]
            ys = [boxes[i][1] for i in g] + [boxes[i][4] for i in g]
            zs = [boxes[i][2] for i in g] + [boxes[i][5] for i in g]
            return (sum(xs) / len(xs), sum(ys) / len(ys), sum(zs) / len(zs))
        gl.sort(key=lambda g: ctr(g))
        out[pn] = gl
    return out


def set_pick(spec):
    """`--pick 斗拱[2]`：只画该 part 的第 2 个实例（下标从 1 开始，按 x→y→z 排）。"""
    import re
    m = re.match(r'^\s*(.+?)\s*\[\s*(\d+)\s*\]\s*$', spec or '')
    if not m:
        raise SystemExit('--pick 要写成「构件名[序号]」，例如 斗拱[3]')
    name, idx = m.group(1), int(m.group(2))
    return name, idx


def build_model(job):
    """统一入口：清 id → 建模 → 补 graph / counts。"""
    reset_ids()
    fam = job['family']
    _p = dict(job.get('params') or {})
    # 抽取单件（--pick）时柱头枋按"一朵"画，否则整圈通长的枋会盖住端面
    if job.get('pick'):
        _p['_bracket_ring'] = False
    model = BUILDERS[fam](_p)
    if 'graph' not in model:
        try:
            model['graph'] = graph_from_faces(model.get('faces', []))
        except Exception:
            model['graph'] = None
    model['counts'] = count_parts(model.get('faces', []))
    model['instances'] = {k: len(v) for k, v in
                          instances(model.get('faces', [])).items()}
    model['theme'] = job.get('theme', 'default')
    _apply_focus(job, model)
    return _apply_xy(job, model)


def _filter_callouts(model):
    """高亮/抽取时只保留与焦点构件相关的编号，别让 01–10 飘在空画面里。"""
    foc = FOCUS[0]
    keep = KEEP[0]
    out = []
    for c in model.get('callouts', []):
        pn = _part_of(c.get('label'))
        c['_part'] = pn
        if keep is not None:
            continue        # 抽取单件时不画编号（就一件东西，标号反而多余）
        if foc is None or pn == foc:
            out.append(c)
    return out


def _apply_focus(job, model):
    """A3 群高亮 / A2 单体抽取：把 job 里的 focus/pick 变成全局开关。"""
    FOCUS[0] = job.get('focus') or None
    SOLID[0] = float(job.get('solidK', 1.0))
    OPAQUE[0] = bool(job.get('opaque'))
    KEEP[0] = None
    GHOST[0] = float(job.get('focusGhost', 0.0))
    spec = job.get('pick')
    if spec:
        name, idx = set_pick(spec)
        groups = instances(model.get('faces', [])).get(name) or []
        if not groups:
            raise SystemExit('没有这个构件：%s（现有：%s）'
                             % (name, '、'.join(sorted(model['counts']))))
        if not 1 <= idx <= len(groups):
            _lines = ['%s 共 %d 个实例（下标从 1 起，按中心 x→y 排）：' % (name, len(groups))]
            for _i, _g in enumerate(groups, 1):
                _xs = [p[0] for _j in _g for p in _fs(model['faces'][_j])[0]]
                _ys = [p[1] for _j in _g for p in _fs(model['faces'][_j])[0]]
                _lines.append('  %s[%d]  中心 (%.2f, %.2f)' %
                              (name, _i, sum(_xs) / len(_xs), sum(_ys) / len(_ys)))
            raise SystemExit('\n'.join(_lines))
        KEEP[0] = {SP_id for i in groups[idx - 1]
                   for SP_id in [(_fs(model['faces'][i])[2].get('id'))] if SP_id}
        model['pick_info'] = (name, idx, len(groups), len(groups[idx - 1]))
        for c in model.get('callouts', []):
            c['_pick_name'] = name
    model['callouts'] = _filter_callouts(model)
    return model


def counts_line(model):
    """一行摘要：台基 1 · 柱身 14 · 斗拱 12 ……（按实例数，不按面数）"""
    items = sorted((model.get('counts') or {}).items(),
                   key=lambda kv: -kv[1]['instances'])
    return ' · '.join('%s %d' % (pn, v['instances']) for pn, v in items)


def _print_counts(job):
    m = build_model(job)
    print('构件计数（实例 / 面数）：')
    for pn, v in sorted((m.get('counts') or {}).items(),
                        key=lambda kv: (_LAYER.get(kv[0], 0), kv[0])):
        print('  L%d %-8s %3d 实例 / %5d 面' % (_LAYER.get(pn, 0), pn,
                                              v['instances'], v['faces']))


# ------------------------------------------------------------------ 版式

RATIOS = {'3:4': (2400, 3200), '4:3': (2400, 1800), '1:1': (2400, 2400),
          '16:9': (3200, 1800), '3:2': (2400, 1600), '9:16': (2160, 3840)}


def _wrap(cv, text, font, maxw):
    """按像素宽度折行（中文无空格，逐字量）。最多两行，超出加省略号。"""
    lines, cur = [], ''
    for ch in text:
        if cv.dr.textlength(cur + ch, font=font) / S <= maxw:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
            if len(lines) == 2:
                break
    if cur and len(lines) < 2:
        lines.append(cur)
    used = ''.join(lines)
    if len(used) < len(text) and lines:
        while lines and cv.dr.textlength(lines[-1] + '…', font=font) / S > maxw:
            lines[-1] = lines[-1][:-1]
        lines[-1] += '…'
    return lines


def _rect(cv, x0, y0, x1, y1, fill=None, alpha=255, outline=None, lw=1.0):
    cv.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fill, outline, lw, alpha)


def _photo_ar(path, lo=0.60, hi=2.00):
    """原图宽高比（横图保持横、竖图保持竖），只做温和夹紧，不裁切。"""
    try:
        im = Image.open(path)
        ar = im.width / float(im.height)
    except Exception:
        return 1.0
    return min(hi, max(lo, ar))


def _photo_card(cv, path, x1, y1, h):
    try:
        im = Image.open(path).convert('RGB')
    except Exception:
        return None
    ar = _photo_ar(path)
    w = int(h * ar)
    im = im.resize((int(w * S), int(h * S)), Image.LANCZOS)
    cv.img.paste(im, (int((x1 - w) * S), int((y1 - h) * S)))
    _rect(cv, x1 - w, y1 - h, x1, y1, None, 255, INK4, 1.0)
    return (x1 - w, y1 - h, x1, y1)


def _ts(W, H):
    """排版缩放：横向按宽、竖向按高，取几何平均，保证四种画幅比例一致。"""
    return max(0.62, ((W / 2400.0) ** 0.5) * ((H / 3200.0) ** 0.5))


ROLE_HINT = {'台基': '承重', '台明': '承重', '台基踏跺': '出入', '踏跺': '出入',
             '额枋': '联系', '斗拱': '传力', '柱': '承重', '金柱': '承重', '檐柱': '承重',
             '挂落': '装饰', '坐凳': '使用', '倒挂': '装饰', '墙面': '围护', '墙': '围护',
             '槛窗': '围护', '柱网': '承重', '梁架': '承重', '屋架': '承重', '平坐': '楼层',
             '腰檐': '屋面', '屋面': '屋面', '顶檐': '屋面', '棚顶': '屋面', '卷棚': '屋面',
             '塔身': '承重', '塔刹': '收头', '宝顶': '收头', '山花': '围护', '博风': '围护',
             '正脊': '收头', '吻兽': '收头', '城台': '承重', '券门': '出入', '拱券': '承重',
             '桥面': '通行', '桥台': '承重', '栏板': '围护', '望柱': '围护'}


def _role(label):
    for kk, vv in ROLE_HINT.items():
        if kk in label:
            return vv
    return ''


def _legend_strip(cv, cals, f_name, f_num, x0, y0, maxw, row_h, r_leg, ts, top=None,
                  f_hint=None):
    """横向图例：① 台基 ② 金柱 …… 一行排不下就换行。返回 (底边 y, 每项中心点)。"""
    gap = int(26 * ts)
    x, y = x0, y0
    centers = []
    for idx, c in enumerate(cals, 1):
        tw = cv.dr.textlength(c['label'], font=f_name) / S
        rl_ = _role(c['label'])
        if rl_ and f_hint is not None:
            tw += cv.dr.textlength(rl_, font=f_hint) / S + int(8 * ts)
        w = r_leg * 2 + int(10 * ts) + tw
        if x + w > x0 + maxw and x > x0:
            x = x0
            y += row_h
        cv.ellipse(x + r_leg, y, r_leg, r_leg, fill=PAPER, outline=ACCENT_MID, lw=1.4, alpha=255)
        cv.text(x + r_leg, y + 2, '%02d' % idx, f_num, ACCENT_DEEP, anchor='mm')
        cv.text(x + r_leg * 2 + int(10 * ts), y, c['label'], f_name, INK, anchor='lm')
        rl = _role(c['label'])
        if rl:
            lw_ = cv.dr.textlength(c['label'], font=f_name) / S
            cv.text(x + r_leg * 2 + int(10 * ts) + lw_ + int(8 * ts), y + int(2 * ts), rl,
                    f_hint or f_name, INK4, anchor='lm')
        centers.append((x + r_leg, y))
        x += w + gap
    return y + row_h * 0.5, centers


def _uv_bbox_focus(model, focus=None, zk=0.95, c=0.866, s=0.5):
    us, vs = [], []
    def keep(p):
        if not focus:
            return True
        for ax_, lo, hi in (('x', None, None),):
            pass
        if 'x' in focus and not (focus['x'][0] <= p[0] <= focus['x'][1]):
            return False
        if 'y' in focus and not (focus['y'][0] <= p[1] <= focus['y'][1]):
            return False
        if 'z' in focus and not (focus['z'][0] <= p[2] <= focus['z'][1]):
            return False
        return True
    for fac in model['faces']:
        for p in _fs(fac)[0]:
            if keep(p):
                u, v = _uv(p, zk, c, s)
                us.append(u); vs.append(v)
    for e in model.get('lines', []):
        for p in _line_parts(e)[0]:
            if keep(p):
                u, v = _uv(p, zk, c, s)
                us.append(u); vs.append(v)
    if not us:
        return _uv_bbox(model, zk, c, s)
    return (min(us), min(vs), max(us), max(vs))


def _dim_line(fam, p):
    """一句话尺寸注记（右下角）。"""
    try:
        if fam == 'ting':
            nn = int(p.get('sides', 4))
            name = {4: '方', 6: '六角', 8: '八角'}.get(nn, '%d 角' % nn)
            return '%s亭 边长 %g m' % (name, float(p.get('side', 4.2)))
        if fam == 'lang':
            return '%d 间 × %g m · 进深 %g m' % (int(p.get('bays', 3)),
                                                float(p.get('bay', 2.6)), float(p.get('depth', 2.2)))
        if fam == 'dian':
            return '面阔 %d 间 × %g m · 进深 %d 间 × %g m' % (
                int(p.get('bays', 5)), float(p.get('bay', 3.6)),
                int(p.get('depth_bays', 3)), float(p.get('bayd', 3.1)))
        if fam == 'lou':
            return '方 %g m · %d 层' % (float(p.get('side', 7.0)), int(p.get('floors', 2)))
        if fam == 'ta':
            return '八角 径 %g m · %d 层' % (float(p.get('radius', 4.2)) * 2,
                                          int(p.get('storeys', 5)))
        if fam == 'qiao':
            return '净跨 %g m · 矢高 %g m' % (float(p.get('span', 14)), float(p.get('rise', 1.15)))
        if fam == 'men':
            return '城台 %g × %g m' % (float(p.get('hw', 16)) * 2, float(p.get('hd', 7)) * 2)
    except Exception:
        pass
    return ''



def render_subject(job, W=2400, H=1800):
    """只画主体：无标题/图例/页脚。用于「照片在上、主体在下」的 4:3 版式。"""
    fam = job['family']
    par = job.get('params', {})
    model = build_model(job)
    cv = Canvas(W, H)
    ts = _ts(W, H)
    F = lambda sz: max(11, int(round(sz * ts)))
    f_num = font('num', F(30))
    mx = mr = int(60 * ts)
    my = int(52 * ts)
    x0, x1 = mx, W - mr
    y0, y1 = my, H - my
    umin, vmin, umax, vmax = _uv_bbox(model)
    bw, bh = max(1e-6, umax - umin), max(1e-6, vmax - vmin)
    k = min((x1 - x0) / bw, (y1 - y0) / bh)
    ox = x0 - k * umin + ((x1 - x0) - k * bw) * 0.5
    oy = y0 - k * vmin + ((y1 - y0) - k * bh) * 0.5 - max(0.0, ((y1 - y0) - k * bh) * 0.30)
    if job.get('view', 'axo') == 'front':
        ax = Axo(k=k, zk=1.0, ox=ox, oy=oy, c=1.0, s=0.0)
    else:
        ax = Axo(k=k, zk=float(job.get('z_ratio', 0.95)), ox=ox, oy=oy)
    draw_model(cv, model, ax)
    return cv


def _apply_xy(job, model):
    """人工指定的标注坐标（分数，0..1）优先于自动锚点。"""
    m = job.get('callout_xy') or {}
    for c in model.get('callouts', []):
        v = m.get(c.get('label'))
        if v:
            c['xy'] = (float(v[0]), float(v[1]))
            if len(v) >= 4:                 # 可选：再给一个「引线指到」的坐标
                c['_lead_to'] = (float(v[2]), float(v[3]))
            c.pop('lead', None)
            c.pop('_pxy', None)
    return model


def render(job):
    fam = job['family']
    if fam not in BUILDERS:
        raise SystemExit('family 未实现：%s（支持 %s）' % (fam, '/'.join(sorted(BUILDERS))))
    par = job.get('params', {})
    model = build_model(job)
    W, H = RATIOS.get(job.get('ratio', '3:4'), RATIOS['3:4'])
    cv = Canvas(W, H)
    ts = _ts(W, H)

    F = lambda sz: max(11, int(round(sz * ts)))
    f_title = font('kai', F(124))
    f_sub = font('hei', F(62))
    f_desc = font('kai', F(48))
    f_name = font('hei', F(50))
    f_num = font('num', F(35))
    f_seal = font('kai', F(54))
    f_sig = font('num', F(32))
    f_note = font('hei', F(31))
    f_note_cn = font('hei', F(35))
    f_hint = font('hei', F(30))

    mx = int(128 * ts)
    mr = int(128 * ts)
    top = int(120 * ts)

    # ── 标题块几何（先算，再画模型，最后画字）────────────────
    desc_n = min(3, len(job.get('desc', [])))
    desc_bottom = top + int(168 * ts) + desc_n * int(62 * ts) - int(24 * ts)
    ph = int(min(max(H * 0.132, 250), 460))
    _par = _photo_ar(job['photo']) if job.get('photo') else 0.80
    pw = int(ph * _par)
    # 不压标题：按标题实际排字宽度收窄，等比缩高
    _ttw = cv.dr.textlength(job.get('title', ''), font=font('kai', F(124))) / S
    _stw = cv.dr.textlength(job.get('subtitle', ''), font=font('hei', F(62))) / S
    _title_right = mx + _ttw + int(26 * ts) + _stw + int(56 * ts)
    _pw_max = max(int(W * 0.16), W - mr - _title_right)
    if pw > _pw_max:
        pw = _pw_max
        ph = int(pw / _par)
    photo = None
    if job.get('photo'):
        py1 = top + int(6 * ts) + ph
        photo = (W - mr - pw, top + int(6 * ts), W - mr, py1)
        desc_bottom = max(desc_bottom, py1)
    rule_y = desc_bottom + int(30 * ts)

    # ── 画法图例（实线/虚线/朱红）：位置先算，擦完家具再画 ────
    conv_y = None
    conv_items = ((INK, 1.0, False, '可见轮廓'), (INK3, 0.9, True, '被遮构件'),
                  (ACCENT_MID, 0.7, False, '瓦垄/棂条'))
    rule_y = rule_y + int(10 * ts)

    # ── 横向图例 ─────────────────────────────────────────
    cals = list(model.get('callouts', []))
    maxlab = 0
    for c in cals:
        maxlab = max(maxlab, cv.dr.textlength(c['label'], font=f_name) / S)
    r_leg = int(24 * ts)
    row_h = int(62 * ts)
    # 图例改到图的下方：先只占位，等版心算完再画
    clabel = None
    leg_top_y = None

    # ── 版心：横向基本用满页宽 ────────────────────────────
    x0, x1 = mx, W - mr
    y0 = rule_y + int(30 * ts)
    sig = H - int(150 * ts)
    y1 = sig - int(470 * ts)
    leg_top_y = y1 + int(150 * ts)
    conv_y = leg_top_y + 3 * row_h + int(20 * ts)   # 图例最多 3 行，线型说明落其下
    leg_bottom = leg_top_y + 2 * row_h
    chain_y = leg_bottom + int(30 * ts)
    if y1 - y0 < 400 * ts:
        y1 = H - int(200 * ts)

    # ── 取景：focus 框决定 k（可以不画全）──────────────────
    focus = job.get('zoom')
    _vw0 = job.get('view', 'axo')
    if _vw0 == 'front':
        _bc, _bs, _bzk = 1.0, 0.0, 1.0
    else:
        _bc, _bs, _bzk = float(job.get('axo_c', 0.866)), float(job.get('axo_s', 0.5)), float(job.get('z_ratio', 0.95))
    _fit_model = model
    if KEEP[0]:
        _kf = [f for f in model['faces'] if _fs(f)[2].get('id') in KEEP[0]]
        if _kf:
            _fit_model = dict(model, faces=_kf, lines=[])
    umin, vmin, umax, vmax = _uv_bbox(_fit_model, _bzk, _bc, _bs)
    bw_all, bh_all = max(1e-6, umax - umin), max(1e-6, vmax - vmin)
    bmin, bmin2, bmax, bmax2 = _uv_bbox_focus(_fit_model, focus, _bzk, _bc, _bs)
    bw = max(1e-6, bmax - bmin)
    bh = max(1e-6, bmax2 - bmin2)
    k = min((x1 - x0) / bw, (y1 - y0) / bh)
    # 允许横向溢出（主体跑出页边），但不超过整幅宽度的 1.35 倍
    k = min(k, (W * 1.34) / bw_all, (y1 - y0) / bh * (1.0 if bh > 1e-3 else 1.0))
    ox = x0 - k * bmin + ((x1 - x0) - k * bw) * 0.5
    oy = y0 - k * bmin2 + ((y1 - y0) - k * bh) * 0.5 - max(0.0, ((y1 - y0) - k * bh) * 0.30)
    # 竖向不许跑出去：把整幅上下压回版心
    if k * bh_all <= (y1 - y0):
        pass
    else:
        oy = y0 - k * vmin + ((y1 - y0) - k * bh_all) * 0.5 - max(0.0, ((y1 - y0) - k * bh_all) * 0.30)
    vw = job.get('view', 'axo')
    if vw == 'front':
        _zk, _vc, _vs = 1.0, 1.0, 0.0
    else:
        _zk, _vc, _vs = float(job.get('z_ratio', 0.95)), float(job.get('axo_c', 0.866)), float(job.get('axo_s', 0.5))
    if vw == 'front':                      # 正立面：X=x、Y=−z，y 只参与深度排序
        ax = Axo(k=k, zk=1.0, ox=ox, oy=oy, c=1.0, s=0.0)
    else:
        ax = Axo(k=k, zk=float(job.get('z_ratio', 0.95)), ox=ox, oy=oy,
                 c=float(job.get('axo_c', 0.866)), s=float(job.get('axo_s', 0.5)))

    # ── 模型先画（可以溢到页边），再擦掉家具区 ─────────────
    draw_model(cv, model, ax)
    # 指定构件的醒目定位（job['markers']）：轴测里柱子被墙/斗栱遮住时，靠这个点出来
    for _mk in (job.get('markers') or []):
        _mp = ax.pt((float(_mk['x']), float(_mk['y']), float(_mk.get('z', 2.0))))
        _rr = int(float(_mk.get('r', 15)) * ts)
        cv.dr.ellipse([_mp[0] * cv.img.width / cv.w - _rr, _mp[1] * cv.img.width / cv.w - _rr,
                       _mp[0] * cv.img.width / cv.w + _rr, _mp[1] * cv.img.width / cv.w + _rr],
                      fill=ACCENT, outline=PAPER, width=max(2, int(3 * ts)))
        if _mk.get('label'):
            _tx = _mp[0] + _rr + int(8 * ts)
            cv.text(_tx, _mp[1] - int(26 * ts), _mk['label'], f_name, ACCENT)
    _rect(cv, 0, 0, W, rule_y + 2, PAPER)
    _rect(cv, 0, sig - int(64 * ts), W, H, PAPER)

    # ── 标题块 ───────────────────────────────────────────
    _rect(cv, mx, top, mx + int(16 * ts), top + int(150 * ts), ACCENT)
    tx = mx + int(52 * ts)
    cv.text(tx, top + int(10 * ts), job.get('title', ''), f_title, INK)
    tw = cv.dr.textlength(job.get('title', ''), font=f_title) / S
    cv.text(tx + tw + int(16 * ts), top + int(64 * ts),
            job.get('subtitle', '· 构造关系轴测'), f_sub, INK2)
    yy = top + int(168 * ts)
    # 可用宽度：有照片卡时让到它的左边，避免文字压上去被裁
    avail = W - mr - tx
    if job.get('photo'):
        avail = (W - mr - int(ph * 0.8)) - tx - int(36 * ts)
    _comp = (job.get('params') or {}).get('components') or {}
    _w = str(_comp.get('window', 'zhiling'))
    _dlist = list(job.get('desc', [])[:3])
    if _w == 'jian':
        _dlist = [l.replace('直棂窗', '槛窗') for l in _dlist]
    elif _w == 'zhizhai':
        _dlist = [l.replace('直棂窗', '支摘窗') for l in _dlist]
    for raw in _dlist:
        for line in _wrap(cv, raw, f_desc, avail):
            cv.text(tx, yy, line, f_desc, INK2)
            yy += int(62 * ts)
    if job.get('photo'):
        _photo_card(cv, job['photo'], W - mr, top + int(6 * ts) + ph, ph)
    cv.line([(mx, rule_y), (W - mr, rule_y)], WIRE, 1.0)

    xx = mx
    for col, lw_, dash, label in conv_items:
        if dash:
            for seg in range(3):
                xa = xx + seg * int(20 * ts)
                cv.line([(xa, conv_y), (xa + int(11 * ts), conv_y)], col, lw_)
            xx += int(66 * ts)
        else:
            cv.line([(xx, conv_y), (xx + int(46 * ts), conv_y)], col, lw_)
            xx += int(56 * ts)
        cv.text(xx, conv_y, label, f_hint, INK3, anchor='lm')
        xx += cv.dr.textlength(label, font=f_hint) / S + int(34 * ts)

    # ── 图例与传力路径说明 ────────────────────────────────
    if not KEEP[0]:
        _legend_strip(cv, cals, f_name, f_num, mx, leg_top_y, W - mx - mr, row_h, r_leg, ts, f_hint=f_hint)
    if clabel and not (FOCUS[0] or KEEP[0]):
        cv.line([(mx + int(11 * ts), chain_y - int(20 * ts)),
                 (mx + int(11 * ts), chain_y + int(34 * ts))], ACCENT, 2.2)
        cv.ellipse(mx + int(11 * ts), chain_y + int(34 * ts), int(4.6 * ts), int(4.6 * ts), fill=ACCENT)
        cv.text(mx + int(30 * ts), chain_y - int(30 * ts), '传力路径', f_name, ACCENT_DEEP)
        cv.text(mx + int(30 * ts), chain_y + int(20 * ts),
                clabel.replace('→', ' · '), f_note_cn, INK2)
        tr = job.get('trust') or {}
        if tr:
            meas = sum(1 for v in tr.values() if isinstance(v, dict) and v.get('source') == 'measured')
            est = len(tr) - meas
            note = '比例：%d 项实测 · %d 项按常规' % (meas, est)
            worst = max((v for v in tr.values() if isinstance(v, dict) and v.get('range')),
                        key=lambda v: (v['range'][1] / max(1e-6, v['value'])),
                        default=None)
            if worst:
                note += '（误差最大 %s，区间 %.2f–%.2f）' % (
                    [k for k, v in tr.items() if v is worst][0],
                    worst['range'][0], worst['range'][1])
            cv.text(mx + int(30 * ts), chain_y + int(58 * ts), note, f_note_cn, INK4)

    # ── 图上编号 ─────────────────────────────────────────
    if cals:
        draw_callouts(cv, model, ax, f_name, f_num, x_col=mx, top=leg_top_y,
                      r_leg=r_leg, r_mark=int(30 * ts), row_h=row_h, ts=ts,
                      marks_only=True)

    # ── 比例尺 / 方印 / 注记 ──────────────────────────────
    bl = min(int(540 * ts), (x1 - x0) * 0.32)
    nseg = 4
    bx, by = mx, sig + int(78 * ts)
    bh_ = max(6, int(8 * ts))
    for i in range(nseg):
        xx = bx + bl * i / nseg
        if i % 2 == 0:
            _rect(cv, xx, by, xx + bl / nseg, by + bh_, ACCENT)
        else:
            _rect(cv, xx, by, xx + bl / nseg, by + bh_, None, 255, ACCENT, 1.0)
    cv.text(bx, by + bh_ + int(10 * ts), '0', f_num, INK3)
    cv.text(bx + bl, by + bh_ + int(10 * ts), '2 m', f_num, INK3, anchor='ra')

    # 左下角：换成 march-aa 的「亭」标识（assets/brand/mark.png），字也随之放大
    seal = int(84 * ts)
    sy = sig + int(4 * ts)
    try:
        from PIL import Image as _Img
        _mk = _Img.open(str(__import__('pathlib').Path(__file__).resolve().parent.parent
                            / 'assets/brand/mark.png')).convert('RGBA')
        _mk = _mk.resize((seal, seal), _Img.LANCZOS)
        _S = cv.img.width / float(cv.w)
        _mk2 = _mk.resize((int(seal * _S), int(seal * _S)), _Img.LANCZOS)
        cv.img.paste(_mk2, (int((W - mr - seal) * _S), int(sy * _S)), _mk2)
    except Exception:
        _rect(cv, mx, sy, mx + seal, sy + seal, ACCENT)
        cv.text(mx + seal / 2, sy + seal / 2 - int(3 * ts),
                (job.get('sign') or '构')[0], f_seal, PAPER, anchor='mm')
    # 右下角：logo 组右对齐（图标在最右，两行文字在其左侧）
    f_brand = font('num', F(46))
    _R = W - mr
    _Rx = _R if not _dim_line(fam, par) else _R
    cv.text(_Rx - seal - int(20 * ts), sy + seal * 0.34,
            'march-aa', f_brand, INK, anchor='rm')
    cv.text(_Rx - seal - int(20 * ts), sy + seal * 0.76,
            '古建构造关系轴测 · structure view', font('hei', F(26)), INK3, anchor='rm')
    _dl = _dim_line(fam, par)
    _ty = sig - int(74 * ts)
    if _dl:
        cv.text(mx, _ty, _dl, f_note, INK3, anchor='lm')
        _ty += int(33 * ts)
    cv.text(mx, _ty, '东南向轴测 · 被遮构件降为浅虚线', f_note, INK4, anchor='lm')
    if job.get('bracketExaggerated', True):
        _ty += int(33 * ts)
        cv.text(mx, _ty, '斗栱按可读性放大绘制（实测约柱高 1/3）', f_note, INK4, anchor='lm')

    info = _qa(dict(x0=x0, y0=y0, x1=x1, y1=y1), (umin, vmin, umax, vmax),
               k, ox, oy, model, W, H, rule_y, photo, mx, maxlab, cv, f_name,
               focus_box=(bmin, bmin2, bmax, bmax2),
               zk=_bzk, vc=_bc, vs=_bs)
    return cv.finish(), info


def _qa(view, bbox, k, ox, oy, model, W, H, title_bottom, photo, lab_x, maxlab, cv, f_name,
        focus_box=None, zk=0.95, vc=0.866, vs=0.5):
    """几何判据：主体出界 / 撞标题 / 撞照片 / 构件名拥挤。"""
    warn = []
    ax = Axo(k=k, zk=zk, ox=ox, oy=oy, c=vc, s=vs)
    xs, ys = [], []
    for fac in model['faces']:
        if KEEP[0] and _fs(fac)[2].get('id') not in KEEP[0]:
            continue          # 只画一个实例时，QA 也只量这一个
        for p in _fs(fac)[0]:
            sx, sy = ax.pt(p)
            xs.append(sx)
            ys.append(sy)
    left, right, top, bot = min(xs), max(xs), min(ys), max(ys)
    # 取景框（可以让整幅跑出页边，但取景框本身要落在版心内）
    if focus_box:
        fu0, fv0, fu1, fv1 = focus_box
        fx0, fy0 = ax.pt((0, 0, 0))
        pb = [(ox + k * fu0, oy + k * fv0), (ox + k * fu1, oy + k * fv1)]
        if pb[0][0] < 60 or pb[1][0] > W - 60:
            warn.append('取景框超出页边')
        if pb[0][1] < 60 or pb[1][1] > H - 60:
            warn.append('取景框超出页边')
    else:
        if not KEEP[0] and (left < 96 or right > W - 96 or top < 96 or bot > H - 96):
            warn.append('主体触及页边')
    if top < title_bottom - 6:
        warn.append('主体上缘压到标题块')
    if photo and left < photo[2] and right > photo[0] and top < photo[3] and bot > photo[1]:
        warn.append('主体与照片卡重叠')
    n_cal = len(model.get('callouts', []))
    if 330 + n_cal * 52 > H - 210:
        warn.append('图例超出下边界')
    state = 'OK' if not warn else 'WARN ' + ' / '.join(sorted(set(warn)))
    return '主体 %d–%d × %d–%d  %s' % (int(left), int(right), int(top), int(bot), state)


def main(argv=None):
    import argparse
    import json
    ap = argparse.ArgumentParser(description='古建构造关系轴测图（透明画法）')
    ap.add_argument('--json', required=True, help='形制 JSON')
    ap.add_argument('--out', required=True, help='输出 PNG')
    ap.add_argument('--subject', action='store_true',
                    help='只画主体（4:3，无标题/图例/页脚），用于照片+成图版式')
    ap.add_argument('--ratio', default=None, choices=sorted(RATIOS))
    ap.add_argument('--theme', default=None,
                    help='配色主题名或 json 路径（见 assets/themes/；默认 default）')
    ap.add_argument('--list-themes', action='store_true', help='列出可用主题')
    ap.add_argument('--counts', action='store_true', help='打印构件计数（A4）')
    ap.add_argument('--focus', default=None, help='只高亮这一类构件（A3），如 斗拱')
    ap.add_argument('--pick', default=None, help='只画一个实例（A2），如 斗拱[3]')
    ap.add_argument('--list-instances', action='store_true',
                    help='按 --pick 的口径列出每个构件的实例下标与中心，便于挑转角')
    ap.add_argument('--view', default=None, choices=['axo', 'front'],
                    help='视角：axo 轴测 / front 正立面（构件大样用立面最好读）')
    ap.add_argument('--opaque', action='store_true',
                    help='明细模式：构件画成不透明实体（看形状用）')
    ap.add_argument('--ghost', type=float, default=0.0,
                    help='未选中构件的残留浓度 0–1（默认 0=完全不画）')
    args = ap.parse_args(argv)
    if getattr(args, 'list_themes', False):
        print('\n'.join(list_themes()))
        return
    with open(args.json, encoding='utf-8') as fh:
        job = json.load(fh)
    load_theme(theme_path(args.theme) if args.theme else theme_path(job.get('theme', 'default')))
    if getattr(args, 'focus', None):
        job['focus'] = args.focus
    if getattr(args, 'pick', None):
        job['pick'] = args.pick
    if getattr(args, 'list_instances', False):
        job['list_instances'] = True
        job.setdefault('solidK', 3.2)      # 单件视图：面加深，别读成线框
    job['focusGhost'] = float(getattr(args, 'ghost', 0.0) or 0.0)
    if getattr(args, 'opaque', False):
        job['opaque'] = True
    if getattr(args, 'view', None):
        job['view'] = args.view
    if args.ratio:
        job['ratio'] = args.ratio
    if getattr(args, 'subject', False):
        cv = render_subject(job, 2400, 1800)
        cv.img.resize((2400, 1800), __import__('PIL.Image').Image.LANCZOS).save(args.out)
        print('saved: %s (2400×1800)  只画主体' % args.out)
        return
    img, info = render(job)
    img.save(args.out)
    if getattr(args, 'counts', False):
        _print_counts(job)
    print('saved: %s (%d×%d)  %s' % (args.out, img.size[0], img.size[1], info))


if __name__ == '__main__':
    main()
