"""plpeople-v1: who owns and who runs Poland's companies, partnerships, cooperatives, foundations and associations, by name: partners with their share, board, supervisory board, holders of procuration, liquidators.
Source: Court and Economic Gazette (Monitor Sadowy i Gospodarczy, Ministry of Justice), every entry of the National Court Register since 2001, read by registers/pl_gazette.py into src/pl-gazette/YEAR.jl.gz.
The register's open interface (pl-v1) masks people's names; the gazette prints them. Each company's entries are read in order of date and number, so a person who left is shown as gone.
Limited companies name partners who hold at least a tenth of the capital. Never kept: personal numbers, addresses. Prints counts only.   Usage: build_plpeople.py [test] [folder with YEAR.jl files]"""
import collections, glob, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
URL = "https://wyszukiwarka-msig.ms.gov.pl/"; st = collections.Counter(); ev = {"src": "pl-msig", "seen": DAY, "url": URL}; PASSES = 1 if ARGS else 6
if ARGS: FILES = sorted(glob.glob(os.path.join(ARGS[0], "*.jl"))); lines = lambda f: open(f, encoding="utf-8")
else: have = {k for k, _ in store.ls("src/pl-gazette/")}; FILES = [f"src/pl-gazette/{y}.jl.gz" for y in range(2001, int(DAY[:4]) + 1)]; gap = [f for f in FILES if f not in have]; print("years not in storage", gap, flush=True); FILES = [f for f in FILES if f in have]; assert len(gap) <= 1, "years are missing"; lines = lambda f: gzip.decompress(store.get(f)).decode().split("\n")
ROLE = [(r"WICE ?PREZE|ZASTĘPCA PREZESA", "Deputy chair of the management board"), (r"PREZE|PREZS", "Chair of the management board"), (r"PRZEWODNICZĄC", "Chair"), (r"SKARBNIK", "Treasurer"), (r"SEKRETARZ", "Secretary"), (r"CZŁON|CZLON", "Member of the management board"), (r"DYREKTOR", "Director"), (r"KOMPLEMENTARIUSZ", "General partner"), (r"KURATOR", "Court-appointed guardian"), (r"SYNDYK", "Bankruptcy trustee")]; ROLE = [(re.compile(a), b) for a, b in ROLE]
def role(sec, v, rp):
    if sec == "N": return "Member of the supervisory board"
    if sec == "P": return "Holder of a power of procuration"
    if sec == "L": return "Liquidator"
    for rx, e in ROLE:
        if rx.search(v or ""): return e
    return "Partner who represents the company" if rp else "Member of the management board"
def num(x):
    x = re.sub(r"\s", "", x or "").strip(".,"); m = re.fullmatch(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:[.,](\d{1,2}))?", x); return float(m[1].replace(".", "") + "." + (m[2] or "0")) if m else None
WORTH = re.compile(r"WARTO\w*(?: NOMINALN\w*)?(?: \w+)? ?:? ?([\d][\d .]*(?:,\d{1,2})?)"); SHARES = re.compile(r"(\d[\d .]*) ?(?:\([^)]*\) ?)?(?:RÓWNYCH |CAŁYCH )?UDZIA")
key = lambda n: " ".join(sorted(norm(n))) or n.casefold()
def cap(n): return " ".join("-".join(p[:1] + p[1:].lower() for p in w.split("-")) for w in n.split())
W = writer("plpeople-v1"); named, owned, run, seen = set(), set(), set(), set()
for P in range(PASSES):
    E = collections.defaultdict(list)
    for f in FILES:
        for l in lines(f):
            if len(l) < 10 or int(l[6:16]) % PASSES != P: continue
            o = json.loads(l); E[o["k"]].append(o); st["entries read"] += 1
    for krs, L in E.items():
        L.sort(key=lambda o: (o["d"], o["n"])); b = company_bid("PL-KRS", krs); now, gone, capital, town, rp, end = {}, [], None, None, 0, None
        for o in L:
            capital = num(o.get("cap")) or capital; town = o.get("t") or town; rp = o.get("rp", rp)
            for sec, p, v, *a in o.get("out", []):
                k = (sec, key(p[0])); h = now.pop(k, None)
                if h is None and p[2] == "p":   # a name spelt with one given name more or less
                    c = [q for q in now if q[0] == sec and len(set(q[1].split()) & set(k[1].split())) >= 2]
                    if len(c) == 1: h = now.pop(c[0])
                gone.append((sec, p, h[1] if h else v, h[2] if h else None, o["d"], bool(a), h[4] if h else rp))
            for sec, p, v, *a in o.get("in", []): k = (sec, key(p[0])); now[k] = [p, v or (now[k][1] if k in now else None), now[k][2] if k in now else o["d"], bool(a), rp]
            for sec, p, v in o.get("ch", []):
                k = (sec, key(p[0]))
                if k in now: now[k][1] = v
                else: now[k] = [p, v, None, False, rp]
            if o.get("gone"): end = o["d"]
        if not now and not gone: st["companies with nobody named"] += 1; continue
        W.put("entities", b, no({"bid": b, "kind": "company", "name": L[-1]["c"], "ids": ["PL-KRS:" + krs], "country": "PL", "city": cap(town) if town else None, "status": "Removed from the register" if end else None, "ev": ev})); W.put("ids", b, {"id": "PL-KRS:" + krs, "bid": b, "method": "official_id"}); st["companies and bodies"] += 1
        def put(sec, p, v, d1, d2, whole, rep):
            if p[2] == "p": x = person_bid(f"PL-KRS-LOCAL:{krs}|{key(p[0])}"); meth = "unresolved_local"; rec = {"bid": x, "kind": "person", "name": cap(p[0]), "method": meth}
            elif p[1]: x = company_bid("PL-KRS", p[1]); meth = "official_id"; rec = {"bid": x, "kind": "company", "name": p[0], "ids": ["PL-KRS:" + p[1]], "country": "PL", "ev": ev}
            else: x = company_bid("PL-GAZETTE-NAME", key(p[0])); meth = "name"; rec = {"bid": x, "kind": "company", "name": p[0], "identity": "unresolved", "ev": ev}
            if x == b: return
            if x not in seen: seen.add(x); W.put("entities", x, rec)
            live = not d2 and not end; base = {"from": x, "to": b, "from_date": d1, "to_date": d2 or end, "status": "active" if live else "ended", "basis": "source_states", "conf": 0.9 if meth != "name" else 0.6, "method": meth, "ev": ev}
            if sec == "W":
                m = WORTH.search(v or ""); w = num(m[1]) if m else None; pc = 100.0 if whole else round(100 * w / capital, 2) if w and capital and w <= capital * 1.001 else None; q = SHARES.search(v or ""); big = pc is None or pc >= 25
                link(W, {**base, "type": "controls" if big else "holds_shares", "role": "Sole owner" if pc and pc > 99.9 else "Partner", "share_pct": pc if big else None, "pct": None if big else pc, "shares": num(q[1]) if q else None}); st["owners"] += 1; st["owners with a percentage"] += pc is not None; st["owners who are people"] += p[2] == "p"
                if live: owned.add(krs)
            else:
                link(W, {**base, "type": "officer_of", "role": role(sec, v, rep)}); st["officers"] += 1; st["officers of today"] += live
                if live: run.add(krs)
        for (sec, _), (p, v, d1, whole, rep) in now.items(): put(sec, p, v, d1, None, whole, rep)
        for sec, p, v, d1, d2, whole, rep in gone: put(sec, p, v, d1, d2, whole, rep)
    E.clear()
st["companies with an owner of today"] = len(owned); st["companies with an officer of today"] = len(run); st["companies with an owner or officer of today"] = len(owned | run)
if not TEST and len(owned | run) < 500_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
