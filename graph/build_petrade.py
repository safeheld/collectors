"""Peruvian trade into the graph, from the customs authority's weekly declaration files (see trade/peru.py).
Exports: each exporter and the foreign buyer named in the declaration, with the number of declarations, declared value, products and first
and last week. Imports: what each importer brings in, from which countries and at what value; the authority withholds the supplier's name.
The Peruvian side carries its tax number; the foreign side is filed under its country and name, on the same key as the other customs
builds, so a firm that trades with several countries is one record. Prints counts only."""
import collections, gzip, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__)); from core import *
SUF = {"LTD", "LIMITED", "INC", "LLC", "SA", "S", "A", "SAS", "SL", "GMBH", "BV", "CO", "CORP", "CORPORATION", "SRL", "SPA", "AG", "NV", "DE", "CV", "THE"}   # as in build_co.py: one key for a foreign party in every customs build
NOBODY = re.compile(r"^(TO (THE )?ORDER|A LA ORDEN|LA ORDEN|ORDEN|VARIOS|CLIENTES? VARIOS|DIVERSOS|NO APLICA|N A|NA|SIN NOMBRE|S N|SN|NO DECLARA|NO REGISTRA|NO DISPONIBLE|PROVEEDOR(ES)? VARIOS|NINGUNO|X+|EL MISMO|MISMO)\b")
BIZ = re.compile(r"\b(LTD|LTDA|LIMITED|LIMITADA|LLC|LLP|LP|INC|CORP|CORPORATION|CO|COMPANY|SA|SAS|SAC|SAA|SRL|SL|SLU|SPA|SRO|GMBH|KG|AG|BV|NV|AB|AS|OY|SARL|CIA|EIRL|PTY|PTE|PLC|PVT|BHD|SDN|TBK|PT|JSC|OOO|GROUP|GRUPO|TRADING|TRADE|IMPORT|IMPORTS|EXPORT|EXPORTS|EXP|IMP|FOODS?|INTERNATIONAL|INTL|INTERNACIONAL|INDUSTRIES|INDUSTRY|INDUSTRIAL|INDUSTRIA|INDUSTRIAS|DISTRIBUT\w+|FACTORY|MANUFACTUR\w+|MFG|TECHNOLOG\w+|TECH|SYSTEMS?|SUPPLY|SUPPLIES|SERVICES|SOLUTIONS|ELECTRONICS?|MACHINERY|MOTORS?|AUTO\w*|TEXTILES?|GARMENTS?|PHARMA\w*|MEDICAL|CHEMICALS?|PLASTICS?|METALS?|STEEL|TOOLS|EQUIPMENT|PARTS|STORES?|SHOP|ONLINE|COM|FARMS?|FRUITS?|SEAFOODS?|FISH|MARINE|SHIPPING|LOGISTICS?|ENTERPRISES?|HOLDINGS?|GLOBAL|WORLD|CHINA|SHENZHEN|SHANGHAI|GUANGZHOU|NINGBO|ZHEJIANG|HONG KONG|HK|USA|AMERICA|EUROPE|COMERCIAL|COMERCIO|COMPANIA|SOCIEDAD|EMPRESA|DISTRIBUIDORA|IMPORTADORA|EXPORTADORA|LABORATOR\w+|UNIVERSI\w+|HOSPITAL|BANK|MUSEUM|FOUNDATION)\b")
bkey = lambda n: " ".join(w for w in norm(n) if w not in SUF)
iso = lambda c: c if len(c) == 2 and c.isalpha() else ""
keys = sorted(k for k, _ in store.ls("src/trade/pe/")); print("weeks", len(keys), keys[0] if keys else None, keys[-1] if keys else None, flush=True)
def read(k): return k, gzip.decompress(store.get(k)).decode()
pe, votes, shown, pairs, st = {}, collections.defaultdict(collections.Counter), {}, {}, collections.Counter(); IM = {}
with ThreadPoolExecutor(6) as ex:
    for a in range(0, len(keys), 12):
        for k, t in ex.map(read, keys[a:a + 12]):
            for line in t.split("\n"):
                if not line: continue
                kind, ruc, partner, c, h, nm, n, docs, v, o, day = json.loads(line); j = " ".join(norm(partner)); b = bkey(partner); st["rows"] += 1
                if kind == "I":
                    pe[ruc] = nm or pe.get(ruc); g = IM.get(ruc) or IM.setdefault(ruc, {"n": 0, "v": 0, "a": day, "z": day, "p": {}, "o": {}}); g["n"] += docs; g["v"] += v; g["a"] = min(g["a"], day); g["z"] = max(g["z"], day)
                    q = g["p"].setdefault(h[:4], [0, 0, day]); q[0] += docs; q[1] += v; q[2] = max(q[2], day); w = g["o"].setdefault(iso(o) or iso(c) or "", [0, 0]); w[0] += docs; w[1] += v
                if not b or len(b) < 3 or NOBODY.search(j): st["partner_not_named"] += 1; continue
                pe[ruc] = nm or pe.get(ruc); c = iso(c)
                if c: votes[b][c] += docs
                shown.setdefault(b, partner) if len(partner) <= 90 else None
                p = pairs.get((kind, ruc, b, c))
                if p is None: p = pairs[(kind, ruc, b, c)] = [0, 0, day, day, {}]
                p[0] += docs; p[1] += v; p[2] = min(p[2], day); p[3] = max(p[3], day); p[4][h] = p[4].get(h, 0) + max(v, 1)
        print("read", min(a + 12, len(keys)), "pairs", len(pairs), "partners", len(votes), "companies", len(pe), flush=True)
def home(b, c):   # the country declared, or, where a declaration covers several, the one country this partner is nearly always declared in
    if c: return c
    q = votes.get(b)
    if not q: return "ZZ"
    x, n = q.most_common(1)[0]; return x if n >= 0.7 * sum(q.values()) else "ZZ"
M, reach = {}, collections.defaultdict(set)
for (kind, ruc, b, c), p in pairs.items():
    k = (kind, ruc, b, home(b, c)); m = M.get(k); reach[b].add(ruc)
    if m is None: M[k] = p; continue
    m[0] += p[0]; m[1] += p[1]; m[2] = min(m[2], p[2]); m[3] = max(m[3], p[3])
    for h, v in p[4].items(): m[4][h] = m[4].get(h, 0) + v
del pairs
W = Writer("pe-trade-v1", ["entities", "ids", "links"]); W.allow_shrink = True; done = set(); SRC = "pe-sunat-aduanas"
for (kind, ruc, b, c), p in M.items():
    if not BIZ.search(" ".join(norm(shown.get(b, b)))) and len(reach[b]) < 2 and p[0] < 5: st["partner_looks_like_a_person"] += 1; continue   # an individual seller is left out
    x = company_bid("TRADE-BUYER", f"{c}|{b}"); a = company_bid("PE-RUC", ruc); ev = {"src": SRC, "seen": p[3]}
    if a not in done: done.add(a); W.put("entities", a, {"bid": a, "kind": "company", "name": pe[ruc], "ids": [f"PE-RUC:{ruc}"], "country": "PE", "ev": {"src": SRC}}); W.put("ids", a, {"id": f"PE-RUC:{ruc}", "bid": a, "method": "official_id"})
    if x not in done: done.add(x); W.put("entities", x, {k: v for k, v in {"bid": x, "kind": "company", "name": shown.get(b, b), "country": None if c == "ZZ" else c, "identity": "unresolved", "method": "name+country", "conf": 0.6, "ev": {"src": SRC}}.items() if v}); st["foreign_partners"] += 1
    f, t = (x, a) if kind == "I" else (a, x)
    l = {"from": f, "to": t, "type": "shipped_to", "class": "shipment_evidence", "shipments": p[0], "fob_usd": p[1], "value_basis": "import declarations" if kind == "I" else "export declarations", "first_seen": p[2], "last_seen": p[3],
         "hs6": [h for h, _ in sorted(p[4].items(), key=lambda q: -q[1])[:5]], "product_lines": len(p[4]), "basis": "source_states", "conf": 1.0, "method": "official_declaration", "ev": ev}
    W.put("links", f, l)
    if shard(f) != shard(t): W.put("links", t, l)
    st["import_links" if kind == "I" else "export_links"] += 1; st["import_musd" if kind == "I" else "export_musd"] += p[1] / 1e6
HS = json.loads(store.get("src/ref/hs4.json") or b"{}"); recent = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 366 * 86400))
for ruc, g in IM.items():
    a = company_bid("PE-RUC", ruc); g["o"].pop("", None); top = sorted(g["p"].items(), key=lambda q: -q[1][1])[:15]
    if a not in done: done.add(a); W.put("entities", a, {"bid": a, "kind": "company", "name": pe[ruc], "ids": [f"PE-RUC:{ruc}"], "country": "PE", "ev": {"src": SRC}}); W.put("ids", a, {"id": f"PE-RUC:{ruc}", "bid": a, "method": "official_id"})
    W.put("links", a, {"from": a, "to": a, "type": "goods_trade", "flow": "import", "from_date": g["a"], "to_date": g["z"], "declarations": g["n"], "fob_usd": g["v"], "status": "active" if g["z"] >= recent else "ended", "product_lines": len(g["p"]),
                       "products": [{"hs4": h, "name": (HS.get(h) or "")[:110], "declarations": q[0], "fob_usd": q[1], "last": q[2]} for h, q in top], "origins": [{"country": c, "declarations": q[0], "fob_usd": q[1]} for c, q in sorted(g["o"].items(), key=lambda q: -q[1][1])[:8]],
                       "basis": "source_states", "conf": 1.0, "method": "own_record", "ev": {"src": SRC, "seen": g["z"]}}); st["importers"] += 1; st["imports_musd"] += g["v"] / 1e6
st = {k: round(v) for k, v in st.items()}; print("peru trade", st, "companies", len(pe), flush=True); W.close(st)
