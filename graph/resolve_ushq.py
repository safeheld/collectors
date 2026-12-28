"""resolve-ushq-v1: an American company with an LEI joined to its other American records by its REAL office. The LEI record a company page is built from carries the legal address, for most the office of an
agent in Wilmington or Dover, Delaware; the adviser register, the state registers, the health and carrier lists carry the place where the firm works. The Global LEI Foundation publishes both addresses (CC0, daily).
Joined where the full legal name, legal form included, is the same and so is the ZIP code of the head office, or its town and state; one LEI and one record of each register only. Companies whose two addresses are the same were
joined by resolve_us.py already. Buckingham inference, labelled as such. Prints counts only.   Usage: resolve_ushq.py [count]"""
import collections, csv, io, json, os, re, sys, urllib.request, zipfile
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import resolve_us as R; from resolve_us import name, h64, norm, FORMED, CODES, SRC, SIDE
from core import *
csv.field_size_limit(1 << 26); DRY = "count" in sys.argv; UA = {"User-Agent": "Buckingham-Intelligence/1.0"}; st = collections.Counter(); DAY = time.strftime("%Y-%m-%d")
def leis():
    u = json.load(urllib.request.urlopen(urllib.request.Request("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest", headers=UA), timeout=90))["data"]["lei2"]["full_file"]["csv"]["url"]; urllib.request.urlretrieve(u, "/tmp/lei.zip")
    z = zipfile.ZipFile("/tmp/lei.zip"); r = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")); h = {n: i for i, n in enumerate(next(r))}
    N, S, LZ, LT, LC, HZ, HT, HR, HC, L = (h[x] for x in ("Entity.LegalName", "Entity.EntityStatus", "Entity.LegalAddress.PostalCode", "Entity.LegalAddress.City", "Entity.LegalAddress.Country", "Entity.HeadquartersAddress.PostalCode", "Entity.HeadquartersAddress.City", "Entity.HeadquartersAddress.Region", "Entity.HeadquartersAddress.Country", "LEI"))
    for x in r:
        if x[LC] != "US" or x[HC] != "US": continue
        st["American companies with an LEI"] += 1; zl, zh = (re.sub(r"\D", "", x[k])[:5] for k in (LZ, HZ)); th = " ".join(norm(x[HT])); region = x[HR][3:] if x[HR].startswith("US-") else ""
        if zl == zh: st["both addresses the same"] += 1; continue
        nm = name(x[N])
        if len(nm) < 5: continue
        yield x[L], x[S] == "ACTIVE", h64(f"{nm}|{zh}") if len(zh) == 5 else 0, h64(f"{nm}|{region}|{th}") if FORMED.search(nm) and region in CODES and th else 0
def main():
    P = list(leis()); st["with another real office"] = len(P); KEY = []
    for k in (2, 3):   # one LEI for a name at a place, or the only live one
        by = collections.defaultdict(list)
        for p in P:
            if p[k]: by[p[k]].append(p)
        one = {}
        for v, ps in by.items():
            ps = [p for p in ps if p[1]] if len(ps) > 1 else ps
            if len(ps) == 1: one[v] = ps[0][0]
            else: st["name and place of more than one LEI"] += 1
        KEY.append(one)
    print(dict(st), flush=True); os.makedirs(R.TMP, exist_ok=True); W1, W2 = (np.array(sorted(k), dtype=np.uint64) for k in KEY); hit = [collections.defaultdict(lambda: collections.defaultdict(dict)) for _ in KEY]
    jobs = [(b, i) for b in ("us-v1", "fl-v1", "reg2-v1", "usx-v1", "more-v1", "usfin-v1", "usfunds-v1", "uscare-v1", "us2-v1", "nyall-v1", *SIDE) for i in range(NS)]
    with get_context("fork").Pool(4, maxtasksperchild=16) as pool:
        for r in pool.imap_unordered(R.scan, jobs):
            if not r: continue
            x = np.load(r[0]); os.remove(r[0]); st["American records read"] += len(x)
            for q, (col, want) in enumerate((("Z", W1), ("C", W2))):
                for y in x[np.isin(x[col], want)]: hit[q][int(y[col])][int(y["S"])][int(y["B"])] = max(int(y["L"]), hit[q][int(y[col])][int(y["S"])].get(int(y["B"]), 0))
    if st["American records read"] < 50_000_000: raise SystemExit(f"only {st['American records read']} records read: nothing written")
    import groups, leibid; canon = groups.load(skip=("resolve-ushq-v1",)); of = leibid.load(); lead = lambda b: canon.get(b, b); name_of = {v: k for k, v in SRC.items()}; done = set(); W = None if DRY else Writer("resolve-ushq-v1", ["links"]); firms = set()
    for q, (meth, conf) in enumerate((("us_legal_name+head_office_zip", 0.92), ("us_legal_name+head_office_town", 0.88))):
        for key, regs in hit[q].items():
            t = of(KEY[q][key])
            for s, bs in regs.items():
                if len(bs) > 1: bs = {b: l for b, l in bs.items() if l}
                if len({lead(f"co_{b:016x}") for b in bs}) != 1: st["more than one record in a register"] += 1; continue
                b = f"co_{min(bs):016x}"
                if b == t or (b, t) in done: continue
                done.add((b, t))
                if lead(b) == lead(t): st["joined already"] += 1; continue
                st["joined by " + meth] += 1; st["joined: " + name_of[s]] += 1; firms.add(t)
                if DRY: continue
                l = {"from": b, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": conf, "method": meth, "ev": {"src": "buckingham-resolver", "seen": DAY}}
                W.put("links", b, l)
                if shard(b) != shard(t): W.put("links", t, l)
    st["companies with something new"] = len(firms); print(dict(st), flush=True); DRY or W.close({k: int(v) for k, v in st.items()})
if __name__ == "__main__": main()
