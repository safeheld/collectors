"""resolve-conduct-v1: companies that a conduct source names without an official number (Norway's Council on Ethics, American parents of polluting plants, suppliers of weapons, complaints under the OECD rules, palm oil mills, Canada's forced labour reports, employers named by the UK)
joined to the one company of that name whose shares or bonds are traded. The Global LEI Foundation publishes which LEI issued which security (CC0, daily). These sources mostly name large parents, so the rivals for a name are the traded companies only.
Joined where country (if the source gives one) and whole name with its legal form belong to exactly one of them. A name without its legal form is joined only from a source that names listed companies alone (the Council on Ethics). Nothing is joined when two fit.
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
u = json.load(urllib.request.urlopen(urllib.request.Request("https://isinmapping.gleif.org/api/v2/isin-lei", headers=UA), timeout=90))["data"][0]["attributes"]["downloadLink"]; z = fetch(u, "/tmp/isin.zip")
TRADED = {r[0] for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")) if len(r) >= 2 and len(r[0]) == 20}
u = json.load(urllib.request.urlopen(urllib.request.Request("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest", headers=UA), timeout=90))["data"]["lei2"]["full_file"]["csv"]["url"]; z = fetch(u, "/tmp/lei.zip")
R = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")); head = {n: i for i, n in enumerate(next(R))}
FIELDS = ["Entity.LegalName"] + [f"Entity.{a}.{b}.{k}" for k in range(1, 6) for a, b in (("OtherEntityNames", "OtherEntityName"), ("TransliteratedOtherEntityNames", "TransliteratedOtherEntityName"))]; NM = [(head[f], head.get(f + ".type")) for f in FIELDS if f in head]
A = [head[x] for x in ("LEI", "Entity.LegalJurisdiction", "Entity.LegalAddress.Country", "Entity.HeadquartersAddress.Country", "Entity.EntityStatus")]
WANT = {key(c, e["name"])[0] for _, c, e in F} | {key("US", e["name"])[0] for _, c, e in F if not c}; WANT.discard("")
H = collections.defaultdict(dict)   # name -> LEI -> (forms, countries, active)
for r in R:
    lei = r[A[0]]
    if lei not in TRADED: continue
    lands = {r[A[1]][:2], r[A[2]], r[A[3]]} - {""}
    for i, t in NM:
        if not r[i] or t is not None and r[t] == "PREVIOUS_LEGAL_NAME": continue
        for c in lands | {"US"}:
            s, f = key(c, r[i])
            if s in WANT: H[s].setdefault(lei, (set(), lands, r[A[4]] == "ACTIVE"))[0].add(f)
import groups, leibid; canon = groups.load(skip=("resolve-conduct-v1",)); of = leibid.load(); lead = lambda b: canon.get(b, b)
W = writer("resolve-conduct-v1") if TEST else core.Writer("resolve-conduct-v1", ["links"])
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
