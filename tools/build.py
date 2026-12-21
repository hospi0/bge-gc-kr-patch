# -*- coding: utf-8 -*-
r"""GC 빌드(12-21, PS2 tools/build.py 를 옮김) — 원본 ISO 사본(work/build/BGE_GC_KR.iso)에 바뀐 BF 파일을 써 넣음
  · 바뀐 파일: 새 크기 ≤ 원래 자리(다음 파일 시작까지)면 제자리, 아니면 BF 끝에 덧붙임(32 정렬)
  · BF 뒤 /save.bnr(6,496 B)는 새 BF 끝 뒤로 옮김 · FST 의 sally.bf 크기·save.bnr 자리 고침 · 디스크 한도 1,459,978,240 B
  · BF 위치표(0x44 + 8i) · 이름표 크기 칸(B.names + 84i) 고침
  python tools/build.py fonttest [W H]   → 시험: 본문 글꼴 텍스처만 W×H 로 키움(영어 그대로 나오는지)"""
import os, shutil, struct, sys, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bigfile, txpack, fontpack, gcfst
ISO = r'D:\hospi\My Documents\한글패치\GC\gc\Beyond Good & Evil (USA) (En,Es).iso'
OUT = os.path.join(ROOT, 'work', 'build', 'BGE_GC_KR.iso')
DISC_MAX = 1459978240


def fst_entries(f):
    """[(항목 번호, 경로, FST 안 위치)] — 파일만"""
    h = gcfst.header(f); f.seek(h['fst']); fst = f.read(h['fstsize'])
    n = struct.unpack_from('>I', fst, 8)[0]; out = {}
    _, ents = gcfst.read_fst(f)
    files = [e for e in ents if not e[3]]
    k = 0
    for i in range(1, n):
        if fst[i * 12] == 0:
            out[files[k][0].lower()] = h['fst'] + i * 12; k += 1
    return out


def build(changes, dol=None):
    """changes = {BF 파일 번호: 새 바이트(크기 머리 뺀 자료)}"""
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    print('원본 ISO 복사…', flush=True); shutil.copyfile(ISO, OUT)
    f = open(OUT, 'r+b')
    fe = fst_entries(f)
    def ent(p): f.seek(fe[p] + 4); return struct.unpack('>II', f.read(8))
    base, bf_size = ent('/sally.bf'); sb_off, sb_size = ent('/save.bnr')
    assert sb_off >= base + bf_size
    B = bigfile.Big(bigfile.Src(OUT, [(base, bf_size)]))
    starts = sorted(set(o for o, k in B.fat)) + [bf_size]
    nxt = {o: starts[starts.index(o) + 1] for o in starts[:-1]}
    f.seek(sb_off); save_bnr = f.read(sb_size)
    end = bf_size; inplace = appended = 0
    for i, data in sorted(changes.items()):
        off, key = B.fat[i]; room = nxt[off] - off
        blob = struct.pack('<I', len(data)) + data
        if len(blob) <= room:
            f.seek(base + off); f.write(blob); inplace += 1
        else:
            end = (end + 31) & ~31
            f.seek(base + end); f.write(blob); off = end; end += len(blob); appended += 1
            f.seek(base + 0x44 + 8 * i); f.write(struct.pack('<I', off))
        f.seek(base + B.names + 84 * i); f.write(struct.pack('<I', len(data)))
    if end > bf_size:
        nsb = (base + end + 0x7FFF) & ~0x7FFF
        assert nsb + sb_size <= DISC_MAX, '디스크 한도 넘침'
        f.seek(nsb); f.write(save_bnr)
        f.seek(fe['/sally.bf'] + 8); f.write(struct.pack('>I', end))
        f.seek(fe['/save.bnr'] + 4); f.write(struct.pack('>I', nsb))
        f.truncate(max(nsb + sb_size, os.path.getsize(ISO)))
    if dol is not None:
        # 훅 단 main.dol 은 원래 자리(뒤에 FST 가 붙어 32 B 여유)에 안 들어감 → 디스크 끝(32 KB 정렬)으로 옮기고 머리 0x420 고침
        # ISO 는 디스크 최대 크기까지 0 으로 채워져 있음 → «마지막 파일 끝» 뒤 빈 영역에(파일 끝 기준이면 한도 넘침, 12-21)
        h = gcfst.header(f); _, ents = gcfst.read_fst(f)
        last = max(a + b for p_, a, b, d in ents if not d)
        f.seek(fe['/save.bnr'] + 4); sbo, sbs = struct.unpack('>II', f.read(8)); last = max(last, sbo + sbs)
        dend = (last + 0x7FFF) & ~0x7FFF
        assert dend >= last   # 뒤는 닌텐도 무작위 채움(파일 표가 안 가리킴, 12-21 확인)
        assert dend + len(dol) <= DISC_MAX, '디스크 한도 넘침(main.dol)'
        f.seek(dend); f.write(dol); f.seek(0x420); f.write(struct.pack('>I', dend))
        print('main.dol → 0x%X · %d B' % (dend, len(dol)))
    f.close()
    print('제자리 %d · 덧붙임 %d · BF %#x → %#x' % (inplace, appended, bf_size, end))
    return OUT


def ff8_files(B):
    return [(i, B.path(i).split('/')[-1]) for i in range(B.nfiles) if re.fullmatch(r'ff8[0-9a-f]{5}\.bin', B.path(i).split('/')[-1])]


def fonttest(W, H):
    B = bigfile.Big(); ch = {}
    for i, nm in ff8_files(B):
        u, _, _ = txpack.unlzo(B.read(i))
        if not any(f['key'] == 0xd9009ca9 for f in fontpack.find_fonts(u)): continue
        nu = fontpack.enlarge(u, 0xd9009ca9, W, H)
        ch[i] = fontpack.lzo_pack(nu)
        assert txpack.unlzo(ch[i])[0] == nu
    print('바꾼 묶음', len(ch))
    return build(ch)


def ko_bytes(ids=None):
    """data/ko.tsv → {id: 게임 바이트} (PS2 build.ko_bytes 와 같음 — 지역명 0x90~ 갈래만 뺌: GC 는 큰 글꼴 캐시 없음)"""
    import hook, wrap, tsvesc, kfont
    lay = kfont.layout(); kmap = {c: hook.enc(j) for j, (c, *_) in enumerate(lay)}
    kmap_rg = {c: hook.enc(j, True) for j, (c, *_) in enumerate(lay)}      # 12-21 지역명(T2600063E) 앞바이트 0x90~
    en = wrap.load('en_strings.tsv'); g = wrap.limits(en); out = {}; bad = []; nw = 0
    tr = wrap.load('ko.tsv')
    for k, s in tr.items():
        if not s or k.startswith('T3D0051F4') or (ids is not None and k not in ids): continue
        s = wrap.squeeze(s)
        if max(wrap.line_widths(s)) > g[k[:9]]: s = wrap.wrap(s, g[k[:9]]); nw += 1
        b = bytearray(); toks = tsvesc.tokens(s); ic = tsvesc.icon_chars(toks) | tsvesc.mark_chars(toks)
        for ti, (kind, t) in enumerate(toks):
            if ti in ic: b += t.encode('latin-1'); continue
            if kind == 'ch' and t in kmap: b += (kmap_rg if k.startswith('T2600063E') else kmap)[t]
            elif kind == 'ch' and t in kfont.KPMAP: b.append(kfont.KPMAP[t])
            else:
                try: b += t.encode('latin-1')
                except UnicodeEncodeError: bad.append((k, t))
        out[k] = bytes(b)
    assert not bad, ('인코딩 안 되는 글자', bad[:20])
    print('번역 칸', len(out), '· 줄 나눔', nw)
    return out, lay


def text_changes(B, ko, ch):
    want = {}
    for t in ko:
        k, j = t[1:].split('_'); want[(int(k, 16), int(j))] = ko[t]
    hit = 0
    for i, nm in txpack.files('fd2'):
        u, _, _ = txpack.unlzo(B.read(i)); gs = txpack.parse(u); mod = False
        for keys, tg, prs in gs:
            for t, pr in zip(tg, prs):
                if t is None: continue
                ss = txpack.strings(*pr); new = list(ss)
                for (k, j), b in want.items():
                    if t[0] == k and j < len(new): new[j] = b; hit += 1
                if new != ss:
                    mod = True; pool = bytearray(); offs = []
                    for x in new: offs.append(len(pool)); pool += x + b'\0'
                    pr[0][:] = offs; pr[1] = bytes(pool)
        if mod: assert i not in ch; ch[i] = fontpack.lzo_pack(txpack.build(gs))
    print('글 칸', hit)
    # 언어 선택 화면(언어 고르기 전 다른 언어 묶음에서 읽음 — PS2 와 같다고 가정)
    LN = {j: ko['T4902763C_%03d' % j] for j in range(10) if 'T4902763C_%03d' % j in ko}; hit2 = 0
    if LN:
        for lang in ('fd1', 'fd3', 'fd4', 'fd5', 'fd6'):
            for i, nm in txpack.files(lang):
                u, _, _ = txpack.unlzo(B.read(i)); gs = txpack.parse(u); mod = False
                for keys, tg, prs in gs:
                    for t, pr in zip(tg, prs):
                        if t is None or t[0] != 0x4902763C: continue
                        new = txpack.strings(*pr); mod = True; hit2 += 1
                        for j, b in LN.items():
                            if j < len(new): new[j] = b
                        pool = bytearray(); offs = []
                        for x in new: offs.append(len(pool)); pool += x + b'\0'
                        pr[0][:] = offs; pr[1] = bytes(pool)
                if mod: assert i not in ch; ch[i] = fontpack.lzo_pack(txpack.build(gs))
        print('언어 선택 줄(다른 언어 묶음)', hit2)


def hooktest(ids, write=True):
    """한글 본문 장(kfont B안) + 훅 main.dol + 지정 id(None = 전부) 번역"""
    import kfont, hook, kbig
    ko, lay = ko_bytes(ids)
    B = bigfile.Big(); ch = {}
    layers = kfont.page_layers(lay)
    for i, nm in ff8_files(B):
        u, _, _ = txpack.unlzo(B.read(i))
        nu = kbig.apply(kfont.apply(u, layers))                        # 12-21 큰 글꼴 장 512² + 큰 한글 191자
        if nu != u: ch[i] = fontpack.lzo_pack(nu); assert txpack.unlzo(ch[i])[0] == nu
    print('글꼴 묶음', len(ch))
    text_changes(B, ko, ch)
    D, stubs, ne = hook.patch(lay, open(os.path.join(ROOT, 'work', 'main.dol'), 'rb').read())
    print('훅 자리', len(stubs), '· 힙 시작', hex(ne))
    if not write: return ch, D
    return build(ch, D)


OPT_IDS = ['T4900FDC5_%03d' % n for n in (61, 62, 69, 70, 110, 113, 117, 118, 119, 133, 346)]   # GC 옵션 화면(하스피 스샷 12-21)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1] == 'fonttest':
        W, H = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (512, 512)
        fonttest(W, H)
    elif sys.argv[1] in ('hooktest', 'full', 'dry', 'dryfull'):
        r = hooktest(None if sys.argv[1] in ('full', 'dryfull') else OPT_IDS, write=not sys.argv[1].startswith('dry'))
