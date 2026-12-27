"""resolve-leidup-v1: one company that holds two or more LEIs (a second one issued by mistake, or under another edition of the same register) joined to itself.
Joined where country, number on the national register (leading noughts and punctuation aside) and name with its legal form all agree; or number and name without its form. A shared name alone never joins, nor does a number alone: funds and their managers often give one number.
Prints counts only.   Usage: resolve_leidup.py [test]"""
import collections, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import groups
from legalname import legal
from multiprocessing import get_context
def one(i):
    out = []; d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz")
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        if '"src":"gleif"' not in x or '"RA' not in x: continue
        e = json.loads(x); c = str(e.get("country") or "")[:2].upper(); ids = [str(y) for y in e.get("ids") or []]; lei = next((y[4:] for y in ids if y.startswith("LEI:")), None)
        n = next((re.sub(r"[^A-Z0-9]", "", y.partition(":")[2].upper()).lstrip("0") for y in ids if y.startswith("RA")), "")
        if not lei or not c or len(re.sub(r"\D", "", n)) < 4 or len(set(n)) < 3: continue
        s, f = legal(c, e.get("name")) or ("", "")
        if s: out.append((c, n, s, f or "", e["bid"], bool(re.match(r"(?i)active", str(e.get("status") or "")))))
    return out
if __name__ == "__main__":
    G = collections.defaultdict(list); st = collections.Counter()
    with get_context("fork").Pool(4) as pool:
        for r in pool.imap_unordered(one, range(NS)):
            for c, n, s, f, b, live in r: G[(c, n, s)].append((f, b, live)); st["LEI records with a number"] += 1
    canon = groups.load(skip=("resolve-leidup-v1",)); lead = lambda b: canon.get(b, b); by = collections.Counter()
    W = writer("resolve-leidup-v1") if TEST else core.Writer("resolve-leidup-v1", ["links"])
    for (c, n, s), L in G.items():
        if len(L) < 2: continue
        if len({f for f, _, _ in L if f}) > 1: st["same number and name, another legal form: left apart"] += 1; continue
        if len(L) > 12: st["more than twelve under one number and name: left apart"] += 1; continue
        L.sort(key=lambda x: (not x[2], x[1])); t = L[0][1]; st["companies with more than one LEI"] += 1
        for _, b, _ in L[1:]:
            if lead(b) == lead(t): st["joined already"] += 1; continue
            l = {"from": b, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.97, "method": "country+registration_number", "ev": {"src": "buckingham-resolver", "seen": DAY, "key": "two LEIs, one number on the national register and one name"}}
            W.put("links", b, l); st["joined"] += 1; by[c] += 1
            if shard(b) != shard(t): W.put("links", t, l)
    print(dict(st), by.most_common(12), flush=True); W.close(dict(st))
