"""Gambling websites that governments have blocked or named as unlicensed, read from each regulator's own published list (one read a day is enough):
Belgium, Colombia, Croatia, Cyprus, Czechia, Estonia, France (court list), Greece, Isle of Man, Italy, Latvia, Malta, Moldova, North Macedonia, Norway, Slovakia, Switzerland (two authorities), Tobique.
Greece, Slovakia and Latvia also name the company behind a site or an operator; Slovakia and Czechia publish the bank accounts barred from taking the money.
Kept: the web address, the country, the day, the company named. Not kept: support e-mail addresses, profiles of people, names that are not a company's.
Not read, because the site refuses machines or does not answer: Poland, Australia, Lithuania, Denmark, Romania, Bulgaria, Hungary, Uruguay. Prints counts only.
Output: src/watchlists/blocked/<256 files>.json.gz {address: [[list, day, company, day removed, page]]}, co/<256 files>.json.gz {company key: {n, sites}}, name/<256 files>.json.gz {name in the address: [how many, lists, addresses]}, about.json.gz (the lists, the accounts, the blocked companies)."""
import collections, csv, datetime, gzip, hashlib, html, io, json, os, re, subprocess, sys, time, urllib.parse, urllib.request
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0 (data@buckinghamcapitalconsulting.com)"}; RAW = os.environ.get("BS_RAW"); TODAY = time.strftime("%Y-%m-%d")
def get(url, name=None):
    if RAW and name and os.path.exists(f"{RAW}/{name}"): return open(f"{RAW}/{name}", "rb").read()
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r: return r.read()
        except Exception as e: err = e; time.sleep(15)
    raise err
def link(page, rx, base):   # the newest file a page offers
    m = re.search(rx, page); return urllib.parse.urljoin(base, html.unescape(m.group(1))) if m else None
txt = lambda b: b.decode("utf-8", "replace"); H = re.compile(r"^(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?\.)+[a-z][a-z0-9-]{1,22}$")
SHARED = re.compile(r"(^|\.)(facebook|instagram|twitter|x|youtube|tiktok|telegram|whatsapp|google|apple|microsoft|github|reddit|linkedin|pinterest|medium|wordpress|blogspot|twitch|discord|kick|bit|t|goo|linktr|youtu|fb|amazonaws|cloudfront|vercel|netlify|web|pages|workers)\.(com|me|gg|ly|gl|ee|be|app|dev|io|org|net|tv)$")
D = collections.defaultdict(dict); L = {}; st = collections.Counter(); FIRM = re.compile(r"\b(ltd|limited|ltda|n\.?\s?v|b\.?\s?v|s\.?\s?r\.?\s?l|s\.?\s?a|inc|incorporated|corp|corporation|llc|plc|gmbh|ag|a\.?\s?s|o[uü]|s\.?\s?r\.?\s?o|lp|llp|l\.?p|s\.?\s?l|s\.?\s?a\.?\s?r\.?\s?l|sarl|co|company|group|sro|aps|ab|oy|sia|uab|pte|pty|e\.?a\.?d|ood|d\.?o\.?o|spa|s\.?p\.?a|foundation|trust|casino|gaming|entertainment|holdings?|enterprises?|international|ventures?|solutions?|technolog\w+|media|services?)\b\.?", re.I)
def host(x):
    x = html.unescape(str(x or "")).strip().strip('"\'“”,;').lower().replace("\u200b", "").replace("[.]", "."); x = re.sub(r"^[a-z]+:/{1,3}", "", x); h, _, p = x.partition("/"); h = re.sub(r":\d+$", "", h.split("?")[0].split("#")[0]).strip(". "); h = re.sub(r"^www\d?\.", "", h)
    try: h = h.encode("idna").decode() if re.search(r"[^\x00-\x7f]", h) else h
    except UnicodeError: return None, None
    if not H.match(h): return None, None
    p = p.split("#")[0].strip(); return h, ("/" + p)[:80] if len(p) > 1 and not re.match(r"(index|home|main|default)(\.\w+)?/?$|[a-z]{2}(-[a-z]{2})?/?$", p) else None
def firm(x):   # the company as the regulator writes it; "unknown provider" and a person's own name are not kept
    x = re.sub(r"\s+", " ", str(x or "").replace("\xa0", " ")).strip(" ,;-"); return x[:140] if len(x) > 3 and re.search(r"[A-Za-z]{3}", x) and FIRM.search(x) and not re.search("γνωστος|unknown|neznám", x, re.I) else None
def day(x):
    if isinstance(x, (datetime.datetime, datetime.date)): return x.strftime("%Y-%m-%d")
    s = str(x or ""); m = re.search(r"(\d{4})-(\d\d)-(\d\d)", s) or None
    if m: return m.group(0)
    m = re.search(r"\b(\d{1,2})[./](\d{1,2})[./](20\d\d)", s); return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m and int(m.group(2)) < 13 else None
def put(k, addr, on=None, co=None, off=None):
    h, p = host(addr)
    if not h: st["not an address"] += 1; return
    if SHARED.search(h): st["a page on a shared platform, left out"] += 1; return
    r = [k, day(on), firm(co), day(off), p]; old = D[h].get(k)
    if old and (old[4] is None or p): r = [k, min(filter(None, (old[1], r[1])), default=None), old[2] or r[2], old[3] and r[3], old[4]]
    D[h][k] = r
def lst(k, country, by, kind, url, says, f):   # one list; a list that fails or comes back short is named and left as it was
    n = sum(k in v for v in D.values())
    try: f()
    except Exception as e: print("NOT READ", k, type(e).__name__, str(e)[:120], flush=True); return
    n = sum(k in v for v in D.values()) - n; L[k] = {"country": country, "by": by, "kind": kind, "url": url, "says": says, "read": TODAY, "sites": n}; print(f"{k:4} {n:6}", flush=True)
def sheet(b):
    import openpyxl
    return openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True).worksheets
def pdf(b):
    open("/tmp/_bs.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", "/tmp/_bs.pdf", "-"], capture_output=True, text=True).stdout
def body(b): return html.unescape(re.sub(r"<[^>]+>", "\n", re.sub(r"<(script|style|header|footer|nav).*?</\1>", " ", txt(b), flags=re.S)))
OWN = re.compile(r"(gamingcommission|isleofman|isleofmangsc|gov|mga\.org|thetgc|admin|anj|gespa|esbk|begambleaware|gamcare|gamblingtherapy|example|gamblersanonymous|w3|google|schema)\.(be|im|com|mt|ca|ch|fr|org|uk|mk|net|eu)$|\.gov\.|(^|\.)(gov|admin)\.")
def words(k, t, on=None):
    for m in re.finditer(r"(?<![@\w.-])((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,18})(?![\w@-])", t, re.I):
        h = m.group(1).lower()
        if not OWN.search(h) and not re.search(r"\.(png|jpe?g|svg|gif|pdf|css|js|html?|php|webp|docx?|xlsx?|min|menu|default|gada|gadu|datumam|panta|maija)$", h): put(k, h, on)
ACC = []; FIRMS = []
def italy():
    p = txt(get("https://www.adm.gov.it/portale/siti-web-inibiti-giochi", "it.html")); u = link(p, r'href="([^"]*elenco_siti_inibiti_giochi\.txt[^"]*)"', "https://www.adm.gov.it")
    for x in txt(get(u, "it.txt")).split(): put("IT", x)
def cyprus():
    for x in txt(get("https://nba.gov.cy/wp-content/uploads/BlockingListLatest.txt", "cy.txt")).splitlines():
        if x.strip() and x[0] != "#": put("CY", x)
def colombia():
    p = txt(get("https://www.coljuegos.gov.co/documentos/212657/gerencia-control-operaciones-ilegales/", "co.html")); m = re.search(r'href="([^"]+idFile=\d+)"[^>]*>[^<]*Publicaci[^<]*\.zip', p, re.S) or re.search(r'href="([^"]+idFile=\d+)"[^>]*>(?:(?!</a>).)*Publicaci', p, re.S)
    import zipfile; z = zipfile.ZipFile(io.BytesIO(get(html.unescape(m.group(1)) if m else "", "co.zip")))
    for x in txt(z.read(z.namelist()[0])).splitlines(): put("CO", x)
def moldova():
    p = txt(get("https://www.asp.gov.md/ro/date-deschise/jocuri-de-noroc-nu-autorizate", "md.html")); u = link(p, r'href="([^"]*neautorizate[^"]*\.xlsx[^"]*)"', "https://www.asp.gov.md")
    for r in sheet(get(u, "md.xlsx"))[0].iter_rows(values_only=True):
        if len(r) > 1 and r[1] and str(r[0]).strip().isdigit():
            for x in re.split(r"[\s,;]+", str(r[1])):
                if "." in x: put("MD", x, r[2] if len(r) > 2 else None)
def greece():
    for r in sheet(get("https://hgc.gov.gr/wp-content/uploads/blacklist.xlsx", "gr.xlsx"))[0].iter_rows(min_row=3, values_only=True):
        if r[3] or r[2]: put("GR", r[3] or r[2], (re.search(r"/\s*(\d{1,2}\.\d{1,2}\.20\d\d)", str(r[7] or "")) or [None, r[6]])[1], r[4])
def czechia():
    p = txt(get("https://mf.gov.cz/cs/kontrola-a-regulace/hazardni-hry/blokace-nepovolenych-internetovych-her/verejna-cast-seznamu-nepovolenych-internetovych-he/zverejnovane-udaje-ze-seznamu-nepovolenych-interne-66303", "cz.html")); u = link(p, r'href="([^"]*Seznamu-nepovolenych[^"]*\.csv)"', "https://mf.gov.cz")
    for r in csv.reader(io.StringIO(get(u, "cz.csv").decode("cp1250", "replace")), delimiter=";"):
        if len(r) < 8: continue
        if r[1] and r[0].startswith("Internet"): put("CZ", r[1], r[6], None, r[7])
        elif r[4] and "et" in r[0]: ACC.append(["CZ", re.sub(r"\s", "", r[4]).upper(), day(r[6]), day(r[7]), None])
def slovakia():
    p = txt(get("https://www.urhh.sk/urad/dozor-a-kontrola/zakazane-ponuky/zoznam-zakazanych-ponuk/", "sk.html")); u = link(p, r'href="([^"]*zoznam_zakazanych_ponuk_\d+\.CSV)"', "https://www.urhh.sk")
    for r in csv.reader(io.StringIO(get(u, "sk.csv").decode("utf-8-sig", "replace"))):
        if len(r) < 9: continue
        if r[1].strip() and "." in r[1]: put("SK", r[1], r[7], r[4].split("\n")[0], r[8])
        m = re.search(r"\b([A-Z]{2}\d{2}[A-Z0-9]{10,30})\b", re.sub(r"\s", "", r[5]).replace("/BIC", " /BIC"))
        if m: ACC.append(["SK", m.group(1), day(r[7]), day(r[8]), None])
def croatia():
    p = txt(get("https://porezna-uprava.gov.hr/hr/nedozvoljeno-obavljanje-gospodarske-aktivnosti-putem-interneta/3984", "hr.html")); u = link(p, r'href="([^"]*\.xlsx[^"]*)"', "https://porezna-uprava.gov.hr"); q = urllib.parse.urlsplit(u)
    for r in sheet(get(q._replace(path=urllib.parse.quote(urllib.parse.unquote(q.path))).geturl(), "hr.xlsx"))[0].iter_rows(min_row=2, values_only=True):
        if len(r) > 1 and r[1]: put("HR", r[1], r[2] if len(r) > 2 else None)
def latvia():
    p = txt(get("https://www.vid.gov.lv/lv/bloketie-komersanti", "lv.html")); F = re.findall(r'href="([^"]*/media/\d+/download[^"]*)"[^>]*>(.*?)</a>', p, re.S); at = lambda w: next((urllib.parse.urljoin("https://www.vid.gov.lv", html.unescape(h)) for h, a in F if w in re.sub(r"<[^>]+>|\s+", " ", a)), None); on = None
    for x in txt(get(at("domēni"), "lv2.bin")).splitlines(): put("LV", x)
    for x in pdf(get(at("vietnes"), "lv1.bin")).splitlines():
        m = re.match(r"\s*(20\d\d)\.(\d\d)\.(\d\d)\.?\s*$", x)
        if m: on = "-".join(m.groups()); continue
        w = x.split()
        if w and on and "@" not in w[0] and "." in w[0]: put("LV", w[0], on)
    for r in sheet(get(at("žurnāls"), "lv_companies.xlsx"))[0].iter_rows(min_row=4, values_only=True):
        if len(r) > 4 and r[1] and firm(r[1]): d = re.search(r"(20\d\d)\.\s?gada\s+(\d+)\.\s?(\w+)", str(r[4])); mo = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "mai": 5, "jūn": 6, "jūl": 7, "aug": 8, "sep": 9, "okt": 10, "nov": 11, "dec": 12}.get((d.group(3) if d else "")[:3].lower()); FIRMS.append(["LV", firm(r[1]), re.sub(r"\s+", " ", str(r[3] or "")).strip()[:80] or None, f"{d.group(1)}-{mo:02d}-{int(d.group(2)):02d}" if mo else None])
def swiss_esbk():
    p = txt(get("https://www.esbk.admin.ch/en/unauthorised-online-games", "ch.html")); u = link(p, r'href="([^"]*sperrliste-[^"]*\.pdf)"', "https://www.esbk.admin.ch")
    for x in pdf(get(u, "ch.pdf")).splitlines():
        m = re.match(r"\s*(\S+\.\S+)\s+(\d{1,2}\.\d{1,2}\.20\d\d)\s*$", x)
        if m: put("CH", m.group(1), m.group(2))
def swiss_gespa():
    p = txt(get("https://gespa.ch/en/fighting-illegal-gambling/access-blocking", "../gespa.html")); u = link(p, r'href="([^"]*gespa_blocklist_\d+\.pdf)"', "https://gespa.ch")
    for x in pdf(get(u, "gespa.pdf")).splitlines():
        for w in x.split():
            if "." in w and host(w)[0] and not OWN.search(host(w)[0]): put("CHG", w)
def estonia():
    p = txt(get("https://www.emta.ee/en/business-client/registration-business/gambling-operators/blocked-gambling-websites", "ee.html")); u = link(p, r'href="([^"]*blokeeritud[^"]*\.csv)"', "https://www.emta.ee")
    for x in get(u, "ee.csv").decode("utf-8-sig", "replace").splitlines(): put("EE", x.split(";")[-1])
def norway():
    p = txt(get("https://lottstift.no/for-spillere/blokkering-av-ulovlige-pengespillsider/", "no.html")); u = link(p, r'href="([^"]*[Bb]lokkerte-nettsteder[^"]*\.csv)"', "https://lottstift.no")
    for x in get(u, "no.csv").decode("utf-8-sig", "replace").splitlines()[1:]: put("NO", x.split(";")[0])
def france():
    for x in pdf(get("https://anj.fr/sites/default/files/2026-01/Liste%20blocages%20judiciaires.pdf", "fr.pdf")).splitlines():
        m = re.match(r"\s*\d+\s+(\S+\.\S+)\s+\d\d/\d+", x)
        if m: put("FR", m.group(1))
lst("IT", "Italy", "Customs and Monopolies Agency", "blocked", "https://www.adm.gov.it/portale/siti-web-inibiti-giochi", "Internet providers in Italy must block it", italy)
lst("CO", "Colombia", "Coljuegos", "blocked", "https://www.coljuegos.gov.co/documentos/212657/gerencia-control-operaciones-ilegales/", "Internet providers in Colombia must block it", colombia)
lst("CY", "Cyprus", "National Betting Authority", "blocked", "https://nba.gov.cy/wp-content/uploads/BlockingListLatest.txt", "Internet providers in Cyprus must block it", cyprus)
lst("MD", "Moldova", "Public Services Agency", "blocked", "https://www.asp.gov.md/ro/date-deschise/jocuri-de-noroc-nu-autorizate", "On the list of unauthorised gambling websites of Moldova", moldova)
lst("GR", "Greece", "Hellenic Gaming Commission", "blocked", "https://hgc.gov.gr/wp-content/uploads/blacklist.xlsx", "On the list of unlicensed gambling providers of Greece, which internet providers and banks must refuse", greece)
lst("LV", "Latvia", "State Revenue Service", "blocked", "https://www.vid.gov.lv/lv/bloketie-komersanti", "Internet providers in Latvia must block it", latvia)
lst("CZ", "Czechia", "Ministry of Finance", "blocked", "https://mf.gov.cz/cs/kontrola-a-regulace/hazardni-hry/blokace-nepovolenych-internetovych-her", "On the list of unauthorised internet games of Czechia", czechia)
lst("CH", "Switzerland", "Federal Gaming Board", "blocked", "https://www.esbk.admin.ch/en/unauthorised-online-games", "Internet providers in Switzerland must block it", swiss_esbk)
lst("CHG", "Switzerland", "Gespa, the cantons' gambling authority", "blocked", "https://gespa.ch/en/fighting-illegal-gambling/access-blocking", "Internet providers in Switzerland must block it", swiss_gespa)
lst("EE", "Estonia", "Tax and Customs Board", "blocked", "https://www.emta.ee/en/business-client/registration-business/gambling-operators/blocked-gambling-websites", "Internet providers in Estonia must block it", estonia)
lst("HR", "Croatia", "Tax Administration, Ministry of Finance", "blocked", "https://porezna-uprava.gov.hr/hr/nedozvoljeno-obavljanje-gospodarske-aktivnosti-putem-interneta/3984", "Its operator is under an order to stop offering gambling in Croatia", croatia)
lst("SK", "Slovakia", "Gambling Regulatory Authority", "blocked", "https://www.urhh.sk/urad/dozor-a-kontrola/zakazane-ponuky/zoznam-zakazanych-ponuk/", "On the list of prohibited offers of Slovakia", slovakia)
lst("BE", "Belgium", "Belgian Gaming Commission", "blocked", "https://www.gamingcommission.be/en/gaming-commission/illegal-games-of-chance/list-of-illegal-gambling-sites", "On the list of illegal gambling websites of Belgium", lambda: words("BE", body(get("https://www.gamingcommission.be/en/gaming-commission/illegal-games-of-chance/list-of-illegal-gambling-sites", "be.html"))))
lst("MK", "North Macedonia", "Ministry of Digital Transformation", "blocked", "https://notice.mdt.gov.mk/", "Internet providers in North Macedonia must block it", lambda: words("MK", body(get("https://notice.mdt.gov.mk/", "mk.html"))))
lst("NO", "Norway", "Norwegian Gambling Authority", "blocked", "https://lottstift.no/for-spillere/blokkering-av-ulovlige-pengespillsider/", "Internet providers in Norway must block it", norway)
lst("FR", "France", "National Gaming Authority, court orders", "blocked", "https://anj.fr/sites/default/files/2026-01/Liste%20blocages%20judiciaires.pdf", "Blocked in France by order of a court", france)
lst("MT", "Malta", "Malta Gaming Authority", "false claim", "https://www.mga.org.mt/player-hub/unauthorised-urls/", "The Malta Gaming Authority says it has no connection with this website and no licence covers it", lambda: words("MT", body(get("https://www.mga.org.mt/player-hub/unauthorised-urls/", "mt.html"))))
lst("IM", "Isle of Man", "Gambling Supervision Commission", "false claim", "https://www.isleofmangsc.com/gambling/unlicensed-gambling-websites/", "Named by the Isle of Man regulator as not licensed there", lambda: words("IM", body(get("https://www.isleofmangsc.com/gambling/unlicensed-gambling-websites/", "im.html"))))
lst("TQ", "Tobique First Nation, Canada", "Tobique Gaming Commission", "false claim", "https://thetgc.ca/unlicensed-sites/", "Named by the Tobique regulator as claiming a licence it does not hold", lambda: words("TQ", body(get("https://thetgc.ca/unlicensed-sites/", "ca.html"))))
FLOOR = {"IT": 9000, "CO": 50000, "CY": 15000, "MD": 15000, "GR": 14000, "LV": 3500, "CZ": 3000, "CH": 1500, "CHG": 500, "EE": 1500, "HR": 1500, "SK": 900, "BE": 700}
short = [k for k, n in FLOOR.items() if L.get(k, {}).get("sites", 0) < n]
if short: print("SHORT, not saved:", short); sys.exit(1)
key = lambda n: re.sub(r"[^A-Z0-9 ]", "", re.sub(r"\b(N) V\b|\b(B) V\b", lambda m: (m.group(1) or m.group(2)) + "V", re.sub(r"[.,'’()/-]+", " ", n.upper()))).split()
def ckey(n): return " ".join({"LIMITED": "LTD", "NV": "NV", "INCORPORATED": "INC", "CORPORATION": "CORP"}.get(w, w) for w in key(re.sub(r"\b([A-Z])\.\s?(?=[A-Z]\b)", r"\1", n.upper())))
sh = lambda x: hashlib.sha256(x.encode()).hexdigest()[:2]; A = collections.defaultdict(dict); C = collections.defaultdict(dict); names = {}
FORM = re.compile(r"\b(ltd|limited|n\.?\s?v|b\.?\s?v|s\.?\s?r\.?\s?l|s\.?a|inc|corp|corporation|llc|plc|gmbh|o[uü]|s\.?r\.?o|l\.?p|llp|s\.?l|sarl)\b\.?\s*$", re.I)
def firms(n):   # two companies written in one field ("MEDIUM RARE N.V., MEDIUM RARE LIMITED") are two companies
    p = [x.strip(" ,;-") for x in re.split(r",\s+|;\s*|\s+/\s+|\n", n)]; return p if len(p) > 1 and all(FORM.search(x) for x in p) else [n]
for h, v in D.items():
    A[sh(h)][h] = [r[:5] if r[4] else r[:4] if r[3] else r[:3] if r[2] else r[:2] if r[1] else r[:1] for r in v.values()]
    for r in v.values():
        for f in firms(r[2]) if r[2] and not r[3] else []:
            k = ckey(f)
            if k: names.setdefault(k, f); C[sh(k)].setdefault(k, {"n": f, "s": []})["s"].append([h, r[0], r[1]])
# Latvia's list of barred companies gives country and register number: kept beside the name, so that a company of the same name elsewhere is not taken for it
LAND = {"CURACAO": "CW", "CURAÇAO": "CW", "MALTA": "MT", "CYPRUS": "CY", "GIBRALTAR": "GI", "ISLE OF MAN": "IM", "LIELBRITĀNIJA": "GB", "UNITED KINGDOM": "GB", "ALDERNEY": "GG", "AUSTRIA": "AT", "BELIZE": "BZ", "ĪRIJA": "IE", "IRELAND": "IE", "IGAUNIJA": "EE", "ESTONIA": "EE", "BELGIUM": "BE", "ANTIGUA": "AG", "ANGUILLA": "AI", "LIETUVA": "LT", "LITHUANIA": "LT", "ITĀLIJA": "IT", "PANAMA": "PA", "DĀNIJA": "DK", "COSTA RICA": "CR", "ZVIEDRIJA": "SE", "SOMIJA": "FI", "SEYCHELLES": "SC", "GEORGIA": "GE", "CANADA": "CA", "AUSTRALIA": "AU"}
for l, n, reg, on in FIRMS:
    u = (reg or "").upper(); c = next((v for k, v in LAND.items() if k in u), None); num = re.sub(r"^NR\.?\s*", "", (reg or "").split(",")[0].strip(), flags=re.I).strip() or None
    for f in firms(n):
        k = ckey(f)
        if k: names.setdefault(k, f); C[sh(k)].setdefault(k, {"n": f, "s": []}).setdefault("b", []).append([l, c, num, on]); st["barred companies with a country"] += c is not None
# the name in the web address without its numbers (winshark49.com is WINSHARK), so that a card statement line leads to the sites that carry it: strongest first, at most 25 addresses and the count of all
def label(h):
    p = h.split("."); w = p[-3] if len(p) > 2 and (len(p[-1]) == 2 and p[-2] in ("co", "com", "net", "org", "me", "gen", "ltd", "plc")) else p[-2]; w = re.sub(r"[^A-Z0-9]", "", w.upper()); return re.sub(r"^\d+|\d+$", "", w) or w
G = collections.defaultdict(dict); live = lambda h: sorted({r[0] for r in D[h].values() if not r[3]})
for h in D:
    w = label(h)
    if len(w) >= 5 and live(h): G[sh(w)].setdefault(w, []).append(h)
for s, o in G.items():
    for w, hs in o.items(): hs.sort(key=lambda h: (-len(live(h)), len(h), h)); o[w] = [len(hs), sorted({c for h in hs for c in live(h)}), hs[:25]]
OUT = os.environ.get("BS_OUT"); T = 0
def save(p, o):
    global T; b = gzip.compress(json.dumps(o, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0); T += len(b)
    if OUT: os.makedirs(os.path.dirname(f"{OUT}/{p}"), exist_ok=True); open(f"{OUT}/{p}", "wb").write(b)
    else: store.put(f"src/watchlists/blocked/{p}", b)
if not OUT:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")); from core import store
for s in range(256): x = f"{s:02x}"; save(f"{x}.json.gz", A.get(x, {})); save(f"co/{x}.json.gz", C.get(x, {})); save(f"name/{x}.json.gz", G.get(x, {}))
acc = {}
for c, n, on, off, co in ACC:   # one line a country for each account: first day on the list; the day it came off only when every entry came off
    o = acc.setdefault(n, {}).get(c); acc[n][c] = [min(filter(None, (o and o[0], on)), default=None), off and (max(off, o[1]) if o and o[1] else off if not o else None)]
save("about.json.gz", {"read": TODAY, "lists": L, "accounts": acc, "sites": len(D)})
m = collections.Counter(len(v) for v in D.values()); print({"sites": len(D), "lists": len(L), "entries": sum(len(v) for v in D.values()), "on two or more lists": sum(n for k, n in m.items() if k > 1), "sites with a company named": sum(any(r[2] for r in v.values()) for v in D.values()), "companies": len(names), "names": sum(len(o) for o in G.values()), "bank accounts": len(acc), "blocked companies with a number": len(FIRMS), "bytes": T, **st})
