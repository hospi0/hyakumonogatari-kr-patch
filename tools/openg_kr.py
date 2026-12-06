# -*- coding: utf-8 -*-
r"""백물어 오프닝 세로 로고 (2026-12-06, 하스피 «내가 준 거 세로 배치») — OPENING/OPEN_G.DAT 셋째 그림(512 B 팔레트 + 320×224, 파란 0 = 투명)
  원본: 큰 칸 百物語 x121~199 y9~219 · 작은 칸 古伝降霊術 x213~248 y5~139 · 회색 16단(0 파랑, 15 검정).
  하스피 로고(work/gfx_survey/07a25453-….png)를 음절로 잘라(잉크 세로 틈) 칸마다 같은 배율로 위아래로 쌓음(원본 칸 범위 밖 0).
  --red : 팔레트 1~14 를 로고 빨강 14색(k-means)으로, 15 = 검정 그림자(타이틀과 같은 오른쪽 아래 1px) — 아니면 회색 먹(원본 팔레트 그대로)
  출력 work/gfx_kr/out/OPEN_G.DAT · 미리보기 work/gfx_kr/preview/OPEN_G_2[_빨강].png"""
import os, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import disc, gfxsurvey as g, gfx_kr as G
SRC = os.path.join(ROOT, 'work', 'gfx_survey', '07a25453-9517-41a2-88d5-d878340d6cdb.png')
SZ = 72192
COLS = [  # (원본 칸 x0,x1,y0,y1), 로고 줄 y 범위, 음절 x 범위
    ((121, 200, 9, 220), (320, 860), [(106, 525), (571, 1012), (1044, 1429)]),
    ((213, 249, 5, 140), (100, 320), [(93, 236), (237, 368), (387, 529), (534, 657), (664, 818)]),
]


def main():
    red = '--red' in sys.argv
    allb = disc.read(0, '/OPENING/OPEN_G.DAT'); b = allb[2 * SZ:3 * SZ]
    P = g.pal(b).astype(int); a = np.frombuffer(b[512:], np.uint8).reshape(224, 320)
    im = cv2.imread(SRC)[..., ::-1].astype(np.float32)
    al = 1 - np.clip((im[..., 1] - np.maximum(im[..., 0], im[..., 2]) - 60) / 80, 0, 1)
    A = np.zeros((224, 320), np.float32); C = np.zeros((224, 320, 3), np.float32)
    for (x0, x1, y0, y1), (ly0, ly1), sy in COLS:
        crops = []
        for sx0, sx1 in sy:
            k = al[ly0:ly1, sx0:sx1] > 0.5; ys, xs = np.where(k)
            sl = (slice(ly0 + ys.min(), ly0 + ys.max() + 1), slice(sx0 + xs.min(), sx0 + xs.max() + 1))
            crops.append((al[sl], im[sl]))
        mw = max(c[0].shape[1] for c in crops); sh = sum(c[0].shape[0] for c in crops)
        gap0 = 3
        s = min((x1 - x0) / mw, (y1 - y0 - gap0 * (len(crops) - 1)) / sh)
        hs = [round(c[0].shape[0] * s) for c in crops]
        gap = ((y1 - y0) - sum(hs)) / (len(crops) - 1)
        y = y0
        for (ca, cc), h in zip(crops, hs):
            w = round(ca.shape[1] * s); x = x0 + ((x1 - x0) - w) // 2; yy = round(y)
            ra = cv2.resize(ca, (w, h), interpolation=cv2.INTER_AREA)
            rc = cv2.resize(cc * ca[..., None], (w, h), interpolation=cv2.INTER_AREA) / np.maximum(ra, 1e-6)[..., None]
            A[yy:yy + h, x:x + w] = ra; C[yy:yy + h, x:x + w] = rc
            y += h + gap
    on = A >= 0.5
    box = np.zeros((224, 320), bool)
    for (x0, x1, y0, y1), _, _ in COLS:
        box[y0:y1, x0:x1] = True
    na = np.zeros((224, 320), np.uint8); P2 = P.copy()
    if red:
        px = C[on].astype(np.float32)
        _, lab, cen = cv2.kmeans(px, 14, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5), 4, cv2.KMEANS_PP_CENTERS)
        order = np.argsort(cen.sum(1))[::-1]                      # 밝은 것부터 1..14
        rank = np.empty(14, int); rank[order] = np.arange(14)
        for i, c in enumerate(cen[order]):
            P2[1 + i] = (np.round(c / 8) * 8).clip(0, 248)
        P2[15] = (0, 0, 0)
        na[on] = 1 + rank[lab.ravel()]
        ink = on; shm = np.zeros_like(ink)
        for dx, dy in ((1, 1), (1, 0), (0, 1)):
            shm |= np.roll(np.roll(ink, dy, 0), dx, 1)
        na[shm & ~ink & box] = 15
    else:
        lum = C[on] @ np.array([0.299, 0.587, 0.114], np.float32)
        lo, hi = np.percentile(lum, 75), np.percentile(lum, 99.5)    # 원본 먹 = 75% 새까맣고 나머지 회색 결(~72)
        v = np.clip((lum - lo) / max(hi - lo, 1), 0, 1) * 64
        greys = np.array([i for i in range(1, 16)]); gv = P[greys][:, 0]
        na[on] = greys[np.abs(v[:, None] - gv[None]).argmin(1)]
    assert not (na[~box] != 0).any(), '원본 칸 밖 화소'
    hdr = b''.join(int((c[0] >> 3) | ((c[1] >> 3) << 5) | ((c[2] >> 3) << 10)).to_bytes(2, 'big') for c in P2) if red else b[:512]
    if red:  # 원래 비트 순서 확인: g.pal 로 되읽어 같은지
        assert (g.pal(hdr + b[512:]).astype(int)[:16] == P2[:16]).all(), '팔레트 쓰기 형식'
        hdr = hdr[:32] + b[32:512]
    nb = hdr + na.tobytes(); assert len(nb) == SZ
    new = allb[:2 * SZ] + nb + allb[3 * SZ:]
    os.makedirs(os.path.join(G.OUT, 'out'), exist_ok=True)
    open(os.path.join(G.OUT, 'out', 'OPEN_G.DAT'), 'wb').write(new)
    o = Image.fromarray(P[a].astype(np.uint8)); k = Image.fromarray(g.pal(nb).astype(int)[na].astype(np.uint8))
    SC = 4; S = Image.new('RGB', (320 * SC * 2 + 8, 224 * SC + 20), (40, 40, 40))
    S.paste(o.resize((320 * SC, 224 * SC), Image.NEAREST), (0, 20)); S.paste(k.resize((320 * SC, 224 * SC), Image.NEAREST), (320 * SC + 8, 20))
    d = ImageDraw.Draw(S); lf = ImageFont.truetype(G.FONTB, 14)
    d.text((4, 2), 'OPEN_G 세로 로고  원본', font=lf, fill=(255, 255, 0)); d.text((320 * SC + 12, 2), '한글' + (' (빨강)' if red else ' (먹)'), font=lf, fill=(255, 255, 0))
    S.save(os.path.join(G.OUT, 'preview', 'OPEN_G_2_빨강.png' if red else 'OPEN_G_2.png'))
    print('세로 로고', '빨강' if red else '먹', '칠한 화소', int(on.sum()), '(원본 %d)' % int((a != 0).sum()))


if __name__ == '__main__':
    main()
