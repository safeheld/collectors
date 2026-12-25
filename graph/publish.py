"""Makes one finished version of the serving files live, then removes versions older than the one before it. Usage: publish.py [hold]   (VER = the version, by default this run)"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
VER = os.environ.get("VER") or os.environ["GITHUB_RUN_ID"]; M = [json.loads(store.get(f"src/serve/pack/{VER}/meta.{n}.json") or b"null") for n in range(8)]
if not all(M) or len({tuple(m["builds"]) for m in M}) != 1: raise SystemExit(f"version {VER} is not complete: {[bool(m) for m in M]}")
have = {k.split(f"src/serve/pack/{VER}/")[1] for k, _ in store.ls(f"src/serve/pack/{VER}/")}; want = {f"{d}/{i:02x}" for d in ("entities4", "links4", "cards") for i in range(256)} | {f"ids.{n}/{x}" for n in range(8) if M[n].get("aliases", 1000) >= 1000 for x in "0123456789abcdef"}
gap = sorted(want - have); print("version", VER, "files saved", len(have), "pieces inside", sum(m["pieces"] for m in M), "missing", gap[:6], len(gap), flush=True)
if gap or sum(k.startswith("names.") for k in have) < 1900: raise SystemExit("not made live: files are missing")
if "hold" in sys.argv: print("built, not made live"); sys.exit()
old = json.loads(store.get("src/serve/pack.json") or b"{}"); prev = old.get("ver") if old.get("ver") != VER else old.get("prev")
N0 = json.loads(store.get(f"src/serve/pack/{VER}/names-merged.0.json") or b"null") if f"names-merged.0.json" in have else None; one = bool(N0) and 1 <= N0["jobs"] <= 64 and all(f"names-merged.{n}.json" in have for n in range(N0["jobs"])) and sum(k.startswith("names/") for k in have) >= 2000   # the name index in one set of files: every part of serve_names_merge.py finished
store.put("src/serve/pack.json", json.dumps({"ver": VER, "prev": prev, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **({"names_merged": True} if one else {}), **({"ids_merged": True} if one and N0.get("ids") is True and all((json.loads(store.get(f"src/serve/pack/{VER}/names-merged.{n}.json") or b"{}")).get("ids") is True for n in range(N0["jobs"])) else {})}).encode())
for n, m in enumerate(M): store.put(f"src/serve/meta4.{n}.json", json.dumps(m).encode())
print("live", VER, "before", prev, flush=True)
for v in sorted({k.split("src/serve/pack/")[1].split("/")[0] for k, _ in store.ls("src/serve/pack/")} - {VER, prev}): print("removed old version", v, "files", store.drop(v), flush=True)
