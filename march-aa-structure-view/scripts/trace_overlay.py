"""把人工描的折线叠回照片上，逐件校形（描线流程的校验步）。"""
import argparse, json, os, sys
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument('--photo', default='/tmp/sh/s2.jpg')
ap.add_argument('--json', default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                               'assets/components/dougong_trace.json'))
ap.add_argument('--out', default='/tmp/overlay.png')
a = ap.parse_args()

data = json.load(open(a.json, encoding='utf-8'))
im = Image.open(a.photo).convert('RGB')
d = ImageDraw.Draw(im)
col = (255, 40, 40)
for part in data['parts']:
    for poly in part['polys']:
        pts = [(x, y) for x, y in poly]
        d.line(pts + [pts[0]], fill=col, width=3)
    cx = sum(x for p in part['polys'] for x, _ in p) / max(1, sum(len(p) for p in part['polys']))
    cy = sum(y for p in part['polys'] for _, y in p) / max(1, sum(len(p) for p in part['polys']))
    d.text((cx, cy), part['no'], fill=(0, 90, 255))
im.save(a.out)
print('saved', a.out)
