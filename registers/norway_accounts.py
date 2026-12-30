"""Norwegian annual accounts, company by company, from the Register of Company Accounts' open service (NLOD licence). Reads gently, keeps
what it has, and goes on from there the next night until every limited company is covered; after that, companies are read again once a year.
Prints counts only."""
import collections, gzip, json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
LIMIT = float(sys.argv[1]) if len(sys.argv) > 1 else 5.0; T0 = time.time(); st = collections.Counter(); DAY = time.strftime("%Y-%m-%d"); YEAR = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 330 * 86400))
want = []
for i in range(256):
    d = store.get(f"src/graph/no-v1/entities/{i:03d}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if '"NO-ORG:' not in l or '"kind":"company"' not in l: continue
        e = json.loads(l)
        if str(e.get("legal_form") or "").upper() in ("AS", "ASA", "SA", "STI") and str(e.get("status") or "active").lower() == "active": want.append(next(x[7:] for x in e["ids"] if x.startswith("NO-ORG:")))
b = store.get("src/fin/no/latest.jl.gz"); have = {}
for l in gzip.decompress(b).decode().split("\n") if b else []:
    if l: j = json.loads(l); have[j["n"]] = j
todo = sorted((n for n in want if n not in have or have[n]["seen"] < YEAR or (have[n].get("cur") and "hist" not in have[n])), key=lambda n: (n in have, n))   # the service gives three years a company: those read before the earlier years were kept are read again; print("companies", len(want), "held", len(have), "to read", len(todo), flush=True)
def at(o, *p):
    for k in p:
        o = (o or {}).get(k)
    return o if isinstance(o, (int, float)) else None
MAP = {"net_assets": ("egenkapitalGjeld", "egenkapital", "sumEgenkapital"), "total_assets": ("eiendeler", "sumEiendeler"), "current_assets": ("eiendeler", "omloepsmidler", "sumOmloepsmidler"), "fixed_assets": ("eiendeler", "anleggsmidler", "sumAnleggsmidler"), "cash": ("eiendeler", "sumBankinnskuddOgKontanter"), "debtors": ("eiendeler", "sumFordringer"), "stock": ("eiendeler", "sumVarer"),
       "creditors_within_one_year": ("egenkapitalGjeld", "gjeldOversikt", "kortsiktigGjeld", "sumKortsiktigGjeld"), "creditors_after_one_year": ("egenkapitalGjeld", "gjeldOversikt", "langsiktigGjeld", "sumLangsiktigGjeld"), "turnover": ("resultatregnskapResultat", "driftsresultat", "driftsinntekter", "sumDriftsinntekter"),
       "profit_before_tax": ("resultatregnskapResultat", "ordinaertResultatFoerSkattekostnad"), "profit_after_tax": ("resultatregnskapResultat", "aarsresultat")}
def one(n):
    if time.time() - T0 > LIMIT * 3600: return None
    for t in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://data.brreg.no/regnskapsregisteret/regnskap/{n}", headers={"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk", "Accept": "application/json"}), timeout=40) as r: L = json.load(r)
            time.sleep(0.25); break
        except urllib.error.HTTPError as e:
            if e.code == 404: time.sleep(0.25); return {"n": n, "seen": DAY}
            time.sleep((30 if e.code in (429, 503) else 3) * (t + 1))
        except Exception: time.sleep(3 * (t + 1))
    else: return "failed"
    own = [x for x in L if x.get("regnskapstype") != "KONSERN"] or L
    if not own: return {"n": n, "seen": DAY}
    x = max(own, key=lambda x: (x.get("regnskapsperiode") or {}).get("tilDato") or ""); c = {k: v for k, v in ((k, at(x, *p)) for k, p in MAP.items()) if v is not None}
    j = {"n": n, "seen": DAY, "d": (x.get("regnskapsperiode") or {}).get("tilDato"), "ccy": x.get("valuta") or "NOK", "cur": c}
    H = {}
    for y in sorted((y for y in own if y.get("regnskapstype") == x.get("regnskapstype")), key=lambda y: (y.get("regnskapsperiode") or {}).get("tilDato") or "", reverse=True):
        d = (y.get("regnskapsperiode") or {}).get("tilDato") or ""
        f = {k: v for k, v in ((k, at(y, *MAP[k])) for k in ("turnover", "profit_after_tax", "net_assets", "total_assets")) if v is not None}
        if d and j["d"] and d[:4] < j["d"][:4] and d[:4] not in H and f: H[d[:4]] = {"to_date": d, "currency": y.get("valuta") or "NOK", "figures": f}
    j["hist"] = list(H.values())
    if x.get("avviklingsregnskap"): j["accounts_in_liquidation"] = True
    if x.get("regnskapstype") == "KONSERN": j["group_accounts"] = True
    return j
def save(): store.put("src/fin/no/latest.jl.gz", gzip.compress("\n".join(json.dumps(j, separators=(",", ":")) for j in have.values()).encode()))
with ThreadPoolExecutor(3) as ex:
    for i in range(0, len(todo), 3000):
        for j in ex.map(one, todo[i:i + 3000]):
            if j is None: st["left_for_next_time"] += 1
            elif j == "failed": st["failed"] += 1
            else: have[j["n"]] = j; st["read"] += 1; st["with_accounts"] += bool(j.get("cur"))
        print(i + 3000, dict(st), round(time.time() - T0), "s", flush=True)
        if i % 15000 == 12000: save()
        if time.time() - T0 > LIMIT * 3600 or st["failed"] > 500: break
save(); print("earlier years held", sum(len(j.get("hist") or ()) for j in have.values())); print("norway", dict(st), "held", len(have), "with accounts", sum(1 for j in have.values() if j.get("cur")), flush=True)
