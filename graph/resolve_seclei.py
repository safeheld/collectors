"""resolve-seclei-v1: a foreign company listed in America (its record with the SEC) joined to its home record, so its filings, its large holders and its directors' reports stand on one page with its owners at home.
The 23 December pass asked that nobody else in the country bear the name; with fifty more lists held, somebody nearly always does (three records say "Eni SpA"). Here the rivals are only companies whose shares or bonds are traded:
the Global LEI Foundation publishes which LEI issued which security (CC0, daily). Joined where country and whole name with its legal form belong to exactly one such company, or name without the form and the town (or three words of name) do.
Prints counts only.   Usage: resolve_seclei.py [test]"""
import collections, csv, gzip, io, json, os, re, sys, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from legalname import legal, words
csv.field_size_limit(1 << 26); st = collections.Counter(); UA = {"User-Agent": "Buckingham-Intelligence/1.0"}; HERE = os.environ.get("SECLEI_LOCAL")   # a folder with sec entities, for a trial outside the jobs
def fetch(u, f):
    if not os.path.exists(f): urllib.request.urlretrieve(u, f)
    return zipfile.ZipFile(f)
clean = lambda n: re.sub(r"(?i)\s*[/\\](?:[A-Z]{2,4}|ADR|FI|NEW)[/\\]?\s*$", "", " ".join(str(n or "").split())).rstrip(" /\\")
def key(c, n):
    s, f = legal(c, n) or ("", ""); s = " ".join(w for w in (s or "").split() if w not in ("THE", "AND")); return s, f or ""
def sec():
    for i in range(NS):
        d = open(f"{HERE}/e{i:03d}.gz", "rb").read() if HERE else store.get(f"src/graph/sec-v1/entities/{i:03d}.jl.gz")
        for x in gzip.decompress(d).decode().split("\n") if d else []:
            if '"tickers"' in x or '"exchanges"' in x:
                e = json.loads(x); c = str(e.get("country") or "")[:2]
                if c and c != "US" and (e.get("tickers") or e.get("exchanges")): yield c, e
F = [(c, e) for c, e in sec()]; st["foreign companies listed in America"] = len(F); LANDS = {c for c, _ in F}
u = json.load(urllib.request.urlopen(urllib.request.Request("https://isinmapping.gleif.org/api/v2/isin-lei", headers=UA), timeout=90))["data"][0]["attributes"]["downloadLink"]; z = fetch(u, "/tmp/isin.zip")
TRADED = {r[0] for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")) if len(r) >= 2 and len(r[0]) == 20}; st["LEI holders with a traded security"] = len(TRADED)
u = json.load(urllib.request.urlopen(urllib.request.Request("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest", headers=UA), timeout=90))["data"]["lei2"]["full_file"]["csv"]["url"]; z = fetch(u, "/tmp/lei.zip")
NEED = {(c, key(c, clean(n))[0]) for c, e in F for n in [e["name"], *[x.get("name") if isinstance(x, dict) else x for x in (e.get("former_names") or [])[:0]]]}; NEED.discard(("", ""))
H = collections.defaultdict(dict); FIELDS = ["Entity.LegalName"] + [f"Entity.{a}.{b}.{k}" for k in range(1, 6) for a, b in (("OtherEntityNames", "OtherEntityName"), ("TransliteratedOtherEntityNames", "TransliteratedOtherEntityName"))]
R = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")); head = {n: i for i, n in enumerate(next(R))}; NM = [(head[f], head.get(f + ".type")) for f in FIELDS if f in head]
A = [head[x] for x in ("LEI", "Entity.LegalJurisdiction", "Entity.LegalAddress.Country", "Entity.HeadquartersAddress.Country", "Entity.HeadquartersAddress.City", "Entity.LegalAddress.City", "Entity.EntityStatus")]
for r in R:
    lei = r[A[0]]
    if lei not in TRADED: continue
    lands = {r[A[1]][:2], r[A[2]], r[A[3]]} & LANDS
    if not lands: continue
    town = {" ".join(words(r[k])) for k in (A[4], A[5])}; live = r[A[6]] == "ACTIVE"
    for i, t in NM:
        if not r[i] or t is not None and r[t] == "PREVIOUS_LEGAL_NAME": continue
        for c in lands:
            s, f = key(c, r[i])
            if s and (c, s) in NEED: H[(c, s)].setdefault(lei, (set(), town, live))[0].add(f)
st["names that belong to a traded company"] = len(H)
if HERE: canon = {}; of = lambda v: v
else:
    import groups, leibid; canon = groups.load(skip=("resolve-seclei-v1",)); of = leibid.load()
lead = lambda b: canon.get(b, b); W = None if HERE else writer("resolve-seclei-v1") if TEST else core.Writer("resolve-seclei-v1", ["links"]); show = []
for c, e in F:
    n = clean(e["name"]); s, f = key(c, n); C = H.get((c, s)) if s else None
    if not C: st["no traded company of that name at home"] += 1; continue
    if any(v[2] for v in C.values()): C = {k: v for k, v in C.items() if v[2]}
    same = [k for k, v in C.items() if f and f in v[0] or not f and "" in v[0]]; town = " ".join(words(e.get("city"))); near = [k for k, v in C.items() if town and any(t and (t in town or town in t) for t in v[1])]
    if len(same) == 1 and (len(s) >= 5 or same[0] in near): L, conf = same, 0.93
    elif len(C) == 1 and (near or len(s.split()) >= 3): L, conf = list(C), 0.9
    elif len(set(same) & set(near)) == 1: L, conf = list(set(same) & set(near)), 0.92
    else: st["the name leaves more than one, or too short to be sure"] += 1; continue
    t = of(L[0]); b = e["bid"]
    if lead(b) == lead(t): st["joined already"] += 1; continue
    st["joined"] += 1
    if HERE: show.append((e["name"], c, e.get("city"), L[0], sorted(C[L[0]][1]), conf)); continue
    l = {"from": b, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": conf, "method": "country+unique_legal_name", "ev": {"src": "buckingham-resolver", "seen": DAY, "key": "the only company of that name in the country whose securities are traded"}}
    W.put("links", b, l)
    if shard(b) != shard(t): W.put("links", t, l)
print(dict(st), flush=True)
if HERE: json.dump(show, open("/tmp/seclei_show.json", "w"), ensure_ascii=False)
else: W.close(dict(st))
