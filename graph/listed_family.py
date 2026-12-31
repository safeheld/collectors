"""Close family of the people on sanctions lists: husband or wife, children, parents, brothers and sisters, from Wikidata (CC0). A listed person is matched when the whole name and the year of birth are the same and only one entry of Wikidata fits.
Kept of a relative: name, birth date, the tie, and which listing it leads to. Left out: anybody under 18, a child whose birth date is not stated (it may be a minor), and the dead. The tie says nothing against the relative. Saved in src/serve/family/listed.json.gz. Prints counts only.   Usage: listed_family.py [test]"""
import collections, gzip, json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import store
TEST = "test" in sys.argv; st = collections.Counter(); UA = "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; data@buckinghamcapitalconsulting.co.uk)"
PRE = "PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX p: <http://www.wikidata.org/prop/> PREFIX ps: <http://www.wikidata.org/prop/statement/> PREFIX pq: <http://www.wikidata.org/prop/qualifier/> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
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
    for pr in ():
        for i, n, _ in lab(f"?i wdt:{pr} wd:Q{w} . ?i wdt:P31/wdt:P279* wd:Q43229 . ", ""):
            st["names of organisations read"] += 1
            for k in E.get((ke(n), c)) or (): hit[k].add(i)
    print(c, "listings met", len(hit) - n0, flush=True)
one = {k: next(iter(v)) for k, v in hit.items() if len(v) == 1}; ROW = {f"{r['l']}|{r['u']}": r for r in idx}; Q = collections.defaultdict(list)
for k, i in one.items():
    if ROW[k]["t"] == "individual": Q[i].append(k)
I = sorted(Q); print("listed people found", len(I), flush=True); T = {"P26": "husband or wife", "P40": "child", "P22": "father", "P25": "mother", "P3373": "brother or sister"}; day = time.strftime("%Y-%m-%d"); adult = f"{int(day[:4]) - 18}{day[4:]}"; OUT, seen = [], set()
for p, tie in T.items():
    for a in range(0, len(I), 1500):
        for b in q("SELECT ?i ?r ?n ?d ?z ?e WHERE { VALUES ?i { " + " ".join("wd:" + x for x in I[a:a + 1500]) + f" }} ?i p:{p} ?s . ?s ps:{p} ?r . OPTIONAL {{ ?s pq:P582 ?e }} ?r rdfs:label ?n . FILTER(lang(?n) = \"en\") OPTIONAL {{ ?r wdt:P569 ?d }} OPTIONAL {{ ?r wdt:P570 ?z }} }}") or []:
            i, r, n, d = b["i"]["value"].rsplit("/", 1)[-1], b["r"]["value"].rsplit("/", 1)[-1], " ".join(b["n"]["value"].split()), (b.get("d") or {}).get("value", "")[:10]
            if "z" in b: st["dead, left out"] += 1; continue
            if not re.match(r"\d{4}-", d): d = ""
            if d and d > adult: st["under 18, left out"] += 1; continue
            if tie == "child" and not d: st["child with no birth date, left out"] += 1; continue
            if len(kp(n).split()) < 2 or (i, r) in seen: continue
            seen.add((i, r)); t1 = "former husband or wife" if p == "P26" and "e" in b else tie; st[t1] += 1; st["with a birth date"] += bool(d)
            OUT.append({"n": n, "k": kp(n), "d": d or None, "t": t1, "of": [{"n": ROW[k]["n"], "l": ROW[k]["l"], "u": ROW[k]["u"]} for k in Q[i][:6]], "w": r, "ofw": i})
NM = {}
for a in range(0, len(I), 1500):
    for b in q("SELECT ?r ?n WHERE { VALUES ?r { " + " ".join("wd:" + x for x in I[a:a + 1500]) + " } ?r rdfs:label ?n . FILTER(lang(?n) = \"en\") }") or []: NM[b["r"]["value"].rsplit("/", 1)[-1]] = b["n"]["value"]
for x in OUT: x["ofn"] = NM.get(x["ofw"])
AL = collections.defaultdict(set); R = sorted({x["w"] for x in OUT})
for a in range(0, len(R), 1500):
    for b in q("SELECT ?r ?n WHERE { VALUES ?r { " + " ".join("wd:" + x for x in R[a:a + 1500]) + " } ?r skos:altLabel ?n . FILTER(lang(?n) = \"en\") }") or []:
        k = kp(b["n"]["value"])
        if len(k.split()) >= 2: AL[b["r"]["value"].rsplit("/", 1)[-1]].add(k)
for x in OUT: x["a"] = sorted(AL[x["w"]] - {x["k"]})[:8]
print("family ties", len(OUT), "relatives", len(R), "listed people with one", len({x["ofw"] for x in OUT}), dict(st), flush=True)
if not TEST:
    if len(OUT) < 300: raise SystemExit("too few: nothing saved")
    store.put("src/serve/family/listed.json.gz", gzip.compress(json.dumps({"as_of": day, "rows": OUT}, ensure_ascii=False).encode())); print("saved", flush=True)
