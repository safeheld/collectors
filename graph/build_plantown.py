"""plantown-v1: who owns the world's power stations, steel, cement, aluminium, chemical, paper and refinery plants, mines, oil and gas fields and aircraft, link by link up to the top, with percentages. Source: Climate TRACE, emissions inventory with
ownership (its terms: Creative Commons Attribution 4.0, https://climatetrace.org/terms), sector files read without an account. Not a company register: a research coalition's work, much of it from Global Energy Monitor. Each record says so and stays
`unresolved` until a register confirms it, unless the file gives its LEI.
Links: owner -> owned company with the stated share (over 50% "controls", else "holds_shares"); chains are cut into their single steps, and a step whose share is not given keeps none. The plants themselves are listed on the company that holds them, not as companies.
Every company up the chain also carries its footprint: what its share of all its plants emitted in the last full year, by kind of plant (coal power, coal mining, oil and gas, steel, cement...).
Left out: "unknown", "natural person(s)", "member/employee owned" and small shareholders in a lump. The file names no private person. Prints counts only.   Usage: build_plantown.py [test] [folder with the *_ownership_*.csv files]"""
import os, sys, collections, re, io, csv, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from foreign import bid as foreign_bid
import glob, pycountry, shutil, zipfile
B = "https://downloads.climatetrace.org/latest/sector_packages/co2e_100yr/"; ISO = {c.alpha_3: c.alpha_2 for c in pycountry.countries}; ISO["XKX"] = "XK"; st = collections.Counter(); D = ARGS[0] if ARGS else "/tmp/plantown"
EMIT, MONTHS, HEAD = {}, collections.Counter(), []
if not ARGS:
    shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
    for s in ("power", "manufacturing", "fossil_fuel_operations", "mineral_extraction", "transportation"):
        curl(f"{B}{s}.zip", 3600, "/tmp/plantown.zip"); z = zipfile.ZipFile("/tmp/plantown.zip")
        for n in z.namelist():
            if "_ownership_" in n and n.endswith(".csv"): open(os.path.join(D, os.path.basename(n)), "wb").write(z.read(n))
        subs = {re.split("_emissions_sources", os.path.basename(n))[0] for n in z.namelist() if "_ownership_" in n and n.endswith(".csv")}   # what the plants of those kinds emitted
        for n in z.namelist():
            m = os.path.basename(n)
            if m.endswith(".csv") and "_emissions_sources_v" in m and re.split("_emissions_sources", m)[0] in subs:
                with z.open(n) as h:
                    q = csv.DictReader(io.TextIOWrapper(h, "utf-8-sig", errors="replace"))
                    if s == "power" and not HEAD: HEAD.append(q.fieldnames)
                    for r in q:
                        y, g = (r.get("start_time") or "")[:7], r.get("gas") or "co2e_100yr"
                        if y < "2024" or g != "co2e_100yr": continue
                        try: v = float(r.get("emissions_quantity") or 0)
                        except ValueError: continue
                        e = EMIT.setdefault(r["source_id"], [r.get("source_type") or "", {}]); e[1][y] = e[1].get(y, 0) + v; MONTHS[y] += 1
        os.remove("/tmp/plantown.zip")
F = sorted(glob.glob(os.path.join(D, "*_ownership_*.csv"))); print("files", len(F), flush=True)
if len(F) < 12: raise SystemExit("ownership files are missing: nothing written")
ver = re.search(r"_(v\d+_\d+_\d+)\.csv", F[0]).group(1).replace("_", "."); ev = {"src": "climate-trace-ownership", "version": ver, "seen": DAY, "url": "https://climatetrace.org/data"}
VAGUE = re.compile(r"^(unknown.*|natural persons?.*|natural person\(s\)|member/employee owned|small shareholders?.*|other(s| shareholders?)?|not (found|applicable|available).*|public|free float|n/a|none|various.*|undisclosed.*|treasury shares?)$", re.I)
key = lambda n: " ".join(norm(n)); INFO, STEP, PLANT = {}, {}, collections.defaultdict(dict)
full = [y for y in sorted({m[:4] for m in MONTHS}) if len({m for m in MONTHS if m[:4] == y}) in (1, 12)]; YEAR = ([y for y in full if len({m for m in MONTHS if m[:4] == y}) == 12] or full or [None])[-1]; TOP = collections.defaultdict(dict); LAND = {}
print("emission sources", len(EMIT), "last full year", YEAR, "columns", HEAD[:1], flush=True)
print("kinds of power station", collections.Counter(e[0] for e in EMIT.values()).most_common(40), flush=True)
def name(x): return clean(re.sub(r"\s*\[[\d.]+%\]\s*$", "", x)).strip(" ,")
def share(x): m = re.search(r"\[([\d.]+)%\]\s*$", x); v = float(m.group(1)) if m else None; return v if v and v <= 100 else None
for f in F:
    for r in csv.DictReader(open(f, encoding="utf-8-sig", errors="replace")):
        if not st["rows"]: print("ownership columns", list(r), flush=True)
        st["rows"] += 1; sid = r.get("source_id"); LAND[sid] = (clean(r["source_name"]), ISO.get(r["iso3_country"]), r["source_subsector"]); pn = name(r["parent_name"]); k = key(pn)
        if k and not VAGUE.match(pn):
            i = INFO.setdefault(k, {}); c = ISO.get(r["parent_registration_country"]) or ISO.get(r["parent_headquarter_country"]); i["n"] = pn; i["c"] = i.get("c") or c; i["state"] = i.get("state") or r["parent_entity_type"] in ("state", "state body")
            if re.fullmatch(r"[A-Z0-9]{18}\d\d", r["parent_lei"] or ""): i["lei"] = r["parent_lei"]
            try: w = float(r.get("overall_share_percent") or r.get("overall_share") or "")
            except ValueError: w = None
            if sid: TOP[k][sid] = max(TOP[k].get(sid) or 0, w or 0) or None
        P = [x for x in r["ownership_path"].split(" -> ") if x.strip()]; own = P[:-1] if len(P) > 1 else P   # the last step is the plant itself
        for a, b in zip(own, own[1:]):
            x, y = name(a), name(b)
            if VAGUE.match(x) or VAGUE.match(y) or not key(x) or not key(y) or key(x) == key(y): st["steps with an unnamed holder"] += 1; continue
            INFO.setdefault(key(x), {}).setdefault("n", x); INFO.setdefault(key(y), {}).setdefault("n", y); STEP[(key(x), key(y))] = share(b) or STEP.get((key(x), key(y)))
        h = name(r["immediate_source_owner"])
        if h and key(h) and not VAGUE.match(h):
            i = INFO.setdefault(key(h), {}); i.setdefault("n", h); q = share(P[-1]) if len(P) > 1 else None; PLANT[key(h)][clean(r["source_name"])] = (r["source_subsector"].replace("-", " "), ISO.get(r["iso3_country"]), q)
FUEL = lambda t: "Coal-fired power" if re.search("coal|lignite", t, re.I) else "Gas-fired power" if re.search("gas", t, re.I) else "Oil-fired power" if re.search("oil|diesel|petrol", t, re.I) else "Other power"
def footprint(k):   # what this company's share of all its plants emitted in the last full year
    by, tot, bare = {}, 0, 0
    for sid, w in TOP.get(k, {}).items():
        n, c, sub = LAND[sid]; t, m = EMIT.get(sid, ("", {})); e = sum(v for y, v in m.items() if y[:4] == YEAR) if YEAR else 0; w1 = w if w and w <= 100 else None; q = e * w1 / 100 if w1 else 0; bare += not w1
        x = by.setdefault(FUEL(t) if sub == "electricity-generation" else sub.replace("-", " ").capitalize(), {"plants": 0, "tonnes": 0, "names": [], "in": set()}); x["plants"] += 1; x["tonnes"] += q; x["names"].append((q, n)); x["in"].add(c); tot += q
    if not by: return None
    return no({"year": int(YEAR) if YEAR else None, "tonnes": round(tot), "plants": sum(x["plants"] for x in by.values()), "share_not_stated": bare or None, "by": [no({"what": a, "plants": x["plants"], "tonnes": round(x["tonnes"]), "names": [n for _, n in sorted(x["names"], reverse=True)[:4]], "in": sorted(c for c in x["in"] if c)[:15]}) for a, x in sorted(by.items(), key=lambda y: -y[1]["tonnes"])[:12]]})
import leibid; of = leibid.load()
W = writer("plantown-v1"); BID = {}
F2 = {k: footprint(k) for k in INFO}; print("with a footprint", sum(1 for f in F2.values() if f), "with tonnes", sum(1 for f in F2.values() if f and f.get("tonnes")), "with coal", sum(1 for f in F2.values() if f and any("oal" in x["what"] for x in f["by"])), "largest", sorted((f["tonnes"] for f in F2.values() if f), reverse=True)[:5], flush=True)
for k, i in INFO.items():
    c, lei = i.get("c"), i.get("lei"); b = of(lei) if lei else foreign_bid(c, None, i["n"])[0]; BID[k] = b; p = PLANT.get(k, {}); lands = sorted({x[1] for x in p.values() if x[1]})
    W.put("entities", b, no({"bid": b, "kind": "company", "name": i["n"], "ids": [f"LEI:{lei}"] if lei else None, "country": c, "state_body": True if i.get("state") else None, "identity": None if lei else "unresolved", "plants": [no({"name": n, "what": x[0].capitalize(), "country": x[1], "share_pct": x[2]}) for n, x in sorted(p.items())[:25]] or None,
        "plants_count": len(p) or None, "plants_in": lands[:20] or None, "footprint": F2[k], "ev": ev})); st["owners and companies"] += 1; st["with a plant"] += bool(p); st["country known"] += bool(c); st["with an LEI"] += bool(lei); st["state owners"] += bool(i.get("state")); st["Chinese"] += c == "CN" or not c and lands == ["CN"]
    if lei: W.put("ids", b, {"id": f"LEI:{lei}", "bid": b, "method": "official_id"})
for (a, b), p in STEP.items():
    if BID[a] == BID[b]: continue
    big = p is not None and p > 50
    link(W, {"from": BID[a], "to": BID[b], "type": "controls" if big else "holds_shares", "role": "Shareholder", "share_pct": p if big else None, "pct": None if big else p, "status": "active", "basis": "source_states", "conf": 0.75 if INFO[a].get("c") and INFO[b].get("c") else 0.6, "method": "country+name" if INFO[a].get("c") and INFO[b].get("c") else "name", "ev": ev}); st["ownership links"] += 1; st["with a percentage"] += p is not None; st["over 50%"] += big
if not TEST and (st["ownership links"] < 12_000 or st["owners and companies"] < 15_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close({**dict(st), "version": ver})
# the same footprints in small files the service reads at once, under this record and under the company's leading record
if not TEST:
    import groups
    canon = groups.load(skip=("plantown-v1",)); SH = collections.defaultdict(dict); rank = lambda f: (f.get("tonnes") or 0, f["plants"])
    for k, f in F2.items():
        if not f: continue
        for b in {BID[k], canon.get(BID[k], BID[k])}:
            if b not in SH[b[3:5]] or rank(f) > rank(SH[b[3:5]][b]): SH[b[3:5]][b] = f
    for h in range(256): store.put(f"src/serve/esg/plants/{h:02x}.json", json.dumps({"ev": ev, "firms": SH.get(f"{h:02x}", {})}, ensure_ascii=False).encode())
    print("small files written, companies", sum(len(x) for x in SH.values()), flush=True)
    import unicodedata   # and by whole name and country, for companies the file gives no LEI for (PacifiCorp): used only for a company that has an LEI or a stock exchange filing of its own
    def whole(n):
        n = n.upper()
        for x, y in ((r"\bLTD\b\.?", "LIMITED"), (r"\bINC\b\.?", "INCORPORATED"), (r"\bCORP\b\.?", "CORPORATION"), (r"\bCO\b\.?", "COMPANY"), (r"\bPUBLIC LIMITED COMPANY\b", "PLC")): n = re.sub(x, y, n)
        return re.sub(r"[^A-Z0-9]", "", re.sub(r"^THE ", "", unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode()))
    NS_ = collections.defaultdict(dict); twice = set()
    for k, f in F2.items():
        c, w = INFO[k].get("c"), whole(INFO[k]["n"]); q = f"{c}|{w}"; h = sum(map(ord, q)) % 64
        if not f or not c or len(w) < 6: continue
        if q in NS_[h]: twice.add((h, q))
        NS_[h][q] = f
    for h, q in twice: NS_[h].pop(q, None)
    for h in range(64): store.put(f"src/serve/esg/plantnames/{h:02x}.json", json.dumps({"ev": ev, "firms": NS_.get(h, {})}, ensure_ascii=False).encode())
    print("by name", sum(len(x) for x in NS_.values()), flush=True)
