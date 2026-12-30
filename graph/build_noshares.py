"""noshares-v1: who owns Norwegian companies at the end of 2025: every person and firm holding 1% or more, with the exact share (the Norwegian Tax Administration's register of shareholders, given out on request under Norway's tax administration law).
The extract was requested by and handed to this project; the condition in its cover letter is that data protection law is followed. The file kept in our own storage was cut down first: no birth year, no post code, no town; holdings under 1% (small investors in listed companies) are not kept.
A person is joined to the person already on the national register (no-v1) only where he holds a role in a company he owns shares in, and name and year of birth agree there and point to one person; a one-way mark stands for name and year, so neither is stored.
Prints counts only.   Usage: build_noshares.py [test]"""
import collections, gzip, hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign, pycountry
st = collections.Counter(); ev = {"src": "no-skatteetaten-shares", "seen": "2025-12-31", "url": "https://www.skatteetaten.no/en/business-and-organisation/reporting-and-industries/industries-special-regulations/limited-companies/"}
mark = lambda *a: hashlib.sha256(("no-sh|" + "|".join(a)).encode()).hexdigest()[:20]; LIVE = set(); ROLE = collections.defaultdict(set)   # (company, mark of name and year) -> people of the register
D = [json.loads(l) for l in gzip.decompress(store.get("src/names/no-shares/2025.jl.gz")).decode().split("\n") if l]; mine = {company_bid("NO-ORG", d[0]): d for d in D}; firms = {company_bid("NO-ORG", x[1]) for d in D for x in d[4] if x[0] == "f"}; M = {}; print("companies in the file", len(D), flush=True)
def lines(kind, i):
    d = store.get(f"src/graph/no-v1/{kind}/{i:03d}.jl.gz"); return gzip.decompress(d).decode().split("\n") if d else []
for i in range(NS):
    for l in lines("entities", i):
        if not l: continue
        e = json.loads(l)
        if e.get("kind") == "person": M[e["bid"]] = mark(" ".join(sorted(norm(e["name"]))), str(e.get("birth") or "")[:4])
        elif e["bid"] in mine or e["bid"] in firms: LIVE.add(e["bid"])
for i in range(NS):
    for l in lines("links", i):
        if '"pe_' in l and (x := json.loads(l))["to"] in mine and x["from"] in M: ROLE[(x["to"], M[x["from"]])].add(x["from"])
same = collections.defaultdict(set)   # the file's own mark of a holder -> people of the register met inside a company he owns
for b, d in mine.items():
    for x in d[4]:
        if x[0] == "p" and x[5]: same[x[1]] |= ROLE.get((b, x[5]), set())
cc = lambda a: (getattr(pycountry.countries.get(alpha_3=a), "alpha_2", None) if len(a or "") == 3 else a) or None
W = writer("noshares-v1"); seen = set(); who = set(); have = set()
def ent(b, rec):
    if b not in seen: seen.add(b); W.put("entities", b, no(rec))
for b, (org, name, total, fit, H) in mine.items():
    if b not in LIVE: ent(b, {"bid": b, "kind": "company", "name": name, "ids": [f"NO-ORG:{org}"], "country": "NO", "ev": ev}); W.put("ids", b, {"id": f"NO-ORG:{org}", "bid": b, "method": "official_id"}); st["companies not on the live register"] += 1
    for x in H:
        t, k, nm, land, pct = x[:5]
        if t == "f":
            o, how, conf = company_bid("NO-ORG", k), "official_id", 0.98; st["holdings of Norwegian firms"] += 1
            if o not in LIVE and o not in mine: ent(o, {"bid": o, "kind": "company", "name": nm, "ids": [f"NO-ORG:{k}"], "country": "NO", "ev": ev})
            if o == b: st["a company's own shares: left out"] += 1; continue
        elif t == "p":
            s = same.get(k) or set()
            if len(s) == 1: o, how, conf = next(iter(s)), "name+birth_year+role in the same company", 0.95; st["holdings of people already on the register"] += 1
            else: o, how, conf = person_bid(f"NO-SHARE:{k}"), "unresolved_local", 0.93; ent(o, {"bid": o, "kind": "person", "name": nm.title() if nm.isupper() else nm, "method": how}); st["holdings of people new to us"] += 1
            who.add(o); have.add(b)
        else:
            if not is_org(nm): st["holder neither a person nor a firm with a number: left out"] += 1; continue
            c = cc(land); o, how = foreign.bid(c, None, nm); conf = 0.9; ent(o, {"bid": o, "kind": "company", "name": nm, "country": c, "identity": "unresolved", "ev": ev}); st["holdings of foreign firms"] += 1
        link(W, {"from": o, "to": b, "type": "controls" if pct >= 25 else "holds_shares", "share_pct": round(pct, 2), "pct": round(pct, 2) if pct < 25 else None, "role": "Shareholder", "status": "active", "as_of": "2025-12-31", "basis": "source_states", "conf": conf, "method": how, "ev": ev}); st["holdings"] += 1
st["people who own"], st["companies with a named person as owner"], st["of the people, joined to the register"] = len(who), len(have), sum(1 for v in same.values() if len(v) == 1); st["marks meeting two people: not joined"] = sum(1 for v in same.values() if len(v) > 1)
if not TEST and len(have) < 250_000: raise SystemExit("too few companies: nothing written")
W.close(dict(st))
