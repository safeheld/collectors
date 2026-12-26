"""eufood-v1: every food, fish, feed, petfood and animal by-product plant outside the European Union that may sell there, with its approval number, town, activities and day of approval: about 49,000 approvals in 146 countries, 3,455 of them in China, whose own registers are closed to us.
Source: European Commission, TRACES NT, "Establishment listing", the public directory (https://webgate.ec.europa.eu/tracesnt/directory/listing/establishment/publication/index), read as the page itself reads it: open, no account, no robots file. Kept current by the authorities of each country.
Licence: Creative Commons Attribution 4.0 (Commission Decision 2011/833/EU, https://commission.europa.eu/legal-notice_en). It names no owner. Fishing vessels carry their IMO number, which joins them to the ship registers.
Kept: name, approval number, town, region, country, activities, dates. Not kept: streets, and entries the source marks as confidential. Prints counts only.
Usage: build_eufood.py [test] [CN,TH,... countries, for a trial]"""
from tradekit import *
from concurrent.futures import ThreadPoolExecutor
B = "https://webgate.ec.europa.eu/tracesnt/directory/listing/establishment/publication"; PAGE = B + "/index"; st = collections.Counter(); by = collections.Counter(); ONLY = next((a.split(",") for a in ARGS if re.fullmatch(r"[A-Z]{2}(,[A-Z]{2})*", a)), None); MAX = 500
EU = set("AT BE BG HR CY CZ DK EE FI FR DE GR EL HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split())
CC = ONLY or [c for c in "AD AE AF AG AI AL AM AO AR AS AU AW AZ BA BB BD BF BH BI BJ BL BM BN BO BQ BR BS BT BW BY BZ CA CD CF CG CH CI CK CL CM CN CO CR CU CV CW DJ DM DO DZ EC EG ER ET FJ FK FM FO GA GB GD GE GF GG GH GI GL GM GN GP GQ GT GU GW GY HK HN HT ID IL IM IN IQ IR IS JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MU MV MW MX MY MZ NA NC NE NG NI NO NP NR NU NZ OM PA PE PF PG PH PK PM PR PS PW PY QA RE RS RU RW SA SB SC SD SG SH SL SM SN SO SR SS ST SV SX SY SZ TC TD TG TH TJ TL TM TN TO TR TT TV TW TZ UA UG US UY UZ VA VC VE VG VI VN VU WF WS XK YE YT ZA ZM ZW XI".split() if c not in EU]
SIGN = re.compile(r"\b(FOODS?|MEATS?|FISH\w*|SEAFOODS?|DAIRY|DAIRIES|MILK|CHEESE|CREAMERY|EGGS?|HONEY|APIAR\w+|PET|PETS|PETFOODS?|FEEDS?|FARMS?|FARMING|RANCH|PLANT|PACK\w*|PROCESS\w*|SLAUGHTER\w*|ABATTOIR|FACTORY|MILLS?|WORKS|COLD|STORE|STORAGE|STORES|FREEZ\w+|ICE|PRODUCTS?|PRODUCE\w*|EXPORTS?|IMPORTS?|TRADERS?|TRADING|SUPPL\w+|MARINE|OCEAN\w*|SEAS?|AQUA\w*|SALMON|SHRIMP|PRAWN|OYSTERS?|SHELLFISH|MUSSELS?|POULTRY|CHICKEN|BEEF|PORK|LAMB|BUTCHERS?|CATERING|BAKERY|KITCHENS?|RENDER\w+|HIDES?|LEATHER|TANN\w+|WOOL|FEATHERS?|DOWN|GAME|TAXIDERM\w+|TROPH\w+|SAFARIS?|HUNT\w*|LODGE|"
                  r"VET\w*|LAB\w*|RESEARCH|BIO\w*|PHARM\w*|GELATIN\w*|COLLAGEN|CASINGS?|NUTRITION|AGR\w+|ORGANIC\w*|LOGIST\w+|TERMINAL|PORT|WAREHOUS\w+|CENT\w+|STATION|UNIT|ESTATE|PESQUER\w+|PESCA\w*|FRIGOR\w+|ALIMENT\w*|CARN\w*|LACT\w+|LECHE\w*|GANADER\w+|AVICOLA|PLANTA|CONGEL\w+|CONSERV\w+|HIELO|MATADERO|SLAGTER\w*|FISK\w*|LAKS|SJO\w*|HAVBRUK|MEIERI\w*|YSTERI|GARD|MOLKEREI|METZGEREI|KASEREI|FLEISCH\w*|MASO|MLEKO|GIDA|SUT|BALIK\w*|SU URUNLERI|KOMBINAT|ZAVOD|KHLADO\w*|MYASO\w*|MOLO\w*|RYB\w*|VESSEL|SHIP|BOAT|VLADIVOSTOK|MV|FV|NO)\b")
def business(nm): return bool(firm(nm) or supply_shape.is_org(nm) or SIGN.search(" ".join(norm(nm))) or re.search(r"[\d&/()\"\u201c\u00ab]|\.[A-Z]", nm))   # plants run under a person's own name are left out
def get(u):
    for t in range(5):
        r = subprocess.run(["curl", "-sSL", "--fail", "-m", "120", "-A", UA, "-H", "Accept: application/json", u], capture_output=True)
        try: return json.loads(r.stdout)
        except ValueError: time.sleep(3 * (t + 1))
    return None
def section(a):
    c, s, n = a; out = []; off = 0
    while off < n + MAX:
        d = get(f"{B}/establishments/{c}/{s}?max={MAX}&offset={off}")
        if d is None: return a, None
        out += [(x["operatorId"], clean(x["operatorName"]), clean(x.get("approvalNumber")), clean((x.get("cityReference") or {}).get("name")), next((clean(q["name"]) for q in (x.get("cityReference") or {}).get("hierarchicalRegions") or []), None), [clean(q["translation"]) for q in x.get("operatorActivityTypes") or []], [clean(q.get("translation")) for q in x.get("productTypes") or []], (x.get("publicationDateTime") or "")[:10], (x.get("validFrom") or "")[:10], (x.get("validTo") or "")[:10], clean(x.get("imoNumber")), [clean(q if isinstance(q, str) else q.get("remark") or q.get("translation") or "") for q in x.get("remarks") or []]) for x in d if not x.get("confidential")]
        off += MAX
        if len(d) < MAX: break
    return a, out
L = []
with ThreadPoolExecutor(3) as ex:
    for c, d in zip(CC, ex.map(lambda c: get(f"{B}?countryCode={c}"), CC)):
        if d is None: raise SystemExit(f"the list for {c} did not open: nothing written")
        for x in d:
            if "TRANS-AUTH" in x["classificationSectionId"]["code"]: st["licences of single lorry drivers and hauliers, not read"] += x["numberOfEstablishments"]; continue
            L.append((c, x["classificationSectionId"]["code"], x["numberOfEstablishments"])); SEC = globals().setdefault("SEC", {}); SEC[x["classificationSectionId"]["code"]] = clean(x["classificationSectionId"]["translation"])
print("lists", len(L), "plants stated", sum(n for *_, n in L), flush=True); W = writer("eufood-v1"); ent = set(); ev0 = {"src": "eu-traces-establishments", "seen": DAY, "url": PAGE}; reg = company_bid("REGULATOR", "European Commission, TRACES approved establishments"); lost = []; left = []
W.put("entities", reg, {"bid": reg, "kind": "regulator", "name": "European Commission, Directorate-General for Health and Food Safety", "country": "EU", "ev": ev0})
with ThreadPoolExecutor(3) as ex:
    for (c, s, n), R in ex.map(section, L):
        if R is None: lost.append((c, s)); continue
        st["listings read"] += len(R); c = "GB" if c == "XI" else c
        for oid, nm, ref, town, region, acts, prod, pub, a, z, imo, rem in R:
            nm = tidy(nm)
            if not usable(nm): st["no usable name"] += 1; continue
            if not imo and not business(nm): st["may be a private person's name, left out"] += 1; left.append((c, nm)); continue
            b = place(c, nm); ev = no({**ev0, "as_of": pub})
            if b not in ent: ent.add(b); by[c] += 1; st["plants and firms"] += 1; W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": c, "city": town.title() if town.isupper() else town or None, "region": region, "identity": "unresolved", "method": "name+country", "conf": 0.6, "activity": ", ".join(acts[:3]) or SEC[s], "imo": imo or None, "ev": ev}))
            live = not z or z >= DAY or z == a   # the source repeats the start day where an approval has no end
            W.put("links", b, no({"from": b, "to": reg, "type": "holds_licence", "licence_type": "Approved to sell to the European Union: " + SEC[s], "reference": ref or None, "status": "active" if live else "ended", "from_date": a or None, "to_date": z if z and z != a else None, "products": prod[:5], "basis": "source_states", "conf": 0.95, "method": "register_record", "ev": ev})); st["approvals"] += 1; st["Chinese approvals"] += c == "CN"
st["Chinese plants and firms"] = by["CN"]; print("lists that did not open", len(lost), lost[:10]); print("by country", by.most_common(14), flush=True)
if not TEST and (ONLY or lost or st["approvals"] < 30_000): raise SystemExit(f"a trial, or too few: {dict(st)}: nothing written")
W.close(dict(st))
