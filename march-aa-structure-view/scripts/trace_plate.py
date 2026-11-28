"""照片描线版构件图：把照片里的木构件「描」成线（轮廓取暗色木构与背景的边界）。

为什么这样：三视图要求先把 3/4 视角的照片矫正成正投影，矫正就失真；
而梁思成那批图里也有大量「按照片描线」的图版——保留一点透视，但线条是干净的。
做法：灰度 → 阈值分出「木构」 → 形态学去木纹噪点 → 取边界像素 → 放大成墨线。
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archdraw as A

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def mask_of(img, thr=100, grow=2, min_area=4000):
    """木构 = 比背景暗的大块。先模糊压掉木纹，再开运算去毛刺，最后只留大连通域。"""
    from scipy import ndimage as ndi
    g = np.asarray(img.convert('L'), dtype=np.float32)
    g = ndi.gaussian_filter(g, 2.5)
    m = g < thr
    m = ndi.binary_opening(m, structure=np.ones((2 * grow + 1, 2 * grow + 1)))
    m = ndi.binary_closing(m, structure=np.ones((5, 5)))
    lab, n = ndi.label(m)
    if n:
        areas = ndi.sum(m, lab, range(1, n + 1))
        keep = [i + 1 for i, a in enumerate(areas) if a >= min_area]
        m = np.isin(lab, keep)
    return m


def edges(m):
    e = np.zeros_like(m)
    e[1:-1, 1:-1] = (m[1:-1, 1:-1] != m[:-2, 1:-1]) | (m[1:-1, 1:-1] != m[2:, 1:-1]) | \
                    (m[1:-1, 1:-1] != m[1:-1, :-2]) | (m[1:-1, 1:-1] != m[1:-1, 2:])
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--photo', default='/tmp/sh/s2.jpg')
    ap.add_argument('--crop', default='566,38,1392,1046')
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'trace_dougong.png'))
    ap.add_argument('--thr', type=int, default=96)
    a = ap.parse_args()

    x0, y0, x1, y1 = [int(v) for v in a.crop.split(',')]
    src = Image.open(a.photo).convert('RGB').crop((x0, y0, x1, y1))
    m = mask_of(src, a.thr)
    e = edges(m)

    sh = A.Sheet(210.0, 280.0, dpi=580.0, ss=2)
    L, R = 18.0, 192.0

    # 图幅：主图占 176×150mm
    dw, dh = 176.0, 150.0
    x0m, y0m = L, 62.0
    im = Image.fromarray(np.where(e, 0, 255).astype(np.uint8)).convert('L')
    im = im.resize((int(dw * sh.k * sh.ss), int(dh * sh.k * sh.ss)), Image.LANCZOS)
    ink = Image.new('RGB', im.size, A.INK)
    paper = Image.new('RGB', im.size, A.PAPER)
    patch = Image.composite(ink, paper, im.point(lambda v: 255 if v < 128 else 0))
    sh.img.paste(patch, (int(x0m * sh.k * sh.ss), int(y0m * sh.k * sh.ss)))

    sh.text(L, 20, '柱头铺作 · 斜拱（照片描线）', 'kai', 8.4, A.INK, 'lm')
    sh.text(L, 27.4, '善化寺三圣殿 · 金 · 依实拍描摹，保留少量透视', 'hei', 3.2, A.ACCENT, 'lm')
    sh.line((L, 32), (R, 32), w=A.LW_FINE, col=A.INK3)
    sh.text(L, y0m + dh + 5, '描线：木构件外轮廓与主要分件缝；木纹已滤除', 'hei', 2.8, A.INK3, 'lm')

    out = a.out
    sh.save(out)
    print('saved', out, im.size)


if __name__ == '__main__':
    main()
