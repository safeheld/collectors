"""plantown-v1: who owns the world's power stations, steel, cement, aluminium, chemical, paper and refinery plants, mines, oil and gas fields and aircraft, link by link up to the top, with percentages. Source: Climate TRACE, emissions inventory with
ownership (its terms: Creative Commons Attribution 4.0, https://climatetrace.org/terms), sector files read without an account. Not a company register: a research coalition's work, much of it from Global Energy Monitor. Each record says so and stays
`unresolved` until a register confirms it, unless the file gives its LEI.
Links: owner -> owned company with the stated share (over 50% "controls", else "holds_shares"); chains are cut into their single steps, and a step whose share is not given keeps none. The plants themselves are listed on the company that holds them, not as companies.
Left out: "unknown", "natural person(s)", "member/employee owned" and small shareholders in a lump. The file names no private person. Prints counts only.   Usage: build_plantown.py [test] [folder with the *_ownership_*.csv files]"""
import os, sys, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from foreign import bid as foreign_bid
import glob, pycountry, shutil, zipfile
B = "https://downloads.climatetrace.org/latest/sector_packages/co2e_100yr/"; ISO = {c.alpha_3: c.alpha_2 for c in pycountry.countries}; ISO["XKX"] = "XK"; st = collections.Counter(); D = ARGS[0] if ARGS else "/tmp/plantown"
if not ARGS:
    shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
    for s in ("power", "manufacturing", "fossil_fuel_operations", "mineral_extraction", "transportation"):
        curl(f"{B}{s}.zip", 3600, "/tmp/plantown.zip"); z = zipfile.ZipFile("/tmp/plantown.zip")
        for n in z.namelist():
            if "_ownership_" in n and n.endswith(".csv"): open(os.path.join(D, os.path.basename(n)), "wb").write(z.read(n))
        os.remove("/tmp/plantown.zip")
F = sorted(glob.glob(os.path.join(D, "*_ownership_*.csv"))); print("files", len(F), flush=True)
if len(F) < 12: raise SystemExit("ownership files are missing: nothing written")
ver = re.search(r"_(v\d+_\d+_\d+)\.csv", F[0]).group(1).replace("_", "."); ev = {"src": "climate-trace-ownership", "version": ver, "seen": DAY, "url": "https://climatetrace.org/data"}
VAGUE = re.compile(r"^(unknown.*|natural persons?.*|natural person\(s\)|member/employee owned|small shareholders?.*|other(s| shareholders?)?|not (found|applicable|available).*|public|free float|n/a|none|various.*|undisclosed.*|treasury shares?)$", re.I)
key = lambda n: " ".join(norm(n)); INFO, STEP, PLANT = {}, {}, collections.defaultdict(dict)
def name(x): return clean(re.sub(r"\s*\[[\d.]+%\]\s*$", "", x)).strip(" ,")
def share(x): m = re.search(r"\[([\d.]+)%\]\s*$", x); v = float(m.group(1)) if m else None; return v if v and v <= 100 else None
for f in F:
    for r in csv.DictReader(open(f, encoding="utf-8-sig", errors="replace")):
        st["rows"] += 1; pn = name(r["parent_name"]); k = key(pn)
        if k and not VAGUE.match(pn):
            i = INFO.setdefault(k, {}); c = ISO.get(r["parent_registration_country"]) or ISO.get(r["parent_headquarter_country"]); i["n"] = pn; i["c"] = i.get("c") or c; i["state"] = i.get("state") or r["parent_entity_type"] in ("state", "state body")
            if re.fullmatch(r"[A-Z0-9]{18}\d\d", r["parent_lei"] or ""): i["lei"] = r["parent_lei"]
        P = [x for x in r["ownership_path"].split(" -> ") if x.strip()]; own = P[:-1] if len(P) > 1 else P   # the last step is the plant itself
        for a, b in zip(own, own[1:]):
            x, y = name(a), name(b)
            if VAGUE.match(x) or VAGUE.match(y) or not key(x) or not key(y) or key(x) == key(y): st["steps with an unnamed holder"] += 1; continue
            INFO.setdefault(key(x), {}).setdefault("n", x); INFO.setdefault(key(y), {}).setdefault("n", y); STEP[(key(x), key(y))] = share(b) or STEP.get((key(x), key(y)))
        h = name(r["immediate_source_owner"])
        if h and key(h) and not VAGUE.match(h):
            i = INFO.setdefault(key(h), {}); i.setdefault("n", h); q = share(P[-1]) if len(P) > 1 else None; PLANT[key(h)][clean(r["source_name"])] = (r["source_subsector"].replace("-", " "), ISO.get(r["iso3_country"]), q)
W = writer("plantown-v1"); BID = {}
for k, i in INFO.items():
    c, lei = i.get("c"), i.get("lei"); b = company_bid("LEI", lei) if lei else foreign_bid(c, None, i["n"])[0]; BID[k] = b; p = PLANT.get(k, {}); lands = sorted({x[1] for x in p.values() if x[1]})
    W.put("entities", b, no({"bid": b, "kind": "company", "name": i["n"], "ids": [f"LEI:{lei}"] if lei else None, "country": c, "state_body": True if i.get("state") else None, "identity": None if lei else "unresolved", "plants": [no({"name": n, "what": x[0].capitalize(), "country": x[1], "share_pct": x[2]}) for n, x in sorted(p.items())[:25]] or None,
        "plants_count": len(p) or None, "plants_in": lands[:20] or None, "ev": ev})); st["owners and companies"] += 1; st["with a plant"] += bool(p); st["country known"] += bool(c); st["with an LEI"] += bool(lei); st["state owners"] += bool(i.get("state")); st["Chinese"] += c == "CN" or not c and lands == ["CN"]
    if lei: W.put("ids", b, {"id": f"LEI:{lei}", "bid": b, "method": "official_id"})
for (a, b), p in STEP.items():
    if BID[a] == BID[b]: continue
    big = p is not None and p > 50
    link(W, {"from": BID[a], "to": BID[b], "type": "controls" if big else "holds_shares", "role": "Shareholder", "share_pct": p if big else None, "pct": None if big else p, "status": "active", "basis": "source_states", "conf": 0.75 if INFO[a].get("c") and INFO[b].get("c") else 0.6, "method": "country+name" if INFO[a].get("c") and INFO[b].get("c") else "name", "ev": ev}); st["ownership links"] += 1; st["with a percentage"] += p is not None; st["over 50%"] += big
if not TEST and (st["ownership links"] < 12_000 or st["owners and companies"] < 15_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close({**dict(st), "version": ver})
