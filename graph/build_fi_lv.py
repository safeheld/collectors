"""Finland and Latvia into the graph.
FI: every company in the PRH open data (business ID, names, form, status, address, main line of business).
LV: every company in the Register of Enterprises, and beneficial owners (people keyed by name + birth month, nationality
and residence as published)."""
import csv, io, json, os, sys, zipfile, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import ijson, pycountry
keys = [k for k, _ in store.ls("src/reg/")]; day = sorted({k.split("/")[2] for k in keys if k.count("/") > 3 and k.split("/")[3] == sys.argv[1]})[-1]
def blob(name): return b"".join(store.get(p) for p in sorted(k for k in keys if k.startswith(f"src/reg/{day}/{name}.part")))
def iso(c):
    c = (c or "").strip().upper()
    if len(c) == 2: return c
    try: return pycountry.countries.lookup(c).alpha_2
    except LookupError: return None
which = sys.argv[1]; st = collections.Counter()
if which == "fi":
    W = Writer("fi-v1", ["entities", "ids", "links"])
    z = zipfile.ZipFile(io.BytesIO(blob("fi/all_companies.zip")))
    for e in ijson.items(z.open(z.namelist()[0]), "item"):
        bid_ = ((e.get("businessId") or {}).get("value") or "").strip()
        if not bid_: continue
        names = [n for n in (e.get("names") or []) if not n.get("endDate")] or (e.get("names") or [])
        if not names or not names[0].get("name"): st["without_a_name"] += 1; continue
        b = company_bid("FI-YTUNNUS", bid_); adr = (e.get("addresses") or [{}])[0]
        form = ((e.get("companyForms") or [{}])[0].get("descriptions") or [{}])
        W.put("entities", b, {"bid": b, "kind": "company", "name": names[0].get("name") if names else None, "ids": [f"FI-YTUNNUS:{bid_}"], "country": "FI",
                              "status": {"1": "Being registered", "2": "Active", "5": "Removed"}.get(str(e.get("status")), "Registered"), "founded": (e.get("businessId") or {}).get("registrationDate"),
                              "legal_form": next((d.get("description") for d in form if d.get("languageCode") in ("3", 3, "en")), None),
                              "postcode": adr.get("postCode"), "ev": {"src": "fi-prh", "seen": day}})
        W.put("ids", b, {"id": f"FI-YTUNNUS:{bid_}", "bid": b, "method": "official_id"}); st["companies"] += 1
    W.close(dict(st))
else:
    W = Writer("lv-v1", ["entities", "ids", "links"])
    for r in csv.DictReader(io.StringIO(blob("lv/companies.csv").decode("utf-8-sig", "ignore")), delimiter=";"):
        code = (r.get("regcode") or "").strip()
        if not code: continue
        b = company_bid("LV-REG", code)
        W.put("entities", b, {"bid": b, "kind": "company", "name": r.get("name"), "ids": [f"LV-REG:{code}"], "country": "LV", "legal_form": r.get("type_text"),
                              "founded": r.get("registered"), "status": "closed" if (r.get("closed") or "").strip() or (r.get("terminated") or "").strip() else "active",
                              "address": r.get("address"), "ev": {"src": "lv-ur", "seen": day}})
        W.put("ids", b, {"id": f"LV-REG:{code}", "bid": b, "method": "official_id"}); st["companies"] += 1
    for r in csv.DictReader(io.StringIO(blob("lv/beneficial_owners.csv").decode("utf-8-sig", "ignore")), delimiter=";"):
        code = (r.get("legal_entity_registration_number") or "").strip(); dob = (r.get("birth_date") or "")[:7]
        nm = " ".join(x for x in (r.get("forename"), r.get("surname")) if x)
        if not (code and nm): continue
        cb = company_bid("LV-REG", code)
        if len(dob) == 7: pb, meth, conf = person_bid(f"LV-PERSON:{' '.join(norm(nm))}|{dob}"), "name+dob", 0.8
        else: pb, meth, conf = person_bid(f"LV-PERSON-LOCAL:{code}|{' '.join(norm(nm))}"), "unresolved_local", 0.5
        W.put("entities", pb, {"bid": pb, "kind": "person", "name": nm, "birth": dob or None, "nationality": r.get("nationality"),
                               "country": iso(r.get("residence")), "method": meth})
        l = {"from": pb, "to": cb, "type": "beneficial_owner_of", "from_date": r.get("registered_on"), "status": "active", "basis": "source_states",
             "conf": conf, "method": meth, "ev": {"src": "lv-ur-beneficial-owners", "seen": day, "record": r.get("id")}}
        W.put("links", pb, l); W.put("links", cb, l); st["beneficial_owner_of"] += 1
    def party(r, code):
        """Party in an officers or members row: a person (name + birth month) or a company (Latvian registration number)."""
        nm = (r.get("name") or "").strip(); reg = (r.get("legal_entity_registration_number") or "").strip(); dob = (r.get("birth_date") or "")[:7]
        if reg:
            if reg.isdigit() and len(reg) == 11: return company_bid("LV-REG", reg), "official_id", 1.0
            ob = company_bid("FOREIGN-NAME", f"ZZ|{' '.join(norm(nm))}")
            W.put("entities", ob, {"bid": ob, "kind": "company", "name": nm, "reg_no": reg, "method": "name_only", "identity": "unresolved"}); return ob, "name_only", 0.5
        if not nm: return None, None, 0
        if len(dob) == 7: pb, meth, conf = person_bid(f"LV-PERSON:{' '.join(norm(nm))}|{dob}"), "name+dob", 0.8
        else: pb, meth, conf = person_bid(f"LV-PERSON-LOCAL:{code}|{' '.join(norm(nm))}"), "unresolved_local", 0.5
        W.put("entities", pb, {"bid": pb, "kind": "person", "name": nm, "birth": dob or None, "method": meth}); return pb, meth, conf
    keys_lv = {k for k in keys if f"src/reg/{day}/lv/" in k}
    if any("lv/officers.csv" in k for k in keys_lv):
        for r in csv.DictReader(io.StringIO(blob("lv/officers.csv").decode("utf-8-sig", "ignore")), delimiter=";"):
            code = (r.get("at_legal_entity_registration_number") or "").strip()
            if not code: continue
            cb = company_bid("LV-REG", code); pb, meth, conf = party(r, code)
            if not pb: continue
            l = {"from": pb, "to": cb, "type": "officer_of", "role": r.get("position") or r.get("governing_body"), "from_date": r.get("registered_on"), "status": "active",
                 "basis": "source_states", "conf": conf, "method": meth, "ev": {"src": "lv-ur-officers", "seen": day, "record": r.get("id")}}
            W.put("links", pb, l); W.put("links", cb, l); st["officer_of"] += 1
    if any("lv/members.csv" in k for k in keys_lv):
        rows = list(csv.DictReader(io.StringIO(blob("lv/members.csv").decode("utf-8-sig", "ignore")), delimiter=";"))
        def val(r):
            try: return float(r.get("number_of_shares") or 0) * float((r.get("share_nominal_value") or "0").replace(",", "."))
            except ValueError: return 0.0
        tot = collections.Counter()
        for r in rows: tot[(r.get("at_legal_entity_registration_number") or "").strip()] += val(r)
        for r in rows:
            code = (r.get("at_legal_entity_registration_number") or "").strip()
            if not code: continue
            cb = company_bid("LV-REG", code); pb, meth, conf = party(r, code)
            if not pb: continue
            pct = round(100 * val(r) / tot[code], 2) if tot[code] else None
            l = {"from": pb, "to": cb, "type": "controls", "share_pct": pct, "from_date": r.get("date_from") or r.get("registered_on"), "status": "active",
                 "basis": "source_states", "conf": conf, "method": meth, "ev": {"src": "lv-ur-members", "seen": day, "record": r.get("id")}}
            W.put("links", pb, l); W.put("links", cb, l); st["controls"] += 1
    # insolvency and liquidation proceedings: dated events on the company (feeds change signals and risk)
    for fname, ev_type in (("lv/insolvency.csv", "insolvency_proceeding"), ("lv/liquidations.csv", "liquidation")):
        if not any(fname in k for k in keys_lv): continue
        for r in csv.DictReader(io.StringIO(blob(fname).decode("utf-8-sig", "ignore")), delimiter=";"):
            code = next((r.get(c) for c in ("legal_entity_registration_number", "regcode", "registration_number", "debtor_registration_number") if r.get(c)), "")
            code = (code or "").strip()
            if not code: continue
            cb = company_bid("LV-REG", code)
            d = next((r.get(c) for c in ("proceeding_started_on", "date_from", "registered_on") if r.get(c)), None)
            l = {"from": cb, "to": cb, "type": "event", "event": ev_type, "from_date": d, "status": "ended" if r.get("proceeding_ended_on") else "active", "to_date": r.get("proceeding_ended_on") or None, "detail": r.get("proceeding_form") or r.get("liquidation_type_text"),
                 "basis": "source_states", "ev": {"src": f"lv-{ev_type}", "seen": day, "record": r.get("id") or r.get("proceeding_id")}}
            W.put("links", cb, l); st[ev_type] += 1
    W.close(dict(st))
