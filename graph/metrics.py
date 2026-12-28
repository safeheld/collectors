"""Graph metrics for the CEO report: coverage (unique entities) and depth (how many companies carry ownership, officers,
licences, trade, risk, accounts or group links). Compact sorted tables and 4 worker processes, so it fits one runner at 150m+ entities.
Prints counts only. Writes src/graph/metrics.json."""
import gzip, json, os, re, sys, collections, time
from multiprocessing import get_context
import numpy as np
import one as ONE
sys.path.insert(0, os.path.dirname(__file__)); from core import *
builds = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3})
if os.environ.get("ONLY_LIVE"):   # count what the live version holds, not what has been built since
    live = set(json.loads(store.get("src/serve/meta4.0.json"))["builds"]); builds = [b for b in builds if b in live]; print("live builds", len(builds), flush=True)
present = {k for k, _ in store.ls("src/graph/")}
CC = {"FRANCE": "FR", "UNITED KINGDOM": "GB", "ENGLAND": "GB", "SCOTLAND": "GB", "WALES": "GB", "NORTHERN IRELAND": "GB", "ENGLAND AND WALES": "GB", "UK": "GB"}
def cc(e):
    c = str(e.get("country") or "").strip().upper()
    return CC.get(c, c[:2] if len(c) == 2 or re.match(r"[A-Z]{2}-[A-Z0-9]{1,3}$", c) else c) or None   # US-DE, CA-QC: the country
PRE = {"co_": 0, "pe_": 1}
def key(b):   # 62 bits of the ID plus 2 bits for its prefix
    try: return (int(b[3:19], 16) & ~3) | PRE.get(b[:3], 2)
    except (ValueError, TypeError): return None
def read(b, kind, i):
    p = f"src/graph/{b}/{kind}/{i:03d}.jl.gz"
    if p not in present: return
    d = store.get(p)
    if d is None: raise RuntimeError("listed but missing: " + p)
    for line in gzip.decompress(d).decode().split("\n"):
        if line: yield line
LISTED = ("usorg-", "usorgx-", "places", "pdlorg-", "krnps-", "catm-", "ustm-", "krshops-", "mxshops-", "ukfood-", "krins-", "fsq-", "udyam-", "coshops-", "ffi-")   # businesses that have a record of their own in a published list which is not a company register: counted on a line of their own
def ents(i):   # one shard over every build: an entity always lives in the shard of its ID
    kind, ctry, reg, lst, bad, own_n = {}, {}, set(), set(), 0, set()
    for b in builds:
        own = b.startswith(LISTED)
        for line in read(b, "entities", i):
            try: e = json.loads(line)
            except ValueError: bad += 1; continue
            k = key(e.get("bid"))
            if k is None: bad += 1; continue
            if e.get("one_person"):
                kind[k] = "one_person_business"   # counted apart: the number of companies never includes them
                if ONE.own_name(e, BRW): own_n.add(k)   # trades under his own name: a named person as well as a business
            kind.setdefault(k, e.get("kind")); c = cc(e)
            if e.get("identity") != "unresolved" and not e.get("historic"): reg.add(k)   # held in a register or list of its own today, not only named in somebody else's record or known from one old file
            elif own and not e.get("historic"): lst.add(k)
            if c: ctry[k] = c
    ks = np.fromiter(kind.keys(), dtype=np.uint64, count=len(kind)); o = np.argsort(ks); ks = ks[o]
    kn = sorted({str(x) for x in kind.values()}); cn = sorted(set(ctry.values())); ki = {x: n for n, x in enumerate(kn)}; ci = {x: n + 1 for n, x in enumerate(cn)}
    return (i, ks, kn, np.array([ki[str(kind[int(x)])] for x in ks], dtype=np.uint16), cn, np.array([ci.get(ctry.get(int(x)), 0) for x in ks], dtype=np.uint16), bad, np.array([2 if int(x) in reg else 1 if int(x) in lst else 0 for x in ks], dtype=np.uint8), len(own_n))
DIM = {"controls": (1, "to"), "holds_shares": (1, "to"), "beneficial_owner_of": (1, "to"), "officer_of": (2, "to"), "holds_licence": (4, "from"), "supervised_by": (4, "from"),
       "buys_from": (8, "both"), "government_contract": (8, "from"), "shipped_to": (8, "both"), "goods_trade": (8, "from"), "parent_of": (32, "to"), "ultimate_parent_of": (32, "to"), "branch_parent_of": (32, "from"),
       "event": (16, "from"), "consumer_complaints": (16, "from"), "sanctioned_as": (16, "from"), "sanctions_exposure_via_ownership": (16, "from"), "accounts": (64, "from"), "shares_people_with_failed": (16, "from"), "political_exposure": (16, "from"), "emissions": (128, "from")}
def pos(a):   # position in the entity table, or -1
    a = np.array(a, dtype=np.uint64); p = np.searchsorted(KEYS, a); p[p == len(KEYS)] = 0
    return np.where(KEYS[p] == a, p, -1)
def links(t):
    b, i = t; m, types, xt = collections.Counter(), collections.Counter(), collections.Counter()
    F, T, X, marks = [], [], [], collections.defaultdict(list)
    once = set() if b == "fr-v1" else None   # read in several passes: one office of one person counts once
    for line in read(b, "links", i):
        try: l = json.loads(line)
        except ValueError: m["bad_lines"] += 1; continue
        f, to = l.get("from"), l.get("to")
        try:
            if not f or shard(f) != i: continue      # count each link once (stored under its 'from' shard)
        except ValueError: m["bad_lines"] += 1; continue
        if once is not None:
            q = (f, to, l.get("role"), l.get("name"))
            if q in once: continue
            once.add(q)
        ty = l.get("type"); m["links"] += 1; types[ty] += 1; ev = l.get("ev") or {}
        if ev.get("src"): m["with_source"] += 1
        if ev.get("src") and (ev.get("seen") or ev.get("file") or l.get("valid_from") or l.get("first_seen")): m["with_source_and_date"] += 1
        m["basis_" + str(l.get("basis"))] += 1
        kf, kt = key(f), key(to) if to else None
        d = DIM.get(ty)
        if d:
            if d[1] != "to" and kf is not None: marks[d[0]].append(kf)
            if d[1] != "from" and kt is not None: marks[d[0]].append(kt)
        if kf is not None and kt is not None and ty != "holds_licence": F.append(kf); T.append(kt); X.append(ty)
    xp = np.zeros(0, dtype=np.int64)
    if F:
        pf, pt = pos(F), pos(T); ok = (pf >= 0) & (pt >= 0); ok &= (CT[pf] > 0) & (CT[pt] > 0) & (CT[pf] != CT[pt])
        for n in np.nonzero(ok)[0]: xt[X[n]] += 1
        m["cross_border_links"] += int(ok.sum()); xp = np.unique(np.concatenate([pf[ok], pt[ok]]))
    mk = {}
    for bit, a in marks.items(): p = pos(a); mk[bit] = np.unique(p[p >= 0])
    return b, m, types, xt, xp, mk
ctx = get_context("fork"); W = 4
print("builds", builds, flush=True)
parts = [None] * NS; bad = 0; OWN_NAMED = 0; BRW = ONE.br_words(store.get)
print("words of people's names in Brazil", bool(BRW), flush=True); kinds, ctrys = {}, {}
with ctx.Pool(W, maxtasksperchild=8) as pool:
    for i, ks, kn, kc, cn, cc_, bd, rg, on in pool.imap_unordered(ents, range(NS)):
        OWN_NAMED += on
        km = np.array([kinds.setdefault(x, len(kinds)) for x in kn] or [0], dtype=np.uint8); cm = np.array([0] + [ctrys.setdefault(x, len(ctrys) + 1) for x in cn], dtype=np.uint16)
        parts[i] = (ks, km[kc] if len(ks) else np.zeros(0, np.uint8), cm[cc_], rg); bad += bd
KEYS = np.concatenate([p[0] for p in parts]); KD = np.concatenate([p[1] for p in parts]); CT = np.concatenate([p[2] for p in parts]); LS = np.concatenate([p[3] for p in parts]); RG = LS == 2; LS = LS > 0; del parts
assert (KEYS[1:] > KEYS[:-1]).all()
print("entities", len(KEYS), "bad", bad, flush=True)
m, types, xb = collections.Counter(), collections.Counter(), collections.Counter(); depth = np.zeros(len(KEYS), dtype=np.uint8); xe = np.zeros(len(KEYS), dtype=bool)
with ctx.Pool(W, maxtasksperchild=32) as pool:
    for n, (b, a, ty, xt, xp, mk) in enumerate(pool.imap_unordered(links, [(b, i) for b in builds for i in range(NS)])):
        m.update(a); types.update(ty); xb.update(xt); xe[xp] = True
        for bit, p in mk.items(): depth[p] |= bit
        if n % 1000 == 0: print("link files", n, m["links"], flush=True)
co = KD == kinds.get("company", 255); total = int(co.sum())
import groups
canon = groups.load(); K_, L_ = canon.arrays("co_"); m_ = K_ != L_; low = np.uint64(0xFFFFFFFFFFFFFFFC)   # further records of a company already counted once
a, b = pos(K_[m_] & low), pos(L_[m_] & low); del K_, L_, m_; ok = (a >= 0) & (b >= 0); a, b = a[ok], b[ok]
np.bitwise_or.at(depth, b, depth[a])   # what every record of a company knows counts for the one company
np.logical_or.at(RG, b, RG[a]); np.logical_or.at(LS, b, LS[a]); named = co & ~LS; named[a] = False; named_only = int(named.sum())   # firms known only because another record names them: kept apart from the count of companies
first = co & RG; first[a] = False; unique = int(first.sum()); known = co & LS; known[a] = False; listed = int(known.sum()) - unique; one = int((KD == kinds.get("one_person_business", 255)).sum()); print("HEADLINE companies in registers", unique, "+ businesses on other lists", listed, "+ one-person businesses", one, "=", unique + listed + one, "| people", int((KD == kinds.get("person", 255)).sum()), "| sole traders under their own name", OWN_NAMED, flush=True); nz = depth[first]; has = lambda k: int(((nz & k) > 0).sum())
cnt = np.zeros(len(nz), dtype=np.uint8)
for k in range(8): cnt += (nz >> k) & 1
print("records", total, "unique companies", unique, "named only", named_only, flush=True)
D = {"companies": total, "unique_companies": unique, "businesses_on_lists": listed, "companies_and_businesses": unique + listed + one, "sole_traders_named": OWN_NAMED, "named_only": named_only, "with_any": int((cnt > 0).sum()), "with_ownership": has(1), "with_officers": has(2), "with_licence_or_supervision": has(4), "with_trade": has(8),
     "with_news_events_or_sanctions": has(16), "with_group_structure": has(32), "with_accounts": has(64), "with_emissions": has(128), "with_two_or_more": int((cnt >= 2).sum()), "with_three_or_more": int((cnt >= 3).sum())}
print("depth", D, flush=True)
kc = np.bincount(KD, minlength=len(kinds)); cc_n = np.bincount(CT[co], minlength=len(ctrys) + 1)
out = {"depth": D, "builds": builds, "entities": len(KEYS), "entity_kinds": {k: int(kc[v]) for k, v in kinds.items()}, "entities_with_country": int((CT > 0).sum()),
       "companies_by_country": dict(sorted(((c, int(cc_n[v])) for c, v in ctrys.items()), key=lambda x: -x[1])[:60]), "bad_entity_lines": bad,
       **dict(m), "link_types": dict(types), "cross_border_link_types": dict(xb), "entities_with_cross_border_link": int(xe.sum()),
       "pct_with_source_and_date": round(100 * m["with_source_and_date"] / max(m["links"], 1), 2),
       "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
store.put("src/graph/metrics.json", json.dumps(out).encode())
# coverage by country and by source, for the product's own coverage page
from sources import SOURCES, EVERY, ONE_DAY
cf = CT[first]; NAMES = {"ownership": 1, "officers": 2, "licences": 4, "trade": 8, "events": 16, "group_structure": 32, "accounts": 64, "emissions": 128}; allc = np.bincount(cf, minlength=len(ctrys) + 1); per = {n: np.bincount(cf[(nz & k) > 0], minlength=len(ctrys) + 1) for n, k in NAMES.items()}
rows = [{"country": c, "companies": int(allc[v]), **{n: int(a[v]) for n, a in per.items() if a[v]}} for c, v in ctrys.items() if allc[v]]
def when(b):   # the latest date on which the source itself was read, as each record states it
    d = ""
    for kind in ("links", "entities"):
        for i in (0, 1):
            for line in read(b, kind, i):
                if '"src":"buckingham' in line: continue
                x = re.search(r'"(?:seen|as_of)":\s?"(20\d\d-\d\d(?:-\d\d)?)', line)
                if x and x.group(1) > d: d = x.group(1)
    if d or b not in ("news-v1", "uk-hmrc-v1"): return d or None
    return json.loads(store.get(f"src/graph/{b}/meta.json")).get("built", "")[:10] or None   # rebuilt from the source itself each time
src = {}
for b in builds:
    if b not in SOURCES: continue
    n, c, g = SOURCES[b]; x = src.setdefault(n, {"source": n, "countries": None if c == "*" else c.split(), "gives": g, "last_read": None}); x["last_read"] = max(x["last_read"] or "", when(b) or "") or None
    if b in EVERY: x["read_every_days"] = min(EVERY[b], x.get("read_every_days") or 999); x["built"] = max(x.get("built") or "", (json.loads(store.get(f"src/graph/{b}/meta.json") or b"{}").get("built") or "")[:10])
    if b in ONE_DAY: x["one_day_copy"] = True
print("sources", len(src), "builds without a catalogue entry", [b for b in builds if b not in SOURCES and not b.startswith(("resolve", "exposure", "znames"))], "countries", len(rows), flush=True)
store.put("src/graph/coverage.json", json.dumps({"as_of": out["built"][:10], "companies": unique, "one_person_businesses": int(kc[kinds["one_person_business"]]) if "one_person_business" in kinds else 0, "businesses_on_lists": listed, "companies_and_businesses": unique + listed + one, "sole_traders_named": OWN_NAMED, "named_in_records_only": named_only, "company_records": total, "people": int(kc[kinds["person"]]), "relationships": m["links"], "cross_border_relationships": m["cross_border_links"], "countries": len([r for r in rows if r["companies"] >= 1000]),
    "by_country": sorted(rows, key=lambda r: -r["companies"]), "sources": sorted(src.values(), key=lambda x: (x["gives"], x["source"]))}, ensure_ascii=False).encode())
print(json.dumps({k: v for k, v in out.items() if not isinstance(v, dict)}), flush=True)
