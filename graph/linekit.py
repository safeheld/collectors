"""Shared by the builds that say what line of business a company is in from an official list that gives names and places but no company number (cannabis-v1, coalus-v1): finds the company's own record in the registers we hold, and the companies above it.
A name joins only where the whole name AND its legal form are the same and the state or province agrees (or the name itself is a Canadian company number, or the parent the source names is the parent that lists the company in its yearly report). Two that fit equally in one register: no join. Never on a name alone. Prints counts only."""
import collections, gzip, hashlib, json, os, re, sys
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from legalname import words as _words
from thinkit import states, CA as PROVINCES
SAME = {"INCORPORATED": "INC", "CORPORATION": "CORP", "COMPANY": "CO", "LIMITED": "LTD", "LIMITEE": "LTEE", "INCORPOREE": "INC"}
def key(n):   # the whole name, legal form included, one way of writing each form: "Alabama Power Co." and "ALABAMA POWER COMPANY" are one, "Smith Farms Inc" and "Smith Farms Ltd" are two
    s = re.sub(r"\s*/[A-Z]{2,3}/?\s*$", "", str(n or "").upper()); out, run = [], ""
    for x in _words(s.replace("’", "'").replace("'", "")):
        if len(x) == 1 and x.isalpha(): run += x; continue
        if run: out.append(run); run = ""
        out.append(x)
    if run: out.append(run)
    if len(out) > 1 and out[0] == "THE": out = out[1:]
    return " ".join(SAME.get(x, x) for x in out if x != "AND")
DEAD = re.compile(r"(?i)inactive|dissol|terminat|forfeit|withdr[ae]w|merged|cancel|revok|void|expired|struck|removed|closed|ceased|liquidat|discontinu|amalgamat")
NAME = re.compile(r'"name": ?"((?:[^"\\]|\\.){2,200})"'); FLAT = str.maketrans("ÀÂÄÇÉÈÊËÎÏÔÖÙÛÜ", "AAACEEEEIIOOUUU"); PRE = lambda s: re.sub(r"[^A-Z0-9]", "", re.sub(r"^THE ", "", s.upper().translate(FLAT)))[:6]; LONG = {v: k for k, v in SAME.items()}
WANT, FIRST = {}, set()
REGISTER = re.compile(r"^(CA-CORP|SEC-CIK|LEI|US-(?!NPI|DOT|FRN|PPP|SBA|MC|EPA|RCRA|CMS|PECOS)[A-Z-]+|CA-BN)$"); ORDER = ("SEC-CIK", "LEI", "CA-CORP")
def _scan(t):
    b, i = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); out = []; n = 0
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        n += 1; m = NAME.search(line)
        if not m or PRE(m[1]) not in FIRST and '"name_en"' not in line: continue
        e = json.loads(line)
        if e.get("kind") != "company" or e.get("identity") == "unresolved" or e.get("one_person") or e.get("alias"): continue
        c = str(e.get("country") or "")[:2]
        for k in {key(e.get("name")), key(e.get("name_en"))} - {""}:
            if c in WANT.get(k, ()):
                S = sorted({x.partition(":")[0] for x in map(str, e.get("ids") or []) if REGISTER.match(x.partition(":")[0])})
                if S: out.append((k, c, e["bid"], S, sorted(states(c, e)), bool(DEAD.search(str(e.get("status") or "")) or e.get("ended") or e.get("dissolved")), [str(x) for x in e.get("ids")][:6], bool(e.get("tickers") or e.get("exchanges") or e.get("listed"))))
    return out, n
def candidates(want, builds):   # want: {name key: set of countries}
    WANT.update(want); FIRST.update({PRE(k) for k in want} | {PRE(" ".join(LONG.get(x, x) for x in k.split())) for k in want} | {PRE(k.replace(" INC", " INCORPORATED")) for k in want}); C = collections.defaultdict(list); n = 0
    with get_context("fork").Pool(4, maxtasksperchild=64) as pool:
        for r, m in pool.imap_unordered(_scan, [(b, i) for b in builds for i in range(NS)], chunksize=4):
            n += m
            for x in r: C[x[0]].append(x[1:])
    print("records read", n, "names with a candidate", len(C), "of", len(want), flush=True)
    if n < 5_000_000: raise SystemExit("the registers were not read whole: nothing written")
    return C
def choose(L, c, places, lead, st, also=lambda b: False):   # the records of one name that stand for the company: [(bid, how)]
    L = [x for x in L if x[0] == c and not x[4]]
    if not L: st["join: no live register record of that whole name"] += 1; return []
    ok = [(x, "whole_name+legal_form+state") for x in L if set(x[3]) & set(places)] or [(x, "whole_name+legal_form+parent_named_by_the_source") for x in L if also(x[1])]
    if not ok: st["join: same name, but in another state or province: left apart"] += 1; return []
    by = collections.defaultdict(dict)
    for x, how in ok:
        for s in x[2]: by[s].setdefault(lead(x[1]), (x, how))
    out = {}
    for s, G in by.items():
        if len(G) == 1: g, v = next(iter(G.items())); g not in out and out.__setitem__(g, (v[0][1], v[1]))
        elif s != "CA-BN" and s in ORDER: st["join: two in one register: left apart"] += 1; return []
    if not out: st["join: two in one register: left apart"] += 1
    return list(out.values())[:4]
def exhibits():   # the subsidiary lists of yearly reports to the US stock exchange supervisor: the filer's number -> its list
    import build_sec
    by = {r["id"][8:]: r for r in (json.loads(x) for x in gzip.decompress(store.get("src/fin/us/latest.jl.gz")).decode().split("\n") if x)}; ex = {}
    for x in gzip.decompress(store.get("src/notices/us/ex21.jsonl.gz")).decode().split("\n"):
        if x:
            r = json.loads(x); c = str(int(r["cik"]))
            if c not in ex or r["date"] > ex[c]["date"]: ex[c] = r
    S = build_sec.joint({c: (r, build_sec.subs(r["text"])) for c, r in ex.items()}, {c: r["name"] for c, r in by.items()}); print("yearly reports with a list", len(S), flush=True); return S, by
PV = re.compile(r"\b(" + "|".join(sorted(map(re.escape, PROVINCES), key=len, reverse=True)) + r"|B\.?C\.?|ON|AB|QC|SK|MB|NS|NB)\b")
def province(text, n):   # the province a yearly report writes beside a Canadian company; "Canada" for one under federal law
    i = text.find(n)
    if i < 0: return None
    s = " ".join(text[i + len(n):i + len(n) + 90].split("\n")[:2]).upper(); m = PV.search(s); p = m and m[1].replace(".", ""); return PROVINCES.get(p, p) if p else "Canada" if "CANADA" in s else None
def parents(X, S, by, own):   # X: name key -> set of states; own: key -> set of states of the record joined. Gives key -> {filer: (report, share)}
    P = collections.defaultdict(dict)
    for c, (r, s) in S.items():
        for n, p, pc in s:
            k = key(n)
            if k not in X or p[0] not in ("US", "CA"): continue
            z = p[1] if p[0] == "US" else province(r["text"], n)
            P[k][c] = (r, pc, p[0], z)
    return P
def above(bids, builds=("uk-v1", "contracts-v1", "wdlead-v1")):   # the parents our graph holds for these records: stated to the global identifier register, to the US government's purchasing register, or written in Wikidata (by volunteers: marked so). record -> {parent: how}
    U = collections.defaultdict(dict); by = collections.defaultdict(set); HOW = {"uk-v1": "lei_parent_statement", "contracts-v1": "us_purchasing_register_parent", "wdlead-v1": "wikidata_parent"}
    for b in bids: by[shard(b)].add(b)
    from concurrent.futures import ThreadPoolExecutor
    def one(t):
        d = store.get(f"src/graph/{t[0]}/links/{t[1]:03d}.jl.gz"); out = []
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            if 'parent_of"' not in line and '"controls"' not in line: continue
            l = json.loads(line); sh = l.get("share_pct") or l.get("pct")
            if l.get("to") not in by[t[1]] or not str(l.get("from")).startswith("co_") or l.get("status") in ("ended", "ceased", "former") or l.get("to_date") and l["to_date"] <= DAY or sh and sh <= 50: continue
            if l.get("type") in ("parent_of", "ultimate_parent_of") or l.get("type") == "controls" and t[0] == "wdlead-v1": out.append((l["to"], l["from"], HOW[t[0]]))
        return out
    with ThreadPoolExecutor(6) as ex:
        for r in ex.map(one, [(b, i) for b in builds for i in sorted(by)]):
            for a, p, t in r: U[a].setdefault(p, t)
    return U
def names_of(bids, builds=("uk-v1", "sec-v1", "ca-v1", "us-v1", "contracts-v1", "wdlead-v1")):   # the name each record carries, and whether its shares are listed
    by = collections.defaultdict(set); N = {}
    for b in bids: by[shard(b)].add(b)
    from concurrent.futures import ThreadPoolExecutor
    def one(t):
        d = store.get(f"src/graph/{t[0]}/entities/{t[1]:03d}.jl.gz"); out = []
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            m = re.search(r'"bid": ?"([a-z]{2}_[0-9a-f]{16})"', line)
            if m and m[1] in by[t[1]]: e = json.loads(line); out.append((m[1], e.get("name_en") or e.get("name"), bool(e.get("tickers") or e.get("exchanges") or e.get("listed"))))
        return out
    with ThreadPoolExecutor(6) as ex:
        for r in ex.map(one, [(b, i) for b in builds for i in sorted(by)]):
            for b, n, l in r: o = N.setdefault(b, [n, False]); o[1] |= l
    return N
def traded():   # records that stand on a market in the listings we hold
    L = set()
    for i in range(NS):
        d = store.get(f"src/graph/listings-v1/links/{i:03d}.jl.gz")
        L |= {json.loads(x)["from"] for x in gzip.decompress(d).decode().split("\n") if '"listed_on"' in x} if d else set()
    return L
def digest(name, i): return hashlib.sha256(f"{key(name)}|{i}".encode()).hexdigest()[:12]
def checked(J, st, C=None):   # the hand check: a person has worked out, away from here, which official number each of a few names belongs to; only fingerprints of those answers arrive (CHECK), and only counts leave
    W = dict(x.split(":") for x in (os.environ.get("CHECK") or "").split(",") if ":" in x)   # fingerprint of the name -> fingerprint of name and right number
    if not W: return
    T = collections.Counter()
    for k, ids in J.items():
        h = hashlib.sha256(k.encode()).hexdigest()[:12]
        if h in W:
            T["checked by hand and joined"] += 1; T["right" if W[h] in {digest(k, i) for i in ids} else "not the number worked out by hand"] += 1
            if W[h] not in {digest(k, i) for i in ids}:   # which question it was, by its place, and what kind of record was taken instead
                L = (C or {}).get(k, []); own = [x for x in L if W[h] in {digest(k, i) for i in x[5]}]
                print("HAND CHECK question", list(W).index(h) + 1, "joined to records of", sorted({i.partition(":")[0] for i in ids}), "| the right number is held:", bool(own), "closed:", [x[4] for x in own], "states", [x[3] for x in own], "| records of the name", len(L), flush=True)
    T["asked"] = len(W); print("HAND CHECK", dict(T), flush=True)
def asked(own, up):   # did the general rule reach a few companies? They are asked by the fingerprint of their name (ASK) and answered by their place in the question
    for n, h in enumerate(filter(None, (os.environ.get("ASK") or "").split(",")), 1):
        f = lambda k: hashlib.sha256(k.encode()).hexdigest()[:12] == h; print("ASKED", n, "itself:", next((v for k, v in own.items() if f(k)), "no"), "| through companies it owns:", max([v for k, v in up.items() if f(k)] or [0]), flush=True)
def asked_filers(S, by, X):   # and what their yearly report holds: how many companies it lists, how many in Canada, how many of those the official list names, and how the province reads
    for n, h in enumerate(filter(None, (os.environ.get("ASK") or "").split(",")), 1):
        for c, r in by.items():
            if hashlib.sha256(key(r["name"]).encode()).hexdigest()[:12] != h: continue
            L = S[c][1] if c in S else []; E = S[c][0] if c in S else {}; W = [(n_, p) for n_, p, _ in L if key(n_) in X]
            print("ASKED FILER", n, "list held:", c in S, E.get("form"), E.get("date"), "listed", len(L), "in Canada", sum(p[0] == "CA" for _, p, _ in L), "on the official list", len(W), collections.Counter((p[0], p[1] if p[0] == "US" else province(E["text"], n_)) for n_, p in W), "official names found anywhere in the text", sum(k in key(E.get("text", "")[:200000]) for k in X), flush=True)
