"""coalus-v1: who owns the power stations that burn coal in the United States: plants, megawatts and the owner's share, on the owner's own record and on the companies above it.
Three files of the US Environmental Protection Agency, United States government works, public domain under 17 U.S.C. 105 (https://edg.epa.gov/EPA_Data_License.html), no key:
1 Clean Air Markets, facility file of the latest year (api.epa.gov/easey): every large unit that burns fuel, its first fuel, whether it runs, its owners, the generators behind it in megawatts. 2 Greenhouse Gas Reporting Program, parent companies: the highest American parents of each plant with their percentages and addresses. 3 The Agency's own table that ties the plant numbers of the two.
Form EIA-860 of the Energy Information Administration would give percentages for every joint owner: its site refuses the machines this runs on (403), so it is not read.
Kept: a unit whose FIRST fuel is coal, lignite or waste coal and that runs. An owner's percentage is known where the Agency's parent file gives it, or where the plant names one owner only; elsewhere it is said to be not stated. Names that read as a person's (trustees) are left out.
Prints counts only.   Usage: build_coalus.py [test]"""
import collections, csv, io, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from linekit import *; import foreign, openpyxl, pyxlsb
st = collections.Counter(); Y = int(DAY[:4]); WWW = "https://www.epa.gov/system/files/"; tmp = tempfile.mkdtemp()
for y in (Y, Y - 1, Y - 2):   # the latest whole year
    if y == Y and DAY[5:] < "12-31": continue
    q = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "900", "-A", UA, f"https://api.epa.gov/easey/bulk-files/facility/facility-{y}.csv"], capture_output=True)
    if q.returncode == 0 and len(q.stdout) > 10**6: break
else: raise SystemExit("no plant file: nothing written")
PL = {}
for r in csv.DictReader(io.StringIO(q.stdout.decode("utf-8-sig", "replace"), newline="")):
    if not re.search(r"(?i)\bcoal|lignite", r["Primary Fuel Type"] or ""): continue
    if not re.match(r"(?i)operating", r["Operating Status"] or ""): st["coal units not running"] += 1; continue
    st["coal units running"] += 1; p = PL.setdefault(r["Facility ID"], {"name": clean(r["Facility Name"]), "state": r["State"], "units": 0, "gen": {}, "own": {}}); p["units"] += 1
    for g, mw in re.findall(r"([^,|()]+)\(([\d.]+)\)", r["Associated Generators & Nameplate Capacity (MWe)"] or ""): p["gen"][g.strip()] = float(mw)   # a generator fed by two boilers is counted once
    for x in (r["Owner/Operator"] or "").split("|"):
        m = re.match(r"(.+?)\s*\(Owner\)\s*$", x.strip())
        if m and key(m[1]): p["own"].setdefault(key(m[1]), clean(m[1]))
MW = {i: sum(p["gen"].values()) for i, p in PL.items()}; st["coal plants"] = len(PL); st["megawatts"] = round(sum(MW.values())); st["plants without megawatts"] = sum(not v for v in MW.values())
if len(PL) < 100: raise SystemExit("too few coal plants: nothing written")
curl(WWW + "documents/2022-04/ghgrp_oris_power_plant_crosswalk_12_13_21.xlsx", 600, tmp + "/x.xlsx"); X = {}
for r in openpyxl.load_workbook(tmp + "/x.xlsx", read_only=True)["ORIS Crosswalk"].iter_rows(min_row=2, values_only=True):
    for o in r[4:9]:
        if o not in (None, "") and re.fullmatch(r"\d+(\.0)?", str(o)): X[int(r[0])] = X.get(int(r[0]), set()) | {str(int(float(o)))}
curl(WWW + "other-files/2024-10/ghgp_data_parent_company.xlsb", 900, tmp + "/p.xlsb"); bk = pyxlsb.open_workbook(tmp + "/p.xlsb"); yr = max(s for s in bk.sheets if re.fullmatch(r"20\d\d", s)); TOP = collections.defaultdict(dict)
with bk.get_sheet(yr) as sh:
    it = sh.rows(); h = [str(c.v).strip() for c in next(it)]; ix = {n: h.index(n) for n in ("GHGRP FACILITY ID", "PARENT COMPANY NAME", "PARENT CO. CITY", "PARENT CO. STATE", "PARENT CO. ZIP", "PARENT CO. PERCENT OWNERSHIP")}
    for r in it:
        v = {n: r[i].v if i < len(r) else None for n, i in ix.items()}
        for o in X.get(int(v["GHGRP FACILITY ID"] or 0), ()):
            k = key(v["PARENT COMPANY NAME"])
            if o in PL and k: x = TOP[o].setdefault(k, {"n": clean(v["PARENT COMPANY NAME"]), "city": clean(v["PARENT CO. CITY"]), "state": clean(v["PARENT CO. STATE"]).upper(), "zip": str(v["PARENT CO. ZIP"] or "")[:5], "pct": 0.0}); x["pct"] = max(x["pct"], min(100.0, float(v["PARENT CO. PERCENT OWNERSHIP"] or 0)))
st["coal plants with a parent and its percentage"] = len(TOP)
O = collections.defaultdict(dict); NM, PLACE, ROLE = {}, collections.defaultdict(set), collections.defaultdict(set)   # owner -> plant -> share or None
for i, p in PL.items():
    for k, n in p["own"].items(): NM.setdefault(k, n); PLACE[k].add(p["state"]); ROLE[k].add("owner"); O[k][i] = 100.0 if len(p["own"]) == 1 else O[k].get(i)
    for k, x in TOP.get(i, {}).items(): NM.setdefault(k, x["n"]); PLACE[k] |= {x["state"]} - {""}; ROLE[k].add("parent"); O[k][i] = x["pct"] or O[k].get(i)
st["owners named"] = sum("owner" in v for v in ROLE.values()); st["highest American parents named"] = sum("parent" in v for v in ROLE.values())
WORDS = re.compile(r"\b(POWER|ENERGY|ELECTRIC|UTILIT(Y|IES)|LIGHT|GENERATION|GENERATING|PROJECT|WATER|LESSORS|PAPER|CITY|AGENCY|COOP(ERATIVE)?)\b")
for k in list(O):
    if re.match(r"(US|UNITED STATES) GOVERNMENT|STATE OF |.*TRIBAL GOVERNMENT|UNIFIED GOVERNMENT", k): del O[k]; st["governments: left out"] += 1; continue
    if len(k.split()) in (2, 3) and not is_org(NM[k]) and not WORDS.search(k) or re.search(r"\b(LESSORS|TRUSTEE)\b", k): del O[k]; st["reads as a person's name, or no name: left out"] += 1
print(dict(st), "years", y, yr, flush=True)
import groups
C = candidates({k: {"US"} for k in O}, ("uk-v1", "sec-v1", "us-v1", "usmore-v1", "reg2-v1", "contracts-v1", "irs990-v1")); canon = groups.load(); lead = lambda b: canon.get(b, b); S, by = exhibits(); P = parents(O, S, by, None)
filer = {c: company_bid("SEC-CIK", c) for c in S}; JOIN = {}; IDS = {}
for k in sorted(O, key=lambda k: "parent" not in ROLE[k]):   # the parents first: they stand with their address
    up = {q for i in O[k] for q in TOP.get(i, {})}; lists = {lead(filer[c]) for c in P.get(k, {})}; agree = bool(lists & {lead(b) for q in up for b, _ in JOIN.get(q, [])}) or any(key(by[c]["name"]) in up for c in P.get(k, {}) if c in by)
    JOIN[k] = choose(C.get(k, []), "US", PLACE[k], lead, st, also=lambda b: agree)
    if JOIN[k]: st["OWNERS JOINED"] += 1; IDS[k] = {i for x in C[k] if any(lead(x[1]) == lead(b) for b, _ in JOIN[k]) for i in x[5]}; st["joined, " + JOIN[k][0][1]] += 1
checked(IDS, st, C)
W = writer("coalus-v1"); ev = {"src": "us-epa-camd", "seen": DAY, "url": "https://campd.epa.gov/data/bulk-data-files"}; done = set()
def body(Q, thr=None):   # Q: plant -> share in percent or None
    k = sorted(Q, key=lambda i: -MW[i] * (Q[i] or 100)); f = {"plants": len(Q), "units": sum(PL[i]["units"] for i in Q), "coal_is_the_main_fuel": True, "capacity_mw": round(sum(MW[i] for i in Q)), "its_share_mw": round(sum(MW[i] * Q[i] / 100 for i in Q if Q[i])) or None, "plants_whose_share_is_not_stated": sum(not Q[i] for i in Q) or None}
    return {**f, "sites": [no({"site": PL[i]["name"], "state": PL[i]["state"], "mw": round(MW[i]) or None, "share_pct": Q[i], "through": (thr or {}).get(i)}) for i in k[:12]]}
def fact(b, conf, method, f, **k):
    for z in {b, lead(b)}: link(W, {"from": z, "to": z, "type": "event", "event": "coal_power", "from_date": f"{y}-01-01", "year": y, "status": "burns coal today", "role": "owner", "basis": "source_states", "conf": conf, "method": method, "ev": ev, **f, **k}); done.add(z)
for k in O:
    f = body(O[k]); k_ = {"owner_as": "highest American parent, as the plants report it" if ROLE[k] == {"parent"} else None, "share_from": f"greenhouse gas reports for {yr}" if "parent" in ROLE[k] else None}
    if JOIN[k]:
        for b, how in JOIN[k]: fact(b, .93, how, f, **k_)
        continue
    b = foreign.bid("US", None, NM[k])[0]; W.put("entities", b, no({"bid": b, "kind": "company", "name": NM[k].title() if NM[k].isupper() and len(NM[k]) > 5 else NM[k], "country": "US", "identity": "unresolved", "ev": ev})); fact(b, .9, "named_by_the_source", f, **k_); st["owners kept on a record of their own"] += 1
own = set(done); UP = collections.defaultdict(lambda: collections.defaultdict(set)); HOW = {}
for k, F in P.items():
    mine = {s for x in C.get(k, []) if any(lead(x[1]) == lead(b) for b, _ in JOIN[k]) for s in x[3]} | PLACE[k]
    for c, (r, pc, cc, z) in F.items():
        if cc != "US": continue
        if z not in mine: st["named in a yearly report, state not agreeing: left apart"] += 1; continue
        for i in O[k]: UP[filer[c]][i].add(k)
        HOW[filer[c]] = (.93, "annual_report_subsidiary_list", r["url"])
G = above({x[1] for k in JOIN for x in C.get(k, []) if any(lead(x[1]) == lead(b) for b, _ in JOIN[k])})
for k in JOIN:
    for x in C.get(k, []):
        if any(lead(x[1]) == lead(b) for b, _ in JOIN[k]):
            for p, how in G.get(x[1], {}).items():
                for i in O[k]: UP[p][i].add(k)
                HOW.setdefault(p, (.75 if how == "wikidata_parent" else .93, how, None))
N = names_of(set(UP) | own | {lead(p) for p in UP}); MK = traded() | {y for X_ in C.values() for x in X_ if x[6] for y in (x[1], lead(x[1]))}; market = lambda b: bool((N.get(b) or [0, 0])[1] or (N.get(lead(b)) or [0, 0])[1] or b in MK or lead(b) in MK)
for p, Q in UP.items():
    if {p, lead(p)} & own: st["companies above an owner that the source names as well"] += 1; continue   # it has the fact already, with its own percentages
    thr = {i: NM[sorted(q, key=lambda k: -len(O[k]))[0]] for i, q in Q.items()}; c_, m_, u_ = HOW[p]; names = [NM[k] for k in sorted({k for q in Q.values() for k in q}, key=lambda k: -len(O[k]))]
    fact(p, c_, m_, body({i: max([O[k][i] or 0 for k in q]) or None for i, q in Q.items()}, thr), through=names[:12], held_by="companies it owns", parent_source={"url": u_} if u_ else None); st["PARENTS given the fact, beyond those the source names"] += 1; st["LISTED PARENTS given the fact, beyond those the source names"] += market(p)
st["LISTED COMPANIES that carry the fact"] = len({lead(b) for b in done if market(b)}); st["companies that carry the fact"] = len({lead(b) for b in done})
MISS = lambda k: "joined" if JOIN[k] else f"on a record of its own ({len(C.get(k, []))} records of the name, in {sorted({s for x in C.get(k, []) for s in x[2]})}, closed {sum(x[4] for x in C.get(k, []))}, state agrees {sum(bool(set(x[3]) & PLACE[k]) for x in C.get(k, []))})"
asked({k: f"{MISS(k)}, {len(O[k])} plants, {round(sum(MW[i] for i in O[k]))} MW" for k in O}, {key((N.get(p) or [""])[0]): len(Q) for p, Q in UP.items()})
print(dict(st), flush=True); W.close(dict(st))
