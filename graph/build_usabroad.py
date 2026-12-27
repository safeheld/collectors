"""usabroad-v1: companies from abroad that are registered to do business in New York or Connecticut, joined to their home record. These registers name the officers of every corporation, those from abroad included (New York: the chairman or
chief executive of Tata Consultancy Services, Hon Hai, Turkish Airlines, Qatar Airways). ny-v1 and us-v1 hold these people already, but on an American record that nothing ties to the company at home (resolve.py, pass 4, needs a home
country on the record), so a client who opens the company at home sees nobody. This build writes the tie only: state number = home company (LEI), where the whole name belongs to one active company of the country the register names; where
New York names no country, the name with its legal form must belong to companies of one country outside the United States only, and to no American one.
Open data of the two states (data.ny.gov n9v6-gdp6, data.ct.gov n7gp-d28j and ka36-64k6), the sources of ny-v1 and us-v1. Oregon was tried: its file names agents, never officers. No people are written here. groups.py must list this build; the tie carries the method it uses for a registration abroad
(country+exact_legal_name_unique: taken only where no number has placed the record already). Prints counts only.   Usage: build_usabroad.py [test]"""
import collections, json, os, re, sys, urllib.parse
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import leibid, leinames; from legalname import legal; from states import ST
st = collections.Counter(); HOME = {x.upper() for x in list(ST) + list(ST.values())}; q = urllib.parse.quote
CA = "ONTARIO QUEBEC ALBERTA MANITOBA NEWFOUNDLAND SASKATCHEWAN NUNAVUT CANADA CAN BC ON QC AB".split() + ["BRITISH COLUMBIA", "NEW BRUNSWICK", "NOVA SCOTIA", "PRINCE EDWARD ISLAND", "NORTHWEST TERRITORIES"]
LAND = {x: "CA" for x in CA} | {x: "GB" for x in ("ENGLAND", "ENGLAND WALES", "SCOTLAND", "WALES", "NORTHERN IRELAND", "UNITED KINGDOM", "GREAT BRITAIN", "UK", "GRB", "GBR")} | dict(p.split(":") for p in ("MARSHALL ISLANDS:MH,INDIA:IN,IND:IN,CAYMAN ISLANDS:KY,CYM:KY,JAPAN:JP,JPN:JP,GERMANY:DE,DEU:DE,NETHERLANDS:NL,NLD:NL,"
    "PHILIPPINES:PH,PHL:PH,KOREA:KR,SOUTH KOREA:KR,KOREA REPUBLIC OF:KR,KOR:KR,COLOMBIA:CO,COL:CO,BERMUDA:BM,BMU:BM,HONG KONG:HK,HKG:HK,IRELAND:IE,IRL:IE,MALTA:MT,MLT:MT,FRANCE:FR,FRA:FR,ISRAEL:IL,ISR:IL,PAKISTAN:PK,PAK:PK,SINGAPORE:SG,SGP:SG,AUSTRALIA:AU,AUS:AU,NEW ZEALAND:NZ,NZL:NZ,CHINA:CN,CHN:CN,PANAMA:PA,PAN:PA,ICELAND:IS,ISL:IS,"
    "DENMARK:DK,DNK:DK,TAIWAN:TW,TWN:TW,MEXICO:MX,MEX:MX,SWITZERLAND:CH,CHE:CH,SWEDEN:SE,SWE:SE,NORWAY:NO,NOR:NO,FINLAND:FI,FIN:FI,ITALY:IT,ITA:IT,SPAIN:ES,ESP:ES,PORTUGAL:PT,AUSTRIA:AT,BELGIUM:BE,LUXEMBOURG:LU,BRAZIL:BR,BRA:BR,TURKEY:TR,VIRGIN ISLANDS BRITISH:VG,BRITISH VIRGIN ISLANDS:VG,JERSEY:JE,GUERNSEY:GG,POLAND:PL,CZECH REPUBLIC:CZ,GREECE:GR,CYPRUS:CY,SOUTH AFRICA:ZA,UNITED ARAB EMIRATES:AE").split(","))
R = []   # (state, number, name, home country or None, an officer named?)
for r in socrata("data.ny.gov", "n9v6-gdp6", where=q("entity_type like 'FOREIGN%' AND (jurisdiction is null OR jurisdiction not in('New York','Delaware','New Jersey'))")):
    j = " ".join(norm(r.get("jurisdiction")))
    if j in HOME or j and j not in LAND: continue
    R.append(("NY", re.sub(r"\D", "", r["dos_id"]), clean(r["current_entity_name"]), LAND.get(j), bool(clean(r.get("chairman_name")))))
CT = [(r["id"], clean(r["name"]), LAND.get(" ".join(norm(r["country_formation"])))) for r in socrata("data.ct.gov", "n7gp-d28j", where=q("country_formation is not null AND country_formation not in('United States','USA','UNITED STATES','US')")) if r.get("country_formation")]
CT = [x for x in CT if x[2]]; HAS = set()
for i in range(0, len(CT), 80):
    HAS |= {r["business_id"] for r in json.loads(curl("https://data.ct.gov/resource/ka36-64k6.json?$select=business_id&$limit=5000&$where=" + q("business_id in(" + ",".join(f"'{x[0]}'" for x in CT[i:i + 80]) + ")"), 120))}
R += [("CT", i, n, l, i in HAS) for i, n, l in CT]
for s, *_ in R: st["from abroad, or no country named: " + s] += 1
if not TEST and len(R) < 5000: raise SystemExit(f"too few: {dict(st)}: nothing written")
WORLD = [c for c in leinames.WORLD if c != "US"] + ["PH", "TH", "MY", "ID", "VN", "PK", "EG", "CL", "CO", "PE", "AR", "PA", "KE", "NG", "GH", "MA", "TW", "MH", "LB", "JO", "UA", "KZ", "GE", "EE", "LV", "LT", "SK", "SI", "HR", "RS", "IS", "BB", "BS"]
N = leinames.load({(l or c, n) for _, _, n, l, _ in R for c in ([l] if l else [*WORLD, "US"])}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("usabroad-v1"); URL = {"NY": "https://data.ny.gov/resource/n9v6-gdp6.json?dos_id=", "CT": "https://data.ct.gov/resource/n7gp-d28j.json?id="}
for s, i, n, l, named in R:
    if l: F = [N.find(l, n)]
    else:
        G = [(c, N.find(c, n)) for c in WORLD]; F = [r for c, r in G if r and legal(c, n)[1]] or [r for c, r in G if r and len(n.split()) > 2]   # with its legal form, or a long name
        if N.find("US", n): st["left out: an American company has the same name"] += 1; continue
    F = [r for r in F if r]
    if len(F) != 1: st["left out: no home company of that name" if not F else "left out: the name stands in several countries"] += 1; continue
    lei = F[0][0]; st["joined " + s] += 1; st["joined, with a named officer: " + s] += named; st["joined, with a named officer"] += named
    link(W, {"from": company_bid("US-" + s, i), "to": of(lei), "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": .85 if l else .8, "method": "country+exact_legal_name_unique", "ev": {"src": f"us-{s.lower()}-abroad", "seen": DAY, "url": URL[s] + i, "name": n, "home_name": N.info[lei][0]}})
W.close(dict(st))
