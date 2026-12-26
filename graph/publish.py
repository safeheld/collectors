"""Makes one finished version of the serving files live. Older versions are kept (see the end of this file). Usage: publish.py [hold]   (VER = the version, by default this run)"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
VER = os.environ.get("VER") or os.environ["GITHUB_RUN_ID"]; M = [json.loads(store.get(f"src/serve/pack/{VER}/meta.{n}.json") or b"null") for n in range(8)]
if not all(M) or len({tuple(m["builds"]) for m in M}) != 1: raise SystemExit(f"version {VER} is not complete: {[bool(m) for m in M]}")
have = {k.split(f"src/serve/pack/{VER}/")[1] for k, _ in store.ls(f"src/serve/pack/{VER}/")}; want = {f"{d}/{i:02x}" for d in ("entities4", "links4", "cards") for i in range(256)} | {f"ids.{n}/{x}" for n in range(8) if M[n].get("aliases", 1000) >= 1000 for x in "0123456789abcdef"}
# one list of where every company's record and links start: 65,536 pairs (first byte, length) for the records, then as many for the links. Written only when every part of both passes has finished
if all(f"where.e.{n}" in have and f"where.l.{n}" in have and f"cards-on-links.{n}.json" in have for n in range(8)):
    import struct; b = bytearray(65536 * 16)
    for q, x in ((0, "e"), (1, "l")):
        for n in range(8):
            for k, at, ln in struct.iter_unpack("<HII", store.get(f"src/serve/pack/{VER}/where.{x}.{n}")): struct.pack_into("<II", b, (q * 65536 + k) * 8, at, ln)
    store.put(f"src/serve/pack/{VER}/where", bytes(b)); have.add("where"); print("list of places written", flush=True)
gap = sorted(want - have); print("version", VER, "files saved", len(have), "pieces inside", sum(m["pieces"] for m in M), "missing", gap[:6], len(gap), flush=True)
if gap or sum(k.startswith("names.") for k in have) < 1900: raise SystemExit("not made live: files are missing")
if "hold" in sys.argv: print("built, not made live"); sys.exit()
# A night's version is made live by itself, so it is first held against the one in use: every build that is served today must be in it, and it may not be smaller by more than half a per cent. SMALLER_IS_RIGHT=1 for the day something is taken out on purpose
now = (json.loads(store.get("src/serve/pack.json") or b"{}") or {}).get("ver"); L = [json.loads(store.get(f"src/serve/pack/{now}/meta.{n}.json") or b"null") for n in range(8)] if now and now != VER else []
if L and all(L) and not os.environ.get("SMALLER_IS_RIGHT"):
    lost = sorted(set(L[0]["builds"]) - set(M[0]["builds"])); less = [k for k in ("pieces", "aliases", "files") if sum(m.get(k, 0) for m in M) < .995 * sum(m.get(k, 0) for m in L)]; big = [n for n in range(8) if M[n].get("aliases", 0) < .98 * L[n].get("aliases", 0)]
    print("against the version in use", now, {k: (sum(m.get(k, 0) for m in L), sum(m.get(k, 0) for m in M)) for k in ("pieces", "aliases", "files")}, "new builds", len(set(M[0]["builds"]) - set(L[0]["builds"])), flush=True)
    if lost or less or big: raise SystemExit(f"not made live: smaller than the version in use. builds gone {lost}, smaller {less}, parts {big}")
old = json.loads(store.get("src/serve/pack.json") or b"{}"); prev = old.get("ver") if old.get("ver") != VER else old.get("prev")
N0 = json.loads(store.get(f"src/serve/pack/{VER}/names-merged.0.json") or b"null") if f"names-merged.0.json" in have else None; one = bool(N0) and 1 <= N0["jobs"] <= 64 and all(f"names-merged.{n}.json" in have for n in range(N0["jobs"])) and sum(k.startswith("names/") for k in have) >= 2000   # the name index in one set of files: every part of serve_names_merge.py finished
store.put("src/serve/pack.json", json.dumps({"ver": VER, "prev": prev, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **({"where": True} if "where" in have else {}), **({"names_merged": True} if one else {}), **({"ids_merged": True} if one and N0.get("ids") is True and all((json.loads(store.get(f"src/serve/pack/{VER}/names-merged.{n}.json") or b"{}")).get("ids") is True for n in range(N0["jobs"])) else {})}).encode())
for n, m in enumerate(M): store.put(f"src/serve/meta4.{n}.json", json.dumps(m).encode())
print("live", VER, "before", prev, flush=True)
# Older versions. NOTHING is removed unless KEEP_RULE=monthly is set, and that is set only once Harry has agreed the rule (no stored file is deleted without his word).
# Under that rule a version stays if it is the live one, the one before it, the first built in its calendar month, or carries no date; the others are removed.
vers = sorted({k.split("src/serve/pack/")[1].split("/")[0] for k, _ in store.ls("src/serve/pack/")}); built = {v: (json.loads(store.get(f"src/serve/pack/{v}/meta.0.json") or b"{}").get("built") or "") for v in vers}; first = {}
for v in sorted(vers, key=lambda v: (built[v] or "9", v)):
    if built[v]: first.setdefault(built[v][:7], v)
for v in vers:
    if v in (VER, prev): continue
    if os.environ.get("KEEP_RULE") == "monthly" and built[v] and v not in first.values(): print("removed old version", v, "built", built[v][:10], "files", store.drop(v), flush=True)
    else: print("older version kept", v, "built", built[v][:10] or "date not known", "(the first of its month)" if v in first.values() else "", flush=True)
