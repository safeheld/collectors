"""What each Argentine company imports and where the goods come from: the customs declarations that Argentina's revenue service publishes
with the importer's name (ARCA, 2018 on), added up by importer, product and country of origin. The file cuts names at 30 characters, so an
importer is joined only when exactly one registered company matches. Values are left out: the published totals lose their decimal point.
Private individuals are left out. Prints counts only."""
import collections, csv, gzip, io, json, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
O = {"113": "EG", "127": "MA", "141": "TN", "159": "ZA", "202": "BO", "203": "BR", "204": "CA", "205": "CO", "206": "CR", "207": "CU", "208": "CL", "209": "DO", "210": "EC", "211": "SV", "212": "US", "213": "GT", "215": "HT", "216": "HN", "217": "JM", "218": "MX", "219": "NI", "220": "PA", "221": "PY", "222": "PE", "223": "PR", "224": "TT", "225": "UY", "226": "VE", "302": "SA",
     "304": "MM", "306": "KH", "307": "LK", "309": "KR", "310": "CN", "312": "PH", "313": "TW", "315": "IN", "316": "ID", "318": "IR", "319": "IL", "320": "JP", "321": "JO", "326": "MY", "331": "AE", "332": "PK", "333": "SG", "335": "TH", "337": "VN", "341": "HK", "345": "BD", "405": "AT", "406": "BE", "407": "BG", "409": "DK", "410": "ES", "411": "FI", "412": "FR", "413": "GR",
     "414": "HU", "415": "IE", "417": "IT", "422": "NO", "423": "NL", "424": "PL", "425": "PT", "426": "GB", "427": "RO", "429": "SE", "430": "CH", "436": "TR", "438": "DE", "440": "EE", "441": "LV", "442": "LT", "444": "RU", "445": "UA", "448": "SK", "449": "SI", "451": "CZ", "501": "AU", "504": "NZ"}   # the revenue service's own country numbers
st = collections.Counter(); DAY = time.strftime("%Y-%m-%d"); T = {}; sq = lambda s: re.sub(r"[^A-Z0-9]", "", " ".join(norm(s)))
LONG = [("SOCIEDADANONIMAUNIPERSONAL", "SAU"), ("SOCIEDADANONIMA", "SA"), ("SOCIEDADDERESPONSABILIDADLIMITADA", "SRL"), ("SOCIEDADPORACCIONESSIMPLIFICADA", "SAS")]
def forms(n):   # the name as printed, squeezed, and the same with its legal form in short
    a = sq(n[:30]); w = sq(n)
    for x, y in LONG: w = w.replace(x, y)
    return {a, w[:len(a)] if len(w) > len(a) + 3 else w}
years = [2018 + i for i in range(20) if store.get(f"src/fin/ar-impo/{2018 + i}.tsv.gz")]
for y in years:
    for r in csv.reader(io.StringIO(gzip.decompress(store.get(f"src/fin/ar-impo/{y}.tsv.gz")).decode("utf-8", "replace")), delimiter="\t", quoting=csv.QUOTE_NONE):
        if len(r) < 6 or r[1] != str(y): st["skipped"] += 1; continue
        t = T.setdefault(" ".join(r[0].split()), {"y": set(), "p": collections.Counter(), "pl": {}, "o": collections.Counter(), "n": 0}); n = int(r[5] or 0); h = r[3].replace(".", "")[:4]; t["y"].add(y); t["p"][h] += n; t["pl"][h] = y; t["o"][O.get(r[2], "")] += n; t["n"] += n; st["rows"] += 1
print("importers", len(T), dict(st), flush=True)
want = collections.defaultdict(set)
for n in T:
    for f in forms(n): want[f].add(n)
cut = sorted({len(k) for k in want}); K = set(want)
def scan(i):
    out = []; d = store.get(f"src/graph/ww-v1/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"AR-CUIT:' not in line: continue
        e = json.loads(line); a = sq(e.get("name")[:30]); w = sq(e.get("name")); s = w
        for x, y in LONG: s = s.replace(x, y)
        for k in {a, w, s} | {s[:len(a)], w[:len(a)]}:
            if k in K and len(k) >= 5: out.append((k, e["bid"]))
    return out
hit = collections.defaultdict(set)
with get_context("fork").Pool(4) as pool:
    for o in pool.imap_unordered(scan, range(NS)):
        for k, b in o:
            for n in want[k]: hit[n].add(b)
D = json.loads(store.get("src/ref/hs4.json") or b"{}"); W = Writer("ar-trade-v1", ["entities", "links"]); G = {}; last = max(years)
CORP = re.compile(r"\b(S A|S\.A|SA|S R L|SRL|S\.R\.L|SAS|S A S|SAU|S A U|SOC\w*|LTDA|INC|LLC|COOP\w*|CIA|COMPANIA|FUNDACION|ASOCIACION|UNIVERSIDAD|MINISTERIO|SUCURSAL|CORP\w*|LIMITED|LTD|GMBH|INDUSTRIA\w*|LABORATORIO\w*|ARGENTINA|HOSPITAL|BANCO)\b")
for n, t in T.items():
    if len(hit[n]) == 1: b, how, cf = next(iter(hit[n])), "unique_legal_name", 0.88; st["joined"] += 1
    elif CORP.search(" ".join(norm(n))): b, how, cf = company_bid("AR-IMPORTER", n), "own_record", 1.0; st["own_record"] += 1; W.put("entities", b, {"bid": b, "kind": "company", "name": n, "country": "AR", "identity": "unresolved", "ev": {"src": "ar-arca-imports", "seen": str(last)}})
    else: st["individuals_left_out"] += 1; continue
    g = G.setdefault(b, {"y": set(), "p": collections.Counter(), "pl": {}, "o": collections.Counter(), "n": 0, "how": how, "cf": cf}); g["y"] |= t["y"]; g["p"] += t["p"]; g["o"] += t["o"]; g["n"] += t["n"]
    for h, y in t["pl"].items(): g["pl"][h] = max(y, g["pl"].get(h, 0))
for b, g in G.items():
    top = sorted(g["p"], key=lambda h: (-(g["pl"][h] >= last - 1), -g["p"][h], h))[:15]; g["o"].pop("", None)
    W.put("links", b, {"from": b, "to": b, "type": "goods_trade", "flow": "import", "from_date": str(min(g["y"])), "to_date": str(max(g["y"])), "years": len(g["y"]), "declarations": g["n"], "status": "active" if max(g["y"]) >= last - 1 else "ended", "product_lines": len(g["p"]), "products": [{"hs4": h, "name": (D.get(h) or "")[:110], "declarations": g["p"][h], "last": str(g["pl"][h])} for h in top],
                       "origins": [{"country": c, "declarations": v} for c, v in g["o"].most_common(8)], "basis": "source_states" if g["how"] == "own_record" else "buckingham_infers", "conf": g["cf"], "method": g["how"], "ev": {"src": "ar-arca-imports", "seen": DAY}}); st["companies"] += 1
print("argentina", dict(st), flush=True); W.close(dict(st))
