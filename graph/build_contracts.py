"""Who governments buy from, and who their contractors buy from, from official award data: US federal awards and first-tier subcontracts
(USAspending, 2018 on; subcontracts 2010 on), EU and UK public tenders (TED, 2008 to 2023), Canada, Australia and UK Contracts Finder.
One link per supplier and buyer, with the number of awards, their total and the first and last dates. US recipients are identified by
their federal ID (UEI). Elsewhere a supplier is placed on a known company by its national number or its unique legal name; a firm that no register we hold knows is kept
as the award names it, with its official number where the notice gives one (many countries publish no register: Austria, Italy, the Netherlands, Belgium, Portugal). People who won in their own name are left out."""
import collections, csv, gzip, io, json, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import abroad
from legalname import Names, legal, script_key, stems, wanted, winners
from foreign import national, bid as foreign_bid
from firmname import firm
from resolve_us import name as usname
import groups
DAY = (store.stored("src/notices/contracts/") if __name__ == "__main__" else None) or time.strftime("%Y-%m-%d"); csv.field_size_limit(1 << 24)
ISO3 = {"USA": "US", "GBR": "GB", "CAN": "CA", "JPN": "JP", "DEU": "DE", "ITA": "IT", "KOR": "KR", "AUS": "AU", "FRA": "FR", "ESP": "ES", "NLD": "NL", "BEL": "BE", "CHE": "CH", "ISR": "IL", "SWE": "SE", "NOR": "NO", "DNK": "DK", "FIN": "FI", "POL": "PL", "TUR": "TR", "IND": "IN", "SGP": "SG", "MEX": "MX", "BRA": "BR", "CHN": "CN", "HKG": "HK", "TWN": "TW", "IRL": "IE", "AUT": "AT", "GRC": "GR", "PRT": "PT", "CZE": "CZ", "ROU": "RO", "ARE": "AE", "SAU": "SA", "ZAF": "ZA", "NZL": "NZ", "PHL": "PH", "THA": "TH", "KWT": "KW", "QAT": "QA", "BHR": "BH", "JOR": "JO", "EGY": "EG", "KEN": "KE", "NGA": "NG", "COL": "CO", "PER": "PE", "CHL": "CL", "ARG": "AR", "LUX": "LU", "EST": "EE", "LVA": "LV", "LTU": "LT", "SVK": "SK", "HUN": "HU", "BGR": "BG", "HRV": "HR", "SVN": "SI", "UKR": "UA", "PRI": "PR"}
ORG = re.compile(r"\b(LLC|INC|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|LP|LLP|PLLC|PC|TRUST|BANK|GMBH|AG|BV|NV|SA|SAS|SRL|SARL|PLC|ASSOCIATION|ASSOCIATES|PARTNERSHIP|PARTNERS|GROUP|UNIVERSITY|COLLEGE|SCHOOL|INSTITUTE|FOUNDATION|CENTER|CENTRE|HOSPITAL|HEALTH|MEDICAL|CITY|COUNTY|STATE|TOWN|DISTRICT|AUTHORITY|DEPARTMENT|SOCIETY|COUNCIL|CHURCH|SERVICES?|SYSTEMS?|SOLUTIONS|TECHNOLOG(Y|IES)|INDUSTRIES|ENTERPRISES?|CONSULTING|CONSTRUCTION|INTERNATIONAL|MANAGEMENT|ENGINEERING|COOPERATIVE|TRIBE|NATION|FUND|LABORATOR(Y|IES)|PRODUCTS|SUPPLY|ELECTRIC|ENERGY|AVIATION|LOGISTICS|SECURITY|DESIGN|MARINE|FARMS?|RANCH|HOTEL|INN|SUITES)\b")
TITLE = re.compile(r"\b(ing|mgr|judr|mudr|mddr|mvdr|rndr|phdr|paeddr|thdr|bc|bca|doc|prof|dr|dipl|ing\. ?arch|akad|arch|mr|mrs|ms|ph\.? ?d|mba|csc|drsc|llm|msc|dis|h\. ?c)\b\.?", re.I)
def owner_name(o):   # without titles; a name written twice is one name
    w = " ".join(TITLE.sub(" ", o.replace(",", " ")).replace(" . ", " ").split()).strip(" .-"); h = w.split(); n = len(h) // 2; return " ".join(h[:n]) if n and len(h) % 2 == 0 and [x.upper() for x in h[:n]] == [x.upper() for x in h[n:]] else w
BADNAME = re.compile(r"&|\+|\b(comune|commune|s\.? ?p\.? ?a|ingenieure?|architekt\w*|bau|group|gruppe|service|sdis|mairie|ville)\b|"
                     r"\d|\b(n/?a|not applicable|none|unknown|unbekannt|keine?r?|nicht|entf[aä]llt|siehe|see|divers|various|streubesitz|publi[ck]|state|stadt|land|gemeinde|test|xxx|private?|confidential|vertraulich|anonym|inhaber|gesellschafter|gesch[aä]ftsf[uü]hrer|owner|soci[oé]t?|famil(y|ie|le)|erbengemeinschaft|et al|u\.? ?a\.?)\b|[?*@/;:]", re.I)   # what stands in the place of an owner's name when nobody is named
def official(c, sid):   # the company number of a country whose register we do not hold, in the one form it is known by there; numbers that people carry too are left out
    n = re.sub(r"[^A-Z0-9]", "", str(sid or "").upper()); m = n[2:] if n[:2] == {"GR": "EL"}.get(c, c) and len(n) > 8 else n
    for q, rx, t in (("IT", r"\d{11}", "IT-CF"), ("ES", r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]", "ES-NIF"), ("PT", r"[5689]\d{8}", "PT-NIF"), ("NL", r"\d{8}", "NL-KVK"), ("BE", r"[01]\d{9}", "BE-KBO"), ("AT", r"\d{5,6}[A-Z]", "AT-FN"), ("LT", r"\d{9}", "LT-REG"), ("LU", r"B\d{3,6}", "LU-RCS"), ("HR", r"\d{11}", "HR-OIB"), ("GR", r"[0189]\d{8}", "GR-AFM")):
        if c == q and re.fullmatch(rx, m): return f"{t}:{m.lstrip('0') if c == 'AT' else m}"   # an Austrian number is written with and without noughts in front
    if c == "HU" and re.fullmatch(r"\d{8}(\d{3})?", m): return "HU-TAX:" + m[:8]
    if c == "BE" and re.fullmatch(r"[4-9]\d{8}", m): return "BE-KBO:0" + m
    return None
def rd(o, head=None):
    d = store.get(o)
    return csv.reader(io.StringIO(gzip.decompress(d).decode("utf-8", "ignore")), delimiter="\t", quoting=csv.QUOTE_NONE) if d else iter(())
def f(x):
    try: v = float(x); return v if abs(v) < 1e13 else 0.0
    except (TypeError, ValueError): return 0.0
def add(d, k, v, n, a, b):   # total, awards, first date, last date
    o = d.get(k)
    if o is None: d[k] = [v, n, a, b]
    else: o[0] += v; o[1] += n; o[2] = min(x for x in (o[2], a) if x) if o[2] or a else None; o[3] = max(x for x in (o[3], b) if x) if o[3] or b else None
def cc2(x):
    x = (x or "").strip()
    if len(x) == 2: return x.upper()
    try:
        import pycountry
        return ISO3.get(x.upper()) or getattr(pycountry.countries.get(alpha_3=x.upper()), "alpha_2", "") or (pycountry.countries.lookup(x).alpha_2 if len(x) > 3 else "")
    except (LookupError, ImportError): return ""
def dmy(x):
    m = re.match(r"(\d\d)/(\d\d)/(\d\d)$", x or ""); return f"20{m.group(3)}-{m.group(2)}-{m.group(1)}" if m and m.group(2) <= "12" else None
WI, WN, WU = set(), set(), set()
BUILDS = ("uk-v1", "fr-v1", "ee-v1", "no-v1", "fi-v1", "lv-v1", "cz-v1", "se-v1", "ch-v1", "sk-v1", "au-v1", "ca-v1", "jp-v1", "es-v1", "ww-v1", "ro-v1", "co-v1", "pl-v1", "cysi-v1", "de-v1", "ua-v1", "ecmd-v1", "do-v1", "mn-v1", "hk-v1", "dk-v1", "sec-v1")
def key(c, n):   # one supplier: country, name and legal form
    x = script_key(c, n)
    if x: return x
    k, f = legal(c, n); return f"{c}|{k}|{f or ''}" if c and k and len(k) >= 4 else None
NUMBER = re.compile(r"\b(?:company|co|reg(?:istration|istered)?)\.?\s*(?:no|nr|number|reg(?:istration)?\s*no)?\.?\s*:?\s*((?:SC|NI|OC|SO|R)?\d{6,8})\b", re.I)   # "Cosalt International Limited (Company No: 00553893)"
def scan(t):
    b, i = t; out = []; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"kind":"company"' not in line or '"unresolved"' in line: continue
        e = json.loads(line); gl = (e.get("ev") or {}).get("src") in ("gleif", "us-sec-edgar"); c = str(e.get("country") or "")[:2].upper()
        if c == "DE" and str(e.get("status")).startswith("Removed"): continue   # moved to another court: the live record holds the name
        for x in e.get("ids") or ():
            if x in WI: out.append(("I", x, e["bid"]))
        if abroad(e) == 1: continue
        if c == "US":
            u = usname(e.get("name"))
            if u in WU: out.append(("U", u, e["bid"]))
        else:
            for nm in {e.get("name"), e.get("name_en")} - {None}:
                out += [("L" if gl else "R", (k, f), e["bid"]) for k, f in stems(c, nm) if k in WN]
    return out
def main():
    st = collections.Counter(); us, sub, par, uei, own = {}, {}, {}, {}, {}
    for y in range(2018, 2028):
        for x in rd(f"src/notices/contracts/us/usasp-{y}.tsv.gz"):
            if len(x) < 12 or not re.match(r"[A-Z0-9]{12}$", x[2]): continue
            if x[2] not in uei or x[11] > uei[x[2]][2]: uei[x[2]] = (x[1], ISO3.get(x[7], None), x[11])
            if x[3] and x[3] != x[2] and re.match(r"[A-Z0-9]{12}$", x[3]): par[x[2]] = (x[3], x[4], x[11])
            elif x[3] == x[2] and x[11] > own.get(x[2], ""): own[x[2]] = x[11]   # it names itself as the top: no company above it was reported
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
    NM = {}   # how the newest award writes the name
    W1 = {}   # (supplier country, national id or None, name key, buyer country, buyer, source, currency) -> totals
    def put(c, sid, nm, bc, buyer, src, ccy, v, n, a, b):
        P = winners(nm)
        if len(P) > 1:   # an award to several firms at once: each is a supplier. The notice gives one sum for all of them, so no sum is put against any one of them
            S = winners(sid); st["awards_to_several_firms_at_once"] += 1
            for x, p in enumerate(P[:12]): put(c, S[x] if len(S) == len(P) else None, p, bc, buyer, src, ccy, 0.0, n, a, b)
            return
        c = {"UK": "GB", "EL": "GR"}.get(c, c)
        if c == "GB" and not sid and (m := NUMBER.search(nm)): sid = m.group(1).upper().zfill(8)
        i = national(c, sid) or official(c, sid); k = key(c, nm)
        if not i and not k: return
        NM[(c, i, k)] = nm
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
    for o, _ in store.ls("src/notices/contracts/more/"):   # contracts/more.py: buyer, country, supplier, number, country, value, currency, awards, first, last
        n, s = 0, re.sub(r"-\d{4}(-\d\d)?$", "", o.split("/")[-1].split(".")[0])
        for x in rd(o):
            if len(x) >= 10: n += 1; put(cc2(x[4]), x[3], x[2], cc2(x[1]), x[0], s, x[6] or "EUR", f(x[5]), int(f(x[7]) or 1), x[8] or None, x[9] or None)
        print("more", o.split("/")[-1], n, len(W1), flush=True)
    UBO = {}   # contracts/ted_ubo.py: the owner of a winner, as the award notice itself states it. Newest notice per company and owner
    for o, _ in store.ls("src/notices/ted_ubo/"):
        for x in gzip.decompress(store.get(o)).decode().split("\n"):
            if not x: continue
            x = json.loads(x); c = {"UK": "GB", "EL": "GR"}.get(cc2(x.get("c")), cc2(x.get("c"))); i = national(c, x.get("no")) or official(c, x.get("no")); k = key(c, x["n"]); who = owner_name(x["o"])
            if not (i or k) or BADNAME.search(who) or not 2 <= len(who.split()) <= 6 or firm(who) or c != "CZ" and set(norm(who)) <= set(norm(x["n"])) or ORG.search(" ".join(norm(who))) or " ".join(norm(who)) == " ".join(norm(x["n"])): st["owners_in_awards_left_out_(no_name_of_a_person)"] += 1; continue
            q = (c, i, k, " ".join(sorted(norm(who)))); NM.setdefault((c, i, k), x["n"])
            if q not in UBO or (x.get("d") or "") > (UBO[q][2] or ""): UBO[q] = (who.title() if who.isupper() or who.islower() else who, cc2(x.get("nat")) or None, x.get("d"), x.get("num"))
    print("owners stated in European awards", len(UBO), flush=True)
    WI.update(k[1] for k in W1 if k[1]); WI.update(k[1] for k in UBO if k[1]); WN.update(w[0] for t, nm in NM.items() for w in wanted(t[0], nm))
    WN.update(w[0] for nm, c, _ in uei.values() if c and c != "US" for w in wanted(c, nm)); WU.update(usname(nm) for nm, c, _ in uei.values() if c in ("US", None))
    print("pairs", len(W1), "numbers", len(WI), "names", len(WN), "US names", len(WU), flush=True)
    canon = groups.load(skip=("contracts-v1",)); lead = lambda b: canon.get(b, b); I, R, L, U = {}, Names(), Names(), {}
    with get_context("fork").Pool(4, maxtasksperchild=64) as pool:
        for res in pool.imap_unordered(scan, [(b, i) for b in BUILDS for i in range(NS)], chunksize=4):
            for t, k, b in res:
                if t == "I": I[k] = b
                elif t == "U": b = lead(b); U[k] = None if k in U and U[k] != b else b
                else: (R if t == "R" else L).load(*k, lead(b))
    print("known numbers", len(I), "names", len(R.d), len(L.d), "US", len(U), flush=True)
    def named(c, nm):   # the one registered company of this name and form: a national register first, then a global company ID
        h = R.find(c, nm)
        if h is None: h = L.find(c, nm)
        if h: st["found by " + h[1]] += 1
        return h[0] if h else None
    W = Writer("contracts-v1", ["entities", "ids", "links"]); gov = set(); agg = {}
    def body(c, nm):
        b = company_bid("GOV-BODY", f"{c}|{' '.join(norm(nm)) or nm}")
        if b not in gov: gov.add(b); W.put("entities", b, {"bid": b, "kind": "government_body", "name": nm, "country": c, "ev": {"src": "public-contract-awards", "seen": DAY}})
        return b
    ONLY, NEW, BYN, made = {}, {}, {}, set()   # a name that always comes with the same number carries it where a notice leaves the number out
    for (c, i, k) in NM:
        if i and k: ONLY[(c, k)] = i if ONLY.get((c, k), i) == i else ""
    def owners_of_winners():
        done = set()
        for (c, i, k, w), (who, nat, d, num) in UBO.items():
            t = (I.get(i) if i else None) or named(c, NM[(c, i, k)])
            if not t: t = NEW.get((c, i, k))
            if not t:
                nm = " ".join(NM[(c, i, k)].replace("; ", ", ").split()).strip(' ,"')
                if not c or len(nm) <= 3 or not firm(nm): st["owners_in_awards_whose_company_is_not_a_firm"] += 1; continue
                i2 = i or (ONLY.get((c, k)) or None); t = company_bid(*i2.split(":", 1)) if i2 else foreign_bid(c, None, nm)[0]
                if t not in made: made.add(t); W.put("entities", t, {q: x for q, x in {"bid": t, "kind": "company", "name": nm, "ids": [i2] if i2 else None, "country": c, "identity": None if i2 else "unresolved", "ev": {"src": "public-contract-awards", "seen": DAY}}.items() if x}); i2 and W.put("ids", t, {"id": i2, "bid": t, "method": "official_id"})
                NEW[(c, i, k)] = t
            if (t, w) in done: continue
            done.add((t, w)); p = person_bid(f"EU-TED-LOCAL:{t}|{w}"); st["owners_named_in_European_awards"] += 1; st["owners_named_" + str(c)] += 1
            W.put("entities", p, {q: x for q, x in {"bid": p, "kind": "person", "name": who, "nationality": nat, "method": "unresolved_local", "ev": {"src": "eu-ted-owner", "seen": DAY}}.items() if x})
            both({q: x for q, x in {"from": p, "to": t, "type": "beneficial_owner_of", "role": "Beneficial owner", "status": "active", "as_of": d, "basis": "source_states", "conf": 0.9, "method": "unresolved_local", "ev": {"src": "eu-ted-owner", "seen": DAY, "as_of": d, "url": f"https://ted.europa.eu/en/notice/-/detail/{str(num).lstrip('0')}" if num else "https://ted.europa.eu"}}.items() if x})
        print("owners of winners", len(done), "companies", len({t for t, _ in done}), flush=True)
    for (c, i, k, bc, buyer, src, ccy), v in W1.items():
        t = I.get(i) if i else None; m = "registration_number"
        if not t and k:
            if (c, i, k) not in BYN: BYN[(c, i, k)] = named(c, NM[(c, i, k)])
            t = BYN[(c, i, k)]; m = "country+exact_legal_name_unique"
        if not t:
            t = NEW.get((c, i, k))
            if t is None:
                nm = " ".join(NM[(c, i, k)].replace("; ", ", ").split()).strip(' ,"'); t = False
                if c and len(nm) > 3 and firm(NM[(c, i, k)]):
                    i2 = i or (ONLY.get((c, k)) or None); t = company_bid(*i2.split(":", 1)) if i2 else foreign_bid(c, None, nm)[0]
                    if t not in made: made.add(t); W.put("entities", t, {q: x for q, x in {"bid": t, "kind": "company", "name": nm, "ids": [i2] if i2 else None, "country": c, "identity": None if i2 else "unresolved", "ev": {"src": "public-contract-awards", "seen": DAY}}.items() if x}); st["firms_kept_as_the_award_names_them"] += 1; st["of_them_with_an_official_number"] += bool(i2); i2 and W.put("ids", t, {"id": i2, "bid": t, "method": "official_id"})
                else: st["names_left_out_(a_person_or_several_winners)"] += 1
                NEW[(c, i, k)] = t
            if not t: st[src + "_no_match"] += 1; continue
            m = "official_number_in_the_award" if i or ONLY.get((c, k)) else "as_named_in_the_award"
        st[f"{src}_{m}"] += 1; add(agg, (t, bc, buyer, src, ccy, m), *v)
    URL = {"eu-ted": "https://ted.europa.eu", "ca-open-contracts": "https://search.open.canada.ca/contracts/", "au-austender": "https://www.tenders.gov.au", "gb-contracts-finder": "https://www.contractsfinder.service.gov.uk", "gb-find-a-tender": "https://www.find-tender.service.gov.uk", "co-secop": "https://www.colombiacompra.gov.co/secop-ii"}
    # a public buyer has up to hundreds of thousands of suppliers: that link is kept with the supplier only
    def both(l): W.put("links", l["from"], l); W.put("links", l["to"], l)
    owners_of_winners()
    for (t, bc, buyer, src, ccy, m), v in agg.items():
        W.put("links", t, {"from": t, "to": body(bc, buyer), "type": "government_contract", "status": "awarded", "value": round(v[0]) or None, "currency": ccy, "awards": v[1], "from_date": v[2], "to_date": v[3], "basis": "buckingham_infers" if m == "country+exact_legal_name_unique" else "source_states", "conf": {"registration_number": 1.0, "official_number_in_the_award": 1.0, "as_named_in_the_award": 0.7}.get(m, 0.8), "method": m, "ev": {"src": src, "url": URL[src], "seen": DAY}})
    # US recipients: one record per federal ID, joined to a listed company or LEI holder of the same full name when that name is unique
    B = lambda u: company_bid("US-UEI", u); used = {u for k in us for u in k[:1]} | {u for k in sub for u in k}; used |= {par[u][0] for u in used if u in par}
    J = {}   # a large contractor has one federal ID per site: its awards are added up on the one company they belong to
    for u in (used & uei.keys()) - person:
        nm, c, _ = uei[u]; b = B(u); W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "name": nm, "ids": ["US-UEI:" + u], "country": c or None, "ev": {"src": "us-usaspending", "seen": DAY, "url": f"https://www.usaspending.gov/search/?hash=&keyword={u}"}}.items() if v}); alone = own.get(u, "") > (par[u][2] if u in par else ""); st["us_recipients_naming_no_parent"] += alone
        if alone: W.put("links", b, {"from": b, "to": b, "type": "event", "event": "no_parent_reported", "from_date": own[u][:10], "status": "recorded", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {"src": "us-usaspending", "seen": DAY, "url": f"https://www.usaspending.gov/search/?hash=&keyword={u}"}})
        W.put("ids", b, {"id": "US-UEI:" + u, "bid": b, "method": "official_id"}); st["us_recipients"] += 1
        t = U.get(usname(nm)) if c in ("US", None) else None
        if c and c != "US": t = named(c, nm)
        if t: J[u] = t
        if t: both({"from": b, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.8, "method": "country+exact_legal_name_unique", "ev": {"src": "buckingham-resolver", "seen": DAY}}); st["us_recipients_joined"] += 1
        p = par.get(u)
        if p and p[0] != u and p[0] in uei and p[0] not in person: both({"from": B(p[0]), "to": b, "type": "parent_of", "status": "active", "as_of": p[2] or None, "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {"src": "us-usaspending", "seen": DAY}}); st["us_parents"] += 1
    us2, sub2 = {}, {}
    for (u, ag, kind), v in us.items():
        if u not in person and u in uei and ag: add(us2, (J.get(u) or B(u), ag, kind, u in J), *v)
    for (b, ag, kind, inf), v in us2.items():
        W.put("links", b, {"from": b, "to": body("US", ag), "type": "government_contract", "class": kind, "status": "awarded", "value": round(v[0]) or None, "currency": "USD", "awards": v[1], "from_date": v[2], "to_date": v[3], "basis": "buckingham_infers" if inf else "source_states", "conf": 0.85 if inf else 1.0, "method": "country+exact_legal_name_unique" if inf else "official_id", "ev": {"src": "us-usaspending", "url": "https://www.usaspending.gov", "seen": DAY}}); st["us_" + kind] += 1
    for (p, s), v in sub.items():
        if p in person or s in person or p not in uei or s not in uei: continue
        a, c = J.get(p) or B(p), J.get(s) or B(s)
        if a != c: add(sub2, (a, c, p in J or s in J), *v)
    for (a, c, inf), v in sub2.items():
        both({"from": a, "to": c, "type": "buys_from", "class": "government_subcontract", "status": "awarded", "value": round(v[0]) or None, "currency": "USD", "awards": v[1], "from_date": v[2], "to_date": v[3], "basis": "buckingham_infers" if inf else "source_states", "conf": 0.85 if inf else 1.0, "method": "country+exact_legal_name_unique" if inf else "official_id", "ev": {"src": "us-usaspending", "url": "https://www.usaspending.gov", "seen": DAY}}); st["us_subcontracts"] += 1
    st["government_bodies"] = len(gov); print("contracts", dict(st), flush=True); W.close(dict(st))
if __name__ == "__main__": main()
