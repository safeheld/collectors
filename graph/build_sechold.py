"""Who runs and who owns US-listed companies, from filings with the SEC (US public domain).
Insider reports (Forms 3, 4 and 5, every quarter since 2006) name each director, officer and holder of 10% or more, with a permanent SEC number.
Institutional holdings (Form 13F, latest quarter) give the shares each large investment manager holds: the ten largest per company are
kept, with the percentage where the company states one share count. Prints counts only."""
import collections, csv, io, os, re, subprocess, sys, time, zipfile, datetime
sys.path.insert(0, os.path.dirname(__file__)); from core import *
csv.field_size_limit(1 << 26); DAY = time.strftime("%Y-%m-%d"); UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"; S = "https://www.sec.gov"
def fetch(u, f):
    for t in range(6):
        r = subprocess.run(["curl", "-sSL", "--connect-timeout", "20", "--max-time", "900", "-A", UA, "-o", f, "-w", "%{http_code}", u], capture_output=True)
        if r.stdout.decode().strip() == "200": time.sleep(0.3); return f
        time.sleep(10 * (t + 1))
    raise SystemExit("not available: " + u)
def zips(page): return [S + x if x.startswith("/") else x for x in re.findall(r'href="([^"]+\.zip)"', open(fetch(S + "/data-research/sec-markets-data/" + page, "/tmp/p.html"), errors="ignore").read())]
def rows(z, n): return csv.DictReader(io.TextIOWrapper(z.open(next(i for i in z.namelist() if i.upper().endswith(n))), encoding="utf-8", errors="replace"), delimiter="\t", quoting=csv.QUOTE_NONE)
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
def day(x):   # 31-MAR-2026 or 2026-03-31
    m = re.match(r"(\d{1,2})-([A-Z]{3})-(\d{4})", (x or "").upper()); return f"{m.group(3)}-{MON[m.group(2)]:02d}-{int(m.group(1)):02d}" if m else (x or "")[:10] or None
F = {r["id"][8:]: r for r in (json.loads(x) for x in gzip.decompress(store.get("src/fin/us/latest.jl.gz")).decode().split("\n") if x)}
ORG = re.compile(r"\b(LLC|L L C|INC|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|LP|L P|LLP|TRUST|BANK|GMBH|AG|BV|NV|SA|PLC|FUND|FUNDS|PARTNERS|PARTNERSHIP|HOLDINGS?|CAPITAL|GROUP|FOUNDATION|ASSOCIATES|INVESTMENTS?|INVESTORS|MANAGEMENT|VENTURES?|ADVISORS|ADVISERS|ESTATE|FAMILY|PENSION|ESOP|PLAN|SCA|SARL|S A R L|PTE|EQUITY|SECURITIES|ENTERPRISES|INSURANCE|UNIVERSITY)\b")
PRE = {"VAN", "VON", "DE", "DEL", "DELLA", "DI", "DA", "DOS", "LA", "LE", "ST", "MC", "AL", "EL", "BEN", "TEN", "TER"}; SUFX = {"JR", "SR", "II", "III", "IV", "V", "MD", "PHD", "ESQ"}
def person(n):   # SEC files people as SURNAME FIRST MIDDLE
    w = re.sub(r"[.,]", " ", n).split(); tail = []
    while len(w) > 2 and w[-1].upper() in SUFX: tail.insert(0, w.pop())
    k = 2 if len(w) > 2 and w[0].upper() in PRE else 1
    return " ".join(w[k:] + w[:k] + tail).title().replace(" Ii", " II").replace("IIi", "III")
st = collections.Counter(); IN, NAME = {}, {}
for u in zips("insider-transactions-data-sets"):   # every quarter since 2006: who left the board matters as much as who sits on it
    z = zipfile.ZipFile(fetch(u, "/tmp/i.zip")); sub = {r["ACCESSION_NUMBER"]: (str(int(r["ISSUERCIK"] or 0)), day(r["FILING_DATE"]), (r.get("NOT_SUBJECT_SEC16") or "") in ("1", "true", "TRUE")) for r in rows(z, "SUBMISSION.TSV")}
    for r in rows(z, "REPORTINGOWNER.TSV"):
        s = sub.get(r["ACCESSION_NUMBER"]); o = str(int(r["RPTOWNERCIK"] or 0))
        if not s or s[0] not in F or o == "0" or o == s[0]: continue
        k = (s[0], o); x = IN.get(k)
        if x is None or s[1] > x[0]: IN[k] = (s[1], r["RPTOWNER_RELATIONSHIP"] or "", " ".join((r["RPTOWNER_TITLE"] or "").split()), s[2]); NAME[o] = " ".join((r["RPTOWNERNAME"] or "").split())
    print("insider reports", u.rsplit("/", 1)[-1], len(sub), "pairs", len(IN), flush=True)
W = Writer("sec-owners-v1", ["entities", "ids", "links"]); seen = set(); live = (datetime.date.today() - datetime.timedelta(days=460)).isoformat()
def both(l): W.put("links", l["from"], l); (l["to"] != l["from"] and W.put("links", l["to"], l))
def company(cik, nm, where=None):
    b = company_bid("SEC-CIK", cik)
    if b not in seen and cik not in F:
        seen.add(b); c = "US" if re.match(r"[A-Z]{2}$", where or "") else None
        W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "name": nm, "ids": ["SEC-CIK:" + cik], "country": c, "region": where if c else None, "ev": {"src": "us-sec-edgar", "seen": DAY, "url": f"{S}/cgi-bin/browse-edgar?action=getcompany&CIK={cik}"}}.items() if v}); W.put("ids", b, {"id": "SEC-CIK:" + cik, "bid": b, "method": "official_id"}); st["new_companies"] += 1
    return b
for (iss, o), (d, rel, title, out) in IN.items():
    to = company_bid("SEC-CIK", iss); nm = NAME[o]; org = o in F or bool(ORG.search(" ".join(norm(nm)))); on = d >= live and not out; ev = {"src": "us-sec-insider", "seen": DAY, "file": "Forms 3, 4 and 5", "url": f"{S}/cgi-bin/own-disp?action=getissuer&CIK={iss}"}
    if org: x = company(o, nm)
    else:
        x = person_bid("SEC-OWNER:" + o)
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": person(nm), "method": "official_id", "ev": {"src": "us-sec-insider", "seen": DAY}}); st["people"] += 1
    base = {"from": x, "to": to, "from_date": None, "to_date": None if on else d, "last_filed": d, "status": "active" if on else "ended", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}
    if "Officer" in rel or "Director" in rel: both({**base, "type": "officer_of", "role": (title if "Officer" in rel and title and not re.match(r"(see|\*)", title, re.I) else "Director" if "Director" in rel else "Officer")[:80]}); st["directors_and_officers" + ("" if on else "_past")] += 1
    if "TenPercent" in rel.replace(" ", ""): both({**base, "type": "controls", "share_band": "10% or more", "control": ["10% or more of a listed class of shares"]}); st["ten_percent_owners" + ("" if on else "_past")] += 1
# --- institutions
z = zipfile.ZipFile(fetch(zips("form-13f-data-sets")[0], "/tmp/f.zip")); sub = {r["ACCESSION_NUMBER"]: r for r in rows(z, "SUBMISSION.TSV") if r["SUBMISSIONTYPE"] == "13F-HR"}
per = collections.Counter(r["PERIODOFREPORT"] for r in sub.values()).most_common(1)[0][0]; sub = {a: str(int(r["CIK"])) for a, r in sub.items() if r["PERIODOFREPORT"] == per}; cover = {sub[r["ACCESSION_NUMBER"]]: (r["FILINGMANAGER_NAME"], r["FILINGMANAGER_STATEORCOUNTRY"]) for r in rows(z, "COVERPAGE.TSV") if r["ACCESSION_NUMBER"] in sub}
DROP = {"OF", "THE", "AND", "INC", "CORP", "CO", "LTD", "PLC", "NEW", "DEL", "COM", "INCORPORATED", "CORPORATION", "COMPANY", "LIMITED", "DE", "MD", "NV", "SA", "AG", "LP", "LLC", "TR", "TRUST", "HLDGS", "HLDG", "HOLDINGS", "HOLDING", "GROUP", "GRP", "CL", "A", "B", "ADR", "SPON", "SPONSORED", "INTL", "INTERNATIONAL"}
AB = {"MTRS": "MOTORS", "PWR": "POWER", "ELEC": "ELECTRIC", "FINL": "FINANCIAL", "FIN": "FINANCIAL", "SVCS": "SERVICES", "SVC": "SERVICE", "TECH": "TECHNOLOGY", "TECHNOLOGIES": "TECHNOLOGY", "PHARMACEUTICALS": "PHARMA", "PHARMACEUTICAL": "PHARMA", "LABS": "LABORATORIES", "SYS": "SYSTEMS", "COMMUNICATIONS": "COMM", "COMMS": "COMM", "MGMT": "MANAGEMENT", "MATLS": "MATERIALS", "PETE": "PETROLEUM", "RES": "RESOURCES", "GEN": "GENERAL", "NATL": "NATIONAL", "AMER": "AMERICA", "AMERN": "AMERICAN", "BANCORPORATION": "BANCORP", "INDS": "INDUSTRIES", "MTR": "MOTOR", "CHEMS": "CHEMICALS", "PPTYS": "PROPERTIES", "RLTY": "REALTY"}
def ik(n): return " ".join(AB.get(w, w) for w in norm(re.sub(r"/.*$", "", n)) if w not in DROP) or None
LIST = collections.defaultdict(set)
for c, r in F.items():
    if r.get("exchanges"):
        for n in [r["name"], *(r.get("former_names") or [])[:2]]:
            if ik(n): LIST[ik(n)].add(c)
H, CN = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0])), collections.defaultdict(collections.Counter)
for r in rows(z, "INFOTABLE.TSV"):
    m = sub.get(r["ACCESSION_NUMBER"])
    if not m or r["PUTCALL"].strip() or r["SSHPRNAMTTYPE"].strip().upper() != "SH": continue
    c = r["CUSIP"].upper()
    if re.search(r"\b(ETF|FUND|INDEX|NOTE|BOND|WARRANT|WT|PFD|PREF|UNIT|RIGHT)", r["TITLEOFCLASS"].upper()): continue
    try: x = H[c][m]; x[0] += float(r["SSHPRNAMT"] or 0); x[1] += float(r["VALUE"] or 0)
    except ValueError: continue
    CN[c][r["NAMEOFISSUER"]] += 1
print("13F period", per, "managers", len(cover), "securities", len(H), flush=True); T = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0]))
for c, hs in H.items():
    i = next((LIST[ik(n)] for n, _ in CN[c].most_common(4) if ik(n) in LIST), set())
    if len(i) != 1: st["security_not_matched"] += 1; continue
    i = next(iter(i)); st["securities_matched"] += 1
    for m, v in hs.items(): T[i][m][0] += v[0]; T[i][m][1] += v[1]
as_of = day(per)
for i, hs in T.items():
    sh = F[i].get("shares"); tot = sum(v[0] for v in hs.values()); ok = bool(sh) and tot <= 1.6 * sh   # one share count that fits the holdings, else no percentage
    st["companies_with_holders"] += 1; st["with_percentage"] += ok
    for m, (n, v) in sorted(hs.items(), key=lambda x: -x[1][1])[:10]:
        if m == i or m not in cover: continue
        both({"from": company(m, cover[m][0], cover[m][1]), "to": company_bid("SEC-CIK", i), "type": "holds_shares", "status": "active", "shares": round(n), "value": round(v), "currency": "USD", "pct": round(100 * n / sh, 2) if ok else None, "as_of": as_of, "basis": "source_states", "conf": 0.9, "method": "issuer_name+share_class",
              "ev": {"src": "us-sec-13f", "seen": DAY, "file": "Form 13F", "url": f"{S}/cgi-bin/browse-edgar?action=getcompany&CIK={m}&type=13F-HR"}}); st["holdings"] += 1
print("sec holders", dict(st), flush=True); W.close(dict(st))
