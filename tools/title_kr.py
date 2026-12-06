# -*- coding: utf-8 -*-
r"""백물어 타이틀 로고 한글 (2026-12-06) — 하스피 제작 로고 work/gfx_survey/07a25453-….png(초록 바탕) → OPENING/TITLE.DAT
  TITLE = 팔레트 512 B + 320×224 8bpp. 번호 0 = 초록(투명 바탕) · 로고 = 빨강 계열 + 검정(127) 번호들.
  로고 잉크 범위 전체를 원본 잉크 범위(x18~299, y24~168)에 가로세로 비 유지로 맞춰 가운데 둠(원본 범위 밖 화소 0 — 강제 검사).
  4배 초과 표본으로 알파(초록 아님)·색 평균 → 알파 ≥ 0.5 만 칠함, 색은 원본 로고가 쓰는 팔레트 번호 중 가장 가까운 것(팔레트 그대로).
  출력 work/gfx_kr/out/TITLE.DAT · 미리보기 work/gfx_kr/preview/TITLE.png(원본|한글 4배)"""
import os, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import gfx_kr as G
SRC = os.path.join(ROOT, 'work', 'gfx_survey', '07a25453-9517-41a2-88d5-d878340d6cdb.png')


def main():
    b, P, a = G.load('TITLE')
    m = a != 0
    ys, xs = np.where(m); X0, X1, Y0, Y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    cand = np.unique(a[m])
    im = cv2.imread(SRC)[..., ::-1].astype(np.float32)               # RGB
    r, g, bl = im[..., 0], im[..., 1], im[..., 2]
    alpha = 1.0 - np.clip((g - np.maximum(r, bl) - 60) / 80.0, 0, 1)  # 초록 정도 → 투명
    ys, xs = np.where(alpha > 0.5)
    crop = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
    al, rgb = alpha[crop], im[crop]
    h, w = al.shape
    s = min((X1 - X0) / w, (Y1 - Y0) / h)
    tw, th = round(w * s), round(h * s)
    ox, oy = X0 + ((X1 - X0) - tw) // 2, Y0 + ((Y1 - Y0) - th) // 2
    A = cv2.resize(al, (tw, th), interpolation=cv2.INTER_AREA)
    C = cv2.resize(rgb * al[..., None], (tw, th), interpolation=cv2.INTER_AREA) / np.maximum(A, 1e-6)[..., None]
    na = np.zeros_like(a)
    Pc = P[cand].astype(np.float32)
    on = A >= 0.5
    d = ((C[on][:, None, :] - Pc[None]) ** 2).sum(-1)
    sub = np.zeros((th, tw), np.uint8); sub[on] = cand[d.argmin(1)]
    na[oy:oy + th, ox:ox + tw] = sub
    if '--shadow' in sys.argv:                                      # 원본처럼 오른쪽·아래 1px 검정(127) 그림자
        ink = na != 0; sh = np.zeros_like(ink)
        for dx, dy in ((1, 1), (1, 0), (0, 1)):
            sh |= np.roll(np.roll(ink, dy, 0), dx, 1)
        sh &= ~ink; sh[:Y0] = sh[Y1:] = False; sh[:, :X0] = sh[:, X1:] = False
        na[sh] = 127
    assert not (na[~np.zeros_like(m)] & 0).any()
    out_box = np.ones_like(m); out_box[Y0:Y1, X0:X1] = False
    assert not (na[out_box] != 0).any(), '원본 범위 밖 화소'
    nb = b[:512] + na.tobytes()
    assert len(nb) == len(b)
    os.makedirs(os.path.join(G.OUT, 'out'), exist_ok=True); os.makedirs(os.path.join(G.OUT, 'preview'), exist_ok=True)
    open(os.path.join(G.OUT, 'out', 'TITLE.DAT'), 'wb').write(nb)
    G.SC = 4
    G.preview('TITLE', b, nb, P).save(os.path.join(G.OUT, 'preview', 'TITLE_그림자.png' if '--shadow' in sys.argv else 'TITLE.png'))
    print('로고 %d×%d → %d×%d @(%d,%d) · 원본 범위 x%d~%d y%d~%d · 칠한 화소 %d (원본 %d)' % (w, h, tw, th, ox, oy, X0, X1 - 1, Y0, Y1 - 1, (na != 0).sum(), m.sum()))


if __name__ == '__main__':
    main()
