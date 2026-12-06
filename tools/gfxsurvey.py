# -*- coding: utf-8 -*-
"""그림 조사용: «팔레트 512 B(RGB555 BE) + 8bpp 화소» 파일을 폭 자동 추정으로 PNG 로 (work/gfx_survey/<폴더>/)
   python tools/gfxsurvey.py <디스크0/1> <폴더접두 예: /OPENING/> [파일...]"""
import os, struct, sys
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import disc


def pal(b):
    v = np.frombuffer(b[:512], '>u2').astype(int)
    return np.stack([(v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3], 1).astype(np.uint8)


def best_width(px):
    a = np.frombuffer(px, np.uint8).astype(int); best = None
    for w in range(64, 705, 8):
        h = len(a) // w
        if h < 16:
            continue
        m = a[:w * h].reshape(h, w)
        s = np.mean(m[1:] != m[:-1])
        if best is None or s < best[0]:
            best = (s, w)
    return best[1] if best else 320


def render(b, w=None):
    P = pal(b); px = b[512:]
    w = w or best_width(px); h = len(px) // w
    a = np.frombuffer(px[:w * h], np.uint8).reshape(h, w)
    return Image.fromarray(P[a]), w


def sheet(items, out, cw=320):
    ims = []
    for nm, im in items:
        r = min(1, cw / im.width); im2 = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))))
        ims.append((nm, im2))
    cols = 5; rows = []
    for i in range(0, len(ims), cols):
        rows.append(ims[i:i + cols])
    H = sum(max(im.height for _, im in r) + 16 for r in rows)
    S = Image.new('RGB', (cols * cw, H), (40, 40, 40)); d = ImageDraw.Draw(S); y = 0
    for r in rows:
        for k, (nm, im) in enumerate(r):
            S.paste(im, (k * cw, y + 16)); d.text((k * cw + 4, y + 2), nm, fill=(255, 255, 0))
        y += max(im.height for _, im in r) + 16
    S.save(out)


if __name__ == '__main__':
    n = int(sys.argv[1]); pre = '/' + sys.argv[2].strip('/') + '/' if sys.argv[2].strip('/') else '/'
    fs = disc.files(n)
    names = [p for p in sorted(fs) if p.startswith(pre) and p.endswith('.DAT')]
    if len(sys.argv) > 3:
        names = [pre + x for x in sys.argv[3:]]
    od = os.path.join(ROOT, 'work', 'gfx_survey', pre.strip('/').replace('/', '_') or 'root'); os.makedirs(od, exist_ok=True)
    items = []
    with open(disc.bin_path(n), 'rb') as fh:
        for p in names:
            b = disc.rd(fh, *fs[p])
            if len(b) < 1024 or not (b[0] & 0x80 or b[:2] == b'\0\0'):
                continue
            try:
                im, w = render(b)
            except Exception as e:
                continue
            nm = p.split('/')[-1][:-4] + ' w%d' % w
            im.save(os.path.join(od, p.split('/')[-1][:-4] + '.png')); items.append((nm, im))
    sheet(items, os.path.join(od, '_sheet.png'))
    print(od, len(items))
