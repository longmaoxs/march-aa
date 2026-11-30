#!/usr/bin/env python3
"""一条命令出全套正稿页（1800×2400）：结构平面 / 正立面 / 侧立面 / 剖面 / 铺作。

用法：
  python scripts/make_all.py --json assets/samples/nanchansi.json --outdir out/pages
"""
import argparse, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument('--json', required=True)
ap.add_argument('--outdir', default='out/pages')
ap.add_argument('--pick', default='斗拱[5]')
ap.add_argument('--section-axis', default='x')
ap.add_argument('--section-at', default='0')
a = ap.parse_args()
out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
PY_ = sys.executable

TITLE = '南禅寺大殿 · 唐'
jobs = [
    ('结构平面', [str(HERE / 'plan.py'), '--json', a.json, '--out', str(out / 'plan.png'),
                  '--sheet', '--title', TITLE, '--sub', '结构平面（剖切标高 2.20 m，向 −z 看）']),
    ('正立面', [str(HERE / 'elevation.py'), '--json', a.json, '--out', str(out / 'elev_front.png'),
                '--view', 'front', '--sheet', '--title', TITLE,
                '--sub', '正立面（向 −y 看）· 材分° 16.5 mm']),
    ('侧立面', [str(HERE / 'elevation.py'), '--json', a.json, '--out', str(out / 'elev_side.png'),
                '--view', 'side', '--sheet', '--title', TITLE,
                '--sub', '侧立面（向 −x 看）· 材分° 16.5 mm']),
    ('剖面', [str(HERE / 'section.py'), '--json', a.json, '--out', str(out / 'section.png'),
               '--axis', a.section_axis, '--at', a.section_at,
               '--size', '1800x2400', '--title', TITLE + '　横剖面']),
    ('铺作', [str(HERE / 'make_puzuo_page.py'), '--json', a.json, '--out', str(out / 'puzuo.png'),
               '--pick', a.pick, '--title', TITLE]),
]
for name, cmd in jobs:
    r = subprocess.run([PY_] + cmd, capture_output=True, text=True)
    tail = (r.stdout or r.stderr).strip().splitlines()[-1:] or ['']
    print(('%-6s %s' % (name, 'ok' if r.returncode == 0 else 'FAIL')), tail[0])
