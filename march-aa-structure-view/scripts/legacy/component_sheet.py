"""单件详图：一页 = 轴测总图 + 三视图 + 编号说明 + 尺寸。"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import archdraw as A
import axo_detail as X
import components.dougong as DG

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def wrap(sh, text, font, maxw):
    lines, cur = [], ''
    for ch in text:
        if sh.dr.textlength(cur + ch, font=font) / (sh.k * sh.ss) > maxw:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def draw_views(sh, parts, y0, h, pads):
    """正 / 侧 / 仰 三个小正投影，同比例、共用水平基线。"""
    for view, label, x in pads:
        sh.text(x, y0 + h + 7, label, 'hei', 2.8, A.INK3, 'lm')
        sh.line((x, y0 + h + 2), (x + 42, y0 + h + 2), w=A.LW_FINE, col=A.INK3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--part', default='dougong')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()

    spec = json.load(open(os.path.join(ROOT, 'assets', 'components', '%s.json' % a.part),
                          encoding='utf-8'))
    sh = A.Sheet(210.0, 280.0, dpi=580.0, ss=2)
    L, R = 18.0, 192.0
    W = R - L

    # ── 标题 ──
    sh.text(L, 20, spec['title'], 'kai', 9.0, A.INK, 'lm')
    sh.text(L, 27.6, spec['subtitle'], 'hei', 3.4, A.ACCENT, 'lm')
    sh.line((L, 32), (R, 32), w=A.LW_FINE, col=A.INK3)
    lead_f = sh.font('hei', 3.2)
    y = 39.0
    for ln in wrap(sh, spec['lead'], lead_f, W)[:3]:
        sh.text(L, y, ln, 'hei', 3.2, A.INK2, 'lm')
        y += 5.4

    # ── 主图：轴测（不透明、真遮挡）──
    parts = DG.build(explode=False)
    ax = X.fit(parts, L, 56, W, 92)
    cent = X.render(sh, parts, ax)
    sh.text(L, 152, '轴测 · 自栌斗底向上，一件压一件', 'hei', 2.8, A.INK3, 'lm')

    # ── 三视图 ──
    vy, vh = 160.0, 34.0
    for view, px in (('front', L), ('side', L + 58), ('plan', L + 116)):
        pv = DG.build(explode=False)
        o = X.Ortho(view, 1.0, 0, 0)
        lo, hi = X.bounds(pv)
        bw, bh = max(1e-6, hi[0] - lo[0]), max(1e-6, hi[1] - lo[1])
        k = min(44.0 / bw, vh / bh)
        o.k = k
        o.ox = px + (44 - bw * k) / 2.0 - lo[0] * k
        o.oy = vy + (vh - bh * k) / 2.0 - lo[1] * k
        X.render(sh, pv, o)
        name = {'front': '正立面', 'side': '侧立面', 'plan': '仰视 · 斗口'}[view]
        sh.text(px + 22, vy + vh + 6, name, 'hei', 2.8, A.INK3, 'mm')

    # ── 编号说明（两栏）──
    yy = 208.0
    for i, p in enumerate(spec['parts']):
        cx = L if i < 4 else 108.0
        row = yy + (i % 4) * 15.5
        sh.circle((cx + 2.2, row), 2.2, fill=A.PAPER, outline=A.ACCENT, w=A.LW_FINE)
        sh.text(cx + 2.2, row, p['no'], 'num', 2.4, A.ACCENT, 'mm')
        sh.text(cx + 7.0, row - 1.0, p['name'], 'hei', 3.2, A.INK, 'lm')
        for j, ln in enumerate(wrap(sh, p['desc'], sh.font('hei', 2.7), 68)[:2]):
            sh.text(cx + 7.0, row + 3.4 + j * 3.6, ln, 'hei', 2.7, A.INK3, 'lm')

    sh.text(L, 272, spec['note'], 'hei', 2.6, A.INK3, 'lm')
    sh.scalebar(R - 44, 272, 40, '40 mm')
    out = a.out or os.path.join(ROOT, 'out', 'detail_%s.png' % a.part)
    sh.save(out)
    sh.to_svg(out.replace('.png', '.svg'))
    print('saved', out)


if __name__ == '__main__':
    main()
