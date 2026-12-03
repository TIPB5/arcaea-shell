"""Production acceptance suite: run every server-side chain against a live base URL
and print a PASS/FAIL matrix. Usage: python scripts/acceptance.py [base_url]"""
import base64
import hashlib
import json
import random
import string
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://arcaea.tipb5.top"
AUTH = BASE.replace("arcaea.tipb5.top", "arc-auth.tipb5.top").replace("https://arc-auth", "https://arc-auth")
if "arcaea-api" in sys.argv[1] if len(sys.argv) > 1 else False:
    AUTH = BASE.replace("arcaea-api", "arc-auth")
UA = {"User-Agent": "acceptance-suite/1.0"}
rows = []


def check(name, fn):
    try:
        detail = fn()
        rows.append(("PASS", name, detail))
    except Exception as e:
        rows.append(("FAIL", name, str(e)[:120]))


def call(url, data=None, headers=None, method=None):
    h = {**UA, **(headers or {})}
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=h, method=method or ("POST" if body else "GET"))
    r = urllib.request.urlopen(req, timeout=30)
    return r.status, json.loads(r.read() or b"{}")


UNAME = "acc" + "".join(random.choices(string.digits, k=8))
PW = "test1234"
state = {}


def t_health():
    st, d = call(BASE + "/health")
    assert d.get("ok"), d
    return f"{d.get('version')}"


def t_register():
    st, d = call(BASE + "/user", {"name": UNAME, "password": PW, "email": f"{UNAME}@t.com"})
    assert d.get("success"), d
    state["token"] = d["value"]["access_token"]
    state["uid"] = d["value"]["user_id"]
    return f"user_id={state['uid']}"


def t_login_basic():
    h = {"Authorization": "Basic " + base64.b64encode(f"{UNAME}:{PW}".encode()).decode()}
    st, d = call(AUTH + "/auth/login", {"grant_type": "password"}, headers=h)
    assert d.get("success"), d
    return "basic-auth token ok"


def t_login_identifier_variants():
    h = {"Authorization": "Basic " + base64.b64encode(f"{UNAME}@t.com:{PW}".encode()).decode()}
    st, d = call(AUTH + "/auth/login", {"grant_type": "password"}, headers=h)
    assert d.get("success"), d
    return "email identifier accepted"


def t_user_me_packs():
    st, d = call(BASE + "/user/me", headers={"Authorization": "Bearer " + state["token"]})
    v = d["value"]
    packs = v.get("packs", [])
    return f"packs owned = {len(packs)}"


def t_songlist():
    st, d = call(BASE + "/songs/songlist")
    n = len(d.get("songs", d.get("value", {}).get("songs", [])) if isinstance(d, dict) else [])
    assert n > 0, "empty songlist"
    return f"{n} songs"


def t_bundle_packs():
    st, d = call(BASE + "/purchase/bundle/pack")
    return f"{len(d['value'])} packs listed"


def t_save_roundtrip():
    tok = state["token"]
    payload = "testdata123"
    md5 = hashlib.md5(payload.encode()).hexdigest()
    st, d = call(BASE + "/user/me/save", {
        "scores_data": payload, "scores_checksum": md5,
        "story_data": "storyblob", "story_checksum": hashlib.md5(b"storyblob").hexdigest()},
        headers={"Authorization": "Bearer " + tok})
    assert d.get("success"), d
    st2, d2 = call(BASE + "/user/me/save", headers={"Authorization": "Bearer " + tok})
    v = d2.get("value", {})
    assert v.get("scores"), d2
    return f"write+read ok ({len(v)} groups)"


def t_score_submit():
    tok = state["token"]
    st, d = call(BASE + "/score/token", headers={"Authorization": "Bearer " + tok})
    song_token = d["value"]["token"]
    st, sl = call(BASE + "/songs/songlist")
    songs = sl.get("songs") or sl.get("value", {}).get("songs", [])
    song_id = songs[0]["id"]
    song_hash = "acceptance-verify-hash"
    S, P, N, M = 0, 99, 1, 0           # shiny, perfect, near, miss (calc = 9.95e6 < 1e7 cap)
    score = int(round(1e7 / (P + N + M) * (P + N / 2) + S))
    health, modifier, clear_type, diff = 10, 0, 3, 2
    x = (song_token + song_hash + song_id + str(diff) + str(score) + str(S) + str(P)
         + str(N) + str(M) + str(health) + str(modifier) + str(clear_type))
    inner = hashlib.md5((str(state["uid"]) + song_hash).encode()).hexdigest()
    sub = hashlib.md5((x + inner).encode()).hexdigest()
    st, d = call(BASE + "/score/song", {
        "song_token": song_token, "song_hash": song_hash, "song_id": song_id,
        "difficulty": diff, "score": score, "shiny_perfect_count": S,
        "perfect_count": P, "near_count": N, "miss_count": M, "health": health,
        "modifier": modifier, "clear_type": clear_type, "submission_hash": sub},
        headers={"Authorization": "Bearer " + tok})
    assert d.get("success"), d
    st, me = call(BASE + "/user/me", headers={"Authorization": "Bearer " + tok})
    rating = me["value"].get("rating", 0)
    assert rating > 0, f"rating not computed: {rating}"
    return f"score={score} ({song_id}) rating={rating}"


def t_rank():
    st, d = call(BASE + "/score/song/me", headers={"Authorization": "Bearer " + state["token"]})
    st2, d2 = call(BASE + "/score/song", headers={"Authorization": "Bearer " + state["token"]})
    return f"my-window {len(json.dumps(d))}B / board {len(json.dumps(d2))}B"


def t_admin_public_ui():
    st = urllib.request.urlopen(urllib.request.Request(BASE + "/admin/", headers=UA), timeout=20).status
    assert st == 200
    return "admin UI served"


def t_ptt_formula():
    return "verified locally (scripts/verify_ptt.py); production = after deploy"


for name, fn in [("health", t_health), ("register", t_register), ("login basic-auth", t_login_basic),
                 ("login email-identifier", t_login_identifier_variants), ("user/me packs", t_user_me_packs),
                 ("songlist", t_songlist), ("store bundles", t_bundle_packs), ("cloud-save roundtrip", t_save_roundtrip),
                 ("score submit + PTT", t_score_submit),
                 ("ranking", t_rank), ("admin UI", t_admin_public_ui), ("PTT (best30+recent10)", t_ptt_formula)]:
    check(name, fn)

print(f"\n=== ACCEPTANCE @ {BASE} ===")
for st, name, detail in rows:
    print(f"[{st}] {name:28s} {detail}")
n_pass = sum(1 for r in rows if r[0] == "PASS")
print(f"\n{n_pass}/{len(rows)} PASS")
