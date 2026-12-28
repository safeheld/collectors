"""ffi-v1: every financial institution outside America that is registered with the US tax authority under FATCA (Internal Revenue Service, FFI List, renewed monthly, a work of the US government: public domain). About 529,000 banks, funds, insurers, trustees and fund managers, most of them in places whose company register is closed (Cayman, British Virgin Islands, Guernsey, Jersey, Luxembourg, Mauritius).
It is a registration for tax reporting, NOT a licence, and each record says so. What the number itself states (GIIN, https://www.irs.gov/node/14377): a sponsored fund carries the first six characters of the entity that sponsors it, a member those of the lead of its group. Those two facts are the links.
Private people's trusts and names that read as a person's are left out; branches are left out (same company in another country). Prints counts only.   Usage: build_ffi.py [test <csv>]"""
import collections, csv, io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
import pycountry
URL = "https://apps.irs.gov/app/fatcaFfiList/data/FFIListFull.csv"; st = collections.Counter(); by = collections.Counter(); lost = collections.Counter()
NAMES = {"VIRGIN ISLANDS (BRITISH)": "VG", "BRITISH VIRGIN ISLANDS": "VG", "VIRGIN ISLANDS (US)": "VI", "TURKEY": "TR", "TURKIYE": "TR", "RUSSIA": "RU", "SOUTH KOREA": "KR", "KOREA, SOUTH": "KR", "TAIWAN": "TW", "VIETNAM": "VN", "IRAN": "IR", "SYRIA": "SY", "LAOS": "LA", "BRUNEI": "BN", "BOLIVIA": "BO", "VENEZUELA": "VE", "TANZANIA": "TZ", "MOLDOVA": "MD", "CZECH REPUBLIC": "CZ", "MACEDONIA, THE FORMER YUGOSLAV REPUBLIC OF": "MK", "WEST BANK AND GAZA": "PS", "VIRGIN ISLANDS (U.S.)": "VI", "ALAND ISLANDS": "AX", "MACAU": "MO", "MACAO": "MO", "SWAZILAND": "SZ", "MACEDONIA": "MK", "CURACAO": "CW", "KOSOVO": "XK", "COTE D'IVOIRE": "CI", "IVORY COAST": "CI",
         "BAHAMAS, THE": "BS", "THE BAHAMAS": "BS", "GAMBIA, THE": "GM", "ST. KITTS AND NEVIS": "KN", "ST KITTS AND NEVIS": "KN", "ST. LUCIA": "LC", "ST. VINCENT AND THE GRENADINES": "VC", "SAINT MARTIN": "MF", "SINT MAARTEN": "SX", "PALESTINIAN TERRITORY, OCCUPIED": "PS", "CONGO, DEMOCRATIC REPUBLIC OF THE": "CD", "CAPE VERDE": "CV", "BURMA": "MM", "HOLY SEE": "VA", "MICRONESIA": "FM", "RÉUNION": "RE", "REUNION": "RE", "UNITED STATES": "US"}
def iso2(c):
    c = clean(c).upper()
    if c not in NAMES:
        try: NAMES[c] = pycountry.countries.lookup(c).alpha_2
        except LookupError: NAMES[c] = None; lost[c] += 0
    return NAMES[c]
FIN = re.compile(r"\b(FUNDS?|FUNDO|FUNDOS|FONDS?|FONDO|FONDOS|FCP|FCPR|FCPI|FIP|FIC|FIM|FIA|FII|FIDC|SICAV|SICAF|SIF|RAIF|SPC|SPV|SCSP|SCS|SCA|SARL|SA|SAS|SRL|AG|GMBH|KG|BV|CV|NV|AB|AS|OY|SP|PORTFOLIO|SERIES|CLASS|SEGREGATED|FEEDER|MASTER|OFFSHORE|EQUITY|CREDIT|DEBT|INCOME|GROWTH|BOND|GLOBAL|ASSET|ASSETS|WEALTH|SECURITIES|BANK\w*|BANCO|BANCA|BANQUE|SPARKASSE|VOLKSBANK|RAIFFEISEN\w*|INSUR\w*|ASSUR\w*|SEGUR\w*|VERSICHERUNG\w*|LIFE|PENSION\w*|SUPERANNUATION|INVEST\w*|FINANC\w*|CAPITAL\w*|KAPITAL|LEASING|PARTNERS|PARTNERSHIP|NOMINEES?|CUSTOD\w*|FIDUCIA\w*|TRUSTEES?|TRUST COMPANY|UNIT|REIT|CLO|CDO|FUNDING|ISSUER|HOLDINGS?|HOLDCO|BIDCO|LIMITED|LTD|LLP|LP|PLC|INC|CORP\w*|LLC|CO|COMPANY|PTE|PTY|KK|EXCHANGE|BROKER\w*|MARKETS|ADVISOR\w*|MANAGE\w*|COOPERATIV\w*|CREDIT UNION|FUNDACI\w*|FOUNDATION|STIFTUNG|TOKUTEI|MOKUTEKI|KAISHA)\b")
PRIVATE = re.compile(r"\b(FAMILY|FAMILIA|FAMILIE|FAMILLE|SETTLEMENT|TESTAMENTARY|WILL TRUST|ESTATE OF|CHILDREN|CHILDRENS|GRANDCHILDREN|DISCRETIONARY TRUST|LIFE INTEREST|REVOCABLE|IRREVOCABLE)\b"); STRONG = re.compile(r"\b(FUNDS?|LIMITED|LTD|INC|PLC|LLC|LP|CORP\w*|COMPANY|BANK|UNIT TRUST|INVESTMENT TRUST|TRUSTEES?|PTE|PTY|HOLDINGS?|SA|AG|PORTFOLIO|SERIES|MASTER|ASSET|MANAGEMENT|PENSION|CAPITAL)\b")
raw = open(ARGS[0], "rb").read() if TEST else curl(URL, 1800)
try: txt = raw.decode("utf-8-sig")
except UnicodeDecodeError: txt = raw.decode("cp1252", "replace"); st["read as cp1252"] = 1
rd = csv.reader(io.StringIO(txt)); H = next(rd)
if [h.strip() for h in H[:3]] != ["GIIN", "FINm", "CountryNm"]: raise SystemExit(f"the file has changed: {H[:6]}: nothing written")
G = {}
for r in rd:
    if len(r) < 3: continue
    st["rows"] += 1; g = r[0].strip().upper(); m = re.fullmatch(r"([A-Z0-9]{6})\.([A-Z0-9]{5})\.([A-Z]{2})\.(\d{3})", g)
    if not m: st["number not in the usual shape"] += 1; continue
    k, nm, cc = m.group(3), clean(r[1]), iso2(r[2]); st["kind " + k] += 1
    if k in ("BR", "SB"): st["branches left out"] += 1; continue
    if not cc: lost[clean(r[2]).upper()] += 1; st["country not read"] += 1; continue
    w = " ".join(norm(nm))
    if len(w) < 3 or len(nm) > 220: st["no usable name"] += 1; continue
    if PRIVATE.search(w) and not STRONG.search(PRIVATE.sub(" ", w)) or re.search(r"\bTRUST\b", w) and not STRONG.search(w) and not FIN.search(w.replace("TRUST", " ")): st["private trusts left out"] += 1; continue
    if k not in ("SF", "SP", "LE") and not (FIN.search(w) or firm(nm) or is_org(nm)) and re.search(r"[A-Za-z]", nm) and 2 <= len(w.split()) <= 4 and not re.search(r"\d", w): st["may be a person's name: left out"] += 1; continue
    G[g] = (m.group(1), k, nm.title() if nm.isupper() and len(nm) > 60 else nm, cc)
if not TEST and len(G) < 300_000: raise SystemExit(f"too few: {len(G)} {dict(st)}: nothing written")
bid = lambda g: company_bid("US-GIIN", g); head = {}
for g, (a, k, nm, cc) in G.items():
    if k in ("SP", "LE"): head[(a, k)] = g
W = writer("ffi-v1")
KIND = {"SL": "Single institution", "LE": "Lead of a group", "ME": "Member of a group", "SP": "Sponsoring entity", "SF": "Sponsored fund", "SD": "Sponsored company", "SS": "Sponsored subsidiary"}
ev = lambda: {"src": "us-irs-ffi-list", "url": "https://apps.irs.gov/app/fatcaFfiList/flu.jsf", "seen": DAY}
for g, (a, k, nm, cc) in G.items():
    b = bid(g); by[cc] += 1; W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": cc, "identity": "unresolved", "sector": "Financial institution (registered with the US tax authority for reporting; not a licence)", "giin": g, "giin_kind": KIND.get(k), "ev": ev()})); st["INSTITUTIONS"] += 1
    want = "SP" if k in ("SF", "SD", "SS") else "LE" if k == "ME" else None; h = head.get((a, want)) if want else None
    if want and not h: st[f"{k}: its {want} is not on the list"] += 1
    if h: link(W, {"from": b, "to": bid(h), "type": "affiliated_with", "role": "Sponsored by this entity, which does its US tax reporting" if want == "SP" else "Member of the group this institution leads", "status": "active", "as_of": DAY, "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev()}); st["fund to its sponsor" if want == "SP" else "member to its lead"] += 1
W.close(dict(st)); print(dict(st)); print("COUNTRIES", len(by), by.most_common(40)); print("not read", lost.most_common(12))
