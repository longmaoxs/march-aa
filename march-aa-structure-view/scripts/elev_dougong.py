"""柱头铺作正立面（白描）：宋式六铺作单杪双下昂 + 斜拱。

不用 3D：斗拱最容易被看懂的就是一张正立面——斗、栱、昂、耍头都按「材分」画，
把斗欹、栱头卷杀、昂尖这几个特征形状画准，结构关系自己就出来了。
单位＝分（1 分＝15mm）。x 为面阔方向，z 向上。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archdraw as A

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ── 构件形状 ───────────────────────────────────────────────────────────
def dou(sh, P, cx, z0, w=32.0, h=20.0, fill=A.PAPER, w_lw=A.LW_OUT):
    """斗：底略宽、腰部内凹（斗欹）、上部回直，这是「斗」的辨识形状。"""
    wb, ww, wt = w * 0.54, w * 0.47, w * 0.50
    pts = [(cx - wb, z0), (cx + wb, z0),
           (cx + ww + 1.2, z0 + h * 0.30), (cx + ww, z0 + h * 0.62),
           (cx + wt, z0 + h), (cx - wt, z0 + h),
           (cx - ww, z0 + h * 0.62), (cx - ww - 1.2, z0 + h * 0.30)]
    sh.poly([P(p) for p in pts], fill=fill, w=w_lw, col=A.INK)


def bar(sh, P, x0, x1, z0, z1, roll=3.0, fill=A.PAPER, w_lw=A.LW_OUT):
    """栱（正立面里看到的是长向）：两端卷杀成圆角，不是方头。"""
    r = roll
    pts = [(x0 + r, z0), (x1 - r, z0),
           (x1 - r * 0.35, z0 + r * 0.35), (x1, z0 + r * 0.9),
           (x1, z1 - r * 0.9), (x1 - r * 0.35, z1 - r * 0.35),
           (x1 - r, z1), (x0 + r, z1),
           (x0 + r * 0.35, z1 - r * 0.35), (x0, z1 - r * 0.9),
           (x0, z0 + r * 0.9), (x0 + r * 0.35, z0 + r * 0.35)]
    sh.poly([P(p) for p in pts], fill=fill, w=w_lw, col=A.INK)


def ang(sh, P, x_in, z_in, x_out, z_out, th=10.0, fill=A.POLY_FILL if hasattr(A, 'POLY_FILL') else A.PAPER):
    """昂：外端下斜、端头削成尖（昂尖），内尾压在梁下。"""
    dx, dz = x_out - x_in, z_out - z_in
    L = (dx * dx + dz * dz) ** 0.5
    nx, nz = -dz / L * th / 2, dx / L * th / 2
    tip_x, tip_z = x_out + dx / L * 6.0, z_out + dz / L * 6.0
    pts = [(x_in + nx, z_in + nz), (x_out + nx, z_out + nz),
           (tip_x, tip_z),
           (x_out - nx, z_out - nz), (x_in - nx, z_in - nz)]
    sh.poly([P(p) for p in pts], fill=fill, w=A.LW_OUT, col=A.INK)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'elev_dougong.png'))
    a = ap.parse_args()

    sh = A.Sheet(210.0, 280.0, dpi=580.0, ss=2)
    L, R = 18.0, 192.0
    CX, BASE = 96.0, 178.0      # 栌斗底 中轴 / 位置
    s = 0.80                     # mm per 分  → 200 分 = 120mm
    P = lambda p: (CX + p[0] * s, BASE - p[1] * s)

    # 柱（剖切在栌斗下）
    sh.poly([P(p) for p in [(-21, -34), (21, -34), (21, 0), (-21, 0)]],
            fill=A.PAPER, w=A.LW_OUT, col=A.INK)
    for i in range(-3, 4):
        x = i * 7.0
        x0, z0 = max(-21.0, x), -34.0
        x1, z1 = min(21.0, x + 10.0), -24.0
        if x1 > x0:
            sh.line(P((x0, z0)), P((x1, z1)), w=A.LW_FINE, col=A.INK3)

    # ── 侧样：一根柱头上的铺作，从侧面看（出跳＝一层层往外挑）──────
    # 栱是垂直于画面的，侧看只见端头；所以这里出现的是「出跳的华栱、昂、耍头」
    bar(sh, P, -30, 34, 20, 34, roll=2.6)              # 华栱（头跳，出跳 34 分）
    for z0 in (0,):                                    # 栌斗在最后压住
        pass
    dou(sh, P, 32, 34, w=20, h=12)                     # 交互斗（头跳上）
    bar(sh, P, 26, 86, 46, 60, roll=3.0)               # 第二跳华栱 → 承令栱
    dou(sh, P, 82, 60, w=20, h=12)                     # 交互斗（二跳上）
    bar(sh, P, 76, 96, 72, 84, roll=2.4)               # 令栱（端头）
    bar(sh, P, 96, 118, 84, 94, roll=2.2)              # 耍头（出到最远）

    # 双下昂：从内向外斜下，昂尖削尖——这是三圣殿最显眼的特征
    ang(sh, P, 18, 60, 76, 26, th=8.0)
    ang(sh, P, 16, 78, 64, 48, th=8.0)

    # 栌斗
    dou(sh, P, 0, 0, w=32, h=20)

    # 柱头枋（铺作之上压着的横向构件）
    bar(sh, P, -34, 100, 94, 104, roll=2.4)

    # ── 标注 ────────────────────────────────────────────────────────
    marks = [
        ('01', '栌斗', (0, 9), (-52, 0)),
        ('02', '华栱', (12, 27), (-50, 24)),
        ('03', '下昂', (52, 40), (86, 6)),
        ('04', '令栱', (84, 66), (104, 66)),
        ('05', '耍头', (108, 89), (104, 108)),
        ('06', '柱头枋', (-12, 99), (-52, 116)),
    ]
    for no, name, at, lab in marks:
        sh.leader(P(at), no, P(lab), side=-1.0 if lab[0] < 0 else 1.0, fs=2.6)
        tx, ty = P(lab)
        sh.text(tx + (6 if lab[0] < 0 else 6), ty, name, 'hei', 3.2, A.INK, 'lm')

    # ── 版头与说明 ──────────────────────────────────────────────────
    sh.text(L, 20, '柱头铺作 · 侧样', 'kai', 8.4, A.INK, 'lm')
    sh.text(L, 27.4, '善化寺三圣殿 · 金 · 六铺作单杪双下昂', 'hei', 3.2, A.ACCENT, 'lm')
    sh.line((L, 32), (R, 32), w=A.LW_FINE, col=A.INK3)
    sh.text(L, 40, '斗上叠栱、栱上再叠斗，一层层往外挑——挑得越远、层数越多，等级越高。',
            'hei', 3.0, A.INK3, 'lm')

    y = 236.0
    for i, (no, name, desc) in enumerate([
        ('01', '栌斗', '坐在柱头上，全朵的基座；上开十字口，栱与昂都从这里插下去。'),
        ('02', '华栱', '垂直于檐面出跳的那根，一跳一跳往外挑。'),
        ('03', '下昂', '斜向下伸出的长木，用斜面把出檐挑得更远；昂尖削成尖。'),
        ('04', '令栱', '最外一跳上的横栱（侧看只见端头），托住撩檐槫。'),
        ('05', '耍头', '最上层水平出头，压住整朵，也收口。'),
        ('06', '柱头枋', '铺作之上压住的横向大木，把各朵连成整体。'),
    ]):
        col = L if i < 3 else 106.0
        row = y + (i % 3) * 9.0
        sh.circle((col + 2.2, row), 2.0, fill=A.PAPER, outline=A.ACCENT, w=A.LW_FINE)
        sh.text(col + 2.2, row, no, 'num', 2.0, A.ACCENT, anchor='mm')
        sh.text(col + 6.4, row, name, 'hei', 3.2, A.INK, 'lm')
        sh.text(col + 6.4, row + 3.6, desc, 'hei', 2.5, A.INK3, 'lm')

    sh.scalebar(L, 262, 100 * s, '100 分 ≈ 1.5 m', seg=25 * s)
    sh.text(R, 268, '按《营造法式》材分比例绘制的示意图，非本殿实测图', 'hei', 2.4, A.INK3, 'rm')
    sh.save(a.out)
    print('saved', a.out)


if __name__ == '__main__':
    main()
