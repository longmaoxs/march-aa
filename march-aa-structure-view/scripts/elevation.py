#!/usr/bin/env python3
"""立面图：正投影正立面 / 侧立面（不剖切，看外轮廓与门窗斗栱）。

    python scripts/elevation.py --json assets/samples/nanchansi.json --out out/elev.png --view front
        --view front   正立面（向 −y 看）
        --view side    侧立面（向 −x 看，图上从左往右 = +y）

画法：按视线方向做画家算法（远的先画），面填浅色、描墨线；
屋面只描轮廓不填（否则整片糊掉），台基/墙/门窗/斗栱按层填色。
"""
import argparse, json, math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent))
import structure_plate as SP

PAPER=(250,249,246); INK=(32,36,40); INK2=(86,92,98); INK3=(158,162,166); ACCENT=(168,62,48)
FILL={'body':(232,224,208),'mass':(224,214,196),'screen':(243,238,228),
      'accent':(228,206,198),'fill':(238,233,223)}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--json',required=True); ap.add_argument('--out',required=True)
    ap.add_argument('--view',default='front',choices=['front','side'])
    ap.add_argument('--px',type=float,default=130.0)
    ap.add_argument('--only',default=None,help='只画某个 part，看隔离图')
    ap.add_argument('--no-header',action='store_true',help='不画图名/注记（拼版用）')
    ap.add_argument('--note',default='',help='图下方大字说明，用 | 分段')
    ap.add_argument('--head',default='',help='图下方大字标题')
    ap.add_argument('--show-gold',action='store_true',help='用虚线标出殿内 4 根金柱的位置（墙后）')
    ap.add_argument('--sheet',action='store_true',help='出 1800×2400 正稿页（照剖面图的版式）')
    ap.add_argument('--title',default=''); ap.add_argument('--sub',default='')
    a=ap.parse_args()
    job=json.load(open(a.json,encoding='utf-8')); p=dict(job.get('params') or {})
    model=SP.build_model(dict(job,pick=None)); faces=model['faces']
    if a.only:
        faces=[f for f in faces if SP._fs(f)[2].get('part')==a.only]

    if a.view=='front':
        def PU(q): return q[0]
        def PV(q): return -q[2]
        def PD(q): return -q[1]      # 正立面看 +y 面（门窗所在的主立面）：y 越大越近
    else:
        def PU(q): return q[1]
        def PV(q): return -q[2]
        def PD(q): return q[0]

    us=[]; vs=[]
    for f in faces:
        q,_,_=SP._fs(f)
        if not q: continue
        for pt in q:
            us.append(PU(pt)); vs.append(PV(pt))
    u0,u1=min(us),max(us); v0,v1=min(vs),max(vs)
    if a.sheet:
        k=min((1800-28-212)/(u1-u0), (2400-296-322)/(v1-v0))
        x0,x1=u0-0.15,u1+0.15; y0,y1=v0-0.6,v1+0.5
        W,Hh2=1800,2400
        _ch=k*(v1-v0)
        top=max(215, int((Hh2-_ch)/2 + 10))
        sheet=Image.new('RGB',(W,Hh2),PAPER); dr=ImageDraw.Draw(sheet)
        import pagekit as PK
        def P(u,v): return (k*(u-x0), top+k*(v-v0))
        _parts={}
        _ROOF0=('屋面','歇山屋面','四坡屋面','正脊')
        _ord=sorted(faces, key=lambda f:(SP._fs(f)[2].get('part') in _ROOF0,
                                          -max(PD(pt) for pt in SP._fs(f)[0])))
        for f in _ord:
            q,kind,meta=SP._fs(f)
            if not q: continue
            partn=meta.get('part')
            poly=[P(PU(pt),PV(pt)) for pt in q]
            if partn in _ROOF0:
                dr.polygon(poly, fill=FILL['accent'])
            else:
                dr.polygon(poly, fill=FILL.get(kind,(238,233,223)))
            if partn=='台基':
                _a=0.0
                for i in range(len(q)):
                    x1_,y1_=q[i][0],q[i][2]; x2_,y2_=q[(i+1)%len(q)][0],q[(i+1)%len(q)][2]
                    _a+=x1_*y2_-x2_*y1_
                if abs(_a)*0.5 < 1.2: continue
            w=2 if partn in _ROOF0 else 1
            dr.line(poly+[poly[0]], fill=INK, width=w)
            # 记录每 part 的代表点（最靠右、竖向居中）
            _us=[PU(pt) for pt in q]; _vs=[PV(pt) for pt in q]
            if partn:
                _pt=(max(_us), (max(_vs)+min(_vs))/2)
                _cur=_parts.get(partn)
                if _cur is None or _pt[0]>_cur[0]: _parts[partn]=_pt
        if a.show_gold:
            # 4 根金柱在进深 y=±3.26、面阔 x=±9.75，正投影里被前檐墙挡死 —— 用虚线标位并说明
            _pj = job.get('params') or {}
            _ph = float(_pj.get('plat_h', 1.5)); _ch = float(_pj.get('col_h', 5.2))
            _z0, _z1 = _ph, _ph + _ch
            _hw = float(_pj.get('bays', 5)) * float(_pj.get('bay', 6.5)) / 2.0
            _gx = _hw - float(_pj.get('bay', 6.5))
            for _u in (-_gx, _gx):
                _a = P(_u, -_z0); _b2 = P(_u, -_z1)
                _yy = int(_a[1])
                while _yy < int(_b2[1]):
                    dr.line([(_a[0], _yy), (_a[0], min(_yy + 16, int(_b2[1])))], fill=ACCENT, width=3)
                    _yy += 30
            _gc = P(_gx, -(_z0 + _z1) / 2)
            dr.text((_gc[0] + 10, _gc[1] - 96), '金柱×4（墙后）', font=PK.F(30), fill=ACCENT)
        PK.header(dr, W, a.title or job.get('title',''), a.sub)
        _win_txt = '门窗' if a.view == 'front' else '山墙'
        LAB=[('正脊','正脊'),('屋面','屋面'),('额枋','额枋'),('斗拱','斗栱'),
             ('柱身','柱'),('门窗',_win_txt),('台基','台基')]
        items=[]
        for pn,txt in LAB:
            if pn in _parts:
                u,v=_parts[pn]
                items.append((*P(u,v), txt))
        PK.callouts(sheet, dr, W, items, gap_min=70, xr=W-26)
        PK.scalebar(dr, 52, 2400-190, k, 2.0)
        # 图下方留白处放大字：先一句主标题，再一段说明（手机上看要够大）
        _fh, _fb = PK.F(60), PK.F(40)
        _y = 2400 - 720
        if a.head:
            dr.text((56, _y), a.head, font=_fh, fill=ACCENT)
            _y += 96
        if a.note:
            for _ln in a.note.split('|'):
                dr.text((56, _y), _ln, font=_fb, fill=INK2)
                _y += 58
        _nt = ['单位 m', '正投影；被屋面遮挡的构件不画']
        PK.notes(dr, 56, 2400 - 300, _nt)
        PK.logo(sheet, dr, W, 2400, bottom=96)
        sheet.save(a.out); print('saved',a.out,sheet.size); return
    m=0.9; k=a.px
    x0,x1=u0-2.9,u1+0.7; y0,y1=v0-(m+1.2),v1+m   # 左侧留尺寸链
    W=int((x1-x0)*k); Hh=int((y1-y0)*k)
    top=110; bot=210
    sheet=Image.new('RGB',(W,Hh+top+bot),PAPER); dr=ImageDraw.Draw(sheet)
    def P(u,v): return (k*(u-x0), top+k*(v-v0))

    _ROOF=('屋面','歇山屋面','四坡屋面','正脊')
    # 屋面必须最后画：正投影下角梁/梁架在屋面之下，若按深度排会把它们盖在屋面上，
    # 看起来像一根斜木横在瓦面上（实测就是这么读错的）。制图习惯也是屋面遮住内部构件。
    order=sorted(faces, key=lambda f: (SP._fs(f)[2].get('part') in _ROOF,
                                       -max(PD(pt) for pt in SP._fs(f)[0])))
    for f in order:
        q,kind,meta=SP._fs(f)
        if not q: continue
        part=meta.get('part')
        poly=[P(PU(pt),PV(pt)) for pt in q]
        if part in ('屋面','歇山屋面','四坡屋面','正脊'):
            dr.polygon(poly, fill=FILL['accent'], outline=None)
        elif meta.get('part') == '门窗':
            dr.polygon(poly, fill=(214,196,166), outline=None)   # 门窗：加深一档才读得出来
        else:
            dr.polygon(poly, fill=FILL.get(kind,(238,233,223)), outline=None)
    # 门窗最后单独画一遍：它与墙共面，若随普通面排序会被后画的墙盖掉（立面无门窗的根因）
    for f in order:
        q,kind,meta=SP._fs(f)
        if meta.get('part') != '门窗' or not q:
            continue
        poly=[P(PU(pt),PV(pt)) for pt in q]
        dr.polygon(poly, fill=(212,192,160), outline=(120,104,84))
    # 轮廓：只描外轮廓（同类合并效果有限，直接细描全部边）
    for f in order:
        q,kind,meta=SP._fs(f)
        if not q: continue
        poly=[P(PU(pt),PV(pt)) for pt in q]
        if meta.get('part') == '台基':
            # 台基/踏道是多个箱体，逐面描边会叠成同心矩形；只描「大面」（正立面主面），
            # 小面（踏步、侧帮）留填色不描边，这样轮廓干净又不丢台基边线
            _a=0.0
            for i in range(len(q)):
                x1_,y1_=q[i][0],q[i][2]; x2_,y2_=q[(i+1)%len(q)][0],q[(i+1)%len(q)][2]
                _a+=x1_*y2_-x2_*y1_
            if abs(_a)*0.5 < 1.2:
                continue
        w=2 if meta.get('part') in ('屋面','歇山屋面','四坡屋面','正脊') else 1
        if meta.get('part') == '门窗':
            dr.line(poly+[poly[0]], fill=(120,104,84), width=2)
            continue
        dr.line(poly+[poly[0]], fill=INK, width=w)

    # 尺寸：柱高 / 通高
    ph=float(p.get('plat_h',1.0)); colh=float(p.get('col_h',4.0))
    # 线稿（门窗棂条、瓦垄、封边等）单独在 model['lines'] 里，必须在所有面之后画，
    # 否则会被墙/台基的填充盖掉 —— 立面里"看不到门窗"就是这个原因
    for _ln in (model.get('lines') or []):
        try:
            (_p0, _p1, _col, _w), _meta = _ln
        except Exception:
            continue
        if a.only and (_meta.get('part') or '') != a.only:
            continue
        _u0, _v0 = (a.view == 'front') and (_p0[0], -_p0[2]) or (-_p0[1], -_p0[2])
        _u1, _v1 = (a.view == 'front') and (_p1[0], -_p1[2]) or (-_p1[1], -_p1[2])
        dr.line([P(_u0, _v0), P(_u1, _v1)], fill=(88, 92, 96), width=max(1, int(round(k * 0.012))))
    zmax=max(pt[2] for f in faces for pt in SP._fs(f)[0])
    def dline(u, z0, z1, text):
        px= P(u, -z0)[0]; py0=P(u,-z0)[1]; py1=P(u,-z1)[1]
        dr.line([(px,py0),(px,py1)],fill=INK2,width=2)
        for yy in (py0,py1):
            dr.line([(px-8,yy),(px+8,yy)],fill=INK2,width=2)
        dr.text((px+16,(py0+py1)/2-12),text,font=fS,fill=INK2)

    try:
        fT=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',44); fS=ImageFont.truetype('assets/fonts/LXGWWenKai-Regular.ttf',24)
    except Exception:
        fT=ImageFont.load_default(); fS=fT
    dline(u0-0.55, 0.0, ph, '台基 %.2f'%ph)
    dline(u0-1.30, ph, ph+colh, '柱高 %.2f'%colh)
    dline(u0-2.35, 0.0, zmax, '通高 %.2f'%zmax)
    if not a.no_header:
        dr.text((40,26),'%s　%s' % (job.get('title',''), '正立面' if a.view=='front' else '侧立面'), font=fT, fill=INK)
        dr.text((40,84),('向 +y 看（正面）' if a.view=='front' else '向 −x 看') + ' · 正投影 · 单位 m', font=fS, fill=INK2)
    if not a.no_header:
        dr.text((40,Hh+top+30),'面阔 %.2f m · 进深 %.2f m · 通高 %.2f m' % (
        float(p.get('bays',3))*float(p.get('bay',4.0)),
            float(p.get('depth_bays',3))*float(p.get('bayd',3.3)), zmax), font=fS, fill=INK2)
    sheet.save(a.out); print('saved',a.out,sheet.size)


if __name__=='__main__': main()
