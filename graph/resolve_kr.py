"""resolve-kr-v1: South Korean companies on the pension service's list (krnps-v1, which prints only the first six digits of the business number) joined to the company that carries the whole number on another official list.
Joined where the name and those six digits agree and exactly one business number fits. Prints counts only.   Usage: resolve_kr.py [test]"""
import collections, gzip, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import groups
canon = groups.load(skip=("resolve-kr-v1",)); lead = lambda b: canon.get(b, b); st = collections.Counter()
FORM = re.compile(r"\(주\)|㈜|주식회사|\(유\)|유한회사|유한책임회사|\(재\)|재단법인|\(사\)|사단법인|합자회사|합명회사")
def nm(s): s = FORM.sub("", unicodedata.normalize("NFKC", str(s or ""))); return re.sub(r"[\s・.,()\-_&'\"/·]", "", s).upper()
def lines(b):
    for i in range(NS):
        d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
        for x in gzip.decompress(d).decode().split("\n") if d else []:
            if '"kind":"company"' in x: yield x
P = collections.defaultdict(list)
for x in lines("krnps-v1"):
    e = json.loads(x); k = nm(e.get("name")); six = str(e.get("brn_first6") or ""); st["on the pension list"] += 1
    if len(k) >= 2 and len(six) == 6: P[(six, k)].append(e["bid"])
print(dict(st), "different", len(P), flush=True); N = collections.defaultdict(dict)
for b in ("krins-v1", "krsell-v1", "reg6-v1", "licences-v1", "contracts-v1"):
    n = 0
    for x in lines(b):
        if '"KR-BRN:' not in x: continue
        e = json.loads(x); v = next((y[7:] for y in e.get("ids") or [] if str(y).startswith("KR-BRN:")), ""); q = (v[:6], nm(e.get("name")))
        if q in P: N[q].setdefault(v, e["bid"]); n += 1
    print(b, n, len(N), flush=True)
W = writer("resolve-kr-v1") if TEST else core.Writer("resolve-kr-v1", ["links"])
for q, bids in P.items():
    H = N.get(q) or {}
    if not H: st["no full number found"] += len(bids); continue
    if len(H) > 1: st["several numbers fit"] += len(bids); continue
    t = next(iter(H.values()))
    for f in bids:
        if f == t or lead(f) == lead(t): continue
        l = {"from": f, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.95, "method": "country+registration_number", "ev": {"src": "buckingham-resolver", "seen": DAY, "key": "same name, and the same first six digits of the business number"}}
        W.put("links", f, l); st["joined"] += 1
        if shard(f) != shard(t): W.put("links", t, l)
print(dict(st), flush=True); W.close(dict(st))
