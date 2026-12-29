"""uy-trade-v1: what each Uruguayan company imports and exports, from the customs declarations the National Customs Directorate publishes under Law 19.438, article 43 (see trade/uruguay_declarations.py).
For each company and direction: products to ten digits, countries, years, number of declarations, net weight and customs value in dollars. The foreign seller or buyer is not published: only the country.
Declarations are replayed month by month: a changed one replaces the earlier one with the same public number, and a cancelled one is taken out. Imports carry the country of origin and the country the goods came from; exports the country they went to. Goods also move between Uruguay and its own free zones, which the office counts as places abroad: marked free_zone.
Joined to a record already held by tax number (RUT); otherwise when exactly one Uruguayan company held carries the same full legal name and no other tax number; otherwise its own record, marked unresolved. Names without a sign of a firm were left out by the reader. At the end ten stored companies are read back and added up again from the monthly files. Prints counts only."""
import collections, gzip, json, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
from legalname import legal
SRC = "uy-customs-declarations"; URL = "ftp://ftp.aduanas.gub.uy/DUA%20Diarios%20XML/"; BASIS = "customs value in the declarations, in US dollars"; st = collections.Counter()
C = json.loads(store.get("oe/uy-dua/countries.json")); FIX = {"249": "FR", "705": "SI", "895": "PA", "898": "AR", "899": "BR", "902": "AR"}
def place(c):   # the office's country number -> (country, is one of Uruguay's own free zones)
    c = c.zfill(3)   # some years are written without the zeros in front
    if "980" <= c <= "997" and c != "984": return "UY", True
    x = FIX.get(c) or (C.get(c) or [""])[0]; return (x, False) if re.fullmatch(r"[A-Z]{2}", x) else ("", False)
keys = sorted(k for k, _ in store.ls("oe/uy-dua/") if re.fullmatch(r"oe/uy-dua/\d{6}\.jl\.gz", k)); months = [k[10:16] for k in keys]; print("months held", len(keys), months[:1], months[-1:], flush=True); assert keys
gap = [f"{y}{m:02d}" for y in range(int(months[0][:4]), int(months[-1][:4]) + 1) for m in range(1, 13) if months[0] < f"{y}{m:02d}" < months[-1] and f"{y}{m:02d}" not in months]
if gap: raise SystemExit(f"months missing in between: {gap}")
def lines(k): return gzip.decompress(store.get(k)).decode().split("\n")
last, n = {}, 0
for k in keys:   # first reading: which line speaks for each declaration in the end
    for x in lines(k):
        if not x: continue
        n += 1; r = json.loads(x); st["came in" if r[0] == "I" else "changed" if r[0] == "M" else "cancelled or no longer a firm"] += 1
        if r[0] == "X": last.pop(r[1], None)
        else: last[r[1]] = n
F, NAME = {}, {}; n = 0; year = collections.defaultdict(collections.Counter); who = collections.defaultdict(set); strange = collections.Counter(); day0, day1 = "9", ""
new = lambda: {"n": 0, "v": 0.0, "kg": 0.0, "a": "9", "z": "", "y": set(), "p": {}, "c": {}, "s": {}, "l": {}}
def add(d, k, v, kg, z): q = d.setdefault(k, [0, 0.0, 0.0, "", "9"]); q[0] += 1; q[1] += v; q[2] += kg; q[3] = max(q[3], z); q[4] = min(q[4], z)
def tally(d, L):   # one declaration into the totals of its company: each product and each country counts the declaration once
    P, Q, S, X = {}, {}, {}, {}; imp = d["flow"] == "import"
    for h, o, s, v, kg in L[6]:
        if len(h) != 10: st[f"product written with {len(h)} digits"] += 1; h = h.zfill(10) if len(h) == 9 else h
        a, b = place(o), place(s); c = a if imp else b
        for c_, m in ((o, a), (s, b)):
            if not m[0]: strange[c_] += 1
        for D, k in ((P, h), (Q, c), (S, b), (X, (h, *c))): t = D.setdefault(k, [0.0, 0.0]); t[0] += v; t[1] += kg
        d["v"] += v; d["kg"] += kg
    d["n"] += 1; z = L[2]; d["a"] = min(d["a"], z); d["z"] = max(d["z"], z); d["y"].add(z[:4])
    for D, T in ((d["p"], P), (d["c"], Q), (d["s"], S), (d["l"], X)):
        for k, (v, kg) in T.items(): add(D, k, v, kg, z)
def fkey(r):   # the tax number, or the full legal name where there is none
    if r[4]: return r[4]
    k, f = legal("UY", r[5]); return f"{k}|{f or ''}" if k else None
for k in keys:
    for x in lines(k):
        if not x: continue
        n += 1; r = json.loads(x)
        if last.get(r[1]) != n: continue
        if not "2016-01-01" <= r[2] <= "2099": st["dated before 2016: left out"] += 1; continue
        f = fkey(r)
        if not f: continue
        y = year[r[2][:4]]; y[r[3]] += 1; y[r[3] + " million dollars"] += sum(i[3] for i in r[6]) / 1e6; y["largest declaration, million dollars"] = max(y["largest declaration, million dollars"], sum(i[3] for i in r[6]) / 1e6); who[r[2][:4]].add(f); day1 = max(day1, r[2])
        if r[2] >= NAME.get(f, ("", ""))[0]: NAME[f] = (r[2], r[5])
        d = F.get((f, r[3])) or F.setdefault((f, r[3]), {**new(), "flow": r[3]}); tally(d, r); st["declarations kept"] += 1
del last
for y in sorted(year): print(y, {a: round(b, 1) for a, b in year[y].items()}, "firms", len(who[y]), flush=True)
print("firms", len(NAME), "with a tax number", sum(f.isdigit() for f in NAME), "newest day", day1, "| country numbers without a country", strange.most_common(8), flush=True)
def full(nm):
    k, f = legal("UY", nm); return f"{k}#{f or ''}" if k and (f or " " in k) and len(k.replace(" ", "")) + len(f or "") >= 8 else None
HELD = ["ocds-uruguay-releases-v1", "ocds-uruguay-historical-v1", "uk-v1", "ww-v1", "more-v1", "sec-v1", "reg2-v1", "reg3-v1", "reg4-v1", "reg5-v1", "reg6-v1", "reg7-v1", "reg8-v1", "reg9-v1"]   # uk-v1 holds the companies with an LEI from every country
def scan(t):
    out = []; d = store.get(f"src/graph/{t[0]}/entities/{t[1]:03d}.jl.gz")
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        if '"UY' not in x: continue
        e = json.loads(x)
        if e.get("identity") == "unresolved": out.append((None, t[0], [], None)); continue
        if e.get("kind") == "company" and str(e.get("country") or "")[:2] == "UY": out.append((e["bid"], t[0], sorted({m for i in [*(e.get("ids") or []), e.get("reg_no")] for m in re.findall(r"(?<!\d)\d{12}(?!\d)", re.sub(r"(?<=\d)[ .\-](?=\d)", "", str(i or "").split(":", 1)[-1]))}), full(e.get("name"))))
    return out
by_rut, by_name, own, held = collections.defaultdict(set), collections.defaultdict(set), {}, collections.Counter()
with get_context("fork").Pool(4) as pool:
    for o in pool.imap_unordered(scan, [(b, i) for b in HELD for i in range(NS)], chunksize=4):
        for b, src, R, nm in o:
            held[src + ("" if b else ", known by name alone")] += 1
            if not b: continue
            own.setdefault(b, set()).update(R)
            for r in R: by_rut[r].add(b)
            if nm: by_name[nm].add(b)
print("builds not found", [b for b in HELD if not store.get(f"src/graph/{b}/meta.json")]); print("Uruguayan companies held", dict(held), "| tax numbers", len(by_rut), "| names", len(by_name), flush=True)
mine = collections.Counter(full(nm) for _, nm in NAME.values()); HS = json.loads(store.get("src/ref/hs4.json") or b"{}"); recent = f"{int(day1[:4]) - 1}{day1[4:]}"; R = {}
for f, (_, nm) in NAME.items():
    b = company_bid("UY-RUT", f) if f.isdigit() else company_bid("UY-TRADER", f); h = by_rut.get(f) or set(); x = full(nm); q = {c for c in by_name.get(x) or () if not own[c] - {f}} if x and mine[x] == 1 else set()
    if b in h: R[f] = (b, "official_id", 1.0); st["joined by tax number"] += 1
    elif len(h) == 1: R[f] = (next(iter(h)), "official_id", 1.0); st["joined by tax number"] += 1
    elif len(q) == 1: R[f] = (next(iter(q)), "unique_legal_name", 0.88); st["joined by legal name"] += 1
    else: R[f] = (b, "own_record", 1.0); st["own record"] += 1
W = Writer("uy-trade-v1", ["entities", "ids", "links"]); seen = set()
for f, (z, nm) in NAME.items():
    b, how, _ = R[f]
    if how == "own_record": W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "name": nm, "ids": [f"UY-RUT:{f}"] if f.isdigit() else None, "country": "UY", "identity": "unresolved", "ev": {"src": SRC, "seen": z, "url": URL}}.items() if v})
    if how == "own_record" and f.isdigit(): W.put("ids", b, {"id": f"UY-RUT:{f}", "bid": b, "method": "official_id"})
def spot(k): return {k_: v for k_, v in (("country", k[0] or None), ("free_zone", k[1] or None)) if v}
def record(f, d):
    b, how, cf = R[f]; t = lambda q: {"declarations": q[0], "value_usd": round(q[1]), "last": q[3]}; big = lambda D, m: sorted(D.items(), key=lambda q: (-q[1][1], str(q[0])))[:m]; h4 = collections.defaultdict(lambda: [0, 0.0, ""])
    for h, q in d["p"].items(): g = h4[h[:4]]; g[0] = max(g[0], q[0]); g[1] += q[1]; g[2] = max(g[2], q[3])
    l = {"from": b, "to": b, "type": "goods_trade", "flow": d["flow"], "from_date": d["a"], "to_date": d["z"], "years": len(d["y"]), "active_years": sorted(d["y"]), "declarations": d["n"], "value_usd": round(d["v"]), "value_basis": BASIS, "net_kg": round(d["kg"]), "status": "active" if d["z"] >= recent else "ended", "product_lines": len(d["p"]),
         "products": [{"hs4": h[:4], "code": h, "name": (HS.get(h[:4]) or "")[:110], **t(q)} for h, q in big(d["p"], 25)],
         "origins" if d["flow"] == "import" else "destinations": [{**spot(k), **t(q)} for k, q in big(d["c"], 15) if k[0]], **({"came_from": [{**spot(k), **t(q)} for k, q in big(d["s"], 8) if k[0]]} if d["flow"] == "import" else {}),
         "product_countries": [{"code": k[0], **spot(k[1:]), **t(q), "first": q[4], "net_kg": round(q[2])} for k, q in big(d["l"], 40)], "product_country_lines": len(d["l"]),
         "basis": "buckingham_infers" if how == "unique_legal_name" else "source_states", "conf": cf, "method": how, "ev": {"src": SRC, "seen": d["z"], "url": URL}}
    if how == "unique_legal_name" and f.isdigit(): l["trader_tax_number"] = f"UY-RUT:{f}"
    return b, l
for (f, flow), d in F.items():
    b, l = record(f, d); seen.add((b, flow)); W.put("links", b, l); st[flow + "ers"] += 1; st[flow + " million dollars"] += d["v"] / 1e6
if len(seen) != len(F): st["two traders on one record"] = len(F) - len(seen)
st = {k: round(v) for k, v in st.items()}; print("uruguay trade", st, flush=True); W.close(dict(st))
# ten stored companies read back and added up again from the monthly files, by a simpler road; no name is printed
pick = sorted(F, key=lambda k: h16("check" + k[0] + k[1])); pick = pick[:5] + sorted(F, key=lambda k: -F[k]["v"])[:5]; got = {}
for f, flow in pick:
    b = R[f][0]
    for x in gzip.decompress(store.get(f"src/graph/uy-trade-v1/links/{shard(b):03d}.jl.gz")).decode().split("\n"):
        if b in x:
            l = json.loads(x)
            if l["from"] == b and l["flow"] == flow: got[(f, flow)] = l
want = {p[0] for p in pick}; D = {}
for k in keys:
    for x in lines(k):
        if not x: continue
        r = json.loads(x)
        if r[0] == "X": D.pop(r[1], None)
        elif fkey(r) in want: D[r[1]] = r
        else: D.pop(r[1], None)
for n, p in enumerate(pick, 1):
    L = [r for r in D.values() if fkey(r) == p[0] and r[3] == p[1] and r[2] >= "2016"]; l = got.get(p) or {}; v = sum(i[3] for r in L for i in r[6]); same = (len(L), len({i[0].zfill(10) if len(i[0]) == 9 else i[0] for r in L for i in r[6]}), sorted({r[2][:4] for r in L})) == (l.get("declarations"), l.get("product_lines"), l.get("active_years")) and abs(v - l["value_usd"]) < 2
    print(f"check {n}", p[1], "declarations", l.get("declarations"), "again", len(L), "| products", l.get("product_lines"), "| countries", len(l.get("origins") or l.get("destinations") or []), "| years", l.get("years"), "| names used", len({r[5] for r in L}), "|", R[p[0]][1], "| agrees" if same else "| DIFFERS", flush=True)
