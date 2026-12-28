"""usagent-v1: the named person who answers for an American company at the company's own address: its registered agent, as the State registers print him. Colorado (data.colorado.gov 4ykn-tg5h), Virginia (data.virginia.gov, State Corporation Commission), Iowa (data.iowa.gov 554, CC BY 4.0), Oregon (data.oregon.gov tckn-sxa6),
Washington DC (opendata.dc.gov), and New York's closed companies with the chief executive they last filed (data.ny.gov 2tms-hftb, kind 3). These companies stand in us-v1, us2-v1, reg2-v1 and nyall-v1 without a person.
A registered agent is NOT stated to be an owner, and the record says so. Taken only where the agent is a person, his address is the company's own address, and he serves ten companies or fewer. Measured on Connecticut (27 December 2026), which prints agents and owners both: of 483,071 such companies the agent is also an owner or officer in 88.2%, and bears an owner's surname in 92.2%; New York, chief executives: 84.3% and 90.2% of 47,748.
At another address the figure falls to 5% to 68%: those are left out. Kept: name, role, day. Never kept: any address. Prints counts only.   Usage: build_usagent.py [test]"""
import collections, csv, io, json, os, re, sys, tempfile, time, urllib.parse, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
st = collections.Counter(); T = tempfile.mkdtemp(); MOST = 200_000 if TEST else None
SUB = {"STREET": "ST", "AVENUE": "AVE", "ROAD": "RD", "DRIVE": "DR", "LANE": "LN", "COURT": "CT", "PLACE": "PL", "BOULEVARD": "BLVD", "NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W", "CIRCLE": "CIR", "TERRACE": "TER", "PARKWAY": "PKWY", "HIGHWAY": "HWY"}
def ad(s, z): w = [SUB.get(x, x) for x in re.sub(r"[^A-Z0-9 ]", " ", (s or "").upper()).split()]; z = re.sub(r"\D", "", z or "")[:5]; return (" ".join(w[:3]), z) if len(w) > 1 and len(z) == 5 else None
BAD = re.compile(r"\b(PLC|AGENTS?|AGENCY|REGISTERED|LAW|LEGAL|FIRM|OFFICES?|ATTORNEYS?|ACCOUNTING|TAX|CPAS?|REALTY|REAL|ESTATE|SECRETARY|STATE|DEPARTMENT|CENTER|INCORPORATORS?|INCORPORATING|FILINGS?|CORPORATE|BUSINESS|CONSULTING|CONSTRUCTION|HOMES?|HOUSE|THE|OF|AND|FOR|MINISTR(Y|IES)|SCHOOL|UNITED|STATES|RANCH|FARMS?|SHOP|STUDIO|SALON|DESIGNS?|MEDIA|LOGISTICS|TRUCKING|TRANSPORT|NONE|SAME|VACANT|UNKNOWN|RESIGNED|MANAGER|MEMBER|PRESIDENT|OWNER|DIRECTOR)\b")
def person(first, mid=None, last=None):   # a clean person's name, or nothing
    n = clean(" ".join(x for x in (first, mid, last) if x)); n = re.sub(r"(?i)^(c/o|attn:?|attention:?|%)\s*", "", n)
    if last is None and n.count(",") == 1 and not re.search(r"(?i),\s*(jr|sr|ii|iii|iv|esq|cpa|md|m\.d|phd|dds|attorney|president|member|manager|owner)\b\.?", n): n = person_name(n)
    n = clean(re.sub(r"(?i),?\s*\b(esq(uire)?|cpa|m\.?d\.?|ph\.?d\.?|dds|president|ceo|chairman|owner|member|manager|attorney at law|r\.a\.)\b\.?", " ", n)).strip(" ,.;:-'\""); w = norm(n)
    if not 2 <= len(w) <= 5 or re.search(r"[\d@&/#]", n) or is_org(n) or BAD.search(" ".join(w)) or len(w[-1]) < 2 or len(w[0]) < 1 or max(map(len, w)) < 3: return None
    return re.sub(r"\b(Ii|Iii|Iv)\b", lambda m: m[0].upper(), n.title()) if n.isupper() or n.islower() else n
W = writer("usagent-v1"); SHOW = "Registered agent, at the company's own address (not stated to be an owner)"
def write(bid, scheme, num, nm, role, status, conf, ev, **kw):
    x = person_bid(f"{scheme}-AGENT:{num}|{' '.join(sorted(norm(nm)))}"); W.put("entities", x, {"bid": x, "kind": "person", "name": nm, "country": "US", "method": "unresolved_local"})
    link(W, {"from": x, "to": bid, "type": "officer_of", "role": role, "status": status, "basis": "source_states", "conf": conf, "method": "unresolved_local", "ev": ev, **kw})
def agents(state, rows, src, url):   # rows: number, name, agent's address, company's addresses, open today
    R = []; many = collections.Counter()
    for num, nm, a, own, live in rows:
        st[state + " companies with an agent"] += 1
        if not nm: st[state + " agent is a firm"] += 1; continue
        w = norm(nm); k = (w[0], w[-1], a[1] if a else ""); many[k] += 1; st[state + " agent is a person"] += 1
        if a and a in own: R.append((num, nm, k, live))
    ev = {"src": src, "seen": DAY, "url": url}
    for num, nm, k, live in R:
        if many[k] > 10: st[state + " serves more than ten companies"] += 1; continue
        write(company_bid("US-" + state, num), "US-" + state, num, nm, SHOW, "active" if live else "recorded", 0.88, ev, agent="own_address"); st[state + " NAMED"] += 1; st["NAMED"] += 1
    print(state, {k: v for k, v in st.items() if k.startswith(state + " ")}, flush=True)
def soda(dom, ds, cols, where=None, page=500_000):
    off = 0
    while True:
        rows = list(csv.DictReader(io.StringIO(curl(f"https://{dom}/resource/{ds}.csv?" + urllib.parse.urlencode({"$select": cols, "$limit": min(page, MOST or page), "$offset": off, "$order": ":id", **({"$where": where} if where else {})}), 900).decode("utf-8-sig", "replace")))); yield from rows; off += len(rows)
        if len(rows) < page or MOST: return
def colorado():
    for r in soda("data.colorado.gov", "4ykn-tg5h", "entityid,entitystatus,principaladdress1,principalzipcode,agentfirstname,agentmiddlename,agentlastname,agentprincipaladdress1,agentprincipalzipcode"):
        if not clean(r["entityid"]): continue
        f, l = clean(r["agentfirstname"]), clean(r["agentlastname"]); yield clean(r["entityid"]), person(f, clean(r["agentmiddlename"]), l) if f and l else None, ad(r["agentprincipaladdress1"], r["agentprincipalzipcode"]), {ad(r["principaladdress1"], r["principalzipcode"])}, r["entitystatus"] in ("Good Standing", "Exists", "Delinquent")
def virginia():
    s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_reg2.py")).read(); g = {"__file__": os.path.abspath(__file__)}; old = sys.argv; sys.argv = ["reg2", "none"]; exec(compile(s[:s.index("def virginia(W):")], "reg2", "exec"), g); sys.argv = old; seen = set()
    for f in g["FORM"]:
        for n, r in enumerate(g["va_rows"](f)):
            if MOST and n > MOST: break
            i = clean(r.get("EntityID"))
            if not i or i in seen or re.match(r"rejected|void", clean(r.get("StatusReason")), re.I): continue
            seen.add(i); a = ad(clean(r.get("RA-Street1")), clean(r.get("RA-Zip"))); yield i, person(clean(r.get("RA-Name"))) if clean(r.get("RA-Name")) else None, a, {ad(clean(r.get("Street1")), clean(r.get("Zip")))}, clean(r.get("Status")).upper() in ("ACTIVE", "PENDINACT")
def iowa():
    p = os.path.join(T, "ia.zip"); curl("https://idh-be.iowa.gov/api/v1/datasets/554/rows.csv", 900, p); z = zipfile.ZipFile(p)
    for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8-sig", "replace")):
        if clean(r["corp_number"]): yield clean(r["corp_number"]), person(clean(r["registered_agent"])) if clean(r["registered_agent"]) else None, ad(r["ra_address_1"], r["ra_zip"]), {ad(r["ho_address_1"], r["ho_zip"])}, True
def oregon():
    C = {}
    for r in soda("data.oregon.gov", "tckn-sxa6", "registry_number,associated_name_type,first_name,middle_name,last_name,address,zip"):
        o = C.setdefault(clean(r["registry_number"]), [None, None, set()]); t = r["associated_name_type"]
        if t == "REGISTERED AGENT": f, l = clean(r["first_name"]), clean(r["last_name"]); o[0] = person(f, clean(r["middle_name"]), l) if f and l else None; o[1] = ad(r["address"], r["zip"])
        elif t in ("PRINCIPAL PLACE OF BUSINESS", "MAILING ADDRESS"): o[2].add(ad(r["address"], r["zip"]))
    for i, (nm, a, own) in C.items():
        if i: yield i, nm, a, own, True
def dc():
    B = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Business_Licensing_and_Grants_WebMercator/FeatureServer/0/query?"; last = 0
    while True:
        F = json.loads(curl(B + urllib.parse.urlencode({"where": f"OBJECTID>{last}", "outFields": "OBJECTID,FILE_NUMBER,ENTITY_STATUS,BUSNIESS_ADDRESS_LINE1,ZIPCODE,RA_NAME,RA_ADDRESS1,RA_ZIPCODE", "orderByFields": "OBJECTID", "resultRecordCount": 2000, "returnGeometry": "false", "f": "json"}), 200)).get("features") or []
        for x in F:
            r = x["attributes"]; last = max(last, r["OBJECTID"])
            if clean(r["FILE_NUMBER"]): yield clean(r["FILE_NUMBER"]), person(clean(r["RA_NAME"])) if clean(r["RA_NAME"]) else None, ad(r["RA_ADDRESS1"], r["RA_ZIPCODE"]), {ad(r["BUSNIESS_ADDRESS_LINE1"], r["ZIPCODE"])}, bool(re.match(r"(?i)active|good", clean(r["ENTITY_STATUS"])))
        if not F or MOST and last > MOST: return
agents("CO", colorado(), "us-co-sos", "https://data.colorado.gov/d/4ykn-tg5h"); agents("VA", virginia(), "us-va-scc", "https://data.virginia.gov/organization/scc"); agents("IA", iowa(), "us-ia-sos", "https://data.iowa.gov/catalog/dataset/554")
agents("OR", oregon(), "us-or-sos", "https://data.oregon.gov/d/tckn-sxa6"); agents("DC", dc(), "us-dc-dlcp", "https://opendata.dc.gov/datasets/corporate-registration")
live, told = set(), set()   # open companies, and those of them whose chief executive is on the list of open companies already (ny-v1)
for r in soda("data.ny.gov", "n9v6-gdp6", "dos_id,chairman_name"):
    if r["dos_id"].isdigit(): live.add(int(r["dos_id"])); clean(r["chairman_name"]) and told.add(int(r["dos_id"]))
if not TEST and len(live) < 4_000_000: raise SystemExit("New York's active list is short: nothing written")
X = {}
for r in soda("data.ny.gov", "2tms-hftb", "corpid_num,date_filed,name", "addr_type='3'"):
    i = r["corpid_num"]; st["NY chief executives filed"] += 1
    if not i.isdigit() or int(i) in told: continue
    nm, d = person(r["name"]), (r["date_filed"] or "")[:10]
    if nm and d >= X.get(int(i), ("",))[0]: X[int(i)] = (d, nm)
ev = {"src": "us-ny-dos", "seen": DAY, "url": "https://data.ny.gov/d/2tms-hftb"}
for i, (d, nm) in X.items(): write(company_bid("US-NY", str(i)), "US-NY", i, nm, "Chief executive officer, as last filed with the State" if i in live else "Chief executive officer, last filed before the company closed", "active" if i in live else "recorded", 0.9, ev, as_of=d or None); st["NY open companies NAMED" if i in live else "NY closed companies NAMED"] += 1; st["NAMED"] += 1
if not TEST and st["NAMED"] < 2_300_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
