"""Denmark into the graph, from every company's latest filed annual report (Danish Business Authority): the company, its figures and
financial standing, its directors and board, and the companies it holds shares in with the stake it states. Prints counts only."""
import collections, gzip, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import foreign, pycountry
from fin import link as standing
from resolve_keys import key
DAY = time.strftime("%Y-%m-%d"); SRC = "dk-virk-accounts"; st = collections.Counter()
R = {}
for p in range(4):
    b = store.get(f"src/reg/dk/part-{p}.jl.gz")
    if not b: raise SystemExit(f"part {p} not read yet")
    for x in gzip.decompress(b).decode().split("\n"):
        if x: j = json.loads(x); R[j["cvr"]] = j
print("reports", len(R), flush=True)
byname = collections.defaultdict(set)
for c, j in R.items():
    k = key("DK", j.get("name"))
    if k: byname[k].add(c)
FORM = [(r"\b(APS|ANPARTSSELSKAB)\b", "Private limited company (ApS)"), (r"\b(A ?/? ?S|AKTIESELSKAB)\b", "Public limited company (A/S)"), (r"\b(P ?/? ?S|PARTNERSELSKAB)\b", "Limited partnership company (P/S)"), (r"\b(K ?/? ?S|KOMMANDITSELSKAB)\b", "Limited partnership (K/S)"), (r"\b(I ?/? ?S|INTERESSENTSKAB)\b", "General partnership (I/S)"), (r"\b(IVS)\b", "Entrepreneurial company (IVS)"),
        (r"\b(AMBA|A M B A|ANDELSSELSKAB)\b", "Cooperative with limited liability"), (r"\bFOND(EN)?\b", "Foundation"), (r"\b(SE)\b$", "European company")]
CT = {"DANMARK": "DK", "SVERIGE": "SE", "NORGE": "NO", "TYSKLAND": "DE", "ENGLAND": "GB", "STORBRITANNIEN": "GB", "UK": "GB", "HOLLAND": "NL", "NEDERLANDENE": "NL", "FRANKRIG": "FR", "SPANIEN": "ES", "ITALIEN": "IT", "POLEN": "PL", "USA": "US", "KINA": "CN", "FINLAND": "FI", "ISLAND": "IS", "FÆRØERNE": "FO", "GRØNLAND": "GL", "SCHWEIZ": "CH", "ØSTRIG": "AT", "BELGIEN": "BE", "IRLAND": "IE", "TJEKKIET": "CZ", "UNGARN": "HU", "RUMÆNIEN": "RO", "LITAUEN": "LT", "LETLAND": "LV", "ESTLAND": "EE", "INDIEN": "IN", "TYRKIET": "TR", "GRÆKENLAND": "GR", "KROATIEN": "HR", "BULGARIEN": "BG", "UKRAINE": "UA", "RUSLAND": "RU", "SYDAFRIKA": "ZA", "AUSTRALIEN": "AU", "BRASILIEN": "BR", "HONGKONG": "HK", "DUBAI": "AE", "LUXEMBOURG": "LU", "SLOVAKIET": "SK"}
def land(o):   # the country in "Oslo, Norge", "Hamburg, Germany"; a Danish town alone is Denmark
    if not o: return None
    for w in reversed(re.split(r"[,/()\-]", o)):
        w = w.strip().upper().strip(". ")
        if w in CT: return CT[w]
        if len(w) >= 4:
            try: return pycountry.countries.lookup(w).alpha_2
            except LookupError: pass
    return None
TOWNS = {(j.get("city") or "").strip().upper() for j in R.values()} | {(j.get("office") or "").strip().upper() for j in R.values()}
W = Writer("dk-v1", ["entities", "ids", "links"]); no = lambda r: {k: v for k, v in r.items() if v not in (None, "", [])}
def put(l):
    l = no(l); W.put("links", l["from"], l)
    if shard(l["to"]) != shard(l["from"]): W.put("links", l["to"], l)
def pct(x):
    m = re.search(r"\d+(?:[.,]\d+)?", x or "")
    if not m: return None
    v = float(m.group(0).replace(",", ".")); v = v * 100 if v <= 1 else v; return round(v, 2) if 0 < v <= 100 else None
for c, j in R.items():
    b = company_bid("DK-CVR", c); nm = " ".join((j.get("name") or "").split()); up = " ".join(norm(nm)); ev = {"src": SRC, "seen": j.get("filed") or DAY, "url": f"https://datacvr.virk.dk/enhed/virksomhed/{c}"}
    if not nm: st["no_name"] += 1; continue
    a = " ".join(x for x in (j.get("street"), j.get("house")) if x)
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"DK-CVR:{c}"], "country": "DK", "legal_form": next((f for p, f in FORM if re.search(p, up)), None), "founded": j.get("founded") if re.match(r"\d{4}-\d\d-\d\d$", j.get("founded") or "") else None,
                                  "address": a or None, "city": (j.get("city") or j.get("office") or "").strip() or None, "postcode": j.get("postcode"), "activity": (j.get("activity") or "")[:200] or None, "auditor": j.get("auditor"), "ev": ev}))
    W.put("ids", b, {"id": f"DK-CVR:{c}", "bid": b, "method": "official_id"}); st["companies"] += 1
    q = {"d": j.get("end"), "ccy": j.get("ccy"), "cur": j.get("cur") or {}, "prev": j.get("prev") or {}, "going_concern_doubt": bool(j.get("doubt"))}
    for k in ("creditors_within_one_year", "creditors_after_one_year"):
        for d in (q["cur"], q["prev"]):
            if k in d: d[k] = abs(d[k])
    l = standing(b, q, SRC, ev["url"], j.get("filed") or DAY)
    if l: W.put("links", b, l); st["accounts"] += 1; st["standing_" + l["standing"]] += 1
    for who, role in (("x", "Executive board"), ("s", "Supervisory board")):
        for n in (j.get(who) or [])[:20]:
            n = re.sub(r"\s*\(.*?\)", "", n).strip(); w = norm(n)
            if len(w) < 2 or any(ch.isdigit() for ch in n): st["person_not_readable"] += 1; continue
            x = person_bid(f"DK-PERSON-LOCAL:{c}|{' '.join(w)}"); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "country": "DK", "method": "unresolved_local"})
            put({"from": x, "to": b, "type": "officer_of", "role": role, "status": "active", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev}); st["directors"] += 1
    for h in j.get("rel") or []:
        n = " ".join(h["n"].split()); s = pct(h.get("p")); k = key("DK", n); o = (h.get("o") or "").strip(); cc = land(o) or ("DK" if o.upper() in TOWNS else None)
        if not n or len(norm(n)) < 1 or key("DK", nm) == k: continue
        t = re.sub(r"\D", "", h.get("c") or ""); hit = byname.get(k) or set()
        if len(t) == 8 and t in R: y, m, cf = company_bid("DK-CVR", t), "official_id", 1.0
        elif len(hit) == 1 and cc in (None, "DK"): y, m, cf = company_bid("DK-CVR", next(iter(hit))), "country+unique_legal_name", 0.9
        else:
            y, m, cf = foreign.bid(cc, None, n)[0], "name", 0.6; W.put("entities", y, no({"bid": y, "kind": "company", "name": n, "country": cc, "city": o or None, "identity": "unresolved", "ev": ev}))
        if y == b: continue
        put({"from": b, "to": y, "type": "controls" if s is None or s >= 25 else "holds_shares", "share_pct": s, "pct": s if s is not None and s < 25 else None, "relation": h.get("t"), "status": "active", "as_of": j.get("end"), "basis": "source_states", "conf": cf, "method": m, "ev": ev}); st["holdings"] += 1; st["holdings_matched" if m != "name" else "holdings_named_only"] += 1; st["holdings_with_stake"] += s is not None
print("denmark", dict(st), flush=True); W.close(dict(st))
