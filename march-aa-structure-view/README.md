<p align="center">
  <img src="assets/brand/wordmark.png" alt="march-aa · 古建构造技能" width="720">
</p>

<p align="center">
  <b>把一张古建照片，变成一张能讲清「它怎么站住」的透明构造图</b><br>
  <sub>v0.9.3 · 参数化矢量 · 不生成 AI 图 · 覆盖 亭 / 廊 / 殿堂 / 楼阁 / 塔 / 门 / 桥</sub>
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
| 7 | **斗拱**：柱头铺作 / 转角铺作 / 一斗三升 / 斜拱，逐跳尺寸与"为什么转角要更长" |
| 8–9 | 梁架与四种屋面（含歇山三组面、翼角起翘公式、标高链） |
| 10–11 | 墙门窗、拱券 |
| 12–13 | 编号三条铁律、版式与字号缩放 |
| 14–16 | 爆炸图切层与透明度补偿、首图、回归自检 |
| 17 | **参数 → 影响哪根构件**的速查表（改参数前先查这张） |
| 18 | 下昂剖面 `_ang_profile`、横栱八件套叠加次序 |
| 19 | 侧脚 / 生起公式、举折 `curve=P` 与推山 |
| 20 | 构造层 `layer` 表、构件拓扑 `graph_from_faces`、传力链 `auto_chain` |
| 21 | 剖切算法（Sutherland–Hodgman + 掩膜泛洪 + 剖面线） |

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
python scripts/batch.py --out out/batch            # 54 项，四种图
python scripts/batch.py --only nanchansi,sansheng  # 只跑两个
python scripts/batch.py --skip exploded,section    # 跳过某几种
```

每个样本产出 `_plate.png`（结构图）/ `_cover.jpg`（首图）/ `_exploded.png`（有照片才出）/ `_section.png`；
单项失败不中断，末尾打 PASS/FAIL 汇总表。

跑回归：`python3 scripts/check.py`（20 个样本全渲一遍，逐条断言 QA 行为 OK）。

## 目录

```
├── SKILL.md                  # 技能说明（AI 读的入口）
├── README.md                 # 你正在看的
├── CHANGELOG.md
├── scripts/
│   ├── structure_plate.py    # 几何 + 画法 + 版式（单文件，无外部依赖除 numpy/Pillow）
│   ├── make_cover.py         # 小红书首图（按 references/cover-style.md 出 1080×1440）
│   ├── make_exploded_pair.py # 照片 + 分层爆炸双栏（按构造层切）
│   ├── section.py            # 剖面图（真实剖切 + 剖面线）
│   ├── batch.py              # 批量出图（四种图 × 全部样本）
│   └── analyze_photo.py      # 照片测量（只量尺，不下结论）
├── references/
│   ├── algorithms.md        # 构件算法 · 画法 · 绘制次序（改代码前先读）
│   ├── roadmap.md           # 能力盘点与扩展路线（能画什么 / 差什么 / 下一步）
│   ├── cover-style.md        # 「拆开」封面规范（版式/色值/取景/自检清单）
│   ├── series-plan.md        # 「拆开一座古建」系列规划（选谁/先做谁/节奏）
│   ├── lessons.md            # 踩坑清单（24 条，按返工次数排序）+ 交付前自检
│   ├── schema.md             # job.json 字段
│   ├── style.md              # 颜色 / 线重 / 字号 / 版式
│   ├── typology.md           # 形制判定
│   ├── photo-to-json.md      # 照片 → 形制 的流程
│   └── families/             # 七类各自的做法与参数
├── assets/
│   ├── samples/              # 20 个可跑的 job.json
│   ├── brand/                # logo（svg / png）
│   └── fonts/                # 霞鹜文楷（OFL）
└── out/                      # 本地出图（已 gitignore，不进仓库）
```

> 示例成图不放在仓库里，见 `docs/preview/`；`out/` 是本地跑出来的输出目录，已被 `.gitignore` 忽略。

## 现在做到哪了（v0.9.3）

**能用的**：七类形制都能出图（含五孔石拱桥）；轴测与正立面两种视角；构件编号 + 作用注 +
画法图例 + 比例尺 + 尺寸注记；4 种画幅（3:4 / 1:1 / 4:3 / 9:16）；照片→形制的前五步；
照片卡按原图比例显示（横图不会被裁成竖版）。

**v0.9 起还能**：双下昂（唐辽）与横栱八件套、侧脚生起、举折曲线与推山参数、
构造层 `layer` 驱动的爆炸切层、构件拓扑与自动传力链、真实剖切剖面图、一条命令批量出图。

**编号标注**：v0.7 起坐标由「实际绘制顺序的可见像素」反算（`scripts/fit_callouts.py`），
样本可用 `callout_xy` 手工覆盖；规则见 `references/callouts.md`。

**还差的**（完整清单见 [`references/roadmap.md`](references/roadmap.md)）：

- 五孔桥的图版式偏空（40 m 长的桥放进 4:3 只占中间一条）；
- 山花/博风板的真实厚度、瓦作（筒瓦板瓦分件）还没做；
- 平面图、构件详图（斗拱大样）未做；
- 其余样本还没逐个跑 `fit_callouts` 补坐标；
- `hall_qing` 的编号锚点自身聚堆（16 朵斗拱挨太近）。

## 关于 march-aa

一个慢慢长出来的古建技能集合。名字里的 march 是三月，也是「行进」——
不追求一次做完，一章一章往下推。

| 技能 | 做什么 | 状态 |
|---|---|---|
| `march-aa-structure-view` | 透明构造关系图（本仓库） | v0.9.3 |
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

**还没实现的**：屋顶形式只覆盖庑殿 / 歇山 / 悬山 / 攒尖，
卷棚、盝顶、十字歇山、重檐组合、须弥座台基、门窗细样（直棂窗之外的槛窗/支摘窗）
都还只有文字说明。要哪一个，先在 issue 里说。
