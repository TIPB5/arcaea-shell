"""Find all BL-to-exit call sites and inspect bytes around the known one."""
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SO = r"F:\Arcaea crack\apk_extracted\lib\arm64-v8a\libcocos2dcpp.so"
data = open(SO, "rb").read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm(addr, n=8):
    out = []
    for i in md.disasm(data[addr:addr + 4 * n], addr):
        out.append(f"0x{i.address:08x}  {i.mnemonic} {i.op_str}")
    return out

print("--- around 0x847a28 ---")
for line in disasm(0x847a10, 12):
    print(line)

# decode the BL at 0x847a28 to find exit@plt target
w = struct.unpack_from("<I", data, 0x847a28)[0]
assert (w >> 26) == 0b100101, f"not a BL: {w:08x}"
imm26 = w & 0x3FFFFFF
if imm26 & 0x2000000:
    imm26 -= 0x4000000
target = 0x847a28 + imm26 * 4
print(f"\nBL at 0x847a28 -> 0x{target:x}  (exit@plt)")

# scan whole first LOAD for BL to same target
hits = []
for off in range(0, 0x1b03860, 4):
    w = struct.unpack_from("<I", data, off)[0]
    if (w >> 26) == 0b100101:
        imm26 = w & 0x3FFFFFF
        if imm26 & 0x2000000:
            imm26 -= 0x4000000
        if off + imm26 * 4 == target:
            hits.append(off)
print(f"\nBL exit sites ({len(hits)}):")
for h in hits:
    print(f"  0x{h:08x}")

# read expected-hash strings
def readstr(addr):
    end = data.index(b"\x00", addr)
    return data[addr:end]

for a in (0x564545, 0x5882bd):
    print(f"\nstring at 0x{a:x}: {readstr(a)[:120]!r}")

# also locate third global 0x1C6BAE0 content (second LOAD: vaddr 0x1b07860 -> fileoff 0x1b03860)
fo = 0x1b03860 + (0x1C6BAE0 - 0x1b07860)
val = struct.unpack_from("<Q", data, fo)[0]
print(f"\noff_1C6BAE0 value = 0x{val:x}")
if 0 < val < 0x1b03860:
    print("  ->", readstr(val)[:120])
