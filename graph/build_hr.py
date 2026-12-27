"""hr-v1: Croatia's associations and foundations and the people entitled to represent them. Source: Ministry of Justice, Public Administration and Digital Transformation, whole register files on the State's open data portal, refreshed daily:
https://data.gov.hr/ckan/dataset/registar-udruga-republike-hrvatske ; licence there: Otvorena dozvola (OD), https://data.gov.hr/otvorena-dozvola . Reads the CSV files itself; needs nothing before it.
Also the Ministry of the Sea, Transport and Infrastructure's list of licensed road carriers on the same portal and licence: companies, and craft businesses with the owner they name. A craft business's number is its owner's personal number: it is never kept.
Kept: name, number, town, status, dates, form, web address, each representative's or liquidator's name and office. Never kept: street, e-mail. The files print no personal number for people. Prints counts only.   Usage: build_hr.py [test] [folder with ud-cts.csv ud-osobe.csv za-cts.csv za-osobe.csv prij.htm]"""
import collections, csv, html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
API = "https://data.gov.hr/ckan/api/3/action/package_show?id="; st = collections.Counter(); T = "/tmp/hr"
SET = {"ud": ("b04f3da4-d2b6-4789-9e5f-dc4cc18ae6fe", "UDR_ID", "OIB", "Association", "HR-UDR", "https://registri-npo-mpu.gov.hr/#!udruge"), "za": ("5ed3fa2b-774f-4c4a-9332-80e8486614bd", "SBT_ID", "OIB_ZAKLADE", "Foundation", "HR-ZAK", "https://registri-npo-mpu.gov.hr/#!zaklade")}
def rows(k, part):
    if ARGS: f = os.path.join(ARGS[0], f"{k}-{part}.csv")
    else:
        os.makedirs(T, exist_ok=True); f = f"{T}/{k}-{part}.csv"; R = json.loads(curl(API + SET[k][0], 120))["result"]["resources"]
        u = [r["url"] for r in R if (r.get("format") or "").upper() == "CSV" and r["name"].lower().endswith({"cts": "- cts", "osobe": "- osobe"}[part])]
        if len(u) != 1: raise SystemExit(f"the portal shows {len(u)} files for {k} {part}: nothing written")
        curl(u[0], 1200, f)
    with open(f, encoding="utf-8-sig", newline="") as h: yield from csv.DictReader(h)
STAT = {"AKTIVAN": "Active", "BRISAN": "Removed from the register", "PRESTANAK DJELOVANJA": "Ceased to operate"}
OFF = [("DOPREDSJEDN|PODPREDSJEDN|POTPREDSJEDN|ZAMJENI", "Deputy president"), ("ČLAN.*PREDSJEDNI[ŠS]TV", "Member of the presidency"), ("ČLAN.*UPRAVNOG ODBOR", "Board member"), ("PREDSJEDNI[KC].*UPRAVNOG ODBOR", "Chair of the board"), ("PREDSJEDNI[KC]", "President"), ("TAJNI[KC]", "Secretary"),
       ("UPRAVITELJ", "Manager"), ("RAVNATELJ|DIREKTOR", "Director"), ("ZAPOVJEDNI[KC]", "Commander"), ("BLAGAJNI", "Treasurer")]
def role(f, s):
    f, s = f.upper(), s.upper()
    if "LIKVIDATOR" in f: return "Liquidator"
    if "ZASTUP" not in f and "OVLAST" not in f: return None   # founders answering for debts before entry: not an office
    return next((e for p, e in OFF if re.search(p, s)), "Representative")
date = lambda s: iso((s or "").split(" ")[0]); town = lambda s, k: clean((s or "").split(",")[-1 if k == "ud" else 0]).title() or None; W = writer("hr-v1"); key = lambda n: " ".join(sorted(norm(n))); done = set()
for k, (pk, ID, OIB, KIND, NS2, url) in SET.items():
    ev = {"src": "hr-npo", "seen": DAY, "url": url}; E = {}
    for r in rows(k, "cts"):
        i, n, o = clean(r[ID]), clean(r["NAZIV"]).strip(), clean(r[OIB]); s = clean(r["STATUS"]).upper()
        if not i or not n: st["no name or number"] += 1; continue
        o = o if re.fullmatch(r"\d{11}", o) else ""; b = company_bid("HR-OIB", o) if o else company_bid(NS2, i); E[i] = (b, s, date(r.get("DATUM_STATUSA"))); ids = [f"{NS2}:{i}"] + ([f"HR-OIB:{o}"] if o else []); web = clean(r.get("WEB_STRANICA")).lower(); web = web if re.fullmatch(r"(https?://)?[\w.-]+\.[a-z]{2,}(/\S*)?", web) else None
        t = town(r["SJEDISTE"], k); t = None if t and re.search(r"\d", t) else t
        W.put("entities", b, no({"bid": b, "kind": "company", "name": n, "trade_name": clean(r.get("SKRACENI_NAZIV")) or None, "ids": ids, "country": "HR", "city": t, "region": clean(r.get("ZUPANIJA")) or None, "legal_form": "Union of associations" if clean(r.get("OBLIK_UDRUZIVANJA")) == "SAVEZ UDRUGA" else KIND, "status": STAT.get(s, s.capitalize()),
                                 "founded": date(r["DATUM_UPISA"]), "ended": E[i][2] if s != "AKTIVAN" else None, "website": web, "ev": ev}))
        for x in ids: W.put("ids", b, {"id": x, "bid": b, "method": "official_id"})
        st[KIND.lower() + "s"] += 1; st["active"] += s == "AKTIVAN"
    named = set()
    for r in rows(k, "osobe"):
        i = clean(r[ID]); e = E.get(i); n = clean(f"{r['IME']} {r['PREZIME']}"); ro = role(clean(r["FUNKCIJA"]), clean(r["SVOJSTVO"]))
        if not e: st["person without its association"] += 1; continue
        if not ro or len(n) < 4 or not re.search(r"[^\W\d_]{2}", n): st["not an office, or no name"] += 1; continue
        if ro == "Liquidator" and e[1] == "AKTIVAN": st["liquidators an active body names in advance, left out"] += 1; continue   # the law makes every association name one before any winding up
        b, s, end = e; oib = clean(r.get("OIB") or r.get("OIB PO")); org = clean(r.get("VRSTA_OSOBE")).upper() == "PRAVNA" or bool(oib)
        if org: x = company_bid("HR-OIB", oib) if re.fullmatch(r"\d{11}", oib) else company_bid("HR-NAME", " ".join(norm(n))); m, cf = ("official_id", 0.95) if oib else ("name", 0.6)
        else: x = person_bid(f"HR-LOCAL:{NS2}:{i}|{key(n)}"); m, cf = "unresolved_local", 0.9
        if (x, b, ro) in done or x == b: continue
        done.add((x, b, ro)); W.put("entities", x, no({"bid": x, "kind": "company", "name": n, "ids": [f"HR-OIB:{oib}"] if oib else None, "country": "HR" if oib else None, "ev": ev}) if org else {"bid": x, "kind": "person", "name": n.title() if n.isupper() else n, "method": m})
        cur = s == "AKTIVAN" or (ro == "Liquidator" and s != "BRISAN")
        link(W, {"type": "officer_of", "from": x, "to": b, "role": ro, "status": "active" if cur else "ended", "to_date": None if cur else end, "basis": "source_states", "conf": cf, "method": m, "ev": ev}); st["people and offices"] += 1
        if s == "AKTIVAN": named.add(i)
    st[f"active {KIND.lower()}s with a named representative"] = len(named)
# licensed road carriers
if ARGS: P = open(os.path.join(ARGS[0], "prij.htm"), encoding="utf-8").read()
else: P = curl(next(r["url"] for r in json.loads(curl(API + "8c6bdae9-6fbc-4b69-b3dd-196159971771", 120))["result"]["resources"] if r["url"].endswith(".htm")), 600).decode("utf-8", "replace")
WORD = r"[^\W\d_]{2,}(?:['’][^\W\d_]+)?"; PERSON = re.compile(rf"^{WORD}(?:[- ]{WORD}){{1,3}}$"); VL = re.compile(r"(?i)[\s,;-]*\b(?:vl|vlasni[kc]a?)\b\s*[.:]*\s*"); TRADE = re.compile(r"(?i)\b(obrt\w*|taxi|taksi|prijevoz\w*|transport\w*|trans|servis|usluge|promet|autoprijevoz\w*|trgovin\w*|turist\w*|bus|group|gradnja)\b")
CF = {"Društvo s ograničenom odgovornošću": "Limited liability company (d.o.o.)", "Jednostavno društvo s ograničenom odgovornošću": "Simple limited liability company (j.d.o.o.)", "Dioničko društvo": "Joint-stock company (d.d.)", "Javno trgovačko društvo": "General partnership (j.t.d.)", "Zadruga": "Cooperative", "Poljoprivredna zadruga": "Cooperative"}
ev = {"src": "hr-carriers", "seen": DAY, "url": "https://data.gov.hr/ckan/dataset/8c6bdae9-6fbc-4b69-b3dd-196159971771"}; have = set()
for row in re.findall(r"(?s)<tr.*?</tr>", P)[1:]:
    c = [clean(html.unescape(re.sub("<[^>]+>", " ", x))) for x in re.findall(r"(?s)<td[^>]*>(.*?)</td>", row)]
    if len(c) != 6: continue
    n, oib, _, form, _, act = c; act = "Active" if act == "Aktivan" else act
    if form in CF:
        if not re.fullmatch(r"\d{11}", oib) or len(n) < 3: st["carrier without number or name"] += 1; continue
        b = company_bid("HR-OIB", oib)
        if b in have: continue
        have.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": n, "ids": [f"HR-OIB:{oib}"], "country": "HR", "legal_form": CF[form], "activity": "Licensed road carrier", "ev": ev})); W.put("ids", b, {"id": f"HR-OIB:{oib}", "bid": b, "method": "official_id"}); st["carrier companies"] += 1
    elif form == "Obrt":   # the owner is named after "vl." or is the business's own name; anything less clear is left out
        m = VL.search(n)
        if m and m.start() > 1: own = re.split(r"[,;(\d]| obrt", n[m.end():], maxsplit=1)[0].strip(" .-"); trade = ", ".join(x.strip() for x in n[:m.start()].split(",") if x.strip() and not re.search(r"\d", x)).strip(" ,-")
        else: own = trade = n
        if not PERSON.match(own) or TRADE.search(own) or not trade: st["craft business, owner not clear, left out"] += 1; continue
        q = " ".join(norm(f"{trade} {own}")) if trade != own else key(own); b = company_bid("HR-CRAFT", q)
        if b in have: st["craft business of the same name, left out"] += 1; continue
        have.add(b); T2 = lambda z: z.title() if z.isupper() else z; x = person_bid(f"HR-LOCAL:CRAFT:{q}|{key(own)}")
        W.put("entities", b, no({"bid": b, "kind": "company", "name": trade if trade != own else T2(own), "country": "HR", "legal_form": "Craft business (obrt)", "one_person": True, "activity": "Licensed road carrier", "ev": ev})); W.put("entities", x, {"bid": x, "kind": "person", "name": T2(own), "method": "unresolved_local"})
        link(W, {"type": "controls", "from": x, "to": b, "role": "Owner of the craft business", "status": "active", "basis": "source_states", "conf": 0.9, "method": "unresolved_local", "ev": ev}); st["craft businesses with their owner"] += 1
if not TEST and (st["associations"] < 60000 or st["people and offices"] < 120000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
