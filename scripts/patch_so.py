"""Binary patcher v3 for libcocos2dcpp.so (arm64) — plan B: host constant rewrite.

Patches:
  P1  0x847a28  hash-check exit(0) -> B cleanup   (songlist/packlist/unlocks freedom)
  P3  rewrite the two SSO host constants:
        0x59f1d0  "(arcapi-v4.lowiro.com"   -> "@arcaea.tipb5.top"   (size 20->16 chars)
        0x57199f  "$auth-v2.lowiro.com"     -> "@arcaea.tipb5.top"
      (first byte is the libc++ SSO size byte = len*2; '@'=0x40 -> 32 = 16*2)
      These constants are copied into the request config as host keys, so
      host / SNI / cert verification / pin-map lookup all follow to the new host.
"""
import os
import struct

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SRC = r"F:\Arcaea crack\apk_extracted\lib\arm64-v8a\libcocos2dcpp.so"
DST = r"F:\Arcaea crack\patched_lib\arm64-v8a\libcocos2dcpp.so"

# host strings must keep EXACT original length (SSO size byte is baked at compile time)
HOST_GAME = b"arcaea-api.tipb5.top"   # 20 chars, replaces "arcapi-v4.lowiro.com"
HOST_AUTH = b"arc-auth.tipb5.top"     # 18 chars, replaces "auth-v2.lowiro.com"

PATCHES = [
    # P1: hash check exit(0) -> B normal cleanup
    (0x847A28, bytes.fromhex("b6b24a94"), bytes.fromhex("8fffff17"),
     "hash-check exit(0) -> B cleanup 0x847864"),
]


def main():
    data = bytearray(open(SRC, "rb").read())
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    def dis(va, n=2):
        return "; ".join(f"{i.mnemonic} {i.op_str}" for i in md.disasm(bytes(data[va:va + 4 * n]), va))

    for va, expect, new, comment in PATCHES:
        cur = bytes(data[va:va + 4])
        assert cur == expect, f"0x{va:x}: expected {expect.hex()} found {cur.hex()}"
        data[va:va + 4] = new
        print(f"P1  0x{va:x}: {cur.hex()} -> {new.hex()}  ({dis(va)})")

    # P3: host constants (pure C strings, exact same length as originals)
    for va, new, orig in (
        (0x59F1D1, HOST_GAME, b"arcapi-v4.lowiro.com"),
        (0x5719A0, HOST_AUTH, b"auth-v2.lowiro.com"),
    ):
        assert len(new) == len(orig), f"length mismatch {new} vs {orig}"
        cur = bytes(data[va:va + len(orig)])
        assert cur == orig, f"0x{va:x}: expected {orig!r} found {cur[:20]!r}"
        data[va:va + len(new)] = new
        print(f"P3  0x{va:x}: {orig.decode()} -> {new.decode()}")

    os.makedirs(os.path.dirname(DST), exist_ok=True)
    open(DST, "wb").write(data)
    print(f"written: {DST} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
