#!/usr/bin/env python3
"""正稿页面的公共装饰件：页眉、右侧构件标注、比例尺、logo、图签。

风格取自 section.py 出的剖面正稿（用户指定以它为准）：
  · 左上：大标题 + 一行副题（无照片）
  · 右侧：构件名 + 引线 + 朱红圆点，竖向推开防重叠
  · 左下：注记 + 比例尺（0—2 m）
  · 右下：march-aa + structure view + logo，再下角是比例 1:50
"""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PAPER=(250,249,246); INK=(32,36,40); INK2=(86,92,98); INK3=(158,162,166)
ACCENT=(168,62,48); LEAD=(150,120,112)
_FONT='assets/fonts/LXGWWenKai-Regular.ttf'

def F(sz):
    try: return ImageFont.truetype(_FONT, sz)
    except Exception: return ImageFont.load_default()

def header(dr, W, title, sub, x=58, y=40, ts=None, ss=None):
    ts = ts or int(1800*0.067)      # ≈120：与剖面正稿（H*0.052≈125）同量级
    ss = ss or int(1800*0.029)      # ≈52
    dr.text((x, y), title, font=F(ts), fill=INK)
    if sub: dr.text((x+4, y+ts+10), sub, font=F(ss), fill=INK2)

def callouts(sheet, dr, W, items, gap_min=64, xr=None, fs=None):
    """items: [(px,py,text)]，px/py 是引线起点（图上的锚点）。"""
    if not items: return
    items=sorted(items, key=lambda t: t[1])
    ys=[]; prev=None
    for _,py,_ in items:
        y=py if prev is None else max(py, prev+gap_min)
        ys.append(y); prev=y
    _f = F(fs or int(1800*0.0225))
    x_right = xr if xr else W - 56
    _maxw = max(dr.textlength(t, font=_f) for _,_,t in items)
    x_tail = x_right - _maxw - 18          # 引线折点（文字左端再往左 18px）
    for (px,py,txt), y in zip(items, ys):
        mid = min(max(px + 40, x_tail - 90), x_tail - 20)
        dr.line([(px,py),(mid,y)], fill=LEAD, width=2)
        dr.line([(mid,y),(x_tail,y)], fill=LEAD, width=2)
        dr.ellipse([px-6,py-6,px+6,py+6], fill=ACCENT)
        _w = dr.textlength(txt, font=_f); _h = _f.size + 14
        dr.rectangle([x_right-_w-10, y-_h/2, x_right+8, y+_h/2], fill=PAPER)
        dr.text((x_right, y), txt, font=_f, fill=INK, anchor='rm')

def scalebar(dr, x, y, k, meters=2.0, label='m', col=INK, fs=None):
    """k = 每米像素。两段黑白相间的比例尺。"""
    L=int(meters*k)
    h=10
    dr.rectangle([x,y,x+L,y+h], outline=col, width=2)
    dr.rectangle([x,y,x+L//2,y+h], fill=col)
    _f=F(fs or int(1800*0.019))
    dr.text((x, y+h+10), '0', font=_f, fill=col)
    dr.text((x+L, y+h+10), '%g %s' % (meters, label), font=_f, fill=col)

def notes(dr, x, y, lines, col=INK2, fs=None):
    _f=F(fs or int(1800*0.019))
    for i, s in enumerate(lines):
        dr.text((x, y + i*46), s, font=_f, fill=col)

def logo(sheet, dr, W, H, right=64, bottom=64, scale_text='约 1:50'):
    mk=Path('assets/brand/mark.png')
    if mk.exists():
        lg=Image.open(mk).convert('RGBA')
        lh=58; lg=lg.resize((int(lh*lg.width/lg.height), lh), Image.LANCZOS)
        sheet.paste(lg, (W-right-lg.width, H-bottom), lg)
        _nx = W-right-lg.width-16
        _t1='march-aa'; _t2='古建构造关系轴测 · structure view'
        dr.text((_nx-dr.textlength(_t1,font=F(36)), H-bottom+6), _t1, font=F(36), fill=INK)
        dr.text((_nx-dr.textlength(_t2,font=F(25)), H-bottom+50), _t2, font=F(25), fill=INK3)
    dr.text((W-right, H-bottom-64), scale_text, font=F(38), fill=INK2, anchor='ra')
