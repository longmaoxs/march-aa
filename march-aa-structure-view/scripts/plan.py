#!/usr/bin/env python3
"""结构平面图：水平剖切 + 轴网 + 尺寸链 + 斗栱落点 + 剖切符号 + 数据条。

    python scripts/plan.py --json assets/samples/nanchansi.json --out out/plan.png --at 1.1

与普通建筑平面的区别（这张图存在的理由）：
  · 柱（结构，实心）与墙（围护，细双线）分开表达
  · 每朵斗栱的落点与类型（转角 / 柱头 / 补间）标出来 —— 「三间十二朵、无补间」一眼可见
  · 面阔 / 进深的尺寸链直接挂轴网
  · 剖切符号 A-A 与 section.py 出的横剖对位
"""
import argparse, json, math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent))
import structure_plate as SP

PAPER=(250,249,246); INK=(32,36,40); INK2=(86,92,98); INK3=(150,156,162)
ACCENT=(168,62,48); FLOOR=(240,236,227); CUT=(30,34,38)
COLFILL=(70,76,82)


def _dash(dr, pts, col, w=2, on=10, off=7):
    for i in range(len(pts)-1):
        (x0,y0),(x1,y1)=pts[i],pts[i+1]
        L=math.hypot(x1-x0,y1-y0); n=max(1,int(L/(on+off)))
        for j in range(n+1):
            t0=j*(on+off)/L; t1=min(1.0,(j*(on+off)+on)/L)
            if t0>1: break
            dr.line([(x0+(x1-x0)*t0,y0+(y1-y0)*t0),(x0+(x1-x0)*t1,y0+(y1-y0)*t1)], fill=col, width=w)


def _seg_at(quad,H):
    out=[]; n=len(quad)
    for i in range(n):
        a,b=quad[i],quad[(i+1)%n]
        da,db=a[2]-H,b[2]-H
        if abs(da)<=1e-9: out.append(a)
        if da*db<0:
            t=da/(da-db); out.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,H))
    u=[]
    for p in out:
        if not any(abs(p[0]-q[0])<1e-6 and abs(p[1]-q[1])<1e-6 for q in u): u.append(p)
    return u[:2]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--json',required=True); ap.add_argument('--out',required=True)
    ap.add_argument('--at',type=float,default=1.1); ap.add_argument('--px',type=float,default=150.0)
    ap.add_argument('--no-header',action='store_true',help='不画标题/图例/数据行（拼版用）')
    ap.add_argument('--sheet',action='store_true',help='出 1800×2400 正稿页')
    ap.add_argument('--title',default=''); ap.add_argument('--sub',default='')
    a=ap.parse_args()

    job=json.load(open(a.json,encoding='utf-8')); p=dict(job.get('params') or {})
    model=SP.build_model(dict(job,pick=None))
    faces=model['faces']
    ph=float(p.get('plat_h',1.0)); H=ph+a.at

    # 柱位与斗栱位（用 instances 的中心）
    inst=SP.instances(faces)
    def centres(name):
        out=[]
        for g in inst.get(name,[]) or []:
            xs=[q[0] for i in g for q in SP._fs(faces[i])[0]]
            ys=[q[1] for i in g for q in SP._fs(faces[i])[0]]
            out.append((sum(xs)/len(xs), sum(ys)/len(ys)))
        return out
    cols=centres('柱身'); brk=centres('斗拱')
    if cols:
        _hw=max(abs(c[0]) for c in cols); _hd=max(abs(c[1]) for c in cols)
        # 轴网只取外圈（檐柱）轴线：减柱金柱、山面中柱不进尺寸链
        cols=[c for c in cols if abs(abs(c[0])-_hw)<0.35 or abs(abs(c[1])-_hd)<0.35]

    xs=[q[0] for f in faces for q in SP._fs(f)[0]]
    ys=[q[1] for f in faces for q in SP._fs(f)[0]]
    bx0,bx1,by0,by1=min(xs),max(xs),min(ys),max(ys)
    m=1.6
    x0,x1,y0,y1=bx0-m,bx1+m,by0-m,by1+m
    if a.sheet:
        k=min((1800-52-228)/(x1-x0), (2400-320-300)/(y1-y0))
    else:
        k=a.px
    W=int((x1-x0)*k); Hh=int((y1-y0)*k)
    if a.sheet:
        W,Hh=1800,2400
    if a.sheet:
        top=250; bot=0
        sheet=Image.new('RGB',(W,Hh),PAPER); dr=ImageDraw.Draw(sheet)
    else:
        top=118; bot=250
        sheet=Image.new('RGB',(W,Hh+top+bot),PAPER); dr=ImageDraw.Draw(sheet)
    def P(x,y): return (k*(x-x0), top+k*(y1-y))

    fT=None; fS=None
    for fp,sz in (('assets/fonts/LXGWWenKai-Regular.ttf',0),):
        try:
            fT=ImageFont.truetype(fp,46); fS=ImageFont.truetype(fp,26); fXS=ImageFont.truetype(fp,22)
        except Exception:
            fT=ImageFont.load_default(); fS=fT; fXS=fT
    if fT is None:
        fT=ImageFont.load_default(); fS=fT; fXS=fT

    # 台基（H 以下）淡填
    for f in faces:
        quad,kind,meta=SP._fs(f)
        if quad and max(q[2] for q in quad)<=H+1e-9:
            dr.polygon([P(q[0],q[1]) for q in quad], fill=FLOOR)
    # 剖到的墙（细双线：用 4px 中空）
    for f in faces:
        quad,kind,meta=SP._fs(f)
        if not quad or meta.get('part') not in ('墙体','门窗'): continue
        zs=[q[2] for q in quad]
        if min(zs)<=H<max(zs):
            s=_seg_at(quad,H)
            if len(s)==2:
                dr.line([P(s[0][0],s[0][1]),P(s[1][0],s[1][1])], fill=INK, width=max(5,int(0.05*k)))
    # 柱：实心圆
    r=max(6,int(0.13*k))
    for (cx,cy) in cols:
        px,py=P(cx,cy); dr.ellipse([px-r,py-r,px+r,py+r], fill=COLFILL)
    # 轴网（点划线）+ 尺寸链
    def _cl(v, tol=0.06):
        out=[]
        for t in sorted(v):
            if not out or abs(t-out[-1])>tol: out.append(t)
            else: out[-1]=(out[-1]+t)/2.0
        return [round(t,2) for t in out]
    ax_x=_cl([cx for cx,cy in cols]); ax_y=_cl([cy for cx,cy in cols])
    for cx in ax_x:
        _dash(dr,[P(cx,by0-0.5),P(cx,by1+0.5)],(206,200,192),1,on=16,off=10)
    for cy in ax_y:
        _dash(dr,[P(bx0-0.5,cy),P(bx1+0.5,cy)],(206,200,192),1,on=16,off=10)
    # 尺寸链（上方：面阔；右侧：进深）
    dz=1.6
    yl=by0-dz
    dr.line([P(ax_x[0],yl),P(ax_x[-1],yl)],fill=INK2,width=2)
    for cx in ax_x:
        dr.line([P(cx,yl-0.16),P(cx,yl+0.16)],fill=INK2,width=2)
    for i in range(len(ax_x)-1):
        mid=(ax_x[i]+ax_x[i+1])/2; val=ax_x[i+1]-ax_x[i]
        dr.text((P(mid,yl)[0]-34,P(ax_x[0],yl)[1]-52),'%.2f'%val,font=fS,fill=INK2)
    xr=bx1+dz
    dr.line([P(xr,ax_y[0]),P(xr,ax_y[-1])],fill=INK2,width=2)
    for cy in ax_y:
        dr.line([P(xr-0.16,cy),P(xr+0.16,cy)],fill=INK2,width=2)
    for i in range(len(ax_y)-1):
        mid=(ax_y[i]+ax_y[i+1])/2; val=ax_y[i+1]-ax_y[i]
        dr.text((P(xr,mid)[0]+16,P(xr,mid)[1]-14),'%.2f'%val,font=fS,fill=INK2)
    # 斗栱落点：方点 + 转角/柱头标记
    s2=max(6,int(0.155*k))
    for (cx,cy) in brk:
        px,py=P(cx,cy)
        corner = abs(abs(cx)-max(abs(c) for c,_ in brk))<1e-6 and abs(abs(cy)-max(abs(c) for _,c in brk))<1e-6
        col=ACCENT if corner else (60,64,70)
        dr.rectangle([px-s2,py-s2,px+s2,py+s2], fill=PAPER, outline=col, width=4 if corner else 3)
    # 剖切符号 A-A（沿 y=0）
    for xx in (bx0-0.9, bx1+0.9):
        px,py=P(xx,0.0)
        dr.line([(px,py),(px,py+46)],fill=ACCENT,width=4)
        dr.polygon([(px-9,py+46),(px+9,py+46),(px,py+30)],fill=ACCENT)
        dr.text((px-12,py+52),'A',font=fS,fill=ACCENT)
    dr.line([P(bx0-0.9,0.0),P(bx1+0.9,0.0)],fill=(214,170,164),width=2)

    # 角檐口虚线
    rf=[SP._fs(f)[0] for f in faces if SP._fs(f)[2].get('part') in ('屋面','歇山屋面','四坡屋面')]
    if rf:
        ex0=min(q[0] for sp in rf for q in sp); ex1=max(q[0] for sp in rf for q in sp)
        ey0=min(q[1] for sp in rf for q in sp); ey1=max(q[1] for sp in rf for q in sp)
        _dash(dr,[P(ex0,ey0),P(ex1,ey0),P(ex1,ey1),P(ex0,ey1),P(ex0,ey0)],INK3,2,on=14,off=9)

    # 标题 / 图例 / 数据条
    if not a.no_header and not a.sheet:
        dr.text((40,26),'%s　结构平面' % (job.get('title','')), font=fT, fill=INK)
    if not a.sheet:
        if True:
            pass   # sheet 模式下这行由页脚 notes 统一给，不在这里重复
    gy=Hh+top+16
    if a.sheet:
        import pagekit as PK
        PK.header(dr,W,a.title or job.get('title',''),a.sub)
        _items=[]
        if cols:
            _c=max(cols,key=lambda t:-(t[0]-t[1]))
            _items.append((*P(*_c),'柱'))
        if brk:
            _b=max(brk,key=lambda t:-(abs(t[0])+abs(t[1])))
            _items.append((*P(*_b),'转角'))
            _mx=max(abs(c[0]) for c in brk)
            _row=[q for q in brk if abs(abs(q[0])-_mx)<1e-6]
            if len(_row)>1: _items.append((*P(*_row[len(_row)//2]),'柱头'))
        _gi=[(q[0],q[1]) for f in faces for q in (SP._fs(f)[0] or []) if SP._fs(f)[2].get('part')=='台基']
        if _gi: _items.append((*P(*max(_gi,key=lambda t:t[1])),'台基'))
        PK.callouts(sheet,dr,W,_items,gap_min=78,xr=W-34)
        PK.scalebar(dr,52,2400-215,k,2.0)
        PK.notes(dr,52,2400-352,['单位 m','剖切标高 %.2f m（台基顶 + %.2f m）'%(H,a.at)])
        PK.logo(sheet,dr,W,2400,bottom=96)
        sheet.save(a.out); print('saved',a.out,sheet.size); return
    if a.no_header:
        sheet.save(a.out); print('saved',a.out,sheet.size); return
    dr.text((40,gy),'实心圆＝柱（结构）　细线＝墙（围护）　方框＝斗栱落点（朱色＝转角）　虚线＝檐口投影　A—A＝横剖位置',
            font=fXS, fill=INK2)
    counts=model.get('counts') or {}
    nb=len(brk); ncz=sum(1 for cx,cy in brk if abs(abs(cx)-max(abs(c) for c,_ in brk))<1e-6 and abs(abs(cy)-max(abs(c) for _,c in brk))<1e-6)
    line2='斗栱 %d 朵（转角 %d · 柱头 %d · 补间 %d）　柱 %d 根　面阔 %.2f m　进深 %.2f m' % (
        nb, ncz, nb-ncz, 0, len(cols), ax_x[-1]-ax_x[0], ax_y[-1]-ax_y[0])
    dr.text((40,gy+34),line2,font=fXS,fill=INK2)
    _H=float(p.get('col_h',4.0)); _bh=float(p.get('bracket_h',0.4))*_H
    _ex=float(p.get('eave_out',0.2))*float(p.get('bays',3))*float(p.get('bay',4.0))
    line3='柱高 %.2f m　斗栱高 %.2f m（%.1f%% 柱高）　出檐 %.2f m　台基 %.2f m' % (_H,_bh,100*_bh/_H,_ex,ph)
    dr.text((40,gy+68),line3,font=fXS,fill=INK2)
    sheet.save(a.out); print('saved',a.out,sheet.size)


if __name__=='__main__': main()
