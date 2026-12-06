# -*- coding: utf-8 -*-
r"""백물어 번역 전수 검사 (2026-12-06, 하스피 번역 my files/번역/hyaku_001~031 — 읽기만)
  검사(전프로젝트 기본 목록 feedback_default_translation_qa):
    형식     열 수·번호·위치·JP 가 추출 원본(my files/tsv)과 같은가 · 빈 KO
    토큰     『』「」（）“” 개수 원문과 다름
    폭       줄(«{n}» 사이) 글자 수 > 17칸(TEXT.DAT 18워드 칸 = 글자 ≤17 + 끝 코드) / 사당·제목 칸 / 메뉴 2칸·남녀 1칸
    줄수     쪽 줄 수 > 원문 칸 수(쪽당 레코드) — 레코드 번호를 스크립트가 가리킬 수 있어 늘리기는 따로 조사
    이름     원문 이름 후보(한자 + さん/君/ちゃん/先生/様/氏, 가타카나 2자+, 지명 목록)의 pykakasi 읽기 → 한글 음역
             «예사소리 첫 글자»(도쿄·지바·다카노…)가 번역에 있으면 거센소리 위반 · 같은 원문 이름의 번역 표기 갈림
    남은원문 번역에 가나·한자 · 한자병기 «한글(漢字)» · 부호뒤공백(빌더가 지움 — 개수만)
    말투     이야기(STORY)마다 서술 끝 «-습니다/-ㅂ니다» vs «-어요/-요» vs «-다» 섞임(보고만)
    글자     한글 서로 다른 음절 수(글꼴 칸 예산)
  출력 work/review/qa_<종류>.tsv + 요약.   C:\claude\utils\whisper-venv\Scripts\python.exe tools/qa.py
"""
import collections, glob, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'my files', 'tsv'); TR = os.path.join(ROOT, 'my files', '번역')
OUT = os.path.join(ROOT, 'work', 'review')
W = 17
JPCH = re.compile(r'[ぁ-ゟァ-ヺ一-鿿々〆]')
HANJA_PAREN = re.compile(r'[（(][一-鿿々]+[）)]')
PUNCT = ',.!?:;)]}\'"~、。，．！？：；）］｝」』】〉》”’…‥・·～〜♪♥'
PSPACE = re.compile('[' + re.escape(PUNCT) + '] +(?=\\S)')
HON = re.compile(r'([一-鿿々ぁ-ゟァ-ヺＡ-Ｚ]{1,5}?)(さん|君|くん|ちゃん|先生|様|氏|さま)')
KATA = re.compile(r'[ァ-ヺ][ァ-ヺー]{1,}')
PLACES = ['東京', '京都', '大阪', '千葉', '埼玉', '神奈川', '栃木', '茨城', '群馬', '静岡', '愛知', '兵庫', '広島', '福岡', '北海道', '宮城',
          '高知', '滋賀', '長野', '新潟', '札幌', '横浜', '川崎', '目黒', '市ヶ谷', '国立', '尾瀬', '富士', '青木ヶ原', '鎌倉', '奈良', '神戸',
          '仙台', '名古屋', '渋谷', '新宿', '池袋', '品川', '多摩', '八王子', '立川', '所沢', '秩父', '箱根', '熱海', '軽井沢', '日光', '大宮',
          '千駄ヶ谷', '代々木', '高尾', '高円寺', '吉祥寺', '中野', '杉並', '世田谷', '練馬', '板橋', '足立', '葛飾', '江戸川', '台東', '浅草',
          '上野', '秋葉原', '御茶ノ水', '銀座', '築地', '月島', '田町', '赤坂', '六本木', '麻布', '青山', '原宿', '恵比寿', '五反田', '大崎',
          '蒲田', '大森', '鶴見', '川口', '浦和', '岡山', '鳥取', '島根', '山口', '徳島', '香川', '愛媛', '大分', '熊本', '宮崎', '鹿児島', '沖縄',
          '関西', '九州', '四国', '東北', '北陸', '湘南', '房総', '伊豆', '筑波', '土浦', '水戸', '宇都宮', '前橋', '高崎', '甲府', '松本', '金沢',
          '富山', '福井', '岐阜', '津', '大津', '和歌山', '姫路', '堺', '天王寺', '梅田', '難波', '心斎橋', '十三']

# ── 가나 → 한글(일본어 표기, 첫 글자 거센소리/예사소리 두 벌) ─────────────
_V = {'a': 'ㅏ', 'i': 'ㅣ', 'u': 'ㅜ', 'e': 'ㅔ', 'o': 'ㅗ'}
KANA = {}
for row, cons in (('かきくけこ', 'k'), ('がぎぐげご', 'g'), ('さしすせそ', 's'), ('ざじずぜぞ', 'z'), ('たちつてと', 't'), ('だぢづでど', 'd'),
                  ('なにぬねの', 'n'), ('はひふへほ', 'h'), ('ばびぶべぼ', 'b'), ('ぱぴぷぺぽ', 'p'), ('まみむめも', 'm'), ('らりるれろ', 'r'),
                  ('あいうえお', '')):
    for ch, v in zip(row, 'aiueo'):
        KANA[ch] = cons + v
KANA.update({'や': 'ya', 'ゆ': 'yu', 'よ': 'yo', 'わ': 'wa', 'を': 'o', 'ゐ': 'i', 'ゑ': 'e'})
KANA['し'] = 'shi'; KANA['ち'] = 'chi'; KANA['つ'] = 'tsu'; KANA['じ'] = 'ji'; KANA['ぢ'] = 'ji'; KANA['づ'] = 'zu'; KANA['ふ'] = 'fu'
CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ'; JUNG = 'ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ'; JONG = ' ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ'


def syl(c, v, j=' '):
    return chr(0xAC00 + (CHO.index(c) * 21 + JUNG.index(v)) * 28 + JONG.index(j))


def kana2hangul(h, aspirate_first):
    """히라가나 읽기 → 한글(외래어 표기 + 첫 글자 거센소리 선택). 장음(う·ー) 생략, っ→ㅅ받침, ん→ㄴ받침"""
    h = h.replace('ー', '')
    out = []; i = 0
    first = True
    while i < len(h):
        c = h[i]; nx = h[i + 1] if i + 1 < len(h) else ''
        if c == 'っ':
            if out: out[-1] = (out[-1][0], out[-1][1], 'ㅅ')
            i += 1; continue
        if c == 'ん':
            if out: out[-1] = (out[-1][0], out[-1][1], 'ㄴ')
            i += 1; continue
        if c == 'う' and out and out[-1][1] in ('ㅗ', 'ㅛ', 'ㅜ', 'ㅠ') and out[-1][2] == ' ':
            i += 1; continue
        if c == 'お' and out and out[-1][1] in ('ㅗ', 'ㅛ') and out[-1][2] == ' ':
            i += 1; continue
        r = KANA.get(c)
        if r is None:
            return None
        small = {'ゃ': 'ya', 'ゅ': 'yu', 'ょ': 'yo'}.get(nx)
        if small:
            base = r[:-1] if r.endswith('i') else r
            if base in ('sh', 'ch', 'j'):
                r = base + small[1]
            else:
                r = base + small
            i += 1
        i += 1
        # 자음·모음 → 자모
        m = re.match(r'(ts|sh|ch|[kgsztdnhbpmrjfwy]?)(y?)([aiueo])', r)
        cons, y, v = m.groups()
        if cons in ('y', 'w'):
            y, cons = cons, ''
        V = {'a': 'ㅏ', 'i': 'ㅣ', 'u': 'ㅜ', 'e': 'ㅔ', 'o': 'ㅗ'}[v]
        if y == 'y':
            V = {'ㅏ': 'ㅑ', 'ㅜ': 'ㅠ', 'ㅗ': 'ㅛ', 'ㅔ': 'ㅖ', 'ㅣ': 'ㅣ'}[V]
        if y == 'w':
            V = {'ㅏ': 'ㅘ', 'ㅗ': 'ㅗ'}.get(V, V)
        if cons in ('sh', 'ch', 'j') and V in ('ㅑ', 'ㅠ', 'ㅛ'):
            V = {'ㅑ': 'ㅏ', 'ㅠ': 'ㅜ', 'ㅛ': 'ㅗ'}[V]
        if cons == 'ts':
            C, V = 'ㅊ', 'ㅡ'
        else:
            asp = aspirate_first or not first
            C = {'k': 'ㅋ' if asp else 'ㄱ', 'g': 'ㄱ', 's': 'ㅅ', 'sh': 'ㅅ', 'z': 'ㅈ', 'j': 'ㅈ', 't': 'ㅌ' if asp else 'ㄷ', 'ch': 'ㅊ' if asp else 'ㅈ',
                 'd': 'ㄷ', 'n': 'ㄴ', 'h': 'ㅎ', 'f': 'ㅎ', 'b': 'ㅂ', 'p': 'ㅍ', 'm': 'ㅁ', 'r': 'ㄹ', '': 'ㅇ'}[cons]
            if cons == 'f':
                V = 'ㅜ' if V == 'ㅜ' else V
        out.append((C, V, ' ')); first = False
    return ''.join(syl(*x) for x in out)


def load(d):
    R = collections.OrderedDict()
    for p in sorted(glob.glob(os.path.join(d, 'hyaku_*.tsv'))):
        lines = open(p, encoding='utf-8-sig').read().split('\n')
        for k, l in enumerate(lines[1:], 2):
            if not l.strip():
                continue
            c = l.split('\t')
            R[c[0]] = (os.path.basename(p), k, c)
    return R


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    import pykakasi
    kks = pykakasi.kakasi()
    os.makedirs(OUT, exist_ok=True)
    src = load(SRC); tr = load(TR)
    idx = json.load(open(os.path.join(ROOT, 'work', 'extract', 'index.json'), encoding='utf-8'))
    nrec = {e['pos']: e['nrec'] for e in idx['text']}
    reck = {e['pos']: e['kind'] for e in idx['rec']}
    menu = {e['pos']: e['n'] for e in idx['menu']}
    out = collections.defaultdict(list)

    def add(kind, fn, ln, num, pos, msg, jp='', ko=''):
        out[kind].append((fn, ln, num, pos, msg, jp, ko))

    names = collections.defaultdict(collections.Counter)   # 원문 이름 → {번역 표기: 수}
    tone = collections.defaultdict(collections.Counter)
    sylls = collections.Counter()
    for num, (fn, ln, c) in tr.items():
        if num not in src:
            add('형식', fn, ln, num, '', '추출 원본에 없는 번호'); continue
        s = src[num][2]
        if len(c) != 4:
            add('형식', fn, ln, num, c[1] if len(c) > 1 else '', '열 수 %d' % len(c)); continue
        _, pos, jp, ko = c
        if pos != s[1] or jp != s[2]:
            add('형식', fn, ln, num, pos, '위치·원문이 추출본과 다름', jp, ko)
        if not ko.strip():
            add('빈번역', fn, ln, num, pos, '번역 없음', jp); continue
        for a, b in ('『』', '「」', '（）', '“”'):
            for ch in (a, b):
                if jp.count(ch) != ko.count(ch):
                    add('토큰', fn, ln, num, pos, '%s 원문 %d · 번역 %d' % (ch, jp.count(ch), ko.count(ch)), jp, ko)
        if JPCH.search(ko):
            add('남은원문', fn, ln, num, pos, ''.join(sorted(set(JPCH.findall(ko)))), jp, ko)
        for m in HANJA_PAREN.findall(ko):
            add('한자병기', fn, ln, num, pos, m, jp, ko)
        if PSPACE.search(ko):
            add('부호뒤공백', fn, ln, num, pos, '%d곳' % len(PSPACE.findall(ko)), jp, ko)
        lines = ko.split('{n}')
        if pos in menu:
            lim = 2 * menu[pos] if menu[pos] == 2 else 1
            if len(ko) > (2 if menu[pos] == 2 else 1):
                add('폭', fn, ln, num, pos, '메뉴 %d칸인데 %d자' % (menu[pos], len(ko)), jp, ko)
        elif pos in reck:
            lim = 16 if reck[pos] == '이야기 제목' else W
            if len(lines) > 1 or len(ko) > lim:
                add('폭', fn, ln, num, pos, '%s 한 칸 ≤%d자인데 %d자%s' % (reck[pos], lim, len(ko), ' · 줄바꿈' if len(lines) > 1 else ''), jp, ko)
        else:
            for i, l in enumerate(lines):
                if len(l) > W:
                    add('폭', fn, ln, num, pos, '%d번째 줄 %d칸 > %d' % (i + 1, len(l), W), jp, l)
            n0 = nrec.get(pos)
            if n0 and len(lines) > n0:
                add('줄수', fn, ln, num, pos, '줄 %d > 원문 칸 %d' % (len(lines), n0), jp, ko)
            if len(lines) > 9:
                add('줄수', fn, ln, num, pos, '줄 %d > 한 쪽 9줄' % len(lines), jp, ko)
            st = pos.split(':')[1] if ':' in pos else ''
            narr = re.sub(r'『[^』]*』|「[^」]*」', '', ko.replace('{n}', ''))
            for e in re.findall(r'(습니다|ㅂ니다|니다|어요|아요|에요|예요|해요|죠|지요|었다|았다|였다|했다|이다|한다|는다)[.。…!?]', narr):
                tone[st]['존대(습니다)' if e.endswith('니다') else '존대(요)' if e in ('어요', '아요', '에요', '예요', '해요', '죠', '지요') else '평서(다)'] += 1
        for ch in ko:
            if 0xAC00 <= ord(ch) <= 0xD7A3:
                sylls[ch] += 1
        # 이름 후보
        cands = set(m.group(1) for m in HON.finditer(jp)) | set(KATA.findall(jp)) | set(p for p in PLACES if p in jp)
        for nm in cands:
            if len(nm) < 2 and not re.match(r'[一-鿿]', nm):
                continue
            rd = ''.join(x['hira'] for x in kks.convert(nm))
            asp, plain = kana2hangul(rd, True), kana2hangul(rd, False)
            if not asp:
                continue
            body = ko.replace('{n}', '')
            if plain != asp and plain in body and asp not in body:
                add('거센소리', fn, ln, num, pos, '%s(%s) → «%s» 대신 «%s»' % (nm, rd, plain, asp), jp, ko)
                names[nm][plain] += 1
            elif asp in body:
                names[nm][asp] += 1
            else:
                names[nm]['(못 찾음:%s)' % asp] += 1
    for num in src:
        if num not in tr:
            add('빠짐', src[num][0], src[num][1], num, src[num][2][1], '번역 파일에 없는 줄', src[num][2][2])
    # 이름 갈림
    for nm, cn in sorted(names.items(), key=lambda x: -sum(x[1].values())):
        real = {k: v for k, v in cn.items() if not k.startswith('(')}
        if len(real) > 1:
            add('이름갈림', '', '', '', '', '%s → %s' % (nm, ' / '.join('%s×%d' % kv for kv in cn.most_common())))
    for st, cn in sorted(tone.items()):
        if len(cn) > 1 and min(cn.values()) >= 2:
            add('말투', '', '', '', st, ' · '.join('%s %d' % kv for kv in cn.most_common()))
    for k in list(out) + ['_']:
        pass
    for f in glob.glob(os.path.join(OUT, 'qa_*.tsv')):
        os.remove(f)
    for kind, rows in out.items():
        with open(os.path.join(OUT, 'qa_%s.tsv' % kind), 'w', encoding='utf-8') as f:
            f.write('파일\t줄\t번호\t위치\t내용\tJP\tKO\n')
            for r in rows:
                f.write('\t'.join(str(x) for x in r) + '\n')
    print('번역 %d줄 / 원본 %d줄 · 한글 음절 %d종' % (len(tr), len(src), len(sylls)))
    for kind in ('형식', '빠짐', '빈번역', '토큰', '폭', '줄수', '거센소리', '이름갈림', '남은원문', '한자병기', '부호뒤공백', '말투'):
        print('  %-6s %d' % (kind, len(out.get(kind, []))))
    json.dump(sorted(sylls), open(os.path.join(OUT, 'qa_syllables.json'), 'w', encoding='utf-8'), ensure_ascii=False)


if __name__ == '__main__':
    main()
