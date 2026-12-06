# -*- coding: utf-8 -*-
r"""백물어 PoC (2026-12-06) — 받은 스샷 «첫번째 이야기»·«첫번째 이야기2» 두 쪽(STORY006/TEXT.DAT 앞 17줄)만 한글로.
  글자 코드 = JIS 순번 = KANJI.FON 칸(16×16 1bpp 32 B, 7,808칸, 압축 없음, LowRAM 0x2C3000 에 통째 실림 — 스테이트 확인).
  대사 = u16 BE, 줄마다 18 워드 고정 칸(글자 ≤17 + 0x004F 줄 끝 / 0x0056 쪽 끝), 0 = 빈칸(앞 0 = 들여쓰기).
  한글 = 갈무리14 BDF → 원본 잉크 범위(1~14행·1~14열). 칸 = JIS 2수준 한자 중 두 디스크 TEXT/INSTRUCT/0.BIN 어디에도 안 나오는 코드.
  디스크 1 트랙 01 사본에 같은 크기 제자리 쓰기 + MODE1 EDC/ECC → 되읽어 검산.
  python tools/poc.py [--write]
"""
import hashlib, os, shutil, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bdf, jis
from cdrom_ecc import recalc_sector

NAME = 'Koden Koureijutsu - Hyaku Monogatari - Honto ni Atta Kowai Hanashi (Japan) (Disc %d) (%s)'
D1 = NAME % (1, 'Joukan'); D2 = NAME % (2, 'Gekan')
SRC = r'D:\hospi\My Documents\한글패치\SS\ss'
T1 = D1 + ' (Track 01).bin'
T1_MD5 = '35714a55'
OUT = os.path.join(ROOT, 'work', 'build')
EOL, EOP = 0x004F, 0x0056
STRIDE = 18

# 원문 줄 → 번역 (앞 들여쓰기 0 은 원본 그대로 유지)
LINES = [
    ('私は１８歳の予備校生です。', '저는 １８살 재수생입니다．'),
    ('あれは私が小学校低学年の時でした。', '초등학교 저학년 때의 일입니다．'),
    ('いつものようにラジオ体操へ向かう', '평소처럼 라디오 체조에 가던'),
    ('夏休みの朝のことです。', '여름 방학 아침이었습니다．'),
    ('『行ってきまーす』', '『다녀오겠습니다！』'),
    ('家を出ると見なれない女の子が', '집을 나서자 낯선 여자아이가'),
    ('家の前に立っていました。', '집 앞에 서 있었습니다．'),
    ('髪を三つ編みにした', '머리를 세 갈래로 땋은'),
    ('とてもかわいい女の子でした。', '무척 귀여운 여자아이였습니다．'),
    ('その子が私に微笑みかけるのです。', '그 아이가 제게 미소 짓습니다．'),
    ('『何かな、見かけない子だけど』', '『누구지？처음 보는 앤데』'),
    ('『ねえ私、高橋ユミ…', '『있잖아，난 타카하시 유미…'),
    ('あなたのいとこなのよ』', '네 사촌이야』'),
    ('『いとこ？』', '『사촌？』'),
    ('『一緒にラジオ体操行きましょうね』', '『같이 라디오 체조 가자』'),
    ('『えっ、うん』', '『엇，응』'),
    ('『いとこにこんな子いたっけ？』', '『이런 사촌이 있었던가？』'),
]


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''):
            h.update(c)
    return h.hexdigest()


def files(rom):
    sys.path.insert(0, HERE)
    out = {}
    for l in open(os.path.join(ROOT, 'work', 'iso_list.txt'), encoding='utf-8'):
        if l.startswith('/'):
            p, lba, sz = l.split(); out[p] = (int(lba), int(sz))
    return out


def rd(fh, lba, n):
    out = b''
    for i in range((n + 2047) // 2048):
        fh.seek((lba + i) * 2352 + 16); out += fh.read(2048)
    return out[:n]


def walk_iso(fh):
    pvd = rd(fh, 16, 2048)
    out = {}

    def walk(lba, size, base):
        d = rd(fh, lba, size); p = 0
        while p < len(d):
            L = d[p]
            if L == 0:
                p = (p // 2048 + 1) * 2048; continue
            el, sz, fl = struct.unpack_from('<I', d, p + 2)[0], struct.unpack_from('<I', d, p + 10)[0], d[p + 25]
            nm = d[p + 33:p + 33 + d[p + 32]]
            if nm not in (bytes([0]), bytes([1])):
                name = nm.decode('ascii', 'replace').split(';')[0]
                if fl & 2:
                    walk(el, sz, base + name + '/')
                else:
                    out[base + name] = (el, sz)
            p += L
    walk(struct.unpack_from('<I', pvd, 156 + 2)[0], struct.unpack_from('<I', pvd, 156 + 10)[0], '/')
    return out


def used_codes():
    """두 디스크 글자 쓰는 파일 전부의 u16 값(보수적으로 짝수 자리 전부)"""
    used = set()
    for d in (D1, D2):
        tr = [x for x in os.listdir(os.path.join(SRC, d)) if x.endswith('(Track 01).bin')][0]
        rom = os.path.join(SRC, d, tr)
        with open(rom, 'rb') as fh:
            for p, (lba, sz) in walk_iso(fh).items():
                if p.endswith(('TEXT.DAT', 'INSTRUCT.DAT')) or p in ('/0.BIN',):
                    b = rd(fh, lba, sz)
                    used |= set(struct.unpack('>%dH' % (len(b) // 2), b[:len(b) // 2 * 2]))
    return used


def glyph(ch, g, m):
    px = bdf.render(g[ord(ch)], m['ascent'], cell=20, shift_x=0, shift_y=-3)
    for y in range(20):
        for x in range(20):
            if px[y][x] and not (1 <= y <= 14 and 1 <= x <= 14):
                sys.exit('⛔ %s 잉크가 원본 범위(1~14) 밖 (%d,%d)' % (ch, x, y))
    return b''.join(struct.pack('>H', sum(px[y][x] << (15 - x) for x in range(16))) for y in range(16))


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    fon = bytearray(open(os.path.join(ROOT, 'work', 'iso', 'KANJI.FON'), 'rb').read())
    text = bytearray(open(os.path.join(ROOT, 'work', 'iso', 'STORY006_TEXT.DAT'), 'rb').read())
    used = used_codes()
    free = [c for c in range(47 * 94, 83 * 94) if c not in used and jis.j2u(c)]
    hangul = []
    for _, ko in LINES:
        for ch in ko:
            if '가' <= ch <= '힣' and ch not in hangul:
                hangul.append(ch)
    print('한글 %d자 · 빈 2수준 칸 %d' % (len(hangul), len(free)))
    assert len(hangul) <= len(free)
    g, m = bdf.load(r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri14.bdf')
    cmap = {}
    for ch, c in zip(hangul, free):
        fon[c * 32:c * 32 + 32] = glyph(ch, g, m); cmap[ch] = c

    def enc(ch):
        if ch == ' ':
            return 0
        if ch in cmap:
            return cmap[ch]
        try:
            return jis.u2j(ch)
        except Exception:
            sys.exit('⛔ 글자 «%s» 인코딩 없음' % ch)

    w = list(struct.unpack('>%dH' % (len(text) // 2), text))
    for n, (jp, ko) in enumerate(LINES):
        rec = w[n * STRIDE:(n + 1) * STRIDE]
        end = next(i for i, v in enumerate(rec) if v in (EOL, EOP))
        lead = next(i for i, v in enumerate(rec) if v)
        got = ''.join(jis.j2u(v) for v in rec[lead:end])
        if got != jp:
            sys.exit('⛔ 줄 %d 원문 불일치: %s' % (n, got))
        body = [enc(ch) for ch in ko]
        if lead + len(body) > STRIDE - 1:
            sys.exit('⛔ 줄 %d 넘침 %d > %d: %s' % (n, lead + len(body), STRIDE - 1, ko))
        new = [0] * lead + body + [rec[end]]
        new += [0] * (STRIDE - len(new))
        w[n * STRIDE:(n + 1) * STRIDE] = new
    text2 = struct.pack('>%dH' % len(w), *w) + text[len(w) * 2:]
    assert len(text2) == len(text)
    print('칸:', ' '.join('%s=%04X' % (c, cmap[c]) for c in hangul))
    if '--write' not in sys.argv:
        print('(검사만)'); return
    src = os.path.join(SRC, D1, T1)
    if not md5(src).startswith(T1_MD5):
        sys.exit('⛔ 원본 md5 불일치')
    fs = files(src)
    os.makedirs(OUT, exist_ok=True)
    dst = os.path.join(OUT, T1)
    shutil.copyfile(src, dst)
    with open(dst, 'r+b') as fh:
        for p, data in (('/KANJI.FON', fon), ('/STORY006/TEXT.DAT', text2)):
            lba, sz = fs[p]; assert sz == len(data)
            for si in range((sz + 2047) // 2048):
                chunk = bytes(data[si * 2048:(si + 1) * 2048])
                fh.seek((lba + si) * 2352); sec = bytearray(fh.read(2352))
                if sec[16:16 + len(chunk)] == chunk:
                    continue
                sec[16:16 + len(chunk)] = chunk
                fh.seek((lba + si) * 2352); fh.write(recalc_sector(bytes(sec)))
    with open(dst, 'rb') as fh:
        assert rd(fh, *fs['/KANJI.FON']) == bytes(fon) and rd(fh, *fs['/STORY006/TEXT.DAT']) == text2
    # 범위 밖 변경 0
    with open(src, 'rb') as a, open(dst, 'rb') as b:
        ok_secs = set()
        for p in ('/KANJI.FON', '/STORY006/TEXT.DAT'):
            l, s = fs[p]; ok_secs |= set(range(l, l + (s + 2047) // 2048))
        i = 0; bad = []
        while True:
            x = a.read(2352 * 512); y = b.read(2352 * 512)
            if not x:
                break
            if x != y:
                for k in range(len(x) // 2352):
                    if x[k * 2352:(k + 1) * 2352] != y[k * 2352:(k + 1) * 2352] and i + k not in ok_secs:
                        bad.append(i + k)
            i += len(x) // 2352
        assert not bad, bad[:10]
    print('✅ 빌드 %s md5 %s' % (dst, md5(dst)))


if __name__ == '__main__':
    main()
