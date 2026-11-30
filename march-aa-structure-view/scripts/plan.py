#!/usr/bin/env python3
"""平面图：把模型在标高 H 处水平切开，画正投影平面（含剖切墙线 + 台下投影 + 檐口虚线）。

    python scripts/plan.py --json assets/samples/nanchansi.json --out out/plan.png
        --at 1.1          # 剖切标高（相对台基顶，米）；默认 1.1（窗台附近）

规则：
  · 跨过 H 的面 → 取其与 z=H 的交线，画粗实线（剖到的墙、柱、门窗）
  · 完全在 H 以下的面 → 淡填 + 细描边（台基、地栿、踏道踏步）
  · 檐口投影（屋面轮廓）→ 细虚线，让平面读得出出檐
"""
import argparse, json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent))
import structure_plate as SP

PAPER=(250,249,246); INK=(32,36,40); INK2=(86,92,98); INK3=(150,156,162)
ACCENT=(168,62,48); FLOOR=(238,233,224); CUT=(30,34,38)


def _dash(dr, pts, col, w=2, on=10, off=7):
    import math
    for i in range(len(pts)-1):
        (x0,y0),(x1,y1)=pts[i],pts[i+1]
        L=math.hypot(x1-x0,y1-y0); n=max(1,int(L/(on+off)))
        for i2 in range(n+1):
            t0=i2*(on+off)/L; t1=min(1.0,(i2*(on+off)+on)/L)
            if t0>1: break
            dr.line([(x0+(x1-x0)*t0,y0+(y1-y0)*t0),(x0+(x1-x0)*t1,y0+(y1-y0)*t1)], fill=col, width=w)


def _seg_at(quad, H):
    """多边形与 z=H 的交线段（0/1/2 点）。"""
    pts=[p for p in quad]
    out=[]
    n=len(pts)
    for i in range(n):
        a,b=pts[i],pts[(i+1)%n]
        da,db=a[2]-H,b[2]-H
        if abs(da)<=1e-9: out.append(a)
        if da*db<0:
            t=da/(da-db)
            out.append((a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, H))
    # 去重
    uniq=[]
    for p in out:
        if not any(abs(p[0]-q[0])<1e-6 and abs(p[1]-q[1])<1e-6 for q in uniq):
            uniq.append(p)
    return uniq[:2]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--json', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--at', type=float, default=1.1)
    ap.add_argument('--px', type=float, default=150.0, help='每米像素')
    ap.add_argument('--margin', type=float, default=1.6, help='四周留白（米）')
    a=ap.parse_args()

    job=json.load(open(a.json, encoding='utf-8'))
    p=dict(job.get('params') or {})
    m=SP.build_model(dict(job, pick=None))
    faces=m['faces']; ph=float(p.get('plat_h',1.0)); H=ph+a.at

    xs=[q[0] for f in faces for q in SP._fs(f)[0]]
    ys=[q[1] for f in faces for q in SP._fs(f)[0]]
    x0,x1=min(xs)-a.margin, max(xs)+a.margin
    y0,y1=min(ys)-a.margin, max(ys)+a.margin
    k=a.px
    W=int((x1-x0)*k); Hh=int((y1-y0)*k)
    sheet=Image.new('RGB',(W,Hh+150),PAPER)
    dr=ImageDraw.Draw(sheet)
    def P(x,y): return (k*(x-x0), k*(y1-y))

    # 1) H 以下的面 → 淡填
    for f in faces:
        quad,kind,meta=SP._fs(f)
        if not quad: continue
        zs=[q[2] for q in quad]
        if max(zs)<=H+1e-9:
            dr.polygon([P(q[0],q[1]) for q in quad], fill=FLOOR, outline=None)
    # 2) 跨 H 的面 → 剖切粗线
    for f in faces:
        quad,kind,meta=SP._fs(f)
        if not quad: continue
        zs=[q[2] for q in quad]
        if min(zs)<=H<max(zs):
            s=_seg_at(quad,H)
            if len(s)==2:
                dr.line([P(s[0][0],s[0][1]),P(s[1][0],s[1][1])], fill=CUT, width=max(3,int(0.045*k)))
    # 3) 檐口投影：只画外轮廓虚线 + 戗脊对角线（瓦垄不画，否则成一片线网）
    rf=[SP._fs(f)[0] for f in faces if SP._fs(f)[2].get('part') in ('屋面','歇山屋面','四坡屋面')]
    if rf:
        ex0=min(q[0] for sp in rf for q in sp); ex1=max(q[0] for sp in rf for q in sp)
        ey0=min(q[1] for sp in rf for q in sp); ey1=max(q[1] for sp in rf for q in sp)
        _dash(dr,[P(ex0,ey0),P(ex1,ey0),P(ex1,ey1),P(ex0,ey1),P(ex0,ey0)],INK3,2)
        for (ax,ay) in ((ex0,ey0),(ex1,ey0),(ex1,ey1),(ex0,ey1)):
            _dash(dr,[P(ax,ay),P(0,0)],(196,190,182),2)
    # 4) 图名 / 比例尺 / 说明
    fy=Hh+26
    try: f1=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',44)
    except Exception: f1=ImageFont.load_default()
    try: f2=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',26)
    except Exception: f2=ImageFont.load_default()
    dr.text((40,fy),'%s　平面图' % job.get('title',''), font=f1, fill=INK)
    dr.text((40,fy+58),'剖切标高 %.2f m（台基顶 + %.2f m）· 向 −z 看 · 单位 m' % (H,a.at), font=f2, fill=INK2)
    dr.text((40,fy+96),'粗实线＝剖到的墙/柱/门窗　细线＝台下可见边　虚线＝檐口投影', font=f2, fill=INK3)

    sheet.save(a.out)
    print('saved', a.out, sheet.size)


if __name__=='__main__':
    main()
