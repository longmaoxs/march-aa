# legacy/ · 放弃的方向（留档，不维护）

这里的脚本都跑过、都被否过，**保留是为了不再走一遍同样的路**（教训见 `references/lessons.md`）。
主流程只依赖 `scripts/` 顶层的 11 个脚本。

| 脚本 | 当时想做什么 | 为什么放弃 |
|---|---|---|
| `make_detail_sheet.py` | 构件详图第一版：分件爆炸 + 2D 侧立面（斗栱） | 「根本啥也看不出来」——半透明面无遮挡、构件看不出层次 |
| `elev_dougong.py` / `elev_front.py` | 按《营造法式》材分画斗栱侧样 / 正立面 | 「构件形状都不像」——凭记忆臆造的构件比例与真实铺作差太远 |
| `svgcard.py` / `svg_dougong.py` | 换成 SVG 再画一遍斗栱正立面 | 工具换了，形状没变；问题不在渲染器 |
| `trace_plate.py` / `trace_overlay.py` / `trace_sheet.py` | 在照片上人工描线，再叠回原图 | 照片是 3/4 视角、构件互相遮挡，描出来的是透视线不是正投影 |
| `edge_plate.py` | DoG 提棱线（唯一保留下来可用的：出线稿） | 只能出「线条」，不能出带构件的详图 |
| `axo_detail.py` + `components/dougong.py`、`components/dougong3d.py` | 不透明画家算法轴测 + 材分建模的 3D 斗栱 | 同上：形状不对，3D 也救不回来；`Ortho` 三视图试验件未接主流程 |
| `component_sheet.py` / `make_component_sheet.py` | 把上面几件拼成一页 | 依赖的构件图本身不成立 |
| `make_section_sheet.py` | 图三：双栏 11 条构件页（剖看 + 说明） | 已被 `section.py`（真剖切）取代 |
| `make_photo_sheet.py` | 照片对照页（照片 + 成图并排） | 已被 `make_exploded_pair.py` 的版式吸收 |
| `eave_detail.py` | A3 檐口大样 1:20（剖面 + 翼角平面） | 用户「先放一放」；翼角放射椽方向当时没解 |
| `roof9.py` | 歇山重写的沙盒（只渲屋顶） | 重写完成后并入 `structure_plate.roof_xieshan` |

组件相关的 **示例成图**（`components_eras.jpg`、`components_roof.jpg`、`components_platform.jpg`、
`components_efang.png`、`components_column_base.png`）已挪到 `docs/preview/legacy/`，
和主 README 里的「七类形制」预览分开，避免被当成现行能力。

> 这些脚本依赖 `scripts/` 顶层的模块（`structure_plate` / `archdraw`），单独运行需要
> `sys.path.insert(0, 上一级 scripts)`；`svg_dougong.py` 还依赖同目录的 `svgcard.py`。
