"""Deploy ArcaeaShell.apk to LDPlayer and launch + capture logs."""
import subprocess
import sys
import time

ADB = r"C:\leidian\LDPlayer9\adb.exe"
APK = r"F:\Arcaea crack\ArcaeaShell.apk"
PKG = "moe.low.arc"
ACT = "moe.low.arc/low.moe.AppActivity"


def sh(*args, timeout=300):
    r = subprocess.run([ADB] + list(args), capture_output=True, text=True, timeout=timeout)
    return r.stdout + r.stderr


def main():
    print(sh("logcat", "-c"))
    print(sh("push", APK, "/data/local/tmp/arc.apk", timeout=900).strip().splitlines()[-1])
    out = sh("shell", "pm", "install", "-r", "-g", "/data/local/tmp/arc.apk", timeout=900)
    print(out.strip())
    if "Success" not in out:
        print("INSTALL FAILED"); sys.exit(1)
    sh("shell", "rm", "-f", "/data/local/tmp/arc.apk")

    print("launching...")
    print(sh("shell", "am", "start", "-n", ACT).strip())
    for i in range(6):
        time.sleep(10)
        ps = sh("shell", "ps")
        alive = PKG in ps
        print(f"[{(i+1)*10}s] process alive: {alive}")
        if not alive:
            break

    print("\n--- crash buffer ---")
    print(sh("logcat", "-b", "crash", "-d", timeout=60)[-3000:])
    print("\n--- game log tail ---")
    log = sh("logcat", "-d", timeout=60)
    lines = [l for l in log.splitlines() if "low.arc" in l or "libc" in l or "FATAL" in l]
    print("\n".join(lines[-40:]))


if __name__ == "__main__":
    main()
