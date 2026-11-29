#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把模型导出为**分层 SVG**（可进 Illustrator / CAD 编辑）。

和 `structure_plate.py` 的分工：
  · 位图正稿 = 交付物（标题、图例、编号、比例尺、页脚都排好了）
  · 本脚本   = 可编辑矢量（只有图形本体，按构造层分 <g>，每个面带 id）

分组口径（`--group`）：
  `layer`（默认）按构造层 1–5 分组。层序 = 施工序 = 真实叠压序，
          所以在绝大多数视角下"先画台基、最后画屋面"与画家算法一致。
  `part`  按构件名分组（做"单独调一类构件"时用；跨层叠压可能略有变化）。
  `none`  不分组的平铺（严格保持画家算法顺序，只带 data-* 属性便于脚本筛选）。

用法：
  python scripts/to_svg.py --json assets/samples/nanchansi.json --out out/x.svg
  python scripts/to_svg.py --json ... --out ... --theme ink --group part
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import structure_plate as SP

LAYER_SLUG = {1: 'taiji', 2: 'zhuwang', 3: 'puzuo', 4: 'liangjia', 5: 'wumian', 0: 'misc'}
LAYER_LABEL = {1: '台基 · 踏道', 2: '柱网 · 墙体', 3: '斗栱 · 额枋',
               4: '梁架 · 檩椽', 5: '屋面 · 脊饰', 0: '其它'}


def hx(c):
    return '#%02x%02x%02x' % tuple(c)


def esc(s):
    return (str(s).replace('&', '&amp;').replace('<', '&lt;')
            .replace('>', '&gt;').replace('"', '&quot;'))


def line_layer(z, ph, zt, zb, zr):
    if z < ph - 1e-6:
        return 1
    if z < zt - 1e-6:
        return 2
    if z < zb - 1e-6:
        return 3
    if z < zr - 1e-6:
        return 4
    return 5


def collect(model, ax, buf, sc, lw=1.0, ph=0.0, zt=0.0, zb=0.0, zr=99.0):
    """把 draw_model 的绘制序列摊平成可写 SVG 的元素列表。"""
    faces = model.get('faces', [])
    lines = model.get('lines', [])
    el = []

    for fac in faces:
        quad, kind, meta = SP._fs(fac)
        pts2 = [ax.pt(p) for p in quad]
        area = 0.0
        for i in range(len(pts2)):
            x0, y0 = pts2[i]
            x1, y1 = pts2[(i + 1) % len(pts2)]
            area += x0 * y1 - x1 * y0
        if abs(area * 0.5) < 0.8:
            continue
        n = meta.get('n') or (0, 0, 1)
        if kind == 'body' and n[0] * SP.VIEW[0] + n[1] * SP.VIEW[1] + n[2] * SP.VIEW[2] < -0.02:
            continue
        depth = sum(p[0] + p[1] + p[2] for p in quad) / float(len(quad))
        if kind == 'accent':
            fill, alpha = SP.ACCENT, meta.get('alpha', SP.FILL_ACC)
        else:
            fill = meta.get('fill') or {'body': SP._shade(n), 'screen': SP.SCREEN,
                                        'mass': SP.MASS}.get(kind, SP.BODY_SIDE)
            alpha = meta.get('alpha', 150 if kind == 'mass' else SP.FILL_BODY)
        part = meta.get('part') or ''
        layer = meta.get('layer') or line_layer(depth / 3.0, ph, zt, zb, zr)
        el.append({'t': 'poly', 'layer': layer, 'part': part, 'id': meta.get('id', ''),
                   'depth': depth, 'pts': pts2, 'fill': fill, 'op': alpha / 255.0})
        # 棱边
        if meta.get('edge', 1) != 0.0:
            _dw = {'body': 1.30, 'mass': 0.88, 'screen': 0.80,
                   'accent': 0.70, 'fill': 0.70}.get(kind, 0.95)
            ew = (meta.get('edge') or _dw) * lw
            col = meta.get('edge_color', SP.INK)
            for i2 in range(len(quad)):
                a3, b3 = quad[i2], quad[(i2 + 1) % len(quad)]
                for pts, vis in SP._runs(a3, b3, ax, buf, sc):
                    if len(pts) < 2:
                        continue
                    el.append({'t': 'line', 'layer': layer, 'part': part, 'id': '',
                               'depth': depth + 0.05, 'pts': [ax.pt(p) for p in pts],
                               'col': col, 'w': ew, 'vis': vis})

    for e in lines:
        seg, col, w, key = SP._line_parts(e)
        depth = sum(p[0] + p[1] + p[2] for p in seg) / float(len(seg))
        layer = line_layer(depth / 3.0, ph, zt, zb, zr)
        if key:                                    # 作者线：永不被遮
            el.append({'t': 'line', 'layer': layer, 'part': '', 'id': '',
                       'depth': depth + 0.06, 'pts': [ax.pt(seg[0]), ax.pt(seg[1])],
                       'col': col, 'w': w, 'vis': True})
            continue
        for pts, vis in SP._runs(seg[0], seg[1], ax, buf, sc):
            if len(pts) < 2:
                continue
            el.append({'t': 'line', 'layer': layer, 'part': '', 'id': '',
                       'depth': depth + 0.06, 'pts': [ax.pt(p) for p in pts],
                       'col': col, 'w': SP._tier_w(w), 'vis': vis})
    return el


def write(el, path, W, H, group='layer'):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d">' % (W, H, W, H),
           '<title>march-aa · structure view</title>',
           '<desc>参数化生成的分层矢量图；每组对应一个构造层，元素带 data-part / data-id</desc>',
           '<rect width="%d" height="%d" fill="%s"/>' % (W, H, hx(SP.PAPER))]

    def emit(e):
        d = ' data-part="%s"' % esc(e['part']) if e['part'] else ''
        if e['id']:
            d += ' data-id="%s"' % esc(e['id'])
        if e['t'] == 'poly':
            pts = ' '.join('%.1f,%.1f' % (x, y) for x, y in e['pts'])
            out.append('<polygon points="%s" fill="%s" fill-opacity="%.3f" data-layer="%d"%s/>'
                       % (pts, hx(e['fill']), e['op'], e['layer'], d))
        else:
            segs = e['pts']
            if len(segs) < 2:
                return
            pts = ' '.join('%.1f,%.1f' % (x, y) for x, y in segs)
            if e['vis']:
                out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%.2f" '
                           'stroke-linecap="round" data-layer="%d"%s/>'
                           % (pts, hx(e['col']), e['w'], e['layer'], d))
            else:
                out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%.2f" '
                           'stroke-dasharray="3.4 3.2" stroke-opacity="0.5" '
                           'data-layer="%d" data-hidden="1"%s/>'
                           % (pts, hx(SP.INK4), max(0.6, e['w'] * 0.85), e['layer'], d))

    if group == 'none':
        for e in sorted(el, key=lambda t: t['depth']):
            emit(e)
    elif group == 'part':
        keys = sorted({(e['layer'], e['part'] or '其它') for e in el})
        for layer, part in keys:
            out.append('<g id="l%d-%s" data-layer="%d" data-part="%s">'
                       % (layer, LAYER_SLUG.get(layer, 'misc'), layer, esc(part)))
            for e in sorted([x for x in el if x['layer'] == layer and (x['part'] or '其它') == part],
                            key=lambda t: t['depth']):
                emit(e)
            out.append('</g>')
    else:
        for layer in sorted({e['layer'] for e in el}):
            out.append('<g id="l%d-%s" data-layer="%d" data-label="%s">'
                       % (layer, LAYER_SLUG.get(layer, 'misc'), layer,
                          esc(LAYER_LABEL.get(layer, ''))))
            for e in sorted([x for x in el if x['layer'] == layer], key=lambda t: t['depth']):
                emit(e)
            out.append('</g>')

    out.append('</svg>')
    open(path, 'w', encoding='utf-8').write('\n'.join(out))


def main(argv=None):
    ap = argparse.ArgumentParser(description='导出分层 SVG（可编辑）')
    ap.add_argument('--json', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--ratio', default=None, choices=sorted(SP.RATIOS))
    ap.add_argument('--theme', default=None)
    ap.add_argument('--group', default='layer', choices=['layer', 'part', 'none'])
    ap.add_argument('--lw', type=float, default=1.0, help='线宽系数（默认 1.0）')
    a = ap.parse_args(argv)

    job = json.load(open(a.json, encoding='utf-8'))
    if a.ratio:
        job['ratio'] = a.ratio
    SP.load_theme(SP.theme_path(a.theme) if a.theme else SP.theme_path(job.get('theme', 'default')))
    model = SP.build_model(job)

    W, H = SP.RATIOS.get(job.get('ratio', '3:4'), SP.RATIOS['3:4'])
    mx, my = int(W * 0.042), int(H * 0.030)
    x0, x1, y0, y1 = mx, W - mx, my, H - my
    umin, vmin, umax, vmax = SP._uv_bbox(model, 0.95, 0.866, 0.5)
    bw, bh = max(1e-6, umax - umin), max(1e-6, vmax - vmin)
    k = min((x1 - x0) / bw, (y1 - y0) / bh)
    ox = x0 - k * umin + ((x1 - x0) - k * bw) * 0.5
    oy = y0 - k * vmin + ((y1 - y0) - k * bh) * 0.5
    ax = SP.Axo(k=k, zk=0.95, ox=ox, oy=oy)

    sc = 2.0
    buf = SP._zbuffer(model['faces'], ax, max(16, W // 2), max(16, H // 2), sc)
    par = job.get('params', {})
    ph = float(par.get('plat_h', 0.0))
    zt = ph + float(par.get('col_h', 0.0))
    zb = zt + float(par.get('bracket_h', 0.0)) * float(par.get('col_h', 0.0))
    zr = 99.0
    el = collect(model, ax, buf, sc, a.lw, ph, zt, zb, zr)
    write(el, a.out, W, H, a.group)

    n_f = sum(1 for e in el if e['t'] == 'poly')
    n_l = sum(len(e['pts']) - 1 for e in el if e['t'] == 'line')
    print('saved: %s (%d×%d)  %d 面 / %d 段线  %s'
          % (a.out, W, H, n_f, n_l, SP.counts_line(model)))


if __name__ == '__main__':
    main()
