"""Repack pipeline v2: replace files inside apk_decoded/root/ then rebuild via APKEditor.

Replacements (edit REPS to change):
  root/lib/arm64-v8a/libcocos2dcpp.so  <- patched_lib/arm64-v8a/libcocos2dcpp.so
  root/assets/songs/songlist           <- songlist_modified (byte-different, same semantics; check-trigger test)
"""
import os
import shutil
import subprocess
import sys

WORK = r"F:\Arcaea crack"
JAVA = r"C:\Program Files\Java\jdk-17\bin\java.exe"
APKEDITOR = os.path.join(WORK, "tools", "APKEditor.jar")
DECODED = os.path.join(WORK, "apk_decoded")
OUT_APK = os.path.join(WORK, "work_unsigned.apk")
OUT_ALIGNED = os.path.join(WORK, "work_aligned.apk")
OUT_SIGNED = os.path.join(WORK, "ArcaeaShell.apk")
ZIPALIGN = os.path.join(WORK, "tools", "bt", "android-14", "zipalign.exe")
APKSIGNER = os.path.join(WORK, "tools", "bt", "android-14", "lib", "apksigner.jar")
KS = os.path.join(WORK, "tools", "arc.jks")

REPS = {
    "lib/arm64-v8a/libcocos2dcpp.so": os.path.join(WORK, "patched_lib", "arm64-v8a", "libcocos2dcpp.so"),
    "assets/songs/songlist": os.path.join(WORK, "songlist_modified"),
}


def main():
    root = os.path.join(DECODED, "root")
    for rel, src in REPS.items():
        dst = os.path.join(root, rel)
        assert os.path.exists(src), f"missing source {src}"
        # keep a pristine backup of the decoded file once
        bak = dst + ".orig"
        if not os.path.exists(bak) and os.path.exists(dst):
            shutil.copy2(dst, bak)
            print(f"backup {rel} -> {os.path.basename(bak)}")
        shutil.copy2(src, dst)
        print(f"replace {rel} ({os.path.getsize(src)} bytes)")

    print("APKEditor build ...")
    for p in (OUT_APK, OUT_ALIGNED, OUT_SIGNED):
        if os.path.exists(p):
            os.remove(p)
    r = subprocess.run([JAVA, "-Xmx6g", "-jar", APKEDITOR, "b", "-i", DECODED, "-o", OUT_APK],
                       capture_output=True, text=True)
    print(r.stdout[-2000:], r.stderr[-2000:])
    if not os.path.exists(OUT_APK):
        print("build failed"); sys.exit(1)

    print("zipalign ...")
    r = subprocess.run([ZIPALIGN, "-f", "-p", "4", OUT_APK, OUT_ALIGNED], capture_output=True, text=True)
    print(r.stdout, r.stderr)
    if not os.path.exists(OUT_ALIGNED):
        print("zipalign failed"); sys.exit(1)

    print("apksigner sign ...")
    r = subprocess.run([JAVA, "-jar", APKSIGNER, "sign",
                        "--ks", KS, "--ks-key-alias", "arc",
                        "--ks-pass", "pass:arc123456", "--key-pass", "pass:arc123456",
                        "--out", OUT_SIGNED, OUT_ALIGNED], capture_output=True, text=True)
    print(r.stdout, r.stderr)
    r = subprocess.run([JAVA, "-jar", APKSIGNER, "verify", "--print-certs", OUT_SIGNED],
                       capture_output=True, text=True)
    print(r.stdout[:800], r.stderr[:800])
    if os.path.exists(OUT_SIGNED) and os.path.getsize(OUT_SIGNED) > 2_000_000_000:
        for p in (OUT_APK, OUT_ALIGNED):
            if os.path.exists(p):
                os.remove(p)
                print("cleaned:", p)
    print("final:", OUT_SIGNED, os.path.getsize(OUT_SIGNED), "bytes")


if __name__ == "__main__":
    main()
