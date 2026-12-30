"""Published actions against companies by financial regulators, read from each regulator's own list: US Securities and Exchange Commission (court cases and administrative orders), Commodity Futures
Trading Commission, Consumer Financial Protection Bureau, New York Department of Financial Services, FINTRAC (Canada), the European Central Bank, the UK Financial Conduct Authority and others below. Companies only: people named in a case are left out.
Output src/notices/regulator_actions.jl.gz, rows [date, authority, company, what happened, subject, amount, link, title, currency, companies in the case]. Prints counts only.
Usage: regulator_actions.py [newest pages only]"""
import collections, gzip, html, json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "graph")); import store
from justice_rules import HARD, SOFT, money, generic
UA = {"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.com"}; NEW = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else 0; st = collections.Counter(); R = {}; SEEN = collections.defaultdict(list)
def get(u):
    for t in range(6):
        try: time.sleep(.25); return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode("utf8", "ignore")
        except Exception as e:
            if getattr(e, "code", 0) in (404, 410): return ""
            time.sleep(4 * (t + 1))
    st["unread_pages"] += 1; return ""
T = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
CO = re.compile(rf"\b(?:{HARD}|{SOFT}|Fund|Funds|Trust|Capital|Partners|Partnership|Exchange|Securities|Technologies|Financial|Management|Advisors|Advisers|Insurance|Mortgage|Services|Systems|International|Global|Industries|Energy|Media|Networks|Ventures|Labs|Foundation|Credit Union|Bankshares|Bancorp|Bancshares|ltée|SA|Co-operative)\b\.?", re.I)
def split(s):   # "Alpha LLC, Beta Inc. and Jane Doe": the companies in a list of parties
    s = re.sub(r",? (?:et al\.?|and (?:others|related (?:entities|parties)))", "", re.sub(r"\((?:[^()]{0,80})\)", " ", s)); s = re.sub(r"\s+", " ", s).strip(" .;,")
    s = re.sub(r"Merrill Lynch, Pierce, Fenner", "Merrill Lynch\x01Pierce\x01Fenner", s); s = re.sub(r"\b(Goldman|Bear|Stifel|Donaldson|Keefe|Raymond|Kidder|Legg|Lazard|Advest|Brown|Smith|Drexel|Prudential-Bache|McDonald|Morgan|Robertson|Hambrecht|Olde|Roth|Ladenburg|Sanford C\. Bernstein|A\.G\. Edwards|Kirlin|Ferris|Friedman|Sandler|Murphy|Pritchard|Dain|Scott|Janney|Wedbush), (?=(?:Sachs|Stearns|Nicolaus|Lufkin|Bruyette|James|Peabody|Mason|Freres|Barney|Burnham|Baker|Billings|O'Neill|Durieu|Capital|Rauscher|Stringfellow|Montgomery|Thalmann)\b)", lambda m: m[1] + "\x01", s)
    if len(re.findall(r"\b(?:Inc|Corp|Ltd|LLC)\.? (?=[A-Z][a-z])", s)) >= 2: s = re.sub(r"\b(Inc|Corp|Ltd|LLC)(\.?) (?=[A-Z][A-Za-z])", r"\1\2; ", s)   # a list printed without commas
    s = re.sub(rf",\s+({HARD}\b\.?)", lambda m: "\x01" + m[1], s)   # the comma before a legal form belongs to the name
    out = []
    for x in re.split(r";|,(?! (?:N\.A|New York Branch))|\band\b(?= (?:the )?[A-Z])(?![^,;]{0,25}\b(?:Company|Co|Sons|Trust Company|Associates|Partners|Bank|Trust)\b)|/(?=[A-Z])| f/k/a | d/b/a | a/k/a | formerly known as | doing business as ", s):
        x = re.sub(r"^(?:and|the|as well as|SEC v\.|CFTC v\.)\s+", "", x.replace("\x01", ", ").strip(" .,;:"), flags=re.I).strip()
        if 3 < len(x) < 110 and re.search(r"[A-Za-z]{3}|\d{3}", re.sub(rf"\b(?:{HARD}|LLP|LLC)\b", "", x)) and CO.search(x) and not generic(x) and re.match(r"[A-Z0-9]", x) and not re.search(r"\b(Esq|CPA|Jr|M\.D|Commission|Department of|Attorney General)\b", x): out.append(x + ("." if re.search(r"\b(?:Inc|Corp|Ltd|Co|L\.P|N\.A|S\.A)$", x) else ""))
    return list(dict.fromkeys(out))[:12]
TAIL = re.compile(r"[\s,\u2013-]*\(?\b(?:now |currently )?in (?:special |compulsory |provisional |creditors.? voluntary |members.? voluntary )?(?:administration|liquidation|receivership)\)?\s*$|\s*[-\u2013,(]+\s*(?:the )?(?:London|UK|United Kingdom|New York|Hong Kong|Singapore|Tokyo|Dublin|Paris|Frankfurt|Mumbai|Dubai) [Bb]ranch\)?\s*$")   # what became of the firm, or which of its branches it was, is not part of its name: the penalty belongs to the company
def add(d, auth, names, how, subject, amt, url, title, cur="USD"):
    for n in names:
        n = TAIL.sub("", n) if len(TAIL.sub("", n)) > 4 else n
        k = (d, auth, re.sub(r"\W", "", n.lower()))
        if how == "order":   # the same matter comes back as notices, plans and distributions for years: one order a year for a company
            y = (auth, k[2], int(d[:4]) * 12 + int(d[5:7])); 
            if any(abs(y[2] - q) <= 12 for q in SEEN[y[:2]]): st["same_order_again"] += 1; continue
            SEEN[y[:2]].append(y[2])
        if k not in R: R[k] = [d, auth, n, how, subject, amt, url, title[:220], cur, len(names)]; st[auth] += 1; st[how] += 1
def sec(kind, how, auth):
    n = 0
    for p in range(NEW or 400):
        s = get(f"https://www.sec.gov/enforcement-litigation/{kind}?page={p}"); rows = re.findall(r'(?s)<tr class="pr-list-page-row">(.*?)</tr>', s)
        if not rows: break
        for r in rows:
            d = re.search(r'datetime="(\d{4}-\d\d-\d\d)', r); m = re.search(r"(?s)release-view__respondents'>(.*?)</div>", r); a = re.search(r"href=['\"]([^'\"]+)", m[1] if m else "")
            if not d or not m: continue
            n += 1; t = T(m[1]); add(d[1], auth, split(t), how, None, None, urllib.parse.urljoin("https://www.sec.gov", a[1]) if a else None, t)
    st[kind + "_read"] = n
BRAND = {"FTX": "FTX Trading Ltd.", "Alameda": "Alameda Research LLC", "Binance": "Binance Holdings Limited", "Celsius": "Celsius Network LLC", "Voyager": "Voyager Digital, LLC", "Tether": "Tether Holdings Limited", "BitMEX": "HDR Global Trading Limited"}
def firm(x):   # "FTX Trading, et al": a firm printed without its legal form; a person's name is never taken for one
    n = re.sub(r",? et al\.?$", "", x).strip(" .,;"); return [n] if 1 < len(n.split()) < 6 and re.search(r"\b(?:Trading|Markets?|Capital|Holdings|Group|Exchange|Finance|Labs|Digital|Global|Network|Fund|Partners|Investments?|Futures|Securities|Ventures|Research)\b", n) else []
def cftc():
    for p in range(NEW or 300):
        s = get(f"https://www.cftc.gov/LawRegulation/EnforcementActions/index.htm?page={p}"); b = re.search(r"(?s)<tbody>(.*?)</tbody>", s)
        if not b or "<tr" not in b[1]: break
        for r in re.findall(r"(?s)<tr>(.*?)</tr>", b[1]):
            d = re.search(r'datetime="(\d{4}-\d\d-\d\d)', r); L = re.findall(r'(?s)<a href="([^"]+)"[^>]*>(.*?)</a>', r)
            if not d or not L: continue
            title = T(L[0][1]); url = urllib.parse.urljoin("https://www.cftc.gov", L[0][0]); st["cftc_read"] += 1; got = {}
            for u, x in L[1:]:
                x = T(x); m = re.match(r"(Amended Complaint|Complaint|Consent Order[^:]*|Order[^:]*|Default Judgment[^:]*|Judgment[^:]*|Final Order[^:]*)\s*[:,]\s*(.*)", x)
                if m and not re.search("whistleblow|TRO|restraining|exempt", x, re.I):
                    for n in split(m[2]) or firm(m[2]): got[n] = "charged_or_sued" if "Complaint" in m[1] and got.get(n) != "settlement" else "settlement"
            if not got and re.search(r"\b(?:against|charges|fines|orders)\b", title, re.I):   # the headline names a well-known firm by its brand and the papers name only its people
                for k, n in BRAND.items():
                    if re.search(rf"\b(?:against|charges|fines|orders)\b.*\b{k}\b", title, re.I): got[n] = "judgment" if re.search(r"judgment", title, re.I) else "charged_or_sued" if re.search(r"charges", title, re.I) else "settlement"
            for h in set(got.values()): add(d[1], "US Commodity Futures Trading Commission", [n for n in got if got[n] == h], h, "Derivatives and commodities", money(title), url, title)
def cfpb():
    for p in range(1, (NEW or 40) + 1):
        s = get(f"https://www.consumerfinance.gov/enforcement/actions/?page={p}"); A = re.findall(r'(?s)<article class="o-post-preview".*?</article>', s)
        if not A: break
        for a in A:
            d = re.search(r'datetime="(\d{4}-\d\d-\d\d)', a); m = re.search(r'(?s)o-post-preview__title">\s*<a href="([^"]+)">(.*?)</a>', a); x = T((re.search(r'(?s)o-post-preview__description">(.*?)</div>', a) or ["", ""])[1])
            if not d or not m: continue
            st["cfpb_read"] += 1; x = re.sub(r"[^.,]{0,60}\$[\d.,]+ (?:billion|million|trillion) in (?:total |consolidated )?assets", "", x); how = "settlement" if re.search(r"issued an order|consent order|settle|stipulated|proposed final judgment", x, re.I) else "charged_or_sued"
            add(d[1], "US Consumer Financial Protection Bureau", split(T(m[2])) or [T(m[2])][: 1 if CO.search(T(m[2])) else 0], how, "Consumer finance", money(x), "https://www.consumerfinance.gov" + m[1], x or T(m[2]))
def nydfs():
    for pg, sub in (("enforcement_actions", "Banking and money transmission"), ("enforcement_actions_Insurance", "Insurance"), ("enforcement_actions_mortgage", "Mortgages")):
        s = get("https://www.dfs.ny.gov/industry_guidance/" + pg)
        for r in re.findall(r"(?s)<tr>(.*?)</tr>", s):
            C = re.findall(r"(?s)<td[^>]*>(.*?)</td>", r); d = re.search(r"\d{4}-\d\d-\d\d", C[0]) if len(C) > 1 else None; a = re.search(r'(?s)<a href="([^"]+)"[^>]*>(.*?)</a>', C[1]) if d else None
            if not a: continue
            t = T(a[2]); m = re.match(r"(?:Amended |Supplemental )?(Consent Order|Agreement|Settlement[^t]*|Stipulation[^t]*|Statement of Charges[^r]*|Order)\s*(?:and \w+(?: \w+)? )?(?:to|with|against|regarding|concerning|for|in the matter of|of)\s+(?:the )?(.*)", t, re.I); st["nydfs_read"] += 1
            if m: add(d[0], "New York Department of Financial Services", split(m[2]), "charged_or_sued" if re.search("charges", m[1], re.I) else "settlement", sub, money(t), urllib.parse.urljoin("https://www.dfs.ny.gov", a[1]), t)
def fintrac():
    s = get("https://fintrac-canafe.canada.ca/pen/4-eng")
    for d, x in re.findall(r"(?s)<td class='nowrap'>(?:\s|&nbsp;|&#160;)*\[(?:\s|&nbsp;|&#160;)*(\d{4}-\d\d-\d\d)(?:\s|&nbsp;|&#160;)*\](?:\s|&nbsp;|&#160;)*</td>\s*<td>(.*?)</td>", s):
        a = re.search(r"(?s)<a href=['\"]([^'\"]+)['\"][^>]*>(.*?)</a>", x); t = T(x); st["fintrac_read"] += 1
        if a: n = T(a[2]); add(d, "FINTRAC, Canada", [n] if CO.search(n) or re.search(r"\d{4}|Bank|Casino|Credit|Caisse", n) else [], "fined", "Money laundering controls", money(t), urllib.parse.urljoin("https://fintrac-canafe.canada.ca/pen/", a[1]), t, "CAD")
def ecb():
    s = get("https://www.bankingsupervision.europa.eu/activities/sanctions/supervisory-sanctions/html/index.en.html")
    for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", s):
        C = [T(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)]; j = " | ".join(C); d = re.search(r"(\d{1,2})[ /.](\w+)[ /.](\d{4})", j); st["ecb_rows"] += 1
        if len(C) >= 3 and d and re.search(r"\d", j): st["ecb_table_like"] += 1
LAND = r"(?:Belgium|Germany|Luxembourg|The Netherlands|Netherlands|France|Italy|Spain|Austria|Sweden|Finland|Denmark|Norway|Switzerland|Japan|Korea|South Korea|Taiwan|China|Hong Kong|Singapore|Malaysia|United Kingdom|UK|Ireland|Portugal|Greece|Poland|Czech Republic|Slovenia|Slovakia|Hungary|USA|US|United States|Canada|Brazil|Chile|Bermuda|Israel|Liechtenstein|Turkey)"
def eu_parties(title, h):
    """A European Commission decision: [(company, fine in euros)] from the table of fines, or from the headline when one or two companies are named in it."""
    out = {}; clean = lambda n: re.sub(r"\s+", " ", re.sub(rf",? {LAND}$", "", re.sub(r"\([^()]*\)|[*\d]+$|\*", " ", n).strip(" ,;:")))
    for t in re.findall(r"(?s)<table.*?</table>", h):
        rows = [[T(c).replace("\xad", "") for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?s)<tr.*?</tr>", t)]
        if not rows or not any(re.search(r"\bfine", c, re.I) for c in rows[0]): continue
        col = [i for i, c in enumerate(rows[0]) if re.search(r"\bfine", c, re.I) and not re.search("reduction|total", c, re.I)] or [len(rows[0]) - 1]
        for r in rows[1:]:
            if len(r) <= max(col) or not r[0] or re.match(r"total|of which|contacts|sum|\W*$", r[0], re.I) or len(r[0]) > 110: continue
            v = sum(int(re.sub(r"\D", "", x)) for x in re.findall(r"\d{1,3}(?:[ .,\u00a0]\d{3})+", r[col[0]])[:1])
            if v < 10_000: continue
            for n in re.split(r"\s*/\s*|, | and (?=[A-Z])|; ", re.sub(r"\([^()]*\)?|[^(]*\)", " ", r[0]) if "(" in r[0] else re.sub(rf", (?={LAND}\b)|, (?={HARD}\b)", " \x01", r[0])):
                n = clean(n.replace("\x01", "")); n = re.sub(rf" {LAND}$", "", n)
                if len(n) >= 3 and re.match(r"[A-Z\"“‘0-9]", n) and not generic(n): n = n.strip('"“”‘’ '); out[n] = max(out.get(n, 0), v)
    tab = bool(out)
    if not out:
        m = re.search(r"(?:fine\b.{0,40}? on|fines?|penalt(?:y|ies) on)\s+(?:the )?([A-ZÀ-Ý][^€]*?)\s*(?:€|\u20ac|\bECU|\bEUR|\bover\b|\ba total|\bfor\b|\bin\b|\bfollowing|\baround\b|\bnearly\b|\bup to\b|\bbut\b|$)", re.sub(r"\s+", " ", title))
        v = re.search(r"(?:€|ECU|EUR|\u20ac)\s?([\d .,]+)\s*(billion|bn|million|m\b)?", title)
        if m and not re.search(r"\b(?:producers|members|companies|banks|makers|operators|groups?|firms|manufacturers|undertakings|brewers|association|federations?|Spain|Italy|Greece|France|Portugal|Belgium|Germany|Ireland)\b", m[1], re.I) and not re.search("recommend|withdraw|threat", title, re.I):
            amt = float(re.sub(r"[ ,]", "", v[1]).strip(".") or 0) * ({"b": 1e9, "m": 1e6}.get((v[2] or " ")[0], 1)) if v and re.fullmatch(r"\d+(?:\.\d+)?", re.sub(r"[ ,]", "", v[1]).strip(".")) else None
            for n in re.split(r", | and ", m[1]):
                n = clean(re.sub(r"^(?:its|their) (?:parent|subsidiary|licensee)(?: company)?,? ", "", n))
                if len(n) >= 3 and re.match(r"[A-Z]", n) and not generic(n): out[n] = amt
    solo = {n: v for n, v in out.items() if re.search(r"[A-Za-zÀ-ÿ]{3}", re.sub(rf"\b(?:{HARD})\b\.?|\bN\.V\.|S\.A\.", "", n)) and not re.search(r"\b(?:solely|jointly|total|each|million)\b", n) and not re.fullmatch(rf"{LAND}|South Africa|Mexico|Australia|India", n)}
    return [(n, v, 1 if tab else len(solo)) for n, v in solo.items()]
# the decision names a brand or a family name; this is the company it was addressed to. "Mitsubishi" alone has been four different companies.
EUN = {"2000-07-12|Mitsubishi": "Mitsubishi Heavy Industries, Ltd.", "2014-04-02|Mitsubishi": "Mitsubishi Cable Industries, Ltd.", "2025-04-01|Mitsubishi": "Mitsubishi Motors Corporation", "2025-04-01|Volvo": "Volvo Car Corporation", "2016-07-19|Volvo": "AB Volvo",
  "2016-07-19|Renault": "Renault Trucks SAS", "2025-04-01|Renault": "Renault S.A.", "2014-04-02|Hitachi": "Hitachi Metals, Ltd.", "2016-01-27|Hitachi": "Hitachi Automotive Systems, Ltd.", "Hitachi": "Hitachi, Ltd.", "Melco": "Mitsubishi Electric Corporation", "2014-09-03|Samsung": "Samsung Electronics Co., Ltd.",
  "1998-02-18|Samsung": "Samsung Electronics Co., Ltd.", "SAS": "Scandinavian Airlines System", "Yamaha": "Yamaha Corporation", "Schneider": "Schneider Electric SA", "Siemens": "Siemens AG", "Toshiba": "Toshiba Corporation", "Visa": "Visa International Service Association", "Fuji": "FUJIFILM Holdings Corporation",
  "Maxell": "Hitachi Maxell, Ltd.", "Sony": "Sony Corporation", "Asahi": "Asahi Glass Company, Limited", "Guardian": "Guardian Industries Corp.", "Dow": "The Dow Chemical Company", "DuPont US of which Dow": "E. I. du Pont de Nemours and Company", "ENI": "Eni S.p.A.", "Continental": "Continental AG",
  "Philips": "Koninklijke Philips N.V.", "Panasonic": "Panasonic Corporation", "Daimler": "Daimler AG", "Bosch": "Robert Bosch GmbH", "NYK": "Nippon Yusen Kabushiki Kaisha", 'K" LINE': "Kawasaki Kisen Kaisha, Ltd.", "NGK": "NGK Spark Plug Co., Ltd.", "MOL": None, "Pioneer": "Pioneer Corporation",
  "US chipmaker Qualcomm": "Qualcomm Incorporated", "Qualcomm": "Qualcomm Incorporated", "Crown": "Crown Holdings, Inc.", "Silgan": "Silgan Holdings Inc.", "Meta": "Meta Platforms, Inc.", "Facebook": "Meta Platforms, Inc.", "Ford": "Ford Motor Company", "Honda": "Honda Motor Co., Ltd.", "Hyundai": "Hyundai Motor Company",
  "Mazda": "Mazda Motor Corporation", "Nissan": "Nissan Motor Co., Ltd.", "Suzuki": "Suzuki Motor Corporation", "Tata": "Tata Motors Limited", "Toyota": "Toyota Motor Corporation", "Kia": "Kia Corporation", "Temu": "Whaleco Technology Limited", "TikTok": "TikTok Technology Limited", "IFF": "International Flavors & Fragrances Inc.",
  "Bank of America Merrill Lynch": "Bank of America Corporation", "ADM": "Archer-Daniels-Midland Company", "RBS": "The Royal Bank of Scotland Group plc", "Akzo": "Akzo Nobel N.V.", "Bae rlocher": "Baerlocher GmbH", "Zeon": "Zeon Corporation", "Bayer": "Bayer AG", "AB InBev": "Anheuser-Busch InBev SA/NV",
  "MUFG": "Mitsubishi UFJ Financial Group, Inc.", "JPMorgan": "JPMorgan Chase & Co.", "JP Morgan": "JPMorgan Chase & Co.", "For the conduct of Eurofoam 1 : - Eurofoam": "Eurofoam GmbH", "Greiner - Greiner": "Greiner Holding AG", "Recticel - Recticel": None, "Jointly and severally NEC Corporation": "NEC Corporation", "Novo mesto": None,
  "Novácke chemické závody and 1.garantovaná": "Novácke chemické závody, a.s.", "Fuji Electrics": "Fuji Electric Holdings Co., Ltd.", "Compas": None, "Hansa": "Hansa Metallwerke AG", "Transworld": None, "HSE": None, "ARA": "Altstoff Recycling Austria AG", "NSK": "NSK Ltd.", "NTN": "NTN Corporation", "SKF": "AB SKF", "NFC": "Nachi-Fujikoshi Corp.",
  "Crédit Agricole": "Crédit Agricole S.A.", "Intel": "Intel Corporation", "Apple": "Apple Inc.", "Microsoft": "Microsoft Corporation", "Nike": "Nike, Inc.", "Canon": "Canon Inc.", "Guess": "Guess?, Inc.", "Orbia": "Orbia Advance Corporation, S.A.B. de C.V.", "Focus Home": "Focus Home Interactive S.A.", "Hella": "Hella GmbH & Co. KGaA",
  "ALSTOM SA AREVA T&D SA": "Alstom SA", "Telekomunikacja Polska S.A": "Telekomunikacja Polska S.A.", "Google": ["Google LLC", "Alphabet Inc."], "Dole": "Dole Food Company, Inc.", "Asus": "ASUSTeK Computer Inc.", "Sanyo": "Sanyo Electric Co., Ltd.", "Furukawa": "Furukawa Electric Co., Ltd.", "Fujikura": "Fujikura Ltd."}
def addressed(d, n):
    x = EUN[f"{d}|{n}"] if f"{d}|{n}" in EUN else EUN.get(n, n); return x if isinstance(x, list) else [x] if x else []
def eu():
    api = "https://ec.europa.eu/commission/presscorner/api/"
    for p in range(1, (6 if NEW else 1400) + 1):
        try: L = json.loads(get(f"{api}search?language=en&pagesize=100&pagenumber={p}") or "{}").get("docuLanguageListResources") or []
        except ValueError: L = []
        if not L and p > 1300: break
        for x in L:
            t = x.get("title") or ""; ref = (x.get("refCode") or "").split(" ")[0]; st["eu_read"] += 1
            if not ref.startswith("IP/") or not re.search(r"\bfin(?:es?|ed)\b", t, re.I) or not re.search(r"commission (?:re-?impos|re-?adopt|adopt|settle|fines|impos)|^fine", re.sub(r"^[A-Z][\w ,]+: ", "", t), re.I) or re.search(r"final warning|\bcourt\b|environment|air quality|septic|immunity|member state|proposes", t, re.I): continue
            d = json.loads(get(f"{api}documents?reference={ref}&language=en") or "{}"); P = eu_parties(t, (d.get("docuLanguageResource") or {}).get("htmlContent") or "")
            for n, v, c in [(m, v, c) for n, v, c in P for m in addressed(x["eventDate"], n) if not (m == "Alphabet Inc." and x["eventDate"] < "2016")]:
                k = (x["eventDate"], "European Commission", re.sub(r"\W", "", n.lower())); R[k] = [x["eventDate"], "European Commission", n, "fined", "Competition law", v or None, f"https://ec.europa.eu/commission/presscorner/detail/en/{ref.lower().replace('/', '_')}", re.sub(r"\s+", " ", t)[:220], "EUR", c]; st["European Commission"] += 1
def post(u, d):
    for t in range(4):
        try: time.sleep(.3); return json.loads(urllib.request.urlopen(urllib.request.Request(u, data=json.dumps(d).encode(), headers={**UA, "content-type": "application/json"}), timeout=60).read())
        except Exception: time.sleep(4 * (t + 1))
    st["unread_pages"] += 1; return {}
def hkd(t):
    m = re.search(r"(?:HK)?\$\s?([\d,.]+)(?:\s*(million|billion))?", t); return round(float(m[1].strip(".,").replace(",", "")) * {"million": 1e6, "billion": 1e9}.get(m[2], 1)) if m and re.search(r"\d", m[1]) else None
def fincen():
    for r in re.findall(r"(?s)<tr.*?</tr>", get("https://www.fincen.gov/news/enforcement-actions/")):
        d = re.search(r"data-date=['\"]?(\d{4}-\d\d-\d\d)", r) or re.search(r"datetime=['\"]?(\d{4}-\d\d-\d\d)", r); a = re.search(r"(?s)<a href=['\"]?([^'\" >]+)[^>]*>(.*?)</a>", r)
        if not d or not a: continue
        t = T(a[2]); st["fincen_read"] += 1; n = re.sub(r"^(?:In (?:the matter of|re):?|Assessment of Civil Money Penalty (?:against|in the matter of)|(?:FinCEN )?(?:Enforcement Action|Consent Order)(?: against| -)?|Announcement of)\s+", "", t, flags=re.I); n = re.sub(r"\b(?:the )?(?:New York|NY) (?:Agency and )?Branch (?:of )?(?=[A-Z])", "", n); n = re.sub(r"\s*(?:Attachment|Exhibit) [A-Z]\b.*", "", n); n = re.sub(r"(Inc\.|N\.A\.) (?:and )?(?=[A-Z])", r"\1; ", n)
        add(d[1], "US Treasury FinCEN", [re.sub(r" ([,.])", r"\1", y) for y in split(n)], "fined", "Money laundering controls", None, urllib.parse.urljoin("https://www.fincen.gov", a[1]), t)
def hkma():
    for o in range(0, 1000 if NEW else 13000, 1000):
        L = (json.loads(get(f"https://api.hkma.gov.hk/public/press-releases?lang=en&pagesize=1000&offset={o}") or "{}").get("result") or {}).get("records") or []
        for x in L:
            t = html.unescape(x["title"]); m = re.search(r"Monetary Authority (?:takes disciplinary actions? against|reprimands(?: and fines)?|fines|orders) (.+?) for contraventions? of (?:specified provisions under )?(?:the )?(.*)", t); st["hkma_read"] += 1
            if not m: continue
            b = T(re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", get(x["link"]))); b = b[b.find(t[:40]) + len(t):] if t[:40] in b else b; many = re.match(r"(?:two|three|four|five|six|\d+) (?:banks|licensees|institutions)", m[1]); N = []
            if many:
                q = re.search(r"(?:banks: |total of HK\$[\d,.]+ (?:million )?against )(.{20,600}?)(?:\. The Monetary|, as well as|\. Details)", b); tot = re.search(r"penalties of a total of (HK\$[\d,.]+(?: million)?)", b)
                for y in re.split(r"\s\((?!Hong Kong|Asia|Switzerland|China)[A-Z](?:[^()]|\([A-Z]+\))*\)(?:, | and |$)?", q[1] if q else ""):
                    y = re.sub(r"^and |, Hong Kong Branch$", "", y.strip(" ,")); N += [y] if len(y) > 5 else []
                f = tot
                for n in N: R[(x["date"], "Hong Kong Monetary Authority", re.sub(r"\W", "", n.lower()))] = [x["date"], "Hong Kong Monetary Authority", n, "fined", "Money laundering controls", hkd(tot[1]) if tot else None, x["link"], t[:220], "HKD", len(N)]
                st["hkma_many_unread"] += not N; continue
            else: N = [re.sub(r"\s*\(also known as.*?\)|, Hong Kong Branch", "", m[1]).strip()]
            st["hkma_many_unread"] += bool(many and not N); f = re.search(r"pecuniary penalt(?:y|ies)[^.]{0,120}?HK\$\s?[\d,.]+(?: million)?", b)
            for n in N: add(x["date"], "Hong Kong Monetary Authority", [n], "fined", "Money laundering controls" if "Laundering" in m[2] else "Payments and stored value", hkd(f[0]) if f and not many else None, x["link"], t, "HKD")
        if len(L) < 1000: break
def sfc_hk():
    now = time.gmtime().tm_year
    for y in range(now - 1 if NEW else 2003, now + 1):
        for x in post("https://apps.sfc.hk/edistributionWeb/api/news/search", {"lang": "EN", "category": "enforcement", "year": str(y), "pageNo": 0, "pageSize": 1000}).get("items") or []:
            t = re.sub(r"\s+", " ", x["title"]).strip(); C = []; st["sfc_hk_read"] += 1
            for c in x.get("targetCeList") or []:
                n = re.sub(r"\s+", " ", c.get("ceName") or "").strip(); n = "The " + n[:-5] if n.endswith(", The") else n; n = re.sub(r"\b(L|Li|Lim|Limi|Limit|Limite)$", "Limited", n) if len(c.get("ceName") or "") >= 58 else n
                if c.get("masked") or not CO.search(n) and not re.search(r"\bBank|Aktiengesellschaft", n): continue
                w = [q for q in re.findall(r"[A-Za-z0-9]{3,}", n) if q.lower() not in ("the", "and", "limited", "company", "hong", "kong", "securities", "international", "asia", "group", "holdings", "capital", "asset", "management", "corporation", "banking")]
                if (w[0].lower() if w else n.lower()[:5]) in t.lower() or len(x["targetCeList"]) == 1 and re.search(r"HSBC", t): C.append(n)
            if not C or re.search(r"restriction notices? .*(?:freeze|account)|against [\w ]{3,40} (?:former|ex-)", t, re.I) or re.search(r"\b(?:former|ex-)\b.{0,60}\b(?:jailed|suspend|banned|convicted|fined)|withdraws|lifts|resum", t, re.I) and not re.search(r"^SFC (?:reprimands and )?fines", t) or re.search(r"\b(?:appeal|dismiss|adjourn)", t, re.I) and not re.search("affirm|uphold", t, re.I): continue
            how = "fined" if re.search(r"(?:SFC|SFAT|Tribunal|Court).{0,60}\bfin(?:es?|ed)\b", t) else "order" if re.search(r"^SFC (?:publicly )?(?:reprimands|suspends dealings|issues restriction notice|revokes|bans)", t) else "convicted" if re.search(r"\bconvicted\b|pleads? guilty|pleaded guilty", t, re.I) and not re.search(r"acquit", t, re.I) else "charged_or_sued" if any(re.search(r"(?:proceedings|prosecution|legal action|charges|summons(?:es)?)\b.{0,25}\b(?:against|for)\s+(?:the )?" + re.escape(re.findall(r"[A-Za-z0-9]{3,}", n)[0]) + r"|\bsues (?:the )?" + re.escape(re.findall(r"[A-Za-z0-9]{3,}", n)[0]) + "|^" + re.escape(re.findall(r"[A-Za-z0-9]{3,}", n)[0]) + r".{0,60}(?:faces|charged)", t, re.I) for n in C) else None
            if not how: st["sfc_hk_other"] += 1; continue
            add(x["issueDate"][:10], "Hong Kong Securities and Futures Commission", C if how != "fined" or len(C) == 1 else C[:4], how, "Trading in its shares suspended by the regulator" if "suspends dealings" in t else "Securities", hkd(t) if how == "fined" else None, f"https://apps.sfc.hk/edistributionWeb/gateway/EN/news-and-announcements/news/doc?refNo={x['newsRefNo']}", t, "HKD")
def jfsa():
    """Every published action by Japan's Financial Services Agency since 2002, from its own spreadsheet, with the company's official number from 2016 on. Before 2016 there is no number, so only names that say bank, broker or insurer are kept: a common name proves nothing."""
    import datetime, io, subprocess
    try: import openpyxl
    except ImportError: subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl"]); import openpyxl
    u = "https://www.fsa.go.jp/status/s_jirei/"; b = urllib.request.urlopen(urllib.request.Request(u + "s_jirei.xlsx", headers=UA), timeout=120).read()
    ACT = [("業務廃止命令", "ordered_to_close", "Ordered to close the business"), ("取消", "licence_cancelled", "Registration cancelled"), ("業務停止命令", "suspended", "Ordered to suspend business"), ("登録拒否", "order", "Registration refused"), ("業務改善命令", "order", "Business improvement order"), ("資産の国内保有命令", "order", "Ordered to keep assets in Japan"), ("管理", "order", "Placed under an administrator"), ("", "order", "Administrative order")]
    LAW = [("金融商品取引法", "Financial Instruments and Exchange Act"), ("資金決済法", "Payment Services Act"), ("保険業法", "Insurance Business Act"), ("貸金業", "Money Lending Business Act"), ("信託業法", "Trust Business Act"), ("銀行法", "Banking Act"), ("証券取引法", "Securities and Exchange Act"), ("金融先物取引法", "Financial Futures Trading Act"), ("本人確認法", "Customer Identification Act")]
    WHY = [("システム", "system failures"), ("行政官庁の処分違反|行政処分違反|命令違反", "breach of an earlier order"), ("支払管理", "failures in paying insurance claims"), ("顧客情報", "poor protection of customer data"), ("財産状況|破綻", "financial condition"), ("収益目標", "missed its recovery plan"), ("投資者", "harm to investors"), ("法令違反", "breach of law"), ("登録取消し?要件", "no longer met the conditions of registration"), ("管理態勢|管理体制|経営管理|内部管理", "weak controls")]
    SEC = [("暗号資産", "Crypto-assets"), ("資金移動", "Payments"), ("前払", "Prepaid payment"), ("貸金", "Lending"), ("保険", "Insurance"), ("銀行|信用金庫|信用組合|労働金庫|農水", "Banking"), ("", "Securities and investment")]
    hit = lambda T, x: next((v for v in T if v[0] in (x or "")), None)
    for r in openpyxl.load_workbook(io.BytesIO(b), read_only=True).worksheets[0].iter_rows(values_only=True):
        if len(r) < 11 or not r[5] or not r[1]: continue
        d = r[1].strftime("%Y-%m-%d") if hasattr(r[1], "strftime") else (datetime.date(1899, 12, 30) + datetime.timedelta(int(r[1]))).isoformat() if str(r[1]).isdigit() else None
        n = re.sub(r"\s+", " ", str(r[5]).replace("\u3000", " ")).strip(); num = re.sub(r"\D", "", str(r[6] or "")); num = num if len(num) == 13 else ""; st["jfsa_read"] += 1
        if not d or not num and not re.search("銀行|証券|證券|保険|信用金庫|信用組合|労働金庫|生命|火災|海上|信託", n): st["jfsa_person_or_unclear"] += 1; continue
        a = hit(ACT, str(r[8])); law = hit(LAW, str(r[7])); why = list(dict.fromkeys(w for p, w in WHY if re.search(p, str(r[10] or ""))))[:2]; sec = next(v for p, v in SEC if re.search(p, f"{r[4]}{r[3]}" ))
        lift = "The order has since been lifted. " if r[2] == "済" else ""
        t = f"{a[2]}{' under the ' + law[1] if law else ''}{': ' + ' and '.join(why) if why else ''}"
        R[(d, "Japan Financial Services Agency", re.sub(r"\W", "", n.lower()) + a[1])] = [d, "Japan Financial Services Agency", n, a[1], sec, None, u + "kouhyou.html", t + (". " + lift.strip() if lift else ""), "JPY", 1, "JP", None, f"JP-CN:{num}" if num else None]; st["Japan Financial Services Agency"] += 1
def hmrc():
    """HM Revenue and Customs: companies penalised for deliberate tax defaults, and companies it names in connection with suspected tax avoidance schemes. Both lists are read whole each time and replace the last copy,
    because the law takes a name off after a year. Sole traders, partners and directors are left out."""
    import io, zipfile; api = "https://www.gov.uk/api/content/government/publications/"; MON = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}
    CO_ = re.compile(r"\b(?:Ltd|Limited|LLP|PLC|CIC|OU|O\u00dc|Inc|LLC|FZE|FZ-LLC|GmbH)\b\.?", re.I)
    def firm(n):
        n = re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", n)).strip(); n = re.split(r"\s+(?:t/a|trading as|formerly|see also)\b|\s[\u2013\u2014-]\s*see\b", n, flags=re.I)[0].strip(" ,.-")
        m = list(CO_.finditer(n)); return n[: m[-1].end()] if m and len(n) > 6 else None
    d = json.loads(get(api + "publishing-details-of-deliberate-tax-defaulters-pddd") or "{}"); page = "https://www.gov.uk/government/publications/publishing-details-of-deliberate-tax-defaulters-pddd"
    for a in d.get("details", {}).get("attachments", []):
        m = re.search(r"defaulters\W+(\w+) (20\d\d)", a.get("title") or ""); u = a.get("url") or ""
        if not m or m[1] not in MON or not u.endswith(".ods"): continue
        x = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read())).read("content.xml").decode()
        for r in re.findall(r"(?s)<table:table-row.*?</table:table-row>", x):
            C = [T(b) for _, b in re.findall(r"(?s)<table:table-cell([^>]*?)(?:/>|>(.*?)</table:table-cell>)", r)]; C += [""] * 6; st["hmrc_read"] += 1; n = firm(C[0])
            if not n or not re.search(r"\u00a3", C[5]): continue
            v = lambda q: round(float(re.sub(r"[^\d.]", "", q) or 0)); day = f"{m[2]}-{MON[m[1]]:02d}-01"
            R[(day, "UK HM Revenue and Customs", re.sub(r"\W", "", n.lower()))] = [day, "UK HM Revenue and Customs", n, "tax_default", "Deliberate tax default", v(C[5]), page, f"Penalised for deliberately not paying tax, on \u00a3{v(C[4]):,} of tax or duty ({m[1]} {m[2]} list)", "GBP", 1]; st["hmrc_defaulters"] += 1
    u = "named-tax-avoidance-schemes-promoters-enablers-and-suppliers/current-list-of-named-tax-avoidance-schemes-promoters-enablers-and-suppliers"; b = json.loads(get(api + u) or "{}").get("details", {}).get("body") or ""
    for hid, h, t in re.findall(r'(?s)<h3 id="([^"]+)">(.*?)</h3>(.*?)(?=<h3|<h2|\Z)', b):
        g = re.search(r"(?s)Details of persons? suspected.*?<td>(.*?)</td>", t); p = re.search(r"(?s)Date of publication.*?<td>\D*(\d{1,2}) (\w+) (20\d\d)", t)
        if not g or not p or p[2] not in MON: continue
        for n in {firm(T(q)) for q in re.split(r"<br ?/?>|</p>|</li>|;|\s/\s|:\s", html.unescape(re.sub(r"</?abbr[^>]*>", "", g[1])).replace("&", " & "))} - {None}:
            if generic(n) or re.match(r"(?:Co|Associates|Consultancy|Payroll|Services|Solutions|Management|Group|Holdings) (?:Ltd|Limited)", n, re.I): st["hmrc_name_too_general"] += 1; continue
            day = f"{p[3]}-{MON[p[2]]:02d}-{int(p[1]):02d}"; R[(day, "UK HM Revenue and Customs", re.sub(r"\W", "", n.lower()))] = [day, "UK HM Revenue and Customs", n, "tax_avoidance_named", "Tax avoidance", None, f"https://www.gov.uk/government/publications/{u}#{hid}", "Named in connection with a suspected tax avoidance scheme", "GBP", 1]; st["hmrc_promoters"] += 1
PLAIN = lambda h: T(re.sub(r"(?s)<!--.*?-->|<script.*?</script>|<style.*?</style>", " ", h))
CUR = lambda t, sign: (lambda V: max(V) if V else None)([round(float(a.replace(",", "")) * {"m": 1e6, "million": 1e6, "k": 1e3}.get((b or "").lower(), 1)) for a, b in re.findall(sign + r"\s?(\d[\d,]*(?:\.\d+)?)\s?(m\b|million|k\b)?", t) if re.sub(r"\D", "", a)])
LEGAL = re.compile(r"\b(?:Ltd|Limited|LLP|PLC|DAC|S\.?A\.?|A\.?B\.?|B\.?V\.?|N\.?V\.?|GmbH|Inc|LLC|OU|O\u00dc|S\.?p\.?A)\b\.?", re.I)
def gc():
    """Gambling Commission (Great Britain): sanctions and settlements with operators; personal licence holders are left out."""
    s = get("https://www.gamblingcommission.gov.uk/public-register/regulatory-actions/full")
    for tag, i, n, t in re.findall(r'(?s)class="gcweb5-tag">(\w+)</strong>.*?regulatory-action/detail/(\d+)">(.*?)</a>(.*?)</li>', s):
        n = T(n); st["gc_read"] += 1; d = re.search(r"(\d{1,2}) (\w+) (20\d\d)", PLAIN(t)); o = PLAIN(t).split("Outcomes:")[-1].strip()
        if not LEGAL.search(n) or not d: continue
        u = f"https://www.gamblingcommission.gov.uk/public-register/regulatory-action/detail/{i}"; b = PLAIN(get(u)); b = b[b.find("Details"): b.find("Related information")]; day = time.strftime("%Y-%m-%d", time.strptime(" ".join(d.groups()), "%d %B %Y"))
        how = "licence_cancelled" if re.search(r"Revoked(?! - Stayed)", o) else "fined" if "Financial penalty" in o and "in lieu" not in o else "settlement" if "in lieu" in o or tag == "Settlement" else "order"
        amt = CUR(" ".join(x for x in re.split(r"(?<=[.])\s", b) if re.search(r"penalty|payment|in lieu|settlement|fine", x)), "\u00a3") if how in ("fined", "settlement") else None
        R[(day, "UK Gambling Commission", re.sub(r"\W", "", n.lower()))] = [day, "UK Gambling Commission", n, how, "Money laundering controls" if re.search(r"money laundering", b, re.I) else "Gambling", amt, u, f"{o}{': failings in money laundering controls and player protection' if re.search('money laundering', b, re.I) and re.search('social responsibility|customer interaction', b, re.I) else ': failings in money laundering controls' if re.search('money laundering', b, re.I) else ''}", "GBP", 1]; st["UK Gambling Commission"] += 1
def mga():
    """Malta Gaming Authority: licences suspended and cancelled, with the Maltese company number."""
    t = html.unescape(re.sub(r"<[^>]+>", "|", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", get("https://www.mga.org.mt/enforcement-register/")))); t = re.sub(r"(\|\s*)+", "|", t)
    for d, x in re.findall(r"\|(\d\d?/\d\d?/20\d\d)[ \u2013-]+([^|]{10,260})\|", t):
        st["mga_read"] += 1; m = re.match(r"(Cancellation|Licences? Cancelled|Suspension|Licences? Suspended|Revocation)\b.*?\b(?:for|of|against) (?!Authorisation|the Authorisation|Licence)(.+)$", re.sub(r"(?:of|for) (?:the )?(?:Authorisation|Licence)s?", "", x))
        if not m: continue
        num = re.search(r"\(\s*C[\s-]?(\d{2,6})\s*\)", m[2]); n = re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", m[2])).strip(" .,"); D, M, Y = d.split("/"); day = f"{Y}-{int(M):02d}-{int(D):02d}"
        if not LEGAL.search(n) and not num or len(n) > 70: st["mga_name_unclear"] += 1; continue
        how = "suspended" if "uspen" in m[1] else "licence_cancelled"
        R[(day, "Malta Gaming Authority", re.sub(r"\W", "", n.lower()))] = [day, "Malta Gaming Authority", n, how, "Gambling", None, "https://www.mga.org.mt/enforcement-register/", f"Gaming licence {'suspended' if how == 'suspended' else 'cancelled'}{f' (company number C {num[1]})' if num else ''}", "EUR", 1, "MT"]; st["Malta Gaming Authority"] += 1
def dpc():
    """Data Protection Commission, Ireland, where most large US technology firms answer for Europe: every fine, and whether it is under appeal. Public bodies are left out."""
    WHO = [(r"location data|google", "Google Ireland Limited"), (r"linkedin", "LinkedIn Ireland Unlimited Company"), (r"^meta|facebook|instagram", "Meta Platforms Ireland Limited"), (r"whatsapp", "WhatsApp Ireland Limited"), (r"tiktok", "TikTok Technology Limited"), (r"twitter", "Twitter International Company"), (r"permanent tsb", "Permanent TSB Public Limited Company"), (r"bank of ireland 365", "The Governor and Company of the Bank of Ireland"), (r"bank of ireland group", "Bank of Ireland Group Public Limited Company")]
    u = "https://www.dataprotection.ie/en/dpc-guidance/decisions/fines"
    for r in re.findall(r"(?s)<tr.*?</tr>", get(u)):
        C = [T(x) for x in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)]; d = re.search(r"(\d\d)/(\d\d)/(20\d\d)", C[0]) if len(C) >= 5 else None; st["dpc_read"] += 1
        if not d: continue
        n = next((b for a, b in WHO if re.search(a, C[1], re.I)), None) or (re.sub(r"\s+", " ", re.sub(r"\(.*?\)| T/A .*", "", C[1])).strip() if LEGAL.search(C[1]) else None)
        if not n: st["dpc_public_body"] += 1; continue
        day = f"{d[3]}-{d[2]}-{d[1]}"; R[(day, "Data Protection Commission, Ireland", re.sub(r"\W", "", n.lower()))] = [day, "Data Protection Commission, Ireland", n, "fined", "Personal data", CUR(C[3], "\u20ac"), u, f"Fined under the EU data protection law{'. Under appeal' if 'ppeal' in C[4] else ''}", "EUR", 1, "IE"]; st["Data Protection Commission, Ireland"] += 1
def fca():
    """Financial Conduct Authority, UK: every fine on a firm since 2013, with the amount and the FCA's own reason. People are left out."""
    now = time.gmtime().tm_year
    for y in range(now - 1 if NEW else 2013, now + 1):
        for r in re.findall(r"(?s)<tr.*?</tr>", get(f"https://www.fca.org.uk/news/news-stories/{y}-fines")):
            C = re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)
            if len(C) < 4: continue
            st["fca_read"] += 1; n = re.sub(r"\s*\((?:formerly|trading|in |previously|and ).*", "", T(C[0]), flags=re.I).strip(" .,*"); d = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", T(C[1])); m = re.search(r"\u00a3\s?([\d,]+(?:\.\d+)?)\s*(m\b|million)?", T(C[2]), re.I)
            if not d or not m: st["fca_not_read"] += 1; continue
            if not (CO.search(n) or re.search(r"(?i)\b(?:bank|building society|society|plc|group|association|company|brokers?|assurance|stanley|chase|suisse|lynch|sachs)\b", n) or len(n.split()) == 1): st["fca_people_left_out"] += 1; continue
            a = re.search(r'href="([^"]+)"', C[0] + C[3]); day = f"{d[3]}-{int(d[2]):02d}-{int(d[1]):02d}"; why = re.sub(r"^This Final Notice refers to |\s*We (?:have )?imposed a financial penalty\.?$", "", T(C[3]))
            N = split(n) if re.search(r" and |, ", n) else [n]; N = [x.rstrip(".") for x in N] if len(N) > 1 else [n]   # one fine on several firms of a group
            for x in N: R[(day, "UK FCA", re.sub(r"\W", "", x.lower()))] = [day, "UK FCA", x, "fined", "Financial services", round(float(m[1].replace(",", "")) * (1e6 if m[2] else 1)), urllib.parse.urljoin("https://www.fca.org.uk", a[1]) if a else f"https://www.fca.org.uk/news/news-stories/{y}-fines", why[:220], "GBP", len(N), "GB"]; st["UK FCA"] += 1
def paid_after(b):
    """What the firm itself pays: the figure after every reduction, and all its fines of the notice together. "\u00a3577,125 (this figure reflects a starting point of \u00a3950,000 ...)", "\u00a31,700,000, adjusted ... to \u00a31,130,500; and ... \u00a3350,000, adjusted ... to \u00a3193,375"."""
    MON = r"\u00a3\s?[\d,.]*\d\s?(?:million|m\b)?"
    k = re.search(r"(?i)(?:financial (?:sanctions?|penalt(?:y|ies))|regulatory penalty|\bfined?\b)(?:(?!\u00a3|\. )[^.]){0,130}" + MON, b)
    if not k: return None
    w = re.split(r"\b(?:Mr|Ms|Mrs|Dr|Non-[Ff]inancial|[Pp]ublished statement|[Ss]evere [Rr]eprimand|[Ss]everely|In addition|towards|[Cc]osts|[Dd]eclaration)\b", b[k.start():k.start() + 1200])[0]
    t = re.search(r"total financial (?:sanction|penalty)[^\u00a3.]{0,30}(" + MON + ")", w)
    if t: return round(CUR(t[1], "\u00a3"))
    M = list(re.finditer(MON, w)); tot, cur = 0, None
    for i, m in enumerate(M):
        v = CUR(m[0], "\u00a3"); gap = w[M[i - 1].end():m.start()] if i else ""; nxt = w[m.end():m.end() + 60]
        if cur is not None:
            if re.search(r"(?:starting point of|(?:discounted|reduced|adjusted)(?: down)? from)\s*$", gap): continue   # what it would have been
            if re.search(r"(?i)adjust|discount|reduc", gap) and re.search(r"\b(?:to|is|payable(?: is)?)\s*$", gap): cur = v; continue
            if re.match(r"\s*and\s*$", gap) and re.match(r"\s*respectively", nxt): break
            if re.match(r"\s*(?:for|on) the (?:[Aa]udit )?[Ee]ngagement [Pp]artner", nxt): break
            tot += cur
        cur = v
    return round(tot + (cur or 0)) or None
def frc():
    """Financial Reporting Council, UK: audit firms sanctioned over their work. Named partners and unnamed accountants are left out."""
    WHO = {"KPMG": "KPMG LLP", "PwC": "PricewaterhouseCoopers LLP", "Ernst and Young (EY)": "Ernst & Young LLP", "Deloitte": "Deloitte LLP", "Grant Thornton": "Grant Thornton UK LLP", "BDO": "BDO LLP", "Forvis Mazars": "Forvis Mazars LLP", "Crowe UK": "Crowe U.K. LLP", "Baker Tilly": "Baker Tilly UK Audit LLP", "Moore Stephens": "Moore Stephens LLP", "UHY Hacker Young": "UHY Hacker Young LLP", "Saffrey Champness": "Saffery LLP", "Haysmacintyre": "haysmacintyre LLP"}
    for r in re.findall(r"(?s)<tr.*?</tr>", get("https://www.frc.org.uk/library/enforcement/enforcement-cases/")):
        C = re.findall(r"(?s)<td[^>]*>(.*?)</td>", r); st["frc_read"] += 1
        if len(C) < 6: continue
        n = re.sub(r"\s*\(formerly.*", "", WHO.get(T(C[0]), T(C[0]))); g = re.search(r'(?s)Imposed Sanctions:.*?href="([^"]+)"[^>]*>\s*(\d{1,2}) (\w+) (20\d\d)', C[4])
        if not g or not re.search(r"\bLLP|Limited|Ltd", n): continue
        day = time.strftime("%Y-%m-%d", time.strptime(f"{g[2]} {g[3][:3]} {g[4]}", "%d %b %Y")); u = urllib.parse.urljoin("https://www.frc.org.uk", g[1]); b = PLAIN(get(u)); k = re.search(r"(?i)(?:sanctions against|sanction|fine)", b); b = b[k.start():k.start() + 5000] if k else b[:5000]
        amt = paid_after(b)
        R[(day, "UK Financial Reporting Council", re.sub(r"\W", "", n.lower()) + T(C[1])[:20])] = [day, "UK Financial Reporting Council", n, "fined" if amt else "sanctioned", "Audit", amt, u, f"Sanctioned over its work on {T(C[1])}", "GBP", 1]; st["UK Financial Reporting Council"] += 1
def rbi():
    """Reserve Bank of India: penalties on banks, lenders and payment firms, and licences or registrations cancelled, from its press releases year by year."""
    base = "https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx"; F = {n: html.unescape(v) for n, v in re.findall(r'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"', get(base))}; now = time.gmtime().tm_year
    for y in range(now if NEW else 2012, now + 1):
        s = ""
        for t in range(5):
            try: s = urllib.request.urlopen(urllib.request.Request(base, data=urllib.parse.urlencode({**F, "hdnYear": str(y), "hdnMonth": "0"}).encode(), headers={**UA, "content-type": "application/x-www-form-urlencoded"}), timeout=120).read().decode("utf8", "ignore"); break
            except Exception: time.sleep(5 * (t + 1))
        day = None
        for d, i, t in re.findall(r"(?s)tableheader[^>]*>(?:\s|<[^>]+>)*([A-Z][a-z]{2} \d{1,2}, \d{4})|href=['\"]?[^'\" >]*prid=(\d+)[^>]*>(.*?)</a>", s):
            if d: day = time.strftime("%Y-%m-%d", time.strptime(d, "%b %d, %Y")); continue
            t = T(t); st["rbi_read"] += 1; m = re.search(r"(?:RBI|Reserve Bank(?: of India)?|Reserve Bank) (?:imposes?|levies) (?:a )?(?:monetary )?penalt(?:y|ies) (?:on|upon) (.+)", t, re.I); c = re.search(r"(?:RBI|Reserve Bank(?: of India)?) cancels (?:the )?(?:banking )?(?:licen[cs]e|certificate of registration|certificate of authori[sz]ation) of (.+)", t, re.I)
            if not day or not (m or c): continue
            n = re.sub(r"\s+(?:under|for|and its|with effect|\u2013|-)\s.*$", "", (m or c)[1]); n = re.sub(r"\s*\([^)]*\)", "", n); n = re.sub(r",\s*(?!(?:Ltd|Limited|Inc)\b).*$", "", n).strip(" .,"); u = f"{base}?prid={i}"
            if re.match(r"(?:two|three|four|five|six|seven|eight|nine|ten|\d+|certain|various|entities)\b", n, re.I) or len(n) < 5 or len(n) > 110: st["rbi_several_at_once"] += 1; continue
            amt = None
            if m:
                b = PLAIN(get(u)); g = re.search(r"penalty of (?:\u20b9|Rs\.?|INR|`)?\s?([\d.,]+)\s*(lakh|crore)?", b, re.I); amt = round(float(g[1].replace(",", "").strip(".") or 0) * {"lakh": 1e5, "crore": 1e7}.get((g[2] or "").lower(), 1)) if g and re.search(r"\d", g[1]) else None
            R[(day, "Reserve Bank of India", re.sub(r"\W", "", n.lower()))] = [day, "Reserve Bank of India", n, "fined" if m else "licence_cancelled", "Banking and payments", amt, u, t[:220], "INR", 1, "IN"]; st["Reserve Bank of India"] += 1
        print("rbi", y, st["Reserve Bank of India"], flush=True)
ES = re.compile(r"\b(?:S\.?\s?A\.?(?:\s?U\.?)?|S\.?\s?L\.?(?:\s?U\.?)?|S\.?\s?C\.?\s?A\.?|SGIIC|S\.?V\.?|A\.?V\.?|EAFI?|SICAV|SGEIC|PLC|Ltd|Limited|LLP|GmbH|AG|N\.?V\.?|B\.?V\.?|S\.?C\.?)(?=\W|$)")
def cnmv():
    """Spain's National Securities Market Commission: published sanctions on companies; people are left out."""
    u = "https://www.cnmv.es/portal/consultas/registrosanciones/verregsanciones.aspx?lang=en&page="; last = None
    for p in range(3 if NEW else 80):
        s = get(u + str(p)); L = re.findall(r"(?s)<tr.*?</tr>", s)[1:]; key = "".join(L)
        if not L or key == last: break
        last = key
        for r in L:
            t = T(r); d = re.match(r"\D*(\d\d)/(\d\d)/(20\d\d)\s+(.*)", t); st["cnmv_read"] += 1
            if not d: continue
            g = re.search(r"(?:impuestas?|graves?|leves?|continuada)\s+a\s+(.*?)(?:\s*\((?:BOE|boe)|\.?$)", d[4]); a = re.search(r'href="([^"]+)"', r); day = f"{d[3]}-{d[2]}-{d[1]}"; sev = "very serious" if "muy grave" in t else "serious" if "grave" in t else "minor"
            for n in re.split(r",\s*(?:y\s+)?(?:a\s+)?(?=do\u00f1?n?a?\s|D\.|D\u00aa)|;|\x01", re.sub(r"((?:\bSA|\bSL|\bSAU|\bSLU|SGIIC|SGEIC|\bAV|\bSV|S\.V\.|A\.V\.|liquidaci\u00f3n)\.?)(?:,\s+(?=(?!SGIIC|SGEIC|S\.?V|A\.?V|S\.?A|S\.?L|PFP|EAF|en liq)[A-Z\u00c1\u00c9\u00cd\u00d3\u00da])|,?\s+y\s+(?:a\s+)?(?:las?\s+entidad(?:es)?\s+)?)", "\\1\x01", g[1]) if g else ""):
                n = re.sub(r"^(?:a\s+|la\s+(?:entidad|sociedad)\s+|las?\s+|don\s|do\u00f1a\s)", lambda m: "\x00" if m[0].startswith("do") else "", n.strip(" .,")).strip()
                if n.startswith("\x00") or not ES.search(n) or not 5 < len(n) < 90: continue
                R[(day, "Spain, National Securities Market Commission", re.sub(r"\W", "", n.lower()))] = [day, "Spain, National Securities Market Commission", n, "fined", "Securities", None, urllib.parse.urljoin("https://www.cnmv.es/portal/consultas/registrosanciones/", html.unescape(a[1])) if a else u + "0", f"Sanctioned for {sev} breaches of securities law", "EUR", 1, "ES"]; st["Spain, National Securities Market Commission"] += 1
def cysec():
    """Cyprus Securities and Exchange Commission: fines, settlements, licences suspended or withdrawn, cautions and trading halts. A withdrawal can be at the firm's own wish and is worded so."""
    A = "Cyprus Securities and Exchange Commission"; seen = set(); mon = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    for p in range(1, (3 if NEW else 90) + 1):
        t = re.sub(r"(\|\s*)+", "|", html.unescape(re.sub(r"<[^>]+>", "|", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", get(f"https://www.cysec.gov.cy/en-GB/public-info/decisions/?page={p}")))))
        C = re.findall(r"\|([^|]{3,300})\|Announcement Date:\|([^|]*)\|Board Decision  ?Date:\|([^|]*)\|Regarding:\|([^|]*)\|Legislation:\|([^|]*)\|Subject:\|([^|]*)\|", t); key = str(C)
        if not C or key in seen: break
        seen.add(key)
        for _, a, b, who, law, sub in C:
            st["cysec_read"] += 1; sub = re.sub(r"\s+", " ", sub).strip(); who = re.sub(r"\s+", " ", who).strip(); g = re.search(r"(\d{1,2}) (\w{3})\w*\.? (20\d\d)", b) or re.search(r"(\d{1,2}) (\w{3})\w*\.? (20\d\d)", a)
            if not g or g[2] not in mon or re.search(r"annulled|recall of|revocation of|exception from|influence exercised|continuance|extension|prohibition|^violation", sub, re.I) or re.search(r"board of directors|\bMrs?\b|\bMessrs", who, re.I): st["cysec_other"] += 1; continue
            day = f"{g[3]}-{mon.index(g[2]) + 1:02d}-{int(g[1]):02d}"; m = re.search(r"\u20ac\s*(\d{1,3}(?:[.,\s]\d{3})+|\d+)", sub); amt = int(re.sub(r"\D", "", m[1])) if m else None; who = re.sub(r"\s*\((?:available|auditors)[^)]*\)", "", who)
            how = "settlement" if re.search("settlement", sub, re.I) else "fined" if amt else "order" if re.search(r"suspension of trading|caution|administrative sanctions", sub, re.I) else "suspended" if re.search("suspension", sub, re.I) else "withdrawn" if re.search("withdrawal", sub, re.I) else None
            if not how: st["cysec_other"] += 1; continue
            for n in re.split(r"(?<=Ltd),\s+|(?<=Plc),\s+|(?<=Limited),\s+|(?<=Ltd) (?:and|\u03ba\u03b1\u03b9) |(?<=Plc) (?:and|\u03ba\u03b1\u03b9) ", who):
                n = n.strip(" .,")
                if LEGAL.search(n) and 5 < len(n) < 90: R[(day, A, re.sub(r"\W", "", n.lower()) + how)] = [day, A, n, how, "Trading in its shares suspended by the regulator" if "trading" in sub.lower() else "Investment services", amt, "https://www.cysec.gov.cy/en-GB/public-info/decisions/", re.sub(r"\u20ac.*$", "", sub).strip() or "Fine", "EUR", 1, "CY"]; st[A] += 1
def fi_se():
    """Finansinspektionen, Sweden: warnings, fines and licences withdrawn, with the company's full name from the decision's summary."""
    A = "Finansinspektionen, Sweden"
    for y in ([time.gmtime().tm_year] if NEW else range(2010, time.gmtime().tm_year + 1)):
        s = get(f"https://www.fi.se/en/published/sanctions/financial-firms/?year={y}")
        for u, t, rest in re.findall(r'(?s)<a[^>]*href="(/en/published/sanctions/financial-firms/\d{4}/[^"]+)"[^>]*>(.*?)</a>(.*?)(?=<a[^>]*href="/en/published/sanctions/financial-firms/\d{4}/|</main|$)', s):
            t = T(t); x = PLAIN(rest); d = re.search(r"20\d\d-\d\d-\d\d", x); st["fi_se_read"] += 1; g = re.search(r"(?:whether|that|of|examined|review of|investigated) ([A-Z\u00c5\u00c4\u00d6][^.()]{2,80}?)(?: \((?!publ)| \(publ\)|,? (?:has|have|had|was|is|did|complied))", x)
            if not d or not re.search(r"fine|warning|remark|withdraw|revok|licen[cs]e|sanction|order", t, re.I): continue
            n = g[1].strip() if g else re.split(r" rec[ei]+ves | is | must | loses | fined| has | gets | issued", t)[0]; u = "https://www.fi.se" + u
            if len(n) < 4 or len(n.split()) > 9: st["fi_se_name_unclear"] += 1; continue
            b = PLAIN(get(u)); w = re.search(r"(?:fine|penalty)[^.]{0,80}?SEK ([\d.,]+)\s*(million|billion)?", b, re.I); amt = round(float(w[1].replace(",", "").strip(".")) * {"million": 1e6, "billion": 1e9}.get((w[2] or "").lower(), 1)) if w and re.search(r"\d", w[1]) else None
            if re.search(r"reinstated|authority\b|agency\b", t, re.I): continue
            n = re.sub(r"^(FI (?:withdraws|revokes) the authorisation of|Withdrawn authorisation for|FI withdraws authorisation for) |\u2019s?$| shall pay.*$", "", n); first = re.escape(n.split()[0]); full = collections.Counter(m.strip() for m in re.findall(r"(" + first + r"(?: [A-Z\u00c5\u00c4\u00d6&(][\w\u00c0-\u017f&().-]*){0,5}? (?:AB|Aktiebolag|Bank AB|Ltd|Inc)(?: \(publ\))?)(?![\w])", b) + re.findall(r"((?:[A-Z\u00c5\u00c4\u00d6][\w\u00c0-\u017f&-]* ){0,3}(?:AB|Aktiebolag|Livf\u00f6rs\u00e4kringsaktiebolaget|Medlemsbank) " + first + r"(?: [A-Z][\w\u00c0-\u017f]*){0,2})(?![\w])", b))
            if full and not LEGAL.search(n) and not re.search(r"\bAB\b|aktiebolag|\u00f6msesidig", n, re.I): n = re.sub(r" \(publ\)$", "", full.most_common(1)[0][0])
            how = "licence_cancelled" if re.search(r"withdraw|revok|loses", t, re.I) else "fined" if amt or re.search("fine", t, re.I) else "order"
            R[(d[0], A, re.sub(r"\W", "", n.lower()))] = [d[0], A, n, how, "Financial services", amt if how == "fined" else None, u, t[:200].replace("recieves", "receives"), "SEK", 1, "SE"]; st[A] += 1
def banks():
    """Firms barred from contracts paid for by the development banks (World Bank, Asian, African, European and Inter-American), from the Inter-American Development Bank's open data (CC BY 4.0), which carries the others' bans too."""
    import csv, io, pycountry
    WHO = {"WBG": "World Bank Group", "ADB": "Asian Development Bank", "EBRD": "European Bank for Reconstruction and Development", "AfDB": "African Development Bank", "IDB": "Inter-American Development Bank"}
    ALT = {"Vietnam": "VN", "Bolivia": "BO", "Venezuela": "VE", "Tanzania": "TZ", "Turkey": "TR", "Russia": "RU", "Laos": "LA", "Iran": "IR", "Syria": "SY", "Moldova": "MD", "Kosovo": "XK", "South Korea": "KR", "Korea": "KR", "Ivory Coast": "CI", "Cote d'Ivoire": "CI", "Congo": "CG", "Democratic Republic of the Congo": "CD", "Palestine": "PS", "Macedonia": "MK", "Czech Republic": "CZ", "Taiwan": "TW", "Hong Kong": "HK", "UK": "GB", "USA": "US", "Trinidad & Tobago": "TT", "Cape Verde": "CV", "Swaziland": "SZ"}
    def iso(n):
        n = n.strip()
        if n in ALT: return ALT[n]
        try: return pycountry.countries.lookup(n).alpha_2
        except LookupError:
            try: return pycountry.countries.search_fuzzy(n)[0].alpha_2
            except LookupError: return None
    d = get("https://data.iadb.org/datastore/dump/cd0bd9ac-18c6-44bc-8592-9be468c2efd9?bom=True&format=csv").lstrip("\ufeff")
    for r in csv.DictReader(io.StringIO(d)):
        st["bank_bans_read"] += 1; n = re.sub(r"\s+", " ", r["Title"]).strip(); f = r["From"][:10]; to = r["To"][:10] if re.match(r"\d{4}", r["To"]) else None; why = r["Prohibited Practice"].strip().lower()
        if r["Entity"] != "Firm" or not re.match(r"\d{4}-", f) or len(n) < 4 or r["Tipo de sancion del BID"].startswith("Letter"): continue
        b = WHO.get(r["Source"].split(" ")[0], "Inter-American Development Bank"); c = iso(r["Nationality"] or r["Country"]); st["ban_without_country"] += not c
        R[(f, b, re.sub(r"\W", "", n.lower()))] = [f, b, n, "debarred", why or None, None, "https://data.iadb.org/dataset/dataset-of-sanctioned-firms-and-individuals", f"Barred from contracts paid for by the development banks, from {f} {'until ' + to if to else 'with no end date'}{', for ' + why if why else ''}", "USD", 1, c, to]; st[b] += 1
def ofac():   # the US Treasury's own yearly tables of penalties and settlements; US government work. Rows on a person are left out
    at = "https://ofac.treasury.gov/civil-penalties-and-enforcement-information"; s = get(at); P = {at: s}
    for y in range(2003 if not NEW else time.gmtime().tm_year - 1, time.gmtime().tm_year): u = f"{at}/{y}-enforcement-information"; P[u] = get(u)   # one page a year
    for base, s in P.items():
        for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", s):
            C = re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r); d = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", T(C[0])) if C else None
            if not d or len(C) < 4: continue
            n = T(C[1]); a = re.search(r'href="([^"]+)"', r); m = re.sub(r"[^\d.]", "", T(C[-1])); st["ofac_read"] += 1
            if not n or re.match(r"(?i)(an? )?(individual|person)", n) or not CO.search(n) and not re.search(r"\b[A-Z]{3,}\b", n): st["ofac_left_out"] += 1; continue
            add(f"{d[3]}-{int(d[1]):02d}-{int(d[2]):02d}", "US Treasury OFAC", split(re.sub(r"(?i)\s+on behalf of .*$", "", n)) or [n], "settlement", "Sanctions", float(m) if m else None, urllib.parse.urljoin(base, a[1]) if a else base, f"{n}: penalty or settlement for breaches of US sanctions")
E_ = {"banks": banks, "ofac": ofac, "eu": eu, "sec": lambda: (sec("litigation-releases", "charged_or_sued", "US Securities and Exchange Commission"), sec("administrative-proceedings", "order", "US Securities and Exchange Commission")), "cftc": cftc, "cfpb": cfpb, "nydfs": nydfs, "fintrac": fintrac, "ecb": ecb, "fincen": fincen, "hkma": hkma, "sfc_hk": sfc_hk, "jfsa": jfsa, "hmrc": hmrc, "gc": gc, "mga": mga, "dpc": dpc, "fca": fca, "frc": frc, "rbi": rbi, "cnmv": cnmv, "cysec": cysec, "fi_se": fi_se}
if __name__ == "__main__":
    for k in (os.environ.get("ONLY") or "banks ofac sec cftc cfpb nydfs fintrac eu hkma sfc_hk jfsa hmrc gc mga dpc fca frc cnmv rbi cysec fi_se").split(): E_[k](); print(k, len(R), flush=True)
    if os.environ.get("LOCAL"): json.dump(list(R.values()), open(os.environ["LOCAL"], "w")); print(dict(st)); sys.exit()
    if NEW or os.environ.get("ONLY"):
        old = gzip.decompress(store.get("src/notices/regulator_actions.jl.gz") or gzip.compress(b"")).decode().split("\n"); was, now_ = (collections.Counter(x) for x in ([json.loads(l)[1] for l in old if l], [r[1] for r in R.values()]))
        whole = set() if NEW else {a for a in now_ if now_[a] >= 0.7 * was[a]}   # an authority read again from the start replaces what was held, so a name that was read wrongly does not stay
        for l in old:
            if l and json.loads(l)[1] in whole: continue
            if l and ('"debarred"' not in l or not st["bank_bans_read"]) and ('"UK HM Revenue and Customs"' not in l or not st["hmrc_read"]): r = json.loads(l); R.setdefault((r[0], r[1], re.sub(r"\W", "", r[2].lower())), r)
    import case_outcomes; case_outcomes.apply(R, store, st)   # how each case ended, so a dropped case is never shown as a charge
    store.put("src/notices/regulator_actions.jl.gz", gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in sorted(R.values(), key=lambda r: r[0], reverse=True)).encode())); print("actions", len(R), dict(st), flush=True)
