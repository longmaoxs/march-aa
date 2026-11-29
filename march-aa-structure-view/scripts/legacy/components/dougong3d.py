"""斗拱（六铺作单杪双下昂）—— 立体分件，供轴测渲染。

单位＝分（1 分 = 15 mm）。x＝面阔向，y＝出跳向（外为正），z＝向上。
每个斗都按「斗欹」收腰；每根栱两端卷杀；昂为带尖的斜面挑出。
"""
MU = 15.0


def _slab(x0, y0, z0, x1, y1, z1, kind='body', part=None):
    """一个长方体，返回 6 个面（quad, kind, meta）。"""
    p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    f = []
    # 底面、顶面
    f.append(((( x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)), kind, {'part': part}))
    f.append(((( x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), kind, {'part': part}))
    # 四侧
    for i in range(4):
        a, b = p[i], p[(i + 1) % 4]
        f.append(((( a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)),
                  kind, {'part': part}))
    return f


def loft(rings, cx, cy, part='斗'):
    """rings = [(半宽, z), ...]，相邻两环之间只连侧face，不画内部横面。"""
    faces = []
    for i in range(len(rings) - 1):
        (wa, za), (wb, zb) = rings[i], rings[i + 1]
        for (sx, sy) in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            a = (cx + sx * wa, cy + sy * wa)
            b = (cx - sx * wa, cy + sy * wa)   # 逆时针连到下一侧
            faces.append((((a[0], a[1], za), (b[0], b[1], za),
                           (cx - sx * wb, cy + sy * wb, zb), (cx + sx * wb, cy + sy * wb, zb)),
                          'body', {'part': part}))
    wa, za = rings[0]
    faces.append((((cx - wa, cy - wa, za), (cx + wa, cy - wa, za),
                   (cx + wa, cy + wa, za), (cx - wa, cy + wa, za)), 'body', {'part': part}))
    wa, za = rings[-1]
    faces.append((((cx - wa, cy - wa, za), (cx + wa, cy - wa, za),
                   (cx + wa, cy + wa, za), (cx - wa, cy + wa, za)), 'body', {'part': part}))
    return faces


def dou(cx, cy, z0, w=32.0, h=20.0, part='斗'):
    """斗：底撇 → 收腰（斗欹）→ 出唇（平）→ 直耳。放样成一个整体。"""
    hw = w / 2.0
    rings = [(hw * 1.06, z0), (hw * 0.90, z0 + h * 0.18), (hw * 0.86, z0 + h * 0.34),
             (hw * 1.02, z0 + h * 0.42), (hw, z0 + h * 0.52), (hw, z0 + h)]
    return loft(rings, cx, cy, part)


def gong(cx, cy, length, x_half, z0, z1, along='x', roll=3.0, part='栱'):
    """栱：中间是方料，两端各 3 分做卷杀（下缘抬起、上缘略缩）。"""
    out = []
    L = length / 2.0
    t = min(roll, L * 0.4)
    segs = [(-L, -L + t), (-L + t, L - t), (L - t, L)]
    for (a, b) in segs:
        taper_a = (a <= -L + 1e-6)
        taper_b = (b >= L - 1e-6)
        dz0 = t * 0.55 if taper_a else 0.0
        dz1 = t * 0.55 if taper_b else 0.0
        if along == 'x':
            out += _slab(cx + a, cy - x_half, z0 + max(dz0, dz1),
                         cx + b, cy + x_half, z1, 'body', part)
        else:
            out += _slab(cx - x_half, cy + a, z0 + max(dz0, dz1),
                         cx + x_half, cy + b, z1, 'body', part)
    return out


def ang(cy_in, z_in, cy_out, z_out, x_half=5.0, th=8.0, part='昂'):
    """昂：外端低、内尾高，背线直、腹线内凹，昂尖削尖。沿 x 挤出。"""
    dy, dz = cy_out - cy_in, z_out - z_in
    L = (dy ** 2 + dz ** 2) ** 0.5
    uy, uz = dy / L, dz / L
    ny, nz = -uz, uy            # 上侧法向
    def at(f, up):
        return (cy_in + dy * f + ny * up, z_in + dz * f + nz * up)
    prof = [at(0, th * 0.45), at(1, th * 0.30), at(1, -th * 0.20),
            at(1, -th * 0.55), at(0.5, -th * 0.5), at(0, -th * 0.45)]
    faces = []
    for i in range(len(prof) - 1):
        (y0, z0), (y1, z1_) = prof[i], prof[i + 1]
        faces.append(((( -x_half, y0, z0), (x_half, y0, z0), (x_half, y1, z1_), (-x_half, y1, z1_)),
                      'body', {'part': part}))
    # 两端封口
    for sgn in (-1, 1):
        faces.append((tuple((sgn * x_half, y, z) for (y, z) in prof), 'body', {'part': part}))
    return faces


def build(explode=False, step=0.0):
    P = []
    def add(name, faces, layer=0):
        P.append({'name': name, 'faces': faces,
                  'dz': (layer * step) if explode else 0.0})

    add('栌斗', dou(0, 0, 0, 32, 20), 0)
    # 泥道栱沿 x（面阔），华栱沿 y（出跳），在栌斗口上十字相交
    add('泥道栱', gong(0, 0, 62, 5.0, 20, 32, along='x', roll=3.2), 1)
    add('华栱', gong(0, 21, 66, 5.0, 20, 32, along='y', roll=3.2), 1)
    add('散斗', dou(-25, 0, 32, 16, 9) + dou(25, 0, 32, 16, 9), 2)
    add('交互斗', dou(0, 44, 32, 18, 11), 2)
    add('慢栱', gong(0, 0, 74, 5.0, 46, 58, along='x', roll=3.6), 3)
    add('二跳华栱', gong(0, 34, 60, 5.0, 46, 58, along='y', roll=3.2), 3)
    add('散斗', dou(-40, 0, 58, 16, 9) + dou(40, 0, 58, 16, 9), 4)
    add('昂', ang(26, 58, 90, 32) + ang(26, 74, 76, 52), 5)
    add('令栱', gong(0, 84, 60, 5.0, 32, 44, along='x', roll=3.0), 6)
    add('耍头', gong(0, 102, 40, 5.0, 44, 54, along='y', roll=2.0), 7)
    # 柱头枋先不画：那根通长的大梁会挡住整朵铺作
    return P
