"""US state business registers into the graph (Colorado, Connecticut, Pennsylvania, New York).
Each entity keyed by its state record number (US-CO, US-CT, US-PA, US-NY), with name, type, status, formation date,
state of formation and principal address area. Pennsylvania rows also name officers and other parties (officer links).
Natural-person sole proprietorships are left out where the register marks them."""
import csv, gzip, io, os, re, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
csv.field_size_limit(10**8)
keys = [k for k, _ in store.ls("src/reg/")]
def latest(fam):
    days = sorted({k.split("/")[2] for k in keys if f"/us/{fam}" in k}); return days[-1] if days else None
def rows(fam):
    d = latest(fam)
    if not d: return
    data = b"".join(store.get(p) for p in sorted(k for k in keys if k.startswith(f"src/reg/{d}/us/{fam}.csv.gz.part")))
    yield from csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(data)), encoding="utf-8", errors="ignore"))
W = Writer("us-v1", ["entities", "ids", "links"]); st = collections.Counter()
def put(state, rid, name, **kw):
    rid = (rid or "").strip()
    if not rid or not (name or "").strip(): return None
    b = company_bid(f"US-{state}", rid)
    W.put("entities", b, {"bid": b, "kind": "company", "name": name.strip(), "ids": [f"US-{state}:{rid}"], "country": "US", "region": state,
                          **{k: (v.strip() if isinstance(v, str) else v) or None for k, v in kw.items()}, "ev": {"src": f"us-{state.lower()}-sos", "seen": latest_seen}})
    W.put("ids", b, {"id": f"US-{state}:{rid}", "bid": b, "method": "official_id"}); st[f"companies_{state}"] += 1
    return b
latest_seen = None
for r in rows("co-4ykn-tg5h"):
    latest_seen = latest("co-4ykn-tg5h")
    put("CO", r.get("entityid"), r.get("entityname"), legal_form=r.get("entitytype"), status=r.get("entitystatus"), founded=(r.get("entityformdate") or "")[:10],
        formed_in=r.get("jurisdictonofformation"), city=r.get("principalcity"), postcode=r.get("principalzipcode"))
for r in rows("ct-n7gp-d28j"):
    latest_seen = latest("ct-n7gp-d28j")
    put("CT", r.get("id") or r.get("accountnumber"), r.get("name"), legal_form=r.get("business_type"), status=r.get("status"), founded=(r.get("date_registration") or "")[:10],
        formed_in=r.get("state_or_territory_formation") or r.get("country_formation"), city=r.get("billingcity"), postcode=r.get("billingpostalcode"))
def person_officer(state, cid, nm, role, src):
    cb = company_bid(f"US-{state}", cid)
    pb = person_bid(f"US-{state}-PERSON-LOCAL:{cid}|{' '.join(norm(nm))}")
    W.put("entities", pb, {"bid": pb, "kind": "person", "name": nm, "country": "US", "method": "unresolved_local"})
    l = {"from": pb, "to": cb, "type": "officer_of", "role": role, "status": "active", "basis": "source_states", "ev": {"src": src, "seen": latest_seen}}
    W.put("links", pb, l); W.put("links", cb, l); st[f"{state.lower()}_officer_links"] += 1
latest_seen = latest("ct-ka36-64k6")
for r in rows("ct-ka36-64k6"):   # Connecticut principals (officers, members, managers)
    cid = (r.get("business_id") or "").strip()
    nm = " ".join(x for x in (r.get("firstname"), r.get("middlename"), r.get("lastname")) if x and x.strip()) or (r.get("name__c") or "").strip()
    if cid and nm: person_officer("CT", cid, nm, r.get("designation"), "us-ct-sos")
# Oregon: one row per associated name; the business is registry_number
latest_seen = latest("or-tckn-sxa6"); seen_or = set()
for r in rows("or-tckn-sxa6"):
    rid = (r.get("registry_number") or "").strip()
    if not rid: continue
    if rid not in seen_or:
        seen_or.add(rid); put("OR", rid, r.get("business_name"), legal_form=r.get("entity_type"), status="active", founded=(r.get("registry_date") or "")[:10],
                              formed_in=r.get("jurisdiction"), city=r.get("city"), postcode=r.get("zip"))
    role = r.get("associated_name_type") or ""
    if "AGENT" in role.upper(): continue
    nm = " ".join(x for x in (r.get("first_name"), r.get("middle_name"), r.get("last_name")) if x and x.strip())
    if nm: person_officer("OR", rid, nm, role, "us-or-sos")
    elif (r.get("entity_of_record_reg_number") or "").strip():
        ob = company_bid("US-OR", r["entity_of_record_reg_number"].strip()); cb = company_bid("US-OR", rid)
        l = {"from": ob, "to": cb, "type": "officer_of", "role": role, "status": "active", "basis": "source_states", "ev": {"src": "us-or-sos", "seen": latest_seen}}
        W.put("links", ob, l); W.put("links", cb, l); st["or_entity_officer_links"] += 1
# Texas: Comptroller franchise tax permit holders (every entity doing business in Texas that owes franchise tax), keyed by
# taxpayer number, with the Secretary of State file number where registered
latest_seen = latest("tx-9cir-efmm")
for r in rows("tx-9cir-efmm"):
    tn = (r.get("taxpayer_number") or "").strip()
    if not tn: continue
    b = put("TX", tn, r.get("taxpayer_name"), legal_form=r.get("taxpayer_organizational_type"), status=r.get("right_to_transact_business_code"),
            founded=(r.get("sos_charter_date") or "")[:10], city=r.get("taxpayer_city"), postcode=r.get("taxpayer_zip"))
    sos = (r.get("secretary_of_state_sos_or_coa_file_number") or "").strip()
    if b and sos: W.put("ids", b, {"id": f"US-TX-SOS:{sos}", "bid": b, "method": "official_id"})
seen_pa = set(); OWNS = re.compile(r"(?:(?:sole|managing|general|limited|llc|single|founding|co-?|equity|majority)[\s-]*)*(?:member|owner|partner)s?(?:\s*/?\s*manager)?$", re.I)
for r in rows("pa-xvd7-5r2c"):
    latest_seen = latest("pa-xvd7-5r2c"); fid = (r.get("filing_number") or "").strip()
    if not fid: continue
    typ = r.get("typeofbusinessregistration") or ""
    if "Sole Proprietor" in typ or "Fictitious Name" in typ: st["pa_fictitious_or_sole_skipped"] += 1; continue
    if fid not in seen_pa:
        seen_pa.add(fid); cb = put("PA", fid, r.get("business_name"), legal_form=typ, founded=(r.get("creationdate") or "")[:10], city=r.get("city"), postcode=r.get("zip"))
    else: cb = company_bid("US-PA", fid)
    nm = " ".join(x for x in (r.get("first_name"), r.get("middle_name"), r.get("last_name")) if x and x.strip())
    if nm and cb:
        pb = person_bid(f"US-PA-PERSON-LOCAL:{fid}|{' '.join(norm(nm))}")
        W.put("entities", pb, {"bid": pb, "kind": "person", "name": nm, "country": "US", "method": "unresolved_local"})
        t = " ".join((r.get("party_type") or "").split()); own = bool(OWNS.match(t)) and bool(re.search(r"limited liability compan|partnership|professional compan", typ, re.I))   # a member of a limited liability company, or a partner, owns part of it
        l = {"from": pb, "to": cb, "type": "controls" if own else "officer_of", "role": f"{t.capitalize()} (owner, share not stated)" if own else r.get("party_type"), "status": "active", "basis": "source_states", "ev": {"src": "us-pa-sos", "seen": latest_seen}}; st["pa_owners_named"] += own
        W.put("links", pb, l); W.put("links", cb, l); st["pa_officer_links"] += 1
# New York: one row per filing; the entity is corpid_num, its latest name and its first filing date, with the latest status
ny_status = {}
for r in rows("ny-3gg2-jgnp"):
    cid = (r.get("corpid_num") or "").strip(); d = r.get("date_filed") or ""
    if cid and (cid not in ny_status or d >= ny_status[cid][0]): ny_status[cid] = (d, r.get("status"))
ny = {}
for r in rows("ny-63wc-4exh"):
    cid = (r.get("corpid_num") or "").strip(); d = r.get("date_filed") or ""
    if not cid or not (r.get("corp_name") or "").strip(): continue
    cur = ny.get(cid)
    if cur is None: ny[cid] = [d, d, r.get("corp_name"), r.get("entitytype"), r.get("juris"), r.get("cnty_prin_ofc")]
    else:
        if d < cur[0]: cur[0] = d
        if d >= cur[1]: cur[1], cur[2] = d, r.get("corp_name")
latest_seen = latest("ny-63wc-4exh")
for cid, (first, last, name, typ, juris, county) in ny.items():
    put("NY", cid, name, legal_form=typ, status=(ny_status.get(cid) or (None, None))[1], founded=(first or "")[:10], formed_in=juris, city=county)
print("us", dict(st), flush=True)
W.close(dict(st))
