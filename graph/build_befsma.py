"""befsma-v1: who holds the shares of Belgium's listed companies today. For each company it supervises the Financial Services and Markets Authority (FSMA) keeps an "Overview of the current shareholding structure resulting from the notifications
filed": every notification in force, each group of holders, the companies in the group, the exact share of the votes. One PDF per company, renewed daily: https://www.fsma.be/sites/default/files/issuers/files/<company number>_en.pdf
Licence: Creative Commons Attribution 4.0 (https://www.fsma.be/en/disclaimer-copyright : "a Creative Commons Attribution (CC BY 4.0) licence, which allows unlimited use, distribution and reproduction in every medium").
The site asks machines to wait 30 seconds between pages: 160 companies take 80 minutes. The companies are those with an active LEI whose shares carry a Belgian share code (BE0003..., BE0974...), from the LEI foundation's daily list of share codes (CC0).
Kept: the head of each group with the share of the whole group; each company or person in it that holds 0.5% or more directly; people named beside the head. Shares are shares of the VOTES. Rights to buy shares later are left out. Unnamed private persons are left out.
Needs pdftotext (poppler-utils).   Prints counts only.   Usage: build_befsma.py | build_befsma.py test <folder of PDFs named by company number>"""
import collections, csv, glob, io, json, os, re, subprocess, sys, time, zipfile
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import foreign, leibid, leinames; from befsma_parse import parse; from whoiswhat import firm as firmlike
st = collections.Counter(); DIR = ARGS[0] if TEST else None; PDF = "https://www.fsma.be/sites/default/files/issuers/files/%s_en.pdf"
text = lambda b: subprocess.run(["pdftotext", "-layout", "-", "-"], input=b, capture_output=True).stdout.decode("utf-8", "replace")
CO = {}   # company number -> (lei, name)
if DIR: have = {os.path.basename(f)[:10] for f in glob.glob(DIR + "/*.pdf")}; keep = lambda lei, n: n in have
else:
    a = json.loads(curl("https://mapping.gleif.org/api/v2/isin-lei/latest", 120))["data"]["attributes"]["downloadLink"]; z = zipfile.ZipFile(io.BytesIO(curl(a, 900))); B = {r[0] for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8")) if len(r) > 1 and r[1][:6] in ("BE0003", "BE0974")}; keep = lambda lei, n: lei in B
for lei, name, c, city, num, status, cat, more in leinames.rows():
    n = re.sub(r"\D", "", num).zfill(10)
    if c == "BE" and status == "ACTIVE" and len(n) == 10 and keep(lei, n): CO[n] = (lei, name)
st["companies looked for"] = len(CO); DOC = {}
if not DIR and len(CO) < 100: raise SystemExit(f"only {len(CO)} Belgian listed companies found: nothing written")
for n in sorted(CO):
    if DIR: b = open(f"{DIR}/{n}.pdf", "rb").read()
    else: b = subprocess.run(["curl", "-sL", "-m", "90", "-A", UA, PDF % n], capture_output=True).stdout; time.sleep(30)
    if b[:4] != b"%PDF": st["companies without an overview"] += 1; continue
    DOC[n] = parse(text(b)); st["overviews read"] += 1
NOBODY = re.compile(r"(?i)^(natuurlijke perso(?:on|nen)|personnes? physiques?|natural persons?|private persons?)\b"); names = set()
for h, o in DOC.values():
    for c in o:
        for g in c["groups"]: names.update(a for a, _ in g["rows"] if firmlike(a) and not NOBODY.search(a))
N = leinames.load(leinames.everywhere(names)); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("befsma-v1"); seen = set(); done = set()
def who(name, near, ev):
    if firmlike(name):
        r = leinames.anywhere(N, name, "BE")
        if r: st["holders joined to an LEI"] += 1; return of(r[0]), r[1], r[2]
        x = foreign.bid(None, None, name)[0]
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "company", "name": name, "identity": "unresolved", "ev": ev}); st["holders that are firms, by name only"] += 1
        return x, "name_only", .6
    x = person_bid(f"BE-FSMA-LOCAL:{near}|{' '.join(norm(name))}")
    if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": name, "method": "unresolved_local", "ev": ev}); st["holders that are people"] += 1
    return x, "unresolved_local", .5
for n, (h, o) in sorted(DOC.items()):
    lei, name = CO[n]; b = of(lei); ev0 = {"src": "be-fsma-holdings", "seen": DAY, "url": PDF % n, "as_of": h["as_of"]}; W.put("entities", b, {"bid": b, "kind": "company", "name": name, "country": "BE", "ids": [f"LEI:{lei}", f"BE-KBO:{n}"], "listed_note": "Shares traded on a regulated market, supervised by the FSMA", "ev": ev0}); st["companies"] += 1; any_ = False
    for c in o:
        for g in c["groups"]:
            R = [(a, p) for a, p in g["rows"] if not NOBODY.search(a) and len(a) > 2]
            if not R: continue
            k = next((i for i, (_, p) in enumerate(R) if p is not None), len(R)); ev = dict(ev0, notified=c["day"]); lead = R[:k] or R[:1]
            def put(a, p, role, extra=None, group=None):
                x, how, sure = who(a, b, ev)
                if x == b or (x, b, role) in done: return
                done.add((x, b, role)); big = (p or 0) >= 25; link(W, {"from": x, "to": b, "type": "controls" if big else "holds_shares", "role": role, "share_pct": p if big else None, "pct": None if big else p, "share_of": "votes", "group_pct": group, "with": extra, "as_of": c["day"], "status": "active", "basis": "source_states", "conf": sure, "method": how, "ev": ev}); st[role] += 1; st["holdings of 25% or more"] += big
            joint = [a for a, _ in lead if not firmlike(a)] if len(lead) > 1 and k else []   # several people head the group: the share is theirs together, never that of the first one named
            if len(joint) > 1:
                for a in joint: put(a, None, "Acts together with others: the group's share is stated beside", ", ".join(x for x in joint if x != a), g["total"] or None); any_ = True
            elif g["total"] > 0: put(lead[0][0], g["total"], "Shareholder" if len(R) == 1 else "Shareholder, with the companies or people in its group"); any_ = True
            for a, _ in lead[1:]:
                if len(joint) < 2 and not firmlike(a): put(a, None, "Named at the head of the same group of shareholders", lead[0][0], g["total"] or None)
            for a, p in R:
                if p is not None and p >= .5 and a != lead[0][0]: put(a, p, "Holds the shares directly, in a group of shareholders", lead[0][0])
    st["companies with a named holder"] += any_
if not TEST and st["overviews read"] < 90: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
