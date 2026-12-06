# -*- coding: utf-8 -*-
r"""백물어 그림 글자 한글화 — OPENING 320×224 화면 (2026-12-06)
  그림 = 팔레트 512 B(RGB555 BE) + 320×224 8bpp (72,192 B, 크기 그대로 제자리).
  1) 원문 글자 화소(글자색 판정) + 둘레(그림자·안티에일리어스) → 바탕 메우기(검은 바탕 = 바탕 번호, 사진 바탕 = cv2 inpaint)
  2) 한글 = 나눔고딕(AA) 원문 줄 높이에 맞춘 크기, 원문 줄 자리·정렬(가운데/왼쪽) 그대로, 넘치면 옆으로만 좁힘
  3) RGB 합성 → 그 그림이 «쓰는» 팔레트 번호 중 가장 가까운 색(팔레트 안 바꿈), 손댄 화소만 바뀜
  번역 = work/gfx_kr/opening.tsv (파일·줄·JP·KO)
  출력 = work/gfx_kr/out/<이름>.DAT + work/gfx_kr/preview/<이름>.png (원본|한글 2배)
  python tools/gfx_kr.py [이름...]
"""
import csv, os, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import disc, gfxsurvey as g

W, H = 320, 224
FONT = r'C:\claude\utils\font\nanum-gothic\NanumGothic.ttf'
FONTB = r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf'
BRUSH = r'C:\claude\utils\font\nanumbrushscript\NanumBrushScript-Regular.ttf'
OUT = os.path.join(ROOT, 'work', 'gfx_kr')

# 화면 설정: col = 글자색 판정('red'/'white'), lines = (첫 줄 위, 줄 간격, 줄 수, 글자 높이),
#            align = 'c'/'l', box = 한글이 들어갈 x 범위, keep = 지우지 않을 사각형(영문 등), shadow = (dx,dy)
CFG = {
    'DISK1TO2': dict(col='red', lines=(36, 23, 7, 16), align='l', box=(20, 304)),
    'DOWN':     dict(col='red', lines=(81, 20.5, 3, 17), align='c', box=(20, 300), shadow=(1, 1), bold=True),
    'UP':       dict(col='red', lines=(81, 20.5, 3, 17), align='c', box=(20, 300), shadow=(1, 1), bold=True),
    'FUTODOKI': dict(col='red', lines=(44, 22, 6, 15), align='l', box=(20, 304)),
    'IKINARI':  dict(col='red', lines=(47, 33.7, 4, 16), align='l', box=(20, 304)),
    'JOKAN':    dict(col='red', lines=(101, 20, 1, 19), align='c', box=(20, 300), shadow=(2, 2), bold=True, strict=True),
    'KEIKOKU0': dict(col='red', lines=(21, 17, 9, 12), align='l', box=(20, 304), keep=[(200, 183, 320, 205)]),
    'MEMORY2':  dict(col='red', lines=(70, 18, 5, 12), align='l', box=(20, 300), keep=[(0, 30, 320, 62)],
                     words=(167, 14, 2)),
    'SINKI':    dict(col='white', lines=(61, 17.2, 6, 13), align='c', box=(16, 304), shadow=(1, 1), grow=9),
    'WARNING1': dict(col='red', lines=(33, 18, 9, 12), align='c', box=(62, 258)),
    'WARNING2': dict(col='red', lines=(32, 18, 9, 12), align='c', box=(62, 258)),
    'WARNING3': dict(col='red', lines=(44, 15.1, 9, 12), align='c', box=(62, 258)),
    'WARNING4': dict(col='red', lines=(45, 15, 9, 12), align='c', box=(62, 258)),
}


def load(n):
    b = disc.read(0, '/OPENING/%s.DAT' % n)
    return b, g.pal(b).astype(int), np.frombuffer(b[512:], np.uint8).reshape(H, W).copy()


def tsv():
    t = {}
    for fn in ('opening.tsv', 'scroll.tsv', 'stitle.tsv'):
        with open(os.path.join(OUT, fn), encoding='utf-8') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                t.setdefault(r['파일'], {})[int(r['줄'])] = (r['JP'], r['KO'])
    return t


def text_mask(R, col):
    r, gg, bb = R[..., 0], R[..., 1], R[..., 2]
    if col == 'red':
        return (r >= 64) & (gg <= r * 0.25) & (bb <= r * 0.25)
    return (np.maximum(r, bb) >= 90) & (gg >= np.maximum(r, bb) * 0.75)


def fit_font(h, bold):
    """한글 «한» 잉크 높이가 h 가 되는 가장 큰 크기"""
    best = None
    for s in range(8, 40):
        f = ImageFont.truetype(FONTB if bold else FONT, s)
        bx = f.getbbox('한글')
        if bx[3] - bx[1] <= h:
            best = (s, f)
    return best[1]


def norm(t):
    return t.replace('・', '·').replace('？', '?').replace('！', '!')


def draw_line(t, f):
    """AA 글자 → (알파 배열, 잉크 위 오프셋)"""
    t = norm(t)
    bx = f.getbbox(t); w = bx[2] - bx[0] + 2; h = f.size * 2
    im = Image.new('L', (w, h)); ImageDraw.Draw(im).text((-bx[0] + 1, 0), t, font=f, fill=255)
    a = np.array(im).astype(float) / 255
    ys = np.where(a.max(1) > 0)[0]
    return a, f.getbbox('한')[1]


def build(n, tr):
    c = CFG[n]
    b, P, a = load(n)
    R = P[a].astype(float)
    m = text_mask(R, c['col'])
    for x0, y0, x1, y1 in c.get('keep', []):
        m[y0:y1, x0:x1] = False
    y0, pitch, nl, lh = c['lines']
    band = np.zeros_like(m); band[max(0, int(y0) - 3):int(y0 + (nl - 1) * pitch + lh + 4)] = True
    if 'words' in c:
        band[c['words'][0] - 3:c['words'][0] + c['words'][1] + 4] = True
    m &= band
    if c.get('strict'):
        m &= (R[..., 0] >= 200) & (R[..., 1] <= 24) & (R[..., 2] <= 24)
    if n.startswith('WARNING'):
        # 촛불(주황·노랑)은 G 가 큼 → 순수 빨강만
        m &= (R[..., 1] <= R[..., 0] * 0.15) & (R[..., 2] <= R[..., 0] * 0.15)
    # 원문 줄별 x 범위(정렬 기준)
    spans = []
    for i in range(nl):
        top = int(round(y0 + i * pitch))
        cols = np.where(m[top:top + lh].any(0))[0]
        spans.append((top, cols.min(), cols.max()) if len(cols) else (top, 160, 160))
    k = c.get('grow', 5)
    erase = cv2.dilate(m.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
    used = np.unique(a)
    flat = len(used) <= 40
    bgcol = R.copy()
    if flat:
        bgi = np.bincount(a[~erase]).argmax(); bgcol[erase] = P[bgi]
    else:
        img = R.astype(np.uint8)[..., ::-1].copy()
        bgcol = cv2.inpaint(img, erase.astype(np.uint8), 4, cv2.INPAINT_TELEA)[..., ::-1].astype(float)
    tc = R[m].max(0) if m.any() else np.array([248, 0, 0.])
    tc = R[m][np.argmax(R[m].sum(1))]
    fh = lh - 1 if lh > 14 else lh
    left = min(sp[1] for sp in spans)
    canvas = bgcol.copy(); touched = erase.copy()
    items = [(spans[i], tr[n][i][1]) for i in range(nl)]
    if 'words' in c:
        wy, wh, wn = c['words']
        cols = np.where(m[wy:wy + wh].any(0))[0]
        groups = np.split(cols, np.where(np.diff(cols) > 12)[0] + 1)
        assert len(groups) == wn, (n, len(groups))
        for k, gcols in enumerate(groups):
            items.append(((wy, gcols.min(), gcols.max()), tr[n][nl + k][1]))
    bx0, bx1 = c['box']
    for (top, x0, x1), ko in items:
        al = squeeze(aa_text(ko, FONTB if c.get('bold', True) else FONT, fh), bx1 - bx0)   # 옆으로만 좁힘
        hh, ww = al.shape; asc = 0
        if c['align'] == 'c':
            x = int(round((x0 + x1 + 1) / 2 - ww / 2))
        else:
            x = x0 if x0 - left > 8 else left
        x = max(bx0, min(x, bx1 - ww))
        y = top - asc
        for (dx, dy), colr, k in ([(c['shadow'], np.array([0, 0, 0.]), 1)] if 'shadow' in c else []) + [((0, 0), tc, 0)]:
            ys, xs = slice(y + dy, y + dy + hh), slice(x + dx, x + dx + ww)
            sub = al[:min(hh, H - (y + dy)), :min(ww, W - (x + dx))]
            reg = canvas[y + dy:y + dy + sub.shape[0], x + dx:x + dx + sub.shape[1]]
            reg[:] = reg * (1 - sub[..., None]) + colr * sub[..., None]
            touched[y + dy:y + dy + sub.shape[0], x + dx:x + dx + sub.shape[1]] |= sub > 0
    # 쓰는 팔레트 번호로 양자화(손댄 화소만)
    PU = P[used].astype(float)
    pts = canvas[touched]
    d = ((pts[:, None, :] - PU[None]) ** 2).sum(2)
    a2 = a.copy(); a2[touched] = used[d.argmin(1)]
    nb = b[:512] + a2.tobytes()
    assert len(nb) == len(b)
    return b, nb, P


BRUSHBOX = {'MIRROR': (20, 56, 318, 222), 'SALT': (40, 62, 292, 200)}   # 한글이 들어갈 상자(말풍선·점 테두리 피함)


def brush(n, tr):
    """MIRROR·SALT: 녹색 바탕 붓글씨 → 나눔 붓 글꼴. 말풍선(MIRROR 왼쪽 위)·점 테두리(SALT)는 그대로"""
    b, P, a = load(n)
    cnt = np.bincount(a.ravel(), minlength=256)
    bg = cnt.argmax(); ink = 255
    nl, lab, st, _ = cv2.connectedComponentsWithStats((a != bg).astype(np.uint8), connectivity=8)
    tx = np.zeros_like(a, bool)
    for k in range(1, nl):
        x, y, w, h, area = st[k]
        if y < 5:                        # 말풍선(위에 붙음)
            continue
        if area < 150 and n == 'SALT':   # 점 테두리
            continue
        if n == 'SALT' and (x < 30 or y + h > 200 or x + w > 300):
            continue
        tx |= lab == k
    a2 = a.copy(); a2[tx] = bg
    ko = tr[n][0][1]
    X0, Y0, X1, Y1 = BRUSHBOX[n]
    kk = 3 if n == 'SALT' else 9
    prot = cv2.dilate(((a != bg) & ~tx).astype(np.uint8), np.ones((kk, kk), np.uint8)) > 0   # 남기는 그림 + 여백
    al = None
    for s in range(260, 20, -2):
        f = ImageFont.truetype(BRUSH, s); bx = f.getbbox(ko)
        bw, bh = bx[2] - bx[0], bx[3] - bx[1]
        if bw > X1 - X0 - 4 or bh > Y1 - Y0 - 4:
            continue
        anchors = [((X0 + X1) / 2 - bw / 2, (Y0 + Y1) / 2 - bh / 2)] + ([(X1 - 2 - bw, Y1 - 2 - bh)] if n == 'MIRROR' else [])
        for px, py in anchors:
            im = Image.new('L', (W, H)); ImageDraw.Draw(im).text((px - bx[0], py - bx[1]), ko, font=f, fill=255)
            t = cv2.dilate((np.array(im) >= 128).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0   # 원본 획 굵기 쪽으로
            if not (t & prot).any():
                al = t; break
        if al is not None:
            break
    a2[al] = ink
    return b, b[:512] + a2.tobytes(), P


SS = 4   # 글자 그릴 때 초과 표본(4배로 그려 줄임 → 부드러운 가장자리, 하스피 «고해상도로»)


def aa_text(txt, fontpath, h, ss=SS):
    """한글 «한» 잉크 높이 h 가 되게 ss 배로 그려 평균 축소 → 알파(0~1), 잉크 상자로 자름"""
    txt = norm(txt)
    best = None
    for s in range(6 * ss, 60 * ss):
        f = ImageFont.truetype(fontpath, s); bx = f.getbbox('한')
        if bx[3] - bx[1] <= h * ss:
            best = f
        else:
            break
    f = best; bx = f.getbbox(txt); top = f.getbbox('한')[1]
    W_ = (bx[2] - bx[0] + 2 * ss + ss - 1) // ss * ss; H_ = (f.size * 2 + ss - 1) // ss * ss
    im = Image.new('L', (W_, H_)); ImageDraw.Draw(im).text((-bx[0] + ss, -top + ss), txt, font=f, fill=255)
    a = np.array(im).astype(float) / 255
    a = a.reshape(H_ // ss, ss, W_ // ss, ss).mean((1, 3))
    a = a[1:]                                   # 0행 = «한» 잉크 윗선(줄마다 세로 기준 같게)
    ys = np.where(a.max(1) > 0.03)[0]; xs = np.where(a.max(0) > 0.03)[0]
    return a[:ys.max() + 1, xs.min():xs.max() + 1]


def squeeze(al, maxw):
    if al.shape[1] <= maxw:
        return al
    return np.clip(np.array(Image.fromarray(al.astype(np.float32), 'F').resize((maxw, al.shape[0]), Image.LANCZOS)), 0, 1)


def stamp(a2, P, cand, al, x, y, fg, shadow=True, clip=None, bgcol=None):
    """알파 글자를 색인 그림에 찍기: 그림자(1,1) 검정 위 fg 를 알파 섞기 → cand(바탕 번호 뺀 쓰는 색) 중 가장 가까운 번호.
       shadow=False 면 bgcol(바탕 RGB)과 섞고 알파 0.1 미만은 안 건드림. clip=(ylo,yhi,xlo,xhi) 밖 금지"""
    H_, W_ = a2.shape; h, w = al.shape
    sa = np.zeros((h + 1, w + 1)); sa[1:, 1:] = al if shadow else 0
    ta = np.zeros((h + 1, w + 1)); ta[:h, :w] = al
    PC = P[cand].astype(float); fg = np.asarray(fg, float)
    ylo, yhi, xlo, xhi = clip if clip else (0, H_ - 1, 0, W_ - 1)
    for yy, xx in zip(*np.where((ta >= 0.1) | (sa >= 0.5))):
        Y, X = y + yy, x + xx
        if not (ylo <= Y <= yhi and xlo <= X <= xhi and 0 <= Y < H_ and 0 <= X < W_):
            continue
        t = ta[yy, xx]
        base = np.zeros(3) if shadow else np.asarray(bgcol, float)
        col = fg * t + base * (1 - t)
        a2[Y, X] = cand[((PC - col) ** 2).sum(1).argmin()]


SCROLL = {'KOUREI_4': dict(align='c', aa=True, h=14, bold=False),
          'REIKAI_0': dict(align='l', aa=False, h=15, shadow=(1, 1)),
          'REIKAI_1': dict(align='l', aa=False, h=15, shadow=(1, 1)),
          'REIKAI_2': dict(align='l', aa=False, h=15, shadow=(1, 1)),
          'REIKAI_3': dict(align='l', aa=False, h=15, shadow=(1, 1)),
          'REIKAI_4': dict(align='l', aa=False, h=15, shadow=(1, 1))}


def scroll(n, tr):
    """긴 두루마리(폭 320, 줄 자동 검출): 줄마다 원문 지우고 같은 자리에 한글"""
    c = SCROLL[n]
    b = disc.read(0, '/OPENING/%s.DAT' % n)
    P = g.pal(b).astype(int); a = np.frombuffer(b[512:], np.uint8).reshape(-1, W).copy()
    hh_all = a.shape[0]
    bg = np.bincount(a.ravel()).argmax(); m = a != bg
    rows = np.where(m.any(1))[0]; gs = []; s0 = p0 = rows[0]
    for r in rows[1:]:
        if r > p0 + 2:
            gs.append((s0, p0)); s0 = r
        p0 = r
    gs.append((s0, p0))
    t = tr[n]
    assert len(gs) == len(t), (n, len(gs), len(t))
    used = np.unique(a)
    white = used[np.argmax(P[used].sum(1))]
    dark = [u for u in used if u != bg and P[u].sum() == 0]
    f = fit_font(c['h'], c.get('bold', True))
    left = min(np.where(m[s:e + 1].any(0))[0].min() for s, e in gs)
    a2 = a.copy()
    for k, (s, e) in enumerate(gs):
        cols = np.where(m[s:e + 1].any(0))[0]; x0, x1 = cols.min(), cols.max()
        a2[s:e + 1][m[s:e + 1]] = bg
        al = squeeze(aa_text(t[k][1], FONTB if c.get('bold', True) else FONT, c['h']), 312)
        hh, ww = al.shape
        if c['align'] == 'c':
            x = int(round((x0 + x1 + 1) / 2 - ww / 2))
        else:
            x = x0 if x0 - left > 8 else left
        x = max(4, min(x, W - 4 - ww)); y = s
        cand = np.array([u for u in used if u != bg]) if 'shadow' in c else used
        stamp(a2, P, cand, al, x, y, P[white], shadow='shadow' in c, bgcol=P[bg])
    return b, b[:512] + a2.tobytes(), P


MYEONG = 'C:/claude/utils/font/nanum-myeongjo/NanumMyeongjoExtraBold.ttf'
# 낱말 상자 단위(스프라이트 묶음 — 원래 상자 밖 화소 0): (x0, y0, x1, y1), 한글, 정렬
ITEMS = {
    'NAME_G': dict(font=MYEONG, h=16, red=(1, 16), items=[
        ((32, 6, 44, 20), '이', 'c'), ((80, 6, 94, 20), '름', 'c'),
        ((32, 22, 92, 36), '생년월일', 'l'), ((178, 22, 191, 36), '년', 'c'), ((226, 22, 237, 36), '월', 'c'), ((276, 22, 292, 35), '일', 'c'),
        ((36, 68, 139, 82), '계약하시겠습니까?', 'l'), ((191, 68, 220, 82), '예', 'c'), ((240, 68, 284, 82), '아니요', 'c'),
        ((33, 98, 46, 112), '계', 'c'), ((56, 98, 70, 112), '약', 'c'), ((84, 98, 93, 112), '일', 'c'),
        ((178, 98, 192, 112), '년', 'c'), ((227, 98, 238, 112), '월', 'c'), ((278, 98, 287, 112), '일', 'c'),
        ((34, 128, 170, 142), '정말 괜찮습니까?', 'l'), ((190, 128, 219, 142), '예', 'c'), ((239, 128, 283, 142), '아니요', 'c'),
        ((132, 151, 187, 168), '계약서', 'c'),
        ((50, 177, 267, 190), '세가새턴용 소프트,', 'l'), ((50, 192, 267, 205), '「고전 강령술　백물어」가', 'l'),
        ((50, 207, 267, 220), '원인인 괴현상,', 'l'), ((50, 222, 267, 235), '영적 현상 등이 일어나더라도', 'l'),
        ((50, 237, 267, 250), '플레이어 스스로 대처하고', 'l'), ((50, 252, 267, 265), '해결할 것을 여기에 맹세합니다.', 'l'),
        ((270, 376, 302, 392), '종료', 'c'), ((270, 505, 302, 521), '종료', 'c'),
    ]),
}
ITEM_H = {(132, 151, 187, 168): 19, (270, 376, 302, 392): 17, (270, 505, 302, 521): 17}


def items(n, tr):
    c = ITEMS[n]
    b = disc.read(0, '/OPENING/%s.DAT' % n)
    P = g.pal(b).astype(int); a = np.frombuffer(b[512:], np.uint8).reshape(-1, W).copy()
    lo, hi = c['red']
    used = np.unique(a); PU = P[used].astype(float)
    red = used[np.argmax(P[used][:, 0] - P[used][:, 1])]
    a2 = a.copy()
    rowpos = {}
    for (x0, y0, x1, y1), ko, al_ in c['items']:
        reg = a[y0:y1 + 1, x0:x1 + 1]
        txt = (reg >= lo) & (reg <= hi)
        others = reg[~txt]
        bgi = np.bincount(others).argmax() if len(others) else 17
        r2 = a2[y0:y1 + 1, x0:x1 + 1]; r2[txt] = bgi
        h = y1 - y0 + 1   # 원래 상자 높이 꽉
        maxw = x1 - x0 + 1
        rk = y0
        if rk not in rowpos:              # 같은 줄(같은 y0·y1) 낱말은 첫 낱말의 크기·윗선 공유
            fh = h - 1
            while True:                   # 받침·겹모음이 «한»보다 길면 줄여 상자 높이 안에
                al = aa_text(ko, c['font'], fh)
                if al.shape[0] <= h - 1 or fh <= 8:
                    break
                fh -= 1
            ys = np.where(txt.any(1))[0]  # 세로: 원래 글자 덩어리 가운데
            cy = y0 + (ys.min() + ys.max()) / 2
            rowpos[rk] = (fh, max(y0, int(round(cy - al.shape[0] / 2))))
        fh, y = rowpos[rk]
        al = aa_text(ko, c['font'], fh)
        y = min(y, y1 - al.shape[0] + 1)
        al = squeeze(al, maxw); hh, ww = al.shape
        x = x0 + ((maxw - ww) // 2 if al_ == 'c' else 0)
        bgc = P[bgi].astype(float)
        for yy in range(hh):
            for xx in range(ww):
                v = al[yy, xx]
                if v < 0.15:
                    continue
                Y, X = y + yy, x + xx
                if not (y0 <= Y <= y1 and x0 <= X <= x1):   # 원래 상자 밖 금지
                    continue
                col = bgc * (1 - v) + P[red] * v
                a2[Y, X] = used[((PU - col) ** 2).sum(1).argmin()]
    return b, b[:512] + a2.tobytes(), P


ROWLIST = {'STITLE': dict(w=216, pitch=18, n=100, h=14)}


def rowlist(n, tr):
    """고정 줄 간격 목록 그림(STITLE 216×1800 = 100줄×18): 줄마다 가운데, 흰 글자 + 검은 그림자"""
    c = ROWLIST[n]; w = c['w']
    b = disc.read(0, '/OPENING/%s.DAT' % n)
    P = g.pal(b).astype(int); a = np.frombuffer(b[512:], np.uint8).reshape(-1, w).copy()
    bg = np.bincount(a.ravel()).argmax(); used = np.unique(a)
    white = used[np.argmax(P[used].sum(1))]
    cand = np.array([u for u in used if u != bg])
    a2 = a.copy(); t = tr[n]
    for k in range(c['n']):
        y0 = k * c['pitch']; band = a2[y0:y0 + c['pitch']]
        mk = a[y0:y0 + c['pitch']] != bg
        ys = np.where(mk.any(1))[0]
        cy = y0 + (ys.min() + ys.max()) / 2 if len(ys) else y0 + c['pitch'] / 2
        band[mk] = bg
        al = squeeze(aa_text(t[k][1], FONTB, c['h']), w - 6)
        y = int(round(cy - al.shape[0] / 2)); x = (w - al.shape[1]) // 2
        stamp(a2, P, cand, al, x, y, P[white], clip=(y0, y0 + c['pitch'] - 1, 0, w - 1))
    return b, b[:512] + a2.tobytes(), P


CARDS = ['STITLE0', 'STITLE1', 'STITLE2', 'STITLE3']
GAL9 = 'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri9.ttf'


def cards_tsv():
    t = {}
    with open(os.path.join(OUT, 'cards.tsv'), encoding='utf-8') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            t.setdefault(r['파일'], []).append(r)
    return t


def bitmap_line(txt, font):
    """픽셀 글꼴(AA 없음) 한 줄 → bool 배열"""
    txt = norm(txt)
    bx = font.getbbox(txt); w = bx[2] - bx[0] + 2; h = bx[3] + 4
    im = Image.new('1', (w, h)); d = ImageDraw.Draw(im); d.fontmode = '1'
    d.text((-bx[0] + 1, 0), txt, font=font, fill=1)
    a = np.array(im, bool)
    ys = np.where(a.any(1))[0]
    return a[ys.min():ys.max() + 1]


def cards(n, tr):
    """제목 카드(256 폭, 팔레트 STITLE.PAL, 머리 없음): 제목 줄 + 현·투고자 이름 줄"""
    rows = cards_tsv()[n]
    b = disc.read(0, '/OPENING/%s.DAT' % n)
    P = g.pal(disc.read(0, '/OPENING/STITLE.PAL')).astype(int)
    w = 256; a = np.frombuffer(b, np.uint8).reshape(-1, w).copy()
    bg = np.bincount(a.ravel()).argmax(); m = a != bg
    used = np.unique(a); white = used[np.argmax(P[used].sum(1))]
    nb_ = [u for u in used if u != bg]; dark = nb_[int(np.argmin(P[nb_].sum(1)))]
    rs = np.where(m.any(1))[0]; gs = []; s0 = p0 = rs[0]
    for r in rs[1:]:
        if r > p0 + 1:
            gs.append([s0, p0]); s0 = r
        p0 = r
    gs.append([s0, p0])
    g2 = []                       # 높이 3 이하 부스러기 줄(점)은 앞 줄에 붙임
    for s_, e_ in gs:
        if g2 and e_ - s_ + 1 <= 3 and s_ - g2[-1][1] <= 3:
            g2[-1][1] = e_
        else:
            g2.append([s_, e_])
    gs = g2
    # 이름 줄 = 높이 ≤ 11 이고 x ≥ 100 시작. 나머지는 제목 조각 → 가까운 것끼리 합침
    kinds = []
    for s, e in gs:
        x0 = np.where(m[s:e + 1].any(0))[0].min()
        nm = (e - s + 1) <= 13 and x0 >= 105
        if not nm and kinds and kinds[-1][0] == 't' and s - kinds[-1][2] <= 4:
            kinds[-1][2] = e
        elif not nm and kinds and kinds[-1][0] == 't0':
            kinds[-1] = ['t', kinds[-1][1], e]
        else:
            kinds.append(['n' if nm else ('t0' if e - s + 1 < 6 else 't'), s, e])
    ents = []
    for k in kinds:
        if k[0] in ('t', 't0'):
            ents.append([k, None])
        else:
            ents[-1][1] = k
    assert len(ents) == len(rows), (n, len(ents), len(rows))
    cand = np.array([u for u in used if u != bg])
    a2 = a.copy()
    for (tk, nk), r in zip(ents, rows):
        _, s, e = tk
        cols = np.where(m[s:e + 1].any(0))[0]; cx = (cols.min() + cols.max() + 1) / 2; cy = (s + e) / 2
        a2[s:e + 1][m[s:e + 1]] = bg
        al = squeeze(aa_text(r['제목KO'], FONTB, 14), w - 8)
        x = int(round(cx - al.shape[1] / 2)); x = max(2, min(x, w - 2 - al.shape[1]))
        stamp(a2, P, cand, al, x, int(round(cy - al.shape[0] / 2)), P[white], clip=(s - 1, e + 1, 0, w - 1))
        if nk:
            if not r['현KO']:
                raise SystemExit('%s 이름 줄 있는데 번역 없음 %s' % (n, r['제목JP']))
            _, s, e = nk
            cols = np.where(m[s:e + 1].any(0))[0]
            gap = np.where(np.diff(cols) > 8)[0]
            px0 = cols.min(); nx0 = cols[gap[0] + 1]
            a2[s:e + 1][m[s:e + 1]] = bg
            for txt, x0, lim in ((r['현KO'], px0, nx0 - 4), (r['이름KO'], nx0, w - 2)):
                al = squeeze(aa_text(txt, FONT, 10), lim - x0)
                stamp(a2, P, cand, al, x0, int(round((s + e) / 2 - al.shape[0] / 2)), P[white], clip=(s - 1, e + 1, 0, w - 1))
    return b, a2.tobytes(), P


GAL7 = 'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri7.ttf'


def shrink_cols(on, target):
    """1비트 줄 그림 폭 줄이기: 연속 빈 열 중 하나씩 → 그래도 넘치면 고르게 열 빼기"""
    while on.shape[1] > target:
        emp = ~on.any(0)
        runs = [i for i in range(1, on.shape[1]) if emp[i] and emp[i - 1]]
        if not runs:
            break
        on = np.delete(on, runs[len(runs) // 2], 1)
    if on.shape[1] > target:
        keep = np.round(np.linspace(0, on.shape[1] - 1, target)).astype(int)
        on = on[:, keep]
    return on


def sname(n, tr):
    """SNAME: 104×1000, 값 0~15(회색 계단, 팔레트 없음) — 100줄×10, STITLE 순서.
       폭이 좁아 현은 «현·부·도» 뺀 이름(카드 STITLE0~3 에는 붙임), 이름 칸 x=NAMEX 고정, 넘치면 Galmuri7"""
    rows = list(csv.DictReader(open(os.path.join(OUT, 'sname.tsv'), encoding='utf-8'), delimiter='	'))
    b = disc.read(0, '/OPENING/SNAME.DAT'); w = 104; NAMEX = 42
    a = np.frombuffer(b, np.uint8).reshape(-1, w).copy(); a2 = np.zeros_like(a)
    for r in rows:
        k = int(r['줄']); y0 = k * 10
        if not r['현JP']:
            continue
        pref = r['현KO'][:-1] if r['현KO'][-1] in '현부도' and r['현KO'] != '홋카이도' else r['현KO']
        for txt, x0, lim in ((pref, 0, NAMEX - 3), (r['이름KO'], NAMEX, w)):
            al = aa_text(txt, FONTB, 8)
            if al.shape[1] > lim - x0:
                al = aa_text(txt, FONT, 7)
            al = squeeze(al, lim - x0)
            y = y0 + (10 - al.shape[0]) // 2
            sub = a2[y:y + al.shape[0], x0:x0 + al.shape[1]]
            v = np.round(al[:sub.shape[0], :sub.shape[1]] * 15).astype(np.uint8)
            np.maximum(sub, v, out=sub)
    P = np.stack([np.arange(256) * 17] * 3, 1).clip(0, 255)
    return b, a2.tobytes(), P


HAIKUF = 'C:/claude/utils/font/yeonsung/' + [f for f in os.listdir('C:/claude/utils/font/yeonsung') if f.endswith('.ttf')][0]
HAIKU_CUT = [0, 118, 319, 466, 636, 816]   # 넷째 경계 719→636(하스피 스샷 «무 밑 찌꺼기» = 리 윗부분, 12-06) · 40×816(엮은 줄) 에서 게임이 단으로 자르는 자리 — 원본 구절 틈·그림글자 스테이트·하스피 스샷(12-06)으로 확인
HAIKU_KO = ['백물어', '가을비 다가오매', '귀신이 오누나', '도깨비 무리를', '앞세워서']   # 百物語 時雨に近きて 鬼ぞまゐる(?) 魑魅魍魎の 先達にして


def haiku(n, tr):
    """HAIKU 80×408(머리 팔레트): 두 단(x 0~39, 40~79)은 한 그림(40×816)의 짝수·홀수 줄 — 게임이 줄마다 엮어 세로 2배로 보임(12-06 하스피 «깨진다»)
       → 40×816 에 한글 세로쓰기(연성체)를 한 번 그리고 짝수 줄 = 왼쪽 단, 홀수 줄 = 오른쪽 단"""
    b = disc.read(0, '/OPENING/HAIKU.DAT'); w = 80
    P = g.pal(b).astype(int); a = np.frombuffer(b[512:], np.uint8).reshape(-1, w).copy()
    hgt = a.shape[0] * 2; bg = 0
    used = np.unique(a); white = used[np.argmax(P[used].sum(1))]
    nb_ = [u for u in used if u != bg]
    big = np.full((hgt, 40), bg, np.uint8); cand = np.array(nb_)
    syl = [list(p.replace(' ', '')) for p in HAIKU_KO]
    f = ImageFont.truetype(HAIKUF, 160)
    for (lo, hi), p in zip(zip(HAIKU_CUT, HAIKU_CUT[1:]), syl):     # 구절마다 게임이 자르는 단 안에(위 맞춤)
        cell = min((hi - lo - 8) / len(p), 40.0); ch_h = int(cell) - 3
        y = lo + 4.0
        for ch in p:
            im = Image.new('L', (320, 320)); d = ImageDraw.Draw(im); bx = f.getbbox(ch)
            d.text((160 - (bx[0] + bx[2]) / 2, 160 - (bx[1] + bx[3]) / 2), ch, font=f, fill=255)
            g_ = np.array(im); yy_, xx_ = np.where(g_ > 60)
            g_ = g_[yy_.min():yy_.max() + 1, xx_.min():xx_.max() + 1]
            al = np.array(Image.fromarray(g_.astype(np.float32) / 255).resize((31, ch_h), Image.LANCZOS)).clip(0, 1)
            oy = int(round(y)); ox = 3
            stamp(big, P, cand, al, ox, oy, P[white], clip=(lo + 1, hi - 2, 2, 38))
            y += cell
    a2 = np.empty_like(a); a2[:, :40] = big[0::2]; a2[:, 40:] = big[1::2]
    return b, b[:512] + a2.tobytes(), P


SC = 4   # 미리보기 배율(하스피 12-06 «기본적으로 다 고해상도로»)


def preview(n, b, nb, P):
    if n == 'HAIKU':      # 게임에 보이는 대로 — 두 단을 줄마다 엮은 40×816
        def ilv(x):
            a = np.frombuffer(x[512:], np.uint8).reshape(-1, 80); m = np.empty((a.shape[0] * 2, 40), np.uint8)
            m[0::2] = a[:, :40]; m[1::2] = a[:, 40:]
            return Image.fromarray(P[m].astype(np.uint8)).resize((160, a.shape[0] * 4), Image.NEAREST)
        o, k = ilv(b), ilv(nb)
        S = Image.new('RGB', (o.width * 2 + 8, o.height + 20), (40, 40, 40)); S.paste(o, (0, 20)); S.paste(k, (o.width + 8, 20))
        d = ImageDraw.Draw(S); lf = ImageFont.truetype(FONTB, 14)
        d.text((4, 2), '원본', font=lf, fill=(255, 255, 0)); d.text((o.width + 12, 2), '한글', font=lf, fill=(255, 255, 0))
        return S
    Wd = ROWLIST[n]['w'] if n in ROWLIST else 256 if n in CARDS else 104 if n == 'SNAME' else 80 if n == 'HAIKU' else W
    hd = 0 if n in CARDS or n == 'SNAME' else 512
    hgt = (len(b) - hd) // Wd
    o = Image.fromarray(P[np.frombuffer(b[hd:], np.uint8).reshape(hgt, Wd)].astype(np.uint8))
    k = Image.fromarray(P[np.frombuffer(nb[hd:], np.uint8).reshape(hgt, Wd)].astype(np.uint8))
    S = Image.new('RGB', (Wd * SC * 2 + 8, hgt * SC + 20), (40, 40, 40))
    S.paste(o.resize((Wd * SC, hgt * SC), Image.NEAREST), (0, 20)); S.paste(k.resize((Wd * SC, hgt * SC), Image.NEAREST), (Wd * SC + 8, 20))
    d = ImageDraw.Draw(S); lf = ImageFont.truetype(FONTB, 14)
    d.text((4, 2), n + '  원본', font=lf, fill=(255, 255, 0)); d.text((Wd * SC + 12, 2), n + '  한글', font=lf, fill=(255, 255, 0))
    return S


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    tr = tsv()
    names = sys.argv[1:] or list(CFG) + ['MIRROR', 'SALT'] + list(SCROLL) + list(ITEMS) + list(ROWLIST) + CARDS + ['SNAME', 'HAIKU']
    os.makedirs(os.path.join(OUT, 'out'), exist_ok=True); os.makedirs(os.path.join(OUT, 'preview'), exist_ok=True)
    pv = []
    for n in names:
        b, nb, P = (brush if n in ('MIRROR', 'SALT') else scroll if n in SCROLL else items if n in ITEMS else rowlist if n in ROWLIST else cards if n in CARDS else sname if n == 'SNAME' else haiku if n == 'HAIKU' else build)(n, tr)
        open(os.path.join(OUT, 'out', n + '.DAT'), 'wb').write(nb)
        S = preview(n, b, nb, P); S.save(os.path.join(OUT, 'preview', n + '.png')); pv.append(S)
        print(n, '바뀐 화소', int(np.sum(np.frombuffer(b, np.uint8) != np.frombuffer(nb, np.uint8))))


if __name__ == '__main__':
    main()
