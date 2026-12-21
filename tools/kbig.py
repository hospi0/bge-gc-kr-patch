# -*- coding: utf-8 -*-
r"""큰 글꼴(8f00659e) 한글 — GC 정적 방식(12-21)
  로딩 지역명·메뉴 제목은 «0번 글꼴이 큰 글꼴인 글 객체»라 한글 칸 UV 가 큰 글꼴 장을 읽음(PS2 c5·c7 와 같은 원인)
  → 큰 글꼴 장을 512×512 로 키우고(원래 글자 왼쪽 위·UV 비율) 빈 자리(오른쪽 256×512 + 아래 왼쪽 256×256)에 32×32 큰 한글 191자 + 빈 칸 1
  → 훅 ② 스텁이 글꼴 구조체 +0 키 = 0x8F00659C 이면 KT_BIG(이 장 좌표) 사용 · 장에 없는 글자는 빈 칸
  글자 = PS2 kcache.big_glyph(굵기 700·잉크 26·바탕 14, 4단계 BQ) 그대로 · 고르는 순서 = 지역명(T2600063E) → 짧은 메뉴 문장 자주 쓰는 글자
  python tools/kbig.py preview → work/font/big_page_x2.png"""
import os, sys, csv, re, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fontpack, kfont

BKEY, BKEY_RAM = 0x8f00659e, 0x8F00659C
BBG, BC, PW = 14, 32, 512
BQ = [0, 5, 9, 14]


def slots():
    out = [(x, y) for y in range(0, 512, BC) for x in range(256, 512, BC)] + [(x, y) for y in range(256, 512, BC) for x in range(0, 256, BC)]
    return out[:-1], out[-1]                       # 마지막 칸 = 빈 칸(바탕만)


def chars():
    rows = list(csv.reader(open(os.path.join(ROOT, 'data', 'ko.tsv'), encoding='utf-8'), delimiter='\t'))[1:]
    H = lambda s: [c for c in s if 0xAC00 <= ord(c) <= 0xD7A3]
    out = []
    for r in rows:
        if r[0].startswith('T2600063E'):
            for c in H(r[2]):
                if c not in out: out.append(c)
    cnt = collections.Counter()
    for r in rows:
        if r[0].startswith('T4900FDC5') and len(re.sub(r'\\[^\\]*\\', '', r[2])) <= 14: cnt.update(H(r[2]))
    for c, _ in sorted(cnt.items(), key=lambda x: (-x[1], x[0])):
        if c not in out: out.append(c)
    return out


def layout():
    sl, blank = slots(); cs = chars()[:len(sl)]
    return [(c, x, y) for c, (x, y) in zip(cs, sl)], blank


_BF = {}


def _bfont(size):
    from PIL import ImageFont
    if size not in _BF:
        f = ImageFont.truetype(kfont.TTF, size)
        try: f.set_variation_by_axes([700])
        except Exception: pass
        _BF[size] = f
    return _BF[size]


def big_glyph(ch, ss=4):
    """32×32 저장 방향 값(PS2 kcache.big_glyph 와 같음 + 4단계)"""
    from PIL import Image, ImageDraw
    BINK = 26
    f = _bfont(64 * ss); y0, y1 = f.getbbox('한')[1], f.getbbox('한')[3]
    f = _bfont(max(1, round(64 * ss * BINK * ss / (y1 - y0))))
    by0 = f.getbbox('한')[1]; cx0, _, cx1, _ = f.getbbox(ch)
    im = Image.new('L', (BC * ss, BC * ss), 0)
    ImageDraw.Draw(im).text(((BC * ss - (cx1 - cx0)) // 2 - cx0, 3 * ss - by0), ch, font=f, fill=255)
    a = np.asarray(im.resize((BC, BC), Image.LANCZOS)).astype(float) / 255
    a = np.clip(a * 1.15, 0, 1); a[:1] = 0; a[-1:] = 0; a[:, :1] = 0; a[:, -1:] = 0
    g = (BBG - np.round(a * BBG)).astype(int)
    T = np.array(BQ); g = T[np.abs(g[..., None] - T).argmin(-1)]
    return g.astype(np.uint8)[::-1]


def uv_table():
    """{한글: (u0,u1,v0,v1)} + 빈 칸 UV"""
    lay, (bx, by) = layout()
    t = {c: (x / PW, (x + BC) / PW, y / PW, (y + BC) / PW) for c, x, y in lay}
    return t, (bx / PW, (bx + 2) / PW, by / PW, (by + 2) / PW)


def punct_uv():
    """한글 부호 12자(kfont.KPUNCT 순서) → 큰 글꼴 자기 부호 칸 UV(512 장 기준, ×0.5) · 없으면 빈 칸"""
    import bigfile, txpack
    B = bigfile.Big(); i = [k for k in range(B.nfiles) if B.path(k).endswith('ff807685.bin')][0]
    u, _, _ = txpack.unlzo(B.read(i)); f = [f for f in fontpack.find_fonts(u) if f['key'] == BKEY][0]
    E = {c: (u0 * 0.5, u1 * 0.5, v0 * 0.5, v1 * 0.5) for c, u0, v0, u1, v1 in f['ents']}
    _, blank = uv_table(); out = []
    for ch, code, wide in kfont.KPUNCT:
        b = {'…': 0x85}.get(ch, ord(ch))
        out.append(E.get(b, blank))
    return out


def apply(u):
    lay, _ = layout()
    for f in sorted(fontpack.find_fonts(u), key=lambda x: -x['tex']):
        if f['key'] != BKEY or f['fmt'] != 0x50: continue
        assert (f['w'], f['h']) == (256, 256)
        pix = fontpack.pixels(u, f)
        new = np.full((PW, PW), BBG, np.uint8); new[:256, :256] = pix
        for c, x, y in lay: new[y:y + BC, x:x + BC] = big_glyph(c)
        ents = [(c, u0 * 0.5, v0 * 0.5, u1 * 0.5, v1 * 0.5) for c, u0, v0, u1, v1 in f['ents']]
        u = fontpack.rebuild(u, f, new, ents)
    return u


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    lay, blank = layout(); cs = chars()
    print('큰 한글 후보', len(cs), '· 넣은 것', len(lay), '· 지역명 다 들어감', all(c in [x for x, *_ in lay] for c in cs[:131]))
    if sys.argv[1:] == ['preview']:
        from PIL import Image
        img = np.full((PW, PW), BBG, np.uint8)
        for c, x, y in lay: img[y:y + BC, x:x + BC] = big_glyph(c)
        img = ((BBG - img[::-1]) * 255 // BBG).astype(np.uint8)
        os.makedirs(os.path.join(ROOT, 'work', 'font'), exist_ok=True)
        out = os.path.join(ROOT, 'work', 'font', 'big_page_x2.png'); Image.fromarray(img).resize((1024, 1024), Image.NEAREST).save(out); print(out)
