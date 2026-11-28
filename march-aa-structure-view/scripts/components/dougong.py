"""柱头铺作（六铺作单杪双下昂 + 45° 斜拱）的 3D 几何，单位＝分（1 分 = 15mm）。

坐标：x = 出跳方向（向外为正），y = 面阔方向，z = 高（自栌斗底起算）。
只做四个「看得出结构特征」的形体处理：斗欹内凹、栱头卷杀、昂尖、耍头压顶。
"""
MU = 15.0        # 1 分 = 15mm（材广 15 分、材厚 10 分）


def dou_pts(w, h, inset=3.0, waist=0.42):
    """斗：上宽下窄，1/3 高处内收（斗欹），底面略外撇。"""
    hw = w / 2.0
    z1 = h * waist - h * 0.10
    z2 = h * waist
    return [(-hw, 0.0), (hw, 0.0), (hw - inset * 0.4, z1 - h * 0.10),
            (hw - inset, z1), (hw - inset * 0.55, z2), (hw - inset * 0.55, h),
            (-hw + inset * 0.55, h), (-hw + inset * 0.55, z2),
            (-hw + inset, z1), (-hw + inset * 0.4, z1 - h * 0.10)]


def prism(pts2d, z0, z1):
    """xy 平面多边形沿 z 拉出的棱柱。"""
    bot = [(x, y, z0) for (x, y) in pts2d]
    top = [(x, y, z1) for (x, y) in pts2d]
    f = [(list(reversed(bot)), 'body', {}), (top, 'body', {})]
    n = len(pts2d)
    for i in range(n):
        j = (i + 1) % n
        f.append(([bot[i], bot[j], top[j], top[i]], 'body', {}))
    return f


def slab(x0, y0, z0, x1, y1, z1, roll=0.0):
    """轴对齐板。roll>0 时两端做 3 段卷杀（用于栱）。"""
    if roll <= 0:
        p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    else:
        p = [(x0, y0), (x1 - roll * 0.5, y0), (x1, y0 + roll * 0.55),
             (x1, y1 - roll * 0.55), (x1 - roll * 0.5, y1), (x0, y1)]
    return prism(p, z0, z1)


def gong(y0, y1, x0, x1, z0, z1, roll=3.0):
    """栱：沿 y 为长向，两端卷杀（三段折线）——这是「宋式栱头」的辨识点。"""
    prof = [(x0, y0), (x1, y0),
            (x1, y1 - roll * 0.45), (x1 - 0.0, y1 - roll),
            (x1, y1), (x0, y1)]
    # 用 6 点近似：两端各切一刀，中间留直边
    prof = [(x0, y0), (x1, y0), (x1, y1 - roll * 0.6),
            (x1 - roll * 0.35, y1), (x0 + roll * 0.35, y1), (x0, y1 - roll * 0.6)]
    return prism(prof, z0, z1)


def ang(x_in, z_in, x_out, z_out, half=5.0, th=8.0):
    """下昂：侧视是「外低内高」的斜板，前端做昂尖。"""
    pts = [(x_out, z_out), (x_out - 6.0, z_out + 1.2), (x_in, z_in - th),
           (x_in + 2.0, z_in - th - 1.0)]
    bot = [(x, y, 0.0) for (x, y) in [(0, 0)]]  # 占位，实际下面按 3D 构造
    # 用 xz 剖面的棱柱：先构造侧视多边形，再沿 y 拉
    prof = [(x_out, z_out), (x_out - 7.0, z_out + 1.5),
            (x_in, z_in), (x_in, z_in - th)]
    n = len(prof)
    a = [(x, -half, z) for (x, z) in prof]
    b = [(x, half, z) for (x, z) in prof]
    f = [(list(reversed(a)), 'body', {}), (b, 'body', {})]
    for i in range(n):
        j = (i + 1) % n
        f.append(([a[i], a[j], b[j], b[i]], 'body', {}))
    return f


def part(name, faces, layer=0, step=12.0, explode=True):
    # step 的单位是「分」：每层抬 12 分（=180mm），整朵才拉得开
    return {'name': name, 'faces': faces,
            'dz': (layer * step) if explode else 0.0}


def build(explode=True, step=12.0):
    """六铺作单杪双下昂。z 分三段：斗 → 十字栱 → 双昂 → 令栱耍头，不互相穿模。"""
    P = []
    add = lambda n, f, l: P.append(part(n, f, l, step, explode))

    # ① 栌斗 32×32×20（斗欹内凹）
    add('栌斗', prism(dou_pts(32, 20, inset=4.5), 0, 20), 0)

    # ② 十字：泥道栱沿 y、华栱沿 x，同层同高（20..35），在栌斗口上相交
    add('泥道栱', gong(-31, 31, -5, 5, 20, 35, roll=3.2), 1)
    add('华栱', gong(-5, 5, -12, 52, 20, 35, roll=3.2), 1)

    # ③ 泥道栱两端散斗（35..45）；华栱头交互斗（35..47）
    for cy in (-25.5, 25.5):
        add('散斗', prism([(x, y + cy) for (x, y) in dou_pts(17, 10, inset=2.4)], 35, 45), 2)
    add('交互斗', prism([(x + 44, y) for (x, y) in dou_pts(19, 12, inset=2.8)], 35, 47), 2)

    # ④ 双下昂：外端低、内尾高，剖面 10 分厚；两根平行、前长后短
    add('下昂', ang(50, 47, 92, 26, half=5.0, th=10.0), 3)
    add('下昂', ang(56, 63, 100, 42, half=5.0, th=10.0), 4)

    # ⑤ 令栱（骑在第一根昂尖上）+ 三散斗；耍头压在最上
    add('令栱', gong(-31, 31, 86, 96, 26, 38, roll=2.8), 5)
    for cy in (-18, 0, 18):
        add('散斗', prism([(x + 86.5, y + cy) for (x, y) in dou_pts(14, 10, inset=2.0)], 38, 48), 5)
    add('耍头', slab(96, -5, 42, 114, 5, 52), 6)
    return P
