# -*- coding: utf-8 -*-
r"""백물어 트랙 1 파일 바꿔 넣기 (2026-12-06, 파넬티아 tools/iso.py 옮김 — 같은 규칙)
  원본 배치(두 장 모두): 파일이 LBA 순으로 이어지고 마지막 진짜 파일 끝 = 파일 영역 끝, 뒤 150섹터 = 뒷간격(0), 그다음 트랙 2.
    디스크 1: 파일 영역 끝 213,065 · 트랙 1 = 213,215섹터 / 디스크 2: 214,986 · 215,136.
    ★/*.CDA 44개(DUMMY·Cnnnnnn) = 트랙 2 이후(오디오) 자리를 가리키는 기록 → 트랙 1 이 늘면 같은 만큼 옮긴다. PVD 볼륨 크기도.
  규칙: 새 파일이 원래 섹터 수 안이면 제자리(남는 곳 0), 넘치면 파일 영역 끝에 «경로 이름순»으로 차례로 붙이고 그 뒤 뒷간격 150섹터.
        디렉터리 기록 LBA·크기(양 엔디안), 쓴 섹터는 헤더·EDC/ECC 새로(유나 리믹스 iso.sector).
        트랙 2~ 는 cue 에서 따로 파일이라 트랙 1 이 늘어도 다른 트랙 파일은 그대로(cue 의 트랙 1 크기만 파일 크기로).
  from isow import patch; patch(n, dst, {'/STORY006/TEXT.DAT': bytes, ...})"""
import importlib.util, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import disc

_sp = importlib.util.spec_from_file_location('yuna_iso', r'C:\claude\project\yunaremix-kr-patch\tools\iso.py')
_y = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_y)
sector = _y.sector
GAP = 150


def records(f):
    """(경로, 디렉터리 섹터 LBA, 기록 자리, LBA, 크기)"""
    pvd = disc.rd(f, 16, 2048); out = []

    def walk(lba, size, pre):
        for k in range((size + 2047) // 2048):
            d = disc.rd(f, lba + k, 2048); i = 0
            while i < 2048 and d[i]:
                L = d[i]; nm = d[i + 33:i + 33 + d[i + 32]]
                if nm not in (b'\0', b'\1'):
                    n = nm.decode('latin1').split(';')[0]
                    el, sz, fl = struct.unpack_from('<I', d, i + 2)[0], struct.unpack_from('<I', d, i + 10)[0], d[i + 25]
                    if fl & 2:
                        walk(el, sz, pre + n + '/')
                    else:
                        out.append((pre + n, lba + k, i, el, sz))
                i += L
    walk(struct.unpack_from('<I', pvd, 156 + 2)[0], struct.unpack_from('<I', pvd, 156 + 10)[0], '/')
    return out


def patch(n, dst, files, log=print):
    src = disc.bin_path(n)
    f = open(src, 'rb'); recs = {r[0]: r for r in records(f)}
    TRACK = os.path.getsize(src) // 2352
    audio = [r for r in recs.values() if r[3] >= TRACK]
    assert all(r[0].endswith('.CDA') for r in audio), [r[0] for r in audio if not r[0].endswith('.CDA')]
    FILES_END = max(r[3] + (r[4] + 2047) // 2048 for r in recs.values() if r[3] < TRACK)
    assert FILES_END + GAP == TRACK, ('뒷간격이 150 이 아님', FILES_END, TRACK)
    # 새 파일(2026-12-06 해설 자막 TEXT.DAT): 부모 디렉터리 마지막 기록 뒤에 기록 하나 추가(이름순 맨 끝일 때만, 섹터 안 자리)
    newrec = {}
    for name in sorted(k for k in files if k not in recs):
        par, nm = name.rsplit('/', 1)
        sib = [r for r in recs.values() if r[0].rsplit('/', 1)[0] == par]
        assert sib and all(r[0].rsplit('/', 1)[1] < nm for r in sib), ('새 파일은 이름순 맨 끝만', name)
        last = max(sib, key=lambda r: (r[1], r[2]))
        d = disc.rd(f, last[1], 2048); pos = last[2] + d[last[2]]
        nb = (nm + ';1').encode('ascii'); L = 33 + len(nb) + (1 - len(nb) % 2)
        assert pos + L <= 2048 and not any(d[pos:pos + L]), ('디렉터리 섹터 자리 없음', name)
        r = bytearray(d[last[2]:last[2] + 33]); r[0] = L; r[32] = len(nb); r += nb + bytes(L - 33 - len(nb))
        newrec[name] = (last[1], pos, bytes(r))
        recs[name] = (name, last[1], pos, 0, 0)
    plan = {}; cur = FILES_END
    for name, data in sorted(files.items(), key=lambda kv: (kv[0] in newrec, kv[0])):
        _, dl, di, lba, size = recs[name]
        if name not in newrec and (len(data) + 2047) // 2048 <= (size + 2047) // 2048:
            plan[name] = lba
        else:
            plan[name] = cur; cur += (len(data) + 2047) // 2048
    grow = cur - FILES_END; newsec = TRACK + grow
    with open(dst, 'wb') as o:
        f.seek(0); left = FILES_END * 2352
        while left:
            b = f.read(min(left, 1 << 24)); o.write(b); left -= len(b)
        for lba in range(FILES_END, newsec):
            o.write(sector(lba, bytes(2048)))                       # 새 자리 + 뒷간격(0, 헤더 새로)
    with open(dst, 'r+b') as o:
        for name, data in files.items():
            lba = plan[name]; _, dl, di, olba, osize = recs[name]
            k_n = max((len(data) + 2047) // 2048, (osize + 2047) // 2048 if lba == olba else 0)
            for k in range(k_n):
                o.seek((lba + k) * 2352); o.write(sector(lba + k, data[k * 2048:(k + 1) * 2048].ljust(2048, b'\0')))
        dirs = {}
        for name, (dl, pos, r) in newrec.items():
            if dl not in dirs:
                o.seek(dl * 2352 + 16); dirs[dl] = bytearray(o.read(2048))
            dirs[dl][pos:pos + len(r)] = r

        def setrec(name, lba, size):
            _, dl, di, _, _ = recs[name]
            if dl not in dirs:
                o.seek(dl * 2352 + 16); dirs[dl] = bytearray(o.read(2048))
            d = dirs[dl]
            struct.pack_into('<I', d, di + 2, lba); struct.pack_into('>I', d, di + 6, lba)
            struct.pack_into('<I', d, di + 10, size); struct.pack_into('>I', d, di + 14, size)
        for name, data in files.items():
            setrec(name, plan[name], len(data))
        if grow:
            for r in audio:
                setrec(r[0], r[3] + grow, r[4])
        for dl, d in dirs.items():
            o.seek(dl * 2352); o.write(sector(dl, bytes(d)))
        if grow:
            o.seek(16 * 2352 + 16); p = bytearray(o.read(2048))
            v = struct.unpack_from('<I', p, 80)[0] + grow
            struct.pack_into('<I', p, 80, v); struct.pack_into('>I', p, 84, v)
            o.seek(16 * 2352); o.write(sector(16, bytes(p)))
    # 되읽어 검산
    with open(dst, 'rb') as o:
        nrec = {r[0]: r for r in records(o)}
        for name, data in files.items():
            r = nrec[name]; assert (r[3], r[4]) == (plan[name], len(data)), name
            assert disc.rd(o, r[3], r[4]) == data, name
        for r in audio:
            assert nrec[r[0]][3] == r[3] + grow
        assert os.path.getsize(dst) == newsec * 2352
    moved = sorted(k for k in files if plan[k] != recs[k][3] and k not in newrec)
    if newrec:
        log('  새 파일 %d: %s' % (len(newrec), ' '.join(sorted(newrec))))
    log('트랙 1: %d → %d섹터(+%d) · 바뀐 파일 %d(제자리 %d · 끝으로 옮김 %d)' % (TRACK, newsec, grow, len(files), len(files) - len(moved), len(moved)))
    return grow, plan
