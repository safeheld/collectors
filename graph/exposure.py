"""Companies owned 50% or more by parties on a list that freezes assets, worldwide, whether or not the company itself is on any list.
The rule is the US Treasury's (OFAC, revised guidance of 13 August 2014, FAQ 398 and 401): the shares of all blocked owners are added together, directly or through companies that are themselves
owned 50% or more by blocked parties; control without ownership does not count. Shares are the registers' own: a band counts at its lower end, a share nobody states does not count, an owner that
has left or that an old publication names does not count. Lists that only restrict certain dealings (US export, securities and import lists) do not count. The service works the same rule out live for one
company at a time (ownedByListed); this job does it for every company at once, so that lists, alerts and totals can use it.
Usage: exposure.py [build ...]   (no builds named: every build of the graph)"""
import collections, gzip, json, os, re, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *; import groups
from multiprocessing import get_context
LIMITS = re.compile(r"^(OFAC-CONS|UFLPA|US-)"); OWN = re.compile(r'"type":\s*"(?:controls|beneficial_owner_of|holds_shares)"'); BAND = re.compile(r"(\d+)-to-(\d+)")
def low(l):   # the share a register states, at its lower end: the same reading as the service (shareOf)
    b = str(l.get("share_band") or ""); m = BAND.search(b)
    if m: return float(m.group(1))
    p = l.get("share_pct")
    if p is None and l.get("type") == "holds_shares" and l.get("value") is None: p = l.get("pct")
    if p is None: m = re.match(r"(\d+(?:\.\d+)?)%$", b); p = m.group(1) if m else None
    try: return min(100.0, float(p)) if p is not None else None
    except (TypeError, ValueError): return None
num = lambda b: int(b[3:], 16)
def scan(a):   # one shard of one build: owner, company, share
    o, i = a; d = store.get(o); F, T, S, P = [], [], [], []
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if not OWN.search(line): continue
        try: l = json.loads(line)
        except ValueError: continue
        f, t = l.get("from"), l.get("to")
        if not f or not t or f == t or not t.startswith("co_") or shard(t) != i or l.get("status") in ("ended", "historic"): continue   # each link is filed under both ends: counted once, under the company owned
        if l.get("type") == "holds_shares" and l.get("value") is not None: continue
        s = low(l)
        if s: F.append(num(f)); T.append(num(t)); S.append(s); P.append(f.startswith("pe_"))
    return np.array(F, "u8"), np.array(T, "u8"), np.array(S, "f4"), np.array(P, "?")
def main(only):
    names = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3}) if not only else only
    names = [b for b in names if not re.match(r"(resolve|accounts|cases|news|notices|address|contracts|licences|leifacts|exposure|znames|icij|failed)", b)] if not only else names   # builds that state no shares
    seed = {}
    for i in range(NS):
        d = store.get(f"src/graph/sanctions-v1/links/{i:03d}.jl.gz")
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            if '"sanctioned_as"' not in line: continue
            l = json.loads(line)
            if l.get("type") == "sanctioned_as" and l.get("from") and not LIMITS.match(l.get("list") or ""): seed.setdefault(l["from"], (l.get("list"), l.get("to")))
    canon = groups.load(); lead = lambda b: canon.get(b, b); print("listed on a list that freezes assets", len(seed), flush=True)
    keys = [(k, int(k[-9:-6])) for b in names for k in (f"src/graph/{b}/links/{i:03d}.jl.gz" for i in range(NS))]; R = []; n = 0
    with get_context("fork").Pool(int(os.environ.get("AT_ONCE", "4"))) as pool:
        for j, r in enumerate(pool.imap(scan, keys, chunksize=4)):
            n += len(r[0])
            if len(r[0]): R.append(r)
            if j % 2560 == 2559: print("files", j + 1, "of", len(keys), "stated shares", n, flush=True)
    F, T, S, P = (np.concatenate([r[k] for r in R]) for k in range(4)); R.clear()
    # one company under two official records is one company
    C = {num(a): num(b) for a, b in canon.items() if a.startswith("co_") and a != b}; ck = np.array(sorted(C), "u8"); cv = np.array([C[int(x)] for x in ck], "u8")
    def led(X, skip=None):
        if not len(ck): return X
        at = np.searchsorted(ck, X); at[at == len(ck)] = 0; hit = ck[at] == X
        if skip is not None: hit &= ~skip
        return np.where(hit, cv[at], X)
    F, T = led(F, P), led(T); keep = F != T; F, T, S, P = F[keep], T[keep], S[keep], P[keep]
    o = np.lexsort((-S, T, F)); F, T, S, P = F[o], T[o], S[o], P[o]; one = np.ones(len(F), bool); one[1:] = (F[1:] != F[:-1]) | (T[1:] != T[:-1]); F, T, S, P = F[one], T[one], S[one], P[one]   # an owner entered twice counts once, at its larger share
    o = np.argsort(T, kind="stable"); F, T, S, P = F[o], T[o], S[o], P[o]; print("owner and company pairs with a stated share", len(F), "companies", len(np.unique(T)), flush=True)
    listed = {num(lead(b)): (b, *v) for b, v in seed.items() if b.startswith("co_")}; people = {num(b): (b, *v) for b, v in seed.items() if b.startswith("pe_")}
    blocked = np.array(sorted(listed), "u8"); pb = np.array(sorted(people), "u8"); level = {}; start = np.flatnonzero(np.r_[True, T[1:] != T[:-1]]); owned = T[start]
    for step in range(1, 12):
        on = np.where(P, np.isin(F, pb), np.isin(F, blocked)); tot = np.add.reduceat(np.where(on, S, 0), start); new = owned[(tot >= 50) & ~np.isin(owned, blocked)]
        if not len(new): break
        for x in new: level[int(x)] = step
        blocked = np.union1d(blocked, new); print("step", step, "companies more", len(new), flush=True)
    # the ones on a list themselves are said to be so; the others are the gain
    on = np.where(P, np.isin(F, pb), np.isin(F, blocked)); W = Writer("exposure-v1", ["links"]); W.allow_shrink = True; st = collections.Counter(); day = time.strftime("%Y-%m-%d"); by = collections.defaultdict(list); lv = np.array(sorted(level), "u8")
    for i in np.flatnonzero(on & np.isin(T, lv)): by[int(T[i])].append((float(S[i]), int(F[i]), bool(P[i])))
    name = lambda x, p=False: ("pe_" if p else "co_") + f"{x:016x}"
    def tops(x, seen):   # the listed parties at the top, and the way there
        out = []
        for s, f, p in sorted(by.get(x, ()), reverse=True):
            if f in seen: continue
            if (f in people if p else f in listed): out.append([(name(f, p), s, (people if p else listed)[f][1])])
            elif not p and level.get(f, 99) < level.get(x, 0): out += [[*t, (name(f), s, None)] for t in tops(f, seen | {f})[:3]]
        return out
    for x, step in level.items():
        b = name(x); G = tops(x, {x})
        if not G: st["no way shown"] += 1; continue
        t = G[0]; root = t[0][0]; share = min(100.0, sum(s for s, _, _ in by[x]))
        rec = {"from": b, "to": root, "type": "sanctions_exposure_via_ownership", "level": step, "path": [q[0] for q in t] + [b], "share_at_least": round(share, 2), "how": f"owned at least {share:g}% by {'parties' if len({g[0][0] for g in G}) > 1 else 'a party'} on a sanctions list" + ("" if step == 1 else ", through other companies"),
               "owners": [{"owner": name(f, p), "share_at_least": round(s, 2)} for s, f, p in sorted(by[x], reverse=True)[:8]], "listed_owners": sorted({g[0][0] for g in G})[:8], "list": t[0][2], "basis": "buckingham_infers", "state": "flagged", "conf": 0.9 if step == 1 else 0.85, "method": "ownership_50pct_aggregate", "ev": {"src": "buckingham-exposure", "seen": day}}
        W.put("links", b, rec); W.put("links", root, rec); st["companies"] += 1; st[f"step_{step}"] += 1; st["several_listed_owners"] += len({g[0][0] for g in G}) > 1; st["list_" + str(t[0][2])] += 1
    st["listed_companies"] = len(listed); st["listed_people_with_an_official_number"] = len(people); W.close(dict(st)); print(dict(st), flush=True)
if __name__ == "__main__": main(sys.argv[1:])
