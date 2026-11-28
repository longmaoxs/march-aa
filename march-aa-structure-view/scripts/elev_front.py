"""柱头铺作 正立面（白描）：斗拱「最认得出来」的那个视图。

正立面看到的是横向的栱一层层叠起来、中间夹着小斗；昂垂直于画面，
所以只画昂嘴（两侧的小斜块），不画成穿过画面的大斜线。
单位＝分（1 分＝15mm）；x 为面阔，z 向上；左右对称。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archdraw as A

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def dou(sh, P, cx, z0, w=32.0, h=20.0):
    """斗：耳直、平出唇、欹内凹外撇。"""
    hw = w / 2.0
    ear, flat = z0 + h * 0.58, z0 + h * 0.38
    waist = hw * 0.86
    right = [(hw, z0 + h), (hw, ear), (hw + w * 0.012, ear), (hw + w * 0.012, flat),
             (waist, flat - h * 0.02), (waist * 1.02, z0 + h * 0.16), (hw * 1.06, z0)]
    left = [(-x, z) for (x, z) in reversed(right)]
    sh.poly([P((cx + x, z)) for (x, z) in right + left],
            fill=A.PAPER, w=A.LW_OUT, col=A.INK)


def gong(sh, P, x0, x1, z0, z1, roll=3.4):
    """横栱：两端卷杀（宋式栱头），中间直边。"""
    r = roll
    poly = [(x0, z0 + r * 0.5), (x0 + r * 0.42, z0), (x1 - r * 0.42, z0), (x1, z0 + r * 0.5),
            (x1, z1 - r * 0.42), (x1 - r, z1), (x0 + r, z1), (x0, z1 - r * 0.42)]
    sh.poly([P(q) for q in poly], fill=A.PAPER, w=A.LW_OUT, col=A.INK)


def angzui(sh, P, x_in, x_out, z, dz, sgn):
    """昂嘴：昂垂直于画面，正立面只看到它挑出来的那个尖头。"""
    x0, x1 = sgn * x_in, sgn * x_out
    poly = [(x0, z + dz / 2), (x1 + sgn * 2.0, z + dz * 0.10),
            (x1 + sgn * 4.0, z - dz * 0.30), (x0, z - dz / 2)]
    sh.poly([P(q) for q in poly], fill=A.PAPER, w=A.LW_OUT, col=A.INK)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'elev_front.png'))
    a = ap.parse_args()

    sh = A.Sheet(210.0, 280.0, dpi=580.0, ss=2)
    s, CX, BASE = 0.86, 105.0, 190.0
    P = lambda p: (CX + p[0] * s, BASE - p[1] * s)

    # 柱（剖切）
    sh.poly([P(q) for q in [(-21, -32), (21, -32), (21, 0), (-21, 0)]],
            fill=A.PAPER, w=A.LW_OUT, col=A.INK)
    for i in range(-3, 4):
        x = i * 7.0
        x0, z0 = max(-21.0, x), -32.0
        x1, z1 = min(21.0, x + 10.0), -22.0
        if x1 > x0:
            sh.line(P((x0, z0)), P((x1, z1)), w=A.LW_FINE, col=A.INK3)

    # ① 栌斗
    dou(sh, P, 0, 0, w=32, h=20)

    # ② 泥道栱（第一层横栱，贯穿柱缝）
    gong(sh, P, -31, 31, 20, 32, roll=3.4)

    # ③ 泥道栱两端的散斗 → ④ 慢栱
    for cx in (-25, 25):
        dou(sh, P, cx, 32, w=16, h=9)
    gong(sh, P, -46, 46, 41, 53, roll=3.8)

    # ⑤ 慢栱两端散斗 → ⑥ 令栱（更短，居中偏外）
    for cx in (-40, 40):
        dou(sh, P, cx, 53, w=16, h=9)
    gong(sh, P, -36, 36, 62, 74, roll=3.0)

    # 昂嘴：两侧各两根（第一跳、第二跳的昂头），垂直于画面 → 只见尖头
    for sgn in (-1, 1):
        angzui(sh, P, 44, 58, 47, 10, sgn)
        angzui(sh, P, 34, 46, 66, 10, sgn)

    # ⑥ 柱头枋（压在铺作之上）
    gong(sh, P, -100, 100, 78, 88, roll=2.6)

    # ⑦ 耍头（在枋下正中出头）
    gong(sh, P, -9, 9, 72, 78, roll=1.6)

    sh.text(18, 20, '柱头铺作 · 正立面', 'kai', 8.4, A.INK, 'lm')
    sh.text(18, 27.4, '善化寺三圣殿 · 金', 'hei', 3.2, A.ACCENT, 'lm')
    sh.line((18, 32), (192, 32), w=A.LW_FINE, col=A.INK3)
    sh.text(18, 38, '正立面看的是「横栱一层层叠起来、中间夹小斗」——斗拱最容易被认出来的角度；'
                    '昂垂直于画面，只看得见两侧挑出的昂嘴。', 'hei', 2.9, A.INK3, 'lm')

    marks = [('01', '栌斗', (0, 9), (-58, 4)),
             ('02', '泥道栱', (-22, 26), (-76, 30)),
             ('03', '散斗', (-25, 36), (-78, 24)),
             ('04', '慢栱', (24, 47), (74, 66)),
             ('05', '昂嘴', (54, 44), (86, 34)),
             ('06', '令栱', (-20, 68), (-52, 96)),
             ('07', '柱头枋', (60, 83), (86, 104))]
    for no, name, at, lab in marks:
        sh.leader(P(at), no, P(lab), side=-1.0 if lab[0] < at[0] else 1.0, fs=2.6)
        sh.text(P(lab)[0] + (-5.2 if lab[0] < at[0] else 5.2), P(lab)[1], name, 'hei', 3.4, A.INK,
                'rm' if lab[0] < at[0] else 'lm')

    sh.scalebar(18, 254, total_mm=60, label='60 分 ≈ 90 cm', seg=20)
    sh.text(192, 254, '按《营造法式》材分比例绘制的示意图，非本殿实测图', 'hei', 2.5, A.INK3, 'rm')
    sh.save(a.out)
    print('saved', a.out)


if __name__ == '__main__':
    main()
