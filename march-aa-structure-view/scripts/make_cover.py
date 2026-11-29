#!/usr/bin/env python3
"""make_cover.py —— 按「拆开」封面规范出小红书首图（1080×1440）。

规范见 references/cover-style.md。一条命令出图：

    python3 scripts/make_cover.py --json assets/samples/sansheng.json \
        --title 拆开 --line "一座 900 年的木构" \
        --sub "善化寺三圣殿 · 金 · 山西大同" --out out/cover_sansheng.jpg

加 --opaque 同时出实心版（*_opaque.jpg）。加 --crop x0,y0,x1,y1 局部取景。
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import structure_plate as SP  # noqa: E402

# ── 规范常量（改这里就是改风格，别在调用处硬写） ────────────────────────
W, H = 1080, 1440
PAPER = (250, 249, 246)
INK = (26, 26, 26)
ACCENT = (150, 40, 32)
MARGIN = 60
GAP = 64

TITLE_PX = 206          # 「拆开」
LINE_PX = 94            # 「一座 900 年的木构」
SUB_PX = 44             # 「善化寺三圣殿 · 金 · 山西大同」
TITLE_DY = 236          # 副行相对标题顶的偏移
SUB_DY = 372

C, S, ZK = 0.866, 0.500, 0.950  # 视角与正稿完全一致：颜色/密度才能一致
ROOF_ALPHA = 1.0          # 与正稿一致：不额外压深
GREY_ROOF = (205, 199, 190)
SCREEN_FILL = (228, 222, 210)

FONT_CANDIDATES = [
    os.path.join(ROOT, 'assets/fonts/LXGWWenKai-Regular.ttf'),
    os.path.expanduser('~/Library/Fonts/LXGWWenKai-Regular.ttf'),
    '/System/Library/Fonts/Supplemental/Songti.ttc',
    '/System/Library/Fonts/PingFang.ttc',
]


def font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    raise SystemExit('找不到字体，先跑 scripts/fetch_font.py')


def build_model(job: dict) -> dict:
    SP.ROOF_LINES = True       # 与正稿一致：保留瓦垄细线，屋面才不是一块平红
    SP.ROOF_ALPHA = ROOF_ALPHA
    return SP.BUILDERS[job['family']](job.get('params', {}))


def _opaque(model: dict) -> dict:
    """实心版：全不透明；accent 必须改判 mass（否则走 ACCENT 硬编码朱红）。"""
    def conv(f):
        pts, kind = f[0], f[1]
        meta = dict(f[2]) if len(f) > 2 else {}
        meta['alpha'] = 255
        if kind == 'accent':
            kind = 'mass'
            meta['fill'] = GREY_ROOF
        elif kind == 'screen':
            meta['fill'] = SCREEN_FILL
        return (pts, kind, meta)
    return dict(model, faces=[conv(f) for f in model['faces']])


def render_subject(model: dict, crop=None) -> Image.Image:
    """深墨线稿主体图：以纸色为白点做 gamma 2.2，再按 bbox 裁边。"""
    Wr, Hr = 2400, 1800
    cv = SP.Canvas(Wr, Hr)
    ts = SP._ts(Wr, Hr)
    mx = my = int(MARGIN * ts)
    x0, x1, y0, y1 = mx, Wr - mx, my, Hr - my

    umin, vmin, umax, vmax = SP._uv_bbox(model, ZK, C, S)
    bw, bh = max(1e-6, umax - umin), max(1e-6, vmax - vmin)
    k = min((x1 - x0) / bw, (y1 - y0) / bh)
    ox = x0 - k * umin + ((x1 - x0) - k * bw) * 0.5
    oy = y0 - k * vmin + ((y1 - y0) - k * bh) * 0.5 - max(0.0, ((y1 - y0) - k * bh) * 0.28)

    SP.draw_model(cv, model, SP.Axo(k=k, zk=ZK, ox=ox, oy=oy, c=C, s=S))

    img = cv.img.resize((Wr, Hr), Image.LANCZOS).convert('RGB')
    paper = np.array(PAPER, dtype=np.float32)
    a = np.asarray(img, dtype=np.float32) / paper
    img = Image.fromarray((np.clip(a, 0, 1) ** 1.0 * paper).astype(np.uint8))

    arr = np.asarray(img)
    mask = (np.abs(arr.astype(int) - np.array(PAPER)).sum(axis=2) > 12)
    ys, xs = np.where(mask)
    img = img.crop((xs.min() - 8, ys.min() - 8, xs.max() + 8, ys.max() + 8))
    if crop:
        img = img.crop(crop)
    return img


def compose(subj: Image.Image, title: str, line: str, sub: str) -> Image.Image:
    tw = W - 2 * MARGIN
    th = int(subj.height * tw / subj.width)
    pic = subj.resize((tw, th), Image.LANCZOS)

    top = MARGIN
    if top + th + GAP + LINE_PX > H:          # 图太高就让字先保住底线
        th = H - top - GAP - TITLE_PX - SUB_DY
        tw = int(subj.width * th / subj.height)
        pic = subj.resize((tw, th), Image.LANCZOS)

    im = Image.new('RGB', (W, H), PAPER)
    d = ImageDraw.Draw(im)
    im.paste(pic, ((W - tw) // 2, top))

    y = top + th + GAP
    d.text((MARGIN, y), title, font=font(TITLE_PX), fill=INK)
    d.text((MARGIN + 4, y + TITLE_DY), line, font=font(LINE_PX), fill=INK)
    d.text((MARGIN + 6, y + SUB_DY), sub, font=font(SUB_PX), fill=ACCENT)

    # logo：与爆炸图/剖面同一套（右下角，图标贴右边界，文字在其左侧）
    try:
        mk = Image.open(os.path.join(ROOT, 'assets/brand/mark.png')).convert('RGBA')
        seal = 74
        mk = mk.resize((seal, seal), Image.LANCZOS)
        R = W - MARGIN
        lg_y = H - MARGIN - seal
        im.paste(mk, (R - seal, lg_y), mk)
        d.text((R - seal - 18, lg_y + seal // 2 - 16), 'march-aa',
               font=font(30), fill=INK, anchor='rm')
        d.text((R - seal - 18, lg_y + seal // 2 + 18),
               '古建构造关系轴测 · structure view', font=font(20), fill=(150, 146, 140),
               anchor='rm')
    except Exception as e:
        print('logo skipped:', e)
    return im


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', required=True, help='assets/samples/*.json')
    ap.add_argument('--title', default='拆开')
    ap.add_argument('--line', default='', help='带数字的第二行')
    ap.add_argument('--sub', default='', help='地点 · 朝代 · 城市')
    ap.add_argument('--out', required=True)
    ap.add_argument('--theme', default=None, help='配色主题（assets/themes/*.json）')
    ap.add_argument('--opaque', action='store_true', help='同时出实心版')
    ap.add_argument('--crop', default='', help='x0,y0,x1,y1 局部取景（源图像素）')
    args = ap.parse_args()

    job = json.load(open(args.json, encoding='utf-8'))
    SP.load_theme(SP.theme_path(getattr(args, 'theme', None) or job.get('theme', 'default')))
    _cv = job.get('cover') or {}          # 样本自带封面文案，省得每次手打
    line = args.line or _cv.get('line') or f'{job.get("title", "")}'
    if not args.sub:
        args.sub = _cv.get('sub', '')
    if args.title == '拆开' and _cv.get('title'):
        args.title = _cv['title']
    crop = tuple(int(v) for v in args.crop.split(',')) if args.crop else None

    base = build_model(job)
    subj = render_subject(base, crop=crop)

    out = args.out
    os.makedirs(os.path.dirname(os.path.abspath(out)) or '.', exist_ok=True)
    compose(subj, args.title, line, args.sub).save(out, quality=93)
    print(out)

    if args.opaque:
        subj2 = render_subject(_opaque(base), crop=crop)
        out2 = out.replace('.jpg', '_opaque.jpg')
        compose(subj2, args.title, line, args.sub).save(out2, quality=93)
        print(out2)


if __name__ == '__main__':
    main()
