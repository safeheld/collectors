"""cnepr-v1: Chinese companies (and every other foreign seller) that put goods on the French market, with their official 18-character credit code. Source: ADEME, the French environment agency, register of producers under extended producer
responsibility (SYDEREP): 1) producers with their unique number, 2) producers whose number was withdrawn, 3) members of the producer organisations at each year's end. Licence Ouverte / Open Licence 2.0: business use and passing on allowed, source named.
data.ademe.fr closes its site to programs (robots.txt: Disallow /), so THIS READER NEVER FETCHES: a person saves the three files (page address in REPORT.md) and their folder is given here.
What it gives: official credit code (checked by its own check digit; a personal identity number typed in its place is dropped), name in Latin letters as filed, town, trades, French register number, whether the registration still stands. The first two characters of the code
say what the holder is (91 company, 92 one-person business, 93 farmers' cooperative); characters 3 to 8 are the official code of the county or district. One-person businesses are left out unless the word `sole` is given. Street addresses are not kept.
Prints counts only.   Usage: build_cnepr.py [test] [sole] <folder with the three csv files>"""
import os, sys, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm; import glob
SOLE = "sole" in ARGS; D = next((a for a in ARGS if os.path.isdir(a)), None)
if not D: raise SystemExit("give the folder that holds the three files saved by a person")
AL = "0123456789ABCDEFGHJKLMNPQRTUWXY"; WT = [pow(3, i, 31) for i in range(17)]; st = collections.Counter(); X = {}
PROV = dict(zip("11 12 13 14 15 21 22 23 31 32 33 34 35 36 37 41 42 43 44 45 46 50 51 52 53 54 61 62 63 64 65".split(), "Beijing,Tianjin,Hebei,Shanxi,Inner Mongolia,Liaoning,Jilin,Heilongjiang,Shanghai,Jiangsu,Zhejiang,Anhui,Fujian,Jiangxi,Shandong,Henan,Hubei,Hunan,Guangdong,Guangxi,Hainan,Chongqing,Sichuan,Guizhou,Yunnan,Tibet,Shaanxi,Gansu,Qinghai,Ningxia,Xinjiang".split(",")))
TRADE = {"EEE": "Electrical and electronic goods", "BAT": "Batteries", "PA": "Batteries", "EMPAP": "Packaging and paper", "TLC": "Clothing, household linen and shoes", "EA": "Furniture", "JJ": "Toys", "ASL": "Sports and leisure goods", "ABJ": "Garden and DIY goods", "PCHIM": "Chemicals", "PMCB": "Building materials", "PNEU": "Tyres", "TBC": "Tobacco", "LUB": "Lubricants", "MNU": "Medicines", "DISP-MED": "Medical devices", "BPS": "Boats", "EPRO": "Business packaging", "TSUU": "Single-use sanitary textiles", "VHCL": "Vehicles"}
def usci(x):   # the national standard's check digit (GB 32100-2015)
    x = re.sub(r"[^0-9A-Z]", "", (x or "").upper())
    if not re.fullmatch(r"9[1-3][1-6]\d{5}[0-9A-HJ-NP-RTUWXY]{10}", x): return None
    return x if AL[(31 - sum(AL.index(c) * w for c, w in zip(x[:17], WT)) % 31) % 31] == x[17] else None
def rows(f):
    for r in csv.DictReader(open(f, encoding="utf-8-sig", errors="replace", newline=""), delimiter=";"): yield {re.sub(r"[^a-z]", "", k.lower()): v for k, v in r.items() if k}
F = sorted(glob.glob(os.path.join(D, "*.csv"))); kinds = collections.Counter()
for f in F:
    h = re.sub(r"[^a-z;]", "", open(f, encoding="utf-8-sig", errors="replace").readline().lower())
    kind = "gone" if "motifdesattribution" in h else "member" if "ecoorganisme" in h else "live" if "identifiantunique" in h and "filiere" in h else None
    if not kind: continue
    kinds[kind] += 1
    for r in rows(f):
        st["rows"] += 1; c = usci(r.get("identifiantsociete"))
        if not c: st["Chinese address, no valid credit code"] += r.get("pays") == "CN"; continue
        o = X.setdefault(c, {"n": collections.Counter(), "t": set(), "k": set(), "fr": set(), "town": None, "d": ""}); nm = clean(r.get("raisonsociale")).strip('" .'); o["n"][nm] += 1; o["t"].add((r.get("filiere") or "").strip()); o["k"].add(kind)
        if r.get("immatriculation"): o["fr"].add(r["immatriculation"].strip())
        if r.get("ville"): o["town"] = clean(r["ville"])
        o["d"] = max(o["d"], *(["-".join(reversed(x[:10].split("/"))) for x in (r.get("datefinconformite") or "",) if x] or [""]))
print("files", dict(kinds), "codes", len(X), flush=True)
if not TEST and set(kinds) != {"live", "gone", "member"}: raise SystemExit("the three files are not all there: nothing written")
W = writer("cnepr-v1"); URL = "https://data.ademe.fr/datasets/rep-producteurs-idu"
for c, o in X.items():
    sole = c[:2] == "92"; st["one-person businesses"] += sole
    if sole and not SOLE: continue
    nm = next((n for n, _ in o["n"].most_common() if re.search(r"[A-Za-z]{2}|[\u4e00-\u9fff]{2}", n) and not usci(n)), None)
    if not nm: st["no name"] += 1; continue
    loc = nm if re.search(r"[\u4e00-\u9fff]", nm) else None; live = "live" in o["k"]; b = company_bid("CN-USCC", c); prov = PROV.get(c[2:4])
    W.put("entities", b, no({"bid": b, "kind": "company", "one_person": True if sole else None, "name": nm.title() if nm.islower() else nm, "name_local": loc, "names": [clean(n) for n in o["n"] if n != nm][:4], "ids": [f"CN-USCC:{c}"], "country": "CN", "region": prov, "city": o["town"].title() if o["town"] and not re.search(r"\d", o["town"]) else None,
        "legal_form": {"91": "Company", "92": "One-person business", "93": "Farmers' cooperative"}[c[:2]], "sells_in": ["FR"], "activity": ", ".join(sorted({TRADE.get(t, t) for t in o["t"] if t}))[:200], "fr_producer_no": sorted(o["fr"])[:3], "fr_producer_status": "Registered" if live else f"Registration withdrawn{' on ' + o['d'] if o['d'] else ''}" if "gone" in o["k"] else "Member of a producer organisation at a year's end",
        "ev": {"src": "fr-ademe-syderep", "seen": DAY, "url": URL}})); W.put("ids", b, {"id": f"CN-USCC:{c}", "bid": b, "method": "official_id"})
    st["companies"] += 1; st["registered today"] += live; st["with a town"] += bool(o["town"]); st[f"in {prov}"] += 1
if not TEST and st["companies"] < 120_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close({k: v for k, v in st.most_common(24)})
