# -*- coding: utf-8 -*-
r"""백물어 동영상 자막 자료 (2026-12-06) — work/movies/sub.tsv (파일·시작·끝·JP·KO)
  load() → {영상 이름: [(시작, 끝, 한글, 줄 id)]} · squeeze = 부호 뒤 공백 지움(전프로젝트 규칙) · wrap = 공백·부호 뒤에서만 접기(에너미 제로 voicedata)
  ⛔원문 남음(가나·한자) = 실패.
"""
import csv, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SUB = os.path.join(ROOT, 'work', 'movies', 'sub.tsv')
PUNCT = ',.!?:;)]}\'"~、。，．！？：；）］｝」』】〉》”’…‥・·～〜♪♥'
BAD = re.compile(r'[ぁ-んァ-ヶ一-龯]')


def squeeze(s):
    return re.sub('([' + re.escape(PUNCT) + ']) +', r'\1', s).strip()


def load():
    out = {}
    with open(SUB, encoding='utf-8') as f:
        for i, r in enumerate(csv.DictReader(f, delimiter='\t'), 2):
            ko = squeeze(r['KO'])
            if not ko or '⚠' in ko:      # 못 알아들은 줄(듣기 확인 대기)은 굽지 않음
                continue
            assert not BAD.search(ko), ('원문 남음', i, ko)
            out.setdefault(r['파일'], []).append((float(r['시작']), float(r['끝']), ko, i))
    return out


def wrap(text, width, maxw):
    """줄 접기 — 공백과 «문장부호 뒤»에서만 끊는다. 낱말 하나가 넘치면 실패."""
    toks = []
    for i, w in enumerate(text.split(' ')):
        parts = re.findall('[^' + re.escape(PUNCT) + ']*[' + re.escape(PUNCT) + ']+|[^' + re.escape(PUNCT) + ']+$', w) or [w]
        for j, p in enumerate(parts):
            toks.append((' ' if i and not j else '', p))
    lines = []; cur = ''
    for sep, p in toks:
        cand = (cur + sep + p) if cur else p
        if width(cand) <= maxw:
            cur = cand; continue
        assert width(p) <= maxw, ('낱말이 줄 폭을 넘음', p)
        if cur: lines.append(cur)
        cur = p
    if cur: lines.append(cur)
    return lines
