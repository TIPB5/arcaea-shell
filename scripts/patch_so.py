"""Apply binary patches to libcocos2dcpp.so (arm64).

Patch list format: (va, expected_bytes_hex, new_bytes_hex, comment)
Each patch verifies the original bytes before writing.
"""
import os
import struct
import sys

SRC = r"F:\Arcaea crack\apk_extracted\lib\arm64-v8a\libcocos2dcpp.so"
DST = r"F:\Arcaea crack\patched_lib\arm64-v8a\libcocos2dcpp.so"

NOP = "1f2003d5"  # AArch64 NOP

PATCHES = [
    # 1) sub_847384: songlist/packlist/unlocks hash check -> exit(0)
    #    DO NOT nop: the exit() is followed by bl __stack_chk_fail (cold block);
    #    falling through aborts with "stack corruption". Branch to the normal
    #    cleanup path (0x847864) instead:  B 0x847864 = 0x17FFFF8F
    (0x847a28, "b6b24a94", "8fffff17", "exit(0) -> B success-path cleanup 0x847864"),
]


def main():
    data = bytearray(open(SRC, "rb").read())
    for va, expect, new, comment in PATCHES:
        cur = data[va:va + 4]
        if expect is not None:
            assert cur.hex() == expect, f"0x{va:x}: expected {expect}, found {cur.hex()}"
        # sanity: must be a BL (0b100101 top6) before we nop it
        w = struct.unpack_from("<I", data, va)[0]
        if (w >> 26) != 0b100101:
            print(f"WARN 0x{va:x}: not a BL ({w:08x}) — patching anyway")
        print(f"patch 0x{va:x}: {cur.hex()} -> {new}  ({comment})")
        data[va:va + 4] = bytes.fromhex(new)

    # verify: re-disassemble patched sites
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for va, _, _, comment in PATCHES:
        for i in md.disasm(bytes(data[va:va + 4]), va):
            print(f"  verify 0x{va:x}: {i.mnemonic} {i.op_str}   [{comment}]")

    os.makedirs(os.path.dirname(DST), exist_ok=True)
    open(DST, "wb").write(data)
    print(f"written: {DST} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
