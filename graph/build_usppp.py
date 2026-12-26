"""usppp-v1: companies that took a US government loan in 2020 or 2021 (Paycheck Protection Program, Small Business Administration, a work of the US government). Dated history: it says that the company existed and where it stood on the day
of the loan, never that it is open today. For states whose registers are not free this is the only official trace of many firms. Kept: name, town, state, ZIP code, kind of company, line of business, jobs reported, day of the loan. Not kept: street, sums,
anything on race, sex or service. Left out: people who borrowed in their own name (sole proprietors, self-employed, contractors). Prints counts only.   Usage: build_usppp.py | build_usppp.py test <a csv file>"""
import collections, csv, io, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
P = "https://data.sba.gov/sites/default/files/distribution/SBA-OCA-2022-07-001/public_"; FILES = [P + "150k_plus_240930.csv"] + [P + f"up_to_150k_{i}_240930.csv" for i in range(1, 13)]; st = collections.Counter()
KIND = {"limited liability company": "Limited liability company", "corporation": "Corporation", "subchapter s corporation": "S corporation", "limited liability partnership": "Limited liability partnership", "partnership": "Partnership", "cooperative": "Cooperative", "professional association": "Professional association", "trust": "Trust", "joint venture": "Joint venture",
        "employee stock ownership plan": "Employee owned company", "non-profit organization": "Non-profit organisation", "non-profit childcare center": "Non-profit organisation", "501": "Non-profit organisation", "tribal concerns": "Tribal business", "rollover as business": "Company", "tenant in common": None}
def kind(x):
    x = " ".join(clean(x).lower().split()); return next((v for k, v in KIND.items() if x.startswith(k)), None)
def rows():
    if TEST: yield from csv.DictReader(open(ARGS[0], encoding="utf-8", errors="replace")); return
    for u in FILES:
        p = subprocess.Popen(["curl", "-sS", "--fail", "--compressed", "--retry", "5", "--speed-limit", "1000", "--speed-time", "300", "-A", UA, u], stdout=subprocess.PIPE); n = 0
        for r in csv.DictReader(io.TextIOWrapper(p.stdout, encoding="utf-8", errors="replace", newline="")): n += 1; yield r
        if p.wait() or n < 100_000: raise SystemExit(f"a file stopped part way after {n} rows: nothing written")
        print(u.split("/")[-1], "rows", n, "companies so far", len(F), flush=True)
def day(x): m = re.match(r"(\d\d)/(\d\d)/(20\d\d)$", x or ""); return f"{m[3]}-{m[1]}-{m[2]}" if m else None
F = {}; HIDDEN = re.compile(r"^(EXEMPTION \d|NOT AVAILABLE|N/?A)$", re.I)
for r in rows():
    st["loans"] += 1; nm = clean(r["BorrowerName"]); k = kind(r["BusinessType"]); z = re.sub(r"\D", "", r["BorrowerZip"] or "")[:5]; s = clean(r["BorrowerState"] or r["ProjectState"]).upper(); d = day(r["DateApproved"])
    if len(nm) < 3 or HIDDEN.match(nm): st["name hidden"] += 1; continue
    if not k: st["a person in his own name, or kind not stated"] += 1; continue
    if not re.match(r"[A-Z]{2}$", s) or len(z) != 5 or not d: st["no state, ZIP code or day"] += 1; continue
    if not is_org(nm) and k not in ("Non-profit organisation", "Trust") and "," in nm and len(norm(nm)) < 4: st["name of a person"] += 1; continue
    key = (" ".join(norm(nm)), s, z); x = F.get(key); j = int(float(r["JobsReported"] or 0)) if re.match(r"\d+(\.\d+)?$", r["JobsReported"] or "") else 0
    if x is None: F[key] = [r["LoanNumber"], nm, clean(r["BorrowerCity"]).title(), k, d, d, j, clean(r["NAICSCode"])[:6]]
    else:
        st["second loan of the same company"] += 1
        if d < x[4]: x[4] = d; x[0] = r["LoanNumber"]
        if d > x[5]: x[5] = d
        x[6] = max(x[6], j)
print(dict(st), "companies", len(F), flush=True)
if not TEST and len(F) < 2_500_000: raise SystemExit("too few companies: nothing written")
W = writer("usppp-v1"); KD = collections.Counter()
for (_, s, z), (n, nm, town, k, a, b, j, naics) in F.items():
    if not re.match(r"\d{8,12}$", n): st["no loan number"] += 1; continue
    x = company_bid("US-PPP", n); KD[k] += 1
    W.put("entities", x, no({"bid": x, "kind": "company", "name": nm, "ids": [f"US-PPP:{n}"], "country": "US", "region": s, "city": town or None, "postcode": z, "legal_form": k, "status": f"Known on {b}, not confirmed since", "historic": True, "activity": f"NAICS {naics}" if re.match(r"\d{2,6}$", naics) else None, "jobs_reported": j or None,
                             "first_seen": a, "ev": {"src": "us-sba-ppp", "as_of": b, "url": "https://data.sba.gov/dataset/ppp-foia"}})); W.put("ids", x, {"id": f"US-PPP:{n}", "bid": x, "method": "official_id"})
print(dict(KD), dict(st)); W.close({**dict(st), "companies": len(F)})
