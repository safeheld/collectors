"""wdnames-v1: the everyday names of large companies: "Pemex" for Petróleos Mexicanos, "Codelco" for Corporación Nacional del Cobre de Chile. A buyer types the brand; the register files the legal name.
From Wikidata (CC0, edited by volunteers): the English name and the other English names of every organisation that carries a Legal Entity Identifier there, or was matched to one by build_known.py. Written as another name of the company's own record,
never as its legal name, and only where the name is not simply the legal name again. A name that Wikidata gives to more than three companies is nobody's own and is left out. Prints counts only.   Usage: build_wdnames.py [test]"""
import collections, csv, io, json, os, re, sys, time, urllib.parse, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from legalname import legal
csv.field_size_limit(1 << 26); st = collections.Counter(); UA = "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; harry@buckinghamcapitalconsulting.co.uk)"
PRE = "PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
def q(s):   # the University of Freiburg's copy answers large questions; it asks for patience when busy
    for t in range(12):
        try: time.sleep(4 + 40 * min(t, 6)); return json.loads(urllib.request.urlopen(urllib.request.Request("https://qlever.dev/api/wikidata", data=urllib.parse.urlencode({"query": PRE + s, "send": "5000000"}).encode(), headers={"User-Agent": UA, "Accept": "application/sparql-results+json"}), timeout=600).read())["results"]["bindings"]
        except Exception as e: print("retry", type(e).__name__, getattr(e, "code", ""), flush=True)
    raise SystemExit("no answer: nothing written")
latin = lambda n: sum(ch.isascii() or 0xC0 <= ord(ch) <= 0x24F for ch in n) >= 0.9 * len(n)
g = lambda b, k: b[k]["value"] if k in b else None; LEI = re.compile(r"[A-Z0-9]{18}\d\d"); NAMES = collections.defaultdict(dict); ITEM = {}
def take(l, i, n, main):
    n = " ".join(str(n or "").split())
    if l and LEI.fullmatch(l) and 2 <= len(n) <= 90 and latin(n): NAMES[l].setdefault(n, main); ITEM[l] = i; st["names read"] += 1
for p, main in (("rdfs:label", 1), ("skos:altLabel", 0)):
    for b in q(f'SELECT ?i ?l ?n WHERE {{ ?i wdt:P1278 ?l . ?i {p} ?n . FILTER(lang(?n) IN ("en","mul")) }}' + (" LIMIT 20000" if TEST else "")): take(g(b, "l"), g(b, "i").rsplit("/", 1)[-1], g(b, "n"), main)
try: KNOWN = json.loads(store.get("src/graph/known_lei.json"))
except Exception: KNOWN = {}
KQ = sorted(KNOWN)[:500 if TEST else None]; st["matched by name"] = len(KNOWN)
for k in range(0, len(KQ), 2000):
    for p, main in (("rdfs:label", 1), ("skos:altLabel", 0)):
        for b in q("SELECT ?i ?n WHERE { VALUES ?i { " + " ".join("wd:" + x for x in KQ[k:k + 2000]) + f' }} ?i {p} ?n . FILTER(lang(?n) IN ("en","mul")) }}'): i = g(b, "i").rsplit("/", 1)[-1]; take(KNOWN.get(i), i, g(b, "n"), main)
st["companies"] = len(NAMES); key = lambda n: " ".join(norm(n)); MANY = collections.Counter(k for l, D in NAMES.items() for k in {key(n) for n in D}); print(dict(st), flush=True)
if not TEST and len(NAMES) < 40_000: raise SystemExit(f"only {len(NAMES)} companies: nothing written")
u = json.load(urllib.request.urlopen(urllib.request.Request("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest", headers={"User-Agent": UA}), timeout=90))["data"]["lei2"]["full_file"]["csv"]["url"]
if not os.path.exists("/tmp/lei.zip"): urllib.request.urlretrieve(u, "/tmp/lei.zip")
z = zipfile.ZipFile("/tmp/lei.zip"); import leibid; of = leibid.load() if not os.environ.get("NOIDS") else (lambda v: v); W = writer("wdnames-v1") if TEST else core.Writer("wdnames-v1", ["entities"]); left = set(NAMES)
for x in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")):
    l = x["LEI"]
    if l not in left: continue
    left.discard(l); name = " ".join((x["Entity.LegalName"] or "").split()); c = x["Entity.LegalJurisdiction"] or x["Entity.LegalAddress.Country"]
    if not name: continue
    core_ = lambda n: re.sub(r"[^A-Z0-9]", "", (legal(c[:2], n) or ("", ""))[0] or key(n)); have = {core_(name)}; b = of(l); out = []
    for n, main in sorted(NAMES[l].items(), key=lambda y: (-y[1], len(y[0]))):
        k = core_(n)
        if not k or k in have: continue
        if MANY[key(n)] > 3: st["a name of several companies, left out"] += 1; continue
        have.add(k); out.append((n, main))
    if out: st["companies with an everyday name of their own"] += 1
    for n, main in out[:10]:
        st["everyday names written"] += 1; W.put("entities", b, {"bid": b, "kind": "company", "name": n, "alias": "other", "legal": name, "country": c, "ev": {"src": "wikidata", "seen": DAY, "url": f"https://www.wikidata.org/wiki/{ITEM[l]}"}})
st["LEI no longer in the file"] = len(left); print(dict(st), flush=True); W.close(dict(st))
