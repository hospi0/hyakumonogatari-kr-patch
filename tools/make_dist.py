# -*- coding: utf-8 -*-
r"""배포 묶음 — dist/<NAME>/ : 디스크별 트랙 1 xdelta 2개 + xdelta.exe + readme.txt(CP949) + 한글패치_적용.bat(CP949)
  (천외마경4 tools/make_dist.py 를 옮김, 2026-12-06)
  바뀌는 트랙: 디스크마다 트랙 1 만(트랙 2·cue 는 원본 그대로).
  검증: 원본 트랙 1 → xdelta 적용 → md5 = 빌드(dist/build) 트랙 1 md5.  readme «패치md5» = 결과 트랙 1 md5.
  python tools/make_dist.py   (먼저 python tools/build.py --write)
  readme 본문 = tools/dist_readme.txt
"""
import hashlib, os, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import disc

VER = 'v0.9'
XDELTA = r'C:\claude\utils\xdelta.exe'
OUT = os.path.join(ROOT, 'work', 'build')
NAME = 'Hyakumonogatari_KR_' + VER
TITLE = '고전 강령술 백물어 (세가 새턴 일본판 2장) 한글 패치 ' + VER


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest().upper()


README = open(os.path.join(HERE, 'dist_readme.txt'), encoding='utf-8').read()
BAT_HEAD = '@echo off\nchcp 949 >nul\nset "XD=%~dp0xdelta.exe"\nset OK=0\n'
BAT_ONE = r"""if exist "%~dp0{bin}" (
  "%XD%" -d -f -s "%~dp0{bin}" "%~dp0{patch}" "%~dp0{kbin}"
  if errorlevel 1 (
    echo   [오류] 디스크 {n} 패치 실패 - 원본이 다를 수 있습니다 - readme 의 원본md5 확인.
  ) else (
    echo   완료: "{kbin}"
    set OK=1
  )
)
"""
BAT_TAIL = r"""if "%OK%"=="0" echo   [오류] 원본 트랙 01 파일을 이 폴더에 넣어 주세요 - readme 참고.
pause
"""


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    d = os.path.join(ROOT, 'dist', NAME)
    if os.path.isdir(d):
        shutil.rmtree(d)
    os.makedirs(d)
    bat = BAT_HEAD; md = {}
    for n in (1, 2):
        src = disc.bin_path(n - 1); b = os.path.basename(src); rom = disc.NAMES[n - 1]
        out = os.path.join(OUT, b)
        patch = '%s_Disc%d_Track01.xdelta' % (NAME, n); pp = os.path.join(d, patch)
        subprocess.run([XDELTA, '-e', '-9', '-B', '1073741824', '-f', '-s', src, out, pp], check=True)
        chk = os.path.join(d, '_check.bin')
        subprocess.run([XDELTA, '-d', '-f', '-s', src, pp, chk], check=True)
        o, want, got = md5(src), md5(out), md5(chk)
        os.remove(chk)
        assert got == want, ('패치 적용 결과가 빌드와 다름', n, got, want)
        md['o%d' % n], md['d%d' % n] = o, want
        print('디스크 %d 트랙 1 원본md5 %s → 패치md5 %s · %s %d B' % (n, o, want, patch, os.path.getsize(pp)), flush=True)
        bat += BAT_ONE.format(n=n, bin=b, patch=patch, kbin='%s (Track 01) [KR].bin' % rom)
    bat += BAT_TAIL
    shutil.copy2(XDELTA, os.path.join(d, 'xdelta.exe'))
    readme = README.format(title=TITLE, line='=' * 60, name=NAME, **md)
    open(os.path.join(d, 'readme.txt'), 'wb').write(readme.replace('\n', '\r\n').encode('cp949'))
    open(os.path.join(d, '한글패치_적용.bat'), 'wb').write(bat.replace('\n', '\r\n').encode('cp949'))
    z = os.path.join(ROOT, 'dist', NAME + '.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(os.listdir(d)):
            zf.write(os.path.join(d, f), NAME + '/' + f)
    print('✅', d)
    for f in sorted(os.listdir(d)):
        print('  %-56s %12d' % (f, os.path.getsize(os.path.join(d, f))))
    print('  zip %s %d B · md5 %s' % (os.path.basename(z), os.path.getsize(z), md5(z)))


if __name__ == '__main__':
    main()
