"""US-listed and SEC-reporting companies into the graph: listing, sector and state of incorporation (SEC submissions), annual accounts
(SEC company facts) and the subsidiaries each company lists in its annual report (Exhibit 21 / Exhibit 8). US public domain.
A filer or subsidiary joins an existing record only on its full legal name plus the state or country it was formed in, or its ZIP
code; an ambiguous name stays its own record. Prints counts only."""
import collections, gzip, json, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_us import name as usname, state as usstate, DEAD, CODES
from fin import link as accounts_link
import groups
DAY = (store.stored("src/fin/us/latest.jl.gz") if __name__ == "__main__" else None) or time.strftime("%Y-%m-%d")   # the day the filings were read, not the day this runs
CTRY = {"UNITED KINGDOM": "GB", "ENGLAND": "GB", "ENGLAND AND WALES": "GB", "UK": "GB", "U K": "GB", "SCOTLAND": "GB", "GREAT BRITAIN": "GB", "IRELAND": "IE", "FRANCE": "FR", "GERMANY": "DE", "NETHERLANDS": "NL", "THE NETHERLANDS": "NL", "LUXEMBOURG": "LU", "BELGIUM": "BE", "SPAIN": "ES", "ITALY": "IT", "PORTUGAL": "PT", "AUSTRIA": "AT", "SWITZERLAND": "CH", "SWEDEN": "SE", "NORWAY": "NO", "DENMARK": "DK", "FINLAND": "FI", "POLAND": "PL", "CZECH REPUBLIC": "CZ", "CZECHIA": "CZ", "SLOVAKIA": "SK", "HUNGARY": "HU", "ROMANIA": "RO", "GREECE": "GR", "TURKEY": "TR", "ISRAEL": "IL", "CANADA": "CA", "ONTARIO": "CA", "BRITISH COLUMBIA": "CA", "ALBERTA": "CA", "QUEBEC": "CA", "MEXICO": "MX", "BRAZIL": "BR", "ARGENTINA": "AR", "CHILE": "CL", "COLOMBIA": "CO", "PERU": "PE", "CHINA": "CN", "PRC": "CN", "PEOPLE S REPUBLIC OF CHINA": "CN", "HONG KONG": "HK", "TAIWAN": "TW", "JAPAN": "JP", "KOREA": "KR", "SOUTH KOREA": "KR", "KOREA REPUBLIC OF": "KR", "REPUBLIC OF KOREA": "KR", "SINGAPORE": "SG", "MALAYSIA": "MY", "THAILAND": "TH", "VIETNAM": "VN", "PHILIPPINES": "PH", "INDONESIA": "ID", "INDIA": "IN", "AUSTRALIA": "AU", "NEW ZEALAND": "NZ", "SOUTH AFRICA": "ZA", "UNITED ARAB EMIRATES": "AE", "UAE": "AE", "SAUDI ARABIA": "SA", "EGYPT": "EG", "NIGERIA": "NG", "KENYA": "KE", "CAYMAN ISLANDS": "KY", "BERMUDA": "BM", "BRITISH VIRGIN ISLANDS": "VG", "VIRGIN ISLANDS BRITISH": "VG", "BVI": "VG", "JERSEY": "JE", "GUERNSEY": "GG", "ISLE OF MAN": "IM", "GIBRALTAR": "GI", "MALTA": "MT", "CYPRUS": "CY", "MARSHALL ISLANDS": "MH", "PANAMA": "PA", "LIBERIA": "LR", "MAURITIUS": "MU", "BARBADOS": "BB", "BAHAMAS": "BS", "ESTONIA": "EE", "LATVIA": "LV", "LITHUANIA": "LT", "SLOVENIA": "SI", "CROATIA": "HR", "BULGARIA": "BG", "SERBIA": "RS", "UKRAINE": "UA", "RUSSIA": "RU", "ICELAND": "IS", "COSTA RICA": "CR", "URUGUAY": "UY", "PUERTO RICO": "PR"}
def place(x):   # "Delaware, U.S." -> ("US", "DE"); "Ontario, Canada" -> ("CA", None)
    s = " ".join(norm(re.sub(r"\([^)]*\)", " ", x or ""))); s = re.sub(r"^(THE )?(STATE OF|COMMONWEALTH OF|PROVINCE OF|REPUBLIC OF(?! KOREA)|FEDERAL REPUBLIC OF|THE) ", "", s); s = re.sub(r" (U S A?|USA?|UNITED STATES( OF AMERICA)?)$", "", s)
    if s in CTRY and s not in ("GEORGIA",): return CTRY[s], None
    t = usstate(s)
    if t: return "US", t
    for part in reversed([p.strip() for p in (x or "").split(",")]):
        q = " ".join(norm(part))
        if q in CTRY: return CTRY[q], None
        if usstate(q): return "US", usstate(q)
    return None
ABROAD = {"C3": "AU", "C4": "AT", "C9": "BE", "D0": "BM", "D5": "BR", "D8": "VG", "E9": "KY", "F3": "CL", "F4": "CN", "F5": "TW", "F8": "CO", "G7": "DK", "H9": "FI", "I0": "FR", "2M": "DE", "J3": "GR", "K3": "HK", "K7": "IN", "K8": "ID", "L2": "IE", "L3": "IL", "L6": "IT", "M0": "JP", "M5": "KR", "N4": "LU", "N8": "MY", "O5": "MX", "P7": "NL",
          "Q2": "NZ", "Q8": "NO", "R1": "PA", "R5": "PE", "R6": "PH", "R9": "PL", "S1": "PT", "T3": "ZA", "U0": "SG", "U3": "ES", "V7": "SE", "V8": "CH", "W1": "TH", "W8": "TR", "C0": "AE", "X0": "GB", "A1": "CA", "A6": "CA", "A8": "CA", "A0": "CA", "A9": "CA", "A5": "CA", "A2": "CA", "A3": "CA", "A4": "CA", "A7": "CA", "B0": "CA", "C1": "AR", "G4": "CY", "X3": "UY"}   # EDGAR's own codes for places outside the United States
CITY = [("JE", r"\bJE\d \d[A-Z]{2}\b|ST\.? HELIER"), ("GG", r"\bGY\d{1,2} \d[A-Z]{2}\b|ST\.? PETER PORT"), ("IM", r"\bIM\d{1,2} \d[A-Z]{2}\b|DOUGLAS, ISLE"), ("GB", r"\b[A-Z]{1,2}\d[A-Z\d]? \d[A-Z]{2}\b|LONDON|BERKSHIRE|HERTFORDSHIRE|ENGLAND|SCOTLAND|EDINBURGH|UNITED KINGDOM"), ("BM", r"HAMILTON.*\bHM ?\w\w\b|BERMUDA|PEMBROKE"), ("JP", r"JAPAN|TOKYO|KYOTO|OSAKA|NAGOYA|AICHI"), ("KR", r"KOREA|SEOUL|SUNGNAM|SEONGNAM|POHANG"), ("TW", r"TAIWAN|TAIPEI|HSINCHU|KAOHSIUNG"), ("CN", r"CHINA|BEIJING|SHANGHAI|SHENZHEN|JIANGSU|ZHEJIANG|FUJIAN|WUXI|JIAXING|JINHUA|GUANGZHOU|HANGZHOU"), ("HK", r"HONG KONG|SHEUNG|WAN ?CHAI|KOWLOON"), ("MO", r"\bMACAO\b|\bMACAU\b"), ("IN", r"\bINDIA\b|BANGALORE|BENGALURU|CHENNAI|MUMBAI|KARNATAKA|HYDERABAD"), ("PH", r"MAKATI|MANILA|PHILIPPINES"), ("IL", r"ISRAEL|TEL.AVIV|GEDERA|HAIFA|HERZLIYA|PETAH|JERUSALEM|NETANYA"),
        ("CA", r"CANADA|CALGARY|TORONTO|VERDUN|MONTREAL|SASKATOON|VANCOUVER|HALIFAX|OTTAWA|QUEBEC|BURNABY|WINNIPEG|EDMONTON|MISSISSAUGA"), ("MX", r"MEXICO|MONTERREY|BOSQUES DE LAS LOMAS|GUADALAJARA"), ("AR", r"ARGENTINA|BUENOS AIRES"), ("BR", r"BRAZI|BRASIL|RIO DE JANEIRO|SAO PAULO|CURITIBA|CAMACARI|BELO HORIZONTE"), ("CL", r"\bCHILE\b|SANTIAGO"), ("UY", r"MONTEVIDEO"), ("PA", r"\bPANAMA\b"), ("PE", r"\bLIMA\b"), ("CO", r"BOGOTA|MEDELLIN"), ("ZA", r"SOUTH AFRICA|RANDFONTEIN|WELTEVREDEN|JOHANNESBURG|SANDTON"), ("IE", r"DUBLIN|IRELAN|GALWAY|\bCORK\b"), ("CY", r"LIMASSOL|CYPRUS"), ("BE", r"BELGIUM|LEUVEN|LEVUEN|BRUSSELS"),
        ("NL", r"NETHERLANDS|AMSTERDAM|EINDHOVEN|ROTTERDAM"), ("LU", r"LUXEMBOURG"), ("CH", r"SWITZERLAND|ZURICH|GENEVA|BASEL"), ("FR", r"\bFRANCE\b|\bPARIS\b"), ("DE", r"GERMANY|MUNICH|FRANKFURT|BERLIN"), ("ES", r"\bSPAIN\b|MADRID|BARCELONA|BILBAO"), ("IT", r"\bITALY\b|MILAN|\bROME\b"), ("DK", r"DENMARK|COPENHAGEN|BAGSVAERD"), ("SE", r"SWEDEN|STOCKHOLM"), ("NO", r"NORWAY|\bOSLO\b|STAVANGER"), ("FI", r"FINLAND|HELSINKI|ESPOO"), ("GR", r"GREECE|ATHENS|PIRAEUS|MAROUSSI"), ("SG", r"SINGAPORE"), ("AU", r"AUSTRALIA|MELBOURNE|SYDNEY"), ("TR", r"TURKEY|TURKIYE|ISTANBUL"), ("KY", r"GRAND CAYMAN|GEORGE TOWN"), ("MC", r"MONACO"), ("MY", r"MALAYSIA|KUALA LUMPUR"), ("KZ", r"KAZAKHSTAN|ALMATY"), ("ID", r"INDONESIA|JAKARTA|BANDUNG")]
def seat(r):   # some of the largest foreign companies carry no country at all in EDGAR (TSMC, Unilever, Honda): the town in the address tells it. The full name still has to match one company of that country
    t = " ".join(str(r.get(k) or "") for k in ("address", "city", "postcode")).upper(); return next((c for c, x in CITY if re.search(x, t)), None) if not r.get("region") else None
HEAD = re.compile(r"^(name|subsidiar|legal name|entity|company|jurisdiction|state|country|organi[sz]ed|incorporat|percent|ownership|exhibit|ex-|document|\*|\(|note|the following|list of|page|\d+$|100|parent|direct|registrant|domestic|foreign|international|other)", re.I)
ORG = re.compile(r"\b(LLC|L L C|INC|INCORPORATED|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|LP|L P|LLP|TRUST|BANK|GMBH|AG|KG|B ?V|N ?V|S ?A|S ?A ?S|S ?R ?L|S ?A ?R ?L|PLC|PTY|PTE|A ?B|A ?S|OY|S ?P ?A|LTDA|ULC|K ?K|S L|SL|UAB|CV|ASSOCIATION|PARTNERSHIP|HOLDINGS?|GROUP|SCA|EOOD|D O O|DOO|SP Z O O|KFT|BHD|LDA|C V|ASSURANCE|INSURANCE|N A)$")
def subs(text):   # (name, place, percent) for each line or line pair that reads as a subsidiary and where it was formed
    out, L = {}, [x.strip() for x in re.sub("[\u200b\u200c\ufeff\xa0]", " ", text).split("\n") if x.strip()]
    def ok(n): return 4 <= len(n) <= 140 and re.search(r"[A-Za-z]{2}", n) and (ORG.search(" ".join(norm(n))) or not HEAD.search(n)) and not n.endswith(":") and len(n.split()) <= 16
    for i, line in enumerate(L):
        c = [x.strip() for x in line.split("|") if x.strip()]
        if len(c) >= 2:
            p = next(((place(x), j) for j, x in enumerate(c[1:], 1) if len(x) < 45 and place(x)), None)
            if p and ok(c[0]):
                pc = next((float(m.group(1)) for x in c[1:] for m in [re.match(r"(\d{1,3}(?:\.\d+)?) ?%?$", x)] if m and 0 < float(m.group(1)) <= 100 and ("%" in x or float(m.group(1)) == 100)), None)
                out.setdefault(c[0], (p[0], pc))
        elif i and len(line) < 45 and place(line) and not place(L[i - 1]) and ok(L[i - 1]) and "|" not in L[i - 1]: out.setdefault(L[i - 1], (place(line), None))
        elif len(line) < 180:
            m = re.match(r"(.{4,130}?)\s*[(,–-]\s*(?:an?\s+)?([A-Z][A-Za-z .]{3,28}?)\s*(?:corporation|limited liability company|company|limited partnership|partnership)?\)?$", line)
            if m and place(m.group(2)) and ORG.search(" ".join(norm(m.group(1)))): out.setdefault(m.group(1).strip(" ,"), (place(m.group(2)), None))
    return [(re.sub(r"\s*\(?\d?\)?\*+$|\s*\(\d+\)$", "", re.sub(r"^[>*•·\-–\s]+", "", n)).strip(), p, pc) for n, (p, pc) in out.items()]
REG = {"GB": "uk-v1", "FR": "fr-v1", "NO": "no-v1", "FI": "fi-v1", "CZ": "cz-v1", "SE": "se-v1", "CH": "ch-v1", "SK": "sk-v1", "AU": "au-v1", "CA": "ca-v1", "MX": "mx-v1", "ES": "es-v1", "EE": "ee-v1", "LV": "lv-v1", "BR": "br-v1-0", "BR1": "br-v1-1", "BR2": "br-v1-2", "BR3": "br-v1-3", "JP": "jp-v1", "WW": "ww-v1", "CO": "co-v1", "DE": "de-v1"}
FORM = {"PLC", "SA", "SAB", "SABDECV", "DE", "CV", "CORP", "CORPORATION", "CO", "COMPANY", "LTD", "LIMITED", "INC", "INCORPORATED", "AG", "NV", "BV", "SE", "SPA", "ASA", "AB", "AS", "PUBL", "KK", "KABUSHIKI", "KAISHA", "THE", "AND", "Y", "OYJ", "OY", "SAS", "LTDA", "SCA", "ADR", "ADS", "AKTIENGESELLSCHAFT", "AKTIEBOLAGET", "AKTIEBOLAG", "SOCIETE", "ANONYME", "SOCIEDAD", "ANONIMA", "NAAMLOZE", "VENNOOTSCHAP"}
def words(c, n):   # the distinctive words in any order: "Petrobras - Petroleo Brasileiro SA" is "Petroleo Brasileiro S.A. Petrobras"; for the UK a public company stays apart from a private one
    s = re.sub(r"\b([A-Z0-9]) (?=[A-Z0-9]\b)", r"\1", " ".join(norm(n))); w = s.split(); k = sorted({x for x in w if x not in FORM})
    return f"{'PLC ' if c == 'GB' and 'PLC' in w else ''}{' '.join(k)}" if len("".join(k)) >= (2 if c == "GB" and "PLC" in w else 4) else None
from resolve_us import REP
same = lambda n: " ".join(REP.get(w, w) for w in norm(n))   # "Limited" and "Ltd", "Corporation" and "Corp" are one word
NEED = set()   # ("US", name, state) | ("Z", name, zip) | ("N", name) | ("C", country, exact name)
def scan(t):   # US names from the state registers and every country's names from LEI holders and national registers
    b, i = t; out = []; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if not line or '"kind":"company"' not in line or '"unresolved"' in line: continue
        e = json.loads(line); gl = (e.get("ev") or {}).get("src") == "gleif"; c = str(e.get("country") or ""); n = usname(e.get("name"))
        if len(n) < 4: continue
        live = not DEAD.search(str(e.get("status") or ""))
        if c[:2] == "US":
            f = (c[3:] if c[3:] in CODES else None) if gl else usstate(e.get("formed_in")) or None
            z = re.sub(r"\D", "", e.get("postcode") or "")[:5]; r = 0 if gl else 1 if f and f == e.get("region") else 2
            for k in (("US", n, f), ("Z", n, z), ("N", n) if gl else None):
                if k and k in NEED: out.append((k, r, e["bid"], live))
        else:
            if not e.get("ids"): continue   # an owner named in another register, without a register number of its own, is no rival for the name
            k = ("C", c[:2], same(e.get("name")))
            if k in NEED: out.append((k, 0 if not gl else 1, e["bid"], live))
            for nm in {e.get("name"), e.get("name_en")} - {None}:
                k = ("K", c[:2], words(c[:2], nm))
                if k[2] and k in NEED: out.append((k, 0 if not gl else 1, e["bid"], live))
    return out
def joint(S, name):   # several companies of one group can file one report together: its list belongs to the one that filed it (the report's number starts with that company's own number), or to the one that is not itself on the list. PacifiCorp is on Berkshire Hathaway Energy's list; it does not own the others
    G = collections.defaultdict(list); tidy = lambda n: usname(re.sub(r"\s*/[A-Z]{2,3}/?\s*$", "", n or ""))
    for c, (r, _) in S.items(): G["/".join(r["url"].split("/")[-2:])].append(c)
    for L in G.values():
        if len(L) < 2: continue
        first = str(int(re.sub(r"\D", "", S[L[0]][0]["url"].split("/")[-2])[:10] or 0)); on = {usname(n) for n, _, _ in S[L[0]][1]}; own = [first] if first in L else [c for c in L if tidy(name.get(c)) not in on]
        if len(own) == 1:
            for c in L:
                if c != own[0]: S[c] = (S[c][0], [])
    return S
def main():
    rows = [json.loads(x) for x in gzip.decompress(store.get("src/fin/us/latest.jl.gz")).decode().split("\n") if x]; by = {r["id"][8:]: r for r in rows}
    ex = {}
    for x in gzip.decompress(store.get("src/notices/us/ex21.jsonl.gz")).decode().split("\n"):
        if x:
            r = json.loads(x); c = str(int(r["cik"]))
            if c not in ex or r["date"] > ex[c]["date"]: ex[c] = r
    S = joint({c: (r, subs(r["text"])) for c, r in ex.items()}, {c: r["name"] for c, r in by.items()}); st = collections.Counter(filers=len(rows), exhibits=len(S), exhibits_read=sum(1 for _, s in S.values() if s), subsidiaries=sum(len(s) for _, s in S.values()))
    print(dict(st), flush=True)
    clean = lambda n: re.sub(r"\s*/[A-Z]{2,3}/?\s*$", "", (n or "").strip(), flags=re.I).rstrip(" /")
    def cand(n, pl, z=None, single=False, listed=False):
        u = usname(n)
        if pl and pl[0] != "US": return [("C", pl[0], same(n))] + ([("K", pl[0], words(pl[0], n))] if listed and words(pl[0], n) else [])
        return ([("US", u, pl[1])] if pl and pl[1] else []) + ([("Z", u, z[:5])] if z and re.match(r"\d{5}", z) else []) + ([("N", u)] if single else [])
    def filer(r):   # where it was formed, then where it sits: Grab is a Cayman company run from Singapore
        n, listed = clean(r["name"]), bool(r.get("exchanges") or r.get("tickers")); k = cand(n, place(r.get("formed_in")), r.get("postcode"), bool(r.get("exchanges")), listed); a = ABROAD.get(r.get("region")) or seat(r)
        return k + [x for x in cand(n, (a, None), listed=listed) if x not in k] if a else k
    F = {c: filer(r) for c, r in by.items()}
    for ks in F.values(): NEED.update(ks)
    for _, s in S.values():
        for n, p, _ in s: NEED.update(cand(n, p))
    NEED.discard(("US", "", None)); hit = collections.defaultdict(dict); canon = groups.load(skip=("sec-v1",)); lead = lambda b: canon.get(b, b)
    with get_context("fork").Pool(4, maxtasksperchild=32) as pool:
        for res in pool.imap_unordered(scan, [(b, i) for b in ("us-v1", "reg2-v1", *REG.values()) for i in range(NS)], chunksize=4):
            for k, r, b, live in res: x = hit[k]; b = lead(b); x[b] = min(x.get(b, (9, 9)), (0 if live else 1, r))
    def pick(k):   # the one company that fits: a live record beats a dissolved one; two equal claimants give no match
        x = hit.get(k)
        if not x: return None
        best = min(x.values()); w = [b for b, v in x.items() if v == best] if len(x) > 1 and best[0] == 0 and len([1 for v in x.values() if v[0] == 0]) == 1 else list(x) if len(x) == 1 else [b for b, v in x.items() if v[0] == 0]
        return w[0] if len(w) == 1 else None
    METH = {"US": ("us_legal_name+formation_state", 0.93), "Z": ("us_legal_name+zip", 0.9), "N": ("us_legal_name+formation_state", 0.88), "C": ("country+unique_legal_name", 0.9), "K": ("country+unique_legal_name", 0.88)}
    W = Writer("sec-v1", ["entities", "ids", "links"]); seen = set()
    def both(l): W.put("links", l["from"], l); (l["to"] != l["from"] and W.put("links", l["to"], l))
    BID = {}
    for c, r in by.items():
        b = company_bid("SEC-CIK", c); m = k = None
        for k in F[c]:
            m = pick(k)
            if m: break
        BID[c] = m or b; pl = place(r.get("formed_in"))
        W.put("entities", b, {x: v for x, v in {"bid": b, "kind": "company", "name": clean(r["name"]), "ids": [r["id"]], "country": pl[0] if pl else ABROAD.get(r.get("region")) or seat(r) or ("US" if re.match(r"[A-Z]{2}$", r.get("region") or "") else None), "formed_in": pl[1] if pl else None, "region": r.get("region"), "city": r.get("city"), "postcode": r.get("postcode"),
              "address": r.get("address"), "sector": r.get("sector"), "tickers": r.get("tickers"), "exchanges": r.get("exchanges"), "former_names": r.get("former_names"), "status": "Reporting to the SEC" if (r.get("last_filing") or "") >= str(int(DAY[:4]) - 1) else None,
              "ev": {"src": "us-sec-edgar", "seen": DAY, "url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={c}"}}.items() if v})
        W.put("ids", b, {"id": r["id"], "bid": b, "method": "official_id"}); st["listed"] += bool(r.get("exchanges"))
        if m: both({"from": b, "to": m, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": METH[k[0]][1], "method": METH[k[0]][0], "ev": {"src": "buckingham-resolver", "seen": DAY}}); st["filers_joined_" + k[0]] += 1; st["listed_joined"] += bool(r.get("exchanges"))
        n2 = next((pick(x) for x in F[c] if x[0] == "N"), None) if m and k[0] == "Z" else None   # a listed company found by its postcode in one state's register is also joined to its global ID, which stands under the state it was formed in (PayPal Holdings: Texas and Delaware)
        if n2 and lead(n2) != lead(m): both({"from": b, "to": n2, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": METH["N"][1], "method": METH["N"][0], "ev": {"src": "buckingham-resolver", "seen": DAY}}); st["filers_joined_to_global_id_too"] += 1
        a = accounts_link(b, r, "us-sec-edgar", f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={c}&type=10-K", DAY)
        if a: W.put("links", b, a); st["accounts"] += 1; st["standing_" + a["standing"]] += 1
    for c, (r, s) in S.items():
        if c not in BID: st["exhibit_without_filer"] += 1; continue
        for n, p, pc in s:
            k = cand(n, p); m = next((x for x in map(pick, k) if x), None); st["subs_joined" if m else "subs_own_record"] += 1
            if not m:
                m = company_bid("SEC-SUB", f"{p[0]}-{p[1] or ''}|{usname(n)}")
                if m not in seen: seen.add(m); W.put("entities", m, {"bid": m, "kind": "company", "name": n, "country": p[0], **({"formed_in": p[1]} if p[1] else {}), "identity": "unresolved", "ev": {"src": "us-sec-edgar", "url": r["url"], "seen": DAY}})
            if m == BID[c]: continue
            both({"from": company_bid("SEC-CIK", c), "to": m, "type": "parent_of", "pct": pc, "status": "active", "from_date": None, "as_of": r["date"], "basis": "source_states", "conf": 0.95, "method": "annual_report_subsidiary_list", "ev": {"src": "us-sec-edgar", "file": r["form"] + " subsidiary list", "url": r["url"], "seen": DAY}}); st["parent_links"] += 1
    print("sec", dict(st), flush=True); W.close(dict(st))
if __name__ == "__main__": main()
