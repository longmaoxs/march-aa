# 构件算法 · 画法 · 绘制次序

> 这份文档回答一个问题：**改一个参数，代码里到底哪几步会变？**
> 它不是使用手册（那是 `README.md`），也不是踩坑记录（那是 `lessons.md`），
> 而是把 `scripts/structure_plate.py` 里的**几何算法、绘制次序、数值定标**整理成可查表的形式。
> 所有数字都对应 v0.8.3 的代码；改了代码请顺手改这里。

---

## 0. 一图流：从 job 到成图

```
job.json
  ├─ family  →  BUILDERS[family](params)          # 每类建筑一个 build_*，只吐几何
  │              └─ 返回 (faces, lines, callouts)  # 面：((x,y,z)*n, kind, meta)
  │                                              # 线：((p0,p1), color, w[, tag])
  ├─ _apply_xy(job, model)                        # 人工编号坐标覆盖
  ├─ RATIOS[ratio] → Canvas(W,H) → ts = _ts(W,H)  # 版心与字号基准
  ├─ _uv_bbox(model, zk, c, s)                    # 取景（必须与画模型同一投影！）
  ├─ Axo(k, ox, oy, zk, c, s)                     # 投影
  ├─ draw_model(cv, model, ax)                    # ← 面线同一深度序列
  ├─ draw_callouts(...) / _legend_strip(...)      # 编号 + 图例
  └─ 页脚：签名、尺寸链、免责注记
```

**唯一的入口**：`render(job)`。`render_subject(job, W, H)` 是「只画主体」的变体（首图用）。
**唯一的真相**：`build_model` 只产生几何，**不画**；画法全部在 `draw_model`。所以换渲染风格不需要动建筑。

---

## 1. 坐标与投影

右手系，**x 沿面阔、y 沿进深、z 向上**，单位米，原点在台基中心、台基上表面 z=0。

```python
def _uv(p, zk=0.95, c=0.866, s=0.5):
    x, y, z = p
    return ((x - y) * c, (x + y) * s - z * zk)
```

| 视角 | c | s | zk | 说明 |
|---|---|---|---|---|
| `axo`（默认轴测） | 0.866 | 0.5 | 0.95 | 45° 平面转角 + 竖向压缩，`s` 越小俯角越低 |
| `front`（正立面） | 1.0 | 0.0 | 1.0 | 退化成 `u=x-y`，**不是正面投影**，只用于取景对齐 |

**铁律一**：`_uv_bbox` 的 `c/s/zk` 必须和画模型的 `Axo` 完全一致，否则取景框按错的投影算，
主体会被压小或跑出画布（`front` 视角最明显）。v0.8.3 起 `axo_c/axo_s` 进了 job，两处都读同一份。

**铁律二**：`c=1, s=0` 不是正立面。要正立面得另写一套正交投影，别拿它判断「立面形状对不对」。

**俯角**：`s` 是水平面的竖向压缩系数。0.50 是默认；0.42 偏扁；0.26 屋顶缩成一条线。
**竖向拉高**靠 `zk`，不是抬相机（`zk` 从 0.95 抬到 1.18 约等于拉高 24%）。

---

## 2. 绘制次序（画家算法 + 逐段可见性）

```python
def draw_model(cv, model, ax):
    buf = _zbuffer(faces, ax, bw, bh, sc)   # 半分辨率 z-buffer，sc=2
    items = []                              # 面、面的棱边、独立线，全塞进一个列表
    #  面   depth = mean(x+y+z)，depth+0.05 给棱边，depth+0.06 给独立线
    items.sort(key=lambda t: t[0])          # 远（小）→ 近（大）
```

顺序规则：

1. **面与线同一条深度序列**，不分成「先画所有面、再画所有线」。这样后画的近处线才能压住远处面。
2. **棱边紧跟它的面**（`depth+0.05`）——面的轮廓永远贴在自己身上，不会被别的东西插进来。
3. **`kind == 'accent'`（屋面）不参与 z-buffer**：屋面是玻璃罩，它不该遮挡梁架。
4. **背面剔除只对 `kind == 'body'`**：墙、板、砖石这些双面片必须两面都画，剔了会破面。
5. **轮廓描边**：法向与视线夹角余弦 < 0.26 时补一条 `INK 0.95` —— 柱身、体块侧面靠它成形。

`_runs(a, b, ax, buf, sc, n=12, tol=0.10)` 把一条三维线切成可见/被遮的连续段：
每段采样 12 点，`buf[iy,ix] <= d + tol` 判可见；被遮段落成 **INK3 虚线**。
这就是「被遮构件降为浅虚线」的实现——不是预设哪些线虚线，而是**算出来**。

### 线重三档

`_tier_w(w)` 把任意线重压到五档：`(1.20→1.30) (0.95→1.00) (0.75→0.85) (0.60→0.65) (0→0.50)`。

面角色给默认线重（`_dw`，写在 `draw_model` 里）：

| kind | 含义 | 默认线重 |
|---|---|---|
| `body` | 骨：柱、梁、斗拱、额枋 | **1.30** |
| `mass` | 皮：台基、墙面、砖石 | 0.88 |
| `screen` | 薄纱：门窗、栏板 | 0.80 |
| `accent` | 饰：屋面、瓦垄、脊 | 0.70 |
| `fill` | 纯填色块 | 0.70 |

**差别必须做在「面角色」层**，不要按线重分桶——按权重分桶会把同一构件的粗细拆散。

---

## 3. 配色与透明度

```python
PAPER = (250, 249, 246)   # 纸
INK   = (38, 42, 46)      # 墨（骨）
INK2  = (88, 97, 103)     # 中灰（副题、说明）
INK3  = (152, 157, 160)   # 浅灰（被遮线、注释）
INK4  = (188, 192, 194)   # 极浅（页脚）
ACCENT      = (174, 52, 47)    # 朱红：屋面
ACCENT_DEEP = (146, 38, 34)    # 深朱：脊、封边
ACCENT_MID  = (188, 100, 94)   # 中朱：瓦垄
ACCENT_SOFT = (203, 128, 122)  # 淡朱：瓦垄细线
BRICK = (152, 160, 164)  BRICK_DEEP = (120, 128, 133)   # 青灰砖
BODY_SIDE = (250,250,248)  SCREEN = (246,244,238)  MASS = (229,228,224)
FILL_BODY = 30   # 面基础 alpha
FILL_ACC  = 30
```

- **alpha 是「层数」的度量**：一个构件应当**只有一片面**覆盖同一块屏幕区域。
  两片 30% 叠在一处 → 60% 的深红斑，那是**几何互穿**的可视化指标，不是配色问题。
- 屋面默认 `alpha=40/51` + `ROOF_ALPHA` 系数；剖看时把 `ROOF_ALPHA` 调到 0.55 并关 `ROOF_LINES`，
  这两个旋钮**必须在 `build_model()` 之前设**（alpha 在建面时就定死了）。

---

## 4. 台基 `platform`

```python
platform(cx, cy, hx, hy, h=0.45, steps=3, kind='mass', front='+y', step_style='chuídai')
```

- 主体：一块 `box(cx±hx, cy±hy, 0, h)`。
- 踏跺：`steps` 级，第 i 级 `zz = h - h*(i+1)/steps`，出跳 `t0 = 0.15 + 0.34*i`，踏面深 0.34。
- 级宽：`chuidai`（垂带）每级收 0.10；其它样式每级收 0.16。
- `yulu`（御路）在中间加一条 1.24 宽的斜石。
- 须弥座改用 5 段箱体（`build_dian` 里 `pb == 'xumizuo'` 分支）：束腰内收 0.36，上下各让 0.12。

**踩坑**：台基**不能自带第二级月台**。南禅寺照片里就是一整片台面，
多加一级月台会被一眼看出来（真实照片是判据，不是「看起来更气派」）。

## 5. 柱 `column`

```python
column(cx, cy, z0, z1, r=0.13, base=True, kind='body', base_type='fupen', shaft='round')
```

- 柱身：`prism(..., slim=True)`；`slim` 的作用是**不描内缝**，否则圆柱被切成多边形色块。
- 断面：`round` 12 边 / `octagon` 8 边（r×1.06）/ `square` 4 边（r×1.18）/ `suo` 梭柱（下段 r×1.07，42% 处收）。
- 柱础 `base_type`：`plain` 素平 / `fupen` 覆盆 / `lianban` 宝装莲瓣 / `drum` 鼓镜 / `xumizuo` 须弥座。
- 面阔柱距 `xs = [-hw + 2*hw*i/bays]`；山面中柱 `for i in 1..dbays-1`（**进深 n 架就有 n-1 根中柱**）。

## 6. 额枋 `efang_set` / 横带 `beam_ring`

| style | 组成 |
|---|---|
| `lan_e` | 只阑额（唐：**无普拍枋**，断代硬证据） |
| `lan_e_pupai` | 阑额 + 普拍枋（宋以后常见） |
| `e_fang` | 额枋 + 由额 |
| `di_fu` | 再加地栿 |

`beam_ring(pts, z0, z1, w)` 是任何一种沿柱网的横带；`_plank` 的 **length 是全长**，
要首尾相接必须传两倍——这是画「连续横带」最容易错的一处。

## 7. 斗拱 `bracket_set`（最需要读懂的一段）

```python
bracket_set(pts, z0, z1, proj=0.32, kind='body', style='jixin', mode='zt')
```

`h = z1 - z0`（整条斗拱带高）；`pts` 可以是多朵（`bujian` 补间一次给一排）。

### mode='zt' 柱头铺作（单向出跳，紧凑）

| 层 | 做法 | 尺寸 |
|---|---|---|
| 栌斗 | 一个方斗坐在柱头 | ±0.19，高 `h*0.26` |
| 第一跳华栱 | `_plank` 向外 | `reach = proj*0.55`，宽 0.20，厚 `h*0.14` |
| 跳头斗 | 方斗 | ±0.11，高 `h*0.16` |
| 第二跳华栱 | 同上 | `reach = proj*(0.55+0.34)` |
| 跳头横栱 | 只最外一跳，短 | 长 0.62，除非 `style='touxin'` |

出跳方向：`(vx,vy)` 取「离开 `pts` 形心」的向量，再**吸附到正交轴**（谁的绝对值大就归谁）。
不吸附会出现斜着挑出去的斗拱——错得很显眼。

### mode='zj' 转角铺作（三向，平面成十字花）

中心斗 ±0.26、高 `h*0.38`；三个方向 `(sgx,0) (0,sgy) (sgx·0.7071, sgy·0.7071)`，
各自两跳 `reach = proj*(0.46+0.34*i)*mul`，`mul = 1.0/1.0/1.34`
——**45° 那支出得最长，这是转角铺作的记号**。体量只占角上一小块，不能铺满整面。

### 其它 style

- `yidou3sheng` 一斗三升：坐斗 ±0.15、高 `h*0.55` + 三块 0.24 的短栱（沿切向 ±0.30）。
- `xiegong` 斜拱：中心 `prism(0.22)` + 两跳 45° 短板（`0.55-0.12k` 递减）。

### 尺寸定标（实测 vs 画稿）

| 建筑 | 柱高 | 柱头铺作高 | 比值 |
|---|---|---|---|
| 南禅寺大殿（唐 782） | ≈3.87 m | ≈1.35 m | **0.35** |
| 佛光寺东大殿（唐 857） | 4.99 m | 2.00 m | 0.40 |
| 独乐寺观音阁（辽） | — | — | ≈0.50 |

「斗拱高约柱高之半」是**辽构**的典型值，套到唐代南禅寺会偏大。
但图上按 0.35 画，在 1080px 的小红书尺寸里读不出来，所以正稿用 `bracket_h=0.50`、
`bracket_proj=0.95`（**有意的可读性夸张**），并在页脚自动加注「斗拱按可读性放大绘制」。
真实值写在 `assets/samples/*.json` 的注释里，不藏。

## 8. 梁架 `truss_frame`

```python
truss_frame(xs, yh, z0, ridge_z, bw=0.15, kind='body', apex_of=None)
```

每榀：下弦 `(x,-yh,z0)→(x,yh,z0)` + 两根斜撑 `(x,±yh,z0)→(x,0,zt)` + 脊瓜柱 `(x,0,z0)→(x,0,zt)`。

- `apex_of(x)` 给该榀的实际脊高：庑殿两山榀不到正脊，要收到撒头面上（`build_dian` 传 `_apex`）。
  不传就一律到 `ridge_z`——**山面会穿出屋顶**，这是「剖看时梁架跑到屋面外」的唯一原因。
- `z0` 必须落在柱头（`z1`）上；早期版本写 `z1 - 1.05`，梁架整排悬空在柱头下方。

## 9. 屋顶（返工最多的一段）

### 标高链（先定这条，屋面就不会浮起来）

```
台基顶 0 → 台基高 ph → 柱顶 zt = ph + col_h
→ 斗拱带 [zt, zt + bh]（bh = bracket_h × col_h）
→ 撩檐枋 zt + bh*1.10 ± 0.20
→ 檐口 eave_z = zt + bh*1.15
→ 正脊 ridge_z
```

### 四种屋面

| 函数 | 构件 | 关键参数 |
|---|---|---|
| `roof_hip(x0,x1,yh,eave_z,tx0,tx1,ty,tz,bands=5,curve=1.65)` | 庑殿 | `XL/XR/Y` 随 t 线性收，`z = eave+(tz-eave)*t**curve` |
| `roof_xieshan(x0,x1,yh,eave_z,rx0,rx1,ridge_z,sh=0.55,bands=3,lift=0)` | 歇山 | 见下 |
| `roof_gable(x0,x1,yh,eave_z,ridge_z,bands=3)` | 悬山/硬山 | 只有两坡 |
| `roof_barrel(x0,x1,half,eave_z,rise,seg=8)` | 卷棚/盝顶 | 弧形坡 |
| `roof_pyramid(pts,eave_z,apex_z,lift=0.62,bands=3,seg=8)` | 攒尖 | 多边形 + 翼角 |

### 歇山 `roof_xieshan` 的构造（三组互不重叠的面）

```
HS = eave_z + (ridge_z - eave_z) * sh      # 山花底边标高
BG = yh * (1 - sh)                          # 山花底边半宽
XG0, XG1 = rx0, rx1                         # 山花所在 x（= 正脊两端）
```

1. **主坡**（前后各一片）：檐口边 → 山花底 → 脊端 → 对侧脊端 → 对侧山花底 → 檐口。
   檐口边必须**按 9 点采样**沿 `_ez()` 走，否则面是直的、线是弯的，檐口会多出一条「翘边」。
2. **撒头**（两端各一片）：顶点顺序 **`[(xe,-yh), (xe,yh), (xi,BG), (xi,-BG)]`**。
   顺序反了就是 bowtie（沿一条边走再跳对侧），PIL 填充面积≈0，撒头变成一条线。
3. **山花**：三角 `(gx,-BG,HS) (gx,BG,HS) (gx,0,ridge_z)` + `brick_tri` 板缝 + 博风板 + 悬鱼。
   近端 `alpha=170`、远端 `alpha=42`（只用来闭合屋面，不抢视线）。

`sh` 是山花占举高的比例：0.32 → 山花占 68%（明显过大）；0.50 → 各半；**0.62 → 只占上 1/3**（定稿）。

### 翼角起翘 `_ez`

```python
t = min(1.0, (|x|/AX) * (|y|/AY))
eave_z + lift * t**2.6
```

- `lift ≈ 0.45 × plat_h`（南禅寺 1.1 m → 0.5），指数 2.6 让起翘**集中在角部**。
- 指数 1.25 → 整条檐口都弯（像船）；`lift = 2.1` → 屋顶外翻。
- 起翘必须同时作用于：主坡檐口顶点、撒头外缘、瓦垄起点、檐口封边折线（8 段）。

### 脊与脊饰 `ridge_box(x0,x1,z,h=0.30,chiwen=True,orn=None)`

`orn`：`none` / `chiwei`（唐，鱼尾内卷、无兽头）/ `chiwen`（宋元，兽头吞脊）/ `zhengwen`（明清，龙形带剑把）。
轮廓是 y-z 平面的多边形沿 x 挤出，`zbase = z`，脊脚要再加 `0.34h` 才不会浮在脊上。

## 10. 墙与门窗 `wall_ring` / `lattice_panel`

`wall_ring(pts2d, z0, z1, sill=0.55, step=0.24)`：下段实墙（到 `sill` 比例）+ 上部棂花格。

**门要开在朝向相机的长边**：相机在 `(+x, +y)`，所以正面是 `y = +hd`，`yf = hd + 0.03`。
开到背面等于没开——透视图里只能看见墙。

## 11. 拱桥 `arch_ring` / `extrude_y`

- `extrude_y(pts_xz, y0, y1)`：把 x-z 平面的多边形沿 y 挤出（拱券纵向）。
- `arch_ring(cx, cz, R, t, a0, y0, y1, segs=18, alpha=74)`：逐券石
  `extrude_y(outer + reversed(inner))` —— **外弧顺序 + 内弧反序**才能闭合成环。
  直接 `outer+inner` 会被填成一块实心盘。
- 桥面/栏板/望柱/桥台分别成 part，编号按 `_PART_KEYS` 顺序（桥面、栏板在台基之前）。

## 12. 编号（callout）的三条铁律

1. **编号顺序 = 图例顺序**：先建 `num_of = {id(c): i}`，再按屏幕 y 排序画。先排序后 enumerate 会让编号和图例错位。
2. **锚点按可见像素算**，不是按几何点算：`_vis_anchor(model, ax, W, H, part, at)` 在该 part 的实际绘制结果里找最近的可见像素。
   找不到就退：`_snap_visible` → `_part_anchor` → `ax.pt(at)`（三道兜底）。
3. **人工坐标 `callout_xy` 优先**：`[x,y]` = 徽标压在构件上（不画引线）；`[x,y,ax,ay]` = 另给锚点（画引线）。
   坐标要用「按实际绘制顺序栅格化后的可见像素」反算，肉眼修正必须按**画出来的偏差**反向补偿。

徽标避让：`rr = r_mark*1.25`，每次重叠推 `(rr-d)*0.30`，最多 60 轮。
**宁可挤一点，也不能离开构件**——离开构件就变成「编号指着空气」。
被完全遮住的构件自动加 `lead`：徽标沿离心方向外移 `r_mark*2.4`，再画虚线引回。

## 13. 版式与字号

- 画幅：`RATIOS = {'3:4':(2400,3200), '4:3':(2400,1800), '1:1':(2400,2400), '16:9':(3200,1800), '3:2':(2400,1600), '9:16':(2160,3840)}`。
- 一切字号、间距写成 `int(k * ts)`，`ts = _ts(W,H)` 归一化。**写死像素 = 换画幅就崩。**
- 顺序：标题块 → 照片（不压标题，按标题实际字宽收窄）→ 分隔线 → 版心（模型）→ 横向图例 → 页脚。
- 图例在**图的下方**横排（两行）；早期放在右栏会把主体压窄。

## 14. 爆炸图 `make_exploded_pair.py`

```bash
python scripts/make_exploded_pair.py --json assets/samples/nanchansi.json \
       --photo assets/samples/nanchansi.jpg --out out/x.png --v2
```

1. **切层按建筑标高，不按几何等分**：`cuts = [zmin, ph, zt, zt+bh, zmax+1e-6]`。
2. `_band_of(z) = bisect_left(cuts, z) - 1`：边界水平面归**下层**（否则 02 层下面多出一张台基顶面平板）。
3. 抬升 `gap = 1.35*step`，顶层额外 `+0.75*gap`（屋顶和斗拱之间要留缝）。
4. **透明度补偿**：正稿屋面是两层叠出来的（0.157 叠两遍≈0.30），拆层只剩一层会更浅。
   `alpha = a * k`（乘法！）——`255-(255-a)*k` 这种补码写法在 k>1.19 时会把 40/51 clamp 到 0，屋面直接消失。
   定稿 `k=1.30`（accent）、`mass` 乘 0.72（悬空层里平面色块最显重）。
5. v2 版式：照片 35%、爆炸图上移（`explodeYv2 0.24`）、右栏下移 96ts、编号→标题 92ts、正文 `INK3`。

## 15. 首图 `make_cover.py`

```bash
python scripts/make_cover.py --json assets/samples/nanchansi.json --out out/cover.jpg [--opaque]
```

- 1080×1440，**图宽 1000**（1080 会把副题顶出画布）；图上、字下。
- `拆开` 206px（楷）+ 副行 94px（**必须带数字/事实**）+ 朱红副题 44px。
- 相机 `c=0.900, s=0.455, zk=1.18`（1.34:1）；`ROOF_LINES=False`、`ROOF_ALPHA=0.85`、gamma 2.2 深墨化。
- 文案优先读 `job['cover'] = {title,line,sub}`，可无参复现。

## 16. 自检与回归

```bash
python scripts/check.py          # 20 个样本全部出图，任何异常报错
python scripts/structure_plate.py --json assets/samples/nanchansi.json --out out/x.png
```

- `check.py` 是**唯一**的回归门；改 `roof_*`、`bracket_set`、`_uv*` 之后必须跑。
- `render()` 返回的 `info` 里有主体 bbox，可以判断「是不是跑出画布」。
- 交付前扫一遍 `references/lessons.md` 的 G 节清单。

## 17. 常用参数 → 影响的构件

| 参数 | 影响 | 常见错 |
|---|---|---|
| `bays` / `bay` | 面阔间数与柱距，`hw = bays*bay/2` | 改动后 `callout_xy` 全失效 |
| `depth_bays` / `bayd` | 进深架数与山面柱 | 中柱数 = `depth_bays - 1` |
| `col_h` | 柱高，决定 `zt` | 直接改会连带屋面标高链 |
| `bracket_h` | 斗拱带高 = `bracket_h×col_h` | 真实 0.35 / 画稿 0.50 |
| `bracket_proj` | 出跳深度 | 太小 → 斗拱「缩」在檐下一小条 |
| `eave_out` | 出檐 = `eave_out×bays×bay` | 唐构要大（出檐深远） |
| `eave_lift` | 翼角起翘 | 0.45×plat_h 合适 |
| `shoushan` | 正脊长 = `2*(hw - shoushan)` | 与 `sh`（山花比例）不是一回事 |
| `plat_out` | 台基外沿余量 | 0.75 太窄，1.55~2.4 对 |
| `plat_h` | 台基高 | 同时影响起翘 `lift` |
| `bujian` | 补间铺作开关 | 唐辽默认 **false** |
| `roof` style | 庑殿/歇山/悬山/攒尖/重檐 | 歇山必须走 `roof_xieshan`，不能用 `roof_hip` 截断 |

---

## 附：三条画法法则（README 的浓缩版）

1. **一构件一面**：同一块屏幕区域只允许一片半透明面，两层叠出深红就是几何错了。
2. **玻璃罩不遮挡**：屋面不参与 z-buffer，梁架才能透出来；被遮的线算出来降为浅虚线。
3. **线宽分三档**：骨（柱梁斗拱）最重、皮（台基墙面）中等、饰（瓦垄脊饰）最轻。
   三档必须在「面角色」层分，不能按权重分桶。
