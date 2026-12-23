"""Colombian imports into the graph (see trade/colombia_imports.py): what each importer brings in and from where, and who supplies it.
The declarations give the supplier's web domain, country and address, not its name. The supplier is filed under its domain and country, shown by that domain, and joined to a
registered company only when exactly one in that country carries the name in the domain (resolve.py, pass 1). Prints counts only."""
import collections, gzip, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__)); from core import *
keys = sorted(k for k, _ in store.ls("oe/") if k.startswith("oe/co-imp-") and k.endswith(".jl.gz")); print("files", len(keys), flush=True); assert keys
SRC = "dian-import-declarations"; iso = lambda c: c if c and re.fullmatch(r"[A-Z]{2}", c) and c not in ("ZZ", "XX") else ""
NOTONE = {"info.com", "cccme.org.cn", "andinanet.net", "alibaba.com", "aliexpress.com", "amazon.com", "ebay.com", "made-in-china.com", "company.com", "example.com", "hotmai.com", "gmai.com", "gmail.co", "hotmail.co", "email.com", "noemail.com", "notiene.com", "na.com", "dhl.com", "fedex.com", "ups.com", "tnt.com", "kuehne-nagel.com", "dsv.com", "maersk.com", "dbschenker.com", "expeditors.com"}   # mail services, marketplaces and carriers: not the supplier
fmt = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 and re.fullmatch(r"20[12]\d(0[1-9]|1[0-2])([0-2]\d|3[01])", d) else None
name, IM, P, st, agent = {}, {}, {}, collections.Counter(), collections.defaultdict(set)
def read(k): return k, gzip.decompress(store.get(k)).decode()
with ThreadPoolExecutor(6) as ex:
    for a in range(0, len(keys), 12):
        for k, t in ex.map(read, keys[a:a + 12]):
            for line in t.split("\n"):
                if not line: continue
                r = json.loads(line); nit = r["nit"]; st["lines"] += 1
                if r.get("imp"): name[nit] = r["imp"]
                f, l = fmt(r["f"]), fmt(r["l"]); v, w, n = r["fob"], r["kg"], r["n"]; c = iso(r["ctry"]); o = iso(r.get("orig") or "") or c; h = r["hs"]
                if v / max(n, 1) > 3e8: st["value_not_plausible"] += 1; v = 0
                g = IM.get(nit) or IM.setdefault(nit, {"n": 0, "v": 0, "a": "9", "z": "", "p": {}, "o": {}}); g["n"] += n; g["v"] += v; g["a"] = min(g["a"], f or "9"); g["z"] = max(g["z"], l or "")
                q = g["p"].setdefault(h[:4], [0, 0, ""]); q[0] += n; q[1] += v; q[2] = max(q[2], l or "")
                if o: q = g["o"].setdefault(o, [0, 0]); q[0] += n; q[1] += v
                d = r["dom"]
                if not d or d in NOTONE or d.endswith((".com.co", ".gov.co", ".org.co", ".net.co")) and c != "CO": st["no_supplier_domain"] += 1; continue
                p = P.get((nit, d, c)) or P.setdefault((nit, d, c), {"n": 0, "v": 0, "kg": 0, "a": "9", "z": "", "hs": collections.Counter(), "m": set(), "addr": r.get("addr"), "city": r.get("city"), "k": k}); p["n"] += n; p["v"] += v; p["kg"] += w; p["a"] = min(p["a"], f or "9"); p["z"] = max(p["z"], l or ""); p["hs"][h] += max(v, 1); f and p["m"].add(f[:7]); agent[d].add(c)
        print("read", min(a + 12, len(keys)), "importers", len(IM), "importer and supplier pairs", len(P), flush=True)
own = lambda n: re.sub(r"[^a-z0-9]", "", str(n or "").lower())
W = Writer("co-imports-v1", ["entities", "ids", "links"]); W.allow_shrink = True; done = set()
def me(nit):
    b = company_bid("CO-NIT", nit)
    if b not in done: done.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": name.get(nit), "ids": [f"CO-NIT:{nit}"], "country": "CO", "ev": {"src": SRC}}); W.put("ids", b, {"id": f"CO-NIT:{nit}", "bid": b, "method": "official_id"})
    return b
for (nit, d, c), p in P.items():
    lab = d.split(".")[0]; own_dom = len(lab) >= 5 and own(name.get(nit)).startswith(own(lab)) and c in ("CO", "")
    if own_dom or len(agent[d]) > 25: st["importer_or_forwarder_domain"] += 1; continue   # the importer's own domain, or one used for goods from more than 25 countries
    b, x = me(nit), company_bid("TRADE-DOMAIN", f"{c or 'ZZ'}|{d}")
    if x not in done: done.add(x); W.put("entities", x, {k: v for k, v in {"bid": x, "kind": "company", "name": d, "website": d, "country": c or None, "city": p["city"] or None, "address": p["addr"], "identity": "unresolved", "method": "web_domain", "conf": 0.6, "ev": {"src": SRC}}.items() if v}); st["suppliers"] += 1
    ev = {"src": SRC, "file": p["k"], "seen": p["z"] or None}
    l = {"from": x, "to": b, "type": "shipped_to", "class": "shipment_evidence", "shipments": p["n"], "fob_usd": round(p["v"]), "kg": round(p["kg"]), "value_basis": "import declarations", "first_seen": p["a"] if p["a"] != "9" else None, "last_seen": p["z"] or None, "hs6": [h for h, _ in p["hs"].most_common(5)], "product_lines": len(p["hs"]), "basis": "source_states", "conf": 0.9, "method": "supplier_web_domain", "ev": ev}
    W.put("links", x, l)
    if shard(x) != shard(b): W.put("links", b, l)
    st["supplier_links"] += 1; st["supplier_musd"] += p["v"] / 1e6
HS = json.loads(store.get("src/ref/hs4.json") or b"{}"); recent = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 366 * 86400))
for nit, g in IM.items():
    b = me(nit); top = sorted(g["p"].items(), key=lambda q: -q[1][1])[:15]
    W.put("links", b, {"from": b, "to": b, "type": "goods_trade", "flow": "import", "from_date": g["a"] if g["a"] != "9" else None, "to_date": g["z"] or None, "declarations": g["n"], "fob_usd": round(g["v"]), "status": "active" if g["z"] >= recent else "ended", "product_lines": len(g["p"]),
                       "products": [{"hs4": h, "name": (HS.get(h) or "")[:110], "declarations": q[0], "fob_usd": round(q[1]), "last": q[2]} for h, q in top], "origins": [{"country": c, "declarations": q[0], "fob_usd": round(q[1])} for c, q in sorted(g["o"].items(), key=lambda q: -q[1][1])[:8]], "basis": "source_states", "conf": 1.0, "method": "own_record", "ev": {"src": SRC, "seen": g["z"] or None}}); st["importers"] += 1; st["imports_musd"] += g["v"] / 1e6
st = {k: round(v) for k, v in st.items()}; print("colombia imports", st, flush=True); W.close(st)
