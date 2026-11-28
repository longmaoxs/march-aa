"""极简 SVG 图版生成器（mm 为单位，viewBox 即纸张尺寸）。

只做这件事：把折线/曲线/文字/剖面线写成真 SVG，交给浏览器或 Illustrator。
和 archdraw（Pillow 位图）并存，不互相依赖。
"""
import math

PAPER = '#f7f5ef'
INK = '#1d1b18'
INK3 = '#8a857d'
ACCENT = '#9d2b25'

LW_OUT, LW_MID, LW_FINE = 1.35, 0.6, 0.3     # 线宽（pt → mm 由调用方换算，此处直接用 mm）
FONT_KAI = 'LXGWWenKai, "Kaiti SC", serif'
FONT_HEI = 'PingFang SC, "Hiragino Sans GB", sans-serif'


def _fmt(v):
    return ('%.3f' % v).rstrip('0').rstrip('.')


def smooth_path(pts, closed=False, tension=0.5):
    """Catmull-Rom → 三次贝塞尔，得到一条真的平滑曲线。"""
    p = list(pts)
    if len(p) < 3:
        d = 'M %s %s' % (_fmt(p[0][0]), _fmt(p[0][1]))
        for q in p[1:]:
            d += ' L %s %s' % (_fmt(q[0]), _fmt(q[1]))
        return d + (' Z' if closed else '')
    if closed:
        p = p + [p[0], p[1]]
    else:
        p = [p[0]] + p + [p[-1]]
    d = 'M %s %s' % (_fmt(p[1][0]), _fmt(p[1][1]))
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        c1 = (p1[0] + (p2[0] - p0[0]) * tension / 3.0,
              p1[1] + (p2[1] - p0[1]) * tension / 3.0)
        c2 = (p2[0] - (p3[0] - p1[0]) * tension / 3.0,
              p2[1] - (p3[1] - p1[1]) * tension / 3.0)
        d += ' C %s %s %s %s %s %s' % (_fmt(c1[0]), _fmt(c1[1]),
                                       _fmt(c2[0]), _fmt(c2[1]),
                                       _fmt(p2[0]), _fmt(p2[1]))
    return d + (' Z' if closed else '')


class Sheet:
    def __init__(self, w=210.0, h=280.0):
        self.w, self.h = w, h
        self.parts = []
        self.defs = []

    # ── 图元 ─────────────────────────────────────────────────────────
    def poly(self, pts, close=True, fill='none', w=LW_MID, col=INK, dash=None, opacity=1.0):
        d = smooth_path(pts, closed=close, tension=0.0) if False else None
        d = 'M ' + ' L '.join('%s %s' % (_fmt(x), _fmt(y)) for x, y in pts) + (' Z' if close else '')
        self._path(d, fill=fill, w=w, col=col, dash=dash, opacity=opacity)

    def curve(self, pts, close=True, fill='none', w=LW_MID, col=INK, tension=0.5):
        self._path(smooth_path(pts, closed=close, tension=tension),
                   fill=fill, w=w, col=col)

    def _path(self, d, fill='none', w=LW_MID, col=INK, dash=None, opacity=1.0):
        a = ' fill="%s" stroke="%s" stroke-width="%s" stroke-linejoin="round" stroke-linecap="round"' \
            % (fill, col, _fmt(w))
        if dash:
            a += ' stroke-dasharray="%s"' % ' '.join(_fmt(v) for v in dash)
        if opacity != 1.0:
            a += ' opacity="%s"' % _fmt(opacity)
        self.parts.append('<path d="%s"%s/>' % (d, a))

    def line(self, p, q, w=LW_FINE, col=INK3, dash=None):
        self.parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" '
                          'stroke-width="%s"%s/>'
                          % (_fmt(p[0]), _fmt(p[1]), _fmt(q[0]), _fmt(q[1]), col, _fmt(w),
                             (' stroke-dasharray="%s"' % ' '.join(_fmt(v) for v in dash)) if dash else ''))

    def circle(self, c, r, fill=PAPER, col=INK, w=LW_FINE):
        self.parts.append('<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="%s" stroke-width="%s"/>'
                          % (_fmt(c[0]), _fmt(c[1]), _fmt(r), fill, col, _fmt(w)))

    def text(self, x, y, s, size=4.0, col=INK, anchor='start', font=FONT_HEI, weight='normal'):
        s = (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))
        self.parts.append('<text x="%s" y="%s" font-family=%s font-size="%s" fill="%s" '
                          'text-anchor="%s" font-weight="%s" dominant-baseline="middle">%s</text>'
                          % (_fmt(x), _fmt(y), "'%s'" % font, _fmt(size), col, anchor, weight, s))

    def hatch(self, poly_pts, gap=1.6, angle=45, col=INK3, w=LW_FINE):
        """剖面线：用 clipPath + pattern 画，输出成真矢量。"""
        pid = 'h%d' % len(self.defs)
        self.defs.append(
            '<pattern id="%s" width="%s" height="%s" patternUnits="userSpaceOnUse" '
            'patternTransform="rotate(%d)">'
            '<line x1="0" y1="0" x2="0" y2="%s" stroke="%s" stroke-width="%s"/></pattern>'
            % (pid, _fmt(gap), _fmt(gap), angle, _fmt(gap), col, _fmt(w)))
        cid = 'c%d' % len(self.defs)
        d = 'M ' + ' L '.join('%s %s' % (_fmt(a), _fmt(b)) for a, b in poly_pts) + ' Z'
        self.defs.append('<clipPath id="%s"><path d="%s"/></clipPath>' % (cid, d))
        self.parts.append('<path d="%s" fill="url(#%s)" clip-path="url(#%s)" stroke="none"/>'
                          % (d, pid, cid))

    def save(self, path):
        out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%smm" height="%smm" '
               'viewBox="0 0 %s %s">' % (_fmt(self.w), _fmt(self.h), _fmt(self.w), _fmt(self.h)),
               '<rect width="%s" height="%s" fill="%s"/>' % (_fmt(self.w), _fmt(self.h), PAPER)]
        if self.defs:
            out.append('<defs>%s</defs>' % ''.join(self.defs))
        out += self.parts
        out.append('</svg>')
        open(path, 'w', encoding='utf-8').write('\n'.join(out))
        return path
