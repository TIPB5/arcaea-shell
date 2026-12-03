import struct

data = open(r"F:\Arcaea crack\apk_extracted\lib\armeabi-v7a\libcocos2dcpp.so", "rb").read()
e_shoff = struct.unpack_from("<I", data, 32)[0]
e_shentsize = struct.unpack_from("<H", data, 46)[0]
e_shnum = struct.unpack_from("<H", data, 48)[0]
e_shstrndx = struct.unpack_from("<H", data, 50)[0]
print(f"shoff={e_shoff:#x} shentsize={e_shentsize} shnum={e_shnum} shstrndx={e_shstrndx}")


def sh(i):
    o = e_shoff + i * e_shentsize
    return struct.unpack_from("<IIIIIIIIII", data, o)


shstr = sh(e_shstrndx)[4]
print("shstr section off:", hex(shstr))
for i in range(e_shnum):
    t = sh(i)
    nm = data[shstr + t[0]:data.index(b"\x00", shstr + t[0])].decode()
    print(f"{i:3d} {nm:20s} type={t[1]:#x} addr={t[3]:#x} off={t[4]:#x} size={t[5]:#x}")
