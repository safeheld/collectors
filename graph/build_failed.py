"""Directors and owners who also ran a company that failed. Starts from companies in insolvent liquidation, administration or a court
reorganisation (official gazettes), finds the people who directed or controlled them, and marks the other live companies the same
people run now. A person counts as the same only on an official ID or on full name plus birth date; where only the birth month is
known, common names are left out. A Buckingham inference, shown with the failed company, the person's role and the dates."""
import collections, datetime, gzip, os, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
DAY = time.strftime("%Y-%m-%d"); SINCE = (datetime.date.today() - datetime.timedelta(days=365 * 6)).isoformat()
BAD = {"insolvent_liquidation": 0, "compulsory_liquidation": 0, "administration": 1, "receivership": 1, "court_reorganisation": 2, "insolvency_proceeding": 1}
PEOPLE = ("uk-v1", "fr-v1", "cz-v1", "lv-v1", "no-v1", "ro-v1", "ee-v1"); EVENTS = ("notices-v1", "es-v1", "lv-v1")
def lines(b, kind, i):
    d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz"); return gzip.decompress(d).decode().split("\n") if d else []
F, P, N, NEED = {}, {}, set(), set()
def failed(t):
    b, i = t; out = {}
    for x in lines(b, "links", i):
        if '"type":"event"' not in x: continue
        l = json.loads(x)
        if l.get("event") in BAD and (l.get("from_date") or "") >= SINCE and "overturned" not in (l.get("outcome") or "") and "dismissed" not in (l.get("outcome") or ""):
            o = out.get(l["from"])
            if not o or l["from_date"] > o[1]: out[l["from"]] = (l["event"], l["from_date"], l.get("status"), (l.get("ev") or {}).get("url"), (l.get("ev") or {}).get("src"))
    return out
def people(t):   # who ran a failed company, up to two years before it failed or since
    b, i = t; out = []
    for x in lines(b, "links", i):
        if '"officer_of"' not in x and '"controls"' not in x and '"beneficial_owner_of"' not in x or '"from":"pe_' not in x: continue
        l = json.loads(x)
        if shard(l["from"]) != i or l.get("to") not in F or l.get("method") not in ("name+dob", "official_id"): continue
        f = F[l["to"]]; e = l.get("to_date")
        if e and e < str(int(f[1][:4]) - 2) + f[1][4:]: continue
        if (l.get("from_date") or "0") > f[1]: continue   # joined after it failed: a liquidator or a rescuer
        r = str(l.get("role") or "").lower()
        if any(w in r for w in ("liquid", "auditor", "commissaire", "revisor", "secretary", "cenzor", "insolv", "judiciaire")): continue
        out.append((l["from"], l["to"], l.get("role") or ("owner" if l["type"] != "officer_of" else "director")))
    return out
def others(t):   # the live companies the same people run now
    b, i = t; out = []
    for x in lines(b, "links", i):
        p = x.find('"from":"pe_')
        if p < 0 or x[p + 8:p + 27] not in P: continue
        l = json.loads(x)
        if l.get("type") not in ("officer_of", "controls", "beneficial_owner_of") or shard(l["from"]) != i or l.get("status") == "ended" or not l.get("to") or l["to"] in F: continue
        out.append((l["from"], l["to"], l.get("role") or ("owner" if l["type"] != "officer_of" else "director")))
    return out
def names(t):
    b, i = t; out, cnt, dead = {}, collections.Counter(), set()
    for x in lines(b, "entities", i):
        p = x.find('"bid":"'); k = x[p + 7:p + 26]
        if k in NEED:
            e = json.loads(x); out[k] = e.get("name")
            if k.startswith("co_") and any(w in str(e.get("status") or "").lower() for w in ("dissol", "struck", "closed", "cancel", "radi", "liquid", "ceased", "deleted")): dead.add(k)
        if b == "uk-v1" and '"kind":"person"' in x and N:
            n = " ".join(norm(json.loads(x).get("name")))
            if n in N: cnt[n] += 1
    return out, cnt, dead
def main():
    ctx = get_context("fork"); st = collections.Counter(); T = lambda bs: [(b, i) for b in bs for i in range(NS)]
    with ctx.Pool(4) as pool:
        for o in pool.imap_unordered(failed, T(EVENTS)): F.update(o)
    print("failed companies", len(F), flush=True)
    with ctx.Pool(4) as pool:
        for o in pool.imap_unordered(people, T(PEOPLE)):
            for p, c, r in o: P.setdefault(p, {})[c] = r
    print("people behind them", len(P), flush=True); O = collections.defaultdict(dict)
    with ctx.Pool(4) as pool:
        for o in pool.imap_unordered(others, T(PEOPLE)):
            for p, c, r in o: O[p][c] = r
    for p in [p for p in O if len(O[p]) + len(P[p]) > 40]: st["nominees_left_out"] += 1; del O[p]   # formation agents and nominee directors
    NEED.update(O); NEED.update(c for p in O for c in P[p]); NEED.update(c for p in O for c in O[p]); nm, dead = {}, set()
    with ctx.Pool(4) as pool:
        for o, _, d in pool.imap_unordered(names, T(PEOPLE + ("notices-v1",))): nm.update({k: v for k, v in o.items() if v and (k not in nm or not nm[k])}); dead |= d
    N.update(" ".join(norm(nm.get(p))) for p in O); cnt = collections.Counter()
    with ctx.Pool(4) as pool:
        for _, c, _ in pool.imap_unordered(names, T(("uk-v1",))): cnt.update(c)
    W = Writer("failed-v1", ["links"]); by = collections.defaultdict(list)
    for p, cs in O.items():
        if cnt[" ".join(norm(nm.get(p)))] > 6: st["common_names_left_out"] += 1; continue   # seven or more people of this name with different birth months
        for c, r in cs.items():
            if c in dead: continue
            for x, r0 in P[p].items(): by[c].append((F[x][1], p, r, x, r0))
    for c, L in by.items():
        L.sort(reverse=True); xs = list(dict.fromkeys(x[3] for x in L)); st["companies_marked"] += 1; st["links"] += len(xs[:5])
        for x in xs[:5]:
            d, p, r, _, r0 = next(y for y in L if y[3] == x); f = F[x]
            W.put("links", c, {"from": c, "to": x, "type": "shares_people_with_failed", "person": p, "person_name": nm.get(p), "role_here": r, "role_there": r0, "failed_name": nm.get(x), "event": f[0], "failed_on": d, "failed_status": f[2], "failed_total": len(xs),
                               "basis": "buckingham_infers", "conf": 0.8, "method": "same_person_name+birth", "ev": {"src": f[4], "url": f[3], "seen": DAY}})
    print("failed", dict(st), flush=True); W.close(dict(st))
if __name__ == "__main__": main()
