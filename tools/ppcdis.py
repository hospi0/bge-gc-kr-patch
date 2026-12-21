# -*- coding: utf-8 -*-
"""main.dol PPC 디스어셈블 · 주소 변환 · 상수/참조 검색.

  python tools/dis.py 0x800A1234 40        # 그 주소부터 40명령
  python tools/dis.py --xref 0x80345678    # 그 주소를 «가리키는» lis/ori 쌍 찾기
  python tools/dis.py --const 0xCC006400   # 32비트 상수를 만드는 코드 찾기
"""
import sys, struct
from capstone import Cs, CS_ARCH_PPC, CS_MODE_32, CS_MODE_BIG_ENDIAN

DOL = 'work/main.dol'
_d = open(DOL, 'rb').read()
_h = struct.unpack('>18I', _d[:72])
SECS = []
for i in range(18):
    off = struct.unpack_from('>I', _d, i * 4)[0]
    adr = struct.unpack_from('>I', _d, 0x48 + i * 4)[0]
    siz = struct.unpack_from('>I', _d, 0x90 + i * 4)[0]
    if siz:
        SECS.append((off, adr, siz, 'text%d' % i if i < 7 else 'data%d' % (i - 7)))
TEXT = [s for s in SECS if s[3].startswith('text')]

md = Cs(CS_ARCH_PPC, CS_MODE_32 | CS_MODE_BIG_ENDIAN)
md.detail = False


def a2o(a):
    for off, adr, siz, nm in SECS:
        if adr <= a < adr + siz:
            return off + (a - adr)
    return None


def o2a(o):
    for off, adr, siz, nm in SECS:
        if off <= o < off + siz:
            return adr + (o - off)
    return None


def read(a, n):
    o = a2o(a)
    return _d[o:o + n] if o is not None else None


def dis(a, n=32):
    b = read(a, n * 4)
    return list(md.disasm(b, a))


def show(a, n=32):
    for i in dis(a, n):
        print('%08X  %08X  %-8s %s' % (i.address,
              struct.unpack('>I', read(i.address, 4))[0], i.mnemonic, i.op_str))


def const_refs(val):
    """`lis rX,hi` + (ori/addi/lwz/stw ...) 로 32비트 상수를 만드는 자리."""
    hi, lo = (val >> 16) & 0xFFFF, val & 0xFFFF
    if lo & 0x8000:
        hi = (hi + 1) & 0xFFFF                     # addi/lwz 는 부호확장 → hi 보정
    out = []
    for off, adr, siz, nm in TEXT:
        blob = _d[off:off + siz]
        for i in range(0, siz - 4, 4):
            w = struct.unpack_from('>I', blob, i)[0]
            if (w >> 26) == 15 and (w & 0xFFFF) == hi:          # addis rD,0,hi = lis
                if ((w >> 16) & 0x1F) == 0:
                    rd = (w >> 21) & 0x1F
                    for j in range(i + 4, min(i + 4 * 12, siz - 4), 4):
                        w2 = struct.unpack_from('>I', blob, j)[0]
                        if ((w2 >> 16) & 0x1F) == rd and (w2 & 0xFFFF) == lo:
                            out.append((adr + i, adr + j)); break
    return out


if __name__ == '__main__':
    if sys.argv[1] == '--const':
        v = int(sys.argv[2], 16)
        r = const_refs(v)
        print('상수 0x%08X 를 만드는 자리 %d곳' % (v, len(r)))
        for a, b in r[:40]:
            print('  lis @0x%08X  +  lo @0x%08X' % (a, b))
    else:
        show(int(sys.argv[1], 16), int(sys.argv[2]) if len(sys.argv) > 2 else 32)
