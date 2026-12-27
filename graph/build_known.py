"""The names people actually type for large companies ("IKEA", "Pemex", "腾讯", "BBVA"), each leading to the company's own record. Source: Wikidata labels and other names of organisations that carry a Legal Entity Identifier there (CC0), three language editions or more.
Only a signpost for the search: no fact about a company is taken from it. Writes src/serve/known/{00..3f}.json, read by the service at the moment of a search. The public query service allows about one question a minute. Prints counts only.   Usage: build_known.py [test]"""
import collections, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import groups
UA = "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; harry@buckinghamcapitalconsulting.co.uk)"; last = [0]; st = collections.Counter(); g = lambda b, k: b[k]["value"] if k in b else None; LEI = re.compile(r"[A-Z0-9]{18}\d\d")
PRE = "PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wikibase: <http://wikiba.se/ontology#> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
def fast(s):   # the University of Freiburg keeps a copy of the same data that answers large questions in seconds; where it is busy the Wikimedia service is asked, one question a minute
    for t in range(3):
        try: time.sleep(3 + 20 * t); r = json.loads(urllib.request.urlopen(urllib.request.Request("https://qlever.dev/api/wikidata?" + urllib.parse.urlencode({"query": PRE + s, "send": "5000000"}), headers={"User-Agent": UA, "Accept": "application/sparql-results+json"}), timeout=200).read())["results"]["bindings"]; st["answered fast"] += 1; return r
        except Exception as e: err = f"{type(e).__name__} {getattr(e, 'code', '')}"
    st["fast copy did not answer: " + err] += 1; return None
def q(s, may_fail=False):
    if st["answered fast"] or sum(v for k, v in st.items() if k.startswith("fast copy did not")) < 2:
        r = fast(s)
        if r is not None: return r
    for t in range(2 if may_fail else 5):
        time.sleep(max(0, last[0] + 63 - time.time())); last[0] = time.time()
        try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(s), headers={"User-Agent": UA, "Accept": "application/json"}), timeout=150).read())["results"]["bindings"]
        except urllib.error.HTTPError as e: w = int(e.headers.get("Retry-After") or 0); print("refused", e.code, "wait", w, flush=True); time.sleep(min(w, 1200))
        except Exception as e: print("retry", type(e).__name__, flush=True)
    if may_fail: st["questions without an answer"] += 1; return []
    raise SystemExit("no answer: nothing written")
def flat(n):   # the same key as the service makes of what somebody types
    n = unicodedata.normalize("NFKD", str(n or "")); a = re.sub(r"[^A-Z0-9]", "", re.sub(r"^THE ", "", n.encode("ascii", "ignore").decode().upper()))
    return a if len(a) >= 2 and sum(c.isalpha() and ord(c) > 0x24F for c in n) == 0 else "U:" + re.sub(r"[\s\W_]", "", unicodedata.normalize("NFKC", n)).upper()
ORGS = {}
for b in q('SELECT ?i ?l ?s WHERE { ?i wdt:P1278 ?l ; wikibase:sitelinks ?s . FILTER(?s >= 3) }'):
    l, i, s = g(b, "l"), g(b, "i").rsplit("/", 1)[-1], int(g(b, "s") or 0)
    if LEI.fullmatch(l or ""): o = ORGS.setdefault(i, {"l": [], "s": s, "c": set(), "n": {}, "end": False}); o["l"].append(l)
st["organisations"] = len(ORGS); print(dict(st), flush=True)
for p in ("wdt:P17/wdt:P297", "wdt:P159/wdt:P17/wdt:P297"):
    for b in q(f'SELECT ?i ?c WHERE {{ ?i wdt:P1278 ?l ; wikibase:sitelinks ?s ; {p} ?c . FILTER(?s >= 3) }}', True):
        i = g(b, "i").rsplit("/", 1)[-1]
        if i in ORGS: ORGS[i]["c"].add(g(b, "c"))
for b in q('SELECT ?i WHERE { ?i wdt:P1278 ?l ; wikibase:sitelinks ?s ; wdt:P576 ?z . FILTER(?s >= 3) }', True):
    i = g(b, "i").rsplit("/", 1)[-1]
    if i in ORGS: ORGS[i]["end"] = True
LANGS = [("en", "mul"), ("es", "pt", "pt-br", "it"), ("de", "fr", "nl"), ("sv", "da", "nb", "fi"), ("pl", "cs", "hu", "ro", "tr"), ("ru", "uk", "el", "he", "ar"), ("zh", "zh-hans", "zh-hant", "zh-cn", "zh-tw", "zh-hk"), ("ja", "ko", "id", "vi", "th", "ms")]
for L in LANGS[:1] if TEST else LANGS:
    for prop in ("rdfs:label", "skos:altLabel"):
        for b in q(f'SELECT ?i ?n WHERE {{ ?i wdt:P1278 ?l ; wikibase:sitelinks ?s ; {prop} ?n . FILTER(?s >= 3) FILTER(lang(?n) IN ({", ".join(chr(34) + x + chr(34) for x in L)})) }}', True):
            i, n = g(b, "i").rsplit("/", 1)[-1], clean(g(b, "n"))
            if i in ORGS and 2 <= len(n) <= 90: ORGS[i]["n"].setdefault(flat(n), n); ORGS[i].setdefault("label", n) if prop == "rdfs:label" and "en" in L else None; st["names read"] += 1
    print(L, dict(st), flush=True)
# well-known companies that carry no LEI there (Pemex, SABIC, Codelco): found by a business directory number or a security's number, and matched to the one LEI holder that bears one of their names in their own country
MORE = {}
for prop in ("P2088", "P946", "P4264"):
    for b in q(f'SELECT ?i ?s ?c WHERE {{ ?i wdt:{prop} ?x ; wikibase:sitelinks ?s ; wdt:P17/wdt:P297 ?c . FILTER(?s >= 8) FILTER NOT EXISTS {{ ?i wdt:P1278 ?l }} }}', True):
        i = g(b, "i").rsplit("/", 1)[-1]; o = MORE.setdefault(i, {"l": [], "s": int(g(b, "s") or 0), "c": set(), "n": {}, "end": False, "via": prop}); o["c"].add(g(b, "c"))
st["organisations without an LEI there"] = len(MORE); print(dict(st), flush=True)
for prop in ("P2088", "P946", "P4264"):
    for L in [LANGS[0], LANGS[1], LANGS[2], LANGS[3] + LANGS[4], LANGS[5], LANGS[6] + LANGS[7]][:1 if TEST else 9]:
        for lab in ("rdfs:label", "skos:altLabel|wdt:P1448"):
            for b in q(f'SELECT ?i ?n WHERE {{ ?i wdt:{prop} ?x ; wikibase:sitelinks ?s ; {lab} ?n . FILTER(?s >= 8) FILTER NOT EXISTS {{ ?i wdt:P1278 ?l }} FILTER(lang(?n) IN ({", ".join(chr(34) + x + chr(34) for x in L)})) }}', True):
                i, n = g(b, "i").rsplit("/", 1)[-1], clean(g(b, "n"))
                if i in MORE and 2 <= len(n) <= 90: MORE[i]["n"].setdefault(flat(n), n); MORE[i].setdefault("label", n) if lab == "rdfs:label" and "en" in L else None
    print(prop, "asked", flush=True)
from resolve_keys import key as legal_key
WANT = {}
for i, o in MORE.items():
    for n in o["n"].values():
        for c in o["c"]:
            k = legal_key(c, n)
            if k and len(k) > 7: WANT.setdefault(k, set()).add(i)
HIT = collections.defaultdict(set)
for j in range(NS):
    d = store.get(f"src/graph/uk-v1/entities/{j:03d}.jl.gz")
    for x in __import__("gzip").decompress(d).decode().split("\n") if d else []:
        if '"LEI:' not in x: continue
        e = json.loads(x); l = next((y[4:] for y in e.get("ids") or [] if str(y).startswith("LEI:")), None)
        for nm in {e.get("name"), re.sub(r"\s*\([^)]*\)\s*$", "", str(e.get("name") or ""))} if l and e.get("kind") == "company" else ():
            for i in WANT.get(legal_key(str(e.get("country") or "")[:2].upper(), nm), ()): HIT[i].add(l)
for i, L in HIT.items():
    if len(L) == 1: MORE[i]["l"] = list(L); ORGS[i] = MORE[i]
if not TEST: store.put("src/graph/known_lei.json", json.dumps({i: list(L)[0] for i, L in HIT.items() if len(L) == 1}).encode())   # read by build_wdlead.py: whose leaders and owners it may also ask for
st["of them matched by name"] = sum(1 for L in HIT.values() if len(L) == 1); st["of them with several of the name"] = sum(1 for L in HIT.values() if len(L) > 1); print(dict(st), flush=True)
UK = {}
for i in range(NS):   # LEI holders that are filed under a national number
    d = store.get(f"src/graph/uk-v1/ids/{i:03d}.jl.gz")
    for x in __import__("gzip").decompress(d).decode().split("\n") if d else []:
        if '"LEI:' in x: r = json.loads(x); UK[r["id"][4:]] = r["bid"]
canon = groups.load(); SH = collections.defaultdict(lambda: collections.defaultdict(list)); keep = 0
COMMON = {"BANK", "GROUP", "COMPANY", "HOLDING", "HOLDINGS", "INSURANCE", "THEBANK", "THECOMPANY", "NATIONALBANK", "CENTRALBANK", "STATEBANK", "POSTBANK", "AIRLINES", "OIL", "GAS", "POWER", "ENERGY", "TELECOM", "MEDIA", "CAPITAL"}
for i, o in ORGS.items():
    b = UK.get(o["l"][0]) or company_bid("LEI", o["l"][0]); lead = canon.get(b, b)
    for k, n in o["n"].items():
        m = k[2:] if k.startswith("U:") else k
        if m in COMMON or len(m) < 2 or len(m) == 2 and not k.startswith("U:") and o["s"] < 40 or m.isdigit(): continue
        SH[sum(map(ord, k)) % 64][k].append([lead, o.get("label") or n, ",".join(sorted(o["c"])), o["s"], 1 if o["end"] else 0, n] + ([b] if b != lead else [])); keep += 1
st["names kept"] = keep; print(dict(st), "different names", sum(len(x) for x in SH.values()), flush=True)
if not TEST and (keep < 40_000 or len(ORGS) < 8_000): raise SystemExit("too few: nothing written")
if not TEST:
    for h in range(64): store.put(f"src/serve/known/{h:02x}.json", json.dumps({"as_of": DAY, "names": {k: sorted(v, key=lambda x: (x[4], -x[3]))[:4] for k, v in SH[h].items()}}, ensure_ascii=False).encode())
    print("written", flush=True)
