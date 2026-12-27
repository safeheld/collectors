"""krnotice-v1: who represents Korean companies today, as each company must state it on the front page of its own site (E-Commerce Act, article 10): name, representative, business registration number (read by registers/asia_fetch.py). Only numbers of
corporations (middle digits 81 to 88) with a right check digit; private people in business are never kept. Each company stands under its business registration number. Prints counts only.   Usage: build_krnotice.py [test]"""
import collections, gzip, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
st = collections.Counter(); R = []
def rd(o): return [r for r in (json.loads(l) for l in gzip.decompress(store.get(o)).decode().split("\n") if l) if r.get("brn")]
with ThreadPoolExecutor(8) as ex:
    for L in ex.map(rd, sorted(o for o, _ in store.ls("src/names/asia/read/kr/"))): R += L
G = collections.defaultdict(list)
for r in R: G[r["brn"]].append(r)
print("sites with a corporation's number", len(R), "corporations", len(G), flush=True); W = writer("krnotice-v1"); seen = set(); WIDE = 12
for i, L in sorted(G.items()):
    if len(L) > WIDE: st["number shown on many sites (a shop builder's or payment firm's): left out"] += 1; continue
    N = collections.Counter(clean(r["name"]) for r in L if r.get("name") and re.search(r"[가-힣A-Za-z]{2}", r["name"]) and not re.search(r"\d{3}-|대표|번호", r["name"])); r = next((x for x in L if x.get("people")), L[0]); b = company_bid("KR-BRN", i); ev = {"src": "company-legal-notice", "url": r["u"], "seen": r["day"], "as_of": r["day"]}
    if not N: st["no name beside the number"] += 1
    W.put("entities", b, no({"bid": b, "kind": "company", "name": N.most_common(1)[0][0] if N else None, "ids": [f"KR-BRN:{i}"], "country": "KR", "website": r["d"], "status": f"Trading: its own website names it on {r['day']}", "status_as_of": r["day"], "ev": ev})) if N else None
    if not N: continue
    W.put("ids", b, {"id": f"KR-BRN:{i}", "bid": b, "method": "official_id"}); st["companies"] += 1
    P = list(dict.fromkeys(p[0] for x in L for p in x.get("people") or []))[:5]
    for n in P:
        x = person_bid(f"KR-LOCAL:{i}|{n}")
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "method": "unresolved_local", "ev": ev}); st["people"] += 1
        link(W, {"from": x, "to": b, "type": "officer_of", "role": "Representative", "status": "active", "as_of": r["day"], "basis": "source_states", "conf": .85, "method": "company_states", "ev": ev}); st["posts"] += 1
    st["companies with a person named"] += bool(P)
print(dict(st), flush=True)
if not TEST and st["companies"] < 3000: raise SystemExit("too few: nothing written")
W.close(dict(st))
