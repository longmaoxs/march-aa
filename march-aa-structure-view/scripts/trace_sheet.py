"""把人工描的构件折线出成 210×280 图版（白描线图 + 编号引线）。"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archdraw as A

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default=os.path.join(ROOT, 'assets/components/dougong_trace.json'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'trace_dougong.png'))
    a = ap.parse_args()
    d = json.load(open(a.json, encoding='utf-8'))
    cx0, cy0, cx1, cy1 = d['crop']

    sh = A.Sheet(210.0, 280.0, dpi=580.0, ss=2)
    L, R = 18.0, 192.0
    dw, dh = 150.0, 178.0
    x0, y0 = 30.0, 64.0
    k = min(dw / (cx1 - cx0), dh / (cy1 - cy0))
    ox = x0 + (dw - (cx1 - cx0) * k) / 2.0 - cx0 * k
    oy = y0 + (dh - (cy1 - cy0) * k) / 2.0 - cy0 * k
    P = lambda p: (ox + p[0] * k, oy + p[1] * k)

    for part in d['parts']:
        for poly in part['polys']:
            pts = [P(p) for p in poly]
            sh.poly(pts, w=A.LW_OUT, col=A.INK)
        pts = [P(p) for poly in part['polys'] for p in poly]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        sh.circle((cx, cy), 2.6, fill=A.PAPER, outline=A.ACCENT, w=A.LW_FINE)
        sh.text(cx, cy, part['no'], 'num', 2.6, A.ACCENT, anchor='mm')

    sh.text(L, 20, d['title'], 'kai', 8.4, A.INK, 'lm')
    sh.text(L, 27.4, d['sub'], 'hei', 3.2, A.ACCENT, 'lm')
    sh.line((L, 32), (R, 32), w=A.LW_FINE, col=A.INK3)
    sh.text(L, y0 + dh + 6, '按实拍逐件描摹（保留少量透视）；编号见下', 'hei', 2.8, A.INK3, 'lm')
    y = y0 + dh + 14
    for i, part in enumerate(d['parts']):
        col = L if i < 4 else 106.0
        row = y + (i % 4) * 8.0
        sh.circle((col + 2.4, row), 2.2, fill=A.PAPER, outline=A.ACCENT, w=A.LW_FINE)
        sh.text(col + 2.4, row, part['no'], 'num', 2.2, A.ACCENT, anchor='mm')
        sh.text(col + 7.0, row, part['name'], 'hei', 3.4, A.INK, 'lm')
    sh.save(a.out)
    print('saved', a.out)


if __name__ == '__main__':
    main()
