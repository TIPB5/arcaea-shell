import struct

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

data = open(r"F:\Arcaea crack\apk_extracted\lib\arm64-v8a\libcocos2dcpp.so", "rb").read()
e_shoff = struct.unpack_from("<Q", data, 40)[0]
e_shentsize = struct.unpack_from("<H", data, 58)[0]
e_shnum = struct.unpack_from("<H", data, 60)[0]
e_shstrndx = struct.unpack_from("<H", data, 62)[0]


def sh(i):
    o = e_shoff + i * e_shentsize
    return struct.unpack_from("<IIQQQQIIQQ", data, o)


shstr = sh(e_shstrndx)[4]
secs = {}
for i in range(e_shnum):
    name_off, typ, flags, addr, off, size, link, info, align, entsize = sh(i)
    nm = data[shstr + name_off:data.index(b"\x00", shstr + name_off)].decode()
    secs[nm] = (addr, off, size, link, entsize)

dynstr_off = secs[".dynstr"][1]


def sname(idx):
    s = dynstr_off + struct.unpack_from("<I", data, secs[".dynsym"][1] + idx * 24)[0]
    return data[s:data.index(b"\x00", s)].decode()


rela_off, rela_size, rela_ent = secs[".rela.plt"][1], secs[".rela.plt"][2], secs[".rela.plt"][4]
gots = {}
for i in range(rela_size // rela_ent):
    r_offset, r_info, _ = struct.unpack_from("<QQQ", data, rela_off + i * rela_ent)
    gots[sname(r_info >> 32)] = r_offset

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
CHECK = {"fopen": 0x1AF47A0, "fclose": 0x1AF47B0, "fgets": 0x1AF5DA0, "fread": 0x1AF4800,
         "fwrite": 0x1AF47E0, "strlen": 0x1AF3E50, "memcpy": 0x1AF3D50,
         "malloc": 0x1AF4280, "free": 0x1AF4260, "fseek": 0x1AF4C90, "ftell": 0x1AF4E30}
for nm, addr in CHECK.items():
    ins = list(md.disasm(data[addr:addr + 8], addr))
    if len(ins) >= 2 and ins[0].mnemonic == "adrp":
        lo = int(ins[1].op_str.split("#")[1].rstrip("]"), 16)
        page = int(ins[0].op_str.split("#")[1], 16)
        ref = page + lo
        ok = ref == gots.get(nm)
        print(f"{nm:8s} 0x{addr:x} -> GOT 0x{ref:x} expected 0x{gots.get(nm, 0):x} {'OK' if ok else 'MISMATCH'}")
