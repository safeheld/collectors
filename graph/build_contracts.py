"""Who governments buy from, and who their contractors buy from, from official award data: US federal awards and first-tier subcontracts
(USAspending, 2018 on; subcontracts 2010 on), EU and UK public tenders (TED, 2008 to 2023), Canada, Australia and UK Contracts Finder.
One link per supplier and buyer, with the number of awards, their total and the first and last dates. US recipients are identified by
their federal ID (UEI). Elsewhere a supplier is kept only when its national number or its unique legal name is a known company."""
import collections, csv, gzip, io, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import key
from resolve_us import name as usname
import groups
DAY = time.strftime("%Y-%m-%d"); csv.field_size_limit(1 << 24)
ISO3 = {"USA": "US", "GBR": "GB", "CAN": "CA", "JPN": "JP", "DEU": "DE", "ITA": "IT", "KOR": "KR", "AUS": "AU", "FRA": "FR", "ESP": "ES", "NLD": "NL", "BEL": "BE", "CHE": "CH", "ISR": "IL", "SWE": "SE", "NOR": "NO", "DNK": "DK", "FIN": "FI", "POL": "PL", "TUR": "TR", "IND": "IN", "SGP": "SG", "MEX": "MX", "BRA": "BR", "CHN": "CN", "HKG": "HK", "TWN": "TW", "IRL": "IE", "AUT": "AT", "GRC": "GR", "PRT": "PT", "CZE": "CZ", "ROU": "RO", "ARE": "AE", "SAU": "SA", "ZAF": "ZA", "NZL": "NZ", "PHL": "PH", "THA": "TH", "KWT": "KW", "QAT": "QA", "BHR": "BH", "JOR": "JO", "EGY": "EG", "KEN": "KE", "NGA": "NG", "COL": "CO", "PER": "PE", "CHL": "CL", "ARG": "AR", "LUX": "LU", "EST": "EE", "LVA": "LV", "LTU": "LT", "SVK": "SK", "HUN": "HU", "BGR": "BG", "HRV": "HR", "SVN": "SI", "UKR": "UA", "PRI": "PR"}
ORG = re.compile(r"\b(LLC|INC|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|LP|LLP|PLLC|PC|TRUST|BANK|GMBH|AG|BV|NV|SA|SAS|SRL|SARL|PLC|ASSOCIATION|ASSOCIATES|PARTNERSHIP|PARTNERS|GROUP|UNIVERSITY|COLLEGE|SCHOOL|INSTITUTE|FOUNDATION|CENTER|CENTRE|HOSPITAL|HEALTH|MEDICAL|CITY|COUNTY|STATE|TOWN|DISTRICT|AUTHORITY|DEPARTMENT|SOCIETY|COUNCIL|CHURCH|SERVICES?|SYSTEMS?|SOLUTIONS|TECHNOLOG(Y|IES)|INDUSTRIES|ENTERPRISES?|CONSULTING|CONSTRUCTION|INTERNATIONAL|MANAGEMENT|ENGINEERING|COOPERATIVE|TRIBE|NATION|FUND|LABORATOR(Y|IES)|PRODUCTS|SUPPLY|ELECTRIC|ENERGY|AVIATION|LOGISTICS|SECURITY|DESIGN|MARINE|FARMS?|RANCH|HOTEL|INN|SUITES)\b")
def rd(o, head=None):
    d = store.get(o)
    return csv.reader(io.StringIO(gzip.decompress(d).decode("utf-8", "ignore")), delimiter="\t", quoting=csv.QUOTE_NONE) if d else iter(())
def f(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0
def add(d, k, v, n, a, b):   # total, awards, first date, last date
    o = d.get(k)
    if o is None: d[k] = [v, n, a, b]
    else: o[0] += v; o[1] += n; o[2] = min(o[2] or a, a or o[2]); o[3] = max(o[3] or b, b or o[3])
def dmy(x):
    m = re.match(r"(\d\d)/(\d\d)/(\d\d)$", x or ""); return f"20{m.group(3)}-{m.group(2)}-{m.group(1)}" if m and m.group(2) <= "12" else None
def national(c, n):   # the register's own identifier, written the way the register writes it
    n = re.sub(r"[^A-Z0-9]", "", (n or "").upper()); n = n[2:] if n[:2] == c and len(n) > 6 else n
    if not n: return None
    if c == "FR" and re.match(r"\d{14}$", n): return "FR-SIREN:" + n[:9]
    if c == "FR" and re.match(r"\d{11}$", n): return "FR-SIREN:" + n[2:]
    if c == "FR" and re.match(r"\d{9}$", n): return "FR-SIREN:" + n
    if c in ("GB", "UK") and re.match(r"(\d{6,8}|(SC|NI|OC)\d{6})$", n): return "GB-CH:" + n.zfill(8)
    if c in ("SK", "CZ") and re.match(r"\d{6,8}$", n): return f"{c}-ICO:" + n.zfill(8)
    if c == "NO" and re.match(r"\d{9}", n): return "NO-ORG:" + n[:9]
    if c == "FI" and re.match(r"\d{7,8}$", n): n = n.zfill(8); return f"FI-YTUNNUS:{n[:7]}-{n[7]}"
    if c == "SE" and re.match(r"(16)?\d{10}$", n): return "SE-ORGNR:" + n[-10:]
    if c == "EE" and re.match(r"\d{8}$", n): return "EE-REG:" + n
    if c == "LV" and re.match(r"\d{11}$", n): return "LV-REG:" + n
    if c == "CH" and re.match(r"(CHE)?\d{9}$", n): return "CH-UID:CHE" + n[-9:]
    if c == "IE" and re.match(r"\d{5,6}$", n): return "IE-CRO:" + n
    if c == "AU" and re.match(r"\d{11}$", n): return "AU-ABN:" + n
    return None
WI, WN, WU = set(), set(), set()
BUILDS = ("uk-v1", "fr-v1", "ee-v1", "no-v1", "fi-v1", "lv-v1", "cz-v1", "se-v1", "ch-v1", "sk-v1", "au-v1", "ca-v1", "jp-v1", "es-v1", "ww-v1", "ro-v1", "co-v1", "sec-v1")
def scan(t):
    b, i = t; out = []; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"kind":"company"' not in line or '"unresolved"' in line: continue
        e = json.loads(line); gl = (e.get("ev") or {}).get("src") in ("gleif", "us-sec-edgar"); c = str(e.get("country") or "")[:2].upper()
        for x in e.get("ids") or ():
            if x in WI: out.append(("I", x, e["bid"]))
        if c == "US":
            u = usname(e.get("name"))
            if u in WU: out.append(("U", u, e["bid"]))
        else:
            for nm in {e.get("name"), e.get("name_en")} - {None}:
                k = key(c, nm)
                if k and k in WN: out.append(("L" if gl else "R", k, e["bid"]))
    return out
def main():
    st = collections.Counter(); us, sub, par, uei = {}, {}, {}, {}
    for y in range(2018, 2027):
        for x in rd(f"src/notices/contracts/us/usasp-{y}.tsv.gz"):
            if len(x) < 12 or not re.match(r"[A-Z0-9]{12}$", x[2]): continue
            if x[2] not in uei or x[11] > uei[x[2]][2]: uei[x[2]] = (x[1], ISO3.get(x[7], None), x[11])
            if x[3] and x[3] != x[2] and re.match(r"[A-Z0-9]{12}$", x[3]): par[x[2]] = (x[3], x[4], x[11])
            add(us, (x[2], x[5], "contract" if x[0] == "contracts" else "grant"), f(x[8]), int(f(x[9])), x[10], x[11])
    h = None
    for x in rd("src/notices/contracts/us/subawards.tsv.gz"):
        if h is None: h = x; continue
        if len(x) < 9 or not re.match(r"[A-Z0-9]{12}$", x[1]) or not re.match(r"[A-Z0-9]{12}$", x[3]) or x[1] == x[3]: continue
        for u, nm, c in ((x[1], x[0], "US"), (x[3], x[2], ISO3.get(x[6]))):
            if u not in uei: uei[u] = (nm, c, "")
        if x[5] and x[5] != x[3] and x[3] not in par: par[x[3]] = (x[5], x[4], x[8])
        add(sub, (x[1], x[3]), f(x[7]), 1, x[8], x[8])
    for u, (p, nm, _) in list(par.items()):
        if p not in uei and nm: uei[p] = (nm, None, "")
    person = {u for u, (nm, _, _) in uei.items() if not ORG.search(" ".join(norm(nm))) and len(norm(nm)) in (2, 3) and "," in nm}   # "SMITH, JOHN"
    print("US recipients", len(uei), "agency pairs", len(us), "subcontract pairs", len(sub), "parents", len(par), "people left out", len(person), flush=True)
    W1 = {}   # (supplier country, national id or None, name key, buyer country, buyer, source, currency) -> totals
    def put(c, sid, nm, bc, buyer, src, ccy, v, n, a, b):
        c = {"UK": "GB", "EL": "GR"}.get(c, c); i = national(c, sid); k = key(c, nm)
        if not i and not k: return
        add(W1, (c, i, k, {"UK": "GB", "EL": "GR"}.get(bc, bc), " ".join(buyer.split())[:140], src, ccy), v, n, a, b)
    for y in range(2008, 2024):
        n = 0
        for x in rd(f"src/notices/contracts/ted/{y}.tsv.gz"):
            if len(x) < 11: continue
            n += 1; put(x[4][:2], x[5], x[3], x[1][:2], x[0], "eu-ted", "EUR", f(x[6]), int(f(x[7]) or 1), dmy(x[9]) or dmy(x[8]), dmy(x[8]))
        print("ted", y, n, len(W1), flush=True)
    for x in rd("src/notices/contracts/ca/contracts.tsv.gz"):
        if len(x) >= 7: put(x[6][:2] or "CA", None, x[0], "CA", x[1].split(" | ")[0], "ca-open-contracts", "CAD", f(x[3]), int(f(x[2]) or 1), x[4], x[5])
    for y in range(2013, 2027):
        for x in rd(f"src/notices/contracts/au/{y}.tsv.gz"):
            if len(x) >= 7: put("AU", x[1], x[0], "AU", x[2], "au-austender", "AUD", f(x[4]), int(f(x[3]) or 1), x[5], x[6])
    for y in range(2022, 2027):
        for x in rd(f"src/notices/contracts/gb/{y}.tsv.gz"):
            if len(x) >= 7: put("GB", x[1], x[0], "GB", x[2], "gb-contracts-finder", "GBP", f(x[4]), int(f(x[3]) or 1), x[5], x[6])
    WI.update(k[1] for k in W1 if k[1]); WN.update(k[2] for k in W1 if k[2])
    WN.update(k for nm, c, _ in uei.values() if c and c != "US" for k in [key(c, nm)] if k); WU.update(usname(nm) for nm, c, _ in uei.values() if c in ("US", None))
    print("pairs", len(W1), "numbers", len(WI), "names", len(WN), "US names", len(WU), flush=True)
    canon = groups.load(skip=("contracts-v1",)); lead = lambda b: canon.get(b, b); I, R, L, U = {}, {}, {}, {}
    with get_context("fork").Pool(4, maxtasksperchild=64) as pool:
        for res in pool.imap_unordered(scan, [(b, i) for b in BUILDS for i in range(NS)], chunksize=4):
            for t, k, b in res:
                if t == "I": I[k] = b
                else:
                    d = {"R": R, "L": L, "U": U}[t]; b = lead(b); d[k] = None if k in d and d[k] != b else b
    print("known numbers", len(I), "names", len(R), len(L), "US", len(U), flush=True)
    W = Writer("contracts-v1", ["entities", "ids", "links"]); gov = set(); agg = {}
    def body(c, nm):
        b = company_bid("GOV-BODY", f"{c}|{' '.join(norm(nm)) or nm}")
        if b not in gov: gov.add(b); W.put("entities", b, {"bid": b, "kind": "government_body", "name": nm, "country": c, "ev": {"src": "public-contract-awards", "seen": DAY}})
        return b
    for (c, i, k, bc, buyer, src, ccy), v in W1.items():
        t = I.get(i) if i else None; m = "registration_number"
        if not t and k: t = R[k] if k in R else L.get(k); m = "country+exact_legal_name_unique"
        if not t: st[src + "_no_match"] += 1; continue
        st[f"{src}_{m}"] += 1; add(agg, (t, bc, buyer, src, ccy, m), *v)
    URL = {"eu-ted": "https://ted.europa.eu", "ca-open-contracts": "https://search.open.canada.ca/contracts/", "au-austender": "https://www.tenders.gov.au", "gb-contracts-finder": "https://www.contractsfinder.service.gov.uk"}
    # a public buyer has up to hundreds of thousands of suppliers: that link is kept with the supplier only
    def both(l): W.put("links", l["from"], l); W.put("links", l["to"], l)
    for (t, bc, buyer, src, ccy, m), v in agg.items():
        W.put("links", t, {"from": t, "to": body(bc, buyer), "type": "government_contract", "status": "awarded", "value": round(v[0]) or None, "currency": ccy, "awards": v[1], "from_date": v[2], "to_date": v[3], "basis": "source_states" if m == "registration_number" else "buckingham_infers", "conf": 1.0 if m == "registration_number" else 0.8, "method": m, "ev": {"src": src, "url": URL[src], "seen": DAY}})
    # US recipients: one record per federal ID, joined to a listed company or LEI holder of the same full name when that name is unique
    B = lambda u: company_bid("US-UEI", u); used = {u for k in us for u in k[:1]} | {u for k in sub for u in k}; used |= {par[u][0] for u in used if u in par}
    for u in (used & uei.keys()) - person:
        nm, c, _ = uei[u]; b = B(u); W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "name": nm, "ids": ["US-UEI:" + u], "country": c or None, "ev": {"src": "us-usaspending", "seen": DAY, "url": f"https://www.usaspending.gov/search/?hash=&keyword={u}"}}.items() if v}); W.put("ids", b, {"id": "US-UEI:" + u, "bid": b, "method": "official_id"}); st["us_recipients"] += 1
        t = U.get(usname(nm)) if c in ("US", None) else None
        if c and c != "US": k = key(c, nm); t = R[k] if k in R else L.get(k)
        if t: both({"from": b, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.8, "method": "country+exact_legal_name_unique", "ev": {"src": "buckingham-resolver", "seen": DAY}}); st["us_recipients_joined"] += 1
        p = par.get(u)
        if p and p[0] != u and p[0] in uei and p[0] not in person: both({"from": B(p[0]), "to": b, "type": "parent_of", "status": "active", "as_of": p[2] or None, "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {"src": "us-usaspending", "seen": DAY}}); st["us_parents"] += 1
    for (u, ag, kind), v in us.items():
        if u in person or not ag: continue
        W.put("links", B(u), {"from": B(u), "to": body("US", ag), "type": "government_contract", "class": kind, "status": "awarded", "value": round(v[0]) or None, "currency": "USD", "awards": v[1], "from_date": v[2], "to_date": v[3], "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {"src": "us-usaspending", "url": "https://www.usaspending.gov", "seen": DAY}}); st["us_" + kind] += 1
    for (p, s), v in sub.items():
        if p in person or s in person: continue
        both({"from": B(p), "to": B(s), "type": "buys_from", "class": "government_subcontract", "status": "awarded", "value": round(v[0]) or None, "currency": "USD", "awards": v[1], "from_date": v[2], "to_date": v[3], "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {"src": "us-usaspending", "url": "https://www.usaspending.gov", "seen": DAY}}); st["us_subcontracts"] += 1
    st["government_bodies"] = len(gov); print("contracts", dict(st), flush=True); W.close(dict(st))
if __name__ == "__main__": main()
