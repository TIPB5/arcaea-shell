"""Generate an ArcaeaData acceptance-test pack from the user's own extraction.

Produces: test_arcaeadata/songs/songlist  (the original songlist with the first
song's title changed to ARCAEADATA-OK). Copy the `test_arcaeadata` folder to
/sdcard/ArcaeaData/ on the device; if the in-game song list shows the title
"ARCAEADATA-OK", the P5a content override is verified. Delete the folder to
revert (missing files fall back to APK contents).
"""
import json
import os
import shutil

SRC = r"F:\Arcaea crack\apk_extracted\assets\songs\songlist"
OUT = r"F:\Arcaea crack\test_arcaeadata\songs"

os.makedirs(OUT, exist_ok=True)
data = json.load(open(SRC, encoding="utf-8"))
songs = data.get("songs", data)
first = songs[0]
old = first.get("title_localized", {}).get("en", first.get("id"))
if isinstance(first.get("title_localized"), dict):
    first["title_localized"]["en"] = "ARCAEADATA-OK"
elif isinstance(first.get("title_localized"), str):
    first["title_localized"] = "ARCAEADATA-OK"
else:
    first["title_en"] = "ARCAEADATA-OK"
json.dump(data, open(os.path.join(OUT, "songlist"), "w", encoding="utf-8"), ensure_ascii=False)
print(f"first song: {old!r} -> 'ARCAEADATA-OK'")
print(f"generated: {os.path.join(OUT, 'songlist')} ({os.path.getsize(os.path.join(OUT, 'songlist'))} bytes)")
print("deploy: adb push test_arcaeadata /sdcard/ArcaeaData/   (merge; then launch game)")
print("revert: adb shell rm -rf /sdcard/ArcaeaData/songs/songlist")
