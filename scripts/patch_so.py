"""Binary patcher v4 for libcocos2dcpp.so (arm64): P1 + P3 + P5a.

  P1  0x847a28   hash-check exit(0) -> B cleanup        (songlist/packlist/unlocks freedom)
  P3  host constants exact-length rewrite:
        0x59f1d1 "arcapi-v4.lowiro.com" -> "arcaea-api.tipb5.top"
        0x5719a0 "auth-v2.lowiro.com"   -> "arc-auth.tipb5.top"
  P5a 0x1a581b0  file-content loader vfunc -> B cave    (ArcaeaData override)
      cave lives in the dead compiler-credits string at 0x4b3c28+0x40 (973B region).
      Logic: build "/sdcard/ArcaeaData/" + <filename>; if that file exists, read it
      fully and construct the std::string result exactly like the original loader
      would (libc++ SSO / heap layout), then RET without running the original.
      Otherwise fall through to the original function body.
      Covers: songs/songlist|packlist|unlocks, *.aff, and any string-loaded asset.
      (Audio/texture resolution via FileUtils is NOT covered by this hook.)
"""
import os
import struct

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN

SRC = r"F:\Arcaea crack\apk_extracted\lib\arm64-v8a\libcocos2dcpp.so"
DST = r"F:\Arcaea crack\patched_lib\arm64-v8a\libcocos2dcpp.so"

HOST_GAME = b"arcaea-api.tipb5.top"   # 20 chars
HOST_AUTH = b"arc-auth.tipb5.top"     # 18 chars

PLT = {
    "fopen":  0x1AF47A0,
    "fclose": 0x1AF47B0,
    "fread":  0x1AF4800,
    "fseek":  0x1AF4C90,
    "ftell":  0x1AF4E30,
    "malloc": 0x1AF4280,
    "free":   0x1AF4260,
    "memcpy": 0x1AF3D50,
    "strlen": 0x1AF3E50,
    "new":    0x1AF3D40,
}

LOADER_FN = 0x1A581B0      # vfunc: load file content -> std::string (sret x8)
LOADER_CONT = 0x1A581B4    # first insn after its `sub sp, sp, #0x40`

DONOR = 0x4B3C28           # compiler-credits string (973 bytes, dead)
CAVE_VA = DONOR + 0x40
CODE_OFF = 0x60            # data area 0x00..0x5F
PATH_OFF = 0x00            # "/sdcard/ArcaeaData/" prefix (19 bytes + NUL)
MODE_OFF = 0x20            # "r"


def adrp_add(dst, target):
    return f"adrp {dst}, {target & ~0xFFF:#x}\nadd {dst}, {dst}, #{target & 0xFFF:#x}"


def build_cave():
    code_va = CAVE_VA + CODE_OFF
    asm = f"""
    sub sp, sp, #0x180
    stp x0, x1, [sp]
    stp x8, x30, [sp, #0x10]

    ldr x9, [sp, #8]
    ldrb w10, [x9]
    tbnz w10, #0, heap
    add x9, x9, #1
    b gotcstr
heap:
    ldr x9, [x9, #16]
gotcstr:
    str x9, [sp, #0x20]

    add x0, sp, #0x40
    {adrp_add('x1', CAVE_VA + PATH_OFF)}
    mov x2, #20
    bl {PLT['memcpy']:#x}

    ldr x0, [sp, #0x20]
    bl {PLT['strlen']:#x}
    mov x2, x0
    cbz x2, fallback
    cmp x2, #0x100
    b.hi fallback
    add x0, sp, #0x40
    add x0, x0, #19
    ldr x1, [sp, #0x20]
    add x2, x2, #1
    bl {PLT['memcpy']:#x}

    add x0, sp, #0x40
    {adrp_add('x1', CAVE_VA + MODE_OFF)}
    bl {PLT['fopen']:#x}
    cbz x0, fallback
    str x0, [sp, #0x28]

    mov x1, #0
    mov w2, #2
    bl {PLT['fseek']:#x}
    ldr x0, [sp, #0x28]
    bl {PLT['ftell']:#x}
    mov x2, x0
    cmp x2, #0
    b.le fclosefb
    str x2, [sp, #0x30]
    ldr x0, [sp, #0x28]
    mov x1, #0
    mov w2, #0
    bl {PLT['fseek']:#x}

    ldr x0, [sp, #0x30]
    add x0, x0, #1
    bl {PLT['malloc']:#x}
    cbz x0, fclosefb
    str x0, [sp, #0x38]
    mov x1, #1
    ldr x2, [sp, #0x30]
    ldr x3, [sp, #0x28]
    bl {PLT['fread']:#x}
    ldr x0, [sp, #0x28]
    bl {PLT['fclose']:#x}

    ldr x2, [sp, #0x30]
    ldr x1, [sp, #0x38]
    strb wzr, [x1, x2]
    ldr x8, [sp, #0x10]
    cmp x2, #22
    b.hi longstr
    lsl w9, w2, #1
    strb w9, [x8]
    add x0, x8, #1
    add x2, x2, #1
    bl {PLT['memcpy']:#x}
    b builtdone
longstr:
    add x9, x2, #16
    and x9, x9, #0xfffffffffffffff0
    mov x0, x9
    str x9, [sp, #0x48]
    bl {PLT['new']:#x}
    cbz x0, freenfail
    mov x3, x0
    ldr x8, [sp, #0x10]
    ldr x9, [sp, #0x48]
    orr x9, x9, #1
    str x9, [x8]
    ldr x2, [sp, #0x30]
    str x2, [x8, #8]
    str x3, [x8, #16]
    mov x0, x3
    ldr x1, [sp, #0x38]
    add x2, x2, #1
    bl {PLT['memcpy']:#x}
builtdone:
    ldr x0, [sp, #0x38]
    bl {PLT['free']:#x}
    ldp x8, x30, [sp, #0x10]
    add sp, sp, #0x180
    ret

freenfail:
    ldr x0, [sp, #0x38]
    bl {PLT['free']:#x}
fclosefb:
    ldr x0, [sp, #0x28]
    bl {PLT['fclose']:#x}
fallback:
    ldr x8, [sp, #0x10]
    ldr x1, [sp, #8]
    ldr x0, [sp]
    ldr x30, [sp, #0x18]
    add sp, sp, #0x180
    sub sp, sp, #0x40
    b {LOADER_CONT:#x}
"""
    ks = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    code, _ = ks.asm("\n".join(l for l in asm.splitlines() if not l.strip().startswith(";")),
                     addr=code_va)
    code = bytes(code)
    blob = bytearray(CODE_OFF + len(code))
    blob[PATH_OFF:PATH_OFF + 20] = b"/sdcard/ArcaeaData/\x00"
    blob[MODE_OFF:MODE_OFF + 2] = b"r\x00"
    blob[CODE_OFF:] = code
    assert len(blob) <= 973 - 0x40, f"cave too big: {len(blob)}"
    return bytes(blob)


def main():
    data = bytearray(open(SRC, "rb").read())
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    def dis(va, n=2):
        return "; ".join(f"{i.mnemonic} {i.op_str}" for i in md.disasm(bytes(data[va:va + 4 * n]), va))

    # P1
    cur = bytes(data[0x847A28:0x847A2C])
    assert cur == bytes.fromhex("b6b24a94"), f"P1 mismatch {cur.hex()}"
    data[0x847A28:0x847A2C] = bytes.fromhex("8fffff17")
    print(f"P1  0x847a28 -> {dis(0x847A28)}")

    # P3 host constants
    for va, new, orig in ((0x59F1D1, HOST_GAME, b"arcapi-v4.lowiro.com"),
                          (0x5719A0, HOST_AUTH, b"auth-v2.lowiro.com")):
        assert len(new) == len(orig)
        cur = bytes(data[va:va + len(orig)])
        assert cur == orig, f"P3 mismatch at 0x{va:x}: {cur[:20]!r}"
        data[va:va + len(new)] = new
        print(f"P3  0x{va:x}: {orig.decode()} -> {new.decode()}")

    # P5a cave + hook
    cave = build_cave()
    assert bytes(data[DONOR:DONOR + 12]) == b"compiler: aa", bytes(data[DONOR:DONOR + 12])
    data[CAVE_VA:CAVE_VA + len(cave)] = cave
    print(f"P5a cave: {len(cave)} bytes at 0x{CAVE_VA:x}")

    src_va = LOADER_FN
    dst_va = CAVE_VA + CODE_OFF
    delta = (dst_va - src_va) // 4
    insn = 0x14000000 | (delta & 0x3FFFFFF)
    old = struct.unpack_from("<I", data, src_va)[0]
    struct.pack_into("<I", data, src_va, insn)
    print(f"P5a 0x{src_va:x}: {old:08x} -> {insn:08x}  ({dis(src_va)})")

    print("file size unchanged:", len(data))
    os.makedirs(os.path.dirname(DST), exist_ok=True)
    open(DST, "wb").write(data)
    print("written:", DST)


if __name__ == "__main__":
    main()
