# -*- coding: utf-8 -*-
r"""GC main.dol 한글 훅(12-21, PS2 tools/hook.py B안을 PowerPC 로) — 덩어리 = 새 DOL 텍스트 구역(T3) @BASE, 힙 시작을 그 뒤로
  글 인코딩: 한글 j번째(kfont.layout 순서) → 바이트 (0x80 + j//96, 0xA0 + j%96) · 한글 부호 0xB1~0xBC
  글자 기록 번호(12비트): c(j) = ((j//192)+1)<<8 | (0x40 + j%192) · 부호 = 0x680 + k · 글꼴 비트(12~17) 0 = 본문 장
  ① 변환 0x801E4208(lbz r0,0(r28) … stw r0,0(r27)): 한글이면 r0 = TAB[j] | r18, r28 +1 · 부호면 0x680+k · 아니면 원래 표 0x80381620
  ①' 글꼴 OR 0x801E425C `or r3,r4,r3`: 기록 비트 8~11 ≠0(한글·부호)이면 글꼴 안 붙임
  ② 칸 6곳: 마지막 `add rY, 글꼴, 오프셋` 자리 → 기록 c ≥ 0x100 이면 rY = KT + (c−0x100)×16 (KT 칸 = u0 u1 v0 v1, 원래 글꼴 표 +0xC 와 같은 배치)
  ⑤ 글꼴 덮어쓰기 고리 A 0x801E4F88(통째 바꿈)·B 0x801E50CC(마스크를 비트 8~17 로)·C 0x801E5124(한글 건너뜀)
  ⑥ 글자 수 세기 0x801E3F40: 한글 2바이트는 한 글자 · ⑨ 대문자 바꾸기 0x801E5934 clrlwi 0x18 → 20(12비트)
  덩어리 자리 BASE = 원래 힙 시작 0x8042E4A0 · 힙 시작(0x801FB610 lis/addi) = BASE + 크기
  python tools/hook.py → work/build/main.dol + 디스어셈 확인"""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import kfont, ppcasm

BASE = 0x8042E4A0
O_TAB, O_KT, O_KTB, SIZE = 0x1000, 0x4000, 0xA000, 0x10000      # KTB = 큰 글꼴 장 좌표(kbig, 12-21 로딩 지역명)
NTAB = 32 * 96
PCODE = 0x680
KT_N = 0x600
TAB0 = 0x80381620


def code(j): return (((j // 192) + 1) << 8) | (0x40 + j % 192)


def enc(j, region=False): return bytes([(0x90 if region else 0x80) + j // 96, 0xA0 + j % 96])   # 지역명은 0x90~(변환 때 현재 글꼴을 붙임)


def ha(v): return ((v + 0x8000) >> 16) & 0xFFFF


def lo(v):
    l = v & 0xFFFF
    return l - 0x10000 if l >= 0x8000 else l


SITES6 = [  # (자리, rY, 글꼴, 오프셋, 기록 기준 레지스터, 기록 오프셋)
    (0x801C5D88, 'r4', 'r5', 'r4', 'r29', -0x10),
    (0x801DFC00, 'r0', 'r0', 'r4', 'r25', 0x18),
    (0x801DFD08, 'r15', 'r8', 'r15', 'r22', 0),
    (0x801E544C, 'r4', 'r7', 'r4', 'r31', 0),
    (0x801E5538, 'r3', 'r7', 'r3', 'r31', 0),
    (0x801ED2C0, 'r4', 'r5', 'r4', 'r28', -0x10),
]
ORIG = {0x801C5D88: 0x7C852214, 0x801DFC00: 0x7C002214, 0x801DFD08: 0x7DE87A14, 0x801E544C: 0x7C872214, 0x801E5538: 0x7C671A14, 0x801ED2C0: 0x7C852214,
        0x801E4208: 0x881C0000, 0x801E425C: 0x7C831B78, 0x801E4F88: 0x38660000 + 0xF, 0x801E5124: 0x5460039E + 0, 0x801E3F40: 0x3BBD0001}


def source():
    KT = BASE + O_KT; KTB = BASE + O_KTB; TAB = BASE + O_TAB; L = []; sites = []
    def site(a): sites.append((a, len(L))); L.append('s_%X:' % a)
    # ① 변환
    site(0x801E4208)
    # ⚠ PPC: addi rD, r0, 값 은 r0 를 0 으로 읽음 → r0 를 addi 원본으로 쓰지 않음
    L += ['lbz r3, 0(r28)', 'addi r0, r3, -0x80', 'cmplwi r0, 0x20', 'bge c_np',
          'lbz r3, 1(r28)', 'addi r3, r3, -0xA0', 'cmplwi r3, 0x60', 'bge c_np',
          'cmplwi r0, 0x10',                                   # cr0: lt = 보통 한글, 아니면 지역명(0x90~) — 아래 명령들은 cr0 안 건드림
          'clrlwi r0, r0, 28', 'mulli r0, r0, 96', 'add r0, r0, r3', 'slwi r0, r0, 2',
          'lis r3, %d' % ha(TAB), 'addi r3, r3, %d' % lo(TAB), 'lwzx r0, r3, r0', 'addi r28, r28, 1', 'blt c_k',
          'slwi r3, r19, 12', 'or r0, r0, r3',                 # 지역명: 현재 글꼴(r19)을 붙임
          'c_k:', 'b 0x801E421C',
          'c_np:', 'lbz r3, 0(r28)', 'addi r3, r3, -0xB1', 'cmplwi r3, 0xC', 'bge c_no', 'addi r0, r3, %d' % PCODE, 'b 0x801E421C',
          'c_no:', 'lbz r0, 0(r28)', 'lis r3, %d' % ha(TAB0), 'addi r3, r3, %d' % lo(TAB0), 'slwi r0, r0, 2', 'lwzx r0, r3, r0', 'b 0x801E421C']
    # ①' 글꼴 OR
    site(0x801E425C)
    L += ['stwu r1, -16(r1)', 'stw r5, 8(r1)', 'andi. r5, r4, 0xF00', 'bne o_k', 'or r3, r4, r3', 'b o_x', 'o_k:', 'or r3, r4, r4' if False else 'add r3, r4, r5',
          'o_x:', 'lwz r5, 8(r1)', 'addi r1, r1, 16', 'b 0x801E4260']
    # ↑ o_k: r5 = r4&0xF00 은 이미 r4 안 비트라 r3 = r4 가 맞음 → 아래에서 바로잡음
    L[L.index('add r3, r4, r5')] = 'or r3, r4, r4'
    # ② 칸 6곳
    for a, rY, rF, rO, rB, ro in SITES6:
        used = {rY, rF, rO, rB}; s1, s2 = [r for r in ('r11', 'r12', 'r10', 'r9') if r not in used][:2]
        off = ro + 32 if rB == 'r1' else ro
        site(a); n = '%X' % a
        L += ['stwu r1, -32(r1)', 'stw %s, 8(r1)' % s1, 'stw %s, 12(r1)' % s2, 'mfcr %s' % s2, 'stw %s, 16(r1)' % s2,
              'lwz %s, %d(%s)' % (s1, off, rB), 'clrlwi %s, %s, 20' % (s1, s1), 'cmplwi %s, 0x100' % s1, 'blt n_' + n,
              'addi %s, %s, -0x100' % (s1, s1), 'slwi %s, %s, 4' % (s1, s1),
              'or %s, %s, %s' % (s2, rF, rF), 'lwz %s, 0(%s)' % (s2, s2), 'addis %s, %s, 0x7100' % (s2, s2), 'cmplwi %s, 0x659C' % s2,   # 글꼴 키 0x8F00659C(큰 글꼴)?
              'beq b_' + n, 'lis %s, %d' % (s2, ha(KT)), 'addi %s, %s, %d' % (s2, s2, lo(KT)), 'b k_' + n,
              'b_' + n + ':', 'lis %s, %d' % (s2, ha(KTB)), 'addi %s, %s, %d' % (s2, s2, lo(KTB)),
              'k_' + n + ':', 'add %s, %s, %s' % (rY, s2, s1), 'b x_' + n,
              'n_' + n + ':', 'add %s, %s, %s' % (rY, rF, rO),
              'x_' + n + ':', 'lwz %s, 16(r1)' % s2, 'mtcrf 0xFF, %s' % s2, 'lwz %s, 8(r1)' % s1, 'lwz %s, 12(r1)' % s2, 'addi r1, r1, 32', 'b 0x%X' % (a + 4)]
    # ⑤ 고리 A(0x801E4F88~ 통째: r7 첫 기록·r6 끝·r29 글꼴) → 0x801E514C
    site(0x801E4F88)
    L += ['slwi r4, r29, 12', 'fa:', 'cmplw r7, r6', 'bge fa_x', 'lwz r0, 0(r7)', 'rlwinm. r3, r0, 0, 20, 23', 'beq fa_w', 'cmplwi r4, 0x1000', 'bne fa_n', 'fa_w:',
          'rlwinm r0, r0, 0, 20, 13', 'or r0, r0, r4', 'stw r0, 0(r7)', 'fa_n:', 'addi r7, r7, 0x10', 'b fa', 'fa_x:', 'b 0x801E514C']
    # ⑤ 고리 B 0x801E50C8(lwz r3,0(r7) · 다음 rlwinm): 한글은 새 글꼴(r4) 1 일 때만 → 아니면 0x801E50EC
    site(0x801E50C8)
    L += ['lwz r3, 0(r7)', 'rlwinm. r0, r3, 0, 20, 23', 'beq fb_w', 'cmplwi r4, 0x1000', 'bne fb_k', 'fb_w:', 'rlwinm r0, r3, 0, 14, 19', 'b 0x801E50D0', 'fb_k:', 'b 0x801E50EC']
    # ⑤ 고리 C 0x801E5124(rlwinm r0,r3,0,0xe,0x13): 한글이면 건너뜀(0x801E5144)
    site(0x801E5124)
    L += ['rlwinm. r0, r3, 0, 20, 23', 'beq fc_w', 'cmplwi r5, 0x1000', 'bne fc_k', 'fc_w:', 'rlwinm r0, r3, 0, 14, 19', 'b 0x801E5128', 'fc_k:', 'b 0x801E5144']
    # ⑥ 글자 수 세기 0x801E3F40(addi r29,1 · addi r30,1) → 0x801E3F48
    site(0x801E3F40)
    L += ['lbz r3, 0(r29)', 'addi r3, r3, -0x80', 'cmplwi r3, 0x20', 'bge cn1', 'lbz r3, 1(r29)', 'addi r3, r3, -0xA0', 'cmplwi r3, 0x60', 'bge cn1',
          'addi r29, r29, 1', 'cn1:', 'addi r29, r29, 1', 'addi r30, r30, 1', 'b 0x801E3F48']
    return '\n'.join(L), [a for a, _ in sites]


def blob(lay):
    src, sites = source()
    code_b = ppcasm.assemble(src, BASE); assert len(code_b) <= O_TAB, hex(len(code_b))
    _, ok = ppcasm.verify(src, BASE); assert ok, '되디스어셈 실패'
    labels = {}
    pc = BASE
    for l in src.split('\n'):
        t = l.strip()
        if t.endswith(':'): labels[t[:-1]] = pc
        elif t: pc += 4
    tab = bytearray(4 * NTAB)
    for j in range(len(lay)): struct.pack_into('>I', tab, 4 * j, code(j))
    kt = bytearray(16 * KT_N)
    for j, (c, pi, x, y, w, h) in enumerate(lay):
        struct.pack_into('>4f', kt, 16 * (code(j) - 0x100), x / kfont.PW, (x + w) / kfont.PW, y / kfont.PH, (y + h) / kfont.PH)
    for k, (ch, cd, x, y, w) in enumerate(kfont.punct_cells()):
        struct.pack_into('>4f', kt, 16 * (PCODE - 0x100 + k), x / kfont.PW, (x + w) / kfont.PW, y / kfont.PH, (y + kfont.KCELL_H) / kfont.PH)
    import kbig
    bt, blank = kbig.uv_table(); ktb = bytearray(16 * KT_N)
    for s_ in range(KT_N): struct.pack_into('>4f', ktb, 16 * s_, *blank)
    for j, (c, *_) in enumerate(lay):
        if c in bt: struct.pack_into('>4f', ktb, 16 * (code(j) - 0x100), *bt[c])
    for k, uv in enumerate(kbig.punct_uv()): struct.pack_into('>4f', ktb, 16 * (PCODE - 0x100 + k), *uv)
    b = bytearray(SIZE); b[:len(code_b)] = code_b; b[O_TAB:O_TAB + len(tab)] = tab; b[O_KT:O_KT + len(kt)] = kt; b[O_KTB:O_KTB + len(ktb)] = ktb
    return bytes(b), {a: labels['s_%X' % a] for a in sites}


def b_word(frm, to):
    d = (to - frm) & 0x03FFFFFC; assert abs(to - frm) < 0x2000000; return 0x48000000 | d


def patch(lay, dol):
    """dol = 원래 main.dol 바이트 → 훅 단 main.dol(새 텍스트 구역 T3 = 덩어리, 파일 끝에 붙임)"""
    D = bytearray(dol)
    offs = list(struct.unpack_from('>18I', D, 0)); addr = list(struct.unpack_from('>18I', D, 0x48)); size = list(struct.unpack_from('>18I', D, 0x90))
    def a2o(a):
        for i in range(18):
            if size[i] and addr[i] <= a < addr[i] + size[i]: return offs[i] + a - addr[i]
        raise KeyError(hex(a))
    B, stubs = blob(lay)
    for a, st in stubs.items():
        o = a2o(a)
        if a in ORIG and a not in (0x801E4F88, 0x801E5124, 0x801E50C8): assert struct.unpack_from('>I', D, o)[0] == ORIG[a], (hex(a), hex(struct.unpack_from('>I', D, o)[0]))
        struct.pack_into('>I', D, o, b_word(a, st))
    # ⑨ 0x801E5934 clrlwi r5,r0,0x18 → 20
    o = a2o(0x801E5934); w = struct.unpack_from('>I', D, o)[0]; assert ((w >> 6) & 31) == 24 and (w >> 26) == 21, hex(w)
    struct.pack_into('>I', D, o, (w & ~(31 << 6)) | (20 << 6))
    # 힙 시작 0x801FB610 lis r3 / 0x801FB614 addi r3
    ne = (BASE + len(B) + 31) & ~31
    o = a2o(0x801FB610); assert struct.unpack_from('>I', D, o)[0] == 0x3C608043, hex(struct.unpack_from('>I', D, o)[0])
    o2 = a2o(0x801FB614); assert struct.unpack_from('>I', D, o2)[0] == 0x3863E4A0
    struct.pack_into('>I', D, o, 0x3C600000 | ha(ne)); struct.pack_into('>I', D, o2, 0x38630000 | (lo(ne) & 0xFFFF))
    # 12-21 첫 판 크래시: 둘째 갈래 0x801FB648(디버그 정보 있으면 힙 시작 = _stack_addr 0x8042C488 를 32 맞춤 → 0x8042C4A0)가 덮어씀 — Dolphin 은 이 갈래
    o = a2o(0x801FB648); assert struct.unpack_from('>I', D, o)[0] == 0x3C608043, hex(struct.unpack_from('>I', D, o)[0])
    o2 = a2o(0x801FB64C); assert struct.unpack_from('>I', D, o2)[0] == 0x3863C488, hex(struct.unpack_from('>I', D, o2)[0])
    struct.pack_into('>I', D, o, 0x3C600000 | ha(ne)); struct.pack_into('>I', D, o2, 0x38630000 | (lo(ne) & 0xFFFF))
    # 새 구역 T3
    assert size[3] == 0
    end = max(offs[i] + size[i] for i in range(18) if size[i]); fo = (end + 31) & ~31
    D += b'\0' * (fo - len(D)) + B
    offs[3], addr[3], size[3] = fo, BASE, len(B)
    struct.pack_into('>18I', D, 0, *offs); struct.pack_into('>18I', D, 0x48, *addr); struct.pack_into('>18I', D, 0x90, *size)
    return bytes(D), stubs, ne


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    lay = kfont.layout()
    dol = open(os.path.join(ROOT, 'work', 'main.dol'), 'rb').read()
    D, stubs, ne = patch(lay, dol)
    os.makedirs(os.path.join(ROOT, 'work', 'build'), exist_ok=True); open(os.path.join(ROOT, 'work', 'build', 'main.dol'), 'wb').write(D)
    print('main.dol', len(D), '· 힙 시작', hex(ne), '· 한글', len(lay))
    src, _ = source(); ppcasm.verify(src, BASE, show=True)
