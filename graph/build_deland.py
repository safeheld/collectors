"""deland-v1: who runs and who watches over the companies the State of Berlin owns (energy grid, water works, trade fair, airport, hospitals, housing, transport): managing directors, every member of the supervisory board with the chairman marked,
Berlin's exact share, and the year's figures. One file, renewed each quarter, Creative Commons Attribution, by the Senate Department for Finance: https://daten.berlin.de , set "Beteiligungsdaten des Landes Berlin 2026".
The newest file is taken from the city's own data catalogue (datenregister.berlin.de), so the address need not be changed. Amounts are in millions of euro in the file. Not kept: street, logo. Prints counts only.
Usage: build_deland.py [file.csv] [test]"""
import collections, csv, io, json, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import foreign, leibid, leinames
st = collections.Counter(); CAT = "https://datenregister.berlin.de/api/3/action/package_search?q=Beteiligungsdaten&rows=20"; URL = None
if not ARGS:
    F = [(str(x.get("last_modified") or x.get("created") or ""), re.sub(r"\D", "", p["title"]), x["url"]) for p in json.loads(curl(CAT, 120))["result"]["results"] if p["title"].startswith("Beteiligungsdaten des Landes Berlin") for x in p["resources"] if x["url"].endswith(".csv")]
    URL = sorted(F, key=lambda f: (f[1], f[0]))[-1][2]
raw = open(ARGS[0], "rb").read() if ARGS else curl(URL, 300); URL = URL or "https://www.berlin.de/sen/finanzen/service/daten/beteiligungsbericht_30092026.csv"
R = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), delimiter=";")); R = [{re.sub(r"(?: in (?:Mio\. EUR|Prozent)| \(.*\))$", "", str(k)): v for k, v in r.items()} for r in R]; NEED = {"unternehmen", "anteil", "geschaeftsfuehrung", "kontrollgremium", "umsatz", "ort"}
if not R or NEED - set(R[0]): raise SystemExit(f"columns have changed, nothing written: {list(R[0]) if R else None}")
if not TEST and len(R) < 40: raise SystemExit(f"only {len(R)} companies: nothing written")
m = re.search(r"(\d{4})-(\d\d)-(\d\d)", URL) or re.search(r"(\d\d)(\d\d)(\d{4})", URL); asof = "-".join(m.groups() if len(m[1]) == 4 else m.groups()[::-1]) if m else DAY
num = lambda s: float(s.replace(".", "").replace(",", ".")) if re.fullmatch(r"-?[\d.]+(,\d+)?", (s or "").strip()) else None
POST = [("stellv. vorsitz", "Deputy chairman of the supervisory board"), ("vorsitz", "Chairman of the supervisory board"), ("ersatzmitglied", "Alternate member of the supervisory board"), ("gast", "Guest of the supervisory board"), ("mitglied", "Supervisory board member")]
def people(s, boss):
    for x in re.split(r";\s*", s or ""):
        x = clean(x); q = next(((k, e) for k, e in POST if x.lower().endswith(k)), None) if not boss else re.search(r"(?i)\s+(vorsitz|sprecher(?:in)?|vorstandsvorsitz)$", x) and ("x", "Chairman of the management board")
        n = re.sub(r"(?i)\s*(?:stellv\. )?(?:vorsitz|mitglied|ersatzmitglied|gast|sprecher(?:in)?|vorstandsvorsitz)$", "", x).strip(" ,")
        p = [y.strip() for y in n.split(",")]
        if len(p) < 2 or not p[0] or not p[1] or not re.match(r"[A-ZÄÖÜ]", p[1]) or re.search(r"(?i)komplement|vakant|n\. ?n\.|unbesetzt", n): continue
        yield f"{p[1]} {p[0]}", " ".join(p[2:]) or None, q[1] if q else "Managing director" if boss else "Supervisory board member"
N = leinames.load({("DE", r["unternehmen"]) for r in R}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("deland-v1"); seen = set(); land = company_bid("GOV-BODY", "DE|LAND BERLIN")
W.put("entities", land, {"bid": land, "kind": "company", "name": "State of Berlin (Land Berlin)", "country": "DE", "legal_form": "German federal state", "ev": {"src": "de-berlin-holdings", "seen": DAY, "url": URL}})
for r in R:
    name = clean(r["unternehmen"]); hit = N.find("DE", name); b = of(hit[0]) if hit else foreign.bid("DE", None, name)[0]; st["companies"] += 1; st["companies joined to their LEI"] += bool(hit); ev = {"src": "de-berlin-holdings", "seen": DAY, "as_of": asof, "url": URL}; web = re.sub(r"^https?://|/$", "", clean(r.get("internet")).lower())
    W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "country": "DE", "region": "Berlin", "city": clean(r["ort"]), "postcode": clean(r.get("plz")), "website": web if "." in web else None, "ids": [f"LEI:{hit[0]}"] if hit else None, "identity": None if hit else "unresolved", "ownership_kind": "owned by a state", "ev": ev}))
    p = num(r["anteil"])
    if p: st["shares of the State of Berlin"] += 1; st["of these 25% or more"] += p >= 25; link(W, {"from": land, "to": b, "type": "controls" if p >= 25 else "holds_shares", "role": "Shareholder", "share_pct": p if p >= 25 else None, "pct": p if p < 25 else None, "as_of": asof, "status": "active", "basis": "source_states", "conf": .95 if hit else .8, "method": "register_record", "ev": ev})
    n0 = st["posts"]
    for f, boss in (("geschaeftsfuehrung", True), ("kontrollgremium", False)):
        for n, title, role in people(r[f], boss):
            k = person_bid(f"DE-BERLIN:{' '.join(norm(n))}")   # one list, kept by one office: the same name on two boards is the same senator or official
            if k not in seen: seen.add(k); W.put("entities", k, no({"bid": k, "kind": "person", "name": n, "title": title, "method": "full_name_in_one_register", "ev": ev})); st["people"] += 1
            st["posts"] += 1; st[role] += 1; link(W, {"from": k, "to": b, "type": "officer_of", "role": role, "as_of": asof, "status": "active", "basis": "source_states", "conf": .9, "method": "full_name_in_one_register", "ev": ev})
    st["companies with a named person"] += st["posts"] > n0
    f = no({"assets": num(r.get("bilanzsumme")), "equity": num(r.get("eigenkapital")), "turnover": num(r["umsatz"]), "profit": num(r.get("jahresergebnis"))})
    if any(f.values()): st["yearly figures"] += 1; W.put("links", b, no({"from": b, "to": b, "type": "accounts", "status": "filed", "currency": "EUR", "standing": "not_graded", "employees": num(r.get("beschaeftigte")), "figures": {a: round(v * 1e6) for a, v in f.items()}, "as_of": asof, "basis": "source_states", "conf": .9, "method": "register_record", "ev": ev}))
W.close(dict(st))
