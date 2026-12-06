# -*- coding: utf-8 -*-
r"""백물어 대사 배치 (2026-12-06) — 번역 한 줄(= 원문 한 쪽) → 화면 줄들
  화면 = 한 줄 17칸(띄어쓰기도 한 칸) × 10줄(원문 최대 10줄 쪽 있음, 줄 간격 20px: 0x06006388 (줄+1)×0x2800).
  1) 부호 뒤 공백 지움(전프로젝트 규칙) · 반각 → 전각(글꼴은 JIS 전각뿐)
  2) 번역의 {n} 줄바꿈 유지 + 17칸 넘는 줄만 띄어쓰기·부호 뒤에서 접기 → 10줄 안이면 이것
  3) 넘치면 «다시 흘리기»: 문장이 안 끝난 줄은 다음 줄과 이어 붙여 다시 접기(『 로 시작·빈 줄·문장 끝은 유지)
  4) 그래도 넘치면 화면 나누기(빌더가 0x02 지우기 + 0x14 를 끼움) — 나눌 자리는 문단 경계 중 가운데에 가까운 곳
  줄마다 «원문 몇 번째 {n} 조각에서 시작했나»를 같이 돌려줌(한 화면을 여러 0x14 로 나눠 찍는 쪽의 경계 옮기기용).
"""
import re

W = 17
MAXL = 10
PUNCT = ',.!?:;)]}\'"~、。，．！？：；）］｝」』】〉》”’…‥・·～〜♪♥'
_sq = re.compile('([' + re.escape(PUNCT) + ']) +(?=\\S)')
BREAK_AFTER = set(PUNCT)
END = re.compile(r'[.!?…』」．！？]$')

HALF = {'.': '．', ',': '，', '!': '！', '?': '？', '~': '〜', '～': '〜', '－': '−', '(': '（', ')': '）', '-': '−', ':': '：', ';': '；',
        '/': '／', '%': '％', '&': '＆', '+': '＋', '=': '＝', '#': '＃', '*': '＊', '<': '〈', '>': '〉', '　': ' ',
        '─': '―'}


def squeeze(s):
    return _sq.sub(r'\1', s)


def fullwidth(s):
    out = []; dq = sq = False
    for ch in s:
        if ch in HALF:
            out.append(HALF[ch])
        elif '0' <= ch <= '9' or 'A' <= ch <= 'Z' or 'a' <= ch <= 'z':
            out.append(chr(ord(ch) + 0xFEE0))
        elif ch == '"':
            out.append('”' if dq else '“'); dq = not dq
        elif ch == "'":
            out.append('’' if sq else '‘'); sq = not sq
        else:
            out.append(ch)
    return ''.join(out)


def norm(ko):
    """번역 칸 → 조각 목록(정규화 끝)"""
    return [squeeze(fullwidth(x.replace('　', ' ')).strip(' ')) for x in ko.split('{n}')]


def _units(s):
    """끊을 수 있는 단위: 띄어쓰기 뒤 · 부호 뒤"""
    out = []; cur = ''
    for i, ch in enumerate(s):
        cur += ch
        nx = s[i + 1] if i + 1 < len(s) else ''
        if ch == ' ' or (ch in BREAK_AFTER or ch in '．，！？〜）』」…') and nx and nx not in BREAK_AFTER and nx not in '．，！？〜）』」…':
            out.append(cur); cur = ''
    if cur:
        out.append(cur)
    return out


def wrap(s):
    if s == '':
        return ['']
    out = []; cur = ''
    for u in _units(s):
        if len((cur + u).rstrip(' ')) > W and cur.strip():
            out.append(cur.rstrip(' ')); cur = u.lstrip(' ')
        else:
            cur += u
    out.append(cur.rstrip(' '))
    for l in out:
        if len(l) > W:
            raise ValueError('17칸 넘는 낱말: %s' % l)
    return out


def _join(a, b):
    """이어 붙이기 — 앞이 부호로 끝나면 공백 없이(부호 뒤 공백 금지 규칙)"""
    return a + b if a[-1:] in BREAK_AFTER or a[-1:] in '．，！？〜）』」…' else a + ' ' + b


def lay_keep(segs):
    lines = []
    for i, s in enumerate(segs):
        for l in wrap(s):
            lines.append((l, i))
    return lines


def lay_flow(segs):
    paras = []                      # (글, 첫 조각 번호)
    for i, s in enumerate(segs):
        if paras and s != '' and paras[-1][0] != '' and not s.startswith(('『', '「')) and not END.search(paras[-1][0]):
            paras[-1] = (_join(paras[-1][0], s), paras[-1][1])
        else:
            paras.append((s, i))
    lines = []
    for t, i in paras:
        for l in wrap(t):
            lines.append((l, i))
    return lines


def layout(ko, avail=MAXL):
    """→ (방식, [(줄, 조각번호)])  방식 = 'keep' | 'flow' | 'split'(avail 넘음)"""
    segs = norm(ko)
    a = lay_keep(segs)
    if len(a) <= avail:
        return 'keep', a, segs
    b = lay_flow(segs)
    if len(b) <= avail:
        return 'flow', b, segs
    return 'split', b, segs


def split_points(lines, avail=MAXL):
    """화면 나눌 줄 번호들 — 문단 첫 줄(조각번호가 바뀌는 곳) 중 고르게, 각 화면 ≤ avail"""
    n = len(lines); S = -(-n // avail)
    cand = [k for k in range(1, n) if lines[k][1] != lines[k - 1][1]]
    pts = []; start = 0
    for s in range(1, S):
        target = start + -(-(n - start) // (S - s + 1))
        ok = [k for k in cand if start < k <= start + avail and n - k <= avail * (S - s)]
        if not ok:
            ok = [k for k in range(start + 1, start + avail + 1) if n - k <= avail * (S - s)]
        k = min(ok, key=lambda k: (abs(k - target), -k))
        pts.append(k); start = k
    return pts


def lay_dense(segs):
    """3D 이벤트 쪽(화면 나눌 수 없음) 전용 — 문장 끝이어도 이어 흘림(『 시작·빈 줄만 유지). 글자는 안 뺌."""
    paras = []
    for i, s in enumerate(segs):
        if paras and s != '' and paras[-1][0] != '' and not s.startswith(('『', '「')):
            paras[-1] = (_join(paras[-1][0], s), paras[-1][1])
        else:
            paras.append((s, i))
    return [(l, i) for t, i in paras for l in wrap(t)]


def layout_one(ko, avail=MAXL):
    """화면 하나에 넣어야 하는 쪽 → (방식, 줄들, 조각) · 'dense' 로도 넘치면 'split'"""
    m, lines, segs = layout(ko, avail)
    if m != 'split':
        return m, lines, segs
    d = lay_dense(segs)
    return ('dense' if len(d) <= avail else 'split'), d, segs
