"""The names of listed parties in their own alphabet (Russian, Persian, Arabic, Chinese, Korean, Burmese, Ukrainian, Japanese, Hebrew...), from Wikidata (CC0). Most lists print Latin letters only, so a name typed as its owner writes it met nothing.
A person is matched when the whole name and the year of birth are the same and only one entry of Wikidata fits; an organisation when the whole name, legal form aside, and the country are the same and only one entry fits.
The names are used for finding, never shown as the list's own. Saved in src/sanctions/native.json.gz for build_sanctions.py. Prints counts only.   Usage: listed_native.py [test]"""
import collections, gzip, json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import store
TEST = "test" in sys.argv; st = collections.Counter(); UA = "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; data@buckinghamcapitalconsulting.co.uk)"
PRE = "PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
def q(s):
    for t in range(8):
        try: time.sleep(4 + 30 * min(t, 6)); return json.loads(urllib.request.urlopen(urllib.request.Request("https://qlever.dev/api/wikidata", data=urllib.parse.urlencode({"query": PRE + s, "send": "5000000"}).encode(), headers={"User-Agent": UA, "Accept": "application/sparql-results+json"}), timeout=600).read())["results"]["bindings"]
        except Exception as e: print("again", type(e).__name__, getattr(e, "code", ""), flush=True)
    return None
C = {"RU": 159, "BY": 184, "UA": 212, "CN": 148, "HK": 8646, "IR": 794, "SY": 858, "KP": 423, "IQ": 796, "AF": 889, "MM": 836, "AE": 878, "LB": 822, "YE": 805, "SD": 1049, "LY": 1016, "SA": 851, "PS": 219060, "TR": 43, "JP": 17, "KR": 884, "TW": 865, "KZ": 232, "KG": 813, "UZ": 265, "TJ": 863, "TM": 874, "AM": 399, "GE": 230, "AZ": 227, "IL": 801, "EG": 79, "PK": 843, "IN": 668, "BD": 902, "TH": 869, "KW": 817, "QA": 846, "BH": 398, "OM": 842, "JO": 810, "DZ": 262, "TN": 948, "MA": 1028, "SO": 1045, "RS": 403, "BG": 219, "MN": 711, "ET": 115}
LG = '"ru","be","uk","fa","ar","arz","zh","zh-hans","zh-hant","zh-cn","zh-tw","zh-hk","ko","ja","my","he","ka","hy","kk","ky","uz","tg","ps","ur","ckb","sr","bg","mn","th","hi","bn","am"'
NAT = re.compile(r"[^\u0000-\u024f\u1e00-\u1eff\W\d_]"); FL = re.compile(r"\b(JSC|OJSC|PJSC|CJSC|AO|OAO|PAO|ZAO|OOO|LLC|LTD|LIMITED|INC|CORP|CORPORATION|CO|COMPANY|JOINT[ -]STOCK|PUBLIC|OPEN|CLOSED|LIABILITY|WITH|GMBH|SA|FZE|FZCO|FZC|PTE|PVT|PTY|THE|OF|AND|FSUE|FGUP|TOO)\b")
import unicodedata
up = lambda n: "".join(ch for ch in unicodedata.normalize("NFKD", str(n)) if not unicodedata.combining(ch)).upper()
kp = lambda n: " ".join(sorted(re.findall(r"[A-Z]+", up(n).replace("'", "").replace("-", " "))))
ke = lambda n: re.sub(r"[^A-Z0-9]", "", FL.sub(" ", re.sub(r"[.,'\"]", "", re.sub(r"\(.*?\)", " ", up(n)))))
idx = [json.loads(l) for l in gzip.decompress(store.get("src/serve/sanctions/index.jl.gz")).decode().split("\n") if l]; P, E = collections.defaultdict(set), collections.defaultdict(set)
for r in idx:
    k = f"{r['l']}|{r['u']}"
    for n in [r["n"], *r["a"]]:
        if NAT.search(n): continue
        if r["t"] == "individual":
            x = kp(n)
            if len(x.split()) >= 2:
                for y in r["y"]: P[(x, int(y))].add(k)
        elif r["t"] == "entity" and len(x := ke(n)) >= 6:
            for c in r["c"]: E[(x, c)].add(k)
print("keys: people", len(P), "organisations", len(E), flush=True)
hit = collections.defaultdict(set)   # listing -> entries of Wikidata
def lab(where, pick):
    for p in ("rdfs:label", "skos:altLabel"):
        R = q(f'SELECT ?i ?n {pick} WHERE {{ {where} ?i {p} ?n . FILTER(lang(?n) = "en") }}')
        if R is None: st["questions unanswered"] += 1; continue
        for b in R: yield b["i"]["value"].rsplit("/", 1)[-1], b["n"]["value"], (b.get("y") or {}).get("value")
for c, w in list(C.items())[:2 if TEST else None]:
    n0 = len(hit)
    for i, n, y in lab(f"?i wdt:P27 wd:Q{w} . ?i wdt:P569 ?d . BIND(YEAR(?d) AS ?y) ", "?y"):
        st["names of people read"] += 1
        try: v = P.get((kp(n), int(y)))
        except (TypeError, ValueError): continue
        for k in v or (): hit[k].add(i)
    for pr in ("P17", "P159/wdt:P17"):
        for i, n, _ in lab(f"?i wdt:{pr} wd:Q{w} . ?i wdt:P31/wdt:P279* wd:Q43229 . ", ""):
            st["names of organisations read"] += 1
            for k in E.get((ke(n), c)) or (): hit[k].add(i)
    print(c, "listings met", len(hit) - n0, flush=True)
one = {k: next(iter(v)) for k, v in hit.items() if len(v) == 1}; st["listings met by one entry"] = len(one); st["met by several, left out"] = len(hit) - len(one); I = sorted(set(one.values())); NM = collections.defaultdict(list)
for a in range(0, len(I), 1500):
    for p in ("rdfs:label", "skos:altLabel"):
        for b in q("SELECT ?i ?n WHERE { VALUES ?i { " + " ".join("wd:" + x for x in I[a:a + 1500]) + f" }} ?i {p} ?n . FILTER(lang(?n) IN ({LG})) }}") or []:
            i, n = b["i"]["value"].rsplit("/", 1)[-1], " ".join(b["n"]["value"].split())
            if NAT.search(n) and 2 <= len(n) <= 90 and n not in NM[i]: NM[i].append(n)
# the names in the letters of the party's own country come first; then the scripts a client is most likely to type
SCR = {"RU": "а-я", "BY": "а-я", "UA": "а-я", "KZ": "а-я", "RS": "а-я", "BG": "а-я", "CN": "一-鿿", "HK": "一-鿿", "TW": "一-鿿", "KP": "가-힣", "KR": "가-힣", "JP": "ぁ-ヿ一-鿿", "IL": "א-ת", "MM": "က-႟", "GE": "ა-ჿ", "AM": "ա-և", "TH": "ก-๛"}; ORD = ["ء-ی", "а-я", "一-鿿", "가-힣", "א-ת"]
CC = {f"{r['l']}|{r['u']}": r["c"] for r in idx}
def order(k, L): S = [SCR.get(c, "ء-ی") for c in CC.get(k) or []] + ORD; return sorted(L, key=lambda n: next((j for j, x in enumerate(S) if re.search(f"[{x}]", n.lower())), 99))[:24]
OUT = {k: order(k, NM[i]) for k, i in one.items() if NM.get(i)}; st["listings with names in their own alphabet"] = len(OUT); st["names"] = sum(map(len, OUT.values())); T = {f"{r['l']}|{r['u']}": r["t"] for r in idx}; st["of these people"] = sum(T[k] == "individual" for k in OUT)
print(dict(st), flush=True)
if not TEST:
    if len(OUT) < 1500: raise SystemExit("too few: nothing saved")
    store.put("src/sanctions/native.json.gz", gzip.compress(json.dumps(OUT, ensure_ascii=False).encode())); print("saved", flush=True)
