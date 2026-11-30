#!/usr/bin/env python3
"""竖版 3:4 图版：把正立面 / 侧立面 / 平面三张正投影图排到一张竖版上。

    python scripts/make_sheet_v4x3.py --json assets/samples/nanchansi.json --out out/sheet.png

版式（1800×2400，即"竖版 4:3"）：上 正立面、中 侧立面、下 平面，
每幅下方一条图名，页脚图签。各图自动按纸色裁到内容框再等比缩放。
"""
import argparse, json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent))

PAPER=(250,249,246); INK=(32,36,40); INK2=(86,92,98); INK3=(168,172,176); ACCENT=(168,62,48)
W,H=1800,2400


def trim(im, pad=6):
    """按纸色裁掉四周空白。"""
    w,h=im.size
    px=im.load()
    def row_empty(y):
        for x in range(0,w,4):
            if px[x,y][:3]!=(PAPER[0],PAPER[1],PAPER[2]): return False
        return True
    def col_empty(x):
        for y in range(0,h,4):
            if px[x,y][:3]!=(PAPER[0],PAPER[1],PAPER[2]): return False
        return True
    t=0
    while t<h-2 and row_empty(t): t+=1
    b=h-1
    while b>t+2 and row_empty(b): b-=1
    l=0
    while l<w-2 and col_empty(l): l+=1
    r=w-1
    while r>l+2 and col_empty(r): r-=1
    return im.crop((max(0,l-pad),max(0,t-pad),min(w,r+pad),min(h,b+pad)))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--json',required=True); ap.add_argument('--out',required=True)
    a=ap.parse_args()
    job=json.load(open(a.json,encoding='utf-8'))
    base=Path(a.out).parent
    files=[('正立面','out/_sh_front.png'),('侧立面','out/_sh_side.png'),('结构平面','out/_sh_plan.png')]
    imgs=[]
    for name,fp in files:
        p=Path(fp)
        if not p.exists():
            raise SystemExit('缺图：%s（先跑 elevation.py / plan.py）'%fp)
        imgs.append((name, trim(Image.open(p).convert('RGB'))))

    sheet=Image.new('RGB',(W,H),PAPER); dr=ImageDraw.Draw(sheet)
    try:
        fT=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',54)
        fS=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',28)
        fX=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',24)
    except Exception:
        fT=fS=fX=ImageFont.load_default()

    m=90; top=132
    dr.text((m,52),'%s' % job.get('title',''), font=fT, fill=INK)
    dr.text((m,110),'正立面 · 侧立面 · 结构平面　（同一比例，单位 m）', font=fX, fill=INK2)

    band=(H-top-m-110)//3
    y=top
    for name,im in imgs:
        avail_w=W-2*m; avail_h=band-64
        sc=min(avail_w/im.width, avail_h/im.height)
        w2,h2=int(im.width*sc), int(im.height*sc)
        sheet.paste(im.resize((w2,h2), Image.LANCZOS), (m+(avail_w-w2)//2, y+20))
        dr.text((m, y+h2+18), name, font=fS, fill=ACCENT)
        dr.line([(m,y+h2+62),(W-m,y+h2+62)], fill=(226,220,212), width=2)
        y+=band
    # 图签
    dr.line([(m,H-118),(W-m,H-118)], fill=INK2, width=3)
    dr.text((m,H-100),'march-aa　古建构造关系轴测', font=fX, fill=INK2)
    _r='材分° 16.5 mm · 11.61 × 9.90 m'
    dr.text((W-m-dr.textlength(_r,font=fX),H-100),_r, font=fX, fill=INK3)
    sheet.save(a.out); print('saved',a.out,sheet.size)


if __name__=='__main__': main()
