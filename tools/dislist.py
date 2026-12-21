# -*- coding: utf-8 -*-
r"""main.dol 텍스트 구역 전체를 명령 하나씩(잘못된 낱말은 .word) 풀어 work/dis.txt 로 — 패턴 검색용(capstone 은 잘못된 낱말에서 멈추므로)
  python tools/dislist.py"""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.chdir(os.path.dirname(HERE)); import ppcdis
d = open('work/main.dol', 'rb').read()
with open('work/dis.txt', 'w', encoding='utf-8') as o:
    for off, adr, siz, nm in ppcdis.TEXT:
        for k in range(0, siz, 4):
            w = d[off + k:off + k + 4]
            r = list(ppcdis.md.disasm(w, adr + k))
            o.write('%08X %s %s\n' % (adr + k, r[0].mnemonic, r[0].op_str) if r else '%08X .word 0x%s\n' % (adr + k, w.hex()))
print('ok')
