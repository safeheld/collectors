"""trnotice-v1: boards of Turkish companies, as each company must publish them on its own site (Commercial Code 6102, article 1524; read by registers/tr_notice.py): trade name, central registration number, tax number, board. Prints counts only.   Usage: build_trnotice.py [test]"""
import collections, gzip, json, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import leinames, leibid
st = collections.Counter(); R = [json.loads(l) for l in gzip.decompress(store.get("src/names/trnotice/read.jl.gz")).decode().split("\n") if l]; G = {}
for r in R: k = r.get("mersis") or r.get("tax") or r["name"]; G[k] = r if k not in G or len(r.get("people") or []) > len(G[k].get("people") or []) else G[k]
N = leinames.load({("TR", r["name"]) for r in G.values()}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("trnotice-v1"); seen = set()
for k, r in sorted(G.items()):
    hit = N.find("TR", r["name"]); ids = [f"TR-MERSIS:{r['mersis']}"] if r.get("mersis") else [f"TR-VKN:{r['tax']}"] if r.get("tax") else []
    if not ids and not hit: st["no number"] += 1; continue
    b = of(hit[0]) if hit else company_bid(*ids[0].split(":")); ev = {"src": "company-legal-notice", "url": r["u"], "seen": r["day"], "as_of": r["day"]}; st["companies"] += 1; st["joined to their LEI"] += bool(hit)
    W.put("entities", b, {"bid": b, "kind": "company", "name": r["name"], "ids": ids + ([f"LEI:{hit[0]}"] if hit else []), "country": "TR", "website": r["d"], "status": f"Trading: its own website names it on {r['day']}", "status_as_of": r["day"], "ev": ev})
    for i in ids: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
    for n, post in r.get("people") or []:
        x = person_bid(f"TR-LOCAL:{k}|{' '.join(norm(n))}")
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "method": "unresolved_local", "ev": ev}); st["people"] += 1
        link(W, {"from": x, "to": b, "type": "officer_of", "role": post, "status": "active", "as_of": r["day"], "basis": "source_states", "conf": .8, "method": "company_states", "ev": ev}); st["posts"] += 1
print(dict(st), flush=True)
if not TEST and st["companies"] < 200: raise SystemExit("too few: nothing written")
W.close(dict(st))
