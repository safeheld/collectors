"""uk-acc-officers-v1: who runs British companies, as named in the accounts they filed (registers/uk_acc_officers.py keeps the names of each day's filings in src/ch-officers/accounts/). For each company the officers of its newest filing are in
office on that balance sheet date; somebody named only in an earlier filing is kept as past. An officer who is also the registered owner of the same company (same surname, same first name or initial) is that person, not a second one. Companies
whose officers were read from the register itself (src/ch-officers/raw/) are left to that build. Prints counts only.   Usage: build_ukaccofficers.py [test <folder of .jl.gz files>]"""
import collections, glob, gzip, json, os, re, sys
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; st = collections.Counter()
def lines(f): return gzip.decompress(open(f, "rb").read() if f.startswith("/") else store.get(f)).decode().split("\n")
FILES = sorted(glob.glob(ARGS[0] + "/*.jl.gz")) if TEST else sorted(k for k, _ in store.ls("src/ch-officers/accounts/") if k.endswith(".jl.gz"))
if not FILES: raise SystemExit("no filings read yet: nothing written")
C = {}   # company number -> {balance sheet date: (file, officers)}
for f in FILES:
    for l in lines(f):
        if l: r = json.loads(l); C.setdefault(r["n"], {})[r["d"]] = (os.path.basename(f)[-16:-6], r["o"]); st["filings"] += 1
api = set()
if not TEST:
    for k in [k for p in ("src/ch-officers/raw/", "src/names/ch-officers/") for k, _ in store.ls(p) if k.endswith(".jl.gz")]:
        for l in lines(k):
            if l and not re.search(r',\[\](,|\]$)', l[:40]): api.add(l[2:l.index("\"", 2)].strip().upper())
for n in api & C.keys(): del C[n]; st["companies whose officers the register itself gave"] += 1
B = {company_bid("GB-CH", n): n for n in C}
def owners(i):   # people who control one of these companies
    d = store.get(f"src/graph/uk-v1/links/{i:03d}.jl.gz"); out = []
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if '"controls"' in l and '"pe_' in l:
            m = re.search(r'"to":\s?"(co_[0-9a-f]{16})"', l); p = re.search(r'"from":\s?"(pe_[0-9a-f]{16})"', l)
            if m and p and m.group(1) in B: out.append((m.group(1), p.group(1)))
    return out
def names(i):
    d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz"); out = []
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        m = re.search(r'"bid":\s?"(pe_[0-9a-f]{16})"', l)
        if m and m.group(1) in NEED: out.append((m.group(1), norm(json.loads(l)["name"])))
    return out
OWN = collections.defaultdict(set)
with get_context("fork").Pool(4) as pool:
    for r in pool.imap_unordered(owners, range(0, NS)):
        for b, p in r: OWN[b].add(p)
NEED = {p for s in OWN.values() for p in s}; NAME = {}
with get_context("fork").Pool(4) as pool:
    for r in pool.imap_unordered(names, range(0, NS)): NAME.update(r)
print("companies", len(C), "with a person as registered owner", len(OWN), "owners named", len(NAME), flush=True)
def same(a, b):   # "M T FINN" and "MARTIN THOMAS FINN"; never on a surname alone
    if len(a) < 2 or len(b) < 2 or a[-1] != b[-1] or len(a[-1]) < 2: return False
    x, y = a[0], b[0]; return x == y or (len(x) == 1 or len(y) == 1) and x[0] == y[0]
W = writer("uk-acc-officers-v1"); seen = set()
for b, n in B.items():
    D = C[n]; new = max(D); done = set(); st["companies"] += 1; st["companies with a director named"] += any("irector" in o[1] or o[1] in ("LLP member", "Trustee", "Chair", "Chief executive") for o in D[new][1])
    for d in sorted(D, reverse=True):
        f, L = D[d]
        for o in L:
            who, role, signed = person_name(o[0]) if o[0].count(",") == 1 else o[0], o[1], len(o) > 2; w = norm(who); k = " ".join(sorted(w))
            if k in done or len(w) < 2: continue
            done.add(k); org = is_org(who); hit = [] if org else [p for p in OWN.get(b, ()) if p in NAME and same(w, NAME[p])]
            if org: st["firms named as officers, left out"] += 1; continue
            if len(hit) == 1: x, meth, conf = hit[0], "same_company+surname+first_name", 0.85; st["officers who are also the registered owner"] += 1
            else:
                x, meth, conf = person_bid(f"GB-PERSON-LOCAL:{n}|{k}"), "unresolved_local", 0.5
                if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": meth})
            l = no({"from": x, "to": b, "type": "officer_of", "role": role, "as_of": d, "status": "active" if d == new else "historic", "signed_accounts": d if signed else None, "basis": "source_states", "conf": conf, "method": meth,
                    "ev": {"src": "uk-ch-accounts", "as_of": d, "seen": f if re.match(r"\d{4}-", f) else DAY, "url": f"https://find-and-update.company-information.service.gov.uk/company/{n}/filing-history?category=accounts"}})
            W.put("links", b, l); st["officers in post" if d == new else "officers named in an earlier filing"] += 1
            if shard(x) != shard(b): W.put("links", x, l)
if not TEST and st["companies"] < 50_000: raise SystemExit(f"only {st['companies']} companies: nothing written")
W.close(dict(st))
