#!/usr/bin/env python3
"""C4 · 批量出图：把 assets/samples/*.json 一次渲出四种图。

    python scripts/batch.py --out out/batch
    python scripts/batch.py --only nanchansi,sansheng --skip exploded

每种样本产出：
    <name>_plate.png      构造关系轴测（结构图）
    <name>_cover.jpg      小红书首图 1080×1440
    <name>_exploded.png   照片 + 分层爆炸（有 photo 才出）
    <name>_section.png    剖面（横剖 x=0，16:9 横幅）
    <name>_section_v.png  剖面竖版 1800×2400（小红书 4:3 竖幅）

失败不中断，最后打印 PASS/FAIL 汇总表。
"""
import argparse
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PYEXE = sys.executable


def run(argv):
    p = subprocess.run([PYEXE] + argv, cwd=os.path.dirname(HERE),
                       capture_output=True, text=True)
    if p.returncode != 0:
        return False, (p.stderr or p.stdout).strip().splitlines()[-1:] or ['?']
    return True, p.stdout.strip().splitlines()[-1:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--samples', default=os.path.join(HERE, '..', 'assets', 'samples'))
    ap.add_argument('--out', default='out/batch')
    ap.add_argument('--only', default='')
    ap.add_argument('--skip', default='')
    a = ap.parse_args()

    only = [s.strip() for s in a.only.split(',') if s.strip()]
    skip = {s.strip() for s in a.skip.split(',') if s.strip()}
    os.makedirs(a.out, exist_ok=True)

    rows = []
    for jf in sorted(glob.glob(os.path.join(a.samples, '*.json'))):
        name = os.path.splitext(os.path.basename(jf))[0]
        if only and name not in only:
            continue
        job = json.load(open(jf, encoding='utf-8'))
        photo = None
        rel = job.get('photo')
        if rel:
            cand = os.path.join(os.path.dirname(jf), os.path.basename(rel))
            if os.path.exists(cand):
                photo = cand

        jobs = []
        if 'svg' not in skip:
            jobs.append(('svg', ['scripts/to_svg.py', '--json', jf,
                                 '--out', os.path.join(a.out, name + '.svg')]))
        if 'plate' not in skip:
            jobs.append(('plate', ['scripts/structure_plate.py', '--json', jf,
                                   '--out', os.path.join(a.out, name + '_plate.png')]))
        if 'cover' not in skip:
            jobs.append(('cover', ['scripts/make_cover.py', '--json', jf,
                                   '--out', os.path.join(a.out, name + '_cover.jpg')]))
        if 'exploded' not in skip and photo:
            jobs.append(('exploded', ['scripts/make_exploded_pair.py', '--json', jf,
                                      '--photo', photo, '--v2',
                                      '--out', os.path.join(a.out, name + '_exploded.png')]))
        if 'section' not in skip and job.get('family') in ('dian', 'tang', 'song', 'qing'):
            jobs.append(('section', ['scripts/section.py', '--json', jf,
                                     '--axis', 'x', '--at', '0',
                                     '--out', os.path.join(a.out, name + '_section.png')]))
            # 竖版 4:3，供小红书用（标注引线在竖版里另有一套版式）
            jobs.append(('section_v', ['scripts/section.py', '--json', jf,
                                       '--axis', 'x', '--at', '0', '--size', '1800x2400',
                                       '--out', os.path.join(a.out, name + '_section_v.png')]))

        for tag, argv in jobs:
            ok, msg = run(argv)
            rows.append((name, tag, ok, msg[0] if msg else ''))
            print(('  ok   ' if ok else '  FAIL ') + '%-18s %-9s %s' % (name, tag, msg[0] if msg else ''))

    bad = [r for r in rows if not r[2]]
    print('\n%d 项：%d 通过 / %d 失败' % (len(rows), len(rows) - len(bad), len(bad)))
    for name, tag, ok, msg in bad:
        print('  FAIL %s %s — %s' % (name, tag, msg))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
