<p align="center">
  <img src="assets/brand/wordmark.png" alt="march-aa · 古建构造技能" width="720">
</p>

<p align="center">
  <b>把一张古建照片，变成一张能讲清「它怎么站住」的透明构造图</b><br>
  <sub>v0.8.2 · 参数化矢量 · 不生成 AI 图 · 覆盖 亭 / 廊 / 殿堂 / 楼阁 / 塔 / 门 / 桥</sub>
</p>

---

## 这是什么

**march-aa** 是我给古建相关技能起的项目名：

- **march** —— 三月，也是「行进、稳步推进」的意思；
- **aa** —— *ancient architecture*，古建。

所以 `march-aa` 是一组**和古建有关的技能包**；`structure view` 是其中的第一个，做的是：

> 把整栋古建当成一件**透明实体**画出来——屋面像玻璃罩，被遮住的构件降为浅虚线，
> 朱红只留给传力链和主轮廓——让读者一眼看懂**构件怎么搭、力怎么传**。

它和我另一个技能 `march-aa-exploded-plate`（分层爆炸图，讲「每层长什么样」）是姊妹篇：
**一个拆开看构造，一个透视看关系。**

<p align="center">
  <img src="docs/preview/overview.jpg" alt="七类古建的构造关系图" width="100%">
</p>

## 几张单张

<p align="center">
  <img src="docs/preview/ting_square_2eave.jpg" width="32%" alt="重檐攒尖亭">
  <img src="docs/preview/dian_xieshan.jpg" width="32%" alt="歇山殿堂">
  <img src="docs/preview/hall_tang.jpg" width="32%" alt="唐式单檐大殿">
</p>
<p align="center">
  <img src="docs/preview/ta_5storey.jpg" width="32%" alt="楼阁式塔">
  <img src="docs/preview/men_chenglou.jpg" width="32%" alt="城门楼">
  <img src="docs/preview/qiao_arch.jpg" width="32%" alt="单孔石拱桥">
</p>

## 为什么不用 AI 生图

| | AI 生图 | 本技能 |
|---|---|---|
| 构件 | 随机幻觉，斗拱可能长出六层 | 参数化白名单，层数与构件可数、可核 |
| 复算 | 不可重复 | 同一个 job.json 永远出同一张图 |
| 修改 | 只能重抽 | 改一个参数（`bays: 5 → 3`）就重排 |
| 文字 | 常常是乱码 | 字体直排，中文标注准确 |

立面、剖面、轴测这些**制图语言**本身就有信息密度，参数化能保住这份密度；生成模型保不住。

## 快速开始

```bash
# 需要 numpy + Pillow（系统自带 python3 往往没有）
pip install -r requirements.txt

# 楷体（LXGW 文楷，18MB）不在仓库里，首次用先取一次
python3 scripts/fetch_font.py          # 取不到就退回系统楷/宋，图仍能出
python3 scripts/fetch_font.py --check  # 看看现在认得哪个字体

# 出一条：重檐攒尖亭
python scripts/structure_plate.py \
    --json assets/samples/ting_square_2eave.json \
    --out   out/ting.png
```

输出一行 QA：

```
saved: out/ting.png (2400×3200)  主体 329–2070 × 872–2931  OK
```

> 若 `OK` 变 `WARN`，说明主体压到了标题/照片/页脚，或取景框越界。

### 最小 job

```json
{
  "family": "ting",
  "ratio": "3:4",
  "meta": {
    "title": "重檐攒尖亭",
    "subtitle": "· 构造关系轴测",
    "desc": ["方形重檐攒尖顶，下层外廊通透，上层槛窗围合。",
             "翼角起翘、檐下斗拱层叠，四戗脊收于宝顶。"]
  },
  "params": {"side": 4.2, "eaves": 2, "brackets": true, "finial": true}
}
```

## 从一张照片开始

这是本技能的主用法。核心分工：**测量归脚本，判断归人**——脚本不知道什么是歇山，也不会替你猜间数。

```
拍摄  →  矫正  →  量四条线  →  换算比例  →  认形制  →  出图  →  回照片复核
        （脚本）    （脚本）     （脚本）     （人）
```

### 0. 先要一张能测的照片

比例是从**立面**上量的，拍摄方式直接决定误差。开工前先看这四条，不满足就请用户重拍或换一张：

| 要求 | 为什么 |
|---|---|
| **正对立面**，相机高度约在建筑半高处 | 仰拍会把檐口投影压低、台基拉薄，柱高与斗拱全错 |
| **地平线水平**（台基/地面线在取景框里是平的） | 歪 1° 时，一条横贯画面的线两端能差 ~13 px；斗拱带只有 43 px 高 |
| **中长焦**（等效 50–85mm），离远一点 | 广角会把两端拉斜，透视比倾斜更难救 |
| **建筑占满画面 60% 以上** | 树、天空、游人会污染检测窗口，正脊常常因此漏检 |

另外：**瓦垄纹理很强的屋面，脊线往往检不出来**——正脊一般要人眼补一个 y 值。

### 1. 矫正（默认开）

```bash
# roll：自动拉平。取台基与檐口两条线的拟合角中位数，旋转图片。
python scripts/analyze_photo.py --photo hall.jpg --rectify roll --mark /tmp/bands.png

# quad：四点透视。人手给一个「真实矩形」的四个角（归一化 TL,TR,BR,BL）
python scripts/analyze_photo.py --photo hall.jpg --rectify quad \
    --quad 0.115,0.542,0.885,0.542,0.885,0.703,0.115,0.703 --mark /tmp/bands.png
```

`roll` 便宜且安全，够用于大多数正拍的照片；`quad` 更准，但需要你确认四个角确实在**同一个竖直平面**上
（台明前立面、门洞、匾额都行）。报告里会写 `measure.rectified: {mode, angle_deg | quad}`，便于回溯。

> 注意：**矫正本身不会改变比值**。如果四条线还是从原图人工读的 y，旋转只重采样像素。
> 必须「矫正 → 在矫正后的图上测线 → 再算比值」，这条链才算走完。

### 2. 量四条线

`--mark` 会把候选水平线画回照片并编号，人眼挑出这四条（从下到上）：

```
台基上沿  →  柱顶（斗拱下沿）  →  檐口下沿  →  正脊
```

然后二选一传进去：

```bash
# 给候选线序号
python scripts/analyze_photo.py --photo hall.jpg --mark /tmp/bands.png --lines 9,8,6,5
# 或直接给归一化 y（更稳，推荐）
python scripts/analyze_photo.py --photo hall.jpg --lines 0.703,0.542,0.492,0.416 --out draft.json
```

脚本会算出一组比值写进 `draft.json` 的 `measure.ratios`：

```json
{"col_over_total": 0.641, "bracket_over_total": 0.174, "roof_over_total": 0.185,
 "bracket_over_col": 0.272, "roof_over_col": 0.472, "span_px": 0.287}
```

### 3. 换算成参数

以「台基上沿 → 正脊」为 1，三段分别是 **柱 / 斗拱 / 屋面**。取柱高（常用 4.0–4.8 m）后：

```
柱高   = col_over_total    × H
斗拱高 = bracket_over_col  × 柱高      → params.bracket_h
台基高 = 台基上沿到地面的距离（按图估）  → params.plat_h
正脊长 = 脊两端在照片里的宽度 / 面阔    → params.ridge_ratio
```

写进 job 的 `params`，没量的项保留默认并在说明里标「按常规」。

### 4. 能测什么、测不准什么

单条水平线的读数不确定度约 **±10 px**（853 px 高的 1.2%），换到构件上：

| 量 | 相对误差 | 用法 |
|---|---|---|
| 柱高 / 总高 | ±2% | 可给单值 |
| 台基高 / 柱高 | ±5% | 可给单值 |
| 斗拱层高 / 柱高 | **±20%** | 只给区间，如 `0.27–0.31` |
| 正脊长 / 面阔 | ±15%，且系统性偏 | 标「估」 |
| 举高（屋面坡度） | 量不出 | 只能按常规估 |

**误差上限不在倾斜，而在「选的是哪条边」**：同一条线，上沿/下沿/阴影边能差 ±10 px。
所以斗拱别追精确值，给区间更诚实。

### 5. 认形制，出图

```bash
python scripts/structure_plate.py --json draft.json --out out/x.png
```

出图后**回照片对一遍**：檐口层数、开间数、屋顶形式、台基高度。对不上就回去改 `params`。
`references/photo-to-json.md` 里有完整的字段表与常见错判（重檐看成单檐、歇山看成庑殿、抱厦当主体…）。

## 覆盖的类型

| family | 形体 | 关键参数 |
|---|---|---|
| `ting` 亭 | 方 / 六角 / 八角，单檐 / 重檐 | `side` `sides` `eaves` `brackets` |
| `lang` 廊 | 卷棚顶逐间重复 | `bays` `bay` `depth` |
| `dian` 殿堂 | 庑殿 / 歇山 / 硬山 | `bays` `bay` `depth_bays` `style` `col_h` |
| `lou` 楼阁 | 平坐 + 腰檐 + 顶层收分 | `r` `floors` |
| `ta` 塔 | 楼阁式 / 密檐，八角 | `r` `storeys` `密檐` |
| `men` 门 | 城门楼（券门 + 城台） | `bays` `HW` `HD` |
| `qiao` 桥 | 单孔石拱 | `span` `rise` `width` |

## 三条画法法则

1. **可见与被遮必须分开**。可见边 `INK` 实线，被挡的边一律 `INK3` 浅虚线。
   所有线一个粗细，图就变成「没算完隐藏线的线框」。
2. **屋面是玻璃罩**。它透明是为了看见内部的斗拱与梁架，所以它不参与遮挡计算，
   否则下面的构件会被判成「被挡」而全部虚化，构造反而读不出来。
3. **朱红配额**。只给：传力链、构件编号圈、檐口与戗脊这类主轮廓。多一笔就廉价。

## 两条原则（v0.6 起）

**① 四条线必须在同一个竖直平面里。**
台明前棱比墙身面近 0.5–1 m，柱顶与檐口在墙身面，正脊更靠后——混着量等于默认正交投影，
典型偏差 3–5%（柱高偏低、台基偏高），而且四点透视矫正也救不了（homography 只对单一平面成立）。
所以 `analyze_photo.py` 有 `--base wall`：把第一条线换成**墙脚线**（墙面与台明的交线），四线同面。

**② 数字要带可信度。**
`--col-h 4.6 --ground-y 0.84 --span 0.12,0.88 --ridge 0.30,0.70` 之后，draft 会写 `params` 与 `trust`：

```json
"params": {"col_h": 4.6, "bracket_h": 0.276, "ridge_ratio": 0.519, "pitch": 0.33},
"trust":  {"bracket_h": {"value": 0.276, "range": [0.229, 0.323], "source": "measured"}}
```

出图时这一行会印在图面上——「3 项实测 · 1 项按常规（误差最大 bracket_h，区间 0.23–0.32）」。
量出来的和拍脑袋的，读者有权知道区别。


### 想改算法？先看这一份

构件怎么画、为什么这么画、先画谁后画谁，都整理在 **[`references/algorithms.md`](references/algorithms.md)**：

| 章节 | 内容 |
|---|---|
| 0–2 | 从 job 到成图的管线、投影公式、**画家算法与逐段可见性判定** |
| 3–6 | 配色与 alpha 的含义、台基/柱/额枋的构造 |
| 7 | **斗拱**：柱头铺作 / 转角铺作 / 一斗三升 / 斜拱 / 双下昂，逐跳尺寸与「为什么转角要更长」 |
| 8–9 | 梁架与四种屋面（含歇山三组面、翼角起翘公式、标高链） |
| 10–11 | 墙门窗、拱券 |
| 12–13 | 编号三条铁律、版式与字号缩放 |
| 14–16 | 爆炸图切层与透明度补偿、首图、回归自检 |
| 17 | **参数 → 影响哪根构件**的速查表（改参数前先查这张） |
| 18 | 下昂剖面 `_ang_profile`、横栱八件套叠加次序 |
| 19 | 侧脚 / 生起公式、举折 `curve=P` 与推山 |
| 20 | 构造层 `layer` 表、构件拓扑 `graph_from_faces`、传力链 `auto_chain` |
| 21 | 剖切算法（Sutherland–Hodgman + 掩膜泛洪 + 剖面线） |
| 22 | 分层 SVG `to_svg.py`（按构造层分组，可进 Illustrator / CAD） |
| 23 | 批量出图 `batch.py`（六种图 × 全量样本，失败不中断） |
| 24 | 分部件分解 `make_exploded_pair.py --by-part`（层内再按构件拆） |
| 25 | 单体抽取 `structure_plate.py --pick '斗拱[3]'` / 群高亮 `--focus 斗拱` |
| 23 | **屋面高程一个函数管到底**（举折 + 起翘 + 撒头同曲线，接缝不裂） |
| 24 | **脊饰鳍面在 x-z**（鸱尾/鸱吻/正吻的朝向与厚度） |
| 25 | **剖面标注锚点**（五类构件各自的取点规则、无折角的引线） |
| 26 | 线宽随画布缩放（`draw_model(lw=)`） |
| 27 | 竖版剖面的两套留白与尺寸链摆法 |

一句话版本的三条法则仍在下面「三条画法法则」，两份文档不重复。

### 出小红书首图

首图版式已固化成规范（`references/cover-style.md`），一条命令出图：

```bash
python3 scripts/make_cover.py --json assets/samples/sansheng.json \
    --title 拆开 --line "一座 900 年的木构" \
    --sub "善化寺三圣殿 · 金 · 山西大同" \
    --out out/cover_sansheng.jpg --opaque
```

- 1080×1440，图在上、字在下，标题两层（带数字）+ 一行朱红副题；
- `--opaque` 同时出实心版（像模型照片，适合当正文入口图）；
- 换建筑只换 `--json` 和三个文案，**不要再逐张调版式**。

### 出剖面图

```bash
python scripts/section.py --json assets/samples/nanchansi.json \
    --axis x --at 0 --out out/sec.png
```

`--axis y` 是横剖（垂直檐口方向，切过前檐柱列），`--axis x` 是纵剖（沿进深，切过明间中心）。
真实剖切：面片被剖切面裁掉、断口填色并画 45° 剖面线，屋面/脊/门这些薄壳只描粗线（不填，避免假厚度）。

### 出剖面图

```bash
# 横剖面（16:9 横幅）
python scripts/section.py --json assets/samples/nanchansi.json --axis x --at 0 --out out/sec.png
# 竖版 4:3（1800×2400，直接发小红书）
python scripts/section.py --json assets/samples/nanchansi.json --axis x --at 0 \
       --size 1800x2400 --out out/sec_v.png
```

标注引线落在构件**自身**的可见顶点上（不是包围盒中点），所以换样本也不会飘到空气里。

## 一次跑完全部样本

```bash
python scripts/make_exploded_pair.py --json assets/samples/nanchansi.json \
    --photo assets/samples/nanchansi.jpg --v2 --by-part --out out/x_bp.png   # 分部件分解
python scripts/structure_plate.py --json assets/samples/nanchansi.json \
    --focus 斗拱 --out out/x_focus.png                                       # 群高亮
python scripts/structure_plate.py --json assets/samples/nanchansi.json \
    --pick '斗拱[3]' --out out/x_pick.png                                    # 抽取一朵
python scripts/to_svg.py --json assets/samples/nanchansi.json --out out/x.svg   # 分层矢量
python scripts/structure_plate.py --json assets/samples/nanchansi.json --out out/x.png --theme ink --counts
python scripts/batch.py --out out/batch            # 全量：86 项（结构图 20 / 首图 20 / 剖面 12×2 / 爆炸 2 / SVG 20）
python scripts/batch.py --only nanchansi,sansheng  # 只跑两个
python scripts/batch.py --skip exploded,section    # 跳过某几种
```

每个样本产出 `_plate.png`（结构图）/ `_cover.jpg`（首图）/ `_exploded.png`（有照片才出）/ `_section.png`（横幅剖面）/ `_section_v.png`（竖版 4:3 剖面）；
单项失败不中断，末尾打 PASS/FAIL 汇总表。

跑回归：`python3 scripts/check.py`（20 个样本全渲一遍，逐条断言 QA 行为 OK）。

## 目录

```
├── SKILL.md                  # 技能说明（AI 读的入口）
├── README.md                 # 你正在看的
├── CHANGELOG.md
├── scripts/
│   ├── structure_plate.py    # 几何 + 画法 + 版式（单文件，只依赖 numpy/Pillow）
│   ├── make_cover.py         # 小红书首图（按 references/cover-style.md 出 1080×1440）
│   ├── make_exploded_pair.py # 照片 + 分层爆炸双栏（按构造层切）
│   ├── section.py            # 剖面图（真实剖切 + 剖面线 + 构件标注 + 尺寸链）
│   ├── to_svg.py             # 分层 SVG（<g> 按构造层，带 data-part / data-id）
│   ├── batch.py              # 批量出图（六种图 × 全部样本）
│   ├── check.py              # 回归：20 个样本全渲一遍，逐条断言
│   ├── analyze_photo.py      # 照片测量（只量尺，不下结论）
│   ├── fit_callouts.py       # 编号坐标反算（按真实绘制顺序的可见像素）
│   ├── fetch_font.py         # 按需拉取霞鹜文楷（字体不进仓库）
│   ├── archdraw.py           # 图纸化图元（线宽分档 / 剖面线 / 尺寸链 / 比例尺）
│   └── legacy/               # 放弃的方向留档（构件详图那一路，见其 README）
├── references/
│   ├── algorithms.md        # 构件算法 · 画法 · 绘制次序（改代码前先读）
│   ├── roadmap.md           # 能力盘点与扩展路线（能画什么 / 差什么 / 下一步）
│   ├── capability-plan.md   # v0.8 之后：拆解能力往哪长（四级分解 / 六条主线 / 三批次）
│   ├── cover-style.md        # 「拆开」封面规范（版式/色值/取景/自检清单）
│   ├── series-plan.md        # 「拆开一座古建」系列规划（选谁/先做谁/节奏）
│   ├── lessons.md            # 踩坑清单（29 条，按返工次数排序）+ 交付前自检
│   ├── schema.md             # job.json 字段
│   ├── style.md              # 颜色 / 线重 / 字号 / 版式
│   ├── typology.md           # 形制判定
│   ├── photo-to-json.md      # 照片 → 形制 的流程
│   └── families/             # 七类各自的做法与参数
├── assets/
│   ├── samples/              # 20 个可跑的 job.json
│   ├── brand/                # logo（svg / png）
│   ├── themes/               # 配色 token（default / ink / qing）
│   └── fonts/                # 霞鹜文楷（OFL，不进仓库；fetch_font.py 按需拉）
└── out/                      # 本地出图（已 gitignore，不进仓库）
```

## 现在做到哪了（v0.8.2）

一句话：**给一张古建筑照片、几个尺寸，出一套能发的图**——构造关系轴测 / 首图 / 爆炸图 / 剖面图，
全部由参数化几何生成，不生成 AI 图，构件是矢量面片而不是贴图。

### 能画什么

| 维度 | 内容 |
|---|---|
| **形制** | 7 类：亭（四角/六角）、廊、殿堂、楼阁、塔、门、桥（五孔石拱）；20 个可跑样本 |
| **屋顶** | 庑殿、歇山（真三组面：主坡/撒头/山花）、悬山、攒尖、重檐、圆顶、卷棚；筒瓦/瓦垄/正脊/垂脊/戗脊 |
| **脊饰** | 鸱尾（唐式鱼尾内卷）、鸱吻（宋式兽头）、正吻（明清龙形带剑把）；宝顶 |
| **斗栱** | 六种：重栱计心 / 单栱 / 偷心 / **双下昂（唐辽）** / 一斗三升 / 斜拱；八件套层级（栌斗→泥道栱→慢栱→跳头斗→瓜子栱→慢栱→令栱→耍头）；柱头铺作 / **转角铺作**（三向出跳 + 45° 昂）分画法 |
| **柱与墙** | 柱础（覆盆/莲瓣/鼓墩/素方/须弥座）、柱身（圆/八角/方/梭柱）、侧脚、生起、阑额/普拍枋/由额/地栿、槛墙直棂窗/版门/格子门 |
| **构架** | 梁架（抬梁/穿斗）、檩椽、天花（井口/藻井）、传力链（自动推导） |
| **台基** | 素台基 / 须弥座、踏道（垂带/御路）、栏杆、月台、桥台桥面拱券 |
| **视角** | 轴测（可调方位角 c / 俯角 s / 竖向夸张 zk）、正立面、局部取景（`--subject`） |
| **画幅** | 3:4 / 4:3 / 1:1 / 9:16 / 3:2 |
| **成图** | ① 构造关系轴测（编号+图例+比例尺+尺寸注记）② 小红书首图 1080×1440 ③ 照片+分层爆炸 1800×2400 ④ 剖面图（横剖，含构件标注与尺寸链，竖版 1800×2400） |

### 怎么保证画对

- **透明画法**：面按朝向过滤、远→近低 alpha；线分三类（可见实线 / 被遮虚线 / 作者线永不被遮）；
  深度缓冲逐顶点插值（不用面形心，否则大平面会误判）。
- **剖面是真剖切**：Sutherland-Hodgman 裁剪 + 剖切环光栅化泛洪取内部 + 45° 剖面线；
  薄壳（屋面/脊/门窗）只描粗线不填充。
- **构造层**：每个面带 `layer`（1 台基 / 2 柱网墙体 / 3 斗栱额枋 / 4 梁架檩椽 / 5 屋面脊饰），
  爆炸图按 layer 切层，不是按标高硬切。
- **回归**：`scripts/check.py` 20 个样本全渲一遍逐条断言（当前 20/20）。

### 还差什么

见 `references/capability-plan.md`（按能力排批次）。六项旧账各自落在哪：

| 旧账 | 落在哪条主线 |
|---|---|
| 平面图 | **G1 视图族**（缺的不止平面，还有立面；只做剖面撑不起一套图） |
| 料例表（材分→米） | **B1 材分制 + F1 料例表**（先有材分才谈得上换算） |
| 断代词条 | **E1 断代证据高亮**（从文字表变成图上标注） |
| 批量改配色 | **C0 主题 token 化**（把颜色抽成 theme.json，否则体系图做不下去） |
| 翼角放射椽 | **D4**（当年卡在放射方向；现在走"取景放大"这条路，翼角是第一个必须啃的取景对象） |
| 构件级 CAD 导出（DXF/SVG 图层） | **H 可编辑交付**（SVG 已有但没分组，DXF 完全没有；成本低、专业用户最认） |

**编号标注**：v0.7 起坐标由「实际绘制顺序的可见像素」反算（`scripts/fit_callouts.py`），
样本可用 `callout_xy` 手工覆盖；规则见 `references/callouts.md`。

---

## 支持的构件类型

`params.components` 决定画哪一种做法。换一个值，同一座建筑的**时代感**就变了；
画出来的标注也会自动带上类型名（如「柱础（覆盆式）」「正脊鸱尾（唐式）」）。

```json
"params": {
  "components": {
    "column_base":  "fupen",
    "column_shaft": "suo",
    "bracket":      "touxin",
    "arch_beam":    "lan_e",
    "ridge_orn":    "chiwei",
    "steps":        "chuídai"
  }
}
```

| 字段 | 取值 | 画法要点 | 时代 |
|---|---|---|---|
| **column_base** 柱础 | `plain` 素平 | 柱脚一块方石，与柱同宽 | 汉—唐早期、民间 |
| | `fupen` 覆盆 ✅ | 倒扣的浅盆，**侧面是外凸的弧** | 唐—宋官式 |
| | `lianban` 宝装莲瓣 ✅ | 覆盆外再雕一圈下垂莲瓣（12 片） | 唐—宋，佛殿 |
| | `drum` 鼓镜 ✅ | 矮鼓 + 顶面平镜 + 方座 | 明清官式 |
| | `xumizuo` 须弥座式 ✅ | 上下叠涩 + 束腰 | 清，高等级 |
| **column_shaft** 柱身 | `round` 圆柱 | 默认 | 各代 |
| | `octagon` 八角柱 ✅ | 8 段棱柱 | 唐宋石柱、经幢 |
| | `square` 方柱 ✅ | 4 段 | 民间、早期 |
| | `suo` 梭柱 ✅ | 下粗上细、中段略鼓 | 宋以前（重要特征） |
| **bracket** 斗拱 | `yidou3sheng` 一斗三升 ✅ | 栌斗 + 三块横栱，**无出跳** | 汉—唐早期、民间 |
| | `touxin` 偷心造 ✅ | 出跳 2–3 层，**跳头不设横栱** | 唐—辽 |
| | `jixin` 计心造 ✅ | 每跳跳头都有横栱 | 宋—清官式 |
| **arch_beam** 额枋 | `lan_e` 阑额 ✅ | 柱头一道横木，断面近方 | 唐 |
| | `lan_e_pupai` 阑额+普拍枋 ✅ | 阑额上叠一块**更宽更扁**的枋 | 宋—清 |
| | `e_fang` 额枋+由额 ✅ | 上下两道高枋 | 明清 |
| | `di_fu` 加地栿 ✅ | 柱脚之间加横木 | 早期 |
| **ridge_orn** 脊饰 | `none` | 只画正脊本体 | — |
| | `chiwei` 鸱尾 ✅ | 鱼尾形，尾尖**向内**卷，无兽头 | 唐 |
| | `chiwen` 鸱吻 ✅ | 兽头**张口吞脊**，尾短上卷 | 宋—元 |
| | `zhengwen` 正吻 ✅ | 龙形，尾外卷，**背插剑把** | 明清 |
| **steps** 踏道 | `chuídai` 垂带踏跺 ✅ | 两侧斜垂带 | 各代 |
| | `yulu` 御路 ✅ | 中间加一整条斜石 | 明清宫殿 |
| **platform_base** 台基 | `plain` 素台基 | 一整块方台 + 踏跺 | 各代 |
| | `xumizuo` 须弥座 ✅ | 上下叠涩 + **中段内收的束腰** | 高等级建筑 |
| **railing** 栏杆 | `none` | 不画 | — |
| | `shilan` 石栏杆 ✅ | 望柱 + 上枋 + 下枋 + 栏板，**踏道处断开** | 明清宫殿、庙宇 |
| **window** 窗 | `zhiling` 直棂窗 ✅ | 一排竖向棂条，无格心 | 唐宋 |
| | `jian` 槛窗 ✅ | 上半为格心（横竖格），下有槛墙 | 宋—清 |
| | `zhizhai` 支摘窗 ✅ | 上大下小两段，上段可支起 | 明清住宅 |

✅ = 已实现几何；其余见 `references/components.md`。换 `window` 时，页首说明里的「直棂窗」会自动改成「槛窗 / 支摘窗」。

**已经实现的**：屋顶 庑殿 / 歇山 / 悬山 / 攒尖 / 卷棚 / 圆顶 / 重檐；
台基 素台基 / 须弥座；门窗 直棂窗 / 槛窗 / 支摘窗 / 版门 / 格子门；
脊饰 鸱尾（唐）/ 鸱吻（宋）/ 正吻（明清）/ 宝顶；斗拱 六种（含双下昂）。

**还没实现的**：盝顶、十字歇山、平坐转角的完整做法、瓦作分件（筒瓦/板瓦各自成型）、
栏杆的明清细样。要哪一个，先在 issue 里说 —— 或看 `references/roadmap.md`。

---

## 关于 march-aa

一个慢慢长出来的古建技能集合。名字里的 march 是三月，也是「行进」——
不追求一次做完，一章一章往下推。

| 技能 | 做什么 | 状态 |
|---|---|---|
| `march-aa-structure-view` | 透明构造关系图（本仓库） | v0.8.2 |
| `march-aa-exploded-plate` | 分层爆炸图 | v1.1 |

## 许可

- 代码：MIT（见 `LICENSE`）
- 文档与示例图：CC BY 4.0
- 字体：霞鹜文楷 LXGW WenKai，SIL OFL 1.1（见 `assets/fonts/LICENSE-LXGWWenKai.txt`）

> `assets/fonts/LXGWWenKai-Regular.ttf` 有 18MB。不想把字体放进仓库的话：
> `git rm --cached assets/fonts/*.ttf`，脚本会自动回退到系统字体（Mac 苹方/宋体、Windows 微软雅黑、
> Linux Noto），效果略差但不会报错。

## 致谢

形制判读参照梁思成《清式营造则例》与《营造法式》的术语体系；
画法灵感来自建筑分析图传统——把结构画成可以「看进去」的东西。
