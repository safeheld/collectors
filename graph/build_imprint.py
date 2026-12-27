"""imprint-v1: who runs German, Austrian and Swiss companies today, and which company stands behind which website, as each company itself states in the legal notice the law asks it to show on its own site (Germany: DDG section 5; Austria: ECG section 5;
Switzerland: UWG article 3). Read from the companies' own sites by registers/imprint_fetch.py. Our German register copy stops in 2017 to 2019: this names the directors of today and companies founded since.
A page counts only when it gives a register number. The number and the name must fit: the name the register copy holds under that number shares its first word with the name on the page or with the web address; a number we do not hold makes a new company
only with a full legal name on the page. Two numbers on one page are read as a partnership (HRA) and the company that runs it (HRB); with more, no person is taken. Sole traders are never read. Prints counts only.   Usage: build_imprint.py [test]"""
import collections, gzip, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
st = collections.Counter(); R = []
def rd(o): return [json.loads(l) for l in gzip.decompress(store.get(o)).decode().split("\n") if l and '"x"' not in l[:400] or l and '"hr"' in l or l and '"fn"' in l or l and '"che"' in l]
with ThreadPoolExecutor(8) as ex:
    for L in ex.map(rd, sorted(o for o, _ in store.ls("src/names/imprint/read/"))): R += [r for r in L if r.get("u")]
print("sites with a register number", len(R), flush=True)
KEY = lambda k, n, c: f"{c} {k} {n}"
RX = re.compile(r'"DE-HR:(.+?)(?: früher .+?)? (HRB|HRA|GnR|PR) 0*(\d+)(?: [A-Z]{1,4})?"'); PLAIN = {KEY(*h) for r in R for h in r.get("hr") or [] if h[2]}; ALIAS = collections.defaultdict(set)   # some numbers carry letters or a former court in the register copy
NEED = {company_bid("DE-HR", KEY(*h)) for r in R for h in r.get("hr") or [] if h[2]}; VATS = {"DE" + v for r in R for v in r.get("vat") or []}; HELD, BYVAT = collections.defaultdict(set), {}
def names(t):
    b, i = t; out = []; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        m = re.match(r'\{"bid":"(co_[0-9a-f]{16})"', x)
        q = RX.search(x) if m and b == "de-v1" else None
        if q and f"{q[1]} {q[2]} {q[3]}" in PLAIN and m[1] not in NEED: e = json.loads(x); out.append((f"{q[1]} {q[2]} {q[3]}", (m[1], e.get("name")), None, "alias")); continue
        if m and (m[1] in NEED or '"DE-VAT:' in x):
            e = json.loads(x); out.append((e["bid"], e.get("name"), next((i[7:] for i in e.get("ids") or [] if i.startswith("DE-VAT:")), None), next((i[6:] for i in e.get("ids") or [] if i.startswith("DE-HR:")), None)))
    return out
with ThreadPoolExecutor(4) as ex:
    for L in ex.map(names, [(b, i) for b in ("de-v1", "mastr-v1") for i in range(NS)]):
        for b, n, v, hr in L:
            if hr == "alias": ALIAS[b].add(n); continue
            if b in NEED and n: HELD[b].add(n)
            if v in VATS and hr: BYVAT.setdefault(v, set()).add(hr)
print("numbers on the pages", len(NEED), "held already", len(HELD), "VAT numbers held", len(BYVAT), flush=True)
FORMS = set("GMBH AG SE KG OHG UG EG MBH CO GGMBH KGAA HAFTUNGSBESCHRANKT GESELLSCHAFT BESCHRANKTER HAFTUNG MIT AKTIENGESELLSCHAFT DIE DER DAS UND U DR FIRMA VERWALTUNGS BETEILIGUNGS".split())
def first(n): return [w for w in norm(n) if w not in FORMS and len(w) > 1]
def fits(held, firms, dom):
    d = re.sub(r"[^a-z0-9]", "", dom.rsplit(".", 1)[0].lower()); P = [set(first(f)) for f in firms]
    for h in held:
        w = first(h)
        if not w: continue
        if any(w[0] in p or len(set(w) & p) >= 2 for p in P) or len(w[0]) >= 4 and w[0].lower().replace("ae", "a") in d.replace("ae", "a"): return True
    return False
LEGAL = re.compile(r"(?i)\b(gmbh|ag|se|kg|ohg|ug \(haftungsbeschränkt\)|ug|eg|e\.? ?g\.?|mbh|ggmbh|kgaa|aktiengesellschaft|genossenschaft|gesellschaft mit beschränkter haftung)\W*$")
W = writer("imprint-v1"); seen, made = set(), {}
def company(b, name, ids, cc, r, new):
    ev = {"src": "company-legal-notice", "url": r["u"], "seen": r["day"], "as_of": r["day"]}
    if b in made: return ev
    made[b] = 1; web = r["d"]
    W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "ids": ids, "country": cc, "status": f"Trading: its own website names it on {r['day']}", "status_as_of": r["day"], "website": web, "ev": ev}))
    for i in ids: W.put("ids", b, {"id": i, "bid": b, "method": "official_id" if not i.startswith("DE-VAT") else "stated"}) if not i.startswith("DE-VAT") else None
    st["companies"] += 1; st["companies new to us" if new else "companies already held"] += 1; return ev
def people(b, key, P, ev, suffix=""):
    for n, post in P:
        n = clean(n); x = person_bid(f"DE-PERSON-LOCAL:{key.upper()}|{' '.join(norm(n)) or n}")
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "method": "unresolved_local", "ev": ev}); st["people"] += 1
        link(W, {"from": x, "to": b, "type": "officer_of", "role": post + suffix, "status": "active", "as_of": ev["as_of"], "basis": "source_states", "conf": .85, "method": "company_states", "ev": ev}); st["posts"] += 1
    if P: st["companies with a person named"] += 1
for r in R:
    P = [tuple(p) for p in r.get("people") or []]; F = [f for f in r.get("firms") or [] if LEGAL.search(f)]; H = []
    for k, n, c in r.get("hr") or []:
        if c: H.append((k, n, c)); continue
        v = {x for w in r.get("vat") or [] for x in BYVAT.get("DE" + w, ())}; hit = [x for x in v if x.endswith(f" {k} {n}")]   # the court is missing: the VAT number names the company
        if len(hit) == 1: H.append((k, n, hit[0][: -len(f" {k} {n}")])); st["court found by the VAT number"] += 1
    H = list(dict.fromkeys(H)); vat = [f"DE-VAT:DE{v}" for v in (r.get("vat") or []) if len(r["vat"]) == 1]
    if not H:
        if r.get("fn") and len(r["fn"]) == 1 and F:   # Austria
            b = company_bid("AT-FN", r["fn"][0]); ev = company(b, F[0], [f"AT-FN:{r['fn'][0]}"] + [f"AT-UID:ATU{x}" for x in r.get("atu") or [] if len(r["atu"]) == 1], "AT", r, True); people(b, "AT-FN " + r["fn"][0], P, ev); st["Austria"] += 1
        elif r.get("che") and len(r["che"]) == 1 and F:
            b = company_bid("CH-UID", "CHE" + r["che"][0]); ev = company(b, F[0], [f"CH-UID:CHE{r['che'][0]}"], "CH", r, False); people(b, "CH-UID " + r["che"][0], P, ev); st["Switzerland"] += 1
        else: st["no usable number or name"] += 1
        continue
    A, B = [h for h in H if h[0] == "HRA"], [h for h in H if h[0] != "HRA"]; plain = len(H) == 1 or len(A) == 1 and len(B) == 1
    if not plain: st["several companies on one page"] += 1
    for h in H:
        n0 = KEY(*h); b = company_bid("DE-HR", n0); held = HELD.get(b)
        if not held and n0 in ALIAS:
            Q = [(x, nm) for x, nm in ALIAS[n0] if nm and fits({nm}, F or r.get("firms") or [], r["d"])]
            if len(Q) == 1: b, held = Q[0][0], {Q[0][1]}; st["number held with an addition"] += 1
        if held:
            if not fits(held, F or r.get("firms") or [], r["d"]): st["number and name do not fit"] += 1; continue
            K = [f for f in F if fits(held, [f], "x.x")]; name = (K or sorted(held, key=len))[0]
        else:
            K = [f for f in F if bool(re.search(r"(?i)\b(KG|OHG|KGaA)\W*$", f)) == (h[0] == "HRA")]
            if not plain or not K or not first(K[0]): st["new number without a clear name"] += 1; continue
            name = K[0]
        ev = company(b, name, [f"DE-HR:{n0}"] + (vat if h is (A or B)[0] else []), "DE", r, not held)
        if plain and P: people(b, n0, [p for p in P if h[0] == "HRA" or not p[1].startswith("Managing shareholder") or True], ev, " (of the company that manages it)" if h[0] == "HRA" and B else "")
W.close(dict(st)); print(dict(st))
if not TEST and st["companies"] < 50_000: raise SystemExit("too few: look before it is used")
