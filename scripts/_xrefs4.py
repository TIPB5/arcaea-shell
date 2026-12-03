"""xrefs4: corrected string starts (full path strings) + hash-check strings."""
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SO = r"F:\Arcaea crack\apk_extracted\lib\arm64-v8a\libcocos2dcpp.so"
data = open(SO, "rb").read()

e_phoff = struct.unpack_from("<Q", data, 32)[0]
e_phentsize = struct.unpack_from("<H", data, 54)[0]
e_phnum = struct.unpack_from("<H", data, 56)[0]
segments = []
for i in range(e_phnum):
    off = e_phoff + i * e_phentsize
    p_type, p_flags = struct.unpack_from("<II", data, off)
    p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = struct.unpack_from("<QQQQQQ", data, off + 8)
    if p_type == 1:
        segments.append((p_offset, p_vaddr, p_filesz, bool(p_flags & 1)))

def fileoff_to_va(fo):
    for p_offset, p_vaddr, p_filesz, _ in segments:
        if p_offset <= fo < p_offset + p_filesz:
            return p_vaddr + (fo - p_offset)
    return None

targets = {
    "songs/songlist": b"songs/songlist",
    "songs/packlist": b"songs/packlist",
    "songs/unlocks": b"songs/unlocks",
    "LoadMissionStates_hash": b"LoadMissionStates failed hash check",
    "LoadUnlocksMap_hash": b"LoadUnlocksMap failed hash check",
    "trackCacheCorrupt": b"trackCacheCorrupt",
    "TAMPER_WARNING": b"WARNING! You are using a modified version of Arcaea.",
    "login_dialog": b"login_dialog",
    "arcapi-v4": b"arcapi-v4.lowiro.com",
}
tva = {}
for name, pat in targets.items():
    fo = data.find(pat)
    va = fileoff_to_va(fo) if fo >= 0 else None
    tva[name] = va
    print(f"target {name}: va={hex(va) if va else 'NOT FOUND'}")

page_targets = {}
for name, va in tva.items():
    if va is not None:
        page_targets.setdefault(va & ~0xFFF, set()).add(va)

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
results = []
for p_offset, p_vaddr, p_filesz, exec_ in segments:
    if not exec_:
        continue
    blob = data[p_offset:p_offset + p_filesz]
    regs = {}
    pos = 0
    window = []
    n = len(blob)
    while pos + 4 <= n:
        insns = list(md.disasm(blob[pos:pos + 4], p_vaddr + pos, count=1))
        if not insns:
            pos += 4
            regs.clear()
            continue
        insn = insns[0]
        pos += insn.size
        window.append(insn)
        if len(window) > 16:
            window.pop(0)
        m, ops = insn.mnemonic, insn.op_str
        try:
            if m == "adrp":
                reg, imm = ops.split(", ", 1)
                regs[reg] = int(imm.strip().lstrip("#"), 16)
            elif m == "add":
                parts = [p.strip() for p in ops.split(",")]
                if len(parts) == 3:
                    dst, src, imm_s = parts[0], parts[1], parts[2]
                    if src in regs and (imm_s.startswith("#") or imm_s[:2] == "0x"):
                        imm = int(imm_s.lstrip("#"), 16)
                        tgt = regs[src] + imm
                        if tgt in page_targets.get(tgt & ~0xFFF, ()):
                            for name, va in tva.items():
                                if va == tgt:
                                    results.append((name, insn.address, list(window)))
            elif m in ("mov", "movz") and ops:
                dst = ops.split(",")[0].strip()
                regs.pop(dst, None)
        except Exception:
            pass

print(f"xrefs found: {len(results)}")
seen = set()
for name, addr, insns in results:
    key = (name, addr)
    if key in seen:
        continue
    seen.add(key)
    print(f"\n### {name} referenced from 0x{addr:x}")
    for i in insns:
        mark = " <<<" if i.address == addr else ""
        print(f"  0x{i.address:08x}  {i.mnemonic} {i.op_str}{mark}")
