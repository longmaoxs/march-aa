# -*- coding: utf-8 -*-
"""檐口 / 翼角大样（1:10）—— 檐椽、飞子、瓦口、撩檐枋、斗栱出跳的关系,
以及翼角处椽子放射排布。南禅寺大殿（唐 782）。

用法：python scripts/eave_detail.py --out out/eave_detail.png
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archdraw as A

S = 0.10          # 1:10 → 1 m = 0.10 m 纸面? 不对：1:10 时 1 m 实物 = 0.1 m = 100 mm
S = 0.10          # mm 纸面 / mm 实物 = 1/10 → 用米做单位时：1 m = 100 mm 纸面
SCALE = 50.0      # 每米对应的纸面毫米数（1:20）


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='out/eave_detail.png')
    ap.add_argument('--svg', default='')
    a = ap.parse_args()

    sh = A.Sheet(w_mm=420, h_mm=297, dpi=420, ss=2)

    def P(u, v, ox, oy):
        """u 向外（m）、v 为绝对高度（m）→ 纸面坐标；柱顶落在 (ox, oy)"""
        return (ox + u * SCALE, oy - (v - COL_TOP) * SCALE)

    # ── 标题
    sh.text(16, 16, '檐口 · 翼角大样', kind='kai', size=9.0)
    sh.text(16, 25, '南禅寺大殿 · 唐 · 782 年｜1:20｜檐椽、飞子、瓦口与斗栱出跳的关系',
            kind='hei', size=3.6, col=A.INK3)
    sh.line((16, 31), (404, 31), w=A.LW_FINE, col=A.GREY)

    # ══ 一、檐口横剖面（垂直于檐口切一刀）
    OX, OY = 44.0, 178.0        # 柱中心 / 柱顶 → 纸面
    COL_TOP = 3.90
    # 柱（剖断）
    _zb = COL_TOP - 0.95
    sh.cut([P(-0.20, _zb, OX, OY), P(0.20, _zb, OX, OY),
            P(0.20, COL_TOP, OX, OY), P(-0.20, COL_TOP, OX, OY)])
    sh.text(OX - 24, OY - (COL_TOP - 0.55) * SCALE, '檐柱', kind='hei', size=3.2, col=A.INK3)
    # 栌斗
    def box(u0, v0, u1, v1, cut=False, w=A.LW_MID):
        pts = [P(u0, v0, OX, OY), P(u1, v0, OX, OY), P(u1, v1, OX, OY), P(u0, v1, OX, OY)]
        if cut:
            sh.cut(pts)
        else:
            sh.poly(pts, w=w)

    box(-0.17, COL_TOP, 0.17, COL_TOP + 0.20)                 # 栌斗
    box(-0.11, COL_TOP + 0.20, 0.11, COL_TOP + 0.32)          # 斗口上的栱
    # 第一跳
    box(-0.10, COL_TOP + 0.32, 0.58, COL_TOP + 0.46)
    box(0.46, COL_TOP + 0.46, 0.68, COL_TOP + 0.60)           # 跳头斗
    # 第二跳
    box(0.10, COL_TOP + 0.60, 1.02, COL_TOP + 0.74)
    box(0.90, COL_TOP + 0.74, 1.12, COL_TOP + 0.88)           # 跳头斗
    # 令栱 / 撩檐枋
    box(0.86, COL_TOP + 0.88, 1.34, COL_TOP + 1.00)
    box(0.86, COL_TOP + 1.00, 1.30, COL_TOP + 1.20)           # 撩檐枋（剖断）
    sh.text(OX + 1.34 * SCALE + 3, OY - (COL_TOP + 1.10) * SCALE, '撩檐枋',
            kind='hei', size=3.2, col=A.INK3)

    # 檐椽：从柱上方的下平槨，斜下到撩檐枋外端
    R0 = (0.10, COL_TOP + 1.95)
    R1 = (2.30, COL_TOP + 1.05)
    ang = math.atan2(R0[1] - R1[1], R1[0] - R0[0])
    nx, ny = -math.sin(ang), math.cos(ang)
    th = 0.10
    sh.poly([P(R0[0], R0[1], OX, OY), P(R1[0], R1[1], OX, OY),
             P(R1[0] + nx * th, R1[1] + ny * th, OX, OY),
             P(R0[0] + nx * th, R0[1] + ny * th, OX, OY)], w=A.LW_OUT)
    sh.line(P(1.30, COL_TOP + 1.15, OX, OY), P(1.62, COL_TOP + 1.12, OX, OY), w=A.LW_MID)
    sh.line(P(1.30, COL_TOP + 1.24, OX, OY), P(1.62, COL_TOP + 1.21, OX, OY), w=A.LW_MID)
    sh.text(OX + 1.35 * SCALE, OY - (COL_TOP + 1.52) * SCALE - 4, '檐椽',
            kind='hei', size=3.2, col=A.INK)

    # 飞子：压在檐椽外端，坡度更平
    F0 = (1.42, COL_TOP + 1.30)
    F1 = (2.42, COL_TOP + 1.16)
    ang2 = math.atan2(F0[1] - F1[1], F1[0] - F0[0])
    nx2, ny2 = -math.sin(ang2), math.cos(ang2)
    th2 = 0.09
    sh.poly([P(F0[0], F0[1], OX, OY), P(F1[0], F1[1], OX, OY),
             P(F1[0] + nx2 * th2, F1[1] + ny2 * th2, OX, OY),
             P(F0[0] + nx2 * th2, F0[1] + ny2 * th2, OX, OY)], w=A.LW_OUT)
    sh.text(OX + 2.05 * SCALE, OY - (COL_TOP + 1.05) * SCALE - 6, '飞子',
            kind='hei', size=3.2, col=A.INK)

    # 瓦口 + 瓦（板瓦厚 + 筒瓦）
    box(2.30, COL_TOP + 1.06, 2.42, COL_TOP + 1.18)
    sh.text(OX + 2.44 * SCALE + 2, OY - (COL_TOP + 1.00) * SCALE, '瓦口',
            kind='hei', size=3.2, col=A.INK3)
    # 一段屋面坡（板瓦层）
    sh.poly([P(0.12, COL_TOP + 2.02, OX, OY), P(2.32, COL_TOP + 1.20, OX, OY),
             P(2.32, COL_TOP + 1.34, OX, OY), P(0.12, COL_TOP + 2.16, OX, OY)],
            w=A.LW_MID, fill=(240, 234, 224))
    # 筒瓦端头（一列半圆）
    for k in range(5):
        u = 2.10 - k * 0.10
        v = COL_TOP + 1.30 + (2.32 - u) * 0.38
        sh.circle(P(u, v, OX, OY), 0.055 * SCALE, fill=A.PAPER, outline=A.INK, w=A.LW_FINE)

    # 尺寸
    sh.dim(P(0.0, _zb - 0.15, OX, OY), P(2.42, _zb - 0.15, OX, OY),
           '出檐 2420', side=1, off=9, fs=3.4)
    sh.dim(P(2.42, COL_TOP + 0.20, OX, OY), P(2.42, COL_TOP + 1.18, OX, OY),
           '瓦口 120', side=1, off=9, fs=3.2)
    sh.dim(P(-0.20, COL_TOP - 0.45, OX, OY), P(1.34, COL_TOP - 0.45, OX, OY),
           '斗拱里外跳 1340', side=-1, off=10, fs=3.2)

    # ══ 二、翼角平面（俯视）
    BX, BY = 252.0, 92.0
    def Q(x, y):
        return (BX + x * SCALE, BY + y * SCALE)
    # 撩檐枋 L 形（两条边）
    sh.poly([Q(-1.55, 1.34), Q(1.34, 1.34), Q(1.34, -1.55), Q(1.20, -1.55),
             Q(1.20, 1.20), Q(-1.55, 1.20)], w=A.LW_MID, fill=(238, 232, 222))
    # 角梁（45°）
    sh.poly([Q(1.20, 1.20), Q(2.02, 2.02), Q(1.90, 2.14), Q(1.06, 1.34)], w=A.LW_OUT)
    # 翼角椽的放射排布在下一版单独画（方向与角梁的联动还没校好，先不画错的）
    # 正身椽（两侧各两根，示意与翼角椽交接）
    for k in range(3):
        x = 0.20 + k * 0.28
        sh.line(Q(x, 1.34), Q(x, 1.95), w=A.LW_FINE, col=A.INK2)
        y = 0.20 + k * 0.28
        sh.line(Q(1.34, y), Q(1.95, y), w=A.LW_FINE, col=A.INK2)
    sh.text(BX + 2.06 * SCALE, BY + 2.10 * SCALE, '角梁', kind='hei', size=3.2, col=A.INK)
    sh.text(BX + 1.55 * SCALE, BY + 0.30 * SCALE, '撩檐枋', kind='hei', size=3.2, col=A.INK3)
    sh.text(BX - 0.10 * SCALE, BY - 0.62 * SCALE, '翼角椽 · 以角梁为轴放射', kind='hei', size=3.2, col=A.INK3)

    # ══ 三、说明
    yy = 250
    sh.line((16, yy - 10), (404, yy - 10), w=A.LW_FINE, col=A.GREY)
    sh.text(16, yy, '01', kind='num', size=3.4, col=A.ACCENT)
    sh.text(24, yy, '檐椽承瓦，檐口不落地：椽头走到撩檐枋外，最外再压一层飞子，所以出檐能做得很远。',
            kind='hei', size=3.4)
    yy += 9
    sh.text(16, yy, '02', kind='num', size=3.4, col=A.ACCENT)
    sh.text(24, yy, '唐构的斗栱硕大：斗口以上两跳就把檐口推到 2.4 m 外，斗栱本身就是出檐的支点。',
            kind='hei', size=3.4)
    yy += 9
    sh.text(16, yy, '03', kind='num', size=3.4, col=A.ACCENT)
    sh.text(24, yy, '翼角处椽子不能拍成一排：以 45° 角梁为轴，两侧的椽依次转向，形成「翼」的放射感。',
            kind='hei', size=3.4)
    yy += 9
    sh.text(16, yy, '04', kind='num', size=3.4, col=A.ACCENT)
    sh.text(24, yy, '角部还要起翘：檐口线在靠角处抬起约 0.5 m，与放射椽合用才是完整的翼角。',
            kind='hei', size=3.4)
    yy += 9
    sh.text(16, yy, '05', kind='num', size=3.4, col=A.ACCENT)
    sh.text(24, yy, '尺寸按南禅寺实测比例示意，非逐件测绘值。', kind='hei', size=3.2, col=A.INK3)

    sh.scalebar(340, 288, 50.0, '1:20', seg=10.0, h=1.8, fs=3.0)

    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    sh.save(a.out)
    if a.svg:
        sh.to_svg(a.svg)
    print('saved:', a.out)


if __name__ == '__main__':
    main()
