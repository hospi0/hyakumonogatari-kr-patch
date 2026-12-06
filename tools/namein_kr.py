# -*- coding: utf-8 -*-
r"""백물어 이름 입력판 한글(자모) — 0.BIN 가나표 0x79444(2쪽 × 17열 × 6낱말) + NAME_G 판 그림 (2026-12-06)
  표: 쪽×204 + 열×12 + 줄×2 (열 0 = 화면 오른쪽 끝). 줄 5 = 終了 자리(열 0·1 만 0xFFFF, 원본 그대로).
  화면 열(왼→오) vc = 16 − 열. 묶음: vc 0~1 | 2~6 | 7~16. 두 쪽(히라·가타 자리) 같은 판.
  그림: NAME_G 판 상자(히라 y272~371, 가타 y400~499, x14~305) 검정(17)으로 지우고 자모를 칸 가운데에 나눔명조 ExtraBold AA(빨강 16단).
  자모 코드 = j0 + JAMO 순번(name_hook.JAMO), 빈 칸 = 0(전각 공백, 원본 빈 칸과 같음).
  python tools/namein_kr.py → work/gfx_kr/preview/NAME_G_판.png(원본|한글 4배)"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import disc, gfxsurvey as g, gfx_kr as G, name_hook as NH

COLX = [(16, 26), (32, 42), (56, 68), (72, 85), (88, 100), (104, 117), (120, 133), (146, 158), (162, 174), (178, 190),
        (194, 207), (210, 223), (226, 239), (242, 254), (257, 271), (274, 286), (290, 302)]     # 화면 열 vc 0~16
ROWY = [(275, 288), (296, 308), (316, 329), (336, 349), (356, 369)]
BOARDS = [(272, 372), (400, 500)]            # 히라·가타 판 (y0, y1) — 가타 줄 = 히라 + 128
BOX_X = (14, 305)
# 화면 배치(vc 열 → 글자, 줄마다) — 10칸 묶음(vc 7~16)에 자판처럼
LAYOUT = {
    0: {7 + i: c for i, c in enumerate('ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊ')},
    1: {7 + i: c for i, c in enumerate('ㅋㅌㅍㅎㄲㄸㅃㅆㅉ')},
    2: {7 + i: c for i, c in enumerate('ㅏㅑㅓㅕㅗㅛㅜㅠㅡㅣ')},
    3: {7 + i: c for i, c in enumerate('ㅐㅒㅔㅖㅘㅙㅚㅝㅞㅟ')},
    4: {7: 'ㅢ'},
}


def table(orig, j0):
    """새 가나표 408 B — 줄 0~4 = 자모 코드/0, 줄 5(終了 자리)는 원본 그대로"""
    import struct
    t = bytearray(orig)
    for page in (0, 1):
        for col in range(17):
            vc = 16 - col
            for row in range(5):
                ch = LAYOUT[row].get(vc)
                v = j0 + NH.JAMO.index(ch) if ch else 0
                struct.pack_into('>H', t, page * 204 + col * 12 + row * 2, v)
    used = [c for r in LAYOUT.values() for c in r.values()]
    assert sorted(used) == sorted(NH.JAMO), '자모 40 다 있어야'
    return bytes(t)


def fit(ch, mw, mh, ss=4):
    """자모 하나를 잉크 상자가 mw×mh 안에서 가장 크게(비율 유지) — 4배 그려 평균 축소"""
    best = None
    for size in range(8 * ss, 40 * ss):
        f = ImageFont.truetype(G.MYEONG, size); bx = f.getbbox(ch)
        if bx[2] - bx[0] <= mw * ss and bx[3] - bx[1] <= mh * ss:
            best = (f, bx)
        else:
            break
    f, bx = best
    W_ = (bx[2] - bx[0] + 2 * ss) // ss * ss + ss; H_ = (bx[3] - bx[1] + 2 * ss) // ss * ss + ss
    im = Image.new('L', (W_, H_)); ImageDraw.Draw(im).text((-bx[0] + ss, -bx[1] + ss), ch, font=f, fill=255)
    a = np.array(im).astype(float) / 255
    a = a.reshape(H_ // ss, ss, W_ // ss, ss).mean((1, 3))
    ys = np.where(a.max(1) > 0.05)[0]; xs = np.where(a.max(0) > 0.05)[0]
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def board(nb):
    """NAME_G(그림 글자 한글판 out 또는 원본) 바이트 → 판 두 장을 자모로"""
    P = g.pal(nb).astype(int); a = np.frombuffer(nb[512:], np.uint8).reshape(-1, 320).copy()
    ramp = np.arange(1, 17); RC = P[ramp][:, 0].astype(float)          # 빨강 16단(16~248)
    hgt = 13
    for dy, (by0, by1) in zip((0, 128), BOARDS):
        a[by0:by1, BOX_X[0]:BOX_X[1] + 1] = 17
        for row, cols in LAYOUT.items():
            y0, y1 = ROWY[row][0] + dy, ROWY[row][1] + dy
            for vc, ch in cols.items():
                x0, x1 = COLX[vc]
                al = fit(ch, 12, 13)
                h, w = al.shape
                x = (x0 + x1 + 1) // 2 - w // 2; y = (y0 + y1 + 1) // 2 - h // 2
                for yy in range(h):
                    for xx in range(w):
                        v = al[yy, xx]
                        if v < 0.12:
                            continue
                        red = 248 * min(1.0, v * 1.15)
                        a[y + yy, x + xx] = ramp[np.abs(RC - red).argmin()]
    return nb[:512] + a.tobytes()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    src = os.path.join(G.OUT, 'out', 'NAME_G.DAT')
    nb0 = open(src, 'rb').read() if os.path.exists(src) else disc.read(0, '/OPENING/NAME_G.DAT')
    orig = disc.read(0, '/OPENING/NAME_G.DAT')
    nb = board(nb0)
    P = g.pal(orig).astype(int)
    o = np.frombuffer(orig[512:], np.uint8).reshape(-1, 320)[264:530]
    k = np.frombuffer(nb[512:], np.uint8).reshape(-1, 320)[264:530]
    SC = 4
    A = Image.fromarray(P[o].astype(np.uint8)).resize((320 * SC, o.shape[0] * SC), Image.NEAREST)
    B = Image.fromarray(P[k].astype(np.uint8)).resize((320 * SC, k.shape[0] * SC), Image.NEAREST)
    S = Image.new('RGB', (A.width * 2 + 8, A.height + 20), (40, 40, 40))
    S.paste(A, (0, 20)); S.paste(B, (A.width + 8, 20))
    d = ImageDraw.Draw(S); lf = ImageFont.truetype(G.FONTB, 14)
    d.text((4, 2), '이름 입력판  원본', font=lf, fill=(255, 255, 0)); d.text((A.width + 12, 2), '한글(자모)', font=lf, fill=(255, 255, 0))
    S.save(os.path.join(G.OUT, 'preview', 'NAME_G_판.png'))
    print('미리보기 work/gfx_kr/preview/NAME_G_판.png')


if __name__ == '__main__':
    main()
