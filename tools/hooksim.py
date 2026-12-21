# -*- coding: utf-8 -*-
r"""GC 훅 흉내 검산(12-21) — unicorn PPC32 BE, 실제 덩어리 바이트(hook.blob)를 BASE 에 싣고 스텁마다 레지스터·메모리 맞춰 돌림
  python tools/hooksim.py"""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from unicorn import Uc, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN
from unicorn.ppc_const import *
import hook, kfont

lay = kfont.layout(); B, stubs = hook.blob(lay)
R = {('r%d' % i): globals()['UC_PPC_REG_%d' % i] for i in range(32)}


def run(start, stop, regs, mem=()):
    u = Uc(UC_ARCH_PPC, UC_MODE_PPC32 | UC_MODE_BIG_ENDIAN)
    u.mem_map(0x80000000, 0x01800000)
    u.mem_write(hook.BASE, B)
    tab0 = b''.join(struct.pack('>I', i) for i in range(256)); u.mem_write(hook.TAB0, tab0)
    for a, d in mem: u.mem_write(a, d)
    u.reg_write(R['r1'], 0x81000000)
    for k, v in regs.items(): u.reg_write(R[k], v & 0xFFFFFFFF)
    u.reg_write(UC_PPC_REG_CR, 0x20000000)
    u.emu_start(start, stop, count=2000)
    return u, {k: u.reg_read(R[k]) for k in R}


ok = 0
def check(c, msg):
    global ok; assert c, msg; ok += 1

j = 5; L, T = hook.enc(j)
# ① 한글
u, r = run(stubs[0x801E4208], 0x801E421C, {'r28': 0x80100000}, [(0x80100000, bytes([L, T, 0x41]))])
check(r['r0'] == hook.code(j) and r['r28'] == 0x80100001, ('① 한글', hex(r['r0']), hex(r['r28'])))
# ① 영어
u, r = run(stubs[0x801E4208], 0x801E421C, {'r28': 0x80100000}, [(0x80100000, b'A')])
check(r['r0'] == 0x41 and r['r28'] == 0x80100000, ('① 영어', hex(r['r0'])))
# ① 부호 0xB3
u, r = run(stubs[0x801E4208], 0x801E421C, {'r28': 0x80100000}, [(0x80100000, bytes([0xB3]))])
check(r['r0'] == 0x682, ('① 부호', hex(r['r0'])))
# ① 앞 바이트 단독(0x92 + 0x41) → 원래 표
u, r = run(stubs[0x801E4208], 0x801E421C, {'r28': 0x80100000}, [(0x80100000, bytes([0x92, 0x41]))])
check(r['r0'] == 0x92 and r['r28'] == 0x80100000, ('① 단독', hex(r['r0'])))
# ① 지역명(0x90~): 현재 글꼴 r19 붙임
L2, T2 = hook.enc(j, True)
u, r = run(stubs[0x801E4208], 0x801E421C, {'r28': 0x80100000, 'r19': 1}, [(0x80100000, bytes([L2, T2]))])
check(r['r0'] == hook.code(j) | 0x1000 and r['r28'] == 0x80100001, ('① 지역명', hex(r['r0'])))
j2 = 300; L3, T3 = hook.enc(j2, True)
u, r = run(stubs[0x801E4208], 0x801E421C, {'r28': 0x80100000, 'r19': 0}, [(0x80100000, bytes([L3, T3]))])
check(r['r0'] == hook.code(j2), ('① 지역명 글꼴0', hex(r['r0'])))
# ①' 글꼴 OR
u, r = run(stubs[0x801E425C], 0x801E4260, {'r4': 0x10000146, 'r3': 0x2000, 'r5': 0x1234})
check(r['r3'] == 0x10000146 and r['r5'] == 0x1234 and r['r1'] == 0x81000000, ('①\' 한글', hex(r['r3'])))
u, r = run(stubs[0x801E425C], 0x801E4260, {'r4': 0x10000041, 'r3': 0x2000})
check(r['r3'] == 0x10002041, ('①\' 영어', hex(r['r3'])))
# ② 칸 6곳
for a, rY, rF, rO, rB, ro in hook.SITES6:
    font = 0x80200000; base = 0x80300000; rec_at = base + ro
    for c, want in ((hook.code(j) | 0x10000000, hook.BASE + hook.O_KT + 16 * (hook.code(j) - 0x100)), (0x41, None)):
        regs = {rB: base}
        regs[rF] = font; regs[rO] = (0x41 - 0x20) * 16 + 0xC if rO != rF else 0
        if rF == rO: continue
        u, r = run(stubs[a], a + 4, regs, [(rec_at, struct.pack('>I', c)), (font, struct.pack('>I', 0xD9009CA7))])
        exp = want if want is not None else font + (0x41 - 0x20) * 16 + 0xC
        check(r[rY] == exp and r['r1'] == 0x81000000, ('② %X' % a, hex(r[rY]), hex(exp)))
        others = [k for k in ('r11', 'r12', 'r10', 'r9') if k not in (rY,)]
    # rF == rO 이 아닌데 rY==rF 인 자리(0x801DFC00): 따로
for a, rY, rF, rO, rB, ro in hook.SITES6:                         # 큰 글꼴 구조체면 KTB
    regs = {rB: 0x80300000, rF: 0x80200000}
    if rO != rF: regs[rO] = 0x21C
    u, r = run(stubs[a], a + 4, regs, [(0x80300000 + ro, struct.pack('>I', hook.code(j) | 0x1000)), (0x80200000, struct.pack('>I', 0x8F00659C))])
    check(r[rY] == hook.BASE + hook.O_KTB + 16 * (hook.code(j) - 0x100), ('② 큰 %X' % a, hex(r[rY])))
a = 0x801DFC00; u, r = run(stubs[a], a + 4, {'r25': 0x80300000, 'r0': 0x80200000, 'r4': 0x21C}, [(0x80300018, struct.pack('>I', hook.code(j))), (0x80200000, struct.pack('>I', 0xD9009CA7))])
check(r['r0'] == hook.BASE + hook.O_KT + 16 * (hook.code(j) - 0x100), ('② DFC00 한글', hex(r['r0'])))
u, r = run(stubs[a], a + 4, {'r25': 0x80300000, 'r0': 0x80200000, 'r4': 0x21C}, [(0x80300018, struct.pack('>I', 0x41))])
check(r['r0'] == 0x8020021C, ('② DFC00 영어', hex(r['r0'])))
# KT 값 = 배치
c, pi, x, y, w, h = lay[j]
kt = struct.unpack_from('>4f', B, hook.O_KT + 16 * (hook.code(j) - 0x100))
check(abs(kt[0] - x / 512) < 1e-6 and abs(kt[3] - (y + h) / 512) < 1e-6, ('KT', kt))
# ⑤ 고리 A: 기록 3개(영어·한글·영어) 글꼴 2 로
recs = struct.pack('>IIIIIIIIIIII', 0x41, 0, 0, 0, hook.code(j), 0, 0, 0, 0x1003F042, 0, 0, 0)
u, r = run(stubs[0x801E4F88], 0x801E514C, {'r7': 0x80300000, 'r6': 0x80300030, 'r29': 2}, [(0x80300000, recs)])
got = [struct.unpack('>I', u.mem_read(0x80300000 + 16 * k, 4))[0] for k in range(3)]
check(got == [0x2041, hook.code(j), 0x10002042], ('⑤A', [hex(x) for x in got]))
u, r = run(stubs[0x801E4F88], 0x801E514C, {'r7': 0x80300000, 'r6': 0x80300030, 'r29': 1}, [(0x80300000, recs)])
got = [struct.unpack('>I', u.mem_read(0x80300000 + 16 * k, 4))[0] for k in range(3)]
check(got == [0x1041, hook.code(j) | 0x1000, 0x10001042], ('⑤A 새 글꼴 1', [hex(x) for x in got]))
for nf, want_pc in ((2, 0x801E50EC), (1, 0x801E50D0)):
    u, r = run(stubs[0x801E50C8], want_pc, {'r7': 0x80300000, 'r4': nf << 12}, [(0x80300000, struct.pack('>I', hook.code(j)))])
    check(u.reg_read(UC_PPC_REG_PC) == want_pc, ('⑤B', nf))
u, r = run(stubs[0x801E50C8], 0x801E50D0, {'r7': 0x80300000, 'r4': 0x2000}, [(0x80300000, struct.pack('>I', 0x3041))])
check(r['r0'] == 0x3000, ('⑤B 영어', hex(r['r0'])))
# ⑤ 고리 C
u, r = run(stubs[0x801E5124], 0x801E5144, {'r3': hook.code(j), 'r5': 0x2000}); check(u.reg_read(UC_PPC_REG_PC) == 0x801E5144, '⑤C 한글 건너뜀')
u, r = run(stubs[0x801E5124], 0x801E5128, {'r3': hook.code(j), 'r5': 0x1000}); check(u.reg_read(UC_PPC_REG_PC) == 0x801E5128, '⑤C 한글 새 글꼴 1')
u, r = run(stubs[0x801E5124], 0x801E5128, {'r3': 0x2041}); check(u.reg_read(UC_PPC_REG_PC) == 0x801E5128 and r['r0'] == 0x2000, ('⑤C 영어', hex(r['r0'])))
# ⑥ 글자 수
u, r = run(stubs[0x801E3F40], 0x801E3F48, {'r29': 0x80100000, 'r30': 3}, [(0x80100000, bytes([L, T]))])
check(r['r29'] == 0x80100002 and r['r30'] == 4, ('⑥ 한글', hex(r['r29'])))
u, r = run(stubs[0x801E3F40], 0x801E3F48, {'r29': 0x80100000, 'r30': 3}, [(0x80100000, b'AB')])
check(r['r29'] == 0x80100001 and r['r30'] == 4, ('⑥ 영어',))
print('흉내 검산 통과', ok)
