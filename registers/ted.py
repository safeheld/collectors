"""Who wins public contracts in Europe, from the EU's own bulk files of Tenders Electronic Daily (Publications Office, free to reuse with the source named). Reads the notices in the form used since the end of 2023, which say exactly
which firm won which part, with its official number, who else was in the group, who works under it and, where the buyer states it, who really owns it.
Winners and buyers go to src/notices/contracts/more/eu-ted-<month>.tsv.gz: buyer, country, supplier, number, country, value, currency, awards, first day, last day (graph/build_contracts.py reads every file there).
Firms under a winner and owners go to src/notices/ted-links/<month>.tsv.gz: kind, name, number, country, name, number, country, notice, day. A person who won in his own name is left out; no address, telephone or e-mail is kept. Prints counts only.
Usage: ted.py 2026-11 [2026-10 ...] | ted.py now (this month and the last one, from the daily files) | ted.py test <a .tar.gz>"""
import collections, csv, gzip, io, json, os, re, subprocess, sys, tarfile, time, xml.etree.ElementTree as ET
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", x) for x in ("obliged_entities", "graph")]; from foreign import national; from readkit import is_org
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.com"; TEST = sys.argv[1] == "test"; KINDS = {"can-standard", "can-social", "can-desg", "can-tran"}
ISO3 = {"AUT": "AT", "BEL": "BE", "BGR": "BG", "CYP": "CY", "CZE": "CZ", "DEU": "DE", "DNK": "DK", "EST": "EE", "GRC": "GR", "ESP": "ES", "FIN": "FI", "FRA": "FR", "HRV": "HR", "HUN": "HU", "IRL": "IE", "ITA": "IT", "LTU": "LT", "LUX": "LU", "LVA": "LV", "MLT": "MT", "NLD": "NL", "POL": "PL", "PRT": "PT", "ROU": "RO", "SWE": "SE", "SVN": "SI", "SVK": "SK",
        "NOR": "NO", "ISL": "IS", "LIE": "LI", "CHE": "CH", "GBR": "GB", "MKD": "MK", "SRB": "RS", "MNE": "ME", "ALB": "AL", "BIH": "BA", "TUR": "TR", "UKR": "UA", "MDA": "MD", "GEO": "GE", "USA": "US", "CAN": "CA", "JPN": "JP", "KOR": "KR", "CHN": "CN", "IND": "IN", "ISR": "IL", "AUS": "AU", "SGP": "SG", "HKG": "HK", "ZAF": "ZA", "ARE": "AE", "TWN": "TW", "BRA": "BR", "MEX": "MX"}
N = {"cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2", "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2", "efac": "http://data.europa.eu/p27/eforms-ubl-extension-aggregate-components/1", "efbc": "http://data.europa.eu/p27/eforms-ubl-extension-basic-components/1"}
T = lambda e, p: " ".join(((e.findtext(p, None, N) if e is not None else None) or "").split())
flat = lambda s: re.sub(r"\W+", "", s.casefold())
def num(x):
    try: v = float(x); return v if 0 < v < 5e10 and not re.match(r"9{7,}|1234567", str(int(v))) else 0.0   # sums made up to fill the field: 999,999,999
    except (TypeError, ValueError): return 0.0
def company(o):
    c = o.find("efac:Company", N); cc = T(c, "cac:PostalAddress/cac:Country/cbc:IdentificationCode"); cc = ISO3.get(cc, cc[:3]); L = [" ".join((x.text or "").split()) for x in c.findall("cac:PartyLegalEntity/cbc:CompanyID", N)]
    best = next((y for x in L for y in (x, *re.findall(r"\d[\d .-]{5,}\d", x)) if len(cc) == 2 and national(cc, y)), None)   # the number a register would know, where one of them is
    return {"name": T(c, "cac:PartyName/cbc:Name"), "cc": cc, "id": best or (L[0] if L else ""), "person": T(o, "efbc:NaturalPersonIndicator").lower() == "true", "ubo": [T(u, "cbc:ID") for u in o.findall("efac:UltimateBeneficialOwner", N)], "known": bool(best)}
def notice(b, st, W, K):
    if b"NoticeResult" not in b: return
    r = ET.fromstring(b)
    if not r.tag.endswith("}ContractAwardNotice") or T(r, "cbc:NoticeTypeCode") not in KINDS: return
    x = r.find(".//efac:NoticeResult", N); O = {}
    for o in r.findall(".//efac:Organizations/efac:Organization", N):
        i = T(o, "efac:Company/cac:PartyIdentification/cbc:ID")
        if i: O[i] = company(o)
    U = {T(u, "cbc:ID"): (" ".join(z for z in (T(u, "cbc:FirstName"), T(u, "cbc:FamilyName")) if z), [T(n, "cbc:NationalityID") for n in u.findall("efac:Nationality", N)]) for u in r.findall(".//efac:Organizations/efac:UltimateBeneficialOwner", N)}
    B = [O[i] for i in (T(p, "cac:Party/cac:PartyIdentification/cbc:ID") for p in r.findall("cac:ContractingParty", N)) if i in O]; pub = T(r, ".//efac:Publication/efbc:NoticePublicationID"); day = T(r, ".//efac:Publication/efbc:PublicationDate")[:10] or T(r, "cbc:IssueDate")[:10]; folder = T(r, "cbc:ContractFolderID")
    if x is None or not B: return
    st["award notices"] += 1; P = {T(p, "cbc:ID"): p for p in x.findall("efac:TenderingParty", N)}; when = {}
    for c in x.findall("efac:SettledContract", N):
        d = (T(c, "cbc:AwardDate") or T(c, "cbc:IssueDate"))[:10]
        for t in c.findall("efac:LotTender", N): when[T(t, "cbc:ID")] = d
    won = {T(t, "cbc:ID") for l in x.findall("efac:LotResult", N) if T(l, "cbc:TenderResultCode") in ("selec-w", "") for t in l.findall("efac:LotTender", N)} & (set(when) or {T(t, "cbc:ID") for t in x.findall("efac:LotTender", N)})   # chosen, and with a contract where contracts are listed
    for t in x.findall("efac:LotTender", N):
        i = T(t, "cbc:ID")
        if i not in won: continue
        p = P.get(T(t, "efac:TenderingParty/cbc:ID")); a = t.find("cac:LegalMonetaryTotal/cbc:PayableAmount", N); v = num(a.text) if a is not None else 0.0; ccy = a.get("currencyID") if a is not None else "EUR"; d = when.get(i) or day
        if not re.match(r"20\d\d-\d\d-\d\d$", d) or d > day: d = day
        M = p.findall("efac:Tenderer", N) if p is not None else []; M.sort(key=lambda m: T(m, "efbc:GroupLeadIndicator").lower() != "true"); first = None
        for k, m in enumerate(M):
            o = O.get(T(m, "cbc:ID"))
            if not o or not o["name"]: st["winner not described"] += 1; continue
            if o["person"]: st["person in his own name left out"] += 1; continue
            first = first or o; st["awards"] += 1; st["with an official number"] += o["known"]; key = (folder or pub, i, o["name"], B[0]["name"])
            W[key] = (B[0]["name"], B[0]["cc"], o["name"], o["id"], o["cc"], v if k == 0 else 0.0, ccy or "EUR", 1, d, day)   # the lead firm carries the sum; a corrected notice takes the place of the first
            if k and first is not o: K[("group", first["name"], o["name"])] = ("group", first["name"], first["id"], first["cc"], o["name"], o["id"], o["cc"], pub, day)
            for u in o["ubo"]:
                nm, nat = U.get(u, ("", []))
                w = nm.casefold().split(); h = len(w) // 2
                if len(nm) > 4 and " " in nm and not is_org(nm) and not re.search(r"\b(gmbh|sarl|s\.? ?r\.? ?[ol]\.?|s\.?a\.?s?|sp\. ?z|spa|a/s|aps|e\.k\.|kg|oy|ab|d\.o\.o)\b", nm.casefold()) and not (len(w) % 2 == 0 and w[:h] == w[h:]) and flat(nm) != flat(o["name"]) and len(set(w) & set(o["name"].casefold().split())) < 3: K[("owner", nm, o["name"])] = ("owner", nm, "", ISO3.get(nat[0], "") if nat else "", o["name"], o["id"], o["cc"], pub, day)
        for s in p.findall("efac:SubContractor", N) if p is not None else []:
            o = O.get(T(s, "cbc:ID"))
            if o and first and o["name"] and not o["person"] and o is not first: K[("under", first["name"], o["name"])] = ("under", first["name"], first["id"], first["cc"], o["name"], o["id"], o["cc"], pub, day)
def read(path, W, K, st):
    with tarfile.open(path) as z:
        for m in z:
            if not m.name.endswith(".xml"): continue
            st["notices"] += 1
            try: notice(z.extractfile(m).read(), st, W, K)
            except ET.ParseError: st["not readable"] += 1
def fetch(u, p): return subprocess.run(["curl", "-sSL", "--fail", "--retry", "6", "--retry-delay", "20", "--max-time", "3000", "-A", UA, "-o", p, u]).returncode == 0
def pack(rows): b = io.StringIO(); csv.writer(b, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar=None, quotechar=None, lineterminator="\n").writerows([[re.sub(r"[\t\r\n]", " ", str(c)) for c in r] for r in rows]); return gzip.compress(b.getvalue().encode(), 9)
def done(ym, W, K, st):
    k = collections.Counter(x[0] for x in K.values()); print(ym, dict(st), "kept", len(W), "links", dict(k), flush=True)
    if TEST: return
    if len(W) < 200 and st["notices"] > 5000: raise SystemExit("too few awards for so many notices: nothing written")
    import store; store.put(f"src/notices/contracts/more/eu-ted-{ym}.tsv.gz", pack(W.values())); store.put(f"src/notices/ted-links/{ym}.tsv.gz", pack(K.values()))
if TEST: W, K, st = {}, {}, collections.Counter(); read(sys.argv[2], W, K, st); done("test", W, K, st); sys.exit(0)
if sys.argv[1] == "now":   # the daily files are numbered through the year; the month's file appears when the month is over
    y, m = time.gmtime()[:2]; import store
    for yy, mm in ((y, m), (y - (m == 1), (m - 2) % 12 + 1)):
        ym = f"{yy}-{mm:02d}"
        if (yy, mm) != (y, m) and fetch(f"https://ted.europa.eu/packages/monthly/{yy}-{mm}", "/tmp/m.tgz"): W, K, st = {}, {}, collections.Counter(); read("/tmp/m.tgz", W, K, st); done(ym, W, K, st); continue
        W, K, st, got = {}, {}, collections.Counter(), 0
        for n in range(1, 261):
            if n / 21.5 < mm - 2.2 or n / 21.5 > mm + .6: continue
            if not fetch(f"https://ted.europa.eu/packages/daily/{yy}{n:05d}", "/tmp/d.tgz"): continue
            with tarfile.open("/tmp/d.tgz") as z: f = next(iter(z)).name
            if not f.startswith(f"{yy}{mm:02d}"): continue
            read("/tmp/d.tgz", W, K, st); got += 1; time.sleep(1)
        print(ym, "daily files", got, flush=True); done(ym, W, K, st) if got else None
else:
    for ym in sys.argv[1:]:
        yy, mm = map(int, ym.split("-"))
        if not fetch(f"https://ted.europa.eu/packages/monthly/{yy}-{mm}", "/tmp/m.tgz"): raise SystemExit(f"{ym}: the file did not come")
        W, K, st = {}, {}, collections.Counter(); read("/tmp/m.tgz", W, K, st); done(ym, W, K, st); os.remove("/tmp/m.tgz")
