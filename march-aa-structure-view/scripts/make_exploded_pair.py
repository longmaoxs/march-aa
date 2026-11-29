#!/usr/bin/env python3
"""输出「照片 + 爆炸轴测」4:3 双联图：上 32% 原照片，下 68% 分层爆炸的主体 + 右侧 01/02/03 说明。"""
import argparse
import bisect, json, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
import structure_plate as SP

W, H = 1800, 2400          # 竖版：高宽比 4:3
TOP_MAIN = int(H * 0.35)
TOP_V2 = int(H * 0.35)
NOTE_W = int(W * 0.43)


_SC = lambda cv: cv.img.width / float(cv.w)


def zc(pts):
    return sum(p[2] for p in pts) / float(len(pts))


def shift_face(f, dz):
    quad, kind, meta = f[0], f[1], (f[2] if len(f) > 2 else {})
    return (tuple((p[0], p[1], p[2] + dz) for p in quad), kind, meta)


def shift_line(ln, dz):
    seg, col, w, key = SP._line_parts(ln)
    return (tuple((p[0], p[1], p[2] + dz) for p in seg), col, w, key)


def fit(im, bw, bh):
    r = min(bw / im.width, bh / im.height)
    return im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', required=True)
    ap.add_argument('--photo', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--theme', default=None, help='配色主题（assets/themes/*.json）')
    ap.add_argument('--layers', type=int, default=4)
    ap.add_argument('--gap', type=float, default=0.0, help='层间抬升（模型单位）；0=自动')
    ap.add_argument('--by-part', action='store_true',
                    help='A1 分部件分解：层内再按构件名拆开，一层变成几片')
    ap.add_argument('--part-gap', type=float, default=0.0,
                    help='层内分部件时的抬升（相对 gap 的比例，默认 0.55）')
    ap.add_argument('--v2', action='store_true', help='版式 v2：照片压小、左轴改刻度、去缩略图、加传力箭头与比例尺')
    a = ap.parse_args()
    job = json.load(open(a.json, encoding='utf-8'))
    SP.load_theme(SP.theme_path(getattr(a, 'theme', None) or job.get('theme', 'default')))
    global TOP
    if a.v2:
        TOP = TOP_V2
    model = SP.BUILDERS[job['family']](job.get('params', {}))

    faces = [f for f in model['faces']]
    lines = list(model['lines'])
    zs = [zc(f[0]) for f in faces]
    zmin, zmax = min(zs), max(zs)
    n = max(2, a.layers)
    step = (zmax - zmin) / n
    gap = a.gap or step * 1.35

    # 分层线优先按建筑标高切：台基顶面 / 柱顶 / 斗栱顶
    cuts = None
    if job.get('family') == 'dian' and n == 4:
        _p = job.get('params', {})
        _ph = float(_p.get('plat_h', 0.55))
        _colh = float(_p.get('col_h', 4.10))
        _eh = float(_p.get('efang_h', 0.32))
        _bh = float(_p.get('bracket_h', 0.42)) * _colh if bool(_p.get('brackets', True)) else 0.0
        _zt = _ph + _colh
        cuts = [zmin, _ph, _zt, _zt + _eh + _bh, zmax + 1e-6]

    def _band_of(z):
        # 落在切层线上的水平面（台基顶面、柱脚面）归到**下面**那一层：
        # 用 bisect_left，z 正好等于切层线时退到下一层，避免「柱网层」底下多一张平板。
        if cuts:
            i = bisect.bisect_left(cuts, z) - 1
            return max(0, min(n - 1, i))
        return min(n - 1, int((z - zmin) / step))

    # ── 构造层优先：面自带 layer（1 台基 / 2 柱网墙体 / 3 铺作额枋 / 4 梁架 / 5 屋面）
    # 只有整栋都打了 layer 才按 layer 切；否则退回按标高切
    _use_layer = bool(faces) and all(SP._fs(f)[2].get('layer') for f in faces) and n == 4
    bands = [[] for _ in range(n)]
    lbands = [[] for _ in range(n)]
    if _use_layer:
        for f in faces:
            bands[max(0, min(n - 1, int(SP._fs(f)[2]['layer']) - 1))].append(f)
        for ln in lines:
            seg, col, w, key = SP._line_parts(ln)
            lbands[_band_of(zc(seg))].append(ln)
    else:
        for f in faces:
            bands[_band_of(zc(f[0]))].append(f)
        for ln in lines:
            seg, col, w, key = SP._line_parts(ln)
            lbands[_band_of(zc(seg))].append(ln)

    # ── A1 分部件分解：每层再按 part 拆成几片，从上到下的顺序沿用"层序 + 层内标高降序"
    subs = None
    if a.by_part:
        from collections import defaultdict
        subs = []                     # [[layer_i, part, faces, lines], ...]
        for i in range(n):
            gp = defaultdict(list)
            for f in bands[i]:
                gp[SP._fs(f)[2].get('part') or '其他'].append(f)
            if not gp:
                continue
            order = sorted(gp.items(),
                           key=lambda kv: -sum(zc(f[0]) for f in kv[1]) / len(kv[1]))
            lb = defaultdict(list)
            for ln in lbands[i]:
                seg = SP._line_parts(ln)[0]
                zz = zc(seg)
                best = min(order, key=lambda kv: abs(
                    sum(zc(f[0]) for f in kv[1]) / len(kv[1]) - zz))[0]
                lb[best].append(ln)
            for pname, fs in order:
                _ln = max((SP._fs(f)[2].get('layer') or (i + 1)) for f in fs)
                subs.append([i, pname, fs, lb.get(pname, []), int(_ln)])

    notes_top_index = list(range(n))[::-1]   # 说明顺序：屋顶在上
    ex_f, ex_l = [], []
    # 四层明度阶梯：台基最浅 → 屋顶最饱和（v2 才用）
    _TINT = [1.0] * n     # 明度与正稿一致（不再做层间明度阶梯）

    # 屋面在正稿里是两层面叠出来的（0.16 的透明度叠两遍 ≈ 0.30）；
    # 爆炸图把层拆开后只剩一层，颜色会浅一截 → 按 K 提高不透明度补偿
    _ROOF_K = float(job.get('explodedRoofAlphaK', 1.10))

    def _roof_boost(f):
        q, kind, meta = SP._fs(f)
        m2 = dict(meta)
        if isinstance(m2.get('alpha'), int):
            a = m2['alpha']
            # 屋面（accent）略提、山花等砖石面（mass）略压：悬空层里 flat 色块最显重
            k = _ROOF_K if kind == 'accent' else 0.72   # 山花/砖石面在悬空层里最显重，单独压
            m2['alpha'] = max(0, min(255, int(round(a * k))))
        return (q, kind, m2)

    def _tint(f, k):
        q, kind, meta = SP._fs(f)
        m2 = dict(meta)
        fl = m2.get('fill')
        if isinstance(fl, (tuple, list)) and len(fl) == 3 and k != 1.0:
            m2['fill'] = tuple(max(0, min(255, int(c * k))) for c in fl)
        return (q, kind, m2)

    if subs:
        _pg = a.part_gap or 0.55
        dz = 0.0
        _prev_layer = -1
        sub_dz = []
        for (li, pname, fs, ls, _lno) in subs:
            dz += gap if li != _prev_layer else gap * _pg
            _prev_layer = li
            sub_dz.append(dz)
            blk = [_roof_boost(shift_face(f, dz)) for f in fs]
            ex_f += blk
            ex_l += [shift_line(ln, dz) for ln in ls]
    else:
        for i in range(n):
            dz = i * gap
            if i == n - 1:
                dz += gap * 0.75      # 屋顶与斗栱之间再多留一道缝
            _k = _TINT[i] if a.v2 else 1.0
            ex_f += [_tint(_roof_boost(shift_face(f, dz)), _k) for f in bands[i]]
            ex_l += [shift_line(ln, dz) for ln in lbands[i]]

    cv = SP.Canvas(W, H)
    ts = SP._ts(W, H)
    F = lambda s: max(11, int(round(s * ts)))
    # 上带照片
    _ph = Image.open(a.photo).convert('RGB')
    _r = max(W / _ph.width, TOP / _ph.height)
    _pc = _ph.resize((max(W, int(_ph.width * _r)), max(TOP, int(_ph.height * _r))), Image.LANCZOS)
    _x = (_pc.width - W) // 2
    _y = int((_pc.height - TOP) * 0.58)
    _band = _pc.crop((max(0, _x), max(0, _y), max(0, _x) + W, max(0, _y) + TOP)).convert('RGB')
    _S = cv.img.width / float(cv.w)
    cv.img.paste(_band.resize((int(W * _S), int(TOP * _S)), Image.LANCZOS), (0, 0))
    # 下带：爆炸主体
    model2 = dict(model, faces=ex_f, lines=ex_l, callouts=[], chain=[])
    mx, my = int(70 * ts), int(40 * ts)
    x0, x1 = mx, W - NOTE_W - int(30 * ts)
    y0, y1 = TOP + my, H - my
    umin, vmin, umax, vmax = SP._uv_bbox(model2)
    bw, bh = max(1e-6, umax - umin), max(1e-6, vmax - vmin)
    k = min((x1 - x0) / bw, (y1 - y0) / bh)
    if a.v2:
        k *= float(job.get('scaleV2', 1.0))   # 上移后底部有空白，顺手放大一点
    ox = x0 - k * umin + ((x1 - x0) - k * bw) * 0.5
    _ey = float(job.get('explodeY', 0.5)) if not a.v2 else float(job.get('explodeYv2', 0.24))
    oy = y0 - k * vmin + ((y1 - y0) - k * bh) * _ey
    ax = SP.Axo(k=k, zk=float(job.get('z_ratio', 0.95)), ox=ox, oy=oy)
    # 爆炸图的画布比结构图小，线宽是像素单位 → 不缩就会显得又粗又黑；按比例调细
    _lw = float(job.get('explodedLineW', 0.50))
    SP.draw_model(cv, model2, ax, lw=_lw)

    # ── v2：2 m 比例尺
    if a.v2:
        _sx, _sy = x0 + int(6 * ts), H - int(210 * ts)
        _L = 2.0 * k
        cv.line([(_sx, _sy), (_sx + _L, _sy)], SP.INK, 2.0)
        cv.line([(_sx, _sy - int(6 * ts)), (_sx, _sy + int(6 * ts))], SP.INK, 1.6)
        cv.line([(_sx + _L, _sy - int(6 * ts)), (_sx + _L, _sy + int(6 * ts))], SP.INK, 1.6)
        cv.text(_sx, _sy + int(20 * ts), '0', SP.font('num', F(24)), SP.INK3, anchor='lt')
        cv.text(_sx + _L, _sy + int(20 * ts), '2 m', SP.font('num', F(24)), SP.INK3, anchor='rt')

    # ── 各层编号轴（左侧竖向虚线 + 每层短引线）──────────────────
    if job.get('layerAxis', True):
        ax_x = x0 + int(18 * ts)
        px = [(p[0], p[1], p[2]) for f in ex_f for p in SP._fs(f)[0]]
        ys_all = [ax.pt(q)[1] for q in px]
        if not a.v2:
            cv.dash([(ax_x, min(ys_all) - int(10 * ts)), (ax_x, max(ys_all) + int(10 * ts))],
                    SP.INK3, 1.0, 6, 5, 190)
        cx = sum(q[0] for q in px) / float(len(px))
        cy = sum(q[1] for q in px) / float(len(px))
        _ax_items = ([(si, sub[4] - 1, sub[2]) for si, sub in enumerate(subs)]
                     if subs else [(i, i, bands[i]) for i in range(n)])
        _last_layer = None
        _last_lab_y = 10 ** 9
        for (si, li, band) in _ax_items:
            if not band:
                continue
            # 用「这一层抬升后的 z 中点」定编号高度，保证自上而下均匀，不被构件跨度带偏
            if subs:
                zc_i = sum(zc(f[0]) for f in band) / float(len(band)) + sub_dz[si]
            else:
                zc_i = zmin + (i + 0.5) * step + i * gap
            yy = ax.pt((cx, cy, zc_i))[1]
            lx = min(ax.pt(q)[0] for f in band for q in SP._fs(f)[0])
            if a.v2:
                # 只画一小段刻度，不拉贯穿引线
                cv.line([(ax_x + int(16 * ts), yy), (ax_x + int(46 * ts), yy)], SP.INK3, 1.0)
            else:
                cv.dash([(ax_x, yy), (lx - int(6 * ts), yy)], SP.INK4, 0.9, 4, 4, 170)
            _r = int(25 * ts)
            _cur = int(subs[si][4]) if subs else (li + 1)
            _newlay = (subs is not None and _cur != _last_layer)
            if subs is None or _newlay:
                cv.ellipse(ax_x, yy, _r, _r, fill=SP.PAPER, outline=SP.ACCENT_MID, lw=1.3)
                cv.text(ax_x, yy, '%02d' % (int(subs[si][4]) if subs else (li + 1)),
                        SP.font('num', F(30)), SP.ACCENT, anchor='mm')
            else:
                cv.line([(ax_x, yy), (ax_x + int(22 * ts), yy)], SP.ACCENT_MID, 1.3)
            _last_layer = _cur if subs else li
            if subs:
                _ly = min(yy, _last_lab_y - int(34 * ts))
                cv.text(ax_x + int(40 * ts), _ly, subs[si][1], SP.font('hei', F(27)),
                        SP.INK2, anchor='lm')
                _last_lab_y = _ly

    # ── 右栏：标题 + 四条（每条自带多行说明）+ 结语 + logo ──────
    f_era = SP.font('kai', F(104))
    f_sub = SP.font('hei', F(44))
    f_no = SP.font('num', F(46))
    f_hd = SP.font('hei', F(50))
    f_note = SP.font('hei', F(35))
    f_body2 = SP.font('hei', F(38) if a.v2 else F(35))
    LH2 = int(52 * ts)
    f_sig = SP.font('num', F(38))
    f_sig2 = SP.font('hei', F(27))

    nx = W - NOTE_W + int(38 * ts)
    nw = NOTE_W - int(124 * ts)  # 整栏右移后，右侧仍留白
    p_ = job.get('params', {})
    comp = p_.get('components') or {}
    roof_name = {'wudian': '庑殿（四阿）', 'xieshan': '歇山', 'yingshan': '悬山',
                 'barrel': '卷棚', 'luding': '盝顶'}.get(p_.get('style'), '厅堂')
    eaves = int(p_.get('eaves', 1))
    bays, bayw = int(p_.get('bays', 3)), float(p_.get('bay', 4.0))
    dbays, dbayw = int(p_.get('depth_bays', 3)), float(p_.get('bayd', 3.6))
    base_name = {'plain': '素台基', 'xumizuo': '须弥座'}.get(comp.get('platform_base'), '素台基')
    win_name = {'zhiling': '直棂窗', 'jian': '槛窗', 'zhizhai': '支摘窗',
                'lou': '漏窗'}.get(comp.get('window'), '直棂窗')
    brk_name = {'jixin': '计心造', 'touxin': '偷心造',
                'yidou3sheng': '一斗三升', 'xiegong': '斜拱'}.get(comp.get('bracket'), '计心造')
    col_base = {'fupen': '覆盆式', 'lianban': '莲瓣式', 'drum': '鼓镜式',
                'xumizuo': '须弥座式', 'plain': '素覆盆'}.get(comp.get('column_base'), '覆盆式')
    shaft = {'round': '圆柱', 'octagon': '八角柱', 'square': '方柱', 'suo': '梭柱'}.get(
        comp.get('column_shaft'), '圆柱')

    era = job.get('eraNote') or (job.get('title') or '').replace('·', '').strip()
    notes = job.get('explodeNotes') or [
        ('04', '屋顶 · 屋面',
         ['%s，%s檐。檩上钉椽、椽上铺瓦，瓦垄顺坡而下。'
          % (roof_name, '重' if eaves >= 2 else '单'),
          '屋面最重，荷载由梁架与斗拱接住。']),
        ('03', '斗拱 · 额枋',
         ['%s：柱头上层层叠斗、逐跳出跳。' % brk_name,
          '出跳越远、等级越高；荷载在此收拢，再交给柱子。']),
        ('02', '柱网 · 墙体',
         ['%s落在%s柱础上，柱间以额枋相连。' % (shaft, col_base),
          '%s开在当心间与梢间；柱承重，墙只围护。' % win_name]),
        ('01', '台基 · 踏道',
         ['%s把殿抬离地面，%d 级踏道自下而上。' % (base_name, int(p_.get('plat_steps', 5))),
          '台基收住全部竖向荷载，也标出边界。']),
    ]
    if subs:
        _HINT = {
            '台基': '殿身坐在台明上，收住全部竖向荷载。',
            '踏道': '自下而上，标出台基的边界。',
            '柱础': '柱脚落在这里，宝装莲瓣是唐的做法。',
            '柱身': '圆柱侧脚，柱头略向内倾。',
            '墙体': '只围护、不承重——柱才是结构。',
            '门窗': '当心间板门、梢间直棂窗。',
            '额枋': '柱头只施阑额，不用普拍枋。',
            '斗拱': '柱头铺作层层叠斗、逐跳出跳。',
            '梁架': '四椽栿上立蜀柱，承檩与椽。',
            '檩椽': '檩上钉椽，椽上铺瓦。',
            '屋面': '举折成凹曲，不是一条斜线。',
            '正脊': '两端唐式鸱尾，鱼尾内卷无兽头。',
        }
        notes = []
        _by_lay = {}
        for (li, pname, fs, ls, lno) in subs:
            inst = SP.instances(fs).get(pname) or []
            cnt = len(inst) if inst else 1
            _by_lay.setdefault(lno, []).append((pname, cnt))
        for lno in sorted(_by_lay, reverse=True):
            items = _by_lay[lno]
            _parts = [p if c <= 1 else '%s %d 件' % (p, c) for p, c in items]
            _head = _parts[:2]
            hd = ' · '.join(_head) + (' 等' if len(_parts) > 2 else '')
            ls_ = [_HINT.get(items[0][0], '这一层的构件。')]
            if len(_parts) > 2:
                ls_.append('同层还有：' + '、'.join(_parts[2:]))
            notes.append(('%02d' % lno, hd, ls_))
        if a.v2:
            a.v2 = True   # 分部件模式下强制走 v2 行式排版（缩略图放不下）
    # 列表自上而下排：屋顶在最上，台基在最下
    notes = sorted(notes, key=lambda t: t[0], reverse=True)[:(6 if subs else n)]
    notes_top_index = list(range(n))[::-1]
    style_line = '%s · 面阔 %d 间 / 进深 %d 间' % (roof_name, bays, dbays)
    summary = job.get('styleNote') or '斗拱雄大、出檐深远、屋面平缓——唐构的三件事，都写在剖开的这四层里。'

    # ── 右栏：先量后画，整块垂直居中，不同条目间留适度间距
    seal = int(104 * ts)
    LH = int(43 * ts)                     # 行距
    GAP = int(44 * ts)                    # 条目间距
    th = int(118 * ts)
    tw = int(th * 1.42)
    tw_txt = (nw - int(24 * ts)) if a.v2 else (nw - tw - int(20 * ts))

    head_lines = SP._wrap(cv, summary, f_note, nw - int(34 * ts)) or [summary]
    head_lines = head_lines[:4]
    blocks = []
    for i, (no, hd, paras) in enumerate(notes):
        ls = []
        for para in paras:
            ls += (SP._wrap(cv, para, f_note, tw_txt) or [para])
        blocks.append((no, hd, ls[:4]))

    top_pad = int(18 * ts)
    head_h = int(104 * ts) + int(56 * ts) + len(head_lines) * LH + int(64 * ts) + int(12 * ts)
    if a.v2:
        ents_h = sum(int(72 * ts) + len(ls) * LH2 for _, _, ls in blocks) + GAP * (len(blocks) - 1)
    else:
        ents_h = sum(max(th, int(64 * ts) + len(ls) * LH) for _, _, ls in blocks) + GAP * (len(blocks) - 1)
    total = top_pad + head_h + ents_h + int(210 * ts) + seal

    avail = H - TOP - int(60 * ts)
    y = TOP + int(48 * ts) + max(0, (avail - total) // 2)
    if a.v2:
        y += int(96 * ts)

    cv.text(nx, y, era or '构造关系', f_era, SP.INK, anchor='lm'); y += int(96 * ts)
    cv.text(nx, y, style_line, f_sub, SP.ACCENT, anchor='lm'); y += int(56 * ts)
    for line in head_lines:
        cv.text(nx, y, line, f_note, SP.INK3, anchor='lm'); y += LH
    y += int(24 * ts)
    cv.line([(nx, y), (nx + nw, y)], SP.INK4, 1.4)
    y += int(64 * ts)   # 副题(含总述)与第一条之间

    for i, (no, hd, ls) in enumerate(blocks):
        if a.v2:
            # 不放缩略图：编号 + 标题一行，正文直接铺开，字号再大两号
            tx = nx
            cv.text(tx, y + int(20 * ts), no, f_no, SP.ACCENT, anchor='lm')
            _hd = hd
            while cv.dr.textlength(_hd, font=f_hd) / SP._ts(W, H) > (nw - int(100 * ts)) and ' · ' in _hd:
                _hd = _hd.rsplit(' · ', 1)[0]
            if _hd != hd:
                _hd += ' 等'
            cv.text(tx + int(92 * ts), y + int(20 * ts), _hd, f_hd, SP.INK, anchor='lm')
            yy = y + int(72 * ts)
            for line in ls:
                cv.text(tx, yy, line, f_body2, SP.INK3, anchor='lm'); yy += LH2
            y = yy + int(72 * ts)
            continue
        m1 = dict(model, faces=bands[notes_top_index[i]], lines=lbands[notes_top_index[i]],
                  callouts=[], chain=[])
        u0, v0, u1, v1 = SP._uv_bbox(m1)
        w_, h_ = max(1e-6, u1 - u0), max(1e-6, v1 - v0)
        k2 = min(tw / w_, th / h_)
        ax2 = SP.Axo(k=k2, zk=float(job.get('z_ratio', 0.95)),
                     ox=-k2 * u0 + (tw - k2 * w_) * 0.5,
                     oy=-k2 * v0 + (th - k2 * h_) * 0.5)
        mini = SP.Canvas(tw, th); SP.draw_model(mini, m1, ax2, lw=0.7)
        _S = _SC(cv)
        thumb = mini.img.resize((int(tw * _S), int(th * _S)), Image.LANCZOS).convert('RGB')
        cv.img.paste(thumb, (int(nx * _S), int((y + int(6 * ts)) * _S)))
        tx = nx + tw + int(20 * ts)
        cv.text(tx, y + int(18 * ts), no, f_no, SP.ACCENT, anchor='lm')
        cv.text(tx + int(52 * ts), y + int(18 * ts), hd, f_hd, SP.INK, anchor='lm')
        yy = y + int(64 * ts)
        for line in ls:
            cv.text(tx, yy, line, f_note, SP.INK3, anchor='lm'); yy += LH
        y += max(th, yy - y) + GAP

    lg_y = y - GAP + int(268 * ts)         # logo 与末条拉开，但不贴底
    try:
        mk = Image.open(str(Path(__file__).resolve().parent.parent /
                            'assets/brand/mark.png')).convert('RGBA')
        _S = _SC(cv)
        mk = mk.resize((int(seal * _S), int(seal * _S)), Image.LANCZOS)
        # 右对齐：图标贴栏右边界，文字在图标左侧、整体右对齐
        gp = int(26 * ts)
        R = nx + nw
        cv.img.paste(mk, (int((R - seal) * _S), int(lg_y * _S)), mk)
        _cy = lg_y + seal // 2
        cv.text(R - seal - gp, _cy - int(17 * ts), 'march-aa',
                f_sig, SP.INK, anchor='rm')
        cv.text(R - seal - gp, _cy + int(25 * ts),
                '古建构造关系轴测 · structure view', f_sig2, SP.INK3, anchor='rm')
    except Exception as e:
        print('logo skipped:', e)

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    cv.img.resize((W, H), Image.LANCZOS).save(a.out)
    print('saved:', a.out, (W, H))


if __name__ == '__main__':
    main()
