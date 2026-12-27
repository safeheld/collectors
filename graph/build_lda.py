"""lda-v1: who abroad owns companies that lobby in Washington. Every client of a lobbyist must be registered with the United States Congress, and the registration must name each foreign body that holds 20% or more of the client, or directs or pays for its
work, with the share it holds and its country (Lobbying Disclosure Act, 2 U.S.C. 1603(b)(4)). Read from the Congress's own service https://lda.gov/api/v1/filings/ , registrations and their amendments since 1999, no key needed (15 calls a minute, 25 a call).
Terms: https://lda.gov/api/tos/ "Data accessed through LDA.gov do not, and should not, include controls over its end use"; the day the data was read must be stated, and it is, on every link.
Kept: client (name, state, country), each foreign owner with its share, town and country, and other bodies the filing names as affiliated and paying. A share of 0 is written as an interest without a share. The latest filing for a client stands.
What is read is stored by year (src/lda/<year>-<kind>.jl.gz): an old year is read once. The first reading (123,098 registrations, 25 a page, 15 pages a minute as the service asks)
takes about seven hours: a run stops after RUN_SECONDS (5 hours) and the next goes on from there. Prints counts only.   Usage: build_lda.py | build_lda.py test <file or files of filings already read>"""
import collections, gzip, json, os, re, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import foreign, leibid, leinames; from legalname import legal; from whoiswhat import firm as firmlike
T0 = time.time(); BUDGET = float(os.environ.get("RUN_SECONDS", "18000")); st = collections.Counter(); API = "https://lda.gov/api/v1/filings/"
def slim(r):
    c = r.get("client") or {}; x = {k: r.get(k) for k in ("filing_uuid", "filing_type", "filing_year", "dt_posted", "termination_date")}; x["client"] = {k: c.get(k) for k in ("id", "client_id", "name", "state", "country", "ppb_country", "client_government_entity")}
    x["foreign"] = [{k: f.get(k) for k in ("name", "ownership_percentage", "city", "country", "ppb_country")} for f in r.get("foreign_entities") or []]; x["affiliated"] = [{k: f.get(k) for k in ("name", "city", "state", "country")} for f in r.get("affiliated_organizations") or []]; return x
def year(y, t):
    K = f"src/lda/{y}-{t}.jl.gz"; now = int(DAY[:4]); d = store.get(K) if y < now - 1 else None
    if d: yield from (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l); return
    out, p = [], 1
    while True:
        for k in range(8):
            try: d = json.loads(curl(f"{API}?filing_year={y}&filing_type={t}&page_size=25&page={p}", 120)); d["results"]; break
            except (ValueError, KeyError): time.sleep(20 * (k + 1))
        else: raise SystemExit(f"{y} {t} page {p} did not come: nothing written")
        out += [slim(r) for r in d["results"]]
        if not d.get("next"): break
        if time.time() - T0 > BUDGET: raise SystemExit(f"time is up in {y} {t} at page {p}: every whole year read so far is stored; start it again and it goes on from there. Nothing written")
        p += 1; time.sleep(4.1)
    store.put(K, gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in out).encode())); yield from out
def filings():
    if ARGS:
        for f in ARGS: yield from (json.loads(l) for l in open(f, encoding="utf-8") if l.endswith("}\n"))
        return
    for y in range(int(DAY[:4]), 1998, -1):   # newest first
        for t in ("RR", "RA"): yield from year(y, t)
obo = re.compile(r"(?i)^.*?\b(?:on behalf of|obo|o/b/o|for)\b\s*(.+?)\)?$"); fix = lambda n: re.sub(r"(?i)\s*\((?:f/?k/?a|formerly|fka|owns|informal)[^)]*\)?$", "", clean(n)).strip(" ,")
C = {}
for r in filings():
    st["registrations read"] += 1; c = r["client"]
    if not r["foreign"] and not C.get(c["id"]): continue
    k = c["id"]
    if k not in C or (r.get("dt_posted") or "") > (C[k].get("dt_posted") or ""): C[k] = r
C = {k: r for k, r in C.items() if r["foreign"]}; st["clients with a foreign owner or interest"] = len(C)
if not TEST and len(C) < 3000: raise SystemExit(f"too few: {dict(st)}: nothing written")
cc = lambda f: (f.get("country") or f.get("ppb_country") or "")[:2].upper() or None
N = leinames.load({(cc(f), fix(f["name"])) for r in C.values() for f in r["foreign"] if cc(f)} | {(c, fix(r["client"]["name"])) for r in C.values() for c in [(r["client"].get("country") or "")[:2]] if c}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("lda-v1"); seen = set()
def firm(name, c, ev, extra=None):
    h = N.find(c, name) if c else None
    if h: st["companies joined to their LEI"] += 1; return of(h[0]), "country+legal_name_unique", .8
    b = foreign.bid(c, None, name)[0]
    if b not in seen: seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "country": c, "identity": "unresolved", "ev": ev, **(extra or {})})); st["companies by name and country"] += 1
    return b, "country+name", .6
for k, r in sorted(C.items()):
    c = r["client"]; m = obo.match(clean(c["name"])); name = fix(m.group(1) if m and len(m.group(1)) > 4 else c["name"]); d = (r.get("dt_posted") or "")[:10]; ev = {"src": "us-lda", "seen": DAY, "as_of": d, "url": f"https://lda.gov/filings/public/filing/{r['filing_uuid']}/"}
    if c.get("client_government_entity"): st["clients that are governments, left out"] += 1; continue
    b, how, sure = firm(name, (c.get("country") or "US")[:2], ev, {"region": c.get("state")})
    for f in r["foreign"]:
        n, l = fix(f["name"]), cc(f)
        try: p = float(f.get("ownership_percentage") or 0)
        except ValueError: p = 0
        if len(n) < 3 or re.fullmatch(r"(?i)n/?a|none|unknown|various.*", n) or p > 100: st["entries that name nobody, left out"] += 1; continue
        if firmlike(n) or legal(l or "US", n)[1]: x, h2, s2 = firm(n, l, ev, {"city": clean(f.get("city")).title()})
        else:
            pn = re.sub(r"(?i)^(mr|mrs|ms|dr|sheikh?a?|h\.?e|hon)\.?\s+", "", n); x = person_bid(f"US-LDA-LOCAL:{b}|{' '.join(norm(pn))}"); h2, s2 = "unresolved_local", .5
            if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": pn.title() if pn.isupper() else pn, "method": "unresolved_local", "ev": ev}); st["owners who are people"] += 1
        if x == b: continue
        big = p >= 25; st["owners with 25% or more" if big else "owners with less than 25%" if p else "interest without a share"] += 1; st["owners in " + (l or "?")] += bool(p)
        link(W, {"from": x, "to": b, "type": "controls" if big else "holds_shares" if p else "connected_to", "role": "Owner abroad, as registered with the US Congress" if p else "Foreign body with an interest in the client's lobbying", "share_pct": p if big else None, "pct": p if p and not big else None, "as_of": d, "status": "active", "basis": "source_states", "conf": min(sure, s2), "method": h2, "ev": ev})
W.close(dict(st))
