"""annual-v1: the companies each group owns, as the group itself lists them in its published yearly report: reports on the groups' own websites worldwide (registers/annual_read.py) and the accounts filed with the German parliament's register of organisations (registers/de_lobby.py).
The group is the company the report is about: the name on its first pages that it uses most, matched to exactly one live company. A company in the list is linked only when its whole name, legal form included, belongs to exactly one live company of the country the line names, or of the group's own country.
From the parliament's register also the persons who may act for each company today. The report states it; Buckingham matches the name. Prints counts only.   Usage: build_annual.py [test]"""
import collections, gzip, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from legalname import legal
LONG = {"GMBHCOKG": "GMBH CO KG", "AGCOKG": "AG CO KG", "SECOKG": "SE CO KG", "UGCOKG": "UG CO KG", "PTYLTD": "PTY LTD", "SPZOOSPK": "SPZOO SPK"}   # a register that writes the form out in full ("spółka z ograniczoną odpowiedzialnością") is read as the short form the reports use
st = collections.Counter(); FORM = {"LIMITED": "LTD", "INCORPORATED": "INC", "CORPORATION": "CORP", "COMPANY": "CO", "AKTIENGESELLSCHAFT": "AG", "AKTIEBOLAG": "AB", "AKTIEBOLAGET": "AB", "OSAKEYHTIO": "OY", "AKTIESELSKAB": "AS", "ANPARTSSELSKAB": "APS"}
ENDS = set("SAS SARL SRL SPA SA SAU SL SLU SNC SCA SE AG KG KGAA GMBH OHG EK NV BV BVBA CV AS APS KS PS ASA ANS AB OY OYJ LTD PLC LLP LLC INC CORP LP PTY PTE BHD KK SPZOO SKA SRO VOS DOO DD KFT ZRT NYRT RT OOO OU UAB SIA EOOD OOD EAD AD LDA LTDA AE EPE IKE UNIPESSOAL MBH CO".split())
def words(n):   # "S. à r.l." and "Sp. z o.o." as one word each
    n = unicodedata.normalize("NFKC", str(n or "")); n = re.sub(r"(?i)\bs\.?\s?à\s?r\.?\s?l\b\.?", " SARL ", n); n = re.sub(r"(?i)\bsp\.?\s?z\s?o\.?\s?o\b\.?", " SPZOO ", n); n = re.sub(r"(?i)\bA/S\b", " AS ", n); n = re.sub(r"(?i)\bS/A\b", " SA ", n); n = re.sub(r"(?i)\bK/S\b", " KS ", n)
    n = re.sub(r"(?<![A-Za-z])((?:[A-Za-z]\.\s?){2,5}[A-Za-z]?\.?)(?![A-Za-z])", lambda m: " " + re.sub(r"[.\s]", "", m[1]) + " ", n); w = [FORM.get(x, x) for x in norm(n)]; out = []
    for x in w:   # single letters left standing together are one word
        if len(x) == 1 and out and len(out[-1]) <= 3 and out[-1].isalpha() and x.isalpha() and out[-1] == "".join(c for c in out[-1]) and getattr(words, "run", False): out[-1] += x
        else: out.append(x)
        words.run = len(x) == 1
    return out
NAMES = {"AUSTRIA": "AT", "OSTERREICH": "AT", "BELGIUM": "BE", "BELGIQUE": "BE", "BELGIE": "BE", "BULGARIA": "BG", "CROATIA": "HR", "HRVATSKA": "HR", "CYPRUS": "CY", "CZECH": "CZ", "CZECHIA": "CZ", "TSCHECHIEN": "CZ", "DENMARK": "DK", "DANMARK": "DK", "DANIMARCA": "DK", "ESTONIA": "EE", "FINLAND": "FI", "SUOMI": "FI", "FRANCE": "FR", "FRANCIA": "FR", "FRANKREICH": "FR", "GERMANY": "DE", "DEUTSCHLAND": "DE", "ALLEMAGNE": "DE", "GERMANIA": "DE", "ALEMANIA": "DE", "TYSKLAND": "DE",
         "GREECE": "GR", "HUNGARY": "HU", "UNGARN": "HU", "IRELAND": "IE", "IRLAND": "IE", "IRLANDA": "IE", "ITALY": "IT", "ITALIA": "IT", "ITALIE": "IT", "ITALIEN": "IT", "LATVIA": "LV", "LITHUANIA": "LT", "LUXEMBOURG": "LU", "LUXEMBURG": "LU", "LUSSEMBURGO": "LU", "MALTA": "MT", "NETHERLANDS": "NL", "NEDERLAND": "NL", "PAYS BAS": "NL", "NIEDERLANDE": "NL", "PAESI BASSI": "NL", "PAISES BAJOS": "NL", "NORWAY": "NO", "NORGE": "NO", "POLAND": "PL", "POLSKA": "PL", "POLONIA": "PL", "POLOGNE": "PL", "POLEN": "PL",
         "PORTUGAL": "PT", "PORTOGALLO": "PT", "ROMANIA": "RO", "ROUMANIE": "RO", "SLOVAKIA": "SK", "SLOVENIA": "SI", "SPAIN": "ES", "ESPANA": "ES", "ESPAGNE": "ES", "SPAGNA": "ES", "SPANIEN": "ES", "SWEDEN": "SE", "SVERIGE": "SE", "SCHWEDEN": "SE", "SWITZERLAND": "CH", "SCHWEIZ": "CH", "SUISSE": "CH", "SVIZZERA": "CH", "SUIZA": "CH", "UNITED KINGDOM": "GB", "GREAT BRITAIN": "GB", "ENGLAND": "GB", "SCOTLAND": "GB", "UK": "GB", "ROYAUME UNI": "GB", "REGNO UNITO": "GB", "REINO UNIDO": "GB", "GROSSBRITANNIEN": "GB", "STORBRITANNIEN": "GB",
         "USA": "US", "UNITED STATES": "US", "ETATS UNIS": "US", "STATI UNITI": "US", "ESTADOS UNIDOS": "US", "CANADA": "CA", "KANADA": "CA", "MEXICO": "MX", "MEXIQUE": "MX", "BRAZIL": "BR", "BRASIL": "BR", "BRESIL": "BR", "BRASILE": "BR", "ARGENTINA": "AR", "CHILE": "CL", "COLOMBIA": "CO", "PERU": "PE", "INDIA": "IN", "JAPAN": "JP", "AUSTRALIA": "AU", "NEW ZEALAND": "NZ", "SINGAPORE": "SG", "HONG KONG": "HK", "TURKEY": "TR", "TURKIYE": "TR", "UKRAINE": "UA", "RUSSIA": "RU", "SOUTH AFRICA": "ZA", "ISRAEL": "IL", "TAIWAN": "TW", "UAE": "AE", "UNITED ARAB EMIRATES": "AE", "CHINA": "CN", "SERBIA": "RS", "MOROCCO": "MA"}
WHERE = re.compile(r"\b(" + "|".join(sorted(map(re.escape, NAMES), key=len, reverse=True)) + r")\b")
def country(t):
    f = {NAMES[x] for x in WHERE.findall(" ".join(norm(t)))} | {x for x in re.findall(r"\(([A-Z]{2})\)", t or "") if x in set(NAMES.values())}; return next(iter(f)) if len(f) == 1 else None
def pct(t):
    v = {float(x.replace(",", ".")) for x in re.findall(r"(?<![\d.,])(\d{1,3}(?:[.,]\d{1,4})?)\s?%", t or "")}; v = {x for x in v if 0 < x <= 100}; return next(iter(v)) if len(v) == 1 else None
R = []; WANT = collections.defaultdict(list); PAR = {}
TLD = {"de": "DE", "at": "AT", "ch": "CH", "li": "LI", "fr": "FR", "it": "IT", "es": "ES", "nl": "NL", "be": "BE", "lu": "LU", "pt": "PT", "ie": "IE", "uk": "GB", "dk": "DK", "se": "SE", "no": "NO", "fi": "FI", "pl": "PL", "cz": "CZ", "sk": "SK", "hu": "HU", "ro": "RO", "bg": "BG", "gr": "GR", "si": "SI", "hr": "HR", "ee": "EE", "lv": "LV", "lt": "LT", "jp": "JP", "au": "AU", "nz": "NZ", "sg": "SG", "hk": "HK", "my": "MY", "in": "IN", "br": "BR", "mx": "MX", "ca": "CA", "za": "ZA", "il": "IL", "tr": "TR", "tw": "TW", "kr": "KR", "th": "TH", "id": "ID", "ph": "PH", "us": "US", "is": "IS", "ua": "UA", "cl": "CL", "co": "CO", "pe": "PE", "ar": "AR", "ae": "AE", "sa": "SA"}
AUDIT = re.compile(r"(?i)kpmg|pricewaterhouse|pwc|deloitte|ernst\s*&?\s*young|\bEY\b|\bBDO\b|grant thornton|mazars|baker tilly|r(?:ö|oe)dl|wirtschaftspr|auditor"); HEAD = collections.defaultdict(list); PEOPLE = {}
def head(g):   # the names the report may be about, best first
    N = [n for n in g.get("names") or [] if not AUDIT.search(n[0])]; F = [n for n in N if n[2] and n[1] >= 4]
    return [F[0][0]] if F and (not F[0][3] or len(F) < 2 or F[0][1] >= 1.5 * F[1][1]) else []
for k in [k for q in ("own", "lobby") for k, _ in store.ls(f"src/annual/{q}/")]:
    for line in gzip.decompress(store.get(k)).decode().split("\n"):
        if not line: continue
        g = json.loads(line)
        if g.get("person"): continue
        lob = "id" in g; g["key"] = ("report:" + g["id"]) if lob else "site:" + g["site"]; g["country"] = "DE" if lob else TLD.get(g["site"].rsplit(".", 1)[-1])
        if lob and g.get("people") and re.search(r"GmbH|\(AG\)|\bAG\b|\bSE\b|KG|eG|Aktien|haftung", f"{g['name']} {g.get('form')}"):   # who may act for the company that registered: that company's own matter, whoever the accounts are about (UFA files Bertelsmann's)
            k2 = "lobby:" + g["id"]; PEOPLE[k2] = {**g, "key": k2}; PAR[k2] = PEOPLE[k2]; w = " ".join(words(g["name"])); HEAD[k2].append(w); WANT[w]
        if not g.get("rows"): continue
        g["url"] = g.get("report") or g.get("url"); H = head(g); st["reports with a list"] += 1
        if not H: st["not clear whose report it is"] += 1; continue
        g["lei"] = g["key"]; g["end"] = g.get("end") or None; PAR[g["key"]] = g; st["groups"] += 1; seen = set()
        for n in H:
            if not set(words(n)) & ENDS: st["group named without its legal form, left out"] += 1; continue   # "ZF Group" may be any company of that name
            w = " ".join(words(n)); HEAD[g["key"]].append(w); WANT[w]
        for text, concept, headline, near in g.get("rows") or []:
            for cell in ([c for c in text.split(" | ")][:1] if " | " in text else [text]):
                w = words(cell); c = country(text) or country(headline or "") or ("DE" if re.search(r"(?i)\binland|domestic|deutschland|germany", headline or "") and g["country"] == "DE" else None); how = "stated" if c else None; got = 0
                for j, x in enumerate(w):
                    if x not in ENDS or j < 1 or x == "CO" and j + 1 < len(w) and w[j + 1] in ENDS: continue
                    e = j + 1
                    while e < len(w) and w[e] in ENDS and e - j < 3: e += 1
                    for i in ([0] if not got and j <= 12 else []):   # the whole name from its first word: 'Riverty Analytics GmbH' is never read as 'Analytics GmbH'
                        n = " ".join(w[i:e])
                        if len(n) >= 6 and (n, c) not in seen: seen.add((n, c)); R.append((g["key"], n, c, i, j, e, pct(text), False)); WANT[n].append(len(R) - 1); st["names tried"] += 1
                    got = e
print("groups", st["groups"], "names tried", st["names tried"], "different", len(WANT), flush=True)
builds = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3}); SKIP = re.compile(r"^(resolve|exposure|news|cases|notices|events|(br|au|ru|ua|cz|sk|ro|dk)-one|coshops|places|krsell|krins|krshops|mxshops|ecruc|usppp|usloans|epaorgs|fmcsa|nppes|labour|icij|esefgroups|annual)")
builds = [b for b in builds if not SKIP.match(b)]; GONE = re.compile(r"dissol|closed|ceased|struck|removed|no longer|inactive|liquidat|terminat|merged", re.I)
def scan(i):
    out = {}
    for b in builds:
        d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if '"kind":"company"' not in l or '"unresolved"' in l: continue
            e = json.loads(l)
            if not e.get("ids") or e.get("one_person") or e.get("historic") or e.get("dissolved") or GONE.search(str(e.get("status") or "")): continue
            for nm in {e.get("name"), e.get("name_en")} - {None}:
                k, f = legal((e.get("country") or "")[:2], nm)
                for n in {" ".join(words(nm)), f"{k} {LONG.get(f, f)}" if k and f else None} - {None}:
                    if n in WANT: out[(n, (e.get("country") or "")[:2], e["bid"])] = 1
    return list(out)
HIT = collections.defaultdict(lambda: collections.defaultdict(set))
with ProcessPoolExecutor(4, mp_context=get_context("fork")) as ex:
    for L in ex.map(scan, range(NS)):
        for n, c, b in L: HIT[n][c].add(b)
import groups, leibid
canon = groups.load(); one = lambda s: {canon.get(x, x) for x in s}
def of(k):   # the group itself: one live company of that whole name, in its own country, or the only one anywhere
    for w in HEAD[k]:
        H = HIT.get(w) or {}; c = PAR[k]["country"]; s = one(H[c]) if c in H else one({b for x in H.values() for b in x}) if len(H) == 1 else set()
        if len(s) == 1: return sorted(H[c] if c in H else next(iter(H.values())))[0]
OF = {k: of(k) for k in PAR}; st["groups found on a register"] = sum(bool(x) for x in OF.values()); of = OF.get; HOME = {}
W = writer("annual-v1"); best = {}; done = {}
for lei, n, c, i, j, e, p, assoc in R:   # the longest matching name in each place wins
    H = HIT.get(n)
    if not H: continue
    home = PAR[lei]["country"] or (next((c2 for c2, B2 in HIT.get(next(iter(HEAD[lei]), ""), {}).items() if of(lei) in B2), None)); cc = c or (home if len(n) >= 14 and home in H else None)
    if not cc or cc not in H: st["name found, but in another country or none named"] += 1; continue
    s = one(H[cc])
    if len(s) != 1: st["several companies of that name"] += 1; continue
    k = (lei, j, e, n.split()[-3:][0], cc); b = sorted(H[cc])[0]
    if k not in best or len(n) > len(best[k][0]): best[k] = (n, b, p, assoc, c is not None)
for (lei, *_), (n, b, p, assoc, stated) in best.items():
    x = of(lei)
    if not x: st["group not found on a register"] += 1; continue
    if canon.get(b, b) == canon.get(x, x) or (x, b) in done: continue
    if p is not None and p < 5: st["a share under 5% read, likely a footnote: left out"] += 1; continue
    if assoc and p is None: st["an associate with no share stated"] += 1; continue
    done[(x, b)] = 1; g = PAR[lei]; own = p is None or p >= 50; ev = {"src": "group-yearly-report", "seen": DAY, "as_of": g["end"], "url": g["url"]}
    link(W, no({"from": x, "to": b, "type": "parent_of" if own else "holds_shares", "role": "Listed in the group's yearly report" + ("" if own else " as a holding"), "pct": p, "share_pct": p if own else None, "status": "active", "as_of": g["end"], "basis": "source_states", "conf": 0.9 if stated else 0.8, "method": "country+full_legal_name_in_group_report", "ev": ev})); st["subsidiaries linked" if own else "smaller holdings linked"] += 1; st["with the share"] += p is not None
for k, g in PEOPLE.items():
    x = of(k)
    if not x: st["register entry, company not found"] += 1; continue
    ev = {"src": "de-lobbyregister", "seen": DAY, "as_of": g["read"], "url": g["url"]}
    for n, f in g["people"]:
        n = clean(n)
        if len(n) < 5: continue
        b = person_bid(f"DE-LOBBY:{g['id']}|{' '.join(sorted(norm(n)))}"); W.put("entities", b, no({"bid": b, "kind": "person", "name": n, "ev": ev})); link(W, no({"from": b, "to": x, "type": "officer_of", "role": f or "May act for the company", "status": "active", "as_of": g["read"], "basis": "source_states", "conf": 0.95, "method": "official_register_entry", "ev": ev})); st["persons who may act for a company"] += 1
st["groups with a company linked"] = len({x for x, _ in done})
if not TEST and st["subsidiaries linked"] < 1000: raise SystemExit("too few companies linked: nothing written")
if TEST:
    import random; K = sorted(done); random.seed(3)
    for x, b in random.sample(K, min(25, len(K))):
        k = next(k2 for (k2, *_), v in best.items() if v[1] == b and of(k2) == x); v = next(v for (k2, *_), v in best.items() if v[1] == b and k2 == k); print("CHECK", next(iter(HEAD[k]), ""), "->", v[0], v[2], "%", PAR[k]["url"], flush=True)
W.close(dict(st))
