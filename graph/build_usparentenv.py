"""usparentenv-v1: what the plants of each company in the United States emit and release, added up on the company at the top as the plants themselves report it to the Environmental Protection Agency. Three files, United States government works, no key:
1 Toxics Release Inventory (latest year): pounds of toxic chemicals released to air, water and land by every plant, with its parent company and, where there is one, its foreign parent. 2 Greenhouse Gas Reporting Program: tonnes of each large emitter, with the owners and their percentages.
3 Clean Air Markets: every power station unit that burns coal, with owner and operator. Which plants a company owns is what the plant reported, not our finding. The Inventory also prints D&B numbers: never read. Releases are legal unless a penalty says otherwise (usecho-v1 holds the breaches): the record says so.
Prints counts only.   Usage: build_usparentenv.py [test] [tri.csv ghg_facilities.csv ghg_emissions.csv camd.csv]"""
import collections, csv, io, os, re, sys
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *; import foreign
E = "https://data.epa.gov/efservice/"; Y = int(DAY[:4]); st = collections.Counter(); C = {}
def newest(make, floor, back=4):   # the latest year whose file is there
    for y in range(Y - 1, Y - 1 - back, -1):
        r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "1200", "-A", UA, make(y)], capture_output=True)
        if r.returncode == 0 and len(r.stdout) > floor: return y, r.stdout
    raise SystemExit("no file: " + make(Y - 1))
if len(ARGS) == 4: T, D, F, M = ((None, open(a, "rb").read()) for a in ARGS)
else: T = newest(lambda y: f"{E}downloads/tri/mv_tri_basic_download/{y}_US/csv", 10**7); D = newest(lambda y: f"{E}PUB_DIM_FACILITY/YEAR/{y}/CSV", 10**6); F = (D[0], curl(f"{E}PUB_FACTS_SECTOR_GHG_EMISSION/YEAR/{D[0]}/CSV", 1200)); M = newest(lambda y: f"https://api.epa.gov/easey/bulk-files/facility/facility-{y}.csv", 10**5)
rows = lambda b: csv.DictReader(io.StringIO(b.decode("utf-8-sig", "replace"), newline=""))
f = lambda x: float(x) if re.fullmatch(r"-?\d+(\.\d+)?", (x or "").strip()) else 0.0
FILL = re.compile(r"^(NA|N/A|NONE|NO PARENT.*|SAME( AS .*)?|UNKNOWN|NOT APPLICABLE|SELF|PRIVATE(LY)? .*|US (DEPARTMENT|DEPT|ARMY|NAVY|AIR FORCE|GOVERNMENT).*|U ?S ?A?|STATE OF .*|(CITY|COUNTY|TOWN) OF .*|.*\bPARTNERSHIP INTERESTS?\b.*)$")
def co(nm, cc):
    nm = clean(nm).strip(" .,;"); w = " ".join(norm(nm))
    if len(w) < 3 or FILL.match(w) or len(nm) > 160: return None
    k = (cc, w); C.setdefault(k, {"n": nm, "t": None, "g": None, "c": None}); return k
def tag(k, part, new): C[k][part] = C[k][part] or new(); return C[k][part]
# 1 toxic releases
H = None; year_t = None
for r in rows(T[1]):
    if H is None:
        H = {re.sub(r"^\d+\. ", "", c): c for c in r}
        for c in ("STANDARD PARENT CO NAME", "STANDARD FOREIGN PARENT CO NAME", "TOTAL RELEASES", "UNIT OF MEASURE", "CARCINOGEN", "PFAS", "TRIFD", "5.3 - WATER", "INDUSTRY SECTOR"):
            if c not in H: raise SystemExit("the file has changed, no column " + c)
    g = lambda c: r[H[c]]; year_t = g("YEAR"); st["toxic release reports"] += 1
    if g("FEDERAL FACILITY") == "YES": st["federal sites left out"] += 1; continue
    lb = f(g("TOTAL RELEASES")) * (0.00220462 if g("UNIT OF MEASURE").lower().startswith("gram") else 1)
    for nm, cc in ((g("STANDARD PARENT CO NAME") if g("STANDARD PARENT CO NAME") not in ("", "NA") else g("PARENT CO NAME"), "US"), (g("STANDARD FOREIGN PARENT CO NAME") if g("STANDARD FOREIGN PARENT CO NAME") not in ("", "NA") else g("FOREIGN PARENT CO NAME"), None)):
        k = co(nm, cc)
        if not k: continue
        t = tag(k, "t", lambda: {"lb": 0.0, "car": 0.0, "pfas": 0.0, "water": 0.0, "s": {}, "ch": collections.Counter(), "sec": collections.Counter(), "st": set()}); t["lb"] += lb; t["car"] += lb * (g("CARCINOGEN") == "YES"); t["pfas"] += lb * (g("PFAS") == "YES"); t["water"] += f(g("5.3 - WATER")) * (g("UNIT OF MEASURE") == "Pounds"); s = t["s"].setdefault(g("TRIFD"), [clean(g("FACILITY NAME")).title(), g("ST"), 0.0]); s[2] += lb; t["ch"][g("CHEMICAL")] += lb; t["sec"][g("INDUSTRY SECTOR")] += lb; t["st"].add(g("ST"))
# 2 greenhouse gases: owners with their share
Q = collections.Counter(); year_g = None
for r in rows(F[1]): Q[r["facility_id"]] += f(r["co2e_emission"]); year_g = r["year"]
for r in rows(D[1]):
    e = Q.get(r["facility_id"], 0)
    if not e or not r["parent_company"]: st["plants without an emission or an owner"] += 1; continue
    st["greenhouse gas plants"] += 1; P = re.findall(r"([^;]+?)\s*\(([\d.]+)%\)\s*(?:;|$)", r["parent_company"]) or [(r["parent_company"], "0")]
    for nm, p in P:
        k = co(nm, "US")
        if not k: continue
        p = float(p); t = tag(k, "g", lambda: {"t": 0.0, "n": 0, "bare": 0, "top": [], "st": set()}); q = e * p / 100; t["t"] += q; t["n"] += 1; t["bare"] += not p; t["top"].append((q, clean(r["facility_name"]), r["state"], p, r["facility_id"])); t["st"].add(r["state"])
# 3 coal-fired units: owners and operators
for r in rows(M[1]):
    if not re.search(r"(?i)\bcoal|lignite", (r["Primary Fuel Type"] or "") + "|" + (r["Secondary Fuel Type"] or "")): continue
    if not re.match(r"(?i)operating", r["Operating Status"] or ""): st["coal units not running"] += 1; continue
    st["coal units running"] += 1; first = bool(re.search(r"(?i)\bcoal|lignite", r["Primary Fuel Type"] or "")); mw = sum(f(x) for x in re.findall(r"\(([\d.]+)\)", r.get("Associated Generators & Nameplate Capacity (MWe)") or ""))
    who = collections.defaultdict(set)
    for x in (r["Owner/Operator"] or "").split("|"):
        m = re.match(r"(.+?)\s*\((Owner|Operator)\)\s*$", x.strip())
        if m: who[m[1]].add(m[2].lower())
    for nm, how in who.items():
        k = co(nm, "US")
        if not k: continue
        t = tag(k, "c", lambda: {"p": {}, "y": r["Year"]}); p = t["p"].setdefault(r["Facility ID"], {"name": r["Facility Name"], "state": r["State"], "units": 0, "mw": 0.0, "as": set(), "main_fuel": False}); p["units"] += 1; p["mw"] += mw; p["as"] |= how; p["main_fuel"] |= first
W = writer("usparentenv-v1"); u = {"t": f"https://www.epa.gov/toxics-release-inventory-tri-program/tri-basic-data-files-calendar-years-1987-present", "g": "https://ghgdata.epa.gov/ghgp/main.do", "c": "https://campd.epa.gov/data/bulk-data-files"}
for (cc, w), o in C.items():
    if not (firm := is_org(o["n"])) and len(w.split()) < 2 and not (o["t"] and cc is None): st["one plain word, kept as printed"] += 1
    b = foreign.bid(cc, None, o["n"])[0]; W.put("entities", b, no({"bid": b, "kind": "company", "name": o["n"].title() if o["n"].isupper() and len(o["n"]) > 5 else o["n"], "country": cc, "identity": "unresolved", "ev": {"src": "us-epa-parents", "url": u["t" if o["t"] else "g" if o["g"] else "c"], "seen": DAY}})); st["COMPANIES"] += 1; st["of them foreign parents"] += cc is None
    base = {"from": b, "to": b, "type": "event", "status": "reported by its plants; not a breach in itself", "basis": "source_states", "conf": .9, "method": "parent_named_by_the_plant"}
    if o["t"]:
        t = o["t"]; link(W, {**base, "event": "toxic_releases", "from_date": f"{year_t}-01-01", "year": int(year_t), "pounds": round(t["lb"]), "pounds_of_carcinogens": round(t["car"]) or None, "pounds_of_pfas": round(t["pfas"], 1) or None, "pounds_to_water": round(t["water"]) or None, "plants": len(t["s"]), "states": sorted(t["st"]), "industries": [k for k, _ in t["sec"].most_common(3)], "chemicals": [k for k, _ in t["ch"].most_common(4)], "largest": [{"site": s[0], "state": s[1], "pounds": round(s[2])} for s in sorted(t["s"].values(), key=lambda s: -s[2])[:3]], "ev": {"src": "us-epa-tri", "url": u["t"], "seen": DAY}}); st["with toxic releases"] += 1; st["foreign parents with toxic releases"] += cc is None
    if o["g"]:
        t = o["g"]; link(W, {**base, "event": "greenhouse_gas_emissions", "from_date": f"{year_g}-01-01", "year": int(year_g), "tonnes_co2e_its_share": round(t["t"]), "plants": t["n"], "plants_whose_share_is_not_stated": t["bare"] or None, "states": sorted(t["st"]), "largest": [{"site": n, "state": s, "share_pct": p or None, "tonnes": round(q)} for q, n, s, p, i in sorted(t["top"], reverse=True)[:3]], "ev": {"src": "us-epa-ghgrp", "url": f"https://ghgdata.epa.gov/ghgp/service/facilityDetail/{year_g}?id={max(t['top'])[4]}", "seen": DAY}}); st["with greenhouse gases"] += 1
    if o["c"]:
        t = o["c"]; own = [p for p in t["p"].values() if "owner" in p["as"]]; link(W, {**base, "event": "coal_power", "from_date": f"{t['y']}-01-01", "year": int(t["y"]), "status": "burns coal today", "role": "owner" if own else "operator", "plants": len(t["p"]), "units": sum(p["units"] for p in t["p"].values()), "coal_is_the_main_fuel": any(p["main_fuel"] for p in t["p"].values()), "sites": [{"site": p["name"], "state": p["state"], "as": sorted(p["as"])} for p in sorted(t["p"].values(), key=lambda p: -p["units"])[:6]], "ev": {"src": "us-epa-camd", "url": u["c"], "seen": DAY}}); st["with coal-fired power"] += 1; st["coal owners"] += bool(own)
if TEST and os.environ.get("SHOW"):
    import random; random.seed(4); K = sorted(C, key=str); print("years", year_t, year_g); [print("  ", k[0], C[k]["n"], "| toxic", C[k]["t"] and round(C[k]["t"]["lb"]), "| ghg", C[k]["g"] and round(C[k]["g"]["t"]), "| coal", C[k]["c"] and [p["name"] for p in C[k]["c"]["p"].values()][:2]) for k in random.sample(K, 40)]; print("COAL", sorted(C[k]["n"] for k in K if C[k]["c"])[:200]); print("FOREIGN", [C[k]["n"] for k in K if k[0] is None][:60])
if not TEST and st["COMPANIES"] < 5000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
