"""resolve-conduct-v1: companies that a conduct source names without an official number (Norway's Council on Ethics, American parents of polluting plants, suppliers of weapons, complaints under the OECD rules, palm oil mills, Canada's forced labour reports, employers named by the UK)
joined to the one company of that name whose shares or bonds are traded. The Council's companies have rules of their own (council.py): it writes the stock market's short names, seldom the country, and often a name since changed. The Global LEI Foundation publishes which LEI issued which security (CC0, daily). These sources mostly name large parents, so the rivals for a name are the traded companies only.
Joined where country (if the source gives one) and whole name with its legal form belong to exactly one of them. Nothing is joined when two fit.
Prints counts only.   Usage: resolve_conduct.py [test]"""
import collections, csv, gzip, io, json, os, re, sys, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from legalname import legal, words
csv.field_size_limit(1 << 26); st = collections.Counter(); UA = {"User-Agent": "Buckingham-Intelligence/1.0"}
SRC = ["noethics-v1", "usparentenv-v1", "euarms-v1", "weapbuy-v1", "ukncp-v1", "palmmills-v1", "cascalca-v1", "uknmw-v1"]; LISTED_ONLY = {"noethics-v1"}
def fetch(u, f):
    if not os.path.exists(f): urllib.request.urlretrieve(u, f)
    return zipfile.ZipFile(f)
def key(c, n):
    s, f = legal(c, n) or ("", ""); return " ".join(w for w in (s or "").split() if w not in ("THE", "AND")), f or ""
F = []
for b in SRC:
    for i in range(NS):
        d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
        for x in gzip.decompress(d).decode().split("\n") if d else []:
            if '"unresolved"' in x:
                e = json.loads(x)
                if e.get("kind") == "company" and e.get("name"): F.append((b, str(e.get("country") or "")[:2], e))
st["names without a number"] = len(F)
import council; NC = [(b, e) for s_, b, e in ((s_, e["bid"], e) for s_, _, e in F if s_ in LISTED_ONLY)]; F = [x for x in F if x[0] not in LISTED_ONLY]; PLACES = collections.defaultdict(set); CN_ = council.Holders([e["name"] for _, e in NC])
for i in range(NS):
    d = store.get(f"src/graph/noethics-v1/links/{i:03d}.jl.gz")
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        if x: l = json.loads(x); PLACES[l["from"]] |= set(l.get("places") or [])
u = json.load(urllib.request.urlopen(urllib.request.Request("https://isinmapping.gleif.org/api/v2/isin-lei", headers=UA), timeout=90))["data"][0]["attributes"]["downloadLink"]; z = fetch(u, "/tmp/isin.zip")
TRADED = {r[0] for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")) if len(r) >= 2 and len(r[0]) == 20}
u = json.load(urllib.request.urlopen(urllib.request.Request("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest", headers=UA), timeout=90))["data"]["lei2"]["full_file"]["csv"]["url"]; z = fetch(u, "/tmp/lei.zip")
R = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")); head = {n: i for i, n in enumerate(next(R))}
FIELDS = ["Entity.LegalName"] + [f"Entity.{a}.{b}.{k}" for k in range(1, 6) for a, b in (("OtherEntityNames", "OtherEntityName"), ("TransliteratedOtherEntityNames", "TransliteratedOtherEntityName"))]; NM = [(head[f], head.get(f + ".type")) for f in FIELDS if f in head]
A = [head[x] for x in ("LEI", "Entity.LegalJurisdiction", "Entity.LegalAddress.Country", "Entity.HeadquartersAddress.Country", "Entity.EntityStatus")]
WANT = {key(c, e["name"])[0] for _, c, e in F} | {key("US", e["name"])[0] for _, c, e in F if not c}; WANT.discard("")
H = collections.defaultdict(dict)   # name -> LEI -> (forms, countries, active)
for r in R:
    lei = r[A[0]]; lands = {r[A[1]][:2], r[A[2]], r[A[3]]} - {""}
    CN_.add(lei, [(r[i], t is not None and r[t] == "PREVIOUS_LEGAL_NAME") for i, t in NM], lands, lei in TRADED, r[A[4]])
    if lei not in TRADED: continue
    for i, t in NM:
        if not r[i] or t is not None and r[t] == "PREVIOUS_LEGAL_NAME": continue
        for c in lands | {"US"}:
            s, f = key(c, r[i])
            if s in WANT: H[s].setdefault(lei, (set(), lands, r[A[4]] == "ACTIVE"))[0].add(f)
import groups, leibid; canon = groups.load(skip=("resolve-conduct-v1",)); of = leibid.load(); lead = lambda b: canon.get(b, b)
W = writer("resolve-conduct-v1") if TEST else core.Writer("resolve-conduct-v1", ["links"])
def join(b, t, conf, why):
    l = {"from": b, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": conf, "method": "country+unique_legal_name", "ev": {"src": "buckingham-resolver", "seen": DAY, "key": why}}
    W.put("links", b, l)
    if shard(b) != shard(t): W.put("links", t, l)
# the Council's companies
HIT = {}; LEFT = []; EXTRA = {}
for b, e in NC:
    lei, past = council.find(CN_, e["name"], PLACES[b])
    if lei: HIT[b] = (of(lei), .9 if past else .93, "the only company of that name with a global ID, traded companies first" + (", under its former name" if past else "")); st["council: joined by its LEI name"] += 1
    else: LEFT.append((b, e, lei))
REG = {}; WANT_ = {k for _, e, _ in LEFT for k, _ in council.asked(e["name"])}; first = re.compile("|".join(sorted({re.escape(max(k.split(), key=len)) for k in WANT_}) or ["$^"]))
for rb in ("sec-v1", "ww-v1", "twimp-v1", "cnlisted-v1", "jp-v1", "krins-v1", "palmmills-v1"):   # American filers with a ticker, Israel, Taiwan, China's listed companies, Japan; the palm oil mills' owners name Malaysian groups that have no LEI
    for i in range(NS):
        d = store.get(f"src/graph/{rb}/entities/{i:03d}.jl.gz")
        for x in gzip.decompress(d).decode().split("\n") if d else []:
            if not first.search(x.upper()): continue
            x = json.loads(x)
            if x.get("kind") != "company" or x.get("one_person") or rb == "sec-v1" and not (x.get("tickers") or x.get("exchanges")): continue
            if any(str(z).startswith("IL-RC:56") for z in x.get("ids") or []): continue   # a foreign company's branch in Israel is not the company
            for n in {x.get("name"), x.get("name_en"), re.sub(r"[(（].*$", "", str(x.get("name_en") or ""))} - {None, ""}:
                if council.other_script(n): continue
                k, f = council.core(n)
                if k in WANT_: v = REG.setdefault(k, {}).setdefault(lead(x["bid"]), [set(), {(x.get("country") or {"palmmills-v1": "MY"}.get(rb, ""))[:2]}, bool(x.get("tickers") or x.get("listed")), "ACTIVE" if not re.search(r"(?i)dissol|struck|liquidat|closed", str(x.get("status") or "")) else "INACTIVE"]); v[0] |= f; v.append(f)
for b, e, was in LEFT:
    t = council.register(REG, e["name"], PLACES[b])
    if t: HIT[b] = (t, .9, "the only company of that name in the registers that write English names"); st["council: joined by a register's English name"] += 1
    else: st["council: two or more fit" if was is False or t is False else "council: nobody of that name held"] += 1
for b, (t, conf, why) in HIT.items():
    join(b, t, conf, why); g = lead(t)
    if g != t: join(b, g, conf, why); st["council: also joined to the record its company leads with"] += 1   # the service reads one join away: an opinion tied to the LEI record alone does not show on the national register's record
# the same company where American purchasing records hold it under a number of their own: the whole name with its form, the same country, one such record only
SEE = collections.defaultdict(set); BY = {}
for b, e in NC:
    if b in HIT:
        for k, f in council.asked(e["name"]):
            v = next((v for D in (CN_.now,) for i, v in D.get(k, {}).items() if of(i) == HIT[b][0]), None)
            if v and len(k.split()) >= 3 and "US" not in v[1]: BY[k] = (b, v)
rx = re.compile("|".join(sorted({re.escape(max(k.split(), key=len)) for k in BY}) or ["$^"]))
for i in range(NS):
    d = store.get(f"src/graph/contracts-v1/entities/{i:03d}.jl.gz")
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        if '"US-UEI:' not in x or not rx.search(x.upper()): continue
        x = json.loads(x); k, f = council.core(x.get("name"))
        if k in BY and str(x.get("country") or "")[:2] in BY[k][1][1] and f in BY[k][1][4:]: SEE[k].add(lead(x["bid"]))
for k, z in SEE.items():
    b = BY[k][0]; z -= {lead(HIT[b][0])}
    if len(z) == 1: join(b, next(iter(z)), .9, "the same whole name, legal form and country"); EXTRA[b] = next(iter(z)); st["council: also joined to its American purchasing record"] += 1
print("COUNCIL names", len(NC), "joined", len(HIT), flush=True)
if os.environ.get("KEEP_CHECK"):   # for the hand check of every join: kept in our own storage, never printed
    import numpy as np; K_, L_ = canon.arrays("co_"); T_ = {lead(t) for t, _, _ in HIT.values()}; m = np.isin(L_, np.array([int(x[3:], 16) for x in T_], "u8")); G_ = collections.defaultdict(list)
    for a, z in zip(K_[m].tolist(), L_[m].tolist()): G_[f"co_{z:016x}"].append(f"co_{a:016x}")
    store.put("src/checks/noethics-joins.json", json.dumps({b: {"name": e["name"], "to": HIT[b][0] if b in HIT else None, "why": HIT[b][2] if b in HIT else None, "extra": EXTRA.get(b), "lead": lead(HIT[b][0]) if b in HIT else None, "group": G_.get(lead(HIT[b][0]), [])[:400] if b in HIT else [], "found": {k: [[i, sorted(v[0]), sorted(v[1]), v[2], v[3]] for i, v in REG.get(k, {}).items()][:8] for k, _ in council.asked(e["name"])} if b not in HIT or HIT[b][0] == lead(HIT[b][0]) else None} for b, e in NC}, ensure_ascii=False).encode())
for src, c, e in F:
    s, f = key(c or "US", e["name"]); C = {k: v for k, v in H.get(s, {}).items() if not c or c in v[1]} if s else {}
    if not C: st[f"{src}: no traded company of that name"] += 1; continue
    if any(v[2] for v in C.values()): C = {k: v for k, v in C.items() if v[2]}
    same = [k for k, v in C.items() if f and f in v[0]]
    if len(same) == 1 and len(s) >= 4 and (c or len(C) == 1 or len(s.split()) >= 2): L, conf = same[0], .93 if c else .9
    elif len(C) == 1 and (src in LISTED_ONLY and len(s) >= 4 or c and len(s.split()) >= 2 and not f): L, conf = list(C)[0], .9
    else: st[f"{src}: more than one fits, or the legal form differs"] += 1; continue
    t = of(L); b = e["bid"]
    if not t or lead(b) == lead(t): st["joined already"] += 1; continue
    st["JOINED"] += 1; st[f"{src}: joined"] += 1
    l = {"from": b, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": conf, "method": "country+unique_legal_name", "ev": {"src": "buckingham-resolver", "seen": DAY, "key": "the only company of that name whose securities are traded"}}
    W.put("links", b, l)
    if shard(b) != shard(t): W.put("links", t, l)
print(dict(st), flush=True); W.close(dict(st))
