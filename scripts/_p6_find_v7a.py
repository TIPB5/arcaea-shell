"""P6 attempt 4: find exit(0) call sites in v7a by BL-to-exit scan, then identify
the file-check one from surrounding string refs."""
import struct

SO = r"F:\Arcaea crack\apk_extracted\lib\armeabi-v7a\libcocos2dcpp.so"
data = open(SO, "rb").read()

# sections (correct ELF32 offsets)
e_shoff = struct.unpack_from("<I", data, 32)[0]
e_shentsize = struct.unpack_from("<H", data, 46)[0]
e_shnum = struct.unpack_from("<H", data, 48)[0]
e_shstrndx = struct.unpack_from("<H", data, 50)[0]


def sh(i):
    return struct.unpack_from("<IIIIIIIIII", data, e_shoff + i * e_shentsize)


shstr = sh(e_shstrndx)[4]
secs = {}
for i in range(e_shnum):
    t = sh(i)
    nm = data[shstr + t[0]:data.index(b"\x00", shstr + t[0])].decode()
    secs[nm] = t

# find exit in .rel.plt -> its PLT stub address
dynstr_off = secs[".dynstr"][4]
dynsym_off, dynsym_ent = secs[".dynsym"][4], secs[".dynsym"][9] or 16


def sname(idx):
    s = dynstr_off + struct.unpack_from("<I", data, dynsym_off + idx * dynsym_ent)[0]
    return data[s:data.index(b"\x00", s)].decode()


rel_plt_off, rel_plt_size, rel_plt_ent = secs[".rel.plt"][4], secs[".rel.plt"][5], secs[".rel.plt"][9]
plt_addr = secs[".plt"][3]
exit_stub = None
for i in range(rel_plt_size // rel_plt_ent):
    r_off, r_info = struct.unpack_from("<II", data, rel_plt_off + i * rel_plt_ent)
    if sname(r_info >> 8) == "exit":
        exit_stub = plt_addr + 16 * (i + 1)   # ARM32 PLT: 12-byte entries after 20-byte header? try both
        exit_stub_alt = plt_addr + 20 + 12 * i
        print(f"exit reloc idx {i}, stub candidates: {hex(exit_stub)} / {hex(exit_stub_alt)}")
        break

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM
mdt = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
mda = Cs(CS_ARCH_ARM, CS_MODE_ARM)

# scan BL (thumb2 bl.W: F000 F800 pairs) and ARM bl to exit_stub candidates
hits = []
for cand in (exit_stub, exit_stub_alt):
    if not cand:
        continue
    for off in range(0x445000, 0x10F6340 - 4, 2):
        hw1 = struct.unpack_from("<H", data, off)[0]
        if (hw1 & 0xF800) == 0xF000:
            hw2 = struct.unpack_from("<H", data, off + 2)[0]
            if (hw2 & 0xF800) == 0xF800 or (hw2 & 0xF800) == 0xE800:
                s = (hw1 >> 10) & 1
                imm10 = hw1 & 0x3FF
                j1 = (hw2 >> 13) & 1
                j2 = (hw2 >> 11) & 1
                imm11 = hw2 & 0x7FF
                i1 = 1 - (j1 ^ s)
                i2 = 1 - (j2 ^ s)
                imm = (s << 24) | (i1 << 23) | (i2 << 22) | (imm10 << 12) | (imm11 << 1)
                if s:
                    imm -= 1 << 25
                tgt = off + 4 + imm
                if tgt == cand:
                    hits.append((off, cand))
    if off % 4 == 0:
        pass
    for off in range(0x445000, 0x10F6340 - 4, 4):
        w = struct.unpack_from("<I", data, off)[0]
        if (w & 0x0F000000) == 0x0B000000:   # ARM BL
            imm = w & 0xFFFFFF
            if imm & 0x800000:
                imm -= 0x1000000
            if off + 8 + imm * 4 == cand:
                hits.append((off, cand))

print(f"\nBL-to-exit sites: {len(hits)}")
for off, cand in sorted(set(hits)):
    print(f"  0x{off:x} -> {hex(cand)}")
    start = max(0, off - 0x30)
    for i in mdt.disasm(data[start:off + 8], start):
        mark = " <<<" if i.address == off else ""
        print(f"     0x{i.address:08x}  {i.mnemonic} {i.op_str}{mark}")
