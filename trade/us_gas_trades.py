"""United States: every natural gas trade across the border, by cargo (ship, truck container) or by month (pipeline, truck), with the seller and the company that imports or exports it. US Department of Energy, detail files 2023 on, renewed monthly; and every cargo of liquefied gas shipped out since 2016.
Names two US side parties: "Companies" holds the permit to import or export, "Supplier" is who sold it the gas. For imports the supplier is usually the Canadian or foreign seller, so the pair is a true cross-border link. For exports the foreign buyer is NOT named, only the country and the ship.
Licence: "Government information at DOE websites is in the public domain" (https://www.energy.gov/web-policies); the Department asks to be named.
Prints counts only. Usage: us_gas_trades.py [YEAR ...] [test]   without a year: every year on the page"""
from kit import *
B = "https://www.energy.gov/hgeo/listings/natural-gas-imports-and-exports-monthly-reports"; years = sorted(set(re.findall(r'href="([^"]*natural-gas-imports-and-exports-monthly-(20\d\d))"', get(B).decode("utf-8", "ignore"))), key=lambda x: x[1]); want = {a for a in ARGS if a.isdigit()}
VAGUE = re.compile(r"^(various|n/?a|none|unknown|multiple|several|tbd|-+|to be determined)\b", re.I); T = collections.Counter(); P = {}; seen = set()
def take(y, title, rows):
    m = None; st = collections.Counter()
    for r in rows:
        if m is None:
            h = [clean(x) for x in r]
            if "Companies" in h and "Supplier" in h: m = {x: i for i, x in enumerate(h) if x}
            continue
        g = lambda k: clean(r[m[k]]) if k in m and m[k] < len(r) else ""
        co, su, act, ct = g("Companies"), g("Supplier"), g("Activity"), g("Country")
        if not co or not act: continue
        d = (g("Arrival/Departure Date") or g("Transaction Month"))[:10]; key = (d, co, g("Docket Number"), act, su, g("Tanker"), g("Point of Entry or Exit"), ct, g("Volume (MMCF)")); st["trades"] += 1
        if key in seen: st["already read in another file"] += 1; continue
        seen.add(key); st[act] += 1
        if not su or VAGUE.match(su): st["supplier not named"] += 1; su = None
        elif su.casefold() == co.casefold(): st["supplier is the company itself"] += 1; su = None
        a = P.setdefault((co, su, act, ct), {"n": 0, "mmcf": 0.0, "f": d, "l": d, "ships": set(), "ports": set(), "m": set()}); a["n"] += 1; a["f"] = min(a["f"], d); a["l"] = max(a["l"], d)
        if re.match(r"20\d\d-\d\d", d): a["m"].add(d[:7])
        try: a["mmcf"] += float(g("Volume (MMCF)").replace(",", ""))
        except ValueError: st["volume not a number"] += 1
        if g("Tanker"): a["ships"].add(g("Tanker"))
        if g("Point of Entry or Exit"): a["ports"].add(g("Point of Entry or Exit"))
    T.update(st); m and print(" ", y, title, dict(st), flush=True)
for page, y in years:
    if want and y not in want: continue
    h = get(urllib.parse.urljoin(B, page)).decode("utf-8", "ignore"); L = [x.replace("&amp;", "&") for x in re.findall(r'href="([^"]+\.xlsx)"', h)]
    L = [x for x in L if re.search(r"/2\.", x)] + [x for x in L if y == max(years, key=lambda q: q[1])[1] and re.search(r"/3\.", x)]   # the long file of liquefied gas once, from the newest year
    for u in L:
        f = tempfile.mktemp(prefix="gas"); get(urllib.parse.urljoin(B, u), f)
        for title, rows in sheets(f): take(y, title, rows)
        os.remove(f)
if T["trades"] < 1000: raise SystemExit(f"too few: {dict(T)}")
O = [{"company": k[0], "supplier": k[1], "activity": k[2], "partner_country": k[3], "n": a["n"], "mmcf": round(a["mmcf"], 2), "first": a["f"], "last": a["l"], "months": sorted(a["m"]), "ships": sorted(a["ships"])[:40], "ports": sorted(a["ports"])[:20]} for k, a in P.items()]
pairs = {(o["company"].casefold(), o["supplier"].casefold()) for o in O if o["supplier"]}; imp = {(o["company"].casefold(), o["supplier"].casefold()) for o in O if o["supplier"] and o["activity"] == "Imports"}
print("all", dict(T), "| companies", len({o["company"].casefold() for o in O}), "| suppliers", len({p[1] for p in pairs}), "| buyer and supplier pairs", len(pairs), "of them imports", len(imp), "| ships", len({s for a in P.values() for s in a["ships"]}), flush=True); save("oe/us-gas-trades.jl.gz", O)
