"""gr-v1: Greece: who sat on the boards of joint-stock companies and who managed limited companies, by name, from the Government Gazette (issue ΤΑΕ-ΕΠΕ και ΓΕΜΗ, 1998 to 2017), National Printing House, read by registers/gr_gazette.py into src/gr-gazette/: https://search.et.gr
Dated history: each link carries the day of the last notice that names the person; nobody is said to be in office today. Names are kept in Greek and put into Latin letters by the state's own rule (ELOT 743).
Prints counts only.   Usage: build_gr.py [test] [folder with *.jl files]"""
import collections, glob, gzip, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
URL = "https://search.et.gr/"; ev = {"src": "gr-fek", "seen": DAY, "url": URL}; st = collections.Counter(); C = collections.defaultdict(list); G = {}
flat = lambda x: "".join(c for c in unicodedata.normalize("NFD", x) if not unicodedata.combining(c))
MAP = dict(zip("αβγδεζηθικλμνξοπρσςτυφχψω", "a v g d e z i th i k l m n x o p r s s t y f ch ps o".split()))
def latin(x):
    y = flat(x).lower(); y = re.sub(r"(^|(?<=\W))μπ", "b", y); y = y.replace("ου", "ou").replace("γγ", "ng").replace("γξ", "nx").replace("γχ", "nch"); y = re.sub(r"([αεη])υ(?=[αεηιουωβγδζλμνρ])", r"\1v", y); y = re.sub(r"([αεη])υ", r"\1f", y); y = "".join(MAP.get(c, c) for c in y)
    return re.sub(r"(^|[\s\-−.(«\"&/])([a-z])", lambda m: m[1] + m[2].upper(), y)
for f in (glob.glob(os.path.join(ARGS[0], "*.jl")) if ARGS else [k for k, _ in store.ls("src/gr-gazette/")]):
    for l in (open(f, encoding="utf-8") if ARGS else gzip.decompress(store.get(f)).decode().split("\n")):
        if len(l) < 10: continue
        o = json.loads(l); st["notices"] += 1; i = re.sub(r"[()]", "", o.get("id") or "")
        if o.get("g") and i: G[i] = o["g"]
        C[i or (o.get("g") and "G" + o["g"]) or "N" + re.sub(r"\W+", " ", flat(o["n"]).upper()).strip()].append(o)
POST = [(r"αντιπρ", "Deputy chair of the board"), (r"πρ[οό]εδ.*διευθ", "Chair and managing director"), (r"πρ[οό]εδ", "Chair of the board"), (r"διευθ", "Managing director"), (r"εντεταλ", "Executive director"), (r"διαχειρ", "Manager"), (r"ταμ", "Treasurer"), (r"γραμμ", "Secretary"), (r"μ[εέ]λο|σ[υύ]μβ", "Director")]
key = lambda n: " ".join(sorted(re.sub(r"[^A-Z ]", " ", latin(n).upper()).split())); W = writer("gr-v1")
for k, L in C.items():
    L.sort(key=lambda o: o.get("d") or o["y"][:4]); o = L[-1]; g = G.get(k) or next((x["g"] for x in reversed(L) if x.get("g")), None); ids = (["GR-GEMI:" + g] if g else []) + ([f"GR-ARMAE:{k}"] if k[0] not in "GN" else [])
    b = company_bid("GR-GEMI", g) if g else company_bid("GR-ARMAE", k) if ids else company_bid("GR-GAZETTE-NAME", k[1:]); nm = o["n"].replace("−", "-"); town = next((x["t"] for x in reversed(L) if x.get("t")), None)
    W.put("entities", b, no({"bid": b, "kind": "company", "name": latin(nm), "name_local": nm, "ids": ids, "country": "GR", "city": latin(town) if town else None, "identity": None if ids else "unresolved", "ev": ev}))
    st["companies"] += 1; st["with a register number"] += bool(ids); st["with a current register number (GEMI)"] += bool(g)
    for i in ids: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
    P = {}
    for x in L:
        for n, r in x["p"]: q = key(n); d = x.get("d") or x["y"][:4]; P[q] = (n, r, P[q][2] if q in P else d, d)
    for q, (n, r, d1, d2) in P.items():
        if not q: continue
        e = person_bid(f"GR-LOCAL:{k}|{q}"); W.put("entities", e, {"bid": e, "kind": "person", "name": latin(n), "name_local": n, "method": "unresolved_local"}); st["people named"] += 1
        link(W, {"type": "officer_of", "from": e, "to": b, "role": next((v for a, v in POST if re.search(a, r, re.I)), "Director") + f" (notice of {d2}; later changes not known)", "from_date": d1, "as_of": d2, "basis": "source_states", "conf": 0.8, "method": "unresolved_local", "ev": ev})
if not TEST and st["companies"] < 15000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
