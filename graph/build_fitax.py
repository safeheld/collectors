"""fitax-v1: Finland, taxable income and tax of every company, association and foundation, year by year (a law of 1999 makes them public): what it earned and what it paid, for private companies that file no accounts too.
Finnish Tax Administration, open data, one whole file a year since 2020: https://vero.fi/tietoa-verohallinnosta/tilastot/avoin_dat/ . Licence on that page: "Creative Commons 4.0 Nimeä" (CC BY 4.0).
Taxable income of zero means no taxable profit after losses carried forward; it does not mean the company is idle. Later corrections stand in a file of their own, not read here. Prints counts only.   Usage: build_fitax.py [test] [how many years, newest first; 3 if not given]"""
import collections, csv, io, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
PAGE = "https://vero.fi/tietoa-verohallinnosta/tilastot/avoin_dat/"; st = collections.Counter(); ev = {"src": "fi-vero", "seen": DAY, "url": PAGE}; N = next((int(a) for a in ARGS if a.isdigit()), 1 if TEST else 3)
page = curl(PAGE).decode("utf-8", "replace"); F = {}
for u in re.findall(r'href="([^"]+\.csv)"', page):
    y = re.search(r"julk[a-z\-]*[_\-](?:tiedot-)?(20\d\d)\.csv", u)
    if y and "muutos" not in u: F[int(y[1])] = u if u.startswith("http") else "https://www.vero.fi" + u
if len(F) < 3: raise SystemExit("the yearly files are no longer on the page: nothing written")
def euro(x): x = re.sub(r"[^\d,\-]", "", x or "").replace(",", "."); return round(float(x)) if re.search(r"\d", x) else None
def ok(i):   # the check digit of a Finnish business number
    m = re.fullmatch(r"(\d{7})-(\d)", i)
    if not m: return False
    r = sum(int(d) * w for d, w in zip(m[1], (7, 9, 10, 5, 8, 4, 2))) % 11; return r != 1 and int(m[2]) == (0 if r == 0 else 11 - r)
W = writer("fitax-v1"); made = set()
for y in sorted(F, reverse=True)[:N]:
    R = csv.reader(curl_lines(F[y], "latin-1"), delimiter=";"); h = next(R); n = 0
    if len(h) < 8 or "Y-tunnus" not in h[1]: raise SystemExit(f"{y}: the headings have changed: nothing written")
    for r in R:
        if len(r) < 8: continue
        i, nm = clean(r[1]), clean(r[2])
        if not ok(i) or len(nm) < 2: st["number or name not usable"] += 1; continue
        n += 1; b = company_bid("FI-YTUNNUS", i); inc, tax, back, due = (euro(x) for x in r[4:8])
        if i not in made: made.add(i); W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"FI-YTUNNUS:{i}"], "country": "FI", "city": re.sub(r"^\d+\s*", "", clean(r[3])) or None, "ev": ev})); W.put("ids", b, {"id": f"FI-YTUNNUS:{i}", "bid": b, "method": "official_id"})
        fig = {k: v for k, v in (("taxable_income", inc), ("tax", tax)) if v is not None}; st["with taxable income"] += bool(inc)
        W.put("links", b, no({"from": b, "to": b, "type": "accounts", "status": "assessed", "to_date": f"{y}-12-31", "scope": "corporate income tax", "currency": "EUR", "standing": "not_graded", "figures": fig, "tax_still_due": due or None, "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {**ev, "url": F[y]}})); st["company years"] += 1
    st[f"{y}"] = n
    if n < 300_000: raise SystemExit(f"{y}: only {n} companies: nothing written")
st["companies"] = len(made); W.close(dict(st))
