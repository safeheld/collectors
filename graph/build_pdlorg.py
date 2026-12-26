"""pdlorg-v1: firms with a page and at least one employee online, in every country whose company register is not open to us: China first, then Italy, the Netherlands, Turkey, Belgium, South Africa, the Gulf, South East Asia, Africa. Source: People Data Labs, Free Company
Dataset, released by that company under Creative Commons Attribution 4.0 ("You may use this data for any purpose", https://docs.peopledatalabs.com/docs/free-company-dataset), read from the copy of 28 July 2025 at
huggingface.co/datasets/andreaaltomani/company-dataset; a newer quarterly file can be given by hand. It is NOT a register: the publisher builds it from companies' own online pages (LinkedIn), so a name is what the firm calls itself. Each record says so and stays `unresolved`.
Kept: name (in Chinese script for most Chinese firms), town, region, trade, size band, founding year, website. Left out: the LinkedIn address, and names that may be a private person's. Prints counts only.
Usage: build_pdlorg.py [test] [first MB to read, for a trial] [CN,IT,... countries] [file.json.gz]"""
import os, sys, collections, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
import supply_shape; from supply_shape import gz_lines; from firmname import firm; from foreign import bid as foreign_bid
import gzip, pycountry, urllib.parse
UP = "https://huggingface.co/datasets/andreaaltomani/company-dataset/resolve/main/free_company_dataset.json.gz"; AS_OF = "2025-07-28"; st = collections.Counter(); by = collections.Counter()
MB = next((int(a) for a in ARGS if a.isdigit()), None); ONLY = next((set(a.split(",")) for a in ARGS if re.fullmatch(r"[A-Z]{2}(,[A-Z]{2})*", a)), None); F = next((a for a in ARGS if a.endswith(".gz")), None)
OPEN = set("GB FR BR RU AU JP ES RO PE CO UA SE NO CL CA HK DK AR SG IE CH TW IL SK CZ PL CY FI LV EE PY MD SI EC US DE IN".split())   # registers held
NAMES = {"turkey": "TR", "south korea": "KR", "north korea": "KP", "russia": "RU", "iran": "IR", "syria": "SY", "vietnam": "VN", "laos": "LA", "brunei": "BN", "bolivia": "BO", "venezuela": "VE", "tanzania": "TZ", "moldova": "MD", "czechia": "CZ", "czech republic": "CZ", "taiwan": "TW", "palestine": "PS", "kosovo": "XK", "macau": "MO", "macao": "MO",
         "côte d'ivoire": "CI", "ivory coast": "CI", "democratic republic of the congo": "CD", "republic of the congo": "CG", "cape verde": "CV", "swaziland": "SZ", "macedonia": "MK", "north macedonia": "MK", "curaçao": "CW", "réunion": "RE", "british virgin islands": "VG", "u.s. virgin islands": "VI", "saint martin": "MF", "sint maarten": "SX", "the bahamas": "BS", "the gambia": "GM", "burma": "MM", "federated states of micronesia": "FM", "saint barthélemy": "BL"}
def iso2(c):
    if c not in NAMES:
        try: NAMES[c] = pycountry.countries.lookup(c).alpha_2
        except LookupError: NAMES[c] = None
    return NAMES[c]
HAN = re.compile(r"公司|集团|集團|厂|廠|工厂|銀行|银行|事务所|事務所|研究院|研究所|设计院|医院|大学|学院|学校|中心|酒店|基金|合作社|协会|商会|工作室|商行|经营部|商贸|科技|实业|有限|股份|物流|传媒|网络|出版社|报社|电视台|超市|商店|门市部|企业|控股|投资|贸易|机构")
LOCAL = re.compile(r"회사|\(주\)|㈜|주식|법인|บริษัท|จำกัด|شركة|مؤسسة|مجموعة|компан|ООО|ОАО|ЗАО|ТОО|ЧП|ΑΕ|ΕΠΕ|εταιρ|חברה|בע\"מ", re.I)
WORK = re.compile(r"\b(SHOP|STORE|STUDIO|MEDIA|DESIGN|TRAVEL|TOURS?|HOTELS?|RESORT|RESTAURANT|CAFE|SCHOOL|ACADEMY|COLLEGE|CENTER|CENTRE|CLINIC|PHARMACY|AGENCY|CONSULT\w*|MARKETING|DIGITAL|SOFTWARE|TECH|ENGINEER\w*|CONSTRUCT\w*|FACTORY|MANUFACTUR\w*|MACHINER\w*|TEXTILES?|LOGIST\w*|TRANSPORT\w*|TRADING|EXPORTS?|IMPORTS?|FOODS?|FARMS?|LABS?|WORKS|TEAM|NETWORK|MAGAZINE|PRESS|NEWS|RADIO|TV|MUSEUM|FESTIVAL|FASHION|JEWEL\w*|PROPERT\w*|REAL ESTATE|LAW|LEGAL|TAX|ACCOUNT\w*|INSUR\w*|SECURITY|ENERGY|SOLAR|POWER|ELECTRIC\w*|AUTO\w*|MOTORS?|PLASTICS?|STEEL|METALS?|CHEMICALS?|PACKAGING|FURNITURE|MEDICAL|PHARMA\w*|HEALTH|CARE|BEAUTY|ONLINE|WEB|IT|ICT|HR|AI|LABORATOR\w*)\b")
def isfirm(nm, web):
    if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", nm): return bool(HAN.search(nm)) or bool(web) and len(nm) >= 4
    if len(re.findall(r"[A-Za-z]", nm)) < 3: return bool(LOCAL.search(nm)) or bool(web)
    w = norm(nm); s = " ".join(w)
    if firm(nm) or supply_shape.is_org(nm) or WORK.search(s) or LOCAL.search(nm): return True
    if not web: return False
    host = re.sub(r"[^a-z0-9]", "", web.split(".")[0]); words = [x.lower() for x in w if len(x) > 3]
    return len(w) == 1 and w[0].lower() in host or len(w) > 3 and any(x in host for x in words) or any(c.isdigit() for c in nm)   # one coined word that is also its website; two or three plain words may be a person
def lines():
    if F: yield from gzip.open(F, "rb")
    else: yield from gz_lines(UP, max_mb=MB)
key = lambda n: " ".join(norm(n)) if len(re.findall(r"[A-Za-z]", n)) >= 3 and not re.search(r"[\u4e00-\u9fff]", n) else re.sub(r"\W+", "", n.casefold().replace("（", "(").replace("）", ")"))
W = writer("pdlorg-v1"); seen = set(); ev = {"src": "pdl-free-company-dataset", "as_of": AS_OF, "seen": DAY, "url": "https://docs.peopledatalabs.com/docs/free-company-dataset"}
for l in lines():
    try: r = json.loads(l)
    except ValueError: st["broken line"] += 1; continue
    st["rows"] += 1; c = iso2((r.get("country") or "").lower()) if r.get("country") else None
    if not c or (c in OPEN if not ONLY else c not in ONLY): continue
    st["in the countries read"] += 1; nm = clean(r.get("name")).strip(" ,.-|'\""); web = re.sub(r"^www\.", "", (r.get("website") or "").lower().split("/")[0]) or None
    if len(nm) < 2 or len(nm) > 140 or not isfirm(nm, web): st["names that may be a person's, or not plainly a firm's"] += 1; continue
    han = bool(re.search(r"[^\u0000-\u024f\u1e00-\u1eff\u2000-\u206f]", nm)); k = key(nm)
    if not k: st["no name"] += 1; continue
    b = company_bid("FOREIGN-NAME", f"{c}|{k}") if han else foreign_bid(c, None, nm)[0]; h = int(b[3:], 16)
    if h in seen: st["second page of one name"] += 1; continue
    seen.add(h); y = r.get("founded")
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm if han else " ".join(x.upper() if len(x) < 4 and x not in ("and", "the", "of", "de", "la", "el", "van", "co.", "ltd", "inc") else x[:1].upper() + x[1:] for x in nm.split()), "country": c, "region": clean(r.get("region")).title() or None, "city": clean(r.get("locality")).title() or None,
        "activity": clean(r.get("industry")).capitalize() or None, "employees_band": r.get("size"), "founded": str(int(y)) if y and 1700 < int(y) <= 2026 else None, "website": web, "identity": "unresolved", "status": f"Had staff online on {AS_OF} (its own page, not a company register)", "ev": ev}))
    st["firms"] += 1; st["with a website"] += bool(web); st["name in its own script"] += han; by[c] += 1; st["Chinese, name in Chinese script"] += han and c == "CN"
print("by country", by.most_common(70), flush=True)
if not TEST and (MB or ONLY or st["firms"] < 2_500_000 or by["CN"] < 500_000): raise SystemExit(f"a trial, or too few: {dict(st)}: nothing written")
W.close({**dict(st), "as_of": AS_OF})
