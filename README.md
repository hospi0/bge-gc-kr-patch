# 비욘드 굿 앤 이블 (게임큐브 북미판) 한글 패치

Beyond Good & Evil (USA) (En,Es) 게임큐브판(GGEE41)의 한글 패치(v0.9)입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.
PS2판([bge-kr-patch](https://github.com/hospi0/bge-kr-patch))의 번역·글꼴을 옮기고, 한글 훅을 PowerPC 로 새로 짰습니다.

## 바뀌는 것

- 대사·자막·메뉴·옵션·인벤토리·조작 안내·지도·장소 이름·로딩 화면 등 게임 안 글 전체(Jade BIG `sally.bf` 안 fd2 글 묶음)
- 게임큐브 전용 문구(메모리 카드 안내·진동 등) 52칸은 새로 번역
- 한글 글자: `main.dol` 훅 — 2바이트 한글 → 글자 기록 번호, 글자 UV 6곳, 글꼴 덮어쓰기 예외, 글자 수 세기, 제목 대문자 바꾸기 예외
- 본문 글꼴 장 512×512 한 장에 한글 937자, 큰 글꼴 장 512×512 에 로딩·지역 제목용 큰 한글 191자

## 폴더

- `tools/` — BIG 파일(`bigfile.py`)·GC ISO(`gcfst.py`)·스테이트(`dolstate.py`)·글 묶음(`txpack.py`·`extract.py`)·글꼴(`fontpack.py`·`kfont.py`·`kbig.py`)·훅(`hook.py`·`ppcasm.py`)·흉내 검산(`hooksim.py`)·빌드(`build.py`)·배포(`make_dist.py`)
- `docs/` — 조사·작업 기록

원본 게임 데이터(ISO·그림·음성·대사 원문)는 들어 있지 않습니다.
