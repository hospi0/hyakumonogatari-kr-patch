# 고전 강령술 백물어 (세가 새턴 일본판 2장) 한글 패치

古伝降霊術 百物語 ～ほんとにあった怖い話～ 의 시험 단계(v0.9) 한글 패치입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

- 적용 대상: Koden Koureijutsu - Hyaku Monogatari - Honto ni Atta Kowai Hanashi (Japan) Disc 1 (Joukan)·Disc 2 (Gekan) 의 트랙 01
- 원본 md5: 디스크 1 `35714A5549E4439A727B7FA7A9F56DED` · 디스크 2 `197D5AB47021AD7A401B6A5BEBAB199A`

## 폴더

- `tools/` — 추출·빌드·그림 글자·동영상 자막·이름 입력 훅·배포 스크립트 (`build.py` 빌더, `gfx_kr.py` 그림 글자, `movsub.py` 동영상 자막, `name_hook.py` 이름 입력 자모 조합, `vs_hook.py` 해설 음성 자막 훅, `make_dist.py` 배포 묶음)
- `work/tr/` — 번역(ko.tsv)·손 수정(manual.tsv)·이름(names.tsv)
- `work/gfx_kr/*.tsv` — 그림 글자 번역, `work/movies/sub*.tsv` — 동영상 자막, `work/voicesub/sub*.tsv` — 해설 음성 자막(15편)
- `docs/` — 조사·작업 기록

원본 게임 데이터(ROM·그림·음성·영상)는 들어 있지 않습니다.
