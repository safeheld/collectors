"""Company names in every script, from Wikidata (CC0): labels and other names of every organisation that has a Legal Entity Identifier there, so a headline in Chinese,
Russian or Arabic can be tied to the right company. The public query service allows about one question a minute, so this asks one a minute and stops when refused twice.
Output src/names/wikidata.json.gz: {item: {lei, isin, web, n: [[language, name, 1 if it is the main name]]}}. Prints counts only."""
import gzip, json, os, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; harry@buckinghamcapitalconsulting.co.uk)"; last = [0]
def q(s):
    for t in range(5):
        time.sleep(max(0, last[0] + 63 - time.time())); last[0] = time.time()
        try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(s), headers={"User-Agent": UA, "Accept": "application/json"}), timeout=150).read())["results"]["bindings"]
        except urllib.error.HTTPError as e: w = int(e.headers.get("Retry-After") or 0); print("refused", e.code, "wait", w, flush=True); time.sleep(min(w, 1200))
        except Exception as e: print("retry", type(e).__name__, flush=True)
    return None
v = lambda b, k: b[k]["value"] if k in b else None
R = {}
for k, p in (("lei", "P1278"), ("isin", "P946"), ("web", "P856")):
    B = q(f"SELECT ?i ?x WHERE {{ ?i wdt:P1278 ?l . ?i wdt:{p} ?x }}" if k != "lei" else "SELECT ?i ?x WHERE { ?i wdt:P1278 ?x }")
    if B is None: raise SystemExit("no answer for " + k)
    for b in B:
        r = R.setdefault(v(b, "i").rsplit("/", 1)[1], {"lei": [], "isin": [], "web": [], "n": []})
        if v(b, "x") not in r[k]: r[k].append(v(b, "x"))
    print(k, len(B), "items", len(R), flush=True)
missed = []
for L in "en zh ja ko ru uk el ar fa he bg sr mk zh-hant zh-hans zh-tw zh-cn zh-hk hi bn ur th hy ka ta te mr ml ne kk de es fr it pt nl pl tr sv cs hu ro vi id sq hr fi nb da lt lv et".split():
    for pr, main in (("rdfs:label", 1), ("skos:altLabel", 0)) if L in ("en", "zh", "ja", "ko", "ru", "de", "fr", "es") else (("rdfs:label|skos:altLabel", 2),):
        B = q(f'SELECT ?i ?x WHERE {{ ?i wdt:P1278 ?l . ?i {pr} ?x FILTER(lang(?x)="{L}") }}')
        if B is None: missed.append(L); continue
        for b in B:
            r = R.get(v(b, "i").rsplit("/", 1)[1])
            if r and [L[:2], v(b, "x"), main] not in r["n"]: r["n"].append([L[:2], v(b, "x"), main])
        print(L, len(B), end="; ", flush=True)
n = sum(len(r["n"]) for r in R.values()); print("\nitems", len(R), "names", n, "languages missed", missed, flush=True); assert len(R) > 45_000 and n > 150_000 and len(missed) < 8
store.put("src/names/wikidata.json.gz", gzip.compress(json.dumps(R, ensure_ascii=False).encode()))
