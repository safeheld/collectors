"""Charities in England and Wales with their trustees, income and company number: the Charity Commission's register (Open Government Licence v3.0).
A charity that is also a registered company is joined to it by the company number the register itself gives. Prints counts only."""
import collections, csv, io, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(__file__)); from core import *
csv.field_size_limit(10**8); DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); clean = lambda x: " ".join(str(x or "").split()); B = "https://ccewuksprdoneregsadata1.blob.core.windows.net/data/txt/publicextract."
def rows(n):
    subprocess.run(["curl", "-sSL", "--fail", "--retry", "6", "--retry-delay", "10", "--max-time", "1500", "-o", "/tmp/c.zip", f"{B}{n}.zip"], check=True); z = zipfile.ZipFile("/tmp/c.zip")
    return csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8-sig", errors="replace"), delimiter="\t", quoting=csv.QUOTE_NONE)
W = Writer("charity-v1", ["entities", "ids", "links"]); C = {}; no = lambda d: {k: v for k, v in d.items() if v not in (None, "", [])}; url = lambda n: f"https://register-of-charities.charitycommission.gov.uk/charity-search/-/charity-details/{n}"
f = lambda x: int(float(x)) if re.fullmatch(r"-?\d+(\.\d+)?", str(x or "")) else None; shown = 0
for r in rows("charity"):
    if not shown: shown = 1; print(list(r), flush=True)
    nm, n = clean(r.get("charity_name")), clean(r.get("registered_charity_number"))
    if (r.get("linked_charity_number") or "0") != "0" or not nm or not n or n in C: continue
    b = company_bid("GB-CHARITY", n); live = r.get("charity_registration_status") != "Removed"; C[n] = b; st["registered" if live else "removed"] += 1; ev = {"src": "gb-charity-commission", "seen": DAY, "url": url(n)}; inc = f(r.get("latest_income"))
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm.title() if nm.isupper() else nm, "ids": [f"GB-CHARITY:{n}"], "country": "GB", "legal_form": "Charitable incorporated organisation" if r.get("charity_is_cio") == "True" else f"Registered charity ({clean(r.get('charity_type')).lower()})" if clean(r.get("charity_type")) else "Registered charity",
        "status": "Registered charity" if live else f"Removed from the register of charities{', ' + r['date_of_removal'][:10] if r.get('date_of_removal') else ''}", "founded": (r.get("date_of_registration") or "")[:10] or None, "address": ", ".join(clean(r.get(f"charity_contact_address{i}")) for i in range(1, 6) if clean(r.get(f"charity_contact_address{i}"))) or None, "postcode": clean(r.get("charity_contact_postcode")) or None, "website": clean(r.get("charity_contact_web")) or None, "ev": ev}))
    W.put("ids", b, {"id": f"GB-CHARITY:{n}", "bid": b}); co = re.sub(r"[^A-Z0-9]", "", clean(r.get("charity_company_registration_number")).upper())
    if re.fullmatch(r"\d{4,8}|(OC|NI|SC|CE)\d{6}", co) and not re.fullmatch(r"0+", co):
        t = company_bid("GB-CH", co.zfill(8)); l = {"from": b, "to": t, "type": "same_as", "basis": "source_states", "state": "confirmed", "conf": 1.0, "method": "official_id", "ev": ev}; W.put("links", b, l); W.put("links", t, l); st["joined to a company"] += 1
    elif live and inc is not None:   # a charity that is a company has its filed accounts already
        d = (r.get("latest_acc_fin_period_end_date") or "")[:10] or None; W.put("links", b, no({"from": b, "to": b, "type": "accounts", "status": "filed", "to_date": d, "currency": "GBP", "standing": "not_graded", "figures": no({"revenue": inc, "expenses": f(r.get("latest_expenditure"))}), "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev})); st["with income"] += 1
if st["registered"] < 150_000: raise SystemExit(f"register broke off: {dict(st)}")
shown = 0
for r in rows("charity_trustee"):
    if not shown: shown = 1; print(list(r), flush=True)
    n = clean(r.get("registered_charity_number")); nm = clean(r.get("trustee_name")); i = clean(r.get("trustee_id"))
    if (r.get("linked_charity_number") or "0") != "0" or n not in C or len(nm) < 3: continue
    b = C[n]; ev = {"src": "gb-charity-commission", "seen": DAY, "url": url(n) + "/governance"}; role = "Chair of trustees" if r.get("trustee_is_chair") == "True" else "Trustee"; since = (r.get("trustee_date_of_appointment") or "")[:10] or None
    if r.get("individual_or_organisation") == "O": x = company_bid("GB-CHARITY-TRUSTEE", i or f"{n}|{nm.upper()}"); W.put("entities", x, {"bid": x, "kind": "company", "name": nm, "country": "GB", "identity": "unresolved", "ev": ev}); st["corporate trustees"] += 1
    else:
        nm = re.sub(r"^(Mr|Mrs|Ms|Miss|Dr|Sir|Lord|Lady|Dame|Prof|Professor|Rev|Reverend|The)\.?\s+", "", nm.title(), flags=re.I)
        if len(nm.split()) < 2: st["names of one word left out"] += 1; continue
        x = person_bid(f"GB-CHARITY-TRUSTEE:{i}" if i else f"GB-CHARITY-LOCAL:{n}|{' '.join(norm(nm))}"); W.put("entities", x, {"bid": x, "kind": "person", "name": nm, "method": "official_person_id" if i else "unresolved_local", "ev": ev}); st["trustees"] += 1
    l = no({"from": x, "to": b, "type": "officer_of", "role": role, "status": "active", "from_date": since, "basis": "source_states", "conf": 1.0, "method": "official_id" if i else "unresolved_local", "ev": ev}); W.put("links", b, l)
    if shard(x) != shard(b): W.put("links", x, l)
print(dict(st), flush=True); W.close(dict(st))
