# -*- coding: utf-8 -*-
r"""백물어 번역 TSV 추출 (2026-12-06)
  글자 = u16 BE JIS 순번(tools/jis.py). 0 = 　(빈칸·채움), 0x004F = 줄 끝, 0x0056 = 쪽 끝(＠ 그림이지만 찍지 않음).
  1) STORYnnn/TEXT.DAT (디스크 1: 38개, 디스크 2: 50개) — 18워드 고정 칸 한 줄. 쪽(0x0056 든 줄까지) = TSV 한 줄.
     JP 칸 = 줄마다 앞 들여쓰기(0) 떼고 끝 코드 떼어 «{n}» 으로 이음. 줄 안 중간 0x004F 도 {n}.
  2) HOKORA/OSAYO.DAT — 18워드 칸 하나 = 한 줄(들여쓰기로 가운데 맞춤, 끝 코드 없음).
  3) OPENING/TXT_OPT.DAT — 이야기 제목 18워드 칸(가운데 맞춤, 17번째 칸의 ＠ 는 표시용 — 빌더가 원본 그대로 둠).
  4) 0.BIN — 남녀 선택 男/女(코드 리터럴 1칸, 두 곳) · 타이틀 메뉴 新規/継続/設定, 설정 화면 設定/音源/終了 (낱말마다 2칸 고정).
     이름 입력 가나표(0x79444~)는 이름 입력 설계 때 따로(TSV 제외).
  그림 글자(契約書·名前·生年月日·はい・いいえ·警告·降霊術の手引書·붓글씨 시 등)는 그림 — TSV 제외.
  출력: my files/tsv/hyaku_NNN.tsv (18KB 단위, 하스피 지시 위치) + work/extract/index.json(빌더용 원본 배치, 왕복 검산)
  python tools/extract.py
"""
import json, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import disc, jis

EOL, EOP, W = 0x004F, 0x0056, 18
SPLIT = 18 * 1024
MENU = [(0x5765C, '타이틀 메뉴'), (0x57660, '타이틀 메뉴'), (0x57664, '타이틀 메뉴'),
        (0x1C5E, '설정 화면'), (0x1C62, '설정 화면'), (0x1C66, '설정 화면')]
# 남녀 선택 男/女 = SH-2 코드 리터럴(u16 JIS) — 같은 값이 두 함수 리터럴 풀에 (12-06)
SEX = [((0x11D1E, 0x11EC0), '남녀 선택'), ((0x11D22, 0x11EBA), '남녀 선택')]


def ch(v):
    if v == EOL or v == EOP:
        return '{n}'
    c = jis.j2u(v)
    if c is None:
        raise ValueError('JIS 밖 코드 %X' % v)
    return c


def rec_text(rec):
    """18워드 칸 → (앞 들여쓰기 수, 글자열, 끝 코드 목록) — 뒤 채움 0 은 버림"""
    last = max((i for i, v in enumerate(rec) if v), default=-1)
    if last < 0:
        return 0, '', []
    lead = next(i for i, v in enumerate(rec) if v)
    body = list(rec[lead:last + 1])
    end = []
    if body and body[-1] in (EOL, EOP):
        end = [body.pop()]
    return lead, ''.join(ch(v) for v in body), end


def words(b):
    return struct.unpack('>%dH' % (len(b) // 2), b[:len(b) // 2 * 2])


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rows = []; index = {'text': [], 'rec': [], 'menu': []}
    stat = {'쪽': 0, '줄': 0, '글자': 0}
    for n in (0, 1):
        fs = disc.files(n)
        for p in sorted(x for x in fs if x.endswith('/TEXT.DAT')):
            b = disc.read(n, p, fs)
            assert len(b) % (W * 2) == 0, p
            w = words(b); nrec = len(w) // W
            r = 0
            while r < nrec:
                start = r; lines = []
                while r < nrec:
                    rec = w[r * W:(r + 1) * W]
                    lead, t, end = rec_text(rec)
                    lines.append(t); r += 1
                    if EOP in rec:
                        break
                if not any(lines):
                    continue
                story = p.split('/')[1]
                pos = 'D%d:%s:%d' % (n + 1, story, start)
                rows.append((pos, '{n}'.join(lines)))
                index['text'].append({'pos': pos, 'disc': n, 'path': p, 'rec0': start, 'nrec': r - start})
                stat['쪽'] += 1; stat['줄'] += r - start; stat['글자'] += sum(len(x.replace('{n}', '')) for x in lines)
            # 왕복: 칸 다시 맞춰 원본과 같은지
            rebuilt = []
            for k in range(nrec):
                rec = w[k * W:(k + 1) * W]
                lead, t, end = rec_text(rec)
                toks = []; i = 0
                while i < len(t):
                    if t.startswith('{n}', i):
                        toks.append(EOL); i += 3
                    else:
                        toks.append(jis.u2j(t[i])); i += 1
                full = [0] * lead + toks + end
                full += [0] * (W - len(full))
                rebuilt += full
            # 줄 안 EOP 가 {n} 으로 바뀐 경우를 원본 값으로 되돌려 비교(쪽 끝은 end 에 있음)
            diff = [k for k in range(len(w)) if rebuilt[k] != w[k] and not (w[k] == EOP and rebuilt[k] == EOL)]
            assert not diff, (p, diff[:5])
    for n, p, kind in ((0, '/HOKORA/OSAYO.DAT', '사당 소녀'), (0, '/OPENING/TXT_OPT.DAT', '이야기 제목')):
        b = disc.read(n, p); b2 = disc.read(1, p)
        assert b == b2, '디스크 1·2 다름 %s' % p
        w = words(b)
        for k in range(len(w) // W):
            rec = w[k * W:(k + 1) * W]
            body = [v for v in rec]
            # 이야기 제목: 17번째 칸 ＠(0x56) 은 표시 장식 → 글자에서 뺌
            flag = rec[W - 1] == EOP
            core = list(rec[:W - 1]) if flag else list(rec)
            if not any(core):
                continue
            lead = next(i for i, v in enumerate(core) if v)
            last = max(i for i, v in enumerate(core) if v)
            t = ''.join(jis.j2u(v) for v in core[lead:last + 1])
            pos = '%s:%d' % (p.strip('/').replace('/', '_'), k)
            rows.append((pos, t))
            index['rec'].append({'pos': pos, 'path': p, 'rec': k, 'lead': lead, 'flag': flag, 'kind': kind})
    m0 = disc.read(0, '/0.BIN'); m1 = disc.read(1, '/0.BIN'); assert m0 == m1
    for off, kind in MENU:
        t = ''.join(jis.j2u(v) for v in words(m0[off:off + 4]))
        pos = '0.BIN:%X(2칸)' % off
        rows.append((pos, t)); index['menu'].append({'pos': pos, 'off': off, 'n': 2, 'kind': kind})
    for offs, kind in SEX:
        vs = [struct.unpack_from('>H', m0, o)[0] for o in offs]; assert len(set(vs)) == 1
        pos = '0.BIN:%s(1칸)' % '+'.join('%X' % o for o in offs)
        rows.append((pos, jis.j2u(vs[0]))); index['menu'].append({'pos': pos, 'offs': list(offs), 'n': 1, 'kind': kind})
    # TSV 쓰기 (18KB 단위)
    od = os.path.join(ROOT, 'my files', 'tsv'); os.makedirs(od, exist_ok=True)
    for f in os.listdir(od):
        if f.startswith('hyaku_') and f.endswith('.tsv'):
            os.remove(os.path.join(od, f))
    head = '번호\t위치\tJP\tKO\n'
    files = []; cur = head
    for i, (pos, t) in enumerate(rows, 1):
        line = '%05d\t%s\t%s\t\n' % (i, pos, t)
        if len((cur + line).encode('utf-8')) > SPLIT and cur != head:
            files.append(cur); cur = head
        cur += line
    files.append(cur)
    for i, c in enumerate(files, 1):
        open(os.path.join(od, 'hyaku_%03d.tsv' % i), 'w', encoding='utf-8', newline='\n').write(c)
    os.makedirs(os.path.join(ROOT, 'work', 'extract'), exist_ok=True)
    json.dump(index, open(os.path.join(ROOT, 'work', 'extract', 'index.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    uniq = set(c for _, t in rows for c in t.replace('{n}', ''))
    print('TSV 줄 %d (이야기 쪽 %d · 줄 %d · 글자 %d / 사당·제목 %d / 메뉴 %d) → 파일 %d개 · 서로 다른 글자 %d' % (
        len(rows), stat['쪽'], stat['줄'], stat['글자'], len(index['rec']), len(index['menu']), len(files), len(uniq)))


if __name__ == '__main__':
    main()
