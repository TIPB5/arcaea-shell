import zipfile, os, sys, time

APK = r"F:\Arcaea crack\arcaea_7.3.1c.apk"
OUT = r"F:\Arcaea crack\apk_extracted"

mode = sys.argv[1] if len(sys.argv) > 1 else "quick"
z = zipfile.ZipFile(APK)

if mode == "quick":
    want = [
        "lib/arm64-v8a/libcocos2dcpp.so",
        "lib/armeabi-v7a/libcocos2dcpp.so",
        "assets/songs/songlist",
        "assets/songs/packlist",
        "assets/songs/unlocks",
        "classes.dex",
        "classes2.dex",
        "AndroidManifest.xml",
        "resources.arsc",
    ]
    os.makedirs(OUT, exist_ok=True)
    for n in want:
        try:
            z.extract(n, OUT)
            print("extracted:", n)
        except KeyError:
            print("missing:", n)
    # META-INF signature info
    for n in z.namelist():
        if n.startswith("META-INF/"):
            z.extract(n, OUT)
    print("quick done")
else:
    t0 = time.time()
    z.extractall(OUT)
    print(f"full extract done in {time.time()-t0:.1f}s -> {OUT}")
