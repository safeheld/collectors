"""wdlead-v1: chief executives, chairs, board members, managers, owners and parent companies of large companies worldwide, from Wikidata (CC0, edited by volunteers, so shown as that and never as a register's word). Only organisations that carry a
Legal Entity Identifier there, so each fact lands on exactly one company. The public query service allows about one question a minute: this asks one a minute. Prints counts only.   Usage: build_wdlead.py [test]"""
import collections, gzip, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign
UA = "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; harry@buckinghamcapitalconsulting.co.uk)"; last = [0]; st = collections.Counter()
PRE = "PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wikibase: <http://wikiba.se/ontology#> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX p: <http://www.wikidata.org/prop/> PREFIX ps: <http://www.wikidata.org/prop/statement/> PREFIX pq: <http://www.wikidata.org/prop/qualifier/> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
def fast(s):   # the University of Freiburg keeps a copy of the same data that answers large questions in seconds; where it is busy the Wikimedia service is asked, one question a minute
    for t in range(3):
        try: time.sleep(3 + 20 * t); r = json.loads(urllib.request.urlopen(urllib.request.Request("https://qlever.dev/api/wikidata", data=urllib.parse.urlencode({"query": PRE + s, "send": "5000000"}).encode(), headers={"User-Agent": UA, "Accept": "application/sparql-results+json"}), timeout=200).read())["results"]["bindings"]; st["answered fast"] += 1; return r
        except Exception as e: err = f"{type(e).__name__} {getattr(e, 'code', '')}"
    st["fast copy did not answer: " + err] += 1; return None
def q(s):
    if st["answered fast"] or sum(v for k, v in st.items() if k.startswith("fast copy did not")) < 2:
        r = fast(s)
        if r is not None: return r
    for t in range(6):
        time.sleep(max(0, last[0] + 63 - time.time())); last[0] = time.time()
        try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://query.wikidata.org/sparql", data=urllib.parse.urlencode({"query": s, "format": "json"}).encode(), headers={"User-Agent": UA, "Accept": "application/json"}), timeout=150).read())["results"]["bindings"]
        except urllib.error.HTTPError as e: w = int(e.headers.get("Retry-After") or 0); print("refused", e.code, "wait", w, flush=True); time.sleep(min(w, 1200))
        except Exception as e: print("retry", type(e).__name__, flush=True)
    raise SystemExit("no answer: nothing written")
g = lambda b, k: b[k]["value"] if k in b else None; qid = lambda u: (u or "").rsplit("/", 1)[-1]
PEOPLE = (("P169", "Chief executive"), ("P488", "Chair"), ("P3320", "Board member"), ("P1037", "Director or manager")); OWN = (("P127", "Owner"), ("P749", "Parent company"))
BID = {}
for i in range(0 if TEST else NS):   # LEI holders that are filed under a national number
    d = store.get(f"src/graph/uk-v1/ids/{i:03d}.jl.gz")
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        if '"LEI:' in x: r = json.loads(x); BID[r["id"][4:]] = r["bid"]
of = lambda lei: BID.get(lei) or company_bid("LEI", lei)
# listed companies that carry a security's number (ISIN) there and no LEI: the Global Legal Entity Identifier Foundation publishes which LEI issued which security (CC0, daily)
ISIN = {}
def securities(want):
    import csv, io, zipfile
    u = json.loads(curl("https://isinmapping.gleif.org/api/v2/isin-lei", 120))["data"][0]["attributes"]["downloadLink"]; curl(u, 1800, "/tmp/isin.zip"); z = zipfile.ZipFile("/tmp/isin.zip")
    for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")):
        if len(r) >= 2 and r[1] in want: ISIN[r[1]] = r[0]
VIA = {}
def by_isin():
    B = q('SELECT ?i ?s WHERE { ?i wdt:P946 ?s . FILTER NOT EXISTS { ?i wdt:P1278 ?l } }'); want = {g(b, "s") for b in B}; securities(want); st["organisations with a security and no LEI"] = len({g(b, "i") for b in B})
    for b in B:
        l = ISIN.get(g(b, "s"))
        if l: VIA.setdefault(qid(g(b, "i")), l)
    st["of them matched to an LEI by the security"] = len(VIA); print(dict(st), flush=True)
by_isin()
try: KNOWN = {k: v for k, v in json.loads(store.get("src/graph/known_lei.json")).items() if k not in VIA}   # companies with neither number there, matched by build_known.py to the one LEI holder of their name and country
except Exception: KNOWN = {}
st["matched by name"] = len(KNOWN); KQ = sorted(KNOWN)[:1000 if TEST else None]
def both(s_):   # the same question for the companies known by their LEI, for those known by a security, and for those matched by name
    out = q(s_.replace("@W", "?i wdt:P1278 ?l .")) + [{**b, "l": {"value": VIA[qid(g(b, "i"))]}} for b in q(s_.replace("@W", "?i wdt:P946 ?sec . FILTER NOT EXISTS { ?i wdt:P1278 ?l2 }").replace("SELECT ?i ?l", "SELECT DISTINCT ?i")) if qid(g(b, "i")) in VIA]
    for k in range(0, len(KQ), 500):
        out += [{**b, "l": {"value": KNOWN[qid(g(b, "i"))]}} for b in q(s_.replace("@W", "VALUES ?i { " + " ".join("wd:" + x for x in KQ[k:k + 500]) + " }").replace("SELECT ?i ?l", "SELECT DISTINCT ?i")) if qid(g(b, "i")) in KNOWN]
    return out
W = writer("wdlead-v1"); seen = set(); done = set(); ev = lambda l, i: {"src": "wikidata", "seen": DAY, "url": f"https://www.wikidata.org/wiki/{i}"}; LEI = re.compile(r"[A-Z0-9]{18}\d\d")
for p, role in PEOPLE:
    B = both(f'SELECT ?i ?l ?p ?n ?a ?z WHERE {{ @W ?i p:{p} ?s . ?s ps:{p} ?p . ?p wdt:P31 wd:Q5 . ?p rdfs:label ?n . FILTER(lang(?n) IN ("en","mul")) OPTIONAL {{ ?s pq:P580 ?a }} OPTIONAL {{ ?s pq:P582 ?z }} }}'); st[role + " rows"] = len(B)
    for b in B:
        l, who, n = g(b, "l"), qid(g(b, "p")), clean(g(b, "n")); a, z = ((g(b, k) or "")[:10] or None for k in ("a", "z"))
        if not LEI.fullmatch(l or "") or not n or len(norm(n)) < 1 or (l, who, p) in done: continue
        done.add((l, who, p)); x, c = person_bid(f"WIKIDATA:{who}"), of(l)
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "method": "wikidata", "ev": ev(l, who)})
        link(W, {"from": x, "to": c, "type": "officer_of", "role": role, "from_date": a, "to_date": z, "status": "ended" if z and z <= DAY else "active", "basis": "source_states", "conf": 0.6, "method": "official_id", "ev": ev(l, qid(g(b, "i")))}); st[role] += 1
for p, role in OWN:
    B = both(f'SELECT ?i ?l ?p ?n ?m ?h ?sh ?a ?z WHERE {{ @W ?i p:{p} ?s . ?s ps:{p} ?p . ?p rdfs:label ?n . FILTER(lang(?n) IN ("en","mul")) OPTIONAL {{ ?p wdt:P1278 ?m }} OPTIONAL {{ ?p wdt:P31 wd:Q5 . BIND(1 AS ?h) }} OPTIONAL {{ ?s pq:P1107 ?sh }} OPTIONAL {{ ?s pq:P580 ?a }} OPTIONAL {{ ?s pq:P582 ?z }} }}'); st[role + " rows"] = len(B)
    for b in B:
        l, who, n, m = g(b, "l"), qid(g(b, "p")), clean(g(b, "n")), g(b, "m"); a, z = ((g(b, k) or "")[:10] or None for k in ("a", "z"))
        if not LEI.fullmatch(l or "") or not n or m == l or (l, who, p) in done: continue
        done.add((l, who, p)); c = of(l); sh = g(b, "sh")
        if g(b, "h"): x = person_bid(f"WIKIDATA:{who}"); rec = {"bid": x, "kind": "person", "name": n, "method": "wikidata", "ev": ev(l, who)}
        elif m and LEI.fullmatch(m): x, rec = of(m), None
        else: x = company_bid("WIKIDATA", who); rec = {"bid": x, "kind": "company", "name": n, "identity": "unresolved", "ev": ev(l, who)}
        if rec and x not in seen: seen.add(x); W.put("entities", x, rec)
        try: pct = round(float(sh) * (100 if float(sh) <= 1 else 1), 2) if sh else None
        except ValueError: pct = None
        link(W, {"from": x, "to": c, "type": "controls" if role == "Owner" else "parent_of", "role": "Owner" + ("" if pct else " (share not stated)") if role == "Owner" else None, "share_pct": pct, "from_date": a, "to_date": z, "status": "ended" if z and z <= DAY else "active", "basis": "source_states", "conf": 0.6, "method": "official_id" if rec is None or rec["kind"] == "person" else "country+name", "ev": ev(l, qid(g(b, "i")))}); st[role] += 1
if not TEST and sum(st[r] for _, r in PEOPLE) < 5000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
