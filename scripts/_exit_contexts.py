"""Verify MD5 hypothesis + dump context before every BL exit site."""
import hashlib, struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

# --- verify MD5s ---
for name in ("songlist", "packlist", "unlocks"):
    p = rf"F:\Arcaea crack\apk_extracted\assets\songs\{name}"
    d = open(p, "rb").read()
    print(f"MD5({name}) = {hashlib.md5(d).hexdigest()}")

SO = r"F:\Arcaea crack\apk_extracted\lib\arm64-v8a\libcocos2dcpp.so"
data = open(SO, "rb").read()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

SITES = [0x7dcdf8, 0x847a28, 0x9a890c, 0xa88260, 0xb14af4, 0xcc0760,
         0xe28804, 0xe7e860, 0x1065fd8, 0x1172d64, 0x1827a14,
         0x1a92bac, 0x1a92bb4, 0x1a92bbc]

def readstr(addr):
    try:
        end = data.index(b"\x00", addr)
        return data[addr:end].decode("ascii", "replace")[:60]
    except Exception:
        return "<no string>"

for site in SITES:
    start = site - 4 * 20
    insns = list(md.disasm(data[start:site + 8], start))
    print(f"\n===== BL exit @ 0x{site:x} =====")
    regs = {}
    for i in insns[-20:]:
        mark = " <<<EXIT" if i.address == site else ""
        extra = ""
        try:
            if i.mnemonic == "adrp":
                reg, imm = i.op_str.split(", ", 1)
                regs[reg] = int(imm.strip().lstrip("#"), 16)
            elif i.mnemonic == "add":
                parts = [p.strip() for p in i.op_str.split(",")]
                if len(parts) == 3 and parts[1] in regs:
                    tgt = regs[parts[1]] + int(parts[2].lstrip("#"), 16)
                    if 0x400000 < tgt < 0x1b03860:
                        s = readstr(tgt)
                        if s.isprintable() and len(s) > 2:
                            extra = f'   ; -> "{s}"'
        except Exception:
            pass
        print(f"  0x{i.address:08x}  {i.mnemonic} {i.op_str}{extra}{mark}")
