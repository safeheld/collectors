"""uksign-v1: the director or chief who puts their name to two reports that large British employers must publish: the gender pay gap report ("ResponsiblePerson", 250 staff or more, every year since 2017) and the modern slavery statement
("ApprovingPerson", turnover of 36 million pounds or more, since 2020). Two government services, whole files, renewed daily, Open Government Licence v3.0: https://gender-pay-gap.service.gov.uk/viewing/download and
https://modern-slavery-statement-registry.service.gov.uk/download . Each row carries the Companies House number, the person and the person's title. The newest report says who is in post; somebody named only in an earlier one is shown with the date of that report, and as past after two years.
A slavery statement can cover a whole group: a person who approved it for the group is shown on a member company as that, never as that company's own director. The group's submitting company is not read as an owner.
Prints counts only.   Usage: build_uksign.py [test] [first year]  |  build_uksign.py test <csv files>"""
import collections, csv, io, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *; import foreign
st = collections.Counter(); Y = int(DAY[:4]); FILES = [a for a in ARGS if a.lower().endswith(".csv")]; FIRST = next((int(a) for a in ARGS if re.fullmatch(r"20\d\d", a)), Y - 1 if TEST else 2017)
GPG = "https://gender-pay-gap.service.gov.uk/viewing/download-data/{}"; MSR = "https://downloads.modern-slavery-statement-registry.service.gov.uk/publicdownloads/StatementSummaries{}.csv"
def sheets():
    if FILES:
        for f in FILES: yield open(f, "rb").read()
        return
    for y in range(FIRST, Y + 1): yield curl(GPG.format(y), 600)
    for y in range(max(2020, FIRST), Y + 2):
        try: yield curl(MSR.format(y), 600)
        except SystemExit:
            if y <= Y: raise   # next year's file may not have opened yet
def day(s): m = re.match(r"(\d{4})/(\d\d)/(\d\d)", clean(s)) or re.match(r"()(\d\d)/(\d\d)/(\d{4})", clean(s)); return None if not m else "-".join(m.groups()) if m.group(1) else f"{m.group(4)}-{m.group(3)}-{m.group(2)}"
def person(s):   # "Jane Doe (Chief Executive (UK))" -> Jane Doe, Chief Executive (UK)
    a, _, b = clean(s).partition("("); b = b.strip(); b = b[:-1] if b.endswith(")") else b; a = re.sub(r"^(Mr|Mrs|Ms|Miss|Dr|Prof|Professor|Sir|Dame|Lord|Lady|Rev)\b\.? ", "", a.strip(" ,.-"), flags=re.I); b = clean(b).strip(" ,.-")[:70]; return clean(a), "" if re.fullmatch(r"(mr|mrs|ms|miss|dr|prof|sir)", b, re.I) else b
TOP = re.compile(r"(?<!business )\b(director|chief|c[efo]o|cpo|cto|chair\w*|president|partner|secretary|trustee|owner|founder|governor|treasurer|principal|vice.?chancellor|headteacher|head ?teacher|member of the board|board member|md)\b", re.I)
R, NAME, NONUM = {}, {}, {}   # company -> {person: (day, name, title, source, link, for the group)}
def add(co, nm, d, who, title, src, url, group):
    w = norm(who)
    if len(w) < 2 or len(w) > 6 or len(w[-1]) < 2 or re.search(r"[\d@]", who) or is_org(who): st["not a person's full name, left out"] += 1; return
    k = " ".join(sorted(w)); D = R.setdefault(co, {}); NAME[co] = nm; st["reports with a person"] += 1
    if k not in D or (not group, d) > (not D[k][5], D[k][0]): D[k] = (d, who, title, src, url, group)
for b in sheets():
    t = csv.DictReader(io.StringIO(b.decode("utf-8-sig", "replace"), newline="")); H = set(t.fieldnames or [])
    if {"EmployerName", "CompanyNumber", "ResponsiblePerson", "DateSubmitted"} <= H: src = "uk-gender-pay-gap"
    elif {"OrganisationName", "CompanyNumber", "ApprovingPerson", "DateApproved", "ParentName", "GroupSubmission"} <= H: src = "uk-modern-slavery"
    else: raise SystemExit("columns have changed, nothing written: " + str(sorted(H))[:300])
    for r in t:
        st["rows " + src] += 1; g = src == "uk-gender-pay-gap"; nm = clean(r["EmployerName"] if g else r["OrganisationName"]); p = clean(r["ResponsiblePerson"] if g else r["ApprovingPerson"]); n = re.sub(r"[^A-Z0-9]", "", clean(r["CompanyNumber"]).upper())
        if not p: st["no person given"] += 1; continue
        d = day(r["DateSubmitted"] if g else r["DateApproved"]) or day(r["DueDate"] if g else r["LastUpdated"]); who, title = person(p); group = not g and bool(clean(r["ParentName"]))
        if not d or d > DAY: st["no usable date"] += 1; continue
        if re.fullmatch(r"\d{1,8}|[A-Z]{2}\d{1,6}", n) and int(re.sub(r"\D", "", n)): n = n.zfill(8) if n.isdigit() else n[:2] + n[2:].zfill(6)
        else: n = None
        if not n and (len(norm(nm)) < 2 or nm.isdigit()): st["no number and no usable name"] += 1; continue
        if not n: st["rows without a company number"] += 1
        add(("N", n) if n else ("X", nm), nm, d, who, title, src, "https://gender-pay-gap.service.gov.uk/viewing/download" if g else clean(r["StatementSummaryURL"]) or "https://modern-slavery-statement-registry.service.gov.uk/download", group)
W = writer("uksign-v1"); seen = set(); OLD = f"{Y - 2}{DAY[4:]}"
for (how, n), D in R.items():
    if how == "N": b = company_bid("GB-CH", n); key = f"GB-PERSON-LOCAL:{n}"; st["companies with a number"] += 1
    else:
        b = foreign.bid("GB", None, n)[0]; key = f"GB-NAME-LOCAL:{b}"; st["bodies without a company number (councils, NHS, universities, building societies)"] += 1
        if b not in seen: seen.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": n, "country": "GB", "identity": "unresolved", "ev": {"src": next(iter(D.values()))[3], "seen": DAY}})
    new = {s: max(v[0] for v in D.values() if v[3] == s) for s in {v[3] for v in D.values()}}; own = False
    for k, (d, who, title, src, url, group) in D.items():
        live = d >= OLD and (int(new[src][:4]) - int(d[:4]) < 1); x = person_bid(f"{key}|{k}"); top = bool(TOP.search(title)); own |= live and top and not group
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"})
        rep = "gender pay gap report" if src == "uk-gender-pay-gap" else "modern slavery statement"; role = f"{title or 'Director or equivalent'}, approved the group's {rep} that covers this company" if group else f"{title or 'Director or equivalent'} (signed the {rep})"
        link(W, {"from": x, "to": b, "type": "officer_of" if top and not group else "signatory_of", "role": role[:1].upper() + role[1:], "as_of": d, "status": "active" if live else "stated_on_date" if d >= OLD else "historic", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": {"src": src, "as_of": d, "seen": DAY, "url": url}})
        st[("group approver" if group else "director or chief" if top else "other signer") + (", newest report" if live else ", earlier report")] += 1
    st["companies with their own director or chief in post"] += own
if not TEST and st["companies with a number"] < 15_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
