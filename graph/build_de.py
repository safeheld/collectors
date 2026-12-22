"""Germany into the graph: the commercial, partnership, cooperative and association registers as published by OffeneRegister
(OpenCorporates, CC BY 4.0), read from the courts between 2017 and early 2019. Every record says the month it was read, so nobody
takes it for today's position. Sole traders are left out. German LEI records carry the court number: which registration authority
stands for which court is worked out from records where number and legal name both agree, and then number alone joins the two."""
import bz2, collections, gzip, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import key
import foreign
DAY = time.strftime("%Y-%m-%d"); SRC = "de-offeneregister"; F = "/tmp/de.bz2"; st = collections.Counter()
num = lambda art, n: f"{art} {n.strip()}"
lei = collections.defaultdict(list)   # court number -> [(authority, bid, name key)]
for i in range(NS):
    d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"src":"gleif"' not in line or '"DE' not in line: continue
        e = json.loads(line)
        if (e.get("country") or "")[:2] != "DE": continue
        for x in e.get("ids") or []:
            m = re.match(r"(RA\d{6}):\s*(HRB|HRA|GNR|VR|PR)\s*0*(\d+)(?:\s*([A-Z]{1,3}))?\b", x, re.I)
            if m: lei[(m.group(2).upper(), m.group(3))].append((m.group(1), e["bid"], key("DE", e.get("name")))); st["lei_records"] += 1
print("LEI", dict(st), flush=True)
for t in range(20):
    subprocess.run(["curl", "-sSL", "-C", "-", "--retry", "3", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", F, "https://daten.offeneregister.de/de_companies_ocdata.jsonl.bz2"])
    if os.path.exists(F) and os.path.getsize(F) >= 260_455_433: break
    time.sleep(10)
else: raise SystemExit("file not complete")
FORM = [(r"\bE\.? ?V\.?$", "Registered association (e.V.)"), (r"GMBH & CO\.? ?KGAA|KGAA|KOMMANDITGESELLSCHAFT AUF AKTIEN", "Partnership limited by shares (KGaA)"), (r"(GMBH|MBH|UG[^&]*|AG|SE|LTD\.?|LIMITED|STIFTUNG|HAFTUNGSBESCHR[^&]*)\s*(&|UND|U\.)\s*CO\.?,?.*(KG|KOMMANDITGESELLSCHAFT)", "Limited partnership with a corporate general partner (GmbH & Co. KG)"),
        (r"\bUG\b|UNTERNEHMERGESELLSCHAFT", "Entrepreneurial company (UG)"), (r"\bGMBH\b|\bG ?MBH\b|MIT BESCHR[ÄA]NKTER HAFTUNG|\bMBH\b", "Private limited company (GmbH)"), (r"\bAG\b|AKTIENGESELLSCHAFT", "Public limited company (AG)"), (r"\bSE\b", "European company (SE)"),
        (r"\bO\.?HG\b|OFFENE HANDELSGESELLSCHAFT", "General partnership (OHG)"), (r"\bKG\b|KOMMANDITGESELLSCHAFT", "Limited partnership (KG)"), (r"\bE\.? ?G\.?$|GENOSSENSCHAFT", "Cooperative (eG)"), (r"\bPARTG?\b|PARTNERSCHAFT", "Professional partnership"), (r"LIMITED|\bLTD\b", "Branch of a foreign company")]
FORM = [(re.compile(a), b) for a, b in FORM]; ART = {"VR": "Registered association (e.V.)", "GnR": "Cooperative (eG)", "PR": "Professional partnership"}
SOLE = re.compile(r"\bE\.? ?K(FM|FR|FFR)?\.?(\s*[,(]|$)|\bEINGETRAGENER? KAUF(MANN|FRAU)", re.I)
ROLE = {"Geschäftsführer": "Managing director", "Prokurist": "Authorised signatory (Prokurist)", "Persönlich haftender Gesellschafter": "General partner", "Liquidator": "Liquidator", "Vorstand": "Board member"}
MONTHS = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
ORG = re.compile(r"\b(GMBH|MBH|AG|KG|SE|UG|LTD|LIMITED|LLC|INC|BV|B V|SARL|AB|APS|GESELLSCHAFT|STIFTUNG|VERWALTUNGS?|HOLDING|OHG|EG|E V)\b")
W = Writer("de-v1", ["entities", "ids", "links"]); votes = collections.defaultdict(collections.Counter); pairs = []; seen = set()
date = lambda x: x[:10] if re.match(r"\d{4}-\d\d-\d\d", x or "") else None
for line in bz2.open(F, "rt", encoding="utf-8"):
    r = json.loads(line); a = r.get("all_attributes") or {}; n0 = " ".join((a.get("native_company_number") or "").split()); nm = " ".join((r.get("name") or "").split()); art = a.get("_registerArt") or ""; off = r.get("officers") or []
    if not n0 or len(nm) < 2: st["no_number"] += 1; continue
    if SOLE.search(nm) or any(o.get("position") == "Inhaber" for o in off): st["sole_traders_left_out"] += 1; continue
    if n0.upper() in seen: st["repeated"] += 1; continue
    seen.add(n0.upper()); b = company_bid("DE-HR", n0); up = nm.upper(); live = r.get("current_status") == "currently registered"; ret = (r.get("retrieved_at") or "")[:7]
    asof = f"{MONTHS[int(ret[5:7])]} {ret[:4]}" if re.match(r"\d{4}-\d\d$", ret) else "2019"; ad = " ".join((r.get("registered_address") or "").split()).strip(" .,"); pc = re.search(r"\b(\d{5})\b", ad)
    prev = [x.get("company_name") or x.get("name") if isinstance(x, dict) else x for x in r.get("previous_names") or []]; prev = [p for p in dict.fromkeys(" ".join(str(p or "").split()) for p in prev) if p and p != nm][-5:]
    e = {"bid": b, "kind": "company", "name": nm, "ids": [f"DE-HR:{n0}"], "country": "DE", "legal_form": next((v for x, v in FORM if x.search(up)), None) or ART.get(art), "status": f"{'Registered' if live else 'Removed from the register'} (as read in {asof})", "address": ad or None, "city": a.get("registered_office") or None, "postcode": pc.group(1) if pc else None,
         "former_names": prev or None, "ev": {"src": SRC, "seen": ret or "2019-02", "file": "OffeneRegister, CC BY 4.0"}}
    W.put("entities", b, {k: v for k, v in e.items() if v}); W.put("ids", b, {"id": f"DE-HR:{n0}", "bid": b, "method": "official_id"}); st["companies"] += 1; st["live" if live else "removed"] += 1
    m = re.search(r"\b(HRB|HRA|GnR|VR|PR)\s*0*(\d+)", n0)
    if m and (m.group(1).upper(), m.group(2)) in lei:
        court = n0[:m.start()].strip(); k = key("DE", nm)
        for ra, lb, lk in lei[(m.group(1).upper(), m.group(2))]:
            if k and lk and k == lk: votes[court][ra] += 1
            pairs.append((court, ra, lb, b, bool(k and k == lk), n0))
    for o in off:
        on = " ".join((o.get("name") or "").split()); oa = o.get("other_attributes") or {}
        if len(on) < 4: continue
        end = date(o.get("end_date")); role = ROLE.get(o.get("position"), o.get("position") or "Officer")
        if o.get("type") == "company" or ORG.search(" ".join(norm(on))) and not oa.get("firstname"):
            x = foreign.bid("DE", None, on)[0]; mth, cf = "name", 0.6; W.put("entities", x, {"bid": x, "kind": "company", "name": on, "country": "DE", "identity": "unresolved", "city": oa.get("city"), "ev": {"src": SRC, "seen": ret}})
        else:
            x = person_bid(f"DE-PERSON-LOCAL:{n0.upper()}|{' '.join(norm(on)) or on}"); mth, cf = "unresolved_local", 0.5
            W.put("entities", x, {k: v for k, v in {"bid": x, "kind": "person", "name": on, "city": oa.get("city"), "method": mth}.items() if v})
        l = {"from": x, "to": b, "type": "officer_of", "role": role, "from_date": date(o.get("start_date")), "to_date": end, "status": "ended" if end or not live else "active", "basis": "source_states", "conf": cf, "method": mth, "ev": {"src": SRC, "seen": ret}}
        l = {k: v for k, v in l.items() if v is not None}; W.put("links", b, l); st["officers"] += 1; st["officer_companies"] += x[:2] == "co"
        if shard(x) != shard(b): W.put("links", x, l)
    if st["companies"] % 1_000_000 == 0 and st["companies"]: print(dict(st), flush=True)
best = {c: v.most_common(1)[0][0] for c, v in votes.items() if v.most_common(1)[0][1] >= 3 and v.most_common(1)[0][1] >= 0.6 * sum(v.values())}
print("courts matched", len(best), "of", len(votes), "example votes", {c: v.most_common(2) for c, v in list(votes.items())[:6]}, flush=True)
per = collections.defaultdict(set)
for c, ra, lb, b, same, n0 in pairs:
    if best.get(c) == ra: per[lb].add((b, same, n0))
for lb, v in per.items():
    if len({b for b, _, _ in v}) > 1: st["lei_two_numbers"] += 1; continue
    b, same, n0 = next(iter(v)); st["lei_joined"] += 1; st["lei_joined_after_name_change"] += not same
    l = {"from": lb, "to": b, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.97 if same else 0.93, "method": "lei_registry_number", "ev": {"src": "buckingham-resolver", "seen": DAY, "id": f"DE-HR:{n0}"}}
    W.put("links", lb, l)
    if shard(lb) != shard(b): W.put("links", b, l)
print("germany", dict(st), flush=True); W.close(dict(st))
