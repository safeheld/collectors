"""cachar-v1: directors, trustees and officers of every registered charity in Canada, from the yearly returns published by the Canada Revenue Agency ("List of charities",
https://open.canada.ca/data/en/dataset/4b60228a-2b78-45d3-8e05-f7150b8fe8d8), Open Government Licence - Canada, which allows commercial use with the source named.
Organisation number: the first nine digits of the charity's registration number, which are its Business Number. The newest return of each charity stands.
Not kept: addresses. Counts only are printed. Run: python3 build_cachar.py [test] [directors.csv identification.csv]; without files they are read from the site as they arrive."""
import os, sys, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
D = "4b60228a-2b78-45d3-8e05-f7150b8fe8d8"; B = f"https://open.canada.ca/data/dataset/{D}/resource/"; st = collections.Counter(); ev = {"src": "ca-cra-charities", "seen": DAY, "url": f"https://open.canada.ca/data/en/dataset/{D}"}
F = ARGS[:2] if len(ARGS) > 1 else [B + "1fa71f67-c32f-48df-86a7-fdc925af17e7/download/directors_2025_updated.csv", B + "1c9fc27b-1d1c-4c48-81ef-f2a5b341694b/download/ident_2025_updated.csv"]
def rows(f):
    t = curl_lines(f) if f.startswith("http") else open(f, encoding="utf-8", errors="replace", newline="")
    for r in csv.DictReader(t): yield {(k or "").lstrip("\ufeff").strip(): v for k, v in r.items()}
W = writer("cachar-v1"); CO = set(); TYPE = {"A": "Public foundation", "B": "Private foundation", "C": "Charitable organisation"}; REL, DATE = {}, {}
for r in rows(F[1]):
    n = (r["BN"] or "")[:9]; nm = clean(r["Legal Name"])
    if not re.fullmatch(r"\d{9}", n) or not nm: st["no number"] += 1; continue
    if n in CO: st["second account of one body"] += 1; continue
    CO.add(n); b = company_bid("CA-BN", n); st["organisations"] += 1
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"CA-BN:{n}"], "country": "CA", "region": clean(r["Province"]), "city": clean(r["City"]).title(), "legal_form": "Registered charity: " + TYPE.get(clean(r["Designation"]), "charity").lower(), "ev": ev})); W.put("ids", b, {"id": f"CA-BN:{n}", "bid": b, "method": "official_id"})
for r in rows(F[0]):
    n = (r["BN"] or "")[:9]; st["rows"] += 1; who = clean(f"{r['First Name']} {r['Last Name']}"); d = iso(r["FPE"]) or ""
    if n not in CO: st["row without its organisation"] += 1; continue
    if len(who) < 3: st["no name"] += 1; continue
    if d > DATE.get(n, ""): DATE[n] = d
    k = (n, " ".join(norm(who)))
    if k not in REL or d >= REL[k][4]: REL[k] = (who, clean(r["Position"]), iso(r["Start Date"]), iso(r["End Date"]), d)
seen = set(); have = set()
for (n, k), (who, role, a, z, d) in REL.items():
    b = company_bid("CA-BN", n); x = person_bid(f"CA-CHARITY-LOCAL:{n}|{' '.join(norm(who))}"); have.add(n)
    if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"})   # a person is known inside one organisation only: one name in two is never joined
    st["directors and officers"] += 1; ended = bool(z) or d < DATE[n]; st["ended"] += ended
    link(W, {"from": x, "to": b, "type": "officer_of", "role": role.capitalize() or "Director or trustee", "from_date": a, "to_date": z, "as_of": d, "status": "ended" if ended else "active", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev})
st["organisations with a named director"] = len(have)
if not TEST and len(have) < 60000: raise SystemExit("too few organisations read: nothing written")
W.close(dict(st))
