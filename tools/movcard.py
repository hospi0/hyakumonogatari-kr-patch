# -*- coding: utf-8 -*-
r"""동영상 화면에 박힌 글(글 카드) → 지우고 한글로 (2026-12-06 하스피 STORY016 «이거 동영상이니»)
  movsub.burn 이 부른다: cues() 가 카드 프레임마다 ('CARD', 이름, 프레임, 자막줄) 신호를 넣고(띠 = 글 위까지),
  render() 가 그 프레임에서 원문 글자 자리(기준 프레임의 흰 글자 + 둘레 2px)를 cv2.inpaint 로 메우고
  같은 자리·같은 줄 간격으로 한글을 그린다. 글자 밝기(페이드)는 프레임마다 «원문 글자 − 메운 바탕» 비율로 따라간다.
  카드 = work/movies/cards.tsv (영상·찾을 프레임 범위·왼쪽 x·첫 줄 위 y·줄 간격·한글 줄들 «／» 구분)
"""
import os, sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
FONT = r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf'
PX = 15
TSV = os.path.join(ROOT, 'work', 'movies', 'cards.tsv')
_S = {}          # 이름 → dict(mask, core, ref, layer)


def load():
    out = {}
    if not os.path.exists(TSV):
        return out
    for l in open(TSV, encoding='utf-8').read().split('\n')[1:]:
        if not l.strip() or l.startswith('#'):
            continue
        nm, lo, hi, x, y, pitch, ko = l.split('\t')[:7]
        out.setdefault(nm, []).append(dict(lo=int(lo), hi=int(hi), x=int(x), y=int(y), pitch=int(pitch), lines=ko.split('／')))
    return out


def _gray(a):
    return a.astype(np.float32).max(2)


def _prep(nm, card, idx):
    import tm1
    fr = tm1.avi_frames(os.path.join(ROOT, 'work', 'movies', 'avi', nm + '.AVI'))
    D = tm1.GDecoder(); frames = {}
    for k, (o, b) in enumerate(fr[:card['hi'] + 1]):
        if len(b) >= 2:
            D.decode(b)
        if k >= card['lo'] and D.frame is not None:
            frames[k] = np.frombuffer(tm1.game_rgb(D.frame, D.dframe), np.uint8).reshape(len(D.frame), -1, 3).copy()
    # 기준 = 글자 영역(첫 줄 위 ~ 다섯째 줄 아래)에서 아주 흰 화소가 가장 많은 프레임
    y0, y1 = card['y'] - 3, card['y'] + card['pitch'] * len(card['lines']) + 3
    def white(a):
        g = _gray(a); m = np.zeros(g.shape, bool); m[y0:y1, 20:-20] = g[y0:y1, 20:-20] > 165
        return m
    frames = {k: a for k, a in frames.items() if a.mean() < 60}      # 글 카드 = 어두운 바탕(밝은 장면 제외)
    ref = max(frames, key=lambda k: white(frames[k]).sum())
    core = white(frames[ref])
    g = _gray(frames[ref]); bg = cv2.medianBlur(g.astype(np.uint8), 21).astype(np.float32)
    box = np.zeros(g.shape, bool); box[y0:y1, max(0, card['x'] - 6):-6] = True
    near = cv2.dilate(core.astype(np.uint8), np.ones((13, 13), np.uint8)).astype(bool)
    full = core | (box & near & (g - bg > 16))                                  # 흐린 획 가장자리까지(흰 획 근처의 밝은 점)
    mask = cv2.dilate(full.astype(np.uint8), np.ones((5, 5), np.uint8))         # 둘레 2px(번짐·그림자)
    def strength(a):
        inp = cv2.inpaint(a, mask, 3, cv2.INPAINT_TELEA)
        return float(np.median((_gray(a) - _gray(inp))[core])), inp
    rs = strength(frames[ref])[0]
    fade = {k: max(0.0, min(1.0, strength(a)[0] / rs)) for k, a in frames.items()}
    run = {ref}                                                                 # 기준 프레임과 이어진 구간만(앞뒤 다른 장면 제외)
    for step in (-1, 1):
        k = ref + step
        while k in fade and fade[k] > 0.02:
            run.add(k); k += step
    fade = {k: (v if k in run else 0.0) for k, v in fade.items()}
    # 한글 글자층(알파)
    H, W = frames[ref].shape[:2]
    L = Image.new('L', (W, H), 0); d = ImageDraw.Draw(L); F = ImageFont.truetype(FONT, PX)
    for i, ln in enumerate(card['lines']):
        d.text((card['x'], card['y'] + i * card['pitch'] + card['pitch'] // 2 - 1), ln, font=F, anchor='lm', fill=255)
    key = '%s#%d' % (nm, idx)
    _S[key] = dict(mask=mask, layer=np.asarray(L, np.float32) / 255.0, fade=fade, y0=y0, y1=y1)
    return key, fade


def cues(nm, sc, dt, band):
    """movsub.split_cues 결과 sc 에 카드 프레임 신호를 끼움 — 카드 프레임엔 그 시각 자막 줄도 같이 실음"""
    cards = load().get(nm)
    if not cards:
        return sc
    out = []
    for idx, card in enumerate(cards):
        key, fade = _prep(nm, card, idx)
        on = sorted(k for k, f in fade.items() if f > 0.02)
        H = _S[key]['mask'].shape[0]
        top = max(0, (card['y'] - 4) & ~3)
        for k in on:
            t = k * dt
            sub = next((c[2] for c in sc if c[0] <= t + 1e-6 < c[1]), None)
            out.append((t - 1e-6, t + dt - 2e-6, ('CARD', key, k, sub), H - top))
    return out + sc        # 카드가 먼저 걸리게


def render(img, sig):
    _, key, k, _sub = sig
    s = _S[key]; a = np.array(img.convert('RGB'))
    inp = cv2.inpaint(a, s['mask'], 3, cv2.INPAINT_TELEA).astype(np.float32)
    al = s['layer'][..., None] * s['fade'].get(k, 0.0)
    out = inp * (1 - al) + 250.0 * al
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8))


def preview(nm, out_png):
    """원본 | 새것 (기준 프레임, 3배)"""
    cards = load()[nm]
    ims = []
    for idx, card in enumerate(cards):
        key, fade = _prep(nm, card, idx)
        import tm1
        k = max(fade, key=fade.get)
        fr = tm1.avi_frames(os.path.join(ROOT, 'work', 'movies', 'avi', nm + '.AVI'))
        D = tm1.GDecoder()
        for o, b in fr[:k + 1]:
            if len(b) >= 2:
                D.decode(b)
        a = Image.frombytes('RGB', (len(D.frame[0]) * 2, len(D.frame)), tm1.game_rgb(D.frame, D.dframe))
        b = render(a, ('CARD', key, k, None))
        W, H = a.size; c = Image.new('RGB', (W * 2 + 4, H), (255, 255, 255)); c.paste(a, (0, 0)); c.paste(b, (W + 4, 0))
        ims.append(c.resize((c.width * 3, c.height * 3), Image.NEAREST))
    T = Image.new('RGB', (ims[0].width, sum(i.height for i in ims)))
    y = 0
    for i in ims:
        T.paste(i, (0, y)); y += i.height
    T.save(out_png)


if __name__ == '__main__':
    preview(sys.argv[1], sys.argv[2])
