"""Makes one finished version of the serving files live, then removes versions older than the one before it. Usage: publish.py [hold]   (VER = the version, by default this run)"""
import json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__)); from core import *
VER = os.environ.get("VER") or os.environ["GITHUB_RUN_ID"]; M = [json.loads(store.get(f"src/serve/pack/{VER}/meta.{n}.json") or b"null") for n in range(8)]
if not all(M) or len({tuple(m["builds"]) for m in M}) != 1: raise SystemExit(f"version {VER} is not complete: {[bool(m) for m in M]}")
have = {k.split(f"src/serve/pack/{VER}/")[1] for k, _ in store.ls(f"src/serve/pack/{VER}/")}; want = {f"{d}/{i:02x}" for d in ("entities4", "links4", "cards") for i in range(256)} | {f"ids.{n}/{x}" for n in range(8) for x in "0123456789abcdef"}
gap = sorted(want - have); print("version", VER, "files saved", len(have), "pieces inside", sum(m["pieces"] for m in M), "missing", gap[:6], len(gap), flush=True)
if gap or sum(k.startswith("names.") for k in have) < 1900: raise SystemExit("not made live: files are missing")
if "hold" in sys.argv: print("built, not made live"); sys.exit()
old = json.loads(store.get("src/serve/pack.json") or b"{}"); prev = old.get("ver") if old.get("ver") != VER else old.get("prev")
store.put("src/serve/pack.json", json.dumps({"ver": VER, "prev": prev, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
for n, m in enumerate(M): store.put(f"src/serve/meta4.{n}.json", json.dumps(m).encode())
print("live", VER, "before", prev, flush=True)
for v in sorted({k.split("src/serve/pack/")[1].split("/")[0] for k, _ in store.ls("src/serve/pack/")} - {VER, prev}):
    n = 0
    while True:
        r = json.load(urllib.request.urlopen(urllib.request.Request(f"{store.STORE}/gh/drop?v={v}", method="POST", headers={"Authorization": "Bearer " + store.token(), "User-Agent": "curl/8.5.0"}), timeout=300)); n += r["removed"]
        if not r["more"]: break
    print("removed old version", v, "files", n, flush=True)
