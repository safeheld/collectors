"""seins-v1: directors and top managers of companies listed in Sweden, from the insider register of the Swedish financial supervisor (Finansinspektionen), July 2016 on.
https://marknadssok.fi.se/Publiceringsklient  FI lets the text on its site be used freely with the source named (https://www.fi.se/sv/om-fi/om-webbplatsen/).
Each report names the company (with its international LEI number), the director or manager and the post. Kept: company, person, post, date of the latest report. Not kept: trades
of relatives, prices, withdrawn reports. The site gives at most 1,000 rows a call, so the period is halved until each call is under it. Counts only are printed.
Run: python3 build_seinsider.py [test] [first day] [last day] | or [test] file.csv"""
import os, sys, collections, datetime, re, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
st = collections.Counter(); URL = "https://marknadssok.fi.se/Publiceringsklient/sv-SE/Search/Search?SearchFunctionType=Insyn"
ROLES = [(r"styrelseordf", "Chair of the board"), (r"arbetstagarrep", "Employee representative on the board"), (r"styrelsesuppleant|suppleant", "Deputy board member"), (r"styrelseledamot", "Board member"), (r"verkställande|\bvd\b", "Chief executive"), (r"ekonomichef|finanschef", "Chief financial officer"), (r"annan medlem", "Member of a governing body"), (r"ledande", "Senior manager")]
def text(b): return b.decode("utf-16-le", "replace").lstrip("\ufeff")
def span(a, b):
    q = f"{URL}&Utgivare=&PersonILedandeSt%C3%A4llningNamn=&Transaktionsdatum.From=&Transaktionsdatum.To=&Publiceringsdatum.From={a}&Publiceringsdatum.To={b}&button=export"
    rows = list(csv.DictReader(io.StringIO(text(curl(q, 120))), delimiter=";")); st["calls"] += 1; time.sleep(0.4)
    if len(rows) >= 1000 and a < b:
        m = a + (b - a) // 2; yield from span(a, m); yield from span(m + datetime.timedelta(1), b)
    else: st["calls still full"] += len(rows) >= 1000; yield from rows
def rows():
    if ARGS and ARGS[0].endswith(".csv"): yield from csv.DictReader(io.StringIO(text(open(ARGS[0], "rb").read())), delimiter=";"); return
    a = datetime.date.fromisoformat(ARGS[0] if ARGS else "2016-07-03"); z = datetime.date.fromisoformat(ARGS[1]) if len(ARGS) > 1 else datetime.date.today()
    while a <= z: b = min(z, a + datetime.timedelta(13)); yield from span(a, b); a = b + datetime.timedelta(1)
CO, P = {}, {}
for r in rows():
    r = {k: clean((v or "").replace("\xa0", " ")) if not isinstance(v, list) else "" for k, v in r.items() if k}; st["reports"] += 1
    if r["Status"].startswith("Makul"): st["withdrawn"] += 1; continue
    lei = r["LEI-kod"].upper(); who = r["Person i ledande ställning"]; post = r["Befattning"]; d = r["Publiceringsdatum"][:10]
    if not re.fullmatch(r"[A-Z0-9]{18}\d\d", lei): st["no LEI"] += 1; continue
    if len(who) < 4: st["no person"] += 1; continue
    role = next((e for p, e in ROLES if re.search(p, post.lower())), None) or "Senior manager"; CO[lei] = r["Emittent"]
    k = (lei, " ".join(sorted(norm(who))))
    if k not in P or d >= P[k][2]: P[k] = (who, role, d, post)
RECENT = f"{int(DAY[:4]) - 2}{DAY[4:]}"; import leibid; of = leibid.load(); W = writer("seins-v1");   # a report says who held the post on that day: after two years without another it is history, not today's board
ev = {"src": "se-fi-insider", "seen": DAY, "url": "https://marknadssok.fi.se/Publiceringsklient"}
for lei, nm in CO.items():
    b = of(lei); W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "ids": [f"LEI:{lei}"], "listed_note": "Shares or bonds traded in Sweden", "ev": ev}); W.put("ids", b, {"id": f"LEI:{lei}", "bid": b, "method": "official_id"}); st["companies"] += 1
for (lei, k), (who, role, d, post) in P.items():
    if is_org(who) and re.search(r"\b(AB|INC|LTD|AS|OY)\b", who): st["firm in the person column"] += 1; continue
    x = person_bid(f"SE-INSIDER-LOCAL:{lei}|{k}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); st["people in a company"] += 1; st["seen in the last three years"] += d >= f"{int(DAY[:4]) - 3}{DAY[4:]}"
    link(W, {"from": x, "to": of(lei), "type": "officer_of", "role": role, "as_of": d, "status": "stated_on_date" if d >= RECENT else "historic", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev})
if not TEST and st["companies"] < 800: raise SystemExit("too few companies read: nothing written")
W.close(dict(st))
