#!/usr/bin/env python3
"""单图竖版 3:4：把一张成图排成 1800×2400 的竖版页（各图各一张）。

    python scripts/make_portrait.py --src out/elev_front.png --name 正立面 --out out/page_front.png

版式：上留白 → 图（按宽度缩放、垂直居中）→ 分隔线 → 页脚（march-aa / 说明）。
"""
import argparse, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
def _trim(im,pad=8):
    W0,H0=im.size; px=im.load()
    def re(y):
        return all(px[x,y][:3]==PAPER for x in range(0,W0,4))
    def ce(x):
        return all(px[x,y][:3]==PAPER for y in range(0,H0,4))
    t=0
    while t<H0-2 and re(t): t+=1
    b=H0-1
    while b>t+2 and re(b): b-=1
    l=0
    while l<W0-2 and ce(l): l+=1
    r=W0-1
    while r>l+2 and ce(r): r-=1
    return im.crop((max(0,l-pad),max(0,t-pad),min(W0,r+pad),min(H0,b+pad)))


PAPER=(250,249,246); INK=(32,36,40); INK2=(86,92,98); INK3=(168,172,176); ACCENT=(168,62,48)
W,H=1800,2400

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--src',required=True); ap.add_argument('--out',required=True)
    ap.add_argument('--name',default=''); ap.add_argument('--note',default='')
    ap.add_argument('--title',default=''); ap.add_argument('--sub',default='')
    ap.add_argument('--photo',default=None)
    a=ap.parse_args()
    im=_trim(Image.open(a.src).convert('RGB'))
    sheet=Image.new('RGB',(W,H),PAPER); dr=ImageDraw.Draw(sheet)
    try:
        fS=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',30)
        fX=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',24)
    except Exception:
        fS=fX=ImageFont.load_default()
    # ---- 页眉：朱红竖条 + 标题 + 副题 + 横线（与 structure_plate 的正稿一致）
    try:
        fT=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',60)
        fSb=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',26)
    except Exception:
        fT=fSb=ImageFont.load_default()
    dr.rectangle([52,46,60,150], fill=ACCENT)
    dr.text((84,40),a.title or a.name,font=fT,fill=INK)
    yy=112
    for ln in (a.sub or '').split('|'):
        if ln.strip():
            dr.text((86,yy),ln.strip(),font=fSb,fill=INK2); yy+=32
    if a.photo and Path(a.photo).exists():
        ph=Image.open(a.photo).convert('RGB')
        pw=300; ph2=ph.resize((pw,int(pw*ph.height/ph.width)),Image.LANCZOS)
        sheet.paste(ph2,(W-70-pw,46))
    dr.line([(52,176),(W-52,176)], fill=(226,220,212), width=2)

    m=70
    avail_w=W-2*m
    avail_h=H-2*m-150
    top_extra=150
    sc=min(avail_w/im.width, avail_h/im.height)
    w2,h2=int(im.width*sc), int(im.height*sc)
    _y0=m+top_extra
    sheet.paste(im.resize((w2,h2), Image.LANCZOS), (m+(avail_w-w2)//2, _y0+max(0,(avail_h-top_extra-h2)//2)))
    dr.line([(m,H-132),(W-m,H-132)], fill=INK2, width=3)
    dr.text((m,H-116),a.name, font=fS, fill=INK)
    if a.note:
        dr.text((m,H-78),a.note, font=fX, fill=INK3)
    # ---- 页脚右侧 logo（与正稿一致）
    mk=Path('assets/brand/mark.png')
    if mk.exists():
        lg=Image.open(mk).convert('RGBA')
        lh=64; lg=lg.resize((int(lh*lg.width/lg.height),lh),Image.LANCZOS)
        sheet.paste(lg,(W-m-lg.width,H-124),lg)
        _nx=W-m-lg.width-18
        _t1='march-aa'; _t2='古建构造关系轴测 · structure view'
        dr.text((_nx-dr.textlength(_t1,font=fS),H-122),_t1,font=fS,fill=INK)
        dr.text((_nx-dr.textlength(_t2,font=fX),H-86),_t2,font=fX,fill=INK3)
    sheet.save(a.out); print('saved',a.out,sheet.size)

if __name__=='__main__': main()
