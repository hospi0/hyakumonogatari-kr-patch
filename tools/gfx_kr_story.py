# -*- coding: utf-8 -*-
r"""백물어 이야기 폴더 그림 글자 한글판 (2026-12-06) — 미리보기·출력만(빌드 연결 전)
  SCL_nnn.DAT = 머리 없는 8bpp(폭은 그림마다) + 같은 이름 .PAL(512 B RGB555).
  종류:
    red   — STORY052·059·074 SCL_001~003 검은 바탕 빨간 글(제작자 추신·사건 설명): 줄 자동 검출, 왼쪽 정렬(한 줄짜리는 가운데)
    kuji  — STORY029 SCL_012~020 九字 한 글자 + 손 모양: 크림색 글자 덩어리만 지우고 같은 자리에 한글 한 음절(나눔명조)
    cap   — STORY033 SCL_003 사진 아래 흰 자막(파란 사진 바탕 → inpaint)
  번역 = work/gfx_kr/story.tsv · 출력 work/gfx_kr/out/STORYnnn_SCL_kkk.DAT · 미리보기 work/gfx_kr/preview/ (원본|한글 4배)
  python tools/gfx_kr_story.py [이름...]
"""
import csv, os, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import disc, gfxsurvey as g
from gfx_kr import aa_text, squeeze, stamp, FONT, FONTB, MYEONG, OUT, SC

ITEMS = {}
for st, n, ks, kind in (('STORY052', 1, (1, 2, 3), 'red'), ('STORY059', 1, (1, 2, 3), 'red'), ('STORY074', 1, (1, 2, 3), 'red'),
                        ('STORY029', 0, range(12, 21), 'kuji'), ('STORY033', 0, (3,), 'cap')):
    for k in ks:
        ITEMS['%s_SCL_%03d' % (st, k)] = (n, '/%s/SCL_%03d' % (st, k), kind)


def width(d, P):
    """폭 판정: 윗줄·아랫줄 색 차이가 가장 적은 폭"""
    best = None
    for w in range(32, 321):
        if len(d) % w or len(d) // w < 16:
            continue
        a = np.frombuffer(d, np.uint8).reshape(-1, w)
        sc = np.mean(P[a[1:]] != P[a[:-1]])
        if best is None or sc < best[0]:
            best = (sc, w)
    return best[1]


def tr_load():
    t = {}
    with open(os.path.join(OUT, 'story.tsv'), encoding='utf-8') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            t.setdefault(r['파일'], []).append(r['KO'])
    return t


def lines_of(m, gap=2):
    rows = np.where(m.any(1))[0]; gs = []; s0 = p0 = rows[0]
    for r in rows[1:]:
        if r > p0 + gap:
            gs.append((s0, p0)); s0 = r
        p0 = r
    gs.append((s0, p0))
    return gs


def red(a, P, ko):
    R = P[a].astype(int)
    m = (R[..., 0] >= 64) & (R[..., 1] <= R[..., 0] * 0.25) & (R[..., 2] <= R[..., 0] * 0.25)
    gs = lines_of(m)
    assert len(gs) == len(ko), (len(gs), len(ko))
    bg = np.bincount(a[~m]).argmax(); used = np.unique(a)
    tc = R[m][np.argmax(R[m].sum(1))]
    a2 = a.copy()
    erase = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    a2[erase] = bg
    lh = int(np.median([e - s + 1 for s, e in gs]))
    left = min(np.where(m[s:e + 1].any(0))[0].min() for s, e in gs)
    Wd = a.shape[1]
    for (s, e), t in zip(gs, ko):
        cols = np.where(m[s:e + 1].any(0))[0]; x0, x1 = cols.min(), cols.max()
        al = squeeze(aa_text(t, FONTB, (e - s + 1) - 1 if len(gs) == 1 else lh - 1), Wd - 8 - (left if len(gs) > 1 else 8))
        if len(gs) == 1:
            x = int(round((x0 + x1 + 1) / 2 - al.shape[1] / 2))
        else:
            x = x0 if x0 - left > 8 else left
        x = max(4, min(x, Wd - 4 - al.shape[1]))
        stamp(a2, P, used, al, x, s, tc, shadow=False, bgcol=P[bg])
    return a2


def kuji(a, P, ko):
    R = P[a].astype(int)
    mx = R.max(2); mn = R.min(2)
    m = (mn >= 150) & (mx - mn <= 70)                 # 크림색(채도 낮고 밝음) — 손(주황)은 B 가 낮음
    nl, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)), connectivity=8)
    k = 1 + int(np.argmax(st[1:, 4]))                 # 가장 큰 덩어리 = 글자
    x, y, w, h, _ = st[k]
    glyph = (lab == k) & (R.sum(2) > 120) & ~((R[..., 0] > R[..., 2] + 60) & (R[..., 0] > 120))   # 손 화소 제외
    used = np.unique(a); bg = np.bincount(a.ravel()).argmax()
    hand = (R[..., 0] > R[..., 2] + 60) & (R[..., 0] > 120)
    a2 = a.copy(); a2[(cv2.dilate(glyph.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) & ~hand] = bg
    tc = R[m][np.argmax(R[m].sum(1))]
    gy, gx = np.where(glyph)
    gx0, gx1, gy0, gy1 = gx.min(), gx.max(), gy.min(), gy.max()
    gh, gw = gy1 - gy0 + 1, gx1 - gx0 + 1
    al = aa_text(ko[0], MYEONG, 40)                   # 크게 그려 원래 한자 상자(높이·폭 중 작은 쪽)에 꽉 차게
    r = min(gh / al.shape[0], (gw + 2) / al.shape[1])
    al = np.array(Image.fromarray(al.astype(np.float32)).resize((max(1, round(al.shape[1] * r)), max(1, round(al.shape[0] * r))), Image.LANCZOS)).clip(0, 1)
    al = cv2.dilate(al.astype(np.float32), np.ones((2, 2), np.uint8))   # 획 1화소 굵게(원본 붓 획 두께)
    cx = (gx0 + gx1 + 1) / 2; cy = (gy0 + gy1 + 1) / 2
    stamp(a2, P, used, al, int(round(cx - al.shape[1] / 2)), int(round(cy - al.shape[0] / 2)), tc, shadow=False, bgcol=P[bg])
    return a2


def cap(a, P, ko):
    R = P[a].astype(int)
    mx = R.max(2); mn = R.min(2)
    Y0 = 186                                          # 사진 아래 자막 띠(사진 밝은 화소 제외)
    m = np.zeros(a.shape, bool)
    m[Y0:] = (mn[Y0:] >= 150) & (mx[Y0:] - mn[Y0:] <= 60)
    nl, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    for i in range(1, nl):
        if st[i, 4] < 3:
            m[lab == i] = False
    ys, xs = np.where(m); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    erase = cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    img = R.astype(np.uint8)[..., ::-1].copy()
    fill = cv2.inpaint(img, erase.astype(np.uint8), 4, cv2.INPAINT_TELEA)[..., ::-1].astype(int)
    used = np.unique(a); PU = P[used].astype(int)
    a2 = a.copy()
    pts = fill[erase]; a2[erase] = used[((pts[:, None, :] - PU[None]) ** 2).sum(2).argmin(1)]
    tc = R[m][np.argmax(R[m].sum(1))]
    al = squeeze(aa_text(ko[0], FONTB, y1 - y0 - 1), a.shape[1] - 8 - x0 + 20)
    x = int(round((x0 + x1 + 1) / 2 - al.shape[1] / 2)); x = max(4, min(x, a.shape[1] - 4 - al.shape[1]))
    # 바탕이 사진이라 섞을 바탕색 = 지운 뒤 그 화소 색 → 한 화소씩
    h, w = al.shape
    for yy, xx in zip(*np.where(al >= 0.1)):
        Y, X = y0 + yy, x + xx
        if Y >= a.shape[0] or X >= a.shape[1]:
            continue
        t = al[yy, xx]; col = tc * t + P[a2[Y, X]] * (1 - t)
        a2[Y, X] = used[((PU - col) ** 2).sum(1).argmin()]
    return a2


def preview(n, a, a2, P):
    hgt, Wd = a.shape
    o = Image.fromarray(P[a].astype(np.uint8)); k = Image.fromarray(P[a2].astype(np.uint8))
    S = Image.new('RGB', (Wd * SC * 2 + 8, hgt * SC + 20), (40, 40, 40))
    S.paste(o.resize((Wd * SC, hgt * SC), Image.NEAREST), (0, 20)); S.paste(k.resize((Wd * SC, hgt * SC), Image.NEAREST), (Wd * SC + 8, 20))
    d = ImageDraw.Draw(S); lf = ImageFont.truetype(FONTB, 14)
    d.text((4, 2), n + '  원본', font=lf, fill=(255, 255, 0)); d.text((Wd * SC + 12, 2), n + '  한글', font=lf, fill=(255, 255, 0))
    return S


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    t = tr_load()
    names = sys.argv[1:] or list(ITEMS)
    for n in names:
        dn, base, kind = ITEMS[n]
        d = disc.read(dn, base + '.DAT'); P = g.pal(disc.read(dn, base + '.PAL')).astype(int)
        w = width(d, P); a = np.frombuffer(d, np.uint8).reshape(-1, w).copy()
        a2 = {'red': red, 'kuji': kuji, 'cap': cap}[kind](a, P, t[n])
        nb = a2.astype(np.uint8).tobytes(); assert len(nb) == len(d)
        open(os.path.join(OUT, 'out', n + '.DAT'), 'wb').write(nb)
        preview(n, a, a2, P).save(os.path.join(OUT, 'preview', n + '.png'))
        print(n, '폭', w, '바뀐 화소', int((a2 != a).sum()))


if __name__ == '__main__':
    main()
