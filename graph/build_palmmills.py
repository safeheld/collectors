"""palmmills-v1: the world's palm oil mills, the company that runs each and the group behind it, with the mill's standing in the industry's own standard (RSPO). Universal Mill List by the World Resources Institute, Rainforest Alliance, Proforest and others, Creative Commons Attribution 4.0 (as Global Forest Watch states it: https://data-api.globalforestwatch.org/datasets , gfw_universal_mill_list).
Read from its open map layer without an account (edition of 2021 to 2022). The August 2025 edition needs a free key that a person must ask for: set GFW_KEY and it is read instead. One event per company: how many mills, where, how many certified. A mill is not a finding of clearing: the record says so. Prints counts only.
Usage: build_palmmills.py [test] [saved.json]"""
import collections, json, os, re, sys, time, urllib.parse
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *; import foreign, pycountry
st = collections.Counter(); F = next((a for a in ARGS if a.endswith(".json")), None); L = "https://services2.arcgis.com/g8WusZB13b9OegfU/arcgis/rest/services/Universal_Mill_List_(feature_layer)/FeatureServer/0/query?where=1%3D1&outFields=*&returnGeometry=false&f=json&orderByFields=FID&resultRecordCount=1000&resultOffset="
if F and os.path.exists(F): R = json.load(open(F))
elif os.environ.get("GFW_KEY"): R = json.loads(subprocess.run(["curl", "-sSL", "--fail", "-A", UA, "-H", "x-api-key: " + os.environ["GFW_KEY"], "https://data-api.globalforestwatch.org/dataset/gfw_universal_mill_list/latest/query/json?sql=" + urllib.parse.quote("select uml_id, parent_com, mill_name, rspo_statu, country, province from data")], capture_output=True, check=True).stdout)["data"]
else:
    R, n = [], 0
    while True:
        d = json.loads(curl(L + str(n), 120)); X = [x["attributes"] for x in d.get("features") or []]; R += X; n += len(X); time.sleep(.3)
        if not X or not d.get("exceededTransferLimit"): break
    F and json.dump(R, open(F, "w"))
g = lambda r, *k: clean(next((r[x] for x in k if r.get(x)), "")); NOT = re.compile(r"(?i)^(unknown|unkown|n/?a|none|not .*|-|independent|private|)$"); LAND = lambda n: (lambda c: c.alpha_2 if c else None)(pycountry.countries.get(name=n) or pycountry.countries.get(common_name=n)) or {"Ivory Coast": "CI", "Democratic Republic of the Congo": "CD", "Venezuela": "VE", "Bolivia": "BO", "Tanzania": "TZ", "Laos": "LA"}.get(n)
C, GR = {}, {}
for r in R:
    co, gr, mill, land, rs = g(r, "Parent_Com", "parent_com"), g(r, "Group_Name", "group_name"), g(r, "Mill_Name", "mill_name"), g(r, "Country", "country"), g(r, "RSPO_Statu", "rspo_statu"); cc = LAND(land); st["mills"] += 1; cert = bool(re.search(r"(?i)certified", rs)) and not re.search(r"(?i)not ", rs)
    for nm, T, c in ((co, C, cc), (gr, GR, None)):
        if NOT.match(nm): st["mills without a " + ("company" if T is C else "group")] += 1; continue
        k = (" ".join(norm(nm)), c); o = T.setdefault(k, {"n": nm, "m": [], "c": 0, "in": collections.Counter(), "g": collections.Counter()}); o["m"].append(mill); o["c"] += cert; o["in"][land] += 1
        if T is C and not NOT.match(gr): o["g"][gr] += 1
W = writer("palmmills-v1"); seen = {}; URL = "https://data.globalforestwatch.org/datasets/universal-mill-list"; ev = {"src": "wri-universal-mill-list", "url": URL, "seen": DAY}
def put(nm, cc): b = foreign.bid(cc, None, nm)[0]; b in seen or W.put("entities", b, no({"bid": b, "kind": "company", "name": nm.title() if nm.isupper() and len(nm) > 5 else nm, "country": cc, "identity": "unresolved", "ev": ev})); seen[b] = nm; return b
for T, role in ((C, "runs the mill"), (GR, "group behind the mill")):
    for (k, cc), o in T.items():
        b = put(o["n"], cc); link(W, {"from": b, "to": b, "type": "event", "event": "palm_oil_milling", "as_of": "2025-08" if os.environ.get("GFW_KEY") else "2021-07", "role": role, "mills": len(o["m"]), "certified_mills": o["c"], "not_certified_mills": len(o["m"]) - o["c"], "in": [x for x, _ in o["in"].most_common(8)], "examples": sorted(set(o["m"]))[:4], "group": o["g"].most_common(1)[0][0] if o["g"] else None, "status": "what the company does; not a finding of clearing", "basis": "source_states", "conf": .85, "method": "named_by_the_source", "ev": ev}); st["records"] += 1; st["companies with no certified mill"] += not o["c"]
        if T is C and o["g"]:
            q = o["g"].most_common(1)[0][0]
            if norm(q) != norm(o["n"]): link(W, {"from": put(q, None), "to": b, "type": "parent_of", "role": "Group, as the mill list states it", "status": "active", "basis": "source_states", "conf": .6, "method": "name", "ev": ev}); st["group links"] += 1
st["COMPANIES"] = len(seen)
if TEST and os.environ.get("SHOW"):
    import random; random.seed(1); [print("  ", o["n"], "|", k[1], "|", len(o["m"]), "mills,", o["c"], "certified |", o["g"].most_common(1)) for k, o in random.sample(sorted(C.items(), key=str), 40)]; print("groups", sorted(((len(o["m"]), o["n"]) for o in GR.values()), reverse=True)[:25])
if not TEST and len(seen) < 800: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
