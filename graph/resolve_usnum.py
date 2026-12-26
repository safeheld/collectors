"""resolve-usnum-v1: an American company's global ID (LEI) names the register it stands in and its number there. Where we hold that register, the two records are joined by that number: Florida, New York, Pennsylvania, Virginia, Colorado, Texas,
District of Columbia, Iowa, Alaska, Oregon, and for banks the federal deposit insurance number and the Federal Reserve number. A join by number is surer than one by name; still, the two names must share a word that means something, because a number
can be typed wrong. Buckingham inference, labelled as such. Prints counts only.   Usage: resolve_usnum.py [count]"""
import collections, gzip, json, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
REG = {"RA000603": "US-FL", "RA000628": "US-NY", "RA000632": "US-PA", "RA000639": "US-VA", "RA000599": "US-CO", "RA000637": "US-TX-SOS", "RA000601": "US-DC", "RA000606": "US-IA", "RA000594": "US-AK", "RA000631": "US-OR", "RA000744": "US-FDIC", "RA000748": "US-RSSD"}
BUILDS = ("us-v1", "us2-v1", "reg2-v1", "fl-v1", "nyall-v1", "usbank-v1", "usfin-v1"); DRY = "count" in sys.argv; SCH = tuple(f'"id":"{s}:' for s in REG.values())
DULL = {"LLC", "INC", "CORP", "CORPORATION", "COMPANY", "LTD", "LIMITED", "THE", "AND", "OF", "LP", "LLP", "GROUP", "HOLDINGS", "HOLDING", "L", "C", "P", "CO", "INCORPORATED", "PARTNERSHIP", "BANK", "NATIONAL", "ASSOCIATION", "TRUST", "FUND"}
def num(s, v): v = str(v).split("-")[0] if s == "US-OR" else str(v); return re.sub(r"[^A-Z0-9]", "", v.upper()).lstrip("0")
def words(n): return {w for w in norm(n) if w not in DULL and len(w) > 1} or set(norm(n))
def rd(b, k, i): d = store.get(f"src/graph/{b}/{k}/{i:03d}.jl.gz"); return gzip.decompress(d).decode().split("\n") if d else []
def lei(i):
    out = []
    for l in rd("uk-v1", "entities", i):
        if '"src":"gleif"' not in l or '"country":"US' not in l: continue
        e = json.loads(l)
        for x in (e.get("ids") or [])[1:]:
            ra, _, v = str(x).partition(":"); s = REG.get(ra)
            if s and len(num(s, v)) >= (1 if s in ("US-FDIC", "US-RSSD") else 3): out.append((f"{s}:{num(s, v)}", e["bid"], e.get("name")))
    return out
def ids(t):
    out = []
    for l in rd(t[0], "ids", t[1]):
        if not l or not l.startswith("{") or not any(s in l for s in SCH): continue
        r = json.loads(l); s, _, v = r["id"].partition(":"); k = f"{s}:{num(s, v)}"
        if k in LEI: out.append((k, r["bid"]))
    return out
def names(t): return [(e["bid"], e.get("name"), e.get("kind")) for l in rd(t[0], "entities", t[1]) if l and l[l.find('"bid":"') + 7:][:19] in WANT for e in [json.loads(l)]]
if __name__ == "__main__":
    ctx = get_context("fork"); st = collections.Counter(); LEI, WANT = collections.defaultdict(list), {}
    with ctx.Pool(6) as p:
        for r in p.imap_unordered(lei, range(NS)):
            for k, b, n in r: LEI[k].append((b, n)); st["LEI records with a number in a register we hold"] += 1
    T = [(b, i) for b in BUILDS for i in range(NS)]; P = set()
    with ctx.Pool(6) as p:
        for r in p.imap_unordered(ids, T, chunksize=4): P |= set(r)
    WANT = {b for _, b in P}; NAME = collections.defaultdict(set)
    with ctx.Pool(6) as p:
        for r in p.imap_unordered(names, T, chunksize=4):
            for b, n, k in r: NAME[b].add(n)
    W = None if DRY else Writer("resolve-usnum-v1", ["links"]); seen = time.strftime("%Y-%m-%d"); by = collections.defaultdict(set)
    for k, b in P: by[k].add(b)
    for k, B in by.items():
        for lb, ln in LEI[k]:
            fit = [b for b in B if b != lb and any(words(ln) & words(n) for n in NAME[b] if n)]
            if not fit: st["number the same, names share nothing: not joined " + k.split(":")[0]] += bool([b for b in B if b != lb]); continue
            if len(LEI[k]) > 1 and not any(norm(ln) == norm(n) for b in fit for n in NAME[b] if n): st["several global IDs give one number and the name differs: not joined"] += 1; continue
            for b in fit:
                st["joined " + k.split(":")[0]] += 1; l = {"from": lb, "to": b, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.97, "method": "lei_registry_number", "ev": {"src": "buckingham-resolver", "seen": seen, "id": k}}
                if W: W.put("links", lb, l); W.put("links", b, l)
    print(dict(st), flush=True)
    if W and sum(v for k, v in st.items() if k.startswith("joined")) < 10_000: raise SystemExit("too few: nothing written")
    if W: W.close({k: int(v) for k, v in st.items()})
