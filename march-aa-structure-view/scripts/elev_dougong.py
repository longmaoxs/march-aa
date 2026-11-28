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
def dou(sh, P, cx, z0, w=32.0, h=20.0):
    """斗：耳（直）、平（微出）、欹（内凹的 S 形）——宋斗的三段，不是方块也不是花瓶。"""
    hw = w / 2.0
    ear = z0 + h * 0.58          # 耳底＝平顶
    flat = z0 + h * 0.38         # 平底＝欹顶
    waist = hw * 0.86            # 腰最窄处
    pts_r = [(hw, z0 + h), (hw, ear),
             (hw + w * 0.012, ear), (hw + w * 0.012, flat),
             (waist, flat - h * 0.02), (waist * 1.02, z0 + h * 0.16),
             (hw * 1.06, z0)]
    right = pts_r
    left = [(-x, z) for (x, z) in reversed(right)]
    poly = right + [(0, z0)] + left
    # 左右对称：直接用镜像拼
    poly = right + left
    sh.poly([P(q) for q in poly], fill=A.PAPER, w=A.LW_OUT, col=A.INK)


def bar(sh, P, x0, x1, z0, z1, roll=3.0, top=True):
    """栱（侧看只见端头）：端部卷杀＝两折斜切，不是圆角。"""
    r = roll
    if top:
        poly = [(x0, z0), (x1 - r * 0.55, z0), (x1, z0 + r * 0.42),
                (x1, z1), (x1 - r, z1), (x0 + r, z1),
                (x0, z1 - r * 0.4), (x0, z0)]
    else:
        poly = [(x0, z0), (x1, z0), (x1, z1 - r * 0.4),
                (x1 - r, z1), (x0 + r, z1), (x0, z1 - r * 0.42)]
    sh.poly([P(q) for q in poly], fill=A.PAPER, w=A.LW_OUT, col=A.INK)


def ang(sh, P, x_in, z_in, x_out, z_out, th=8.0):
    """昂：背缓、腹内凹、昂尖削尖。沿轴取值 + 法向偏移，避免自交。"""
    import math
    dx, dz = x_out - x_in, z_out - z_in
    L = math.hypot(dx, dz)
    ux, uz = dx / L, dz / L
    nx, nz = -uz, ux                        # 上侧法向
    up = th / 2.0
    PA = (x_in, z_in)
    PB = (x_out, z_out)

    def at(p, d, s_off):
        return (p[0] + ux * d + nx * s_off, p[1] + uz * d + nz * s_off)

    tip = at(PB, 4.0, -up * 0.55)            # 尖在轴末端略下
    poly = [
        at(PA, 0.0, up),                    # 背端
        at(PB, -4.0, up * 0.92),            # 背外
        tip,                                # 尖
        at(PB, -7.0, -up * 0.35),           # 尖下
        at(PA, L * 0.55, -up * 0.42),       # 腹内凹（抬高 = 凹）
        at(PA, 0.0, -up),
    ]
    sh.poly([P(q) for q in poly], fill=A.PAPER, w=A.LW_OUT, col=A.INK)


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
    bar(sh, P, 68, 92, 40, 52, roll=2.2)               # 令栱（骑在昂头上）
    bar(sh, P, 92, 116, 52, 62, roll=2.2)              # 耍头（出到最远）

    # 双下昂：从内向外斜下，昂尖削尖——这是三圣殿最显眼的特征
    ang(sh, P, 10, 44, 78, 18, th=8.0)
    ang(sh, P, 14, 60, 66, 38, th=8.0)

    # 栌斗
    dou(sh, P, 0, 0, w=32, h=20)

    # 柱头枋下的两朵散斗（把枋托在铺作上，别让它悬空）
    dou(sh, P, -14, 62, w=20, h=12)
    dou(sh, P, 14, 62, w=20, h=12)

    # 柱头枋（铺作之上压着的横向构件）
    bar(sh, P, -34, 96, 74, 84, roll=2.4)

    # ── 标注 ────────────────────────────────────────────────────────
    marks = [
        ('01', '栌斗', (0, 9), (-52, 0)),
        ('02', '华栱', (12, 27), (-50, 24)),
        ('03', '下昂', (56, 32), (92, 10)),
        ('04', '令栱', (80, 46), (104, 44)),
        ('05', '耍头', (104, 57), (108, 74)),
        ('06', '柱头枋', (-12, 79), (-52, 96)),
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
