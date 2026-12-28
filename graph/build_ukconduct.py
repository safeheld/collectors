"""ukconduct-v1: how large British companies treat suppliers and staff, from three reports the law makes them publish. Every row carries the Companies House number, so each joins its company exactly. All three: Open Government Licence v3.0 (reuse for any purpose, commercial too, source named).
1 Payment practices (Reporting on Payment Practices and Performance Regulations 2017, SI 2017/395, twice a year): days taken to pay, share of invoices paid later than agreed. 2 Modern slavery statement register (Modern Slavery Act 2015, section 54): which subjects the statement covers, and whether it reports signs of forced labour.
3 Gender pay gap (Equality Act 2010 (Gender Pay Gap Information) Regulations 2017, SI 2017/172): mean and median gap, and reports filed after the deadline. The newest report of each company, and for payment also how it stood two years before. Free text about people and e-mail addresses are not read. Prints counts only.
Usage: build_ukconduct.py [test] [payment.csv slavery.csv pay.csv]"""
import collections, csv, io, os, re, sys
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *
st = collections.Counter(); Y = int(DAY[:4]); FILES = [a for a in ARGS if os.path.isfile(a)]
def newest(u, last, back):
    out = []
    for y in range(last, last - back, -1):
        r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "900", "-A", UA, u.format(y)], capture_output=True)
        if r.returncode == 0 and len(r.stdout) > 2000: out.append(r.stdout)
    if not out: raise SystemExit("not reachable, nothing written: " + u)
    return out
if FILES: PAY, MSA, GAP = ([open(f, "rb").read()] for f in FILES)
else: PAY, MSA, GAP = [curl("https://check-payment-practices.service.gov.uk/export/csv/", 1800)], newest("https://downloads.modern-slavery-statement-registry.service.gov.uk/publicdownloads/StatementSummaries{}.csv", Y + 1, 4), newest("https://gender-pay-gap.service.gov.uk/viewing/download-data/{}", Y, 3)
def num(x):
    n = re.sub(r"[^A-Z0-9]", "", clean(x).upper()); return (n.zfill(8) if n.isdigit() else n[:2] + n[2:].zfill(6)) if re.fullmatch(r"\d{1,8}|[A-Z]{2}\d{1,6}", n) and int(re.sub(r"\D", "", n)) else None
def rows(L, need):
    for b in L:
        t = csv.DictReader(io.StringIO(b.decode("utf-8-sig", "replace"), newline="")); miss = need - set(t.fieldnames or [])
        if miss: raise SystemExit(f"columns have changed, nothing written: {miss}")
        yield from t
f = lambda x: float(x) if re.fullmatch(r"-?\d+(\.\d+)?", clean(x)) else None
day = lambda s: (lambda m: "-".join(m.groups()) if m else None)(re.match(r"(\d{4})[-/](\d\d)[-/](\d\d)", clean(s))) or (lambda m: f"{m[3]}-{m[2]}-{m[1]}" if m else None)(re.match(r"(\d\d)/(\d\d)/(\d{4})", clean(s)))
W = writer("ukconduct-v1"); seen = set()
def put(n, nm, src, url, ev_, d, **k):
    b = company_bid("GB-CH", n); ev = {"src": src, "url": url, "as_of": d, "seen": DAY}; seen.add(b)
    link(W, {"from": b, "to": b, "type": "event", "event": ev_, "from_date": d, "named_as": nm, **k, "basis": "source_states", "conf": .97, "method": "official_id", "ev": ev}); st[ev_] += 1
P = collections.defaultdict(list)
for r in rows(PAY, {"Company number", "Average time to pay", "% Invoices not paid within agreed terms", "% Invoices paid later than 60 days", "Filing date", "End date", "URL", "Payments made in reporting period"}):
    n = num(r["Company number"]); st["payment reports"] += 1
    if not n or not day(r["End date"]): st["payment reports without a usable number"] += 1; continue
    P[n].append((day(r["End date"]), day(r["Filing date"]) or "", clean(r["Company"]), f(r["Average time to pay"]), f(r["% Invoices not paid within agreed terms"]), f(r["% Invoices paid later than 60 days"]), clean(r["Longest standard payment period"]), r["URL"], r.get("Charges have been made for remaining on supplier list") == "True"))
for n, L in P.items():
    L.sort(key=lambda r: r[:2]); a = L[-1]
    if a[3] is None and a[4] is None: st["newest payment report without figures"] += 1; continue
    old = next((r for r in reversed(L) if r[0] <= f"{int(a[0][:4]) - 2}{a[0][4:]}" and r[4] is not None), None); late = a[4] is not None and a[4] >= 50; slow = a[3] is not None and a[3] > 60; st["pays half or more of its invoices late"] += late; st["takes more than 60 days on average"] += slow
    put(n, a[2], "uk-payment-practices", a[7], "supplier_payment", a[0], days_to_pay=a[3], pct_paid_late=a[4], pct_later_than_60_days=a[5], longest_standard_term_days=a[6] if a[6].isdigit() else None, two_years_before={"days_to_pay": old[3], "pct_paid_late": old[4]} if old else None, reports=len(L), charges_to_stay_a_supplier=a[8] or None, concern=None if a[0] < f"{Y - 2}{DAY[4:]}" else "pays most invoices late" if late else "slow to pay" if slow else None)
M = {}
NOT = [("StatementIncludesRisksAssessment", "risk assessment"), ("StatementIncludesDueDiligence", "due diligence"), ("StatementIncludesPolicies", "policies"), ("StatementIncludesTraining", "training"), ("StatementIncludesGoals", "goals")]
for r in rows(MSA, {"CompanyNumber", "OrganisationName", "StatementYear", "StatementSummaryURL", "DateApproved", "ParentName", "ILOIndicatorsInStatement", *(c for c, _ in NOT)}):
    n = num(r["CompanyNumber"]); st["slavery statements"] += 1
    if not n: st["slavery statements without a company number"] += 1; continue
    k = (r["StatementYear"], day(r["DateApproved"]) or "")
    if n not in M or k > M[n][0]: M[n] = (k, r)
for n, (k, r) in M.items():
    sign = [clean(x) for x in (r["ILOIndicatorsInStatement"] or "").split("\n") if clean(x)]; lack = [w for c, w in NOT if r[c] == "No"]; st["statement refers to signs of forced labour (a box ticked by the firm, never a finding)"] += bool(sign); st["statement leaves out risk assessment or due diligence"] += bool({"risk assessment", "due diligence"} & set(lack))
    put(n, clean(r["OrganisationName"]), "uk-modern-slavery", clean(r["StatementSummaryURL"]) or "https://modern-slavery-statement-registry.service.gov.uk/download", "modern_slavery_statement", k[1] or f"{k[0]}-01-01", year=int(k[0]), for_group_of=clean(r["ParentName"]) or None, signs_of_forced_labour_the_statement_refers_to=sign or None, subjects_left_out=lack or None, risk_places=sorted({clean(x) for i in "123" for x in (r.get(f"Risk{i}Location") or "").split("\n") if clean(x)})[:12] or None, turnover=clean(r["Turnover"]) or None, url_of_statement=clean(r["StatementURL"]) or None)
GG = {}
for r in rows(GAP, {"CompanyNumber", "DiffMeanHourlyPercent", "DiffMedianHourlyPercent", "DueDate", "EmployerSize", "SubmittedAfterTheDeadline"}):
    n = num(r["CompanyNumber"]); st["pay gap reports"] += 1
    if n and (n not in GG or (r["DueDate"], r["DateSubmitted"]) > (GG[n]["DueDate"], GG[n]["DateSubmitted"])): GG[n] = r
for n, r in GG.items():
    late = r["SubmittedAfterTheDeadline"] == "True"; st["pay gap report filed late"] += late
    put(n, clean(r["EmployerName"]), "uk-gender-pay-gap", f"https://gender-pay-gap.service.gov.uk/employers/{r['EmployerId']}", "gender_pay_gap", day(r["DateSubmitted"]) or day(r["DueDate"]), year=int(r["DueDate"][:4]) - 1, mean_gap_pct=f(r["DiffMeanHourlyPercent"]), median_gap_pct=f(r["DiffMedianHourlyPercent"]), women_in_top_quarter_pct=f(r["FemaleTopQuartile"]), staff=clean(r["EmployerSize"]), filed_late=late or None)
st["COMPANIES"] = len(seen)
if not TEST and len(seen) < 20000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
