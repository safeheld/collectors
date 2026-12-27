"""jplic-v1: who signs for Japanese construction and real-estate companies (registers/jp_licences.py), placed on the company's own record in the national register of corporate numbers.
A licence carries no corporate number, so a company is placed only where its full name and its town, or its full name and prefecture, belong to exactly one live company of the register; the rest is left out and counted.
Buckingham places it, the ministry names the person. Prints counts only.   Usage: build_jplic.py [test]"""
import collections, gzip, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from concurrent.futures import ProcessPoolExecutor
OLD = str.maketrans("髙﨑濵濱邊邉齋齊澤國廣櫻眞證德惠榮龍嶋冨", "高崎浜浜辺辺斎斉沢国広桜真証徳恵栄竜島富")   # older ways of writing the same character
sq = lambda x: re.sub(r"[\s・･.,，．。’'’\-‐－ー]", "", unicodedata.normalize("NFKC", str(x or ""))).translate(OLD).upper()
town = lambda x: re.sub(r"^.+?郡", "", sq(x))
K, st = {}, collections.Counter()
new = {}
for k, _ in store.ls("src/reg/jp-licences/"):
    m = re.search(r"/(con|re)-(\d\d)\.(\d{6})\.tsv\.gz$", k)
    if m and (m[1], m[2]) not in new or m and new[(m[1], m[2])][0] < m[3]: new[(m[1], m[2])] = (m[3], k)
for (kind, p), (mon, k) in sorted(new.items()):
    for line in gzip.decompress(store.get(k)).decode().split("\n"):
        if line: key, no_, nm, who, pref, city = line.split("\t"); K[(kind, key)] = (no_, nm, who, pref, city, mon); st["licences read"] += 1
want = {sq(v[1]) for v in K.values()}; print("files", len(new), dict(st), "names", len(want), flush=True)
def scan(i):
    d = store.get(f"src/graph/jp-v1/entities/{i:03d}.jl.gz"); out = []
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if not l: continue
        e = json.loads(l)
        if str(e.get("status")) != "active": continue
        n = sq(e.get("name"))
        if n in want: out.append((n, e.get("region") or "", town(e.get("city")), e["bid"]))
    return out
AT, PR = collections.defaultdict(set), collections.defaultdict(set)
with ProcessPoolExecutor(4, mp_context=__import__("multiprocessing").get_context("fork")) as ex:
    for L in ex.map(scan, range(NS)):
        for n, p, c, b in L: AT[(n, p, c)].add(b); PR[(n, p)].add(b)
W = writer("jplic-v1"); seen = set(); WHAT = {"con": "Construction licence", "re": "Real-estate broker licence"}; both = set()
for (kind, key), (no_, nm, who, pref, city, mon) in K.items():
    n = sq(nm); c = AT.get((n, pref, town(city))) or set(); m = "country+legal_name+town"
    if len(c) != 1: c = PR.get((n, pref)) or set(); m = "country+legal_name+prefecture"
    if len(c) != 1: st["several companies of that name" if c else "not found in the register"] += 1; continue
    b = next(iter(c)); st["placed by " + m.split("+")[-1]] += 1
    if len(who) < 2: st["no representative named"] += 1; continue
    w = re.sub(r"\s+", "", who).translate(OLD); x = person_bid(f"JP-LOCAL:{b}|{w}"); ev = {"src": "jp-mlit", "seen": f"{mon[:4]}-{mon[4:]}", "url": "https://etsuran2.mlit.go.jp/TAKKEN/", "record": f"{WHAT[kind]}: {no_}"}
    if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": who, "country": "JP", "method": "unresolved_local"})
    if (x, b) in both: continue
    both.add((x, b)); link(W, {"from": x, "to": b, "type": "officer_of", "role": "Representative (signs for the company)", "status": "active", "as_of": f"{mon[:4]}-{mon[4:]}", "basis": "source_states", "conf": 0.9, "method": m, "ev": ev})
st["companies with their representative named"] = len({b for _, b in both})
if not TEST and len(new) == 94 and st["companies with their representative named"] < 200000: raise SystemExit("too few companies placed: nothing written")
W.close(dict(st))
