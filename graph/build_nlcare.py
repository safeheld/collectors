"""nlcare-v1: care organisations in the Netherlands by company number (KvK): legal form, the company at the head of the group, total assets, turnover and result, and for youth care the directors, partners, owners and supervisors: the yearly accountability file (DigiMV) of the Ministry of Health's agency CIBG,
four spreadsheets a year, year 2025 published 2 November 2026: https://www.jaarverantwoordingzorg.nl/over-de-jaarverantwoording/gegevens-bekijken/gegevens-per-boekjaar
Licence: "Voor deze website geldt de Creative Commons zero-verklaring (CC0 1.0)" (https://www.jaarverantwoordingzorg.nl/service/copyright). The organisations filled the file in themselves; the agency says it does not check it.
Left out: foster homes (children live there in the family's own house); sole traders, and every name that shows no legal form where none is stated (it may be a person's practice); the figures of partnerships, whose profit is the partners' own income; address, telephone, form of address, side jobs, training.
Prints counts only.   Usage: build_nlcare.py [1.ods 2.ods 3.ods 4.ods] [test]"""
import collections, html, io, os, re, sys, time, zipfile
import xml.etree.ElementTree as ET
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
from legalname import legal; from whoiswhat import firm as firmlike; import foreign
st = collections.Counter(); H = "https://www.jaarverantwoordingzorg.nl"; PAGE = H + "/over-de-jaarverantwoording/gegevens-bekijken/gegevens-per-boekjaar"; T, X = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}", "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
def files():
    L = list(dict.fromkeys(re.findall(r'href="(/documenten/[^"]*deel-\d)"', curl(PAGE, 60).decode("utf-8", "replace"))))[:4]; out = []
    for l in L:
        time.sleep(3); u = re.findall(r'href="([^"]+\.ods)"', curl(H + l, 60).decode("utf-8", "replace"))
        if len(u) != 1: raise SystemExit(f"{l}: one spreadsheet is expected, found {len(u)}: nothing written")
        out.append(u[0] if u[0].startswith("http") else H + u[0])
    y = {m for u in out for m in re.findall(r"digimv(20\d\d)", u.lower())}
    if len(out) != 4 or len(y) != 1: raise SystemExit(f"four files of one year are expected, found {len(out)} of {sorted(y)}: nothing written")
    return out, y.pop()
if ARGS: SRC, Y = [open(a, "rb").read() for a in ARGS], "2025"
else: SRC, Y = files(); SRC = [(time.sleep(3), curl(u, 900))[1] for u in SRC]
WANT = re.compile(r"^(?:Code|ExternalOrganizationId|qNawNaamLrza|qNawPlaatsLrza|DateFinished|qRechtsvormKvk|qGroepshoofdOfTussenholding(?:Kvk|Naam)_\d+|qFunc(?:FunctieOmschrijving|Naam|FunctieTitel|Interim|DatumAanvang)_\d+|qTotaalActiva_0|qTotaalBaten_0|qTotaalBedrijfsopbrengsten_0|qResultaatNaBelastingen_0|jeu09300_jeu09300|jeu10800_Micro_jeu10800_Micro|jeu11520_Micro_jeu11520_Micro|jeu09300_Micro_jeu09300_Micro)$")
def rows(b):   # (sheet, row), as they arrive
    with zipfile.ZipFile(io.BytesIO(b)).open("content.xml") as h:
        sheet = None
        for ev, e in ET.iterparse(h, events=("start", "end")):
            if ev == "start":
                if e.tag == T + "table": sheet = e.get(T + "name")
            elif e.tag == T + "table-row":
                r = []
                for c in e:
                    if c.tag in (T + "table-cell", T + "covered-table-cell"): n = int(c.get(T + "number-columns-repeated", "1")); v = " ".join("".join(p.itertext()) for p in c.iter(X + "p")); r += [v] * (n if v or n < 300 else 1)
                yield sheet, r; e.clear()
            elif e.tag == T + "table": e.clear()
D = collections.defaultdict(dict); got = set()
for b in SRC:
    s0 = None
    for s, r in rows(b):
        if s == "VariableDefinition": continue
        if s != s0: s0 = s; C = [(i, x.split(" ")[-1]) for i, x in enumerate(r) if WANT.match(x.split(" ")[-1])]; code = next((i for i, k in C if k == "Code"), None); got |= {k for _, k in C}; continue
        if code is None or len(r) <= code or not r[code]: continue
        d = D[r[code]]
        for i, k in C:
            if i < len(r) and r[i].strip(): d[k] = clean(r[i])
if {"ExternalOrganizationId", "qNawNaamLrza", "qRechtsvormKvk", "qFuncNaam_1", "qGroepshoofdOfTussenholdingKvk_1", "qTotaalActiva_0"} - got: raise SystemExit(f"columns have changed, nothing written: {sorted(got)[:20]}")
st["organisations in the file"] = len(D)
FORM = {"Besloten vennootschap (bv)": "Private limited company (B.V.)", "Stichting": "Foundation", "Maatschap (inclusief kostenmaatschap)": "Partnership (maatschap)", "Vennootschap onder firma (vof)": "General partnership (V.O.F.)", "Coöperatie en onderlinge waarborgmaatschappij": "Cooperative", "Publiekrechtelijke rechtspersoon": "Public body", "Commanditaire vennootschap (cv)": "Limited partnership (C.V.)", "Vereniging": "Association", "Naamloze vennootschap (nv)": "Public limited company (N.V.)", "Buitenlandse rechtsvorm": "Foreign company"}
if not TEST and (len(D) < 14000 or sum("qFuncNaam_1" in d for d in D.values()) < 900): raise SystemExit(f"too few: {dict(st)}: nothing written")
POST = [(r"commissaris|toezichth|raad van toezicht", "Member of the supervisory board"), (r"enig aandeelhouder", "Sole shareholder"), (r"eigenaar", "Owner"), (r"vennoot|\bmaat\b", "Partner"), (r"gevolmacht", "Holder of a power of attorney"), (r"ontstentenis", "Stands in for the directors"), (r"bestuurder", "Director")]
W = writer("nlcare-v1"); seen = set(); B = lambda k: company_bid("NL-KVK", k); num = lambda s: float(s.replace(",", ".")) if s and re.fullmatch(r"-?\d+(?:[.,]\d+)?", s) else None; day = lambda s: (lambda m: f"{m[3]}-{m[2]}-{m[1]}" if m and "1950" < m[3] < "2100" else None)(re.match(r"(\d\d)-(\d\d)-(\d{4})", s or ""))
iso2 = lambda s: day(s) or ((re.match(r"\d{4}-\d\d-\d\d", s or "") or [None])[0]); heads = {}; named = set(); FIRM = lambda n: bool(legal("NL", n)[1]) or firmlike(n)
def put(k, rec, ev):
    if k in seen: return
    seen.add(k); W.put("entities", B(k), no({"bid": B(k), "kind": "company", "ids": [f"NL-KVK:{k}"], "country": "NL", **rec, "ev": ev})); W.put("ids", B(k), {"id": f"NL-KVK:{k}", "bid": B(k), "method": "official_id"})
for c, d in sorted(D.items()):
    k, name, form = d.get("ExternalOrganizationId", ""), d.get("qNawNaamLrza", ""), d.get("qRechtsvormKvk", "")
    if not name: st["left out: nothing filed for the year"] += 1; continue
    if not re.fullmatch(r"\d{8}", k): st["left out: no company number"] += 1; continue
    if form == "Eenmanszaak": st["left out: sole traders"] += 1; continue
    if not form and not FIRM(name): st["left out: legal form not stated and not to be seen in the name"] += 1; continue
    if re.search(r"(?i)gezins?huis|gezinshuisouder|pleeg", name + " " + " ".join(v for q, v in d.items() if q.startswith("qFuncFunctieTitel"))): st["left out: foster homes, where children live in the family's own house"] += 1; continue
    asof = iso2(d.get("DateFinished")) or f"{Y}-12-31"; ev = {"src": "nl-care-accountability", "seen": DAY, "as_of": asof, "url": PAGE}; part = bool(re.search(r"(?i)maatschap\b|vof|\bcv\b", form)) or bool(re.search(r"(?i)\bv\.?o\.?f\b|maatschap\b|\bc\.?v\b", name)); st["companies"] += 1
    put(k, {"name": name, "city": (d.get("qNawPlaatsLrza") or "").title() or None, "legal_form": FORM.get(form), "industry": "Care"}, ev)
    for i in range(1, 12):
        hk, hn = d.get(f"qGroepshoofdOfTussenholdingKvk_{i}", ""), d.get(f"qGroepshoofdOfTussenholdingNaam_{i}", "")
        if re.fullmatch(r"\d{7,8}", hk) and hn and hk.zfill(8) != k and FIRM(hn): heads[hk.zfill(8)] = (hn, ev); st["group heads and holding companies, links"] += 1; link(W, {"from": B(hk.zfill(8)), "to": B(k), "type": "parent_of", "role": "Head of the group, or a holding company in between", "as_of": asof, "status": "active", "basis": "source_states", "conf": .95, "method": "official_id", "ev": ev})
    if not part:
        f = no({"assets": num(d.get("qTotaalActiva_0") or d.get("jeu09300_jeu09300") or d.get("jeu09300_Micro_jeu09300_Micro")), "turnover": num(d.get("qTotaalBaten_0") or d.get("qTotaalBedrijfsopbrengsten_0") or d.get("jeu10800_Micro_jeu10800_Micro")), "profit": num(d.get("qResultaatNaBelastingen_0") or d.get("jeu11520_Micro_jeu11520_Micro"))})
        if f.get("assets") or f.get("turnover"): st["yearly accounts"] += 1; W.put("links", B(k), {"from": B(k), "to": B(k), "type": "accounts", "status": "filed", "to_date": f"{Y}-12-31", "currency": "EUR", "standing": "not_graded", "figures": {a: round(v) for a, v in f.items()}, "basis": "source_states", "conf": .9, "method": "official_id", "ev": ev})
    for i in range(1, 40):
        n, kind, title = d.get(f"qFuncNaam_{i}", ""), d.get(f"qFuncFunctieOmschrijving_{i}", ""), d.get(f"qFuncFunctieTitel_{i}", "")
        if not n: continue
        role = next((e for p, e in POST if re.search(p, kind.lower())), None) or next((e for p, e in POST if re.search(p, title.lower())), "Officer, post not stated"); rl = clean(f"{kind}: {title}" if title and title.lower() != kind.lower() else kind) or None
        if FIRM(n): x, how = foreign.bid("NL", None, n)[0], "country+name"; x in seen or W.put("entities", x, {"bid": x, "kind": "company", "name": n, "country": "NL", "identity": "unresolved", "ev": ev})
        elif person_name(n) or re.fullmatch(r"(?:[A-Z]\.? ?)+(?:[a-z']+ )*[A-Z][\w'-]+(?: ?- ?[A-Z][\w'-]+)?(?: [A-Z][\w'-]+)*", n): x, how = person_bid(f"NL-CARE-LOCAL:{k}|{' '.join(norm(n))}"), "unresolved_local"; x in seen or W.put("entities", x, {"bid": x, "kind": "person", "name": n, "method": how, "ev": ev}); st["people"] += x not in seen
        else: st["names of one word only, left out"] += 1; continue
        seen.add(x); named.add(k); st["posts"] += 1; st[role] += 1
        if role == "Sole shareholder": st["owners of 100%"] += 1; link(W, no({"from": x, "to": B(k), "type": "controls", "role": "Sole shareholder", "share_pct": 100, "from_date": day(d.get(f"qFuncDatumAanvang_{i}")), "as_of": asof, "status": "active", "basis": "source_states", "conf": .95, "method": how, "ev": ev}))
        link(W, no({"from": x, "to": B(k), "type": "officer_of", "role": role + (", interim" if d.get(f"qFuncInterim_{i}") == "ja" else ""), "role_local": rl, "from_date": day(d.get(f"qFuncDatumAanvang_{i}")), "as_of": asof, "status": "active", "basis": "source_states", "conf": .95, "method": how, "ev": ev}))
for k, (n, ev) in sorted(heads.items()): st["group heads not in the file themselves"] += k not in seen; put(k, {"name": n}, ev)
st["companies with a named person"] = len(named); W.close(dict(st))
