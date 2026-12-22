"""Three official ownership layers: Alaska (Division of Corporations: companies with their officers, directors, members and shareholders),
Slovakia (Register of Public Sector Partners: beneficial owners of firms that contract with the state, with public officials marked) and
Latvia (companies that hold shares in Latvian companies). Prints counts only."""
import collections, gzip, io, json, os, re, sys, tarfile
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import foreign
AS_OF = "2026-12"; st = collections.Counter()
def layer(name, pre):
    for p in range(json.loads(store.get(f"src/fin/layers/{name}/done.json"))["parts"]):
        t = tarfile.open(fileobj=io.BytesIO(store.get(f"src/fin/layers/{name}/p{p:03d}.tar")))
        for m in t:
            if m.name.startswith(pre): yield json.loads(gzip.decompress(t.extractfile(m).read()))
W = Writer("more-v1", ["entities", "ids", "links"]); no = lambda r: {k: v for k, v in r.items() if v not in (None, "")}
def link(l):
    l = no(l); W.put("links", l["to"], l)
    if shard(l["from"]) != shard(l["to"]): W.put("links", l["from"], l)
ORG = re.compile(r"\b(LLC|L L C|INC|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|LP|LLP|TRUST|HOLDINGS?|GROUP|PARTNERS\w*|FOUNDATION|ENTERPRISES|INVESTMENTS|ASSOCIATION|TRIBE|VILLAGE|CORPORATE|BANK|FUND|ESTATE)\b")
live = set(); EV = {"src": "us-ak-corporations", "seen": AS_OF}
for f in layer("ak", "rdata/e/o"):
    for g in f.values():
        for e in g:
            n = e["i"].removeprefix("AK ").strip(); b = company_bid("US-AK", n); live.add(n); city, _, s = (e.get("w") or "").rpartition(",")
            W.put("entities", b, no({"bid": b, "kind": "company", "name": e["n"], "ids": [f"US-AK:{n}"], "country": "US", "region": "AK", "legal_form": e.get("t"), "status": e.get("s"), "founded": e.get("d"), "formed_in": e.get("j"), "city": city.strip() or None, "state": s.strip() or None, "ev": EV})); W.put("ids", b, {"id": f"US-AK:{n}", "bid": b, "method": "official_id"}); st["alaska_companies"] += 1
OWN = re.compile(r"shareholder|\bmember\b|limited partner|owner"); 
for f in layer("ak", "rdata/p/c"):
    for k, ps in f.items():
        n = k.removeprefix("US:AK ").strip()
        if n not in live: continue
        b = company_bid("US-AK", n)
        for p in ps:
            nm, role = " ".join(p[0].split()), p[1]; nk = " ".join(norm(nm))
            if len(nk) < 4: continue
            if "(company)" in role or ORG.search(nk): x = foreign.bid("US", None, nm)[0]; m, c = "name", 0.6; W.put("entities", x, {"bid": x, "kind": "company", "name": nm, "country": "US", "identity": "unresolved", "ev": EV})
            else: x = person_bid(f"US-AK-LOCAL:{n}|{nk}"); m, c = "unresolved_local", 0.5; W.put("entities", x, {"bid": x, "kind": "person", "name": nm, "method": m})
            rs = [r.replace("(company)", "").strip() for r in role.split(",")]; own = [r for r in rs if OWN.search(r)]; off = [r for r in rs if r not in own]; base = {"from": x, "to": b, "status": "active", "basis": "source_states", "conf": c, "method": m, "ev": EV}
            if own: link({**base, "type": "controls", "control": own}); st["alaska_owners"] += 1
            if off: link({**base, "type": "officer_of", "role": ", ".join(off)[:80].capitalize()}); st["alaska_officers"] += 1
EV = {"src": "sk-rpvs", "seen": AS_OF}
for f in layer("sk-people", "rdata/ps/c"):
    for k, ps in f.items():
        n = k.partition(":")[2].zfill(8); b = company_bid("SK-ICO", n)
        for p in ps:
            nm, dob, a, z = " ".join(p[0].split()), (p[3] or "")[:7], p[6], p[7]; nk = " ".join(norm(nm))
            if len(nk) < 5: continue
            x = person_bid(f"SK-PERSON:{nk}|{dob}") if dob else person_bid(f"SK-PERSON-LOCAL:{n}|{nk}"); m = "name+dob" if dob else "unresolved_local"
            W.put("entities", x, no({"bid": x, "kind": "person", "name": nm, "birth": dob or None, "method": m})); link({"from": x, "to": b, "type": "beneficial_owner_of", "from_date": a, "to_date": z, "status": "ended" if z else "active", "basis": "source_states", "conf": 0.9 if dob else 0.5, "method": m, "ev": EV}); st["slovak_owners"] += 1
            if "politically exposed" in (p[2] or "") and not z:
                W.put("links", b, {"from": b, "to": x, "type": "political_exposure", "person_name": nm, "role_here": "Beneficial owner", "tier": "national", "in_office": True, "match": "stated by the register", "positions": [{"position": "Public official under Slovak law", "country": "SK", "src": "Register of Public Sector Partners, Slovakia"}], "status": "active", "basis": "source_states", "conf": 0.97, "method": "source_states", "ev": EV}); st["slovak_officials"] += 1
EV = {"src": "lv-ur", "seen": AS_OF}
for f in layer("lv-people", "rdata/p/c"):
    for k, ps in f.items():
        b = company_bid("LV-REG", k.partition(":")[2])
        for p in ps:
            m = re.search(r"Latvian company (\d{11})", p[1]); pc = re.search(r"owns ([\d.]+)%", p[2] or "")
            if m: x = company_bid("LV-REG", m.group(1)); mt, c = "official_id", 1.0
            else: x = foreign.bid("LV", None, p[0])[0]; mt, c = "name", 0.6; W.put("entities", x, {"bid": x, "kind": "company", "name": p[0], "identity": "unresolved", "ev": EV})
            if x == b: st["latvia_itself"] += 1; continue
            link({"from": x, "to": b, "type": "controls", "share_pct": float(pc.group(1)) if pc else None, "control": ["shareholder"], "from_date": p[6], "to_date": p[7], "status": "ended" if p[7] else "active", "basis": "source_states", "conf": c, "method": mt, "ev": EV}); st["latvia_corporate_owners"] += 1
print("more", dict(st), flush=True); W.close(dict(st))
