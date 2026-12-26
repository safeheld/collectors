"""places-v1: places of business in every country whose trade money laundering law covers (estate agents, accountants, tax advisers, lawyers, notaries, banks, money changers and senders, lenders, insurers, casinos and betting, jewellers, gold
and coin dealers, art and antique dealers, auction houses, car and boat dealers, pawnbrokers), in trades a buyer looks at more closely (freight and customs agents, charities, arms), and, in countries whose company register is not open, the firms that supply other firms (makers, wholesalers,
exporters, builders, software, energy, haulage). Read from the open map of places of the Overture Maps Foundation (sources Meta, Microsoft, Foursquare, BrightQuery and others; CDLA Permissive 2.0, Apache 2.0 and CC0: business use allowed).
A place is not a register entry: each record says so and stays `unresolved` until a register confirms the firm behind it. Kept: trading name, trade, town, region, postcode, country, website, brand, number of outlets. Not kept: street, telephone,
e-mail, and any name that reads as a private person's. Closed places are left out. Prints counts only.   Usage: build_places.py [test] [numbers of the files to read]"""
import collections, os, re, subprocess, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
import duckdb
B = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/"; st = collections.Counter()
rel = sorted(re.findall(r"<Prefix>release/(\d{4}-\d\d-\d\d\.\d+)/", curl(B + "?list-type=2&prefix=release/&delimiter=/", 60).decode()))[-1]
FILES = [B + k for k in re.findall(r"<Key>([^<]+\.parquet)</Key>", curl(f"{B}?list-type=2&prefix=release/{rel}/theme=places/", 60).decode())]; print("release", rel, "files", len(FILES), flush=True)
if len(FILES) < 4: raise SystemExit("the list of files has changed: nothing written")
if ARGS: FILES = [FILES[int(a)] for a in ARGS]
GROUPS = {   # what the law calls the trade -> what the map calls it
    "Estate agency and property": "real_estate_agent real_estate_service real_estate_investment commercial_real_estate property_management real_estate_law",
    "Accounting and tax": "accountant tax_service bookkeeper tax_office", "Law and notaries": "attorney_or_law_firm legal_service notary_public",
    "Banking, lending and money services": "bank_or_credit_union bank credit_union money_transfer_service currency_exchange mortgage_broker mortgage_lender installment_loans check_cashing_payday_loans auto_loan_provider business_financing stock_and_bond_broker investing financial_service financial_advising investment_management_company broker trusts",
    "Insurance": "insurance_agency", "Company formation and business brokers": "holding_company business_broker", "Casinos, betting and lotteries": "casino betting_center bingo_hall lottery_vendor",
    "Jewellery, gold and watches": "jewelry_store goldsmith gold_buyer coin_dealer diamond_dealer watch_store jewelry_manufacturer jewelry_and_watches_manufacturer", "Art, antiques and auctions": "art_gallery antique_store auction_house", "Pawnbroking": "pawn_shop",
    "Cars, boats and aircraft": "auto_dealer vehicle_dealer boat_dealer aircraft_dealer auto_broker car_auction", "Freight and customs": "freight_forwarding_agency customs_broker freight_and_cargo_service import_export_service importer exporter",
    "Charities": "charity_organization non_governmental_association", "Arms": "gun_and_ammo_store"}
SUPPLY = "manufacturer wholesaler supplier_or_distributor b2b_service corporate_or_business_office building_or_construction_service software_development it_consultant telecommunications_service security_service employment_agency industrial_equipment_manufacturer commercial_industrial b2b_mining b2b_oil_and_gas chemical_plant shipping_or_delivery_service".split()
OPEN = set("GB FR BR RU AU JP ES RO PE CO UA SE NO CL CA HK DK AR SG IE CH TW IL SK CZ PL CY FI LV EE PY MD SI EC US DE".split())   # company registers already held
WATCH = {"Freight and customs", "Charities", "Arms"}   # not covered by that law in most countries, but trades a buyer looks at more closely
AML = {c: g for g, cs in GROUPS.items() for c in cs.split()}; SKIP = set("atm post_office shipping_center package_locker homeowner_association courier_and_delivery_service bail_bonds_service".split())
c = duckdb.connect("/tmp/places.db"); c.execute(f"install httpfs; load httpfs; set memory_limit='{1500 if TEST else 9000}MB'; set temp_directory='/tmp/duckp'; set preserve_insertion_order=false; set http_retries=8; set http_timeout=600000; set threads=2")
c.execute("create or replace table p (id varchar, n varchar, en varchar, b varchar, w varchar, t varchar, z varchar, r varchar, co varchar, c varchar, h varchar[], cf double, ds varchar)")
lst = lambda x: "[" + ",".join(f"'{y}'" for y in x) + "]"
for f in FILES:
    for t in range(4):
        try:
            c.execute(f"""insert into p select id, names."primary", names.common['en'], brand.names."primary", websites[1], addresses[1].locality, addresses[1].postcode, addresses[1].region, addresses[1].country, taxonomy."primary", taxonomy.hierarchy, confidence, sources[1].dataset
              from read_parquet('{f}') where confidence >= 0.6 and coalesce(operating_status, 'open') not in ('permanently_closed') and addresses[1].country is not null and names."primary" is not null
              and (list_has_any(taxonomy.hierarchy, {lst(AML)}) or addresses[1].country not in ({','.join(f"'{x}'" for x in sorted(OPEN))}) and list_has_any(taxonomy.hierarchy, {lst(SUPPLY)}))"""); break
        except duckdb.Error as e:
            print("again", str(e)[:120], flush=True); time.sleep(30)
            if t == 3: raise SystemExit("a file could not be read: nothing written")
    print(f[-60:], c.execute("select count(*) from p").fetchone()[0], flush=True)
PRONE = {"Estate agency and property", "Accounting and tax", "Law and notaries", "Insurance", "Banking, lending and money services", "Art, antiques and auctions"}   # trades where the sign often carries a person's own name
LEX = re.compile(r"REALT|REAL ESTATE|ESTATES?\b|PROPERT|HOMES?\b|IMMO|INMO|IMOB|IMOV|INMUEB|FINCAS|MAKELAAR|VASTGOED|M(A|AE)GLER|EIENDOM|FASTIGHET|NIERUCHOM|REALITN|NEKRETNIN|INGATLAN|EMLAK|GAYRIMENKUL|\bLAW\b|LEGAL|ABOGAD|ADVOGAD|AVOCAT|AVVOCAT|ADVOKAT|ADVOCA|KANZLEI|KANCELAR|HUKUK|NOTAR|\bTAX|FISCAL|STEUER|ACCOUNT|COMPTA|CONTAB|COMMERCIALIST|BOOKKEEP|BOEKHOUD|KSIEGOW|UCETN|MUHASEB|"
                 r"BANK|BANQUE|BANCO|BANCA|SPARKASSE|CREDIT|KREDIT|CAJA|FINAN|LOAN|MORTGAGE|HYPOTHE|INSUR|ASSUR|SEGURO|ASSICURA|VERSICHER|SIGORTA|POJIST|UBEZPIECZ|VERZEKER|EXCHANGE|CAMBIO|MONEY|WESTERN UNION|REMIT|GALLER|GALER|ANTIQ|ANTIK|\bART\b|KUNST|AUCTION|INVEST|CAPITAL|WEALTH|ADVIS|CONSULT|PARTNER|OFFICE|STUDIO|BUREAU|BURO|OFICINA|AGENC|AGENZIA|AGENTUR|\d")
FAR = re.compile(r"公司|事務所|事务所|不動産|不动产|房产|房產|地产|地產|银行|銀行|金庫|会計|會計|会计|税理|法律|保険|保险|保險|証券|证券|부동산|공인중개사|은행|법률|법무|회계|세무|보험|عقار|بنك|مصرف|محام|تأمين|صراف|недвиж|банк|агент|юрид|адвокат|нотар|страх|บริษัท|ธนาคาร|สำนักงาน|נדל|בנק|ביטוח|משרד|τραπεζ|ακινητ|μεσιτ|ασφαλ|λογιστ", re.I)
def group(r):
    for x in reversed(r["h"] or []):
        if x in SKIP: return None
        if x in AML: return AML[x]
    return "Supplier to other firms" if set(r["h"] or []) & set(SUPPLY) else None
def person(nm, g, brand):   # does the sign read as a private person's name?
    if g not in PRONE or brand: return False
    w = norm(nm); s = " ".join(w)
    if len(re.findall(r"[A-Za-z]", nm)) < 3: return not FAR.search(nm)
    return not (firm(nm) or is_org(nm) or LEX.search(s)) or bool(re.match(r"(MR|MRS|MS|DR|RECHTSANWALT(IN)?|ABOGAD[OA]|AVV|MAITRE|ME|LIC|NOTAIO|NOTAIRE) ", s)) and not firm(nm)
key = lambda n: " ".join(norm(n)) if len(re.findall(r"[A-Za-z]", n)) >= 3 else re.sub(r"\W+", "", n.casefold())
tidy = lambda x: clean(re.sub(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]", "", x or "")).strip(" `'\"*•|-_.,;:~") 
W = writer("places-v1"); by = collections.Counter(); land = collections.Counter()
c.execute("create or replace table q as select *, lower(regexp_replace(n, '[^\\p{L}\\p{N}]+', ' ', 'g')) k from p"); c.execute("drop table p")
cur = c.execute("select id,n,en,b,w,t,z,r,co,c,h,cf,ds,k from q order by co, k, t, cf desc"); H = [d[0] for d in cur.description]
def out(L):   # every place in one country under one sign: a chain is one record with its number of outlets, a single firm one record a town
    r0 = L[0]; g = group(r0); nm = tidy(r0["n"])
    if not g: st["other trades"] += len(L); return
    if len(nm) < 3 or len(nm) > 120 or person(nm, g, r0["b"]): st["names that may be a person's"] += len(L); return
    towns = collections.OrderedDict()
    for r in L: towns.setdefault((r["t"] or r["z"] or "").casefold(), []).append(r)
    chain = len(towns) > 3 or bool(r0["b"]) and len(L) > 1
    for part in ([L] if chain else list(towns.values())):
        r = max(part, key=lambda x: (bool(x["w"]), x["cf"])); web = re.sub(r"^www\.", "", urllib.parse.urlsplit(r["w"]).hostname or "") if r["w"] and r["w"].startswith("http") else None; en = clean(r["en"]) if r["en"] and key(r["en"]) != key(nm) else None; b = company_bid("PLACE", f"{r['co']}|{key(nm)}|{'' if chain else (r['t'] or r['z'] or '').casefold()}")
        far = len(re.findall(r"[A-Za-z]", nm)) < 3; reg = r["r"].split("-", 1)[1] if r["r"] and "-" in r["r"] else r["r"]
        W.put("entities", b, no({"bid": b, "kind": "company", "name": en if far and en else nm, "name_local": nm if far and en else None, "trading_name": clean(r["b"]) if r["b"] and key(r["b"]) != key(nm) else None, "country": r["co"], "region": None if chain else reg, "city": None if chain else clean(r["t"]).title() or None, "postcode": None if chain else r["z"],
            "activity": (r["c"] or "").replace("_", " ").replace("b2b ", "").capitalize(), "aml_trade": g if g in GROUPS and g not in WATCH else None, "watch_trade": g if g in WATCH else None, "website": web, "outlets": len(part) if len(part) > 1 else None, "identity": "unresolved", "status": "Trading (seen on an open map of places, not a company register)",
            "ev": {"src": "overture-places", "seen": DAY, "as_of": rel[:10], "url": "https://docs.overturemaps.org/guides/places/"}}))
        st["records"] += 1; st["with a website"] += bool(web); st["chains"] += chain; by[g] += 1; land[r["co"]] += 1
L, last = [], None
while True:
    rows = cur.fetchmany(20000)
    for t in rows:
        r = dict(zip(H, t)); st["places read"] += 1
        if (r["co"], r["k"]) != last:
            if L: out(L)
            L, last = [], (r["co"], r["k"])
        L.append(r)
    if not rows: break
if L: out(L)
print("by trade", by.most_common(), "\ncountries", len(land), land.most_common(60), flush=True)
if not TEST and not ARGS and st["records"] < 2_000_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
if ARGS and not TEST: raise SystemExit("some files alone are for a trial: nothing written")
W.close({**dict(st), "by_trade": dict(by), "release": rel})
