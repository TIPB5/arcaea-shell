"""Binary patcher v5 for libcocos2dcpp.so (arm64): P1 + P3 + P5a + P5b.

  P1   0x847a28   hash-check exit(0) -> B cleanup
  P3   host constants exact-length rewrite (arcaea-api / arc-auth)
  P5a  0x1a581b0  string-loader vfunc  -> cave1  (ArcaeaData content override)
  P5b  0x91c898   path-resolver vfunc  -> cave2  (ArcaeaData path override;
                   covers audio/textures/anything that resolves asset names)

Both caves live in the dead compiler-credits string (DONOR, 973 bytes):
  [0x00..0x5F] data: "/sdcard/ArcaeaData/" prefix + "r" mode
  [0x60..]     cave1 code (string loader hook)
  [0x240..]    cave2 code (path resolver hook)
"""
import os
import struct

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN

SRC = r"F:\Arcaea crack\apk_extracted\lib\arm64-v8a\libcocos2dcpp.so"
DST = r"F:\Arcaea crack\patched_lib\arm64-v8a\libcocos2dcpp.so"

HOST_GAME = b"arcaea-api.tipb5.top"
HOST_AUTH = b"arc-auth.tipb5.top"

PLT = {
    "fopen":  0x1AF47A0,
    "fclose": 0x1AF47B0,
    "fgets":  0x1AF5DA0,
    "fread":  0x1AF4800,
    "fwrite": 0x1AF47E0,
    "fseek":  0x1AF4C90,
    "ftell":  0x1AF4E30,
    "malloc": 0x1AF4280,
    "free":   0x1AF4260,
    "memcpy": 0x1AF3D50,
    "strlen": 0x1AF3E50,
    "new":    0x1AF3D40,
}

LOADER_FN, LOADER_CONT = 0x1A581B0, 0x1A581B4     # load-string vfunc (frame 0x40)
RESOLVER_FN, RESOLVER_CONT = 0x91C898, 0x91C89C   # name->path vfunc (frame 0xd0)

# P3d dynamic host: copy-block boundaries (SSO slot in caller frame)
GAME_BLK, GAME_SLOT, GAME_SKIP = 0x89EBB8, 0x1B8, 0x89EBE8
AUTH_BLK, AUTH_SLOT, AUTH_SKIP = 0x89EE88, 0x1A0, 0x89EEB4
GAME_PASS_ADRP, AUTH_PASS_ADRP = 0x59F000, 0x571000
DONOR2 = 0x4C7874          # RTTI lambda type-name string (419B, dead at runtime)
DONOR3 = 0x508FFA          # '@' padding run (410B) - P3e save-server caves
D3_A = (DONOR3 + 0x33) & ~3    # cave_a (aligned code entry)
D3_B = D3_A + 0x80             # cave_b
G_SLOT = 0x1C8ACA0         # unused global std::string ("HelloWorld" slot) = server_field widget ptr
GETSTR = 0x10174EC         # std::string *getString(widget) helper (in-tree)
FETCH_BLD = 0xAE77F8       # builder: blr x8 = getChildByName("confirm_button")
FETCH_BLD_CONT = 0xAE77FC
HANDLER = 0xEC2500         # confirm click handler (closure in x0)
HANDLER_CONT = 0xEC2504

DONOR = 0x4B3C28
CAVE_VA = DONOR + 0x40
DATA_OFF = 0x00
PATH_OFF = 0x00
MODE_OFF = 0x20
C1_OFF = 0x60
C2_OFF = 0x240
CAVE_MAX = 973 - 0x40


def adrp_add(dst, target):
    return f"adrp {dst}, {target & ~0xFFF:#x}\nadd {dst}, {dst}, #{target & 0xFFF:#x}"


def _tail(fallback_label, cont, frame):
    """shared fallback skeleton text is inlined per cave (different frames)"""
    return f"""
{fallback_label}:
    ldr x8, [sp, #0x10]
    ldr x1, [sp, #8]
    ldr x2, [sp, #0x28]
    ldr x0, [sp]
    ldr x30, [sp, #0x18]
    add sp, sp, #0x180
    sub sp, sp, #{frame:#x}
    b {cont:#x}
"""


def build_cave1():
    code_va = CAVE_VA + C1_OFF
    asm = f"""
    sub sp, sp, #0x180
    stp x0, x1, [sp]
    stp x8, x30, [sp, #0x10]
    ldr x9, [sp, #8]
    ldrb w10, [x9]
    tbnz w10, #0, L_h1
    add x9, x9, #1
    b L_g1
L_h1:
    ldr x9, [x9, #16]
L_g1:
    str x9, [sp, #0x20]
    add x0, sp, #0x40
    {adrp_add('x1', CAVE_VA + PATH_OFF)}
    mov x2, #20
    bl {PLT['memcpy']:#x}
    ldr x0, [sp, #0x20]
    bl {PLT['strlen']:#x}
    mov x2, x0
    cbz x2, L_fb1
    cmp x2, #0x100
    b.hi L_fb1
    add x0, sp, #0x40
    add x0, x0, #19
    ldr x1, [sp, #0x20]
    add x2, x2, #1
    bl {PLT['memcpy']:#x}
    add x0, sp, #0x40
    {adrp_add('x1', CAVE_VA + MODE_OFF)}
    bl {PLT['fopen']:#x}
    cbz x0, L_fb1
    str x0, [sp, #0x28]
    mov x1, #0
    mov w2, #2
    bl {PLT['fseek']:#x}
    ldr x0, [sp, #0x28]
    bl {PLT['ftell']:#x}
    mov x2, x0
    cmp x2, #0
    b.le L_clfb
    str x2, [sp, #0x30]
    ldr x0, [sp, #0x28]
    mov x1, #0
    mov w2, #0
    bl {PLT['fseek']:#x}
    ldr x0, [sp, #0x30]
    add x0, x0, #1
    bl {PLT['malloc']:#x}
    cbz x0, L_clfb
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
    b.hi L_l1
    lsl w9, w2, #1
    strb w9, [x8]
    add x0, x8, #1
    add x2, x2, #1
    bl {PLT['memcpy']:#x}
    b L_d1
L_l1:
    add x9, x2, #16
    and x9, x9, #0xfffffffffffffff0
    mov x0, x9
    str x9, [sp, #0x48]
    bl {PLT['new']:#x}
    cbz x0, L_nf1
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
L_d1:
    ldr x0, [sp, #0x38]
    bl {PLT['free']:#x}
    ldp x8, x30, [sp, #0x10]
    add sp, sp, #0x180
    ret
L_nf1:
    ldr x0, [sp, #0x38]
    bl {PLT['free']:#x}
L_clfb:
    ldr x0, [sp, #0x28]
    bl {PLT['fclose']:#x}
""" + _tail("L_fb1", LOADER_CONT, 0x40)
    ks = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    code, _ = ks.asm("\n".join(l for l in asm.splitlines() if not l.strip().startswith(";")),
                     addr=code_va)
    return bytes(code)


def build_cave2():
    code_va = CAVE_VA + C2_OFF
    asm = f"""
    sub sp, sp, #0x180
    stp x0, x1, [sp]
    stp x8, x30, [sp, #0x10]
    str x2, [sp, #0x28]
    ldr x9, [sp, #8]
    ldrb w10, [x9]
    tbnz w10, #0, L_h2
    add x9, x9, #1
    b L_g2
L_h2:
    ldr x9, [x9, #16]
L_g2:
    str x9, [sp, #0x20]
    add x0, sp, #0x40
    {adrp_add('x1', CAVE_VA + PATH_OFF)}
    mov x2, #20
    bl {PLT['memcpy']:#x}
    ldr x0, [sp, #0x20]
    bl {PLT['strlen']:#x}
    mov x2, x0
    cbz x2, L_fb2
    cmp x2, #0x100
    b.hi L_fb2
    add x0, sp, #0x40
    add x0, x0, #19
    ldr x1, [sp, #0x20]
    add x2, x2, #1
    bl {PLT['memcpy']:#x}
    add x0, sp, #0x40
    {adrp_add('x1', CAVE_VA + MODE_OFF)}
    bl {PLT['fopen']:#x}
    cbz x0, L_fb2
    bl {PLT['fclose']:#x}
    add x0, sp, #0x40
    bl {PLT['strlen']:#x}
    mov x2, x0
    str x2, [sp, #0x50]
    ldr x8, [sp, #0x10]
    cmp x2, #22
    b.hi L_l2
    lsl w9, w2, #1
    strb w9, [x8]
    add x0, x8, #1
    add x1, sp, #0x40
    add x2, x2, #1
    bl {PLT['memcpy']:#x}
    b L_d2
L_l2:
    add x9, x2, #16
    and x9, x9, #0xfffffffffffffff0
    mov x0, x9
    str x9, [sp, #0x48]
    bl {PLT['new']:#x}
    cbz x0, L_fb2
    mov x3, x0
    ldr x8, [sp, #0x10]
    ldr x9, [sp, #0x48]
    orr x9, x9, #1
    str x9, [x8]
    ldr x2, [sp, #0x50]
    str x2, [x8, #8]
    str x3, [x8, #16]
    mov x0, x3
    add x1, sp, #0x40
    add x2, x2, #1
    bl {PLT['memcpy']:#x}
L_d2:
    ldp x8, x30, [sp, #0x10]
    add sp, sp, #0x180
    ret
""" + _tail("L_fb2", RESOLVER_CONT, 0xd0)
    ks = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    code, _ = ks.asm("\n".join(l for l in asm.splitlines() if not l.strip().startswith(";")),
                     addr=code_va)
    return bytes(code)


def build_cave3():
    """Dynamic host: read /sdcard/ArcaeaData/server.txt at config-construction and
    overwrite the host SSO slot (any length) before the map insert. Fixed layout in
    DONOR2 (419B): [0x00]path [0x20]mode [0x28]stub_game(60) [0x64]stub_auth(60)
    [0xA0]shared_read(<=136) [0x128]shared_build(<=123)."""
    base = DONOR2
    A_STUB_G = base + 0x20
    A_STUB_A = base + 0x60
    A_READ = base + 0xA0
    A_BUILD = base + 0x134
    parts = []

    stub = f"""
    sub sp, sp, #0x110
    str x30, [sp, #0x100]
    add x0, sp, #0x28
    bl {A_READ:#x}
    cbz x13, L_gp
    add x8, sp, #0x2c8
    mov x9, x13
    add x10, sp, #0x28
    bl {A_BUILD:#x}
    ldr x30, [sp, #0x100]
    add sp, sp, #0x110
    b {GAME_SKIP:#x}
L_gp:
    ldr x30, [sp, #0x100]
    add sp, sp, #0x110
    adrp x9, {GAME_PASS_ADRP:#x}
    b {GAME_BLK + 4:#x}
"""
    parts.append((A_STUB_G, stub, 64, "stub_game"))

    stub = f"""
    sub sp, sp, #0x110
    str x30, [sp, #0x100]
    add x0, sp, #0x28
    bl {A_READ:#x}
    cbz x13, L_ap
    add x8, sp, #0x2b0
    mov x9, x13
    add x10, sp, #0x28
    bl {A_BUILD:#x}
    ldr x30, [sp, #0x100]
    add sp, sp, #0x110
    b {AUTH_SKIP:#x}
L_ap:
    ldr x30, [sp, #0x100]
    add sp, sp, #0x110
    adrp x9, {AUTH_PASS_ADRP:#x}
    b {AUTH_BLK + 4:#x}
"""
    parts.append((A_STUB_A, stub, 64, "stub_auth"))

    read = f"""
    sub sp, sp, #0x40
    str x30, [sp, #8]
    str x0, [sp, #0x10]
    {adrp_add('x0', base)}
    mov w1, #0x72
    bl {PLT['fopen']:#x}
    cbz x0, L_z
    str x0, [sp, #0x18]
    ldr x0, [sp, #0x10]
    mov w1, #0x80
    ldr x2, [sp, #0x18]
    bl {PLT['fgets']:#x}
    ldr x0, [sp, #0x18]
    bl {PLT['fclose']:#x}
    ldr x0, [sp, #0x10]
    bl {PLT['strlen']:#x}
    mov x13, x0
    cbz x13, L_z
    ldr x0, [sp, #0x10]
    add x9, x0, x13
L_t:
    cbz x13, L_z
    ldrb w11, [x9, #-1]!
    cmp w11, #0x0a
    b.ne L_ok
L_b:
    strb wzr, [x9]
    sub x13, x13, #1
    b L_t
L_ok:
    cmp x13, #22
    b.hi L_z
    ldr x30, [sp, #8]
    add sp, sp, #0x40
    ret
L_z:
    mov x13, #0
    ldr x30, [sp, #8]
    add sp, sp, #0x40
    ret
"""
    parts.append((A_READ, read, 148, "shared_read"))

    build = f"""
    sub sp, sp, #0x10
    str x30, [sp]
    lsl w11, w9, #1
    strb w11, [x8]
    add x0, x8, #1
    mov x1, x10
    add x2, x9, #1
    bl {PLT['memcpy']:#x}
    ldr x30, [sp]
    add sp, sp, #0x10
    ret
"""
    parts.append((A_BUILD, build, 107, "shared_build"))

    ks = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    blob = bytearray(0x20)
    blob[0:31] = b"/sdcard/ArcaeaData/server.txt\x00"
    for addr, text, budget, name in parts:
        code, _ = ks.asm("\n".join(l for l in text.splitlines() if not l.strip().startswith(";")),
                         addr=addr)
        code = bytes(code)
        assert len(code) <= budget, f"{name}: {len(code)} > {budget}"
        print(f"    cave3.{name}: {len(code)}B @0x{addr:x} (budget {budget})")
        off = addr - base
        blob += b"\x00" * max(0, off - len(blob))
        blob[off:off + len(code)] = code
    assert len(blob) <= 419, f"cave3 total {len(blob)} > 419"
    return bytes(blob)


def build_cave4():
    """P3e: capture server_field widget at dialog build (cave_a) and persist its text
    to /sdcard/ArcaeaData/server.txt on confirm click (cave_b). DONOR3 layout:
    [0x00]"server_field" [0x10]path [0x30]cave_a [0x80]cave_b"""
    base = DONOR3
    A_A = D3_A
    A_B = D3_B
    cave_a = f"""
    sub sp, sp, #0x40
    str x30, [sp, #0x30]
    blr x8
    str x0, [sp]
    {adrp_add('x9', base)}
    ldr x10, [x9]
    str x10, [sp, #9]
    ldr x10, [x9, #8]
    str x10, [sp, #0x11]
    mov w10, #24
    strb w10, [sp, #8]
    strb wzr, [sp, #21]
    ldr x8, [x20]
    ldr x8, [x8, #0x210]
    add x1, sp, #8
    mov x0, x20
    blr x8
    {adrp_add('x11', G_SLOT)}
    str x0, [x11]
    ldr x0, [sp]
    ldr x30, [sp, #0x30]
    add sp, sp, #0x40
    b {FETCH_BLD_CONT:#x}
"""
    cave_b = f"""
    sub sp, sp, #0x120
    stp x0, x30, [sp]
    {adrp_add('x11', G_SLOT)}
    ldr x2, [x11]
    cbz x2, B_pass
    mov x0, x2
    bl {GETSTR:#x}
    ldrb w9, [x0]
    tbnz w9, #0, B_long
    lsr x10, x9, #1
    add x3, x0, #1
    b B_got
B_long:
    ldr x10, [x0, #8]
    ldr x3, [x0, #16]
B_got:
    cbz x10, B_pass
    cmp x10, #22
    b.hi B_pass
    str x10, [sp, #0x18]
    add x0, sp, #0x20
    mov x1, x3
    add x2, x10, #1
    bl {PLT['memcpy']:#x}
    {adrp_add('x0', base + 0x10)}
    mov w1, #0x77
    bl {PLT['fopen']:#x}
    cbz x0, B_pass
    str x0, [sp, #0x28]
    mov x3, x0
    add x0, sp, #0x20
    mov x1, #1
    ldr x2, [sp, #0x18]
    bl {PLT['fwrite']:#x}
    ldr x0, [sp, #0x28]
    bl {PLT['fclose']:#x}
B_pass:
    ldp x0, x30, [sp]
    add sp, sp, #0x120
    sub sp, sp, #0xc0
    b {HANDLER_CONT:#x}
"""
    ks = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    blob = bytearray(0x30)
    blob[0:13] = b"server_field\x00"
    blob[0x10:0x2F] = b"/sdcard/ArcaeaData/server.txt\x00"
    for addr, text, budget, name in ((A_A, cave_a, 0x80, "cave_a"), (A_B, cave_b, 0xE6, "cave_b")):
        code, _ = ks.asm("\n".join(l for l in text.splitlines() if not l.strip().startswith(";")),
                         addr=addr)
        code = bytes(code)
        assert len(code) <= budget, f"{name}: {len(code)} > {budget}"
        print(f"    cave4.{name}: {len(code)}B @0x{addr:x} (budget {budget})")
        off = addr - base
        blob += b"\x00" * max(0, off - len(blob))
        blob[off:off + len(code)] = code
    assert len(blob) <= 410, f"cave4 total {len(blob)} > 410"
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

    # P3 host: 16-byte rodata chunk + BAKED MOV immediates (last 4/2 chars!)
    for va, new, orig in ((0x59F1D1, HOST_GAME[:16], b"arcapi-v4.lowiro"),
                          (0x5719A0, HOST_AUTH[:16], b"auth-v2.lowiro.c")):
        assert len(new) == len(orig)
        cur = bytes(data[va:va + len(orig)])
        assert cur == orig, f"P3 mismatch at 0x{va:x}: {cur[:20]!r}"
        data[va:va + len(new)] = new
        print(f"P3  0x{va:x}: {orig.decode()} -> {new.decode()}")

    def movz(rd, imm):
        return 0x52800000 | (imm << 5) | rd

    def movk16(rd, imm):
        return 0x72A00000 | (imm << 5) | rd

    tail_patches = [
        (0x89EBC8, movz(9, 0x632E), movz(9, 0x742E)),      # game tail '.c' -> '.t'
        (0x89EBCC, movk16(9, 0x6D6F), movk16(9, 0x706F)),   # 'om' -> 'op'
        (0x89EE98, movz(9, 0x6D6F), movz(9, 0x706F)),       # auth tail 'om' -> 'op'
    ]
    for va, expect, new in tail_patches:
        cur = struct.unpack_from("<I", data, va)[0]
        assert cur == expect, f"P3-tail mismatch at 0x{va:x}: {cur:08x} != {expect:08x}"
        struct.pack_into("<I", data, va, new)
        print(f"P3t 0x{va:x}: {expect:08x} -> {new:08x}")

    # shared data area
    assert bytes(data[DONOR:DONOR + 12]) == b"compiler: aa", bytes(data[DONOR:DONOR + 12])
    blob_data = bytearray(C2_OFF)
    blob_data[PATH_OFF:PATH_OFF + 20] = b"/sdcard/ArcaeaData/\x00"
    blob_data[MODE_OFF:MODE_OFF + 2] = b"r\x00"

    c1 = build_cave1()
    c2 = build_cave2()
    print(f"cave1: {len(c1)} bytes (budget {C2_OFF - C1_OFF}), cave2: {len(c2)} bytes (budget {CAVE_MAX - C2_OFF})")
    assert len(c1) <= C2_OFF - C1_OFF, "cave1 overflow"
    assert len(c2) <= CAVE_MAX - C2_OFF, "cave2 overflow"
    blob_data[C1_OFF:C1_OFF + len(c1)] = c1
    data[CAVE_VA:CAVE_VA + C2_OFF] = blob_data
    data[CAVE_VA + C2_OFF:CAVE_VA + C2_OFF + len(c2)] = c2
    print(f"P5  caves written at 0x{CAVE_VA:x} (total {C2_OFF + len(c2)} bytes)")

    for name, fn, cava in (("P5a loader", LOADER_FN, CAVE_VA + C1_OFF),
                           ("P5b resolver", RESOLVER_FN, CAVE_VA + C2_OFF)):
        delta = (cava - fn) // 4
        insn = 0x14000000 | (delta & 0x3FFFFFF)
        old = struct.unpack_from("<I", data, fn)[0]
        struct.pack_into("<I", data, fn, insn)
        print(f"{name} 0x{fn:x}: {old:08x} -> {insn:08x}  ({dis(fn)})")

    # P3d dynamic host cave (DONOR2 + two copy-block hooks)
    c3 = build_cave3()
    assert bytes(data[DONOR2:DONOR2 + 10]) == b"NSt6__ndk1", bytes(data[DONOR2:DONOR2 + 10])
    data[DONOR2:DONOR2 + len(c3)] = c3
    print(f"P3d cave3: {len(c3)} bytes at 0x{DONOR2:x}")
    for name, blk, cava in (("P3d game", GAME_BLK, DONOR2 + 0x20),
                            ("P3d auth", AUTH_BLK, DONOR2 + 0x60)):
        delta = (cava - blk) // 4
        insn = 0x14000000 | (delta & 0x3FFFFFF)
        old = struct.unpack_from("<I", data, blk)[0]
        struct.pack_into("<I", data, blk, insn)
        print(f"{name} 0x{blk:x}: {old:08x} -> {insn:08x}")

    # P3e save-server caves (DONOR3) + builder/handler hooks
    assert data[DONOR3:DONOR3 + 8] == b"@" * 8, bytes(data[DONOR3:DONOR3 + 8])
    c4 = build_cave4()
    data[DONOR3:DONOR3 + len(c4)] = c4
    print(f"P3e cave4: {len(c4)} bytes at 0x{DONOR3:x}")
    for name, fn, cava in (("P3e build-hook", FETCH_BLD, D3_A),
                           ("P3e handler-hook", HANDLER, D3_B)):
        delta = (cava - fn) // 4
        insn = 0x14000000 | (delta & 0x3FFFFFF)
        old = struct.unpack_from("<I", data, fn)[0]
        struct.pack_into("<I", data, fn, insn)
        print(f"{name} 0x{fn:x}: {old:08x} -> {insn:08x}")

    print("file size unchanged:", len(data))
    os.makedirs(os.path.dirname(DST), exist_ok=True)
    open(DST, "wb").write(data)
    print("written:", DST)


if __name__ == "__main__":
    main()
