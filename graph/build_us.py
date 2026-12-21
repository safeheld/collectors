"""US state business registers into the graph (Colorado, Connecticut, Pennsylvania, New York).
Each entity keyed by its state record number (US-CO, US-CT, US-PA, US-NY), with name, type, status, formation date,
state of formation and principal address area. Pennsylvania rows also name officers and other parties (officer links).
Natural-person sole proprietorships are left out where the register marks them."""
import csv, gzip, io, os, sys, collections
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
    put("CT", r.get("accountnumber") or r.get("id"), r.get("name"), legal_form=r.get("business_type"), status=r.get("status"), founded=(r.get("date_registration") or "")[:10],
        formed_in=r.get("state_or_territory_formation") or r.get("country_formation"), city=r.get("billingcity"), postcode=r.get("billingpostalcode"))
seen_pa = set()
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
        l = {"from": pb, "to": cb, "type": "officer_of", "role": r.get("party_type"), "status": "active", "basis": "source_states", "ev": {"src": "us-pa-sos", "seen": latest_seen}}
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
