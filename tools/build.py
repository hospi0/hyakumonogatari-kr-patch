# -*- coding: utf-8 -*-
r"""백물어 한글 빌더 (2026-12-06)
  입력: work/tr/ko.tsv(tools/tr.py) · work/extract/index.json · 원본 트랙 01(D:, 읽기만) · 그림 work/gfx_kr/out · 자막 영상 work/movsub
  1) 글꼴 KANJI.FON — 한글 음절을 «원문 어디에도 안 쓰인» JIS 1·2수준 한자 칸에(그래서 번역 안 한 글은 일본어 그대로 바르게 나옴)
     Galmuri14 → 원본 잉크 범위 1~14 (PoC 와 같은 렌더, 실기 확인)
  2) 이야기 TEXT.DAT + INSTRUCT.DAT (3D 탐색 14편 = 0x2F 명령 쓰는 이야기는 아직 제외 — EVD 분석 뒤)
     배치 tools/layout.py(17칸·10줄) · 0x14 쪽 찍기 명령 줄 범위 새로 · 10줄 넘는 쪽은 0x02 지우기 + 0x14 끼워 화면 나눔
     ★시계 다시 맞춤: 찍기 시간 = 줄×18×속도 → 늘어난 만큼 뒤 명령 시각을 민다(찍는 도중 명령은 비례) — docs §이야기 진행 엔진
  3) 사당 소녀 OSAYO.DAT · 이야기 제목 TXT_OPT.DAT · 0.BIN 메뉴(2칸)·남녀(1칸)
  4) 그림 글자(OPENING 29·이야기 SCL 19) · 자막 영상 35편
  4b) 해설 음성 자막(tools/vs_hook.py, work/voicesub/sub.tsv): 해설 이야기 TEXT.DAT(새 파일, 'SUB1') · 훅 코드 KANJI.FON 남는 칸 ·
      0.BIN slSynch 리터럴·깃발·텍스처 표 칸
  5) 트랙 1 다시 쓰기 tools/isow.py(커진 파일은 파일 영역 끝으로, 트랙 1 늘림, .CDA·PVD 같이 밀기)
  python tools/build.py            검사만(파일 안 씀) — 표·크기·시각 검산 보고
  python tools/build.py --write    work/build/ 에 트랙 01 두 장 (★하스피 허락 뒤에만)
"""
import collections, csv, hashlib, json, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bdf, disc, evd, jis, layout as L, name_hook as NH, namein_kr, vs_hook as VS

EOL, EOP, W = 0x004F, 0x0056, 18
TEXT_MAX = 0x2B1800 - 0x2AA000          # 30,720 B (RAM 0x2AA000 대사 → 0x2B1800 명령 파일 시작)
INSTR_MAX = 0x2C0000 - 0x2B1800         # 59,392 B: 0x2B1800 명령 → 다음 고정 영역 0x2C0000(0.BIN 상수 20곳). 사이 주소 상수 없음(12-06 검색)
INSTR_ORIG_MAX = 9856                    # 원본 최대 — 넘으면 보고
GAL = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri14.bdf'
NAME_J0, NAME_CODE_CELLS = 6418, 400     # 빈 칸 가장 긴 연속 구간(6418~6989, 572칸) 앞쪽 — 자모 40 + 코드·표 ≤ 400칸(12.8KB)
NAME_INFO = {}
VS_INFO = {}
VS_CELLS = 64                            # 해설 자막 훅 코드·표(약 1.8KB) — 한글 배정 뒤 남는 칸 중 가장 높은 연속 구간
D3 = {'004', '011', '020', '026', '032', '047', '055', '061', '064', '071', '077', '084', '091', '096'}
OUT = os.path.join(ROOT, 'work', 'build')
LOG = []


def log(*a):
    s = ' '.join(str(x) for x in a); LOG.append(s); print(s, flush=True)


def words(b):
    return list(struct.unpack('>%dH' % (len(b) // 2), b[:len(b) // 2 * 2]))


# ── 1 글꼴 ──────────────────────────────────────────────
def used_codes():
    used = set()
    idx = json.load(open(os.path.join(ROOT, 'work', 'extract', 'index.json'), encoding='utf-8'))
    for e in idx['text']:
        pass
    for n in (0, 1):
        fs = disc.files(n)
        for p in fs:
            if p.endswith('/TEXT.DAT') or p in ('/HOKORA/OSAYO.DAT', '/OPENING/TXT_OPT.DAT'):
                used |= set(words(disc.read(n, p, fs)))
    m = disc.read(0, '/0.BIN')
    for e in idx['menu']:
        if 'off' in e:
            used |= set(words(m[e['off']:e['off'] + 4]))
        else:
            used |= {struct.unpack_from('>H', m, o)[0] for o in e['offs']}
    return used


def glyph(ch, g, m):
    px = bdf.render(g[ord(ch)], m['ascent'], cell=20, shift_x=0, shift_y=-3)
    for y in range(20):
        for x in range(20):
            if px[y][x] and not (1 <= y <= 14 and 1 <= x <= 14):
                raise SystemExit('⛔ %s 잉크가 원본 범위(1~14) 밖 (%d,%d)' % (ch, x, y))
    return b''.join(struct.pack('>H', sum(px[y][x] << (15 - x) for x in range(16))) for y in range(16))


def make_font(hangul):
    fon = bytearray(disc.read(0, '/KANJI.FON'))
    assert bytes(fon) == disc.read(1, '/KANJI.FON')
    used = used_codes()
    free = [c for c in range(15 * 94, len(fon) // 32) if jis.j2u(c) and c not in used]
    # 이름 입력(자모 조합, tools/name_hook.py): 자모 40 = J0~ 연속 칸 · 조합 코드+표 = 그 뒤 연속 칸(상주 0x002C3000) · KS 2350 음절 전부 오름차순
    rsv = set(range(NAME_J0, NAME_J0 + 40 + NAME_CODE_CELLS))
    assert rsv <= set(free), '이름 입력 예약 칸이 빈 칸 아님'
    free = [c for c in free if c not in rsv]
    hangul = set(hangul) | set(NH.KS)
    if len(hangul) > len(free):
        raise SystemExit('⛔ 한글 %d자 > 빈 칸 %d' % (len(hangul), len(free)))
    g, m = bdf.load(GAL)
    cmap = {}
    for ch, c in zip(sorted(hangul), free):
        fon[c * 32:c * 32 + 32] = glyph(ch, g, m); cmap[ch] = c
    for k, ch in enumerate(NH.JAMO):
        c = NAME_J0 + k; fon[c * 32:c * 32 + 32] = glyph(ch, g, m); cmap[ch] = c
    codes = [cmap[ch] for ch in NH.KS]
    assert codes == sorted(codes)
    base = NH.FONT_BASE + (NAME_J0 + 40) * 32
    bl, P = NH.blob(base, codes, NAME_J0)
    assert len(bl) <= NAME_CODE_CELLS * 32, ('이름 코드 넘침', len(bl))
    o = (NAME_J0 + 40) * 32; fon[o:o + len(bl)] = bl
    NAME_INFO.update(entry=P['labels']['entry'], size=len(bl))
    # 해설 자막 훅: 한글 배정 뒤 남는 칸(배정을 안 흔들게)에서 가장 높은 연속 VS_CELLS 칸
    left = sorted(set(free[len(hangul):]))
    runs = [c for c in left if all(c + k in left for k in range(VS_CELLS))]
    assert runs, '해설 자막 훅 칸 없음'
    c0 = runs[-1]; vbase = NH.FONT_BASE + c0 * 32
    vb, VL = VS.blob(vbase)
    assert len(vb) <= VS_CELLS * 32, ('자막 훅 넘침', len(vb))
    fon[c0 * 32:c0 * 32 + len(vb)] = vb
    VS_INFO.update(entry=VL['entry'], cell=c0, size=len(vb))
    log('글꼴: 한글 %d자(KS 2350 전부 — 이름 입력용) + 자모 40 + 이름 조합 코드 %d B → 원문이 안 쓰는 한자 칸(빈 칸 %d 중)' % (
        len(hangul), len(bl), len(free) + len(rsv)))
    return bytes(fon), cmap


def encoder(cmap):
    def enc(ch):
        if ch == ' ':
            return 0
        if ch in cmap:
            return cmap[ch]
        try:
            c = jis.u2j(ch)
        except Exception:
            raise SystemExit('⛔ 글자 «%s»(U+%04X) 코드 없음' % (ch, ord(ch)))
        if jis.j2u(c) != ch or c in (EOL, EOP):
            raise SystemExit('⛔ 글자 «%s» 코드 %X 쓸 수 없음' % (ch, c))
        return c
    enc.cmap = cmap
    return enc


# ── 2 이야기 ─────────────────────────────────────────────
class Cmd:
    def __init__(self, w, key):
        self.w = list(w); self.key = key

    @property
    def t(self):
        return self.w[0] << 16 | self.w[1]

    @t.setter
    def t(self, v):
        self.w[0], self.w[1] = v >> 16, v & 0xFFFF

    def pack(self):
        return struct.pack('>14H', *self.w)


def story(n, path, pages, rows, enc, stat):
    st = path.split('/')[1][5:]
    ins_p = path.replace('TEXT.DAT', 'INSTRUCT.DAT')
    fs = disc.files(n)
    ins = disc.read(n, ins_p, fs)
    C = [Cmd(struct.unpack('>14H', ins[i:i + 28]), i // 28) for i in range(0, len(ins), 28)]
    P = [c for c in C if c.w[2] == 0x14]
    NL = sum(e['nrec'] for e in pages)
    evd_pages = set()
    if st in D3:                         # 3D 탐색: 0x2F 앞 INSTRUCT · 이벤트 쪽은 EVD(evd.py) · 0x2F 뒤 INSTRUCT 는 EVD 끝 다음 줄
        S = evd.screens(n, st, NL, fs)
        si = [s for s in S if s[0] == 'ins']
        assert len(si) == len(P), path
        for c, s in zip(P, si):
            assert c.w[9] - c.w[5] == s[2] - s[1]; c.g0, c.g1 = s[1], s[2]
        r0 = {e['rec0']: i for i, e in enumerate(pages)}
        evd_pages = {r0[s[1]] for s in S if s[0] == 'evd' and s[1] in r0}
    else:
        g = 0
        for c in P:
            c.g0 = g; g += c.w[9] - c.w[5]; c.g1 = g
        assert g == NL, (path, g)
    # 쪽(번역 줄) ↔ 0x14 묶음
    for c in P:
        c.page = next(i for i, e in enumerate(pages) if e['rec0'] <= c.g0 < e['rec0'] + e['nrec'])
    grp = collections.defaultdict(list)
    for c in P:
        grp[c.page].append(c)
    T = lambda c: ((c.w[9] - c.w[5]) * 18 - 1) * c.w[6] + 1     # 첫 칸은 명령 프레임에 바로 — STORY062 1줄 쪽이 52프레임 뒤 다음 쪽(원본 유일한 빠듯한 곳)
    for a, b in zip(sorted(P, key=lambda c: c.t), sorted(P, key=lambda c: c.t)[1:]):
        assert b.t >= a.t + T(a), ('찍는 도중 다음 쪽', path, hex(a.t), hex(b.t))
    lines_out = []                       # (글, 끝 코드)
    newcmds = []                         # 끼울 명령(Cmd)
    clear_t = next((c for c in C if c.w[2] == 2 and c.w[3] == 0 and c.w[4] == 0), None)
    new_rec0, new_len = {}, {}
    for pi, e in enumerate(pages):
        cs = grp[pi]
        ko = rows[e['pos']][3]
        new_rec0[pi] = len(lines_out)
        if not cs:                       # EVD 쪽(한 0x14 = 한 화면, 나눌 수 없음)
            assert pi in evd_pages, (path, pi, '어디서도 안 찍는 쪽')
            mode, lines, segs = L.layout_one(ko)
            stat['mode_' + mode] += 1
            if mode == 'split':
                raise SystemExit('⛔ 3D 이벤트 쪽 10줄 넘침 %s' % e['pos'])
            for k, (txt, _) in enumerate(lines):
                lines_out.append((txt, EOP if k == len(lines) - 1 else EOL))
            new_len[pi] = len(lines)
            continue
        mode, lines, segs = L.layout(ko)
        stat['mode_' + mode] += 1
        s0 = cs[0].w[5]
        if mode == 'split' and s0:
            raise SystemExit('⛔ 들여 찍는 쪽인데 넘침 %s' % e['pos'])
        Ln = len(lines)
        # 묶음 경계(원문 줄 → 새 줄)
        nb = [0]
        for c in cs[1:]:
            b = c.g0 - e['rec0']
            if len(segs) == e['nrec']:
                k = next((i for i, (_, si) in enumerate(lines) if si >= b), Ln)
            else:
                k = round(b * Ln / e['nrec'])
            k = min(max(k, nb[-1] + 1), Ln - (len(cs) - len(nb)))
            nb.append(k)
        nb.append(Ln)
        # 화면 나눔 자리
        brk = L.split_points(lines) if Ln > L.MAXL - s0 else []
        stops = sorted(set(nb[1:-1]) | set(brk))
        cuts = [0] + stops + [Ln]
        base = len(lines_out)
        pieces = []
        for a, b in zip(cuts, cuts[1:]):
            ci = max(i for i in range(len(cs)) if nb[i] <= a)
            scr0 = max([0] + [x for x in brk if x <= a])
            off = s0 if scr0 == 0 else 0
            wait = cs[ci].w[10] if b in nb[1:] else 1
            pieces.append((ci, a, b, wait, a in brk, off + a - scr0, off + b - scr0))
        for ci, a, b, wait, newscr, sl0, sl1 in pieces:
            assert sl1 <= L.MAXL
        for k, (txt, _) in enumerate(lines):
            last = next(p for p in pieces if p[1] <= k < p[2])
            term = EOP if (k == last[2] - 1 and last[3] == 1) else EOL
            lines_out.append((txt, term))
        new_len[pi] = len(lines)
        # 원래 0x14 하나마다 새 조각들
        for i, c in enumerate(cs):
            ps = [p for p in pieces if p[0] == i]
            c.pieces = []
            for ci, a, b, wait, newscr, sl0, sl1 in ps:
                w = list(c.w); w[5], w[9], w[10] = sl0, sl1, wait
                c.pieces.append((w, newscr, ((b - a) * 18 - 1) * c.w[6] + 1))
            c.D = sum(d for _, _, d in c.pieces) + (len(c.pieces) - 1) * (c.w[6] + 2)
            if len(ps) > 1:
                stat['나눈 화면'] += sum(1 for p in ps if p[4])
    # 시각 맞춤
    Ps = sorted(P, key=lambda c: (c.t, c.key))

    def f(t):
        sh = 0
        for c in Ps:
            if t <= c.t:
                return t + sh
            if t < c.t + T(c):
                return c.t + sh + round((t - c.t) * c.D / T(c))
            sh += c.D - T(c)
        return t + sh
    out = []
    for c in C:
        if c.w[2] != 0x14:
            nc = Cmd(c.w, (f(c.t), c.key, 0)); nc.t = f(c.t); out.append(nc)
            continue
        t0 = f(c.t); acc = 0
        for j, (w, newscr, d) in enumerate(c.pieces):
            tt = t0 + acc
            if newscr:
                assert clear_t, (path, '지우기 명령 없음')
                cl = Cmd(clear_t.w, (tt, c.key, j * 2 - 1)); cl.t = tt; out.append(cl)
            nc = Cmd(w, (tt, c.key, j * 2)); nc.t = tt; out.append(nc)
            acc += d + c.w[6] + 2
    out.sort(key=lambda c: c.key)
    for a, b in zip(out, out[1:]):
        assert a.t <= b.t, (path, '시각 순서')
    new_ins = b''.join(c.pack() for c in out)
    # TEXT.DAT
    rec = []
    for txt, term in lines_out:
        body = [enc(ch) for ch in txt]
        assert len(body) <= 17, txt
        r = body + [term]; rec += r + [0] * (W - len(r))
    new_text = struct.pack('>%dH' % len(rec), *rec)
    # 소비 검산: 새 0x14 들의 줄 합 = 새 줄 수
    tot = sum(c.w[9] - c.w[5] for c in out if c.w[2] == 0x14) + sum(new_len[p] for p in evd_pages)
    assert tot == len(lines_out), (path, tot, len(lines_out))
    res = {}
    if st in D3:                         # EVD: 기록 시작 워드·0x14 끝 줄 고쳐 쓰기(크기 그대로)
        pol = {e['rec0']: i for i, e in enumerate(pages)}
        for ev in sorted(k for k in fs if k.startswith('/STORY%s/' % st) and k.endswith('.EVD')):
            d = disc.read(n, ev, fs)
            nd, k = evd.rewrite(d, NL * 18, pol, new_rec0, new_len)
            if nd != d:
                res[ev] = nd
            stat['EVD 명령'] += k
    if len(new_text) > TEXT_MAX:
        raise SystemExit('⛔ %s 대사 %d B > %d' % (path, len(new_text), TEXT_MAX))
    if len(new_ins) > INSTR_ORIG_MAX:
        stat['명령 원본 최대 넘음'] += 1; log('  · %s 명령 %d B (원본 최대 %d 넘음, 한도 %d 안)' % (ins_p, len(new_ins), INSTR_ORIG_MAX, INSTR_MAX))
    if len(new_ins) > INSTR_MAX:
        raise SystemExit('⛔ %s 명령 %d B > %d' % (ins_p, len(new_ins), INSTR_MAX))
    stat['밀린 프레임 최대'] = max(stat['밀린 프레임 최대'], f(1 << 30) - (1 << 30))
    res.update({path: new_text, ins_p: new_ins})
    return res


# ── 3 사당·제목·메뉴 ─────────────────────────────────────
def records(rows, enc, idx):
    out = {}
    hold = []
    for p in ('/HOKORA/OSAYO.DAT', '/OPENING/TXT_OPT.DAT'):
        b = disc.read(0, p); w = words(b)
        for e in [e for e in idx['rec'] if e['path'] == p]:
            ko = L.fullwidth(L.squeeze(rows[e['pos']][3]))
            lim = 17 if e['flag'] else 18
            k = e['rec']; old = w[k * W:(k + 1) * W]
            core = old[:17] if e['flag'] else old
            olen = max(i for i, v in enumerate(core) if v) + 1 - e['lead']
            if len(ko) > lim:
                hold.append((e['pos'], len(ko), lim, ko)); continue
            lead = min(max(0, (2 * e['lead'] + olen - len(ko)) // 2), lim - len(ko))
            new = [0] * lead + [enc(ch) for ch in ko]
            new += [0] * (lim - len(new))
            if e['flag']:
                new.append(old[17])
            w[k * W:(k + 1) * W] = new
        out[p] = struct.pack('>%dH' % len(w), *w) + b[len(w) * 2:]
    m = bytearray(disc.read(0, '/0.BIN'))
    for e in idx['menu']:
        ko = rows[e['pos']][3]
        if 'off' in e:
            assert len(ko) == 2, (e['pos'], ko)
            struct.pack_into('>2H', m, e['off'], *[enc(ch) for ch in ko])
        else:
            assert len(ko) == 1, (e['pos'], ko)
            for o in e['offs']:
                struct.pack_into('>H', m, o, enc(ko))
    # 이름 입력: 가나표 → 자모 판 · 훅 스텁(0x06015848)
    t0 = NH.TABLE - 0x06004000
    m[t0:t0 + 408] = namein_kr.table(bytes(m[t0:t0 + 408]), NAME_J0)
    ho = NH.patch_bin(m); st = NH.stub(NAME_INFO['entry']); m[ho:ho + len(st)] = st
    if VS_INFO.get('stories'):
        VS.patch_0bin(m, VS_INFO['entry'], VS_INFO['stories'])
    out['/0.BIN'] = bytes(m)
    for h in hold:
        log('  ⏸ 칸 넘침이라 원문 유지: %s %d자 > %d «%s»' % h)
    return out


# ── 4 그림·영상 ──────────────────────────────────────────
def media(n):
    out = {}; fs = disc.files(n)
    gd = os.path.join(ROOT, 'work', 'gfx_kr', 'out')
    for f in sorted(os.listdir(gd)):
        if f.startswith('STORY'):
            p = '/%s/%s' % (f[:8], f[9:])
        else:
            p = '/OPENING/' + f
        if p in fs:
            nb = open(os.path.join(gd, f), 'rb').read(); assert len(nb) == fs[p][1], p
            if f == 'NAME_G.DAT':
                nb = namein_kr.board(nb); assert len(nb) == fs[p][1]      # 이름 입력판 = 자모(두 쪽)
            out[p] = nb
    md = os.path.join(ROOT, 'work', 'movsub')
    for f in sorted(os.listdir(md)):
        if f.endswith('.AVI'):
            st, mv = f[:-4].split('_', 1)
            p = '/%s/%s.AVI' % (st, mv)
            if p in fs:
                out[p] = open(os.path.join(md, f), 'rb').read()
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rows = {r[1]: r for r in csv.reader(open(os.path.join(ROOT, 'work', 'tr', 'ko.tsv'), encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)}
    idx = json.load(open(os.path.join(ROOT, 'work', 'extract', 'index.json'), encoding='utf-8'))
    by = collections.defaultdict(list)
    for e in idx['text']:
        by[(e['disc'], e['path'])].append(e)
    use = list(by)
    hangul = set()
    for k in use:
        for e in by[k]:
            hangul |= {ch for ch in rows[e['pos']][3] if '가' <= ch <= '힣'}
    for e in idx['rec'] + idx['menu']:
        hangul |= {ch for ch in rows[e['pos']][3] if '가' <= ch <= '힣'}
    for r in VS.load_subs():
        hangul |= {ch for ch in r[4] if '가' <= ch <= '힣'}
    fon, cmap = make_font(hangul)
    enc = encoder(cmap)
    files = [{'/KANJI.FON': fon}, {'/KANJI.FON': fon}]
    stat = collections.Counter()
    for (n, p) in sorted(use):
        files[n].update(story(n, p, by[(n, p)], rows, enc, stat))
    log('이야기 %d편(3D %d편 포함, EVD 0x14 %d개) · 배치 %s · 나눈 화면 %d · 시계 최대 +%d프레임' % (
        len(use), len(D3), stat['EVD 명령'], {k[5:]: v for k, v in stat.items() if k.startswith('mode_')}, stat['나눈 화면'], stat['밀린 프레임 최대']))
    vsf, VS_INFO['stories'] = VS.build_files(enc, log=log)
    if VS_INFO['stories']:
        log('해설 자막 훅 %d B @ 글꼴 칸 %d(0x%08X) · 진입 0x%08X · 이야기 %s' % (
            VS_INFO['size'], VS_INFO['cell'], NH.FONT_BASE + VS_INFO['cell'] * 32, VS_INFO['entry'], VS_INFO['stories']))
    for n in (0, 1):
        files[n].update(vsf[n])
    if '--vs-preview' in sys.argv:
        pv = VS.preview(fon, {**vsf[0], **vsf[1]}, os.path.join(ROOT, 'work', 'voicesub', 'preview'),
                        bg=os.path.join(ROOT, 'work', 'mem', 'voicesub', 'nbg1.png'))
        log('해설 자막 미리보기 %d장 → work/voicesub/preview/' % len(pv))
    rec = records(rows, enc, idx)
    for n in (0, 1):
        files[n].update(rec); files[n].update(media(n))
    for n in (0, 1):
        tx = [len(v) for k, v in files[n].items() if k.endswith('TEXT.DAT')]
        ins = [len(v) for k, v in files[n].items() if k.endswith('INSTRUCT.DAT')]
        log('디스크 %d: 바뀐 파일 %d · TEXT 최대 %d B(한도 %d) · INSTRUCT 최대 %d B' % (n + 1, len(files[n]), max(tx), TEXT_MAX, max(ins)))
    if '--write' not in sys.argv:
        log('(검사만 — 파일 안 씀)'); return
    import isow
    os.makedirs(OUT, exist_ok=True)
    for n in (0, 1):
        dst = os.path.join(OUT, os.path.basename(disc.bin_path(n)))
        isow.patch(n, dst, files[n], log=log)
        h = hashlib.md5()
        with open(dst, 'rb') as f:
            for ch in iter(lambda: f.read(1 << 22), b''):
                h.update(ch)
        log('  → %s md5 %s' % (dst, h.hexdigest()))
    open(os.path.join(OUT, 'build.log'), 'w', encoding='utf-8').write('\n'.join(LOG) + '\n')


if __name__ == '__main__':
    main()
