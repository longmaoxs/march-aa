<p align="center">
  <img src="march-aa-structure-view/assets/brand/wordmark.png" alt="march-aa" width="720">
</p>

<p align="center">
  <b>把中国古建拆成可以画、可以算、可以讲清楚的结构</b><br>
  <sub>一个慢慢长出来的古建技能集合 · 参数化 · 不生成 AI 图</sub>
</p>

---

## 名字

**march-aa** 是我给古建相关技能起的项目名：

- **march** —— 三月，也是「行进、稳步推进」的意思；
- **aa** —— *ancient architecture*，古建。

不追求一次做完，一章一章往下推。

## 技能

| 技能 | 做什么 | 状态 |
|---|---|---|
| [`structure-view`](march-aa-structure-view/) | **透明构造关系图 + 分层爆炸 + 剖面**：一套模型出四张图，讲构件怎么搭、力怎么传、尺寸多少 | **v0.8.0** |
| `exploded-plate` | **分层爆炸图**：把屋顶、斗拱、柱网一层层拆开，讲每层长什么样 | v1.1 · 待迁入 |

两个技能是姊妹篇：**一个透视看关系，一个拆开看构造**。

## 看一张图

<p align="center">
  <img src="march-aa-structure-view/docs/preview/overview.jpg" alt="七类古建的构造关系图" width="100%">
</p>

## 共同的方法

三条对所有技能都成立的约束：

1. **不生成 AI 图**。构件的数量、层数、搭接关系必须可数、可核、可复算——改一个参数就重排，而不是重抽一次。
2. **用制图语言，不用渲染语言**。白模 + 线重分级 + 朱红配额；一张图的信息靠线型分层承载，不靠光影。
3. **术语用古建原名**。额枋、斗拱、挂落、平坐、腰檐、山花、撒头、金柱——不用「屋顶」「柱子」这种泛称顶替标注。

## 快速开始

```bash
cd march-aa-structure-view
pip install -r requirements.txt
python scripts/structure_plate.py --json assets/samples/ting_square_2eave.json --out out/ting.png
```

详见 [structure-view 的 README](march-aa-structure-view/README.md)；
[`references/algorithms.md`](march-aa-structure-view/references/algorithms.md) 是算法与画法的说明书（27 章）。

## 现在能出什么

一套模型，四种出法（同一个 `job.json`）：

| 图 | 讲什么 | 尺寸 |
|---|---|---|
| 构造关系轴测 | 构件怎么搭、被谁挡住、力往哪传 | 2400×3200 等 |
| 小红书首图 | 一张图说清「这是哪座、为什么值得看」 | 1080×1440 |
| 照片 + 分层爆炸 | 台基 → 柱网 → 斗栱额枋 → 屋顶，逐层独立 | 1800×2400 |
| 剖面图 | 真剖切，标出通高 / 柱高 / 斗栱高 / 进深 | 2400×1700 或 1800×2400 竖版 |

回归 `scripts/check.py`：20 个样本 20/20。批量 `scripts/batch.py`：全量 66 项。

## 路线图

- ~~**0.5**~~ 七类形制可出图、透明画法与版式稳定。
- ~~**0.6–0.7**~~ 标注锚点、鸱尾咬合、门窗对位、斗栱连续横带；`exploded-plate` 的分层逻辑并入。
- ~~**0.8.0**~~（当前，2026-11-29）双下昂 / 横栱八件套 / 举折 / 推山 / 侧脚生起 / 构造层与传力链 / **剖面图** / 四图统一 / 批量出图。
- **1.0** 料例表（材分° → 米）、断代词条、平面图、瓦作分件；文档、样本、校验齐全到可以给别人用。

详见 [`structure-view/references/roadmap.md`](march-aa-structure-view/references/roadmap.md)。

## 许可

- 代码：MIT（见 [`LICENSE`](LICENSE)）
- 文档与示例图：CC BY 4.0
- 字体：霞鹜文楷 LXGW WenKai，SIL OFL 1.1

## 致谢

形制判读参照梁思成《清式营造则例》与《营造法式》的术语体系；
画法灵感来自建筑分析图传统——把结构画成可以「看进去」的东西。
