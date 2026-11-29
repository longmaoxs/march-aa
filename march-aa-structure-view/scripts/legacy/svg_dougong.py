"""柱头铺作 正立面 —— 真 SVG（斗欹、卷杀、昂尖用贝塞尔曲线画）。"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import svgcard as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAPER, INK, INK3, ACC = S.PAPER, S.INK, S.INK3, S.ACCENT

W, H = 210.0, 280.0
s_mm = 0.92            # mm / 分
CX, BASE = 105.0, 228.0


def P(p):
    return (CX + p[0] * s_mm, BASE - p[1] * s_mm)


def dou(sh, cx, z0, w=32.0, h=20.0):
    """斗：耳（直）→ 平（出唇）→ 欹（内凹再外撇），曲线画斗欹。"""
    hw, lip = w / 2.0, w / 2.0 + w * 0.018
    ear, flat = z0 + h * 0.62, z0 + h * 0.40
    waist = hw * 0.80
    right = [(hw, z0 + h), (hw, ear), (lip, ear), (lip, flat),
             (waist * 1.04, flat - h * 0.06), (waist, z0 + h * 0.14), (hw * 1.05, z0)]
    pts = [P((cx + x, z)) for (x, z) in right]
    pts = pts + [P((cx - x, z)) for (x, z) in reversed(right)]
    sh.curve(pts, close=True, fill=PAPER, w=0.42)


def gong(sh, x0, x1, z0, z1, roll=3.4):
    """栱：两端自下缘向上卷杀（凹曲线），中间平直。"""
    r, t = roll, 0.30
    body = [(x0, z0 + r), (x0 + r * 0.55, z0), (x1 - r * 0.55, z0), (x1, z0 + r)]
    pts = [P(q) for q in body] + [P((x1, z1))] + [P((x0, z1))]
    sh.poly(pts, close=True, fill=PAPER, w=0.42)


def angzui(sh, x_in, x_out, z, dz, sgn):
    """昂嘴：昂垂直画面，只见挑出的尖（上缘平、下缘收成尖）。"""
    a = [P((sgn * x_in, z + dz * 0.45)), P((sgn * x_out, z + dz * 0.30)),
         P((sgn * (x_out + 3.0), z - dz * 0.05)), P((sgn * x_out, z - dz * 0.35)),
         P((sgn * x_in, z - dz * 0.45))]
    sh.curve(a, close=True, fill=PAPER, w=0.42, tension=0.3)


def leader(sh, at, no, lab, side):
    ax, ay = P(at)
    lx, ly = P(lab)
    elb = (lx - side * 6.0, ly)
    sh.line((ax, ay), elb, w=0.20, col=ACC)
    sh.line(elb, (lx, ly), w=0.20, col=ACC)
    sh.circle((ax, ay), 0.55, fill=ACC, col=ACC, w=0.1)
    sh.circle((lx, ly), 1.9, fill=PAPER, col=ACC, w=0.25)
    sh.text(lx, ly + 0.05, no, size=1.9, col=ACC, anchor='middle')
    sh.text(lx + (3.0 if side > 0 else -3.0), ly, '', size=2.6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'elev_front.svg'))
    a = ap.parse_args()
    sh = S.Sheet(W, H)

    # 柱（剖切）
    col = [P((-21, -32)), P((21, -32)), P((21, 0)), P((-21, 0))]
    sh.poly(col, close=True, fill=PAPER, w=0.42)
    sh.hatch(col, gap=1.5, angle=45)

    dou(sh, 0, 0, w=32, h=20)                      # 栌斗
    gong(sh, -31, 31, 20, 32)                      # 泥道栱
    for cx in (-25, 25):
        dou(sh, cx, 32, w=16, h=9)                 # 散斗
    gong(sh, -46, 46, 41, 53)                      # 慢栱
    for cx in (-40, 40):
        dou(sh, cx, 53, w=16, h=9)                 # 散斗
    gong(sh, -36, 36, 62, 74)                      # 令栱
    for sgn in (-1, 1):
        angzui(sh, 44, 58, 47, 10, sgn)            # 第一跳昂嘴
        angzui(sh, 34, 46, 66, 10, sgn)            # 第二跳昂嘴
    gong(sh, -9, 9, 74, 80, roll=1.6)              # 耍头
    gong(sh, -100, 100, 80, 90, roll=2.6)          # 柱头枋

    sh.text(18, 18, '柱头铺作 · 正立面', size=8.2, font=S.FONT_KAI)
    sh.text(18, 25.6, '善化寺三圣殿 · 金 ｜ 六铺作单杪双下昂', size=3.0, col=ACC)
    sh.line((18, 29.6), (192, 29.6), w=0.2, col=INK3)
    sh.text(18, 35, '横栱一层层叠、每层之间夹小斗——这是斗拱最好认的角度。', size=2.9, col=INK3)

    marks = [('01', '栌斗', (0, 9), (-56, 8), -1),
             ('02', '泥道栱', (-24, 26), (-74, 34), -1),
             ('03', '散斗', (-25, 36.5), (-92, 58), -1),
             ('04', '慢栱', (26, 47), (74, 70), 1),
             ('05', '昂嘴', (52, 47), (90, 40), 1),
             ('06', '令栱', (-20, 68), (-56, 96), -1),
             ('07', '柱头枋', (60, 85), (86, 106), 1)]
    for no, name, at, lab, side in marks:
        leader(sh, at, no, lab, side)
        lx, ly = P(lab)
        sh.text(lx + (3.2 if side > 0 else -3.2), ly, name, size=3.2,
                anchor='start' if side > 0 else 'end')

    # 比例尺（60 分 = 900mm）
    x0, y0, seg = 18.0, 258.0, 60 * s_mm / 2
    for i in range(2):
        if i % 2 == 0:
            sh.poly([(x0 + i * seg, y0), (x0 + (i + 1) * seg, y0),
                     (x0 + (i + 1) * seg, y0 + 1.4), (x0 + i * seg, y0 + 1.4)],
                    close=True, fill=INK, w=0.1)
        else:
            sh.poly([(x0 + i * seg, y0), (x0 + (i + 1) * seg, y0),
                     (x0 + (i + 1) * seg, y0 + 1.4), (x0 + i * seg, y0 + 1.4)],
                    close=True, fill='none', w=0.25)
    sh.text(x0, y0 + 4.2, '0', size=2.4, col=INK3)
    sh.text(x0 + 2 * seg, y0 + 4.2, '60 分 ≈ 90 cm', size=2.4, col=INK3)
    sh.text(192, y0 + 4.2, '按《营造法式》材分比例绘制的示意图，非本殿实测图',
            size=2.3, col=INK3, anchor='end')
    sh.save(a.out)
    print('saved', a.out)


if __name__ == '__main__':
    main()
