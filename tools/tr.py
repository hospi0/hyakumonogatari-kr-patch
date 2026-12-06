# -*- coding: utf-8 -*-
r"""백물어 번역 정리 (2026-12-06) — 하스피 번역 my files/번역/hyaku_*.tsv(읽기만) + 전프로젝트 기본 규칙 → work/tr/ko.tsv (빌더 입력)
  규칙(고친 것은 work/tr/changes.tsv 에 전부 기록):
    1 거센소리 — qa.py 가 찾은 «예사소리 첫 글자 이름»(도쿄·지바·기타노…)을 그 줄에서 거센소리로(하스피 규칙 feedback_jp_name_romanization)
    1b 머리글자+선생님 붙여 쓰기(I선생님) · 東京 은 «도쿄» 그대로(하스피 12-06)
    2 한자 병기 «한글(漢字)» 괄호 지움(하스피 12-01 기본 규칙)
    3 손 고침표 work/tr/manual.tsv (번호·바꿀 것·바꾼 것·까닭) — 원문 『』 를 '…' 로 바꾼 줄 되돌림 등
    4 빠진 줄(男/女) = work/tr/manual.tsv 의 «+» 줄
  python tools/tr.py
"""
import collections, csv, glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
TR = os.path.join(ROOT, 'my files', '번역'); SRC = os.path.join(ROOT, 'my files', 'tsv')
OUT = os.path.join(ROOT, 'work', 'tr')
HANJA_PAREN = re.compile(r'[（(][一-鿿々ぁ-ゟァ-ヺ]+[）)]')


def load(d):
    R = collections.OrderedDict()
    for p in sorted(glob.glob(os.path.join(d, 'hyaku_*.tsv'))):
        for l in open(p, encoding='utf-8-sig').read().split('\n')[1:]:
            c = l.split('\t')
            if len(c) >= 3 and c[0].strip():
                R[c[0]] = c + [''] * (4 - len(c))
    return R


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    os.makedirs(OUT, exist_ok=True)
    src = load(SRC); tr = load(TR)
    ch = []                                                   # (번호, 규칙, 전, 후)
    rows = collections.OrderedDict()
    for num, c in src.items():
        rows[num] = [num, c[1], c[2], tr[num][3] if num in tr else '']
    # 1 거센소리 — work/tr/names.tsv(원문 이름·예사·거센·범위): 범위 «이야기» = 그 원문 이름이 나오는 이야기(STORYnnn)의 모든 줄, 번호면 그 줄만.
    #   (12-06 qa 존칭 검출만 쓰면 맨이름이 남아 전수 목록으로 바꿈 — 기묘·기분·가지(火事)·기모노 같은 보통 낱말은 목록에서 뺌)
    def story(pos):
        m = re.search(r'STORY\d+', pos); return m.group(0) if m else pos.split(':')[0]
    sts = collections.defaultdict(set)
    for r in rows.values():
        sts[story(r[1])].add(r[2])
    for l in open(os.path.join(OUT, 'names.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if not l.strip():
            continue
        jp, a, b, rng = l.split('\t')
        for num, r in rows.items():
            if rng == '이야기':
                if not any(jp in t for t in sts[story(r[1])]):
                    continue
            elif num != rng:
                continue
            new = re.sub(r'(?<![가-힣])' + a, b, r[3])
            if new != r[3]:
                ch.append((num, '거센소리', a, b)); r[3] = new
    # 1b 머리글자 + 선생님 붙여 쓰기(하스피 12-06 «I 선생님 → I선생님»)
    for num, r in rows.items():
        new = re.sub(r'([A-ZＡ-Ｚ]) 선생님', r'\1선생님', r[3])
        if new != r[3]:
            ch.append((num, '머리글자선생님', 'X 선생님', 'X선생님')); r[3] = new
    # 2 한자 병기
    for num, r in rows.items():
        for m in HANJA_PAREN.findall(r[3]):
            r[3] = r[3].replace(m, ''); ch.append((num, '한자병기', m, ''))
    # 3·4 손 고침
    mp = os.path.join(OUT, 'manual.tsv')
    for l in open(mp, encoding='utf-8').read().split('\n')[1:]:
        if not l.strip() or l.startswith('#'):
            continue
        num, a, b, why = (l.split('\t') + ['', '', '', ''])[:4]
        if a == '+':
            assert not rows[num][3], num
            rows[num][3] = b
        else:
            assert rows[num][3].count(a) == 1, (num, a)
            rows[num][3] = rows[num][3].replace(a, b)
        ch.append((num, '손:' + why, a, b))
    empty = [n for n, r in rows.items() if not r[3].strip()]
    assert not empty, '빈 번역 %s' % empty[:10]
    with open(os.path.join(OUT, 'ko.tsv'), 'w', encoding='utf-8') as f:
        f.write('번호\t위치\tJP\tKO\n')
        for r in rows.values():
            f.write('\t'.join(r) + '\n')
    with open(os.path.join(OUT, 'changes.tsv'), 'w', encoding='utf-8') as f:
        f.write('번호\t규칙\t전\t후\n')
        for c in ch:
            f.write('\t'.join(c) + '\n')
    print('번역 %d줄 → work/tr/ko.tsv · 고침 %s' % (len(rows), dict(collections.Counter(c[1].split(':')[0] for c in ch))))


if __name__ == '__main__':
    main()
