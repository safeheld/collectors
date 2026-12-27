"""Slovakia into the graph from the RPO bulk export (Statistical Office): organisations (ICO, name, legal form, seat,
founded, terminated), statutory bodies and current partners/founders. Natural-person entrepreneurs are left out.
The register publishes no birth dates, so people stay local to each company (not matched across countries)."""
import gzip, json, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import ijson
keys = [k for k, _ in store.ls("src/reg/")]
day = sorted({k.split("/")[2] for k in keys if k.count("/") > 3 and k.split("/")[3] == "sk"})[-1]
files = sorted({k.rsplit(".part", 1)[0] for k in keys if k.startswith(f"src/reg/{day}/sk/")})
def blob(name): return b"".join(store.get(p) for p in sorted(k for k in keys if k.startswith(name + ".part")))
W = Writer("sk-v1", ["entities", "ids", "links"]); st = collections.Counter()
PERSON_FORMS = {"001", "101", "102", "103", "104", "105", "106", "107", "108"}
OWNER_TYPES = ("Spoločník", "Zakladateľ", "Akcionár", "Zriaďovateľ")
def both(l):   # filed under the person or owner AND under the company, so the company page shows who runs and owns it
    for x in dict.fromkeys(shard(b) for b in (l["from"], l["to"])): W.put("links", l["from"] if shard(l["from"]) == x else l["to"], l)
def cur(lst): return [x for x in (lst or []) if not x.get("validTo")]
def last(lst): c = cur(lst) or (lst or []); return c[-1] if c else {}
def pname(p):
    p = p or {}
    return " ".join(x for x in (p.get("givenNames") or []) + (p.get("familyNames") or []) if x).strip()
for f in files:
    for r in ijson.items(gzip.GzipFile(fileobj=__import__("io").BytesIO(blob(f))), "results.item"):
        form = (last(r.get("legalForms")).get("value") or {})
        if form.get("code") in PERSON_FORMS: st["sole_traders_skipped"] += 1; continue
        ico = (last(r.get("identifiers")).get("value") or "").strip()
        if not ico: continue
        cb = company_bid("SK-ICO", ico.zfill(8)); adr = last(r.get("addresses"))
        W.put("entities", cb, {"bid": cb, "kind": "company", "name": last(r.get("fullNames")).get("value"), "ids": [f"SK-ICO:{ico.zfill(8)}"], "country": "SK",
                               "legal_form": form.get("value"), "founded": r.get("establishment"), "dissolved": r.get("termination"),
                               "status": "terminated" if r.get("termination") else "active", "city": (adr.get("municipality") or {}).get("value"),
                               "postcode": (adr.get("postalCodes") or [None])[0], "ev": {"src": "sk-rpo", "seen": day}})
        W.put("ids", cb, {"id": f"SK-ICO:{ico.zfill(8)}", "bid": cb, "method": "official_id"}); st["companies"] += 1
        deposits = collections.defaultdict(float)
        for d in cur(r.get("deposits")):
            nm = d.get("fullName") or pname(d.get("personName"))
            try: deposits[" ".join(norm(nm))] += float(d.get("amount") or 0)
            except ValueError: pass
        total = sum(deposits.values())
        def party(s):
            ident = ((s.get("identifier") or "") if isinstance(s.get("identifier"), str) else (s.get("identifier") or {}).get("value", "")).strip()
            nm = s.get("fullName") or pname(s.get("personName"))
            if not nm: return None, None
            ctry = ((s.get("address") or {}).get("country") or {}).get("code")
            if s.get("fullName"):
                if ident and (ctry in (None, "703", "SK", "SVK")): return company_bid("SK-ICO", ident.zfill(8)), nm
                ob = company_bid("FOREIGN-NAME", f"ZZ|{' '.join(norm(nm))}")
                W.put("entities", ob, {"bid": ob, "kind": "company", "name": nm, "reg_no": ident or None, "method": "name_only", "identity": "unresolved"}); return ob, nm
            pb = person_bid(f"SK-PERSON-LOCAL:{ico}|{' '.join(norm(nm))}")
            W.put("entities", pb, {"bid": pb, "kind": "person", "name": nm, "method": "unresolved_local"}); return pb, nm
        for s in cur(r.get("statutoryBodies")):
            t = (s.get("stakeholderType") or {}).get("value") or ""
            if t == "Podnikateľ": continue
            pb, nm = party(s)
            if pb: both({"from": pb, "to": cb, "type": "officer_of", "role": t, "from_date": s.get("validFrom"), "status": "active", "basis": "source_states", "ev": {"src": "sk-rpo", "seen": day}}); st["officer_of"] += 1
        for s in cur(r.get("stakeholders")):
            t = (s.get("stakeholderType") or {}).get("value") or ""
            if not t.startswith(OWNER_TYPES): continue
            pb, nm = party(s)
            if not pb: continue
            amt = deposits.get(" ".join(norm(nm)))
            both({"from": pb, "to": cb, "type": "controls", "role": t.strip(), "share_pct": round(100 * amt / total, 2) if amt and total else None,
                                "from_date": s.get("validFrom"), "status": "active", "basis": "source_states", "ev": {"src": "sk-rpo", "seen": day}}); st["controls"] += 1
    print(f.rsplit("/", 1)[-1], dict(st), flush=True)
W.close(dict(st))
