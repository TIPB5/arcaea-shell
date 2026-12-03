"""E2E v2: install (fresh), launch with retry, screenshot-ready state, then manual/UI login test."""
import subprocess
import sys
import time

ADB = r"C:\leidian\LDPlayer9\adb.exe"
APK = r"F:\Arcaea crack\ArcaeaShell.apk"


def sh(*a, timeout=900):
    r = subprocess.run([ADB] + list(a), capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace")
    return (r.stdout or "") + (r.stderr or "")


def alive():
    return "moe.low.arc" in sh("shell", "ps")


def main():
    print("[1] fresh uninstall + push + install")
    print("   ", sh("shell", "pm", "uninstall", "moe.low.arc").strip())
    print("   ", sh("push", APK, "/data/local/tmp/arc.apk").strip().splitlines()[-1])
    out = sh("shell", "pm", "install", "-r", "-g", "/data/local/tmp/arc.apk")
    print("   ", out.strip())
    if "Success" not in out:
        return print("INSTALL FAILED")

    sh("shell", "mkdir", "-p", "/sdcard/ArcaeaData")
    sh("push", r"F:\Arcaea crack\server.txt", "/sdcard/ArcaeaData/server.txt")

    for attempt in (1, 2, 3):
        print(f"[2] launch attempt {attempt}")
        sh("logcat", "-c")
        sh("shell", "am", "force-stop", "moe.low.arc")
        time.sleep(2)
        sh("shell", "am", "start", "-n", "moe.low.arc/low.moe.AppActivity")
        time.sleep(25)
        a = alive()
        crash = sh("logcat", "-b", "crash", "-d", timeout=60)
        print(f"    alive={a}  crash_lines={len(crash.splitlines())}")
        if a and len(crash.splitlines()) < 5:
            print("    -> STABLE, ready for UI test")
            break
        print("    crash tail:", crash[-300:].replace("\n", " | "))

    print("[3] final state: process alive =", alive())
    print("READY FOR MANUAL LOGIN UI TEST")


if __name__ == "__main__":
    main()
