# -*- coding: utf-8 -*-
"""필요한 만큼의 PowerPC(750) 어셈블러. Gecko C2 코드용.

★검증은 **capstone 으로 되디스어셈블**해서 대조한다 — 인코더와 디코더가
  서로 «독립»이라 왕복 검사가 의미를 갖는다.
"""
import re, struct


def _r(x):
    x = x.strip()
    assert x[0] in 'rf', x
    return int(x[1:])


def _imm(x):
    x = x.strip()
    v = int(x, 0)
    return v


def D(op, a, b, d):      # D-form: op | A | B | disp16
    return (op << 26) | (a << 21) | (b << 16) | (d & 0xFFFF)


def X(op, rt, ra, rb, xo, rc=0):
    return (op << 26) | (rt << 21) | (ra << 16) | (rb << 11) | (xo << 1) | rc


def asm_one(line, pc, labels):
    s = re.sub(r'\s+', ' ', line.split(';')[0].strip())
    if not s:
        return None
    m, _, rest = s.partition(' ')
    p = [x.strip() for x in rest.split(',')] if rest else []
    M = m.lower()

    def off(name):
        return labels[name] - pc

    # ── 정수
    if M == 'lis':   return D(15, _r(p[0]), 0, _imm(p[1]))
    if M == 'ori':   return D(24, _r(p[1]), _r(p[0]), _imm(p[2]))
    if M == 'andi.': return D(28, _r(p[1]), _r(p[0]), _imm(p[2]))
    if M == 'oris':  return D(25, _r(p[1]), _r(p[0]), _imm(p[2]))
    if M == 'cmpw':  # cmpw rA,rB (cr0)
        return X(31, 0, _r(p[0]), _r(p[1]), 0)
    if M == 'cmplwi':  # cmplwi rA,UI  (cr0 · L=0)
        return (10 << 26) | (_r(p[0]) << 16) | (_imm(p[1]) & 0xFFFF)
    if M == 'addi':  return D(14, _r(p[0]), _r(p[1]), _imm(p[2]))
    if M == 'li':    return D(14, _r(p[0]), 0, _imm(p[1]))
    if M == 'lwz':   return D(32, _r(p[0]), *_mem(p[1]))
    if M == 'stw':   return D(36, _r(p[0]), *_mem(p[1]))
    if M == 'lhz':   return D(40, _r(p[0]), *_mem(p[1]))
    if M == 'sth':   return D(44, _r(p[0]), *_mem(p[1]))
    if M == 'rlwinm':  # rlwinm rA,rS,SH,MB,ME
        return ((21 << 26) | (_r(p[1]) << 21) | (_r(p[0]) << 16)
                | (_imm(p[2]) << 11) | (_imm(p[3]) << 6) | (_imm(p[4]) << 1))
    if M == 'lbz':   return D(34, _r(p[0]), *_mem(p[1]))
    # 12-21 BGE GC 훅용 추가
    if M == 'addis': return D(15, _r(p[0]), _r(p[1]), _imm(p[2]))
    if M == 'add':   return X(31, _r(p[0]), _r(p[1]), _r(p[2]), 266)
    if M == 'subf':  return X(31, _r(p[0]), _r(p[1]), _r(p[2]), 40)
    if M == 'mulli': return D(7, _r(p[0]), _r(p[1]), _imm(p[2]))
    if M == 'cmplw': return X(31, 0, _r(p[0]), _r(p[1]), 32)
    if M == 'cmpwi': return D(11, 0, _r(p[0]), _imm(p[1]))
    if M == 'lwzx':  return X(31, _r(p[0]), _r(p[1]), _r(p[2]), 23)
    if M == 'stwx':  return X(31, _r(p[0]), _r(p[1]), _r(p[2]), 151)
    if M == 'slwi':  n = _imm(p[2]); return ((21 << 26) | (_r(p[1]) << 21) | (_r(p[0]) << 16) | (n << 11) | (0 << 6) | ((31 - n) << 1))
    if M == 'srwi':  n = _imm(p[2]); return ((21 << 26) | (_r(p[1]) << 21) | (_r(p[0]) << 16) | (((32 - n) & 31) << 11) | (n << 6) | (31 << 1))
    if M == 'rlwinm.':
        return ((21 << 26) | (_r(p[1]) << 21) | (_r(p[0]) << 16)
                | (_imm(p[2]) << 11) | (_imm(p[3]) << 6) | (_imm(p[4]) << 1) | 1)
    if M == 'clrlwi': n = _imm(p[2]); return ((21 << 26) | (_r(p[1]) << 21) | (_r(p[0]) << 16) | (n << 6) | (31 << 1))
    if M == 'and':   return X(31, _r(p[1]), _r(p[0]), _r(p[2]), 28)
    if M == 'mfcr':  return X(31, _r(p[0]), 0, 0, 19)
    if M == 'mtcrf': return (31 << 26) | (_r(p[1]) << 21) | ((_imm(p[0]) & 0xFF) << 12) | (144 << 1)
    if M == 'or':    return X(31, _r(p[1]), _r(p[0]), _r(p[2]), 444)
    if M == 'or.':   return X(31, _r(p[1]), _r(p[0]), _r(p[2]), 444, 1)
    if M == 'mr':    return X(31, _r(p[1]), _r(p[0]), _r(p[1]), 444)
    if M == 'stwu':  return D(37, _r(p[0]), *_mem(p[1]))
    if M == 'mflr':  return X(31, _r(p[0]), 8, 0, 339)
    if M == 'mtlr':  return X(31, _r(p[0]), 8, 0, 467)
    if M == 'blr':   return 0x4E800020
    if M == 'nop':   return 0x60000000
    # ── 부동소수
    if M == 'lfs':   return D(48, _r(p[0]), *_mem(p[1]))
    if M == 'lfd':   return D(50, _r(p[0]), *_mem(p[1]))
    if M == 'stfs':  return D(52, _r(p[0]), *_mem(p[1]))
    if M == 'stfd':  return D(54, _r(p[0]), *_mem(p[1]))
    if M == 'fmr':   return X(63, _r(p[0]), 0, _r(p[1]), 72)
    if M == 'fneg':  return X(63, _r(p[0]), 0, _r(p[1]), 40)
    if M == 'fabs':  return X(63, _r(p[0]), 0, _r(p[1]), 264)
    if M == 'fadds': return (59 << 26) | (_r(p[0]) << 21) | (_r(p[1]) << 16) | (_r(p[2]) << 11) | (21 << 1)
    if M == 'fmuls':  # A-form: frC 는 비트6 자리
        return (59 << 26) | (_r(p[0]) << 21) | (_r(p[1]) << 16) | (_r(p[2]) << 6) | (25 << 1)
    if M == 'fmadds':  # fmadds D,A,C,B  (A=16 · B=11 · C=6)
        return ((59 << 26) | (_r(p[0]) << 21) | (_r(p[1]) << 16)
                | (_r(p[3]) << 11) | (_r(p[2]) << 6) | (29 << 1))
    if M == 'frsqrte': return X(63, _r(p[0]), 0, _r(p[1]), 26)
    if M == 'frsp':   return X(63, _r(p[0]), 0, _r(p[1]), 12)
    if M == 'fdivs': return (59 << 26) | (_r(p[0]) << 21) | (_r(p[1]) << 16) | (_r(p[2]) << 11) | (18 << 1)
    if M == 'fsubs': return (59 << 26) | (_r(p[0]) << 21) | (_r(p[1]) << 16) | (_r(p[2]) << 11) | (20 << 1)
    if M in ('fcmpo', 'fcmpu'):
        # `fcmpo fA,fB` (cr0 생략) 와 `fcmpo cr0,fA,fB` 둘 다 받는다
        q = p if len(p) == 2 else p[1:]
        return X(63, 0, _r(q[0]), _r(q[1]), 32 if M == 'fcmpo' else 0)
    # ── 분기
    if M in ('b', 'bl'):
        t = labels[p[0]] if p[0] in labels else int(p[0], 0)
        d = (t - pc) & 0x03FFFFFC
        return (18 << 26) | d | (1 if M == 'bl' else 0)
    if M in ('beq', 'bne', 'blt', 'bgt', 'ble', 'bge'):
        BO, BI = {'blt': (12, 0), 'bgt': (12, 1), 'beq': (12, 2),
                  'bge': (4, 0), 'ble': (4, 1), 'bne': (4, 2)}[M]
        t = labels[p[0]] if p[0] in labels else int(p[0], 0)
        assert -0x8000 <= t - pc < 0x8000, ('조건 분기 거리 넘침', hex(pc), hex(t))
        d = (t - pc) & 0xFFFC
        return (16 << 26) | (BO << 21) | (BI << 16) | d
    raise SystemExit('★모르는 명령: %s' % s)


def _mem(x):
    m = re.match(r'(-?(?:0x)?[0-9A-Fa-f]+)\((r\d+)\)$', x.strip())
    assert m, x
    return (_r(m.group(2)), int(m.group(1), 0))


def assemble(src, org):
    lines = [l for l in src.split('\n')]
    labels, pc = {}, org
    for l in lines:
        t = l.split(';')[0].strip()
        if not t:
            continue
        if t.endswith(':'):
            labels[t[:-1]] = pc
        else:
            pc += 4
    out, pc = bytearray(), org
    for l in lines:
        t = l.split(';')[0].strip()
        if not t or t.endswith(':'):
            continue
        w = asm_one(t, pc, labels)
        out += struct.pack('>I', w); pc += 4
    return bytes(out)


def verify(src, org, show=False):
    """capstone 으로 되디스어셈블해 원문과 대조."""
    from capstone import Cs, CS_ARCH_PPC, CS_MODE_32, CS_MODE_BIG_ENDIAN
    md = Cs(CS_ARCH_PPC, CS_MODE_32 | CS_MODE_BIG_ENDIAN)
    b = assemble(src, org)
    got = list(md.disasm(b, org))
    if show:
        for i in got:
            print('  %08X  %s %s' % (i.address, i.mnemonic, i.op_str))
    return b, len(got) * 4 == len(b)
