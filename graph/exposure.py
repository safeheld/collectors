"""Companies owned 50% or more by parties on a list that freezes assets, worldwide, whether or not the company itself is on any list.
The rule is the US Treasury's (OFAC, revised guidance of 13 August 2014, FAQ 398 and 401): the shares of all blocked owners are added together, directly or through companies that are themselves
owned 50% or more by blocked parties; control without ownership does not count. Shares are the registers' own: a band counts at its lower end, a share nobody states does not count, an owner that
has left or that an old publication names does not count. Lists that only restrict certain dealings (US export, securities and import lists) do not count. The service works the same rule out live for one
company at a time (ownedByListed); this job does it for every company at once, so that lists, alerts and totals can use it.
Second mode, "export": the same calculation for the US export rule (Bureau of Industry and Security, "Affiliates Rule", 90 FR 47201 of 30 September 2025; 15 CFR 744.11(a)(1), 744.21(a)(3), 744.8(a)(2) and supplement no. 8 to part 744):
a foreign company owned 50% or more, directly or indirectly, individually or in aggregate, by parties on the Entity List, on the Military End-User List, or on the Treasury's SDN list under the programmes 744.8(a)(1) names, or by companies so owned.
Stayed until 9 November 2026 (90 FR 50857), then until 10 January 2027 (91 FR 70789). It is written to a build of its own, exposure-export-v1, with a link type of its own, and never touches exposure-v1.
The two Commerce lists print no company numbers, so their parties come from export_names.py (same name, same country, to confirm) and every result that needs such a tie says so.
Usage: exposure.py [export] [count] [build ...]   (no builds named: every build of the graph; count: nothing is saved)"""
import collections, gzip, json, os, re, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *; import groups
from multiprocessing import get_context
LIMITS = re.compile(r"^(OFAC-CONS|UFLPA|US-)"); OWN = re.compile(r'"type":\s*"(?:controls|beneficial_owner_of|holds_shares)"'); BAND = re.compile(r"(\d+)-to-(\d+)")
# the export rule: which lists count as the listed parent. A list is added or taken off here and nowhere else
EXPORT = ("US-EL", "US-MEU", "OFAC-SDN"); EXPORT_ONLY = ("US-EL", "US-MEU")
EAR_744_8 = {"BELARUS-EO14038", "BELARUS", "RUSSIA-EO14024", "UKRAINE-EO13660", "UKRAINE-EO13661", "UKRAINE-EO13662", "UKRAINE-EO13685", "FTO", "SDGT", "NPWMD", "ILLICIT-DRUGS-EO14059", "SDNT", "SDNTK", "TCO"}   # 15 CFR 744.8(a)(1)
NUMBER = {"lei_registry_number", "country+registration_number", "country+registry_number", "official_id_crossref"}   # one company under two records, joined by an official number; every other method of groups.py rests on the name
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
def shards(b, kind="links"):   # every line of one kind of a build
    for i in range(NS):
        d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz")
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            if line: yield line
def rule(F, T, S, P, blocked, pb):   # the shares of all blocked owners added together, one step down at a time, until nothing more is reached. T is in order
    level = {}; start = np.flatnonzero(np.r_[True, T[1:] != T[:-1]]); owned = T[start]
    for step in range(1, 12):
        on = np.where(P, np.isin(F, pb), np.isin(F, blocked)); tot = np.add.reduceat(np.where(on, S, 0), start); new = owned[(tot >= 50) & ~np.isin(owned, blocked)]
        if not len(new): break
        for x in new: level[int(x)] = step
        blocked = np.union1d(blocked, new)
    return level, blocked
def once(F, T, S, P, *more):   # an owner entered twice counts once, at its larger share; then in the order of the company owned
    o = np.lexsort((-S, T, F)); one = np.ones(len(F), bool); f, t = F[o], T[o]; one[1:] = (f[1:] != f[:-1]) | (t[1:] != t[:-1]); o = o[one]; o = o[np.argsort(T[o], kind="stable")]
    return [X[o] for X in (F, T, S, P, *more)]
def main(only, export=False, dry=False):
    global OWN
    if export: OWN = re.compile(OWN.pattern.replace("holds_shares", "holds_shares|parent_of"))   # and the group companies a listed parent names in its own yearly report, where the report states the share
    names = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3}) if not only else only
    names = [b for b in names if not re.match(r"(resolve|accounts|cases|news|notices|address|contracts|licences|leifacts|exposure|znames|icij|failed)", b)] if not only else names   # builds that state no shares
    seed = {}; ties = collections.defaultdict(dict)
    if export: programmes = {e["bid"]: set(re.split(r",\s*", e.get("programs") or "")) for e in map(json.loads, shards("sanctions-v1", "entities")) if e.get("list") == "OFAC-SDN"}
    for line in shards("sanctions-v1"):
        if '"sanctioned_as"' not in line: continue
        l = json.loads(line)
        if l.get("type") != "sanctioned_as" or not l.get("from"): continue
        if not export:
            if not LIMITS.match(l.get("list") or ""): seed.setdefault(l["from"], (l.get("list"), l.get("to")))
        elif l.get("list") in EXPORT and (l["list"] != "OFAC-SDN" or programmes.get(l.get("to"), set()) & EAR_744_8): ties[l["from"]][l["to"]] = (l["list"], "official number", 1.0)
    if export:
        for l in map(json.loads, shards("exposure-export-names-v1")):
            if l.get("type") == "named_on_export_list" and l.get("list") in EXPORT and l["to"] not in ties[l["from"]]: ties[l["from"]][l["to"]] = (l["list"], "name", l["conf"])
        order = {x: n for n, x in enumerate(EXPORT)}; seed = {b: min(((l, t) for t, (l, _, _) in L.items()), key=lambda v: order[v[0]]) for b, L in ties.items() if L}
    canon = groups.load(); lead = lambda b: canon.get(b, b); print("listed on a list " + ("the export rule names" if export else "that freezes assets"), len(seed), dict(collections.Counter(v[0] for v in seed.values())) if export else "", flush=True)
    keys = [(k, int(k[-9:-6])) for b in names for k in (f"src/graph/{b}/links/{i:03d}.jl.gz" for i in range(NS))]; R = []; n = 0; told = set()
    with get_context("fork").Pool(int(os.environ.get("AT_ONCE", "4"))) as pool:
        for j, r in enumerate(pool.imap(scan, keys, chunksize=4)):
            n += len(r[0])
            if len(r[0]): R.append(r); told.add(keys[j][0].split("/")[2])
            if j % 2560 == 2559: print("files", j + 1, "of", len(keys), "stated shares", n, flush=True)
    F, T, S, P = (np.concatenate([r[k] for r in R]) for k in range(4)); R.clear()
    # one company under two official records is one company
    ck, cv = canon.arrays("co_"); m_ = ck != cv; ck, cv = ck[m_], cv[m_]
    def led(X, skip=None):
        if not len(ck): return X
        at = np.searchsorted(ck, X); at[at == len(ck)] = 0; hit = ck[at] == X
        if skip is not None: hit &= ~skip
        return np.where(hit, cv[at], X)
    raw = (F, T, S, P) if export else None
    F, T = led(F, P), led(T); keep = F != T
    if export: raw = tuple(X[keep] for X in (*raw, F, T))
    F, T, S, P = once(F[keep], T[keep], S[keep], P[keep]); print("owner and company pairs with a stated share", len(F), "companies", len(np.unique(T)), flush=True)
    listed = {num(lead(b)): (b, *v) for b, v in seed.items() if b.startswith("co_")}; people = {num(b): (b, *v) for b, v in seed.items() if b.startswith("pe_")}
    blocked = np.array(sorted(listed), "u8"); pb = np.array(sorted(people), "u8"); level, blocked = rule(F, T, S, P, blocked, pb)
    for step, n in sorted(collections.Counter(level.values()).items()): print("step", step, "companies more", n, flush=True)
    if export: return write_export(F, T, S, P, raw, level, blocked, pb, ties, people, canon, sorted(told), dry)
    # the ones on a list themselves are said to be so; the others are the gain
    on = np.where(P, np.isin(F, pb), np.isin(F, blocked)); W = Writer("exposure-v1", ["links"]) if not dry else None; st = collections.Counter(); day = time.strftime("%Y-%m-%d")
    if W: W.allow_shrink = True
    by = collections.defaultdict(list); lv = np.array(sorted(level), "u8")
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
        if W: W.put("links", b, rec); W.put("links", root, rec)
        st["companies"] += 1; st[f"step_{step}"] += 1; st["several_listed_owners"] += len({g[0][0] for g in G}) > 1; st["list_" + str(t[0][2])] += 1
    st["listed_companies"] = len(listed); st["listed_people_with_an_official_number"] = len(people); W and W.close(dict(st)); print(dict(st), flush=True)
def same(t):   # the joins between records of the companies looked at that rest on a number
    a = groups._file(t)[1].get("co_")
    if a is None: return []
    F, T, M = a; k = np.isin(M, [groups.MN[m] for m in NUMBER]) & np.isin(F, LOOKS); k[k] = np.isin(T[k], LOOKS); return list(zip(F[k].tolist(), T[k].tolist()))
def cards(t):   # country, standing and name of the companies looked at
    b, i = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); out = []
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if line[:11] != '{"bid":"co_' or int(line[11:27], 16) not in LOOK: continue
        e = json.loads(line); c = (e.get("country") or "")[:2].upper(); own = any(str(x).startswith((c + "-", "LEI:")) for x in e.get("ids") or [])
        out.append((int(line[11:27], 16), c, own, bool(e.get("ended") or e.get("dissolved")), [x for x in (e.get("name"), e.get("name_full"), e.get("name_en")) if x]))
    return out
def write_export(F, T, S, P, raw, level, blocked, pb, ties, people, canon, told, dry):
    global LOOK, LOOKS
    import export_names as X; lead = lambda b: canon.get(b, b); st = collections.Counter(); day = time.strftime("%Y-%m-%d"); name = lambda x, p=False: ("pe_" if p else "co_") + f"{x:016x}"; lv = np.array(sorted(level), "u8")
    at_top = collections.defaultdict(dict)   # leading record -> the listings it stands on
    for b, L in ties.items():
        if b.startswith("co_"): at_top[num(lead(b))].update({t: (*v, b) for t, v in L.items()})
    on = np.where(P, np.isin(F, pb), np.isin(F, blocked)); by = collections.defaultdict(list)
    for i in np.flatnonzero(on & np.isin(T, lv)): by[int(T[i])].append((float(S[i]), int(F[i]), bool(P[i])))
    # the same calculation once more on numbers alone: listed parties tied by an official number, and records joined to each other by an official number
    F0, T0, S0, P0, FL, TL = raw; near = np.isin(TL, lv) & np.where(P0, np.isin(FL, pb), np.isin(FL, blocked)); F0, T0, S0, P0 = F0[near], T0[near], S0[near], P0[near]
    K, L = canon.arrays("co_"); tops = np.array(sorted(at_top), "u8"); mem = np.isin(L, np.union1d(lv, tops)); of = dict(zip(K[mem].tolist(), L[mem].tolist())); LOOK = set(of) | set(level) | set(at_top) | set(F0[~P0].tolist()) | set(T0.tolist()); LOOKS = np.array(sorted(LOOK), "u8"); par = {}; print("reached", len(level), "records looked at", len(LOOK), flush=True)
    def root(x):
        while par.get(x, x) != x: x = par[x]
        return x
    with get_context("fork").Pool(int(os.environ.get("AT_ONCE", "4")), maxtasksperchild=64) as pool:
        for J in pool.imap_unordered(same, [(b, i) for b in groups.BUILDS for i in range(NS)], chunksize=8):
            for a, b in J:
                a, b = root(a), root(b)
                if a != b: par[max(a, b)] = min(a, b)
        by_no = np.array(sorted({root(num(b)) for b, L in ties.items() if b.startswith("co_") and any(h == "official number" for _, h, _ in L.values())}), "u8")
        f1 = np.array([x if p else root(x) for x, p in zip(F0.tolist(), P0.tolist())], "u8"); t1 = np.array([root(x) for x in T0.tolist()], "u8"); k = f1 != t1; sure = set()
        if k.any(): lone = rule(*once(f1[k], t1[k], S0[k], P0[k]), by_no, pb)[0]; sure = {of.get(m, m) for m in LOOK if root(m) in lone}
        com_top = {x for x, L in at_top.items() if any(v[0] in EXPORT_ONLY for v in L.values())}; none = np.zeros(0, "u8"); alone, com_all = rule(F, T, S, P, np.array(sorted(com_top), "u8"), none)   # reached by the two Commerce lists without the Treasury's
        print("joins on a number read; reached on numbers alone", len(sure), flush=True)
        told = sorted(set(told) | {"uk-v1"}); C = collections.defaultdict(list)
        for r in pool.imap_unordered(cards, [(b, i) for b in told for i in range(NS)], chunksize=8):
            for x, *c in r: C[of.get(x, x)].append(c)
    listed_names = {}
    for p in X.parties().values():
        for c in p["countries"]:
            for n in p["names"]:
                k = X.stem(c, n)
                if k[0]: listed_names.setdefault((c, k[0]), set()).add(k[1])
    by_com = collections.defaultdict(list)   # the same for the Commerce lists alone: a parent that is only on the Treasury's list may itself be owned by a party on the Entity List
    for i in np.flatnonzero(~P & np.isin(F, com_all) & np.isin(T, np.array(sorted(alone), "u8"))): by_com[int(T[i])].append((float(S[i]), int(F[i]), False))
    def ways(x, seen, by, level, top):   # the listed parties at the top, and the way there
        out = []
        for s, f, p in sorted(by.get(x, ()), reverse=True):
            if f in seen: continue
            if (f in people if p else f in top): out.append([(name(f, p), s)])
            elif not p and level.get(f, 99) < level.get(x, 0): out += [[*t, (name(f), s)] for t in ways(f, seen | {f}, by, level, top)[:6]]
        return out
    W = None if dry else Writer("exposure-export-v1", ["links"]); T1 = collections.defaultdict(collections.Counter)
    if W: W.allow_shrink = True
    for x, step in level.items():
        b = name(x); G = ways(x, {x}, by_com, alone, com_top) if x in alone else []; G += [g for g in ways(x, {x}, by, level, at_top) if g not in G]; R = C.get(x, []); own = collections.Counter(c for c, o, _, _ in R if c and o) or collections.Counter(c for c, *_ in R if c); c = own.most_common(1)[0][0] if own else None
        if not G: st["no way shown"] += 1; continue
        if c == "US": st["left out: a company of the United States, and the rule speaks of foreign companies"] += 1; continue
        up = {}
        for g in G:
            for t, (l, h, conf, rec) in at_top.get(num(g[0][0]), {}).items(): up[t] = {"company": g[0][0], "listing": t, "list": l, "tied_by": h, "conf": conf}
        L = sorted({v["list"] for v in up.values()}, key=EXPORT.index); G.sort(key=lambda g: min((EXPORT.index(v["list"]) for v in up.values() if v["company"] == g[0][0]), default=9)); g = G[0]; top = g[0][0]; share = min(100.0, sum(s for s, _, _ in by[x])); by_name = x not in sure
        also = any(k and k in listed_names and (f is None or f in listed_names[k] or None in listed_names[k]) for c2, _, _, N in R for n in N for k, f in [(lambda q: ((c2, q[0]) if q[0] else None, q[1]))(X.stem(c2, n))])
        say = "a party" if len({q[0][0] for q in G}) == 1 else "parties"; conf = round((0.9 if step == 1 else 0.85) * (min(.85, *(v["conf"] for v in up.values() if v["company"] == top)) if by_name else 1), 2)
        com = any(l in EXPORT_ONLY for l in L); com_name = com and all(v["tied_by"] == "name" for v in up.values() if v["list"] in EXPORT_ONLY)   # the shares may stand on the Treasury's numbers while the Commerce listing of the same parent stands on its name
        rec = {"from": b, "to": top, "type": "export_control_exposure_via_ownership", "level": step, "country": c, "lists": L, "listed_parents": sorted(up.values(), key=lambda v: (EXPORT.index(v["list"]), v["listing"]))[:12], "path": [q[0] for q in g] + [b], "path_shares": [round(q[1], 2) for q in g], "share_at_least": round(share, 2),
               "owners": [{"owner": name(f, p), "share_at_least": round(s, 2)} for s, f, p in sorted(by[x], reverse=True)[:8]], "how": f"owned at least {share:g}% by {say} on a list the US export rule names" + ("" if step == 1 else ", through other companies") + (". A tie in the chain rests on the same legal name and country, not on an official number: confirm it is the same company" if by_name else ". The ownership rests on official numbers through the Treasury's list; that a parent is also the party on the Commerce Department's list rests on the same legal name and country: confirm it" if com_name else ""),
               "rests_on_name_join": by_name, "commerce_list_tie_by_name": com_name if com else None, "by_commerce_lists_alone": x in alone, "own_name_on_a_list": also, "ended": bool(R) and all(e for _, _, e, _ in R) or None, "rule": "90 FR 47201", "worked_out": day, "basis": "buckingham_infers", "state": "to_confirm" if by_name else "flagged", "conf": conf, "method": "ownership_50pct_aggregate", "ev": {"src": "buckingham-exposure-export", "seen": day}}
        if W: W.put("links", b, rec); W.put("links", top, rec)
        n = "name" if by_name else "numbers"; st["companies"] += 1; st[f"step_{step}"] += 1; st["rests on a name join" if by_name else "rests on numbers only"] += 1; st["own name is also on a list: may itself be listed"] += also; st["ended companies"] += bool(rec["ended"]); st["several listed owners"] += say == "parties"
        st["ownership on numbers through the Treasury's list, Commerce listing of the parent by name"] += com_name and not by_name; st["with a Commerce list parent"] += com; st["owned 50% by Commerce list parties alone"] += x in alone
        T1["country, any list"][(c or "not stated", n)] += 1; T1["parent on: " + " + ".join(L)][("", n)] += 1
        if com: T1["country, with a Commerce list parent"][(c or "not stated", n)] += 1
    st["listed companies counted as parents"] = len(at_top); print(json.dumps(dict(st), indent=1), flush=True)
    for h, t in T1.items(): print(h); [print(f"  {k:12} numbers only {t[(k, 'numbers')]:5}  name join {t[(k, 'name')]:5}") for k in sorted({k for k, _ in t}, key=lambda k: -t[(k, "numbers")] - t[(k, "name")])]
    if W: W.close({**dict(st), "rule": {"cite": "90 FR 47201 (30 September 2025), 15 CFR 744.8(a)(2), 744.11(a)(1), 744.21(a)(3)", "on_hold_until": "2027-01-10", "hold": "91 FR 70789 (9 November 2026)", "lists": EXPORT}})
if __name__ == "__main__": A = sys.argv[1:]; main([a for a in A if a not in ("export", "count")], "export" in A, "count" in A)
