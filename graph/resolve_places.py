"""resolve-places-v1: which registered company stands behind a place of business. A place (places-v1) is joined to a company of the same country when exactly one live company there has the same name, company form aside, in the same postcode or
the same town; or when the sign carries the company form ("... GmbH", "... Ltd") and exactly one live company in the whole country has that name. Buckingham inference, labelled as such: the join gives a company its trade and its website, and a
place its owner and directors. Chains and signs with one plain word are left alone. Prints counts only.   Usage: resolve_places.py [count]"""
import gzip, hashlib, json, os, re, sys, time, collections
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
from resolve_keys import key, skey, abroad, SUF
from legalname import legal
DRY = "count" in sys.argv; h64 = lambda s: int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big") >> 1
DEAD = re.compile(r"inactive|dissol|terminat|forfeit|withdr[ae]w|merged|cancel|delinq|revok|void|expired|struck|removed|closed|ceased|liquidat|radi[eé]|deleted|bankrupt|wound", re.I)
OUT = ("places", "resolve-", "br-one-", "au-one-", "ru-one-", "ua-one-", "cz-one-", "sk-one-", "ro-one-", "dk-one-", "usppp-", "usloans-", "ustm-", "usorg-", "usown-", "fcc-", "ocds-", "contracts-", "news-", "address-", "failed-", "icij-", "wdlead-", "uk-trade-", "co-trade-", "co-imports-", "pe-trade-", "ar-trade-", "epaorgs-", "cfpb-", "labour-", "sanctions-", "pep-", "accounts-", "exposure-")
SHOPS = ("krshops-", "mxshops-", "ukfood-"); OUT += (*SHOPS, "krsell-", "krins-", "usshops-", "ecruc-", "coshops-", "fsq-")   # official lists of shops: a map place that no company claims is joined to the one shop of that name in that postcode or town, so the same shop counts once
zipkey = lambda c, z: re.sub(r"\W", "", str(z or "").upper())[:5 if c == "US" else 12]
def keys(e):   # 0 name and legal form with postcode, 1 name with postcode, 2 name and form with town, 3 name with town, 4 name and form alone: "Hartmann GmbH" and "Hartmann GmbH & Co. KG" stay two
    c = str(e.get("country") or "")[:2].upper(); out = []
    for nm in {e.get("name"), e.get("name_local"), e.get("name_en")} - {None}:
        k = key(c, nm) or skey(c, nm)
        if not k: continue
        body = k.split("|", 1)[1]; z = zipkey(c, e.get("postcode")); t = " ".join(norm(e.get("city") or "")); f = legal(c, nm)[1]
        two = " " in body or "|=" in k
        if len(z) > 2 and (two or len(body) > 6): out += [(h64(f"{k}|{f}|z{z}"), 0)] * bool(f) + [(h64(f"{k}|z{z}"), 1)]
        if len(t) > 2 and two: out += [(h64(f"{k}|{f}|t{t}"), 2)] * bool(f) + [(h64(f"{k}|t{t}"), 3)]
        if two and (f or "|=" in k): out.append((h64(f"{k}|{f}|n"), 4))
    return c, set(out)
def places(t):
    d = store.get(f"src/graph/{t[0]}/entities/{t[1]:03d}.jl.gz"); out = []
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if not line: continue
        e = json.loads(line)
        if e.get("outlets") and not e.get("city"): continue
        c, K = keys(e); r = str(e.get("region") or "")
        for k, how in K: out.append((k, int(e["bid"][3:], 16), how, h64(f"{c}{r}")))
    return np.array(out, dtype=np.uint64).reshape(-1, 4)
def registered(t):
    b, i = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); K0, B0, F0 = [], [], []
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if not line or '"kind":"company"' not in line or not b.startswith(SHOPS) and '"unresolved"' in line or '"one_person"' in line or '"historic"' in line: continue
        e = json.loads(line)
        if not e.get("ids") or DEAD.search(str(e.get("status") or "")) or abroad(e) == 1 or e.get("ended") or e.get("dissolved"): continue
        c, K = keys(e); at = next((x[3:5] for x in e["ids"] if re.match(r"US-[A-Z]{2}:", x)), "")
        for k, _ in K: K0.append(k); B0.append(int(e["bid"][3:], 16)); F0.append(h64(f"{c}{at}"))
    if not K0: return None
    K0 = np.array(K0, dtype=np.uint64); m = NEED[np.minimum(np.searchsorted(NEED, K0), len(NEED) - 1)] == K0
    return np.stack([K0[m], np.array(B0, dtype=np.uint64)[m], np.array(F0, dtype=np.uint64)[m]], 1) if m.any() else None
def main():
    global NEED
    builds = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3}); PL = [b for b in builds if b.startswith("places")]; print("lists of places", PL, flush=True)
    with get_context("fork").Pool(4) as pool: P = np.concatenate(pool.map(places, [(b, i) for b in PL for i in range(NS)], chunksize=4))
    if not len(P): raise SystemExit("no places in storage: nothing written")
    NEED = np.unique(P[:, 0]); print("place keys", len(P), "distinct", len(NEED), flush=True)
    st = collections.Counter(); best = {}; ALL = P[np.lexsort((P[:, 2], P[:, 1]))]   # place -> company, by the surest way first
    for what, builds_ in (("company", [b for b in builds if not b.startswith(OUT)]), ("shop", [b for b in builds if b.startswith(SHOPS)])):
        print(what, "builds read", len(builds_), flush=True); R = []
        with get_context("fork").Pool(4, maxtasksperchild=40) as pool:
            for n, r in enumerate(pool.imap_unordered(registered, [(b, i) for b in builds_ for i in range(NS)], chunksize=4)):
                if r is not None: R.append(r)
                if n % 5000 == 0: print("read", n, "of", len(builds_) * NS, "hits", sum(len(x) for x in R), flush=True)
        if not R: continue
        R = np.concatenate(R); R = R[np.argsort(R[:, 0], kind="stable")]; print("register hits", len(R), flush=True); P = ALL if what == "company" else ALL[ALL[:, 2] < 4]
        a, b = np.searchsorted(R[:, 0], P[:, 0], "left"), np.searchsorted(R[:, 0], P[:, 0], "right")
        m = a < b; P, a, b = P[m], a[m], b[m]; print("places with a", what, "of that name nearby", len(np.unique(P[:, 1])), flush=True)   # the others have nothing to join
        for (k, x, how, land), s, e in zip(P.tolist(), a.tolist(), b.tolist()):
            if x in best or s == e: continue
            c = {int(q[1]) for q in R[s:e]} if e - s < 400 else ()
            if len(c) > 1: c = {int(q[1]) for q in R[s:e] if int(q[2]) == land} or c   # an American company stands in several states' registers: the one of the place's own state
            if len(c) != 1: st[f"more than one {what} fits"] += 1; continue
            best[x] = (c.pop(), how); st["joined to a " + what] += 1
    W = Writer("resolve-places-v1", ["links"]); seen = time.strftime("%Y-%m-%d")
    for x, (y, how) in best.items():
        l = {"from": f"co_{x:016x}", "to": f"co_{y:016x}", "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": (0.93, 0.9, 0.88, 0.85, 0.8)[how], "method": ("place_name+postcode", "place_name+postcode", "place_name+town", "place_name+town", "place_full_legal_name")[how], "ev": {"src": "buckingham-resolver", "seen": seen}}
        if x == y: continue
        st[l["method"]] += 1; DRY or (W.put("links", l["from"], l), W.put("links", l["to"], l))
    st["places joined to a company"] = len(best); print(dict(st), flush=True); DRY or W.close({k: int(v) for k, v in st.items()})
if __name__ == "__main__": main()
