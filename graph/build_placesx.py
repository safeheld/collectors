"""placesx-v1-0..7: the rest of the world's places of business, beside the regulated trades of places-v1: shops, restaurants, hotels, garages, clinics, workshops, agencies, offices and the firms that supply other firms, in every country. Read from the
open map of places of the Overture Maps Foundation (sources Meta, Microsoft, Foursquare, BrightQuery and others; CDLA Permissive 2.0, Apache 2.0 and CC0: business use allowed). Not taken: monuments, nature, places of worship, parks, stations,
public offices, schools, holiday homes, and whatever has no trade written down. A place is not a register entry: each record says so and stays `unresolved` until a register confirms the firm behind it. Kept: trading name, trade, town, region, postcode,
country, website, brand, number of outlets. Not kept: street, telephone, e-mail, and every name that reads as a private person's: a list of first names is made on the day from the people we hold, and in trades where the sign often carries a person's own
name only names with a word of the trade or of a firm are taken. Eight parts, by name, so that one chain stays in one part. Prints counts only.   Usage: build_placesx.py <part 0-7> [test] [numbers of the files to read]"""
import collections, gzip, json, os, re, subprocess, sys, time, urllib.parse
PART = int(sys.argv.pop(1)); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm; from placekit import LEX, FAR, key, tidy
import duckdb
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_places.py")).read(); G = {}   # the trades places-v1 already carries: read from its own text, so the two never overlap and never leave a gap
exec(src[src.index("GROUPS = {"):src.index("c = duckdb.connect(")], G); AML, SUPPLY, OPEN, SKIP = G["AML"], G["SUPPLY"].split() if isinstance(G["SUPPLY"], str) else G["SUPPLY"], G["OPEN"], G["SKIP"]
B = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/"; st = collections.Counter()
rel = sorted(re.findall(r"<Prefix>release/(\d{4}-\d\d-\d\d\.\d+)/", curl(B + "?list-type=2&prefix=release/&delimiter=/", 60).decode()))[-1]
FILES = [B + k for k in re.findall(r"<Key>([^<]+\.parquet)</Key>", curl(f"{B}?list-type=2&prefix=release/{rel}/theme=places/", 60).decode())]; print("release", rel, "files", len(FILES), "part", PART, flush=True)
if len(FILES) < 4: raise SystemExit("the list of files has changed: nothing written")
if ARGS: FILES = [FILES[int(a)] for a in ARGS]
TOP = "food_and_drink shopping services_and_business health_care lifestyle_services lodging".split(); ALSO = "vehicle_service fueling_station travel_service rental_service sport_or_fitness_facility event_venue nightlife_venue gaming_venue arts_and_crafts_space educational_service".split()
OUT = sorted(SKIP | set("private_lodging holiday_rental_home atm public_restroom vending_machine family_service housing_or_property_service".split()))
OWNNAME = set("health_care lifestyle_services".split()); OWN2 = set("professional_service home_service design_service media_service technical_service event_or_party_service animal_or_pet_service agricultural_service vehicle_service travel_service legal_service financial_service real_estate_service educational_service".split())   # trades where the sign often carries a person's own name
# first names, from the people we hold: a word that opens people's names far more often than companies'
P, C, np_, nc = collections.Counter(), collections.Counter(), 0, 0
for b in ("uk-officers-v1-0", "fr-v1", "br-v1-0", "no-v1", "es-v1", "ch-v1", "ee-v1", "lv-v1", "cz-v1", "pl-v1", "ro-v1", "nppes-v1", "fmcsa-v1", "us5500-v1", "itrui-v1", "mx-psm-v1", "icij-v1", "sec-v1", "de-v1", "in-v1"):
    for i in range(1 if TEST else 5):
        d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if '"kind":"person"' in l: w = norm(json.loads(l).get("name")); np_ += 1; P.update({w[0], w[1]} if len(w) > 2 else {w[0]} if w else set())
            elif '"kind":"company"' in l: w = norm(json.loads(l).get("name")); nc += 1; C.update(set(w))
GIVEN = {w for w, n in P.items() if n >= 12 and len(w) > 2 and w.isalpha() and n / max(np_, 1) > 3 * C[w] / max(nc, 1)}; print("people read", np_, "companies read", nc, "first names", len(GIVEN), flush=True)
if len(GIVEN) < (300 if TEST else 3000): raise SystemExit("too few first names: nothing written")
c = duckdb.connect("/tmp/placesx.db"); c.execute(f"install httpfs; load httpfs; set memory_limit='{1500 if TEST else 9000}MB'; set temp_directory='/tmp/duckpx'; set preserve_insertion_order=false; set http_retries=8; set http_timeout=600000; set threads={2 if TEST else 4}")
c.execute("create or replace table p (n varchar, en varchar, b varchar, w varchar, t varchar, z varchar, r varchar, co varchar, c varchar, h varchar[], cf double, k varchar)")
lst = lambda x: "[" + ",".join(f"'{y}'" for y in x) + "]"; K = "lower(regexp_replace(names.\"primary\", '[^\\p{L}\\p{N}]+', ' ', 'g'))"
for f in FILES:
    for t in range(4):
        try:
            c.execute(f"""insert into p select names."primary", names.common['en'], brand.names."primary", websites[1], addresses[1].locality, addresses[1].postcode, addresses[1].region, addresses[1].country, taxonomy."primary", taxonomy.hierarchy, confidence, {K}
              from read_parquet('{f}') where confidence >= 0.6 and coalesce(operating_status, 'open') not in ('permanently_closed') and addresses[1].country is not null and names."primary" is not null
              and hash(addresses[1].country || '|' || {K}) % 8 = {PART} and (taxonomy.hierarchy[1] in ({','.join(f"'{x}'" for x in TOP)}) or list_has_any(taxonomy.hierarchy, {lst(ALSO)})) and not list_has_any(taxonomy.hierarchy, {lst(OUT)})
              and not (list_has_any(taxonomy.hierarchy, {lst(AML)}) or addresses[1].country not in ({','.join(f"'{x}'" for x in sorted(OPEN))}) and list_has_any(taxonomy.hierarchy, {lst(SUPPLY)}))"""); break
        except duckdb.Error as e:
            print("again", str(e)[:120], flush=True); time.sleep(30)
            if t == 3: raise SystemExit("a file could not be read: nothing written")
    print(f[-60:], c.execute("select count(*) from p").fetchone()[0], flush=True)
TRADE = re.compile(r"HAIR|SALON|SALAO|BEAUT|BELLEZA|BELEZA|BARB|COIFF|FRIS|PELUQ|CABELE|PARRUCCH|KAPPER|KUAFOR|NAIL|UNHAS|NAGEL|ONGLE|SPA\b|MASSAG|FITNESS|GYM|YOGA|TATTOO|CLINI|KLINIK|MEDIC|DENT|ZAHN|ORTHO|OPTI|FISIO|PHYSIO|KINE\b|CHIRO|PSYCH|PSICO|THERAP|TERAP|PHARMA|FARMAC|APOTHE|APTEK|HOSPITAL|HEALTH|SALUD|SAUDE|SANTE|SALUTE|CARE\b|CENT(RO|ER|RE|RUM)|LAB\b|LABOR|VET|PET\b|DOG|HOTEL|HOSTEL|RESTAUR|CAFE|KAFE|COFFEE|BAR\b|PUB\b|PIZZ|GRILL|KITCHEN|FOOD|BAKER|PANAD|PADARIA|BOULANG|BACKER|MARKET|MERCA|MARCH|SHOP|STORE|TIENDA|LOJA|BOUTIQUE|NEGOZIO|BUTIK|MAGAZ|AUTO|MOTOR|CAR\b|CARS\b|GARAGE|TALLER|OFICINA|OFFICINA|WERKSTATT|TYRE|TIRE|GOMM|PNEU|REPAR|ELECTR|ELEKTR|PLUMB|SANITAR|HEIZUNG|ROOF|DACH|CONSTR|BUILD|BAU\b|OBRAS|TRANSPORT|TRAVEL|TOUR|VIAJE|VIAGG|VOYAGE|REISE|PHOTO|FOTO|FILM|MEDIA|DESIGN|PRINT|IMPRE|DRUCK|TECH|SOFT|SYSTEM|SERVI|SOLU|GARDEN|JARDIN|GARTEN|FLOR|BLUME|FLEUR|SCHOOL|ESCUELA|ESCOLA|ECOLE|SCUOLA|ACADEM|AKADEM|CLUB|CLEAN|LIMPI|WASH|LAUNDR|LAVAND|SHOE|FASHION|MODA|MODE\b|DECOR|MUEB|MOVEIS|MOBEL|FURNIT|HARDWARE|FERRET|QUINCAIL|GROUP|GRUPO|GRUPPO|GRUPPE|HOUSE|CASA|HAUS|MAISON|GARE|EVENT|FEST|PARTY|WEDDING|&", re.I)
LEAD = set("CHEZ LA LE LES EL LOS LAS THE CASA CAFE BAR DA DAS DER DIE DEL O A AL IL LO AU AUX UN UMA ZUM ZUR RESTAURANTE RESTAURANT SAN SANTA SAINT ST".split()); TITLE = re.compile(r"^(MR|MRS|MS|DR|DRA|PROF|LIC|ING|MED|DOTT|DOTTSSA|DIPL|SRI|SHRI|SMT) ")
def person(nm, h, brand):   # does the sign read as a private person's name?
    if brand or firm(nm) or is_org(nm) and re.search(r"[A-Za-z]{3}", nm): return False
    own = bool(set(h) & (OWNNAME | OWN2)); n = len(re.findall(r"[A-Za-z]", nm))
    if n < 3: return own and not FAR.search(nm) and len(re.sub(r"\W", "", nm)) <= 12
    w = norm(nm); s = " ".join(w)
    if TITLE.match(s): return True
    if TRADE.search(s) or LEX.search(s): return False
    if own: return True   # hairdressers, doctors, plumbers: a sign that names no trade and no firm is left out
    return 2 <= len(w) <= 4 and all(x.isalpha() for x in w) and w[0] not in LEAD and (w[0] in GIVEN or w[-1] in GIVEN and w[0] not in C)
W = writer(f"placesx-v1-{PART}"); by = collections.Counter(); land = collections.Counter()
cur = c.execute("select n,en,b,w,t,z,r,co,c,h,cf,k from p order by co, k, t, cf desc"); H = [d[0] for d in cur.description]
def out(L):   # every place in one country under one sign: a chain is one record with its number of outlets, a single firm one record a town
    r0 = L[0]; nm = tidy(r0["n"])
    if len(nm) < 3 or len(nm) > 120 or not re.search(r"[^\W\d_]{2}", nm): st["no usable name"] += len(L); return
    w0 = norm(nm)
    if len(w0) == 1 and TRADE.search(w0[0]) and len(w0[0]) <= 14 and not r0["b"]: st["a sign that only says the trade"] += len(L); return   # "Hotel", "Clinic"
    if person(nm, r0["h"] or [], r0["b"]): st["names that may be a person's, left out"] += len(L); return
    towns = collections.OrderedDict()
    for r in L: towns.setdefault((r["t"] or r["z"] or "").casefold(), []).append(r)
    chain = len(towns) > 3 or bool(r0["b"]) and len(L) > 1
    for part in ([L] if chain else list(towns.values())):
        r = max(part, key=lambda x: (bool(x["w"]), x["cf"])); web = None
        if r["w"] and r["w"].startswith("http"):
            try: web = re.sub(r"^www\.", "", urllib.parse.urlsplit(r["w"]).hostname or "") or None
            except ValueError: pass
        en = clean(r["en"]) if r["en"] and key(r["en"]) != key(nm) else None; b = company_bid("PLACE", f"{r['co']}|{key(nm)}|{'' if chain else (r['t'] or r['z'] or '').casefold()}")
        far = len(re.findall(r"[A-Za-z]", nm)) < 3; reg = r["r"].split("-", 1)[1] if r["r"] and "-" in r["r"] else r["r"]; act = (r["c"] or "").replace("_", " ").replace("b2b ", "").capitalize()
        W.put("entities", b, no({"bid": b, "kind": "company", "name": en if far and en else nm, "name_local": nm if far and en else None, "trading_name": clean(r["b"]) if r["b"] and key(r["b"]) != key(nm) else None, "country": r["co"], "region": None if chain else reg, "city": None if chain else clean(r["t"]).title() or None, "postcode": None if chain else clean(r["z"]) or None,
            "activity": act or None, "website": web, "outlets": len(part) if len(part) > 1 else None, "identity": "unresolved", "status": "Trading (seen on an open map of places, not a company register)", "ev": {"src": "overture-places", "seen": DAY, "as_of": rel[:10], "url": "https://docs.overturemaps.org/guides/places/"}}))
        st["records"] += 1; st["with a website"] += bool(web); st["chains"] += chain; by[(r["h"] or ["?"])[0]] += 1; land[r["co"]] += 1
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
print("by trade", by.most_common(), "\ncountries", len(land), land.most_common(40), flush=True)
if not TEST and not ARGS and st["records"] < 2_000_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
if ARGS and not TEST: raise SystemExit("some files alone are for a trial: nothing written")
W.close({**dict(st), "by_trade": dict(by), "release": rel})
