"""照片→结构线稿（DoG 提棱线），出 210×280 图版。

用户要的是「把结构用线勾出来、要有立体感」——保留实拍的透视与遮挡，
只取构件的棱线，不臆造形状。
"""
import argparse, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archdraw as A

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lines(src, thr=0.075, min_px=25, g1=1.2, g2=8.0):
    g = ndi.gaussian_filter(np.asarray(src.convert('L'), dtype=np.float32), g1)
    b = ndi.gaussian_filter(g, g2)
    pos = np.clip(b - g, 0, None)
    pos /= max(1e-6, pos.max())
    m = pos > thr
    lab, n = ndi.label(m)
    if n:
        sizes = ndi.sum(m, lab, range(1, n + 1))
        m = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= min_px])
    m = ndi.binary_closing(m, np.ones((3, 3)))
    m = ndi.binary_dilation(m, np.ones((2, 2)))
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--photo', default='/tmp/sh/s2.jpg')
    ap.add_argument('--crop', default='630,64,1320,1050')
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'dougong_lines.png'))
    a = ap.parse_args()
    x0, y0, x1, y1 = [int(v) for v in a.crop.split(',')]
    src = Image.open(a.photo).convert('RGB').crop((x0, y0, x1, y1))
    m = lines(src)

    sh = A.Sheet(210.0, 280.0, dpi=580.0, ss=2)
    L, R = 18.0, 192.0
    bx0, by0, bw, bh = 16.0, 48.0, 178.0, 192.0
    k = min(bw / src.width, bh / src.height)
    ox = bx0 + (bw - src.width * k) / 2.0
    oy = by0 + (bh - src.height * k) / 2.0
    ink = np.zeros((src.height, src.width), dtype=np.uint8)
    ink[m] = 255                     # 255 = 画线处（作 paste 的 mask）
    img = Image.fromarray(ink).resize((int(src.width * k * sh.k), int(src.height * k * sh.k)), Image.LANCZOS)
    layer = Image.new('RGB', img.size, A.INK)
    sh.img.paste(layer, (int(ox * sh.k * sh.ss), int(oy * sh.k * sh.ss)), img)

    sh.text(L, 20, '柱头铺作 · 结构线', 'kai', 8.4, A.INK, 'lm')
    sh.text(L, 27.4, '善化寺三圣殿 · 金 ｜ 依实拍取棱线', 'hei', 3.2, A.ACCENT, 'lm')
    sh.line((L, 32), (R, 32), w=A.LW_FINE, col=A.INK3)
    sh.text(L, 38, '线只跟着照片上真实存在的棱走：斗的耳与欹、栱头的卷杀、昂的尖、每层之间的缝。',
            'hei', 2.9, A.INK3, 'lm')
    sh.text(L, 246, '取线方式：高斯差（DoG）取亮脊 → 去小连通域 → 2px 加粗，未做任何形状简化。',
            'hei', 2.6, A.INK3, 'lm')
    sh.text(L, 252, '因此图里保留了真实透视与遮挡——这就是这朵铺作本来的立体关系。',
            'hei', 2.6, A.INK3, 'lm')
    sh.save(a.out)
    print('saved', a.out)


if __name__ == '__main__':
    main()
