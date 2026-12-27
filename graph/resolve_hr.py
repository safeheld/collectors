"""resolve-hr-v1: one German company, one record. The same court number is written in more than one way: with the letters some courts add ("Pinneberg HRB 1682 EL") or with the court that kept the number before a merger ("Bremen früher Bremen HRB 33126").
Records whose number is the same without those additions are one company when their names share the first word of the name; the plain number is also filed as a way to find the company. Reads every build that files DE-HR numbers. Prints counts only."""
import collections, gzip, json, os, re, sys, time
from multiprocessing import get_context
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from core import *
st = collections.Counter(); DAY = time.strftime("%Y-%m-%d"); RX = re.compile(r"DE-HR:(.+?)(?: früher (.+?))? (HRB|HRA|GnR|VR|PR|GsR) 0*(\d+)(?: ([A-Z]{1,4}))?$")
FORMS = set("GMBH AG SE KG OHG UG EG MBH CO GGMBH KGAA GESELLSCHAFT DIE DER DAS UND U DR FIRMA VERWALTUNGS BETEILIGUNGS GEMEINNUETZIGE".split())
def words(n): return [w for w in norm(n) if w not in FORMS and len(w) > 1]
def read(t):
    b, i = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); out = []
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        if '"DE-HR:' not in x: continue
        e = json.loads(x)
        for y in e.get("ids") or []:
            m = RX.match(y)
            if m: out.append((f"{m[1]} {m[3]} {m[4]}", e["bid"], b, y[6:], e.get("name") or "", bool(m[2] or m[5])))
    return out
if __name__ == "__main__":
    B = [b for b in sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3}) if not b.startswith("resolve")]; G = collections.defaultdict(dict)
    with get_context("fork").Pool(4) as pool:
        for L in pool.imap_unordered(read, [(b, i) for b in B for i in range(NS)], chunksize=8):
            for k, bid, b, raw, n, odd in L:
                o = G[k].get(bid); G[k][bid] = (b if not o or b == "de-v1" else o[0], raw, n if not o or b == "de-v1" else o[2], odd)
    print("plain numbers", len(G), flush=True); W = Writer("resolve-hr-v1", ["ids", "links"])
    for k, R in G.items():
        if not any(r[3] for r in R.values()): continue   # every record writes the number the same way
        st["numbers written with an addition"] += 1; plain = [b for b, r in R.items() if not r[3]]; odd = [b for b, r in R.items() if r[3]]
        if len(odd) == 1 and not plain: W.put("ids", odd[0], {"id": f"DE-HR:{k}", "bid": odd[0], "method": "official_id"}); st["plain number filed"] += 1; continue
        for p in plain:
            w = words(R[p][2]); F = [o for o in odd if w and words(R[o][2]) and (words(R[o][2])[0] == w[0] or len(set(w) & set(words(R[o][2]))) >= 2)]
            if len(F) != 1: st["names differ, or several fit"] += 1; continue
            l = {"from": p, "to": F[0], "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": .96, "method": "official_id_crossref", "ev": {"src": "buckingham-resolver", "seen": DAY, "id": f"DE-HR:{k}"}}
            W.put("links", p, l); W.put("links", F[0], l); st["joined"] += 1
    print(dict(st), flush=True); assert st["plain number filed"] > 1000; W.close(dict(st))
