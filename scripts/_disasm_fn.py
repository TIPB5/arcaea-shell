"""Disassemble the function containing a target address with string annotations."""
import re
import struct
import sys

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SO = r"F:\Arcaea crack\apk_extracted\lib\arm64-v8a\libcocos2dcpp.so"
data = open(SO, "rb").read()

TARGET = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0xA3AF80
RANGE = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x3000  # scan window around target

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# collect strings for annotation
strings = {}
for m in re.finditer(rb"[\x20-\x7e]{3,120}", data):
    strings[m.start()] = m.group().decode("ascii")

# find function prologues: STP X29, X30, [SP, #-N]!  => 0xA9BF7BFD (common) or variants.
# generic: opcode 101010011x... with Rt=29 Rt2=30 and pre-index writeback.
def find_prologues(lo, hi):
    out = []
    for off in range(lo & ~3, hi, 4):
        w = struct.unpack_from("<I", data, off)[0]
        # STP x29, x30, [sp, #imm]! : 1010 1001 1x imm7 11110 11101
        if (w & 0xFFC07FFF) == 0xA9807BFD or (w & 0xFFC07FFF) == 0xA9807BFD:
            out.append(off)
        elif (w & 0xFFC003FF) == 0xA98003E0 and ((w >> 10) & 0x1F) == 30:
            out.append(off)
    return out

lo = max(0, TARGET - RANGE)
hi = min(len(data), TARGET + RANGE)
pros = find_prologues(lo, hi)
# function start = greatest prologue <= TARGET
starts = [p for p in pros if p <= TARGET]
start = max(starts) if starts else lo
nxt = [p for p in pros if p > TARGET]
end = min(nxt) if nxt else start + 0x2000
print(f"function guess: 0x{start:x} - 0x{end:x}  (target 0x{TARGET:x})")

regs = {}
for i in md.disasm(data[start:end], start):
    extra = ""
    try:
        if i.mnemonic == "adrp":
            reg, imm = i.op_str.split(", ", 1)
            regs[reg] = int(imm.strip().lstrip("#"), 16)
        elif i.mnemonic == "add":
            parts = [p.strip() for p in i.op_str.split(",")]
            if len(parts) == 3 and parts[1] in regs:
                tgt = regs[parts[1]] + int(parts[2].lstrip("#"), 16)
                s = strings.get(tgt, "")
                if s and all(32 <= ord(c) < 127 for c in s) and len(s) > 2:
                    extra = f'   ; "{s[:70]}"'
        elif i.mnemonic in ("mov", "movz"):
            regs.pop(i.op_str.split(",")[0].strip(), None)
    except Exception:
        pass
    mark = "  <<<" if i.address == TARGET else ""
    print(f"0x{i.address:08x}  {i.mnemonic} {i.op_str}{extra}{mark}")
