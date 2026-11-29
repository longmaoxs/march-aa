"""真·深度缓冲渲染（只用于"明细模式"：不透明构件大样）。

透明模式靠画家算法就够了（半透明叠压本来就要看得见后面）。但构件大样是不透明的，
长构件互相穿插时按面心排序必然错——所以这里用逐像素 z-buffer。

不追求速度：一个铺作几千个面，numpy 按包围盒栅格化足够。
"""
import numpy as np


def _tri_mask(h, w, p0, p1, p2):
    """返回包围盒内的三角形重心坐标（含边界），形状 (hh, ww, 3)。"""
    x0 = max(0, int(np.floor(min(p0[0], p1[0], p2[0]))))
    x1 = min(w, int(np.ceil(max(p0[0], p1[0], p2[0]))) + 1)
    y0 = max(0, int(np.floor(min(p0[1], p1[1], p2[1]))))
    y1 = min(h, int(np.ceil(max(p0[1], p1[1], p2[1]))) + 1)
    if x1 <= x0 or y1 <= y0:
        return None
    xs = np.arange(x0, x1) + 0.5
    ys = np.arange(y0, y1) + 0.5
    X, Y = np.meshgrid(xs, ys)
    ax, ay = p0
    bx, by = p1
    cx, cy = p2
    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(den) < 1e-9:
        return None
    l1 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den
    l2 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den
    l3 = 1.0 - l1 - l2
    inside = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
    return x0, y0, inside, l1, l2, l3


def paint(cv, faces, ax, ss=2, depth_w=(0.62, 0.62, 0.48), lw_edge=1.0, ink=(38, 42, 46)):
    """把 faces 按 z-buffer 画进 cv.img。ax 需提供 pt(p)->(u,v,?) 与 depth(p)。"""
    W = cv.img.width
    H = cv.img.height
    buf = np.asarray(cv.img.convert('RGBA')).astype(np.float32)
    col = buf[:, :, :3].copy()
    zmin = np.full((H, W), -1e18, dtype=np.float64)
    S = W / float(cv.w)
    dw = np.array(depth_w, dtype=np.float64)

    for (quad, kind, meta) in [(f[0], f[1], (f[2] if len(f) > 2 else {})) for f in faces]:
        if meta.get('_on') is False:
            continue
        uv = [ax.pt(p) for p in quad]
        pts = np.array([[u * S, v * S] for (u, v) in uv], dtype=np.float64)
        d = np.array([float(np.dot(p, dw)) for p in quad], dtype=np.float64)
        base = meta.get('fill')
        if base is None:
            n = meta.get('n') or (0, 0, 1)
            lum = 0.70 + 0.30 * max(0.0, min(1.0, 0.5 + 0.5 * (n[2] * 0.85 + n[0] * 0.30 - n[1] * 0.22)))
            base = tuple(int(min(255, c * lum)) for c in (214, 188, 158))
        if kind == 'accent':
            base = (196, 120, 102)
        for i in range(1, len(pts) - 1):
            p0, p1, p2 = pts[0], pts[i], pts[i + 1]
            m = _tri_mask(H, W, p0, p1, p2)
            if m is None:
                continue
            x0, y0, inside, l1, l2, l3 = m
            hh, ww = inside.shape
            if not inside.any():
                continue
            zz = d[0] * l1 + d[i] * l2 + d[i + 1] * l3
            sub_z = zmin[y0:y0 + hh, x0:x0 + ww]
            upd = inside & (zz > sub_z)
            if not upd.any():
                continue
            sub_z[upd] = zz[upd]
            sub_c = col[y0:y0 + hh, x0:x0 + ww]
            for k in range(3):
                sub_c[:, :, k][upd] = base[k]
    from PIL import Image as _I, ImageDraw as _ID
    cv.img = _I.fromarray(np.dstack([col.clip(0, 255), buf[:, :, 3]]).astype(np.uint8), 'RGBA')
    cv.dr = _ID.Draw(cv.img)      # img 换了对象，旧的 dr 还绑在废图上（否则后面画什么都不出来）
    return cv
