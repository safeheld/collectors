"""Sanctions lists into the graph, straight from the official publishers (OFAC SDN, UK OFSI, UN, EU).
Each listing becomes a node with its own permanent ID. Where a list states a registration number for a country we hold
(UK company number, French SIREN, Colombian NIT), the listing is linked to that company's permanent ID (official_id).
Everything else stays as the listing itself until a later match. Prints counts only."""
import collections, csv, gzip, io, re, sys, os, json, urllib.request, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import pycountry
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()
from functools import lru_cache
@lru_cache(maxsize=None)
def iso(c):
    c = (c or "").strip()
    if not c: return None
    fix = {"UNITED KINGDOM": "GB", "RUSSIA": "RU", "IRAN": "IR", "SYRIA": "SY", "NORTH KOREA": "KP", "KOREA, NORTH": "KP", "VENEZUELA": "VE",
           "BOLIVIA": "BO", "TURKEY": "TR", "TÜRKIYE": "TR", "VIETNAM": "VN", "TAIWAN": "TW", "BURMA": "MM", "CZECH REPUBLIC": "CZ", "UAE": "AE"}
    if c.upper() in fix: return fix[c.upper()]
    try: return pycountry.countries.lookup(c).alpha_2
    except LookupError:
        try: return pycountry.countries.search_fuzzy(c)[0].alpha_2
        except Exception: return None
REG = re.compile(r"(Registration ID|Registration Number|Company Number|Tax ID No\.|Business Registration Number|Business Number|Registration No\.|SIREN|NIT #|Government Gazette Number)\s*:?\s*([A-Za-z0-9\-/]+)\s*\(([^)]+)\)", re.I)
def dday(x):   # the day a party was listed, however the publisher writes it
    x = str(x or "").strip(); m = re.match(r"(\d{4})-(\d\d)-(\d\d)", x)
    if m: return m.group(0)
    m = re.match(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})", x)
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else None
rows = []; BARE = {}; WALLETS, RELATED = {}, []; SAID, PARENT = collections.defaultdict(list), {}   # the authority's own published reasons, and the parent company it names
def said(l, u, t):
    t = str(t or "").strip()
    if t and t not in SAID[(l, u)]: SAID[(l, u)].append(t)
# OFAC SDN (CSV with remarks carrying identifiers)
try:
    sdn = get("https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.CSV").decode("latin-1")
    try: cons = get("https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/CONS_PRIM.CSV").decode("latin-1")   # non-SDN consolidated lists (sectoral, NS-MBS and others)
    except Exception as e: cons = ""; print("OFAC consolidated", type(e).__name__, flush=True)
    for lst, body in (("OFAC-SDN", sdn), ("OFAC-CONS", cons)):
     for r in csv.reader(io.StringIO(body)):
         if len(r) < 12: continue
         uid, name, typ, prog, remarks = r[0], r[1], (r[2] or "").strip(), r[3], r[11]
         regs = [(iso(c), re.sub(r"[^A-Za-z0-9]", "", n)) for _, n, c in REG.findall(remarks or "")]
         dob = [int(y) for y in re.findall(r"DOB[^;]*?(\d{4})", remarks or "")]
         ctry = [iso(c) for c in re.findall(r"(?:nationality|citizen|Nationality of Registration)\s+([A-Za-z ,.'-]+?)(?:;|\.|$)", remarks or "")]
         rows.append({"list": lst, "uid": uid, "name": name, "type": "individual" if typ.lower() == "individual" else "entity", "programs": ", ".join(re.split(r"\]\s*\[", (prog or "").strip("[] "))), "regs": regs,
                      "dob": dob, "countries": [c for c in ctry if c], "aliases": []})
    ofac = {x["uid"]: x for x in rows if x["list"] in ("OFAC-SDN", "OFAC-CONS")}
    for fn, kind in (("ALT.CSV", "alt"), ("ADD.CSV", "add")):
        try:
            for r in csv.reader(io.StringIO(get(f"https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/{fn}").decode("latin-1"))):
                if len(r) < 4 or r[0] not in ofac: continue
                if kind == "alt" and r[3].strip() and r[3].strip() != "-0-": ofac[r[0]]["aliases"].append(r[3].strip())
                if kind == "add" and len(r) > 4 and iso(r[4]): ofac[r[0]]["countries"].append(iso(r[4]))
        except Exception as e: print("OFAC", fn, type(e).__name__, flush=True)
    try:   # the advanced file gives the day each party was listed
        import subprocess
        for lst, fn in (("OFAC-SDN", "SDN_ADVANCED.XML"), ("OFAC-CONS", "CONS_ADVANCED.XML")):
            subprocess.run(["curl", "-sSLf", "--retry", "4", "--max-time", "900", "-A", UA["User-Agent"], "-o", "/tmp/adv.xml", "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/" + fn], check=True); nd = 0
            ftype, rtype = {}, {}
            for _, e in ET.iterparse("/tmp/adv.xml"):
                tg = e.tag.split("}")[-1]
                if tg == "FeatureType" and (e.text or "").startswith("Digital Currency Address"): ftype[e.get("ID")] = e.text.split(" - ")[-1].strip()
                elif tg == "RelationType": rtype[e.get("ID")] = (e.text or "").strip()
                elif tg == "DistinctParty":   # wallet addresses the Treasury publishes for the party
                    u = e.get("FixedRef")
                    for f in e.iter():
                        if f.tag.split("}")[-1] == "Feature" and f.get("FeatureTypeID") in ftype:
                            for v in f.iter():
                                a = (v.text or "").strip()
                                if v.tag.split("}")[-1] == "VersionDetail" and re.fullmatch(r"[A-Za-z0-9:]{20,120}", a) and u in ofac: WALLETS.setdefault((lst, u), set()).add((ftype[f.get("FeatureTypeID")], a))
                elif tg == "ProfileRelationship" and e.get("Former") != "true": RELATED.append((lst, e.get("From-ProfileID"), e.get("To-ProfileID"), rtype.get(e.get("RelationTypeID")) or "Linked to"))
                if e.tag.endswith("}SanctionsEntry") or e.tag == "SanctionsEntry":
                    u = e.get("ProfileID"); ds = []
                    for v in e.iter():
                        if v.tag.split("}")[-1] == "Date":
                            q = {k.tag.split("}")[-1]: k.text for k in v}
                            if q.get("Year"): ds.append(f"{int(q['Year']):04d}-{int(q.get('Month') or 1):02d}-{int(q.get('Day') or 1):02d}")
                    if u in ofac and ds: ofac[u]["listed"] = min(ds + [ofac[u]["listed"]] if ofac[u].get("listed") else ds); nd += 1
                    e.clear()
                elif e.tag.split("}")[-1] in ("DistinctParty", "Location", "IDRegDocument"): e.clear()
            print("OFAC listing days", lst, nd, flush=True)
            try:
                import ofac as treasury
                N, S, kinds = treasury.more("/tmp/adv.xml", iso); q = [0, 0]
                for u, v in N.items():
                    if u in ofac and ofac[u]["type"] == "entity": q[0] += len(set(v) - set(ofac[u]["regs"])); ofac[u]["regs"] = sorted({x for x in ofac[u]["regs"] if x[0] and x[1]} | set(v))
                for u, v in S.items():
                    if u in ofac: ofac[u]["own"] = v; q[1] += len(v)
                print("OFAC numbers the short file leaves out", q[0], "names in their own script", q[1], "kinds of number", len(kinds), flush=True)
            except Exception as e: print("OFAC full numbers", type(e).__name__, str(e)[:120], flush=True)
    except Exception as e: print("OFAC listing days", type(e).__name__, str(e)[:120], flush=True)
    print("OFAC", len(ofac), flush=True)
except Exception as e: print("OFAC error", type(e).__name__, flush=True)
# UK Sanctions List (FCDO), the single UK list since 28 Jan 2026. Header row found by its "Unique ID" column.
try:
    t = list(csv.reader(io.StringIO(get("https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv").decode("utf-8-sig", "ignore"))))
    hi = next(i for i, r in enumerate(t[:10]) if any("unique id" in (c or "").lower() for c in r)); hdr = [h.strip() for h in t[hi]]
    col = lambda *ws: [i for i, h in enumerate(hdr) if all(w in h.lower() for w in ws)]
    uidc = col("unique id")[0]; namec = [hdr.index(f"Name {n}") for n in (1, 2, 3, 4, 5, 6) if f"Name {n}" in hdr]   # forenames 1-5, then surname or entity name (6)
    typec = (col("designation type") or col("entity type") or col("group type") or col("type"))[:1]
    regc = col("registration") + col("company number"); ctryc = (col("country of registration") or col("address country") or col("country"))[:1]
    progc = (col("regime") or [None])[:1]; seen = {}; dayc = (col("date designated") or col("date listed") or col("listed"))[:1]
    for r in t[hi + 1:]:
        if len(r) <= uidc or not r[uidc].strip(): continue
        uid = r[uidc].strip(); typ = (r[typec[0]] if typec else "").lower()
        rec = seen.setdefault(uid, {"list": "UK-FCDO", "uid": uid, "name": " ".join(r[i].strip() for i in namec if i < len(r) and r[i].strip()),
                                    "type": "individual" if "individual" in typ else "entity", "programs": r[progc[0]] if progc and progc[0] is not None else "", "regs": []})   # a ship stays "entity" here, as before
        rec.setdefault("aliases", []); rec.setdefault("dob", []); rec.setdefault("countries", [])
        if dayc and dayc[0] < len(r) and dday(r[dayc[0]]): rec["listed"] = min(dday(r[dayc[0]]), rec.get("listed") or "9999")
        nm = " ".join(r[i].strip() for i in namec if i < len(r) and r[i].strip())
        if nm and nm != rec["name"]: rec["aliases"].append(nm)
        for i in col("statement of reasons") + col("other information"): said("UK-FCDO", uid, r[i] if i < len(r) else "")
        for i in col("parent company"):
            if i < len(r) and r[i].strip(): PARENT.setdefault(("UK-FCDO", uid), set()).add(r[i].strip())
        for i in col("d.o.b") + col("dob"):
            if i < len(r): rec["dob"] += [int(y) for y in re.findall(r"(19\d{2}|20\d{2})", r[i] or "")]
        for i in col("nationality") + col("address country") + col("country of birth"):
            if i < len(r) and r[i].strip(): rec["countries"] += [c for c in (iso(x) for x in re.split(r"[;,(]", r[i])) if c]
        txt = " ".join(r[i] for i in range(len(r)) if i < len(hdr))
        for _, n, c in REG.findall(txt): rec["regs"].append((iso(c), re.sub(r"[^A-Za-z0-9]", "", n)))
        for i in regc:
            if i < len(r) and r[i].strip() and ctryc and ctryc[0] < len(r): rec["regs"].append((iso(r[ctryc[0]]), re.sub(r"[^A-Za-z0-9]", "", r[i])))
    rows += list(seen.values()); print("UK", len(seen), "columns", len(hdr), "reg columns", len(regc), flush=True)
except Exception as e: print("UK error", type(e).__name__, str(e)[:80], flush=True)
# US Consolidated Screening List (trade.gov): export-control and other US government lists beyond OFAC
# (BIS Entity List, Military End User List, Unverified List, Denied Persons, State Department lists). Treasury lists come from OFAC directly.
try:
    csl = json.loads(get("https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.json"))
    n = collections.Counter() if "collections" in globals() else None
    for r in csl.get("results", []):
        src = r.get("source") or ""
        if "Treasury" in src:   # numbers the Treasury prints with no country beside them: kept for bare_numbers below
            if str(r.get("type")).lower() == "entity":
                v = [re.sub(r"[^A-Za-z0-9]", "", i.get("number") or "") for i in r.get("ids") or [] if not i.get("country") and re.search(r"regist|tax id|company number|commerc", i.get("type") or "", re.I) and not re.search(r"country|date|status", i.get("type") or "", re.I)]
                v = [x for x in v if re.search(r"\d{5}", x) and len(x) <= 24]
                if v: BARE[str(r.get("entity_number"))] = (v, {c for c in (iso(x.get("country")) for x in r.get("addresses") or []) if c})
            continue
        short = "US-" + "".join(w[0] for w in re.findall(r"[A-Za-z]+", src.split("(")[0].split("-")[0]) if w[0].isupper())[:6]
        regs = [(iso(i.get("country")), re.sub(r"[^A-Za-z0-9]", "", i.get("number") or "")) for i in r.get("ids") or []
                if i.get("number") and re.search(r"regist|tax|business|company", (i.get("type") or ""), re.I)]
        rows.append({"list": short, "uid": r.get("id") or r.get("entity_number") or r.get("name"), "name": r.get("name") or "",
                     "type": "individual" if (r.get("type") or "").lower() == "individual" else "entity", "programs": src, "listed": dday(r.get("start_date")),
                     "regs": [x for x in regs if x[0] and x[1]], "aliases": [a for a in (r.get("alt_names") or []) if a][:30],
                     "dob": [int(y) for d in (r.get("dates_of_birth") or "").split(";") for y in re.findall(r"(19\d{2}|20\d{2})", d)] if isinstance(r.get("dates_of_birth"), str) else [],
                     "countries": [c for c in (iso(a.get("country")) for a in r.get("addresses") or []) if c]})
    print("US-CSL", sum(1 for x in rows if x["list"].startswith("US-")), flush=True)
except Exception as e: print("US-CSL error", type(e).__name__, str(e)[:80], flush=True)
# UN consolidated list
try:
    x = ET.fromstring(get("https://scsanctions.un.org/resources/xml/en/consolidated.xml")); n = 0
    for tag, typ in (("INDIVIDUAL", "individual"), ("ENTITY", "entity")):
        for e in x.iter(tag):
            f = lambda k: (e.findtext(k) or "").strip()
            said("UN", f("REFERENCE_NUMBER") or f("DATAID"), f("COMMENTS1")); rows.append({"list": "UN", "uid": f("REFERENCE_NUMBER") or f("DATAID"), "name": " ".join(v for v in (f("FIRST_NAME"), f("SECOND_NAME"), f("THIRD_NAME")) if v),
                         "type": typ, "programs": f("UN_LIST_TYPE"), "regs": [], "listed": dday(f("LISTED_ON")),
                         "dob": [int(y) for d in e.iter("INDIVIDUAL_DATE_OF_BIRTH") for y in re.findall(r"(19\d{2}|20\d{2})", " ".join(x.text or "" for x in d))],
                         "countries": [c for c in (iso(v.text) for v in list(e.iter("NATIONALITY")) + list(e.iter("COUNTRY")) for v in ([v] if v.tag == "COUNTRY" else v.iter("VALUE"))) if c],
                         "aliases": [a.findtext("ALIAS_NAME").strip() for a in list(e.iter("INDIVIDUAL_ALIAS")) + list(e.iter("ENTITY_ALIAS")) if (a.findtext("ALIAS_NAME") or "").strip()]}); n += 1
    print("UN", n, flush=True)
except Exception as e: print("UN error", type(e).__name__, flush=True)
# EU consolidated financial sanctions list (European Commission), one row per name, address, birth date or number of each listed party
try:
    rd = csv.DictReader(io.StringIO(get("https://webgate.ec.europa.eu/fsd/fsf/public/files/csvFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw").decode("utf-8-sig")), delimiter=";"); seen = {}
    for r in rd:
        uid = (r.get("Entity_EU_ReferenceNumber") or r.get("Entity_LogicalId") or "").strip()
        if not uid: continue
        nm = " ".join((r.get("NameAlias_WholeName") or "").split())
        rec = seen.setdefault(uid, {"list": "EU", "uid": uid, "name": nm, "type": "individual" if (r.get("Entity_SubjectType") or r.get("Entity_SubjectType_ClassificationCode") or "").lower().startswith("p") else "entity", "programs": r.get("Entity_Regulation_Programme") or "", "regs": [], "aliases": [], "dob": [], "countries": []})
        said("EU", uid, r.get("Entity_Remark")); q = dday(r.get("Entity_DesignationDate"))
        if q: rec["listed"] = min(q, rec.get("listed") or "9999")
        if nm and not rec["name"]: rec["name"] = nm
        elif nm and nm != rec["name"] and nm not in rec["aliases"]: rec["aliases"].append(nm)
        if (r.get("BirthDate_Year") or "").isdigit(): rec["dob"].append(int(r["BirthDate_Year"]))
        elif (r.get("BirthDate_BirthDate") or "")[:4].isdigit(): rec["dob"].append(int(r["BirthDate_BirthDate"][:4]))
        for k in ("Citizenship_CountryIso2Code", "Address_CountryIso2Code"):
            c = (r.get(k) or "").strip().upper()
            if len(c) == 2 and c != "00": rec["countries"].append(c)
        num, ctry = (r.get("Identification_Number") or "").strip(), (r.get("Identification_CountryIso2Code") or "").strip().upper()
        if num and len(ctry) == 2 and re.search(r"regist|tax|fiscal", (r.get("Identification_TypeDescription") or r.get("Identification_TypeCode") or "").lower()): rec["regs"].append((ctry, re.sub(r"[^A-Za-z0-9]", "", num)))
    seen = {k: v for k, v in seen.items() if v["name"]}; rows += list(seen.values()); print("EU", len(seen), "fields", len(rd.fieldnames or []), collections.Counter(v["type"] for v in seen.values()), flush=True)
except Exception as e: print("EU error", type(e).__name__, str(e)[:120], flush=True)
# Switzerland (SECO)
try:
    import subprocess
    for t in range(8):   # the server often breaks off: only a file with its closing tag counts
        b = subprocess.run(["curl", "-sS", "--max-time", "280", "-A", UA["User-Agent"], "https://www.sesam.search.admin.ch/sesam-search-web/pages/downloadXmlGesamtliste.xhtml?lang=en&action=downloadXmlGesamtlisteAction"], capture_output=True).stdout
        if b.rstrip().endswith(b"</swiss-sanctions-list>"): break
        print("CH-SECO broken off at", len(b), flush=True)
    x = ET.fromstring(b); n = 0; last = collections.Counter()
    place = {p.get("ssid"): p.findtext("country") for p in x.iter("place")}; prog = {}
    for p in x.iter("sanctions-program"):
        nm = next((k.text for k in p.findall("program-name") if k.get("lang") == "eng"), None) or p.findtext("program-name")
        for q in p.findall("sanctions-set"): prog[q.get("ssid")] = nm
    for t in x.iter("target"):
        ms = sorted(t.findall("modification"), key=lambda m: m.get("effective-date") or m.get("enactment-date") or m.get("publication-date") or ""); state = ms[-1].get("modification-type") if ms else None; last[state] += 1
        since = min((dday(m.get("effective-date") or m.get("publication-date") or m.get("enactment-date")) or "9999" for m in ms if m.get("modification-type") == "listed"), default=None)
        if state not in ("listed", "amended"): continue   # the file also keeps parties since removed and entries with no listing act of their own
        for kind, typ in (("individual", "individual"), ("entity", "entity"), ("object", "vessel")):
            for e in t.findall(kind):
                nm = []
                for w in e.iter("name"):
                    ps = sorted(w.findall("name-part"), key=lambda q: int(q.get("order") or 0)); nm.append(((w.get("name-type") != "primary-name"), " ".join((q.findtext("value") or "").strip() for q in ps).strip()))
                nm = [v for _, v in sorted(nm, key=lambda q: q[0]) if v]
                if not nm: continue
                for q in e.iter():
                    if q.tag in ("justification", "other-information"): said("CH-SECO", t.get("ssid"), q.text)
                rows.append({"list": "CH-SECO", "uid": t.get("ssid"), "name": nm[0], "type": typ, "programs": prog.get(t.findtext("sanctions-set-id")) or "Swiss sanctions", "regs": [], "listed": since if since != "9999" else None, "aliases": nm[1:31],
                             "dob": [int(q.get("year")) for q in e.iter("day-month-year") if (q.get("year") or "").isdigit()], "countries": [c for c in [iso(place.get(q.get("place-id"))) for q in e.iter("address")] + [iso(q.findtext("country")) for q in e.iter("nationality")] if c]}); n += 1
    print("CH-SECO", n, dict(last), flush=True)
except Exception as e: print("CH-SECO error", type(e).__name__, str(e)[:120], flush=True)
# Canada (Special Economic Measures Act and Magnitsky list)
try:
    x = ET.fromstring(get("https://www.international.gc.ca/world-monde/assets/office_docs/international_relations-relations_internationales/sanctions/sema-lmes.xml")); n = 0
    for r in x.iter("record"):
        f = {k.tag.split("-")[0]: (k.text or "").strip() for k in r}; ent = f.get("EntityOrShip") or f.get("Entity") or ""; nm = ent or " ".join(v for v in (f.get("GivenName"), f.get("LastName")) if v)
        if not nm: continue
        rows.append({"list": "CA-SEMA", "uid": f"{f.get('Country', '')[:40]}|{f.get('Schedule', '')}|{f.get('Item', '')}|{nm[:60]}", "name": nm, "type": "vessel" if f.get("ShipIMONumber") else "entity" if ent else "individual", "programs": "Canada, " + (f.get("Country") or "sanctions").split("/")[0].strip(), "regs": [],
                     "aliases": [a.strip() for a in re.split(r"[;,]", f.get("Aliases") or "") if len(a.strip()) > 3][:20], "listed": dday(f.get("DateOfListing")), "dob": [int(y) for y in re.findall(r"(19\d{2}|20\d{2})", f.get("DateOfBirthOrShipBuildDate") or f.get("DateOfBirth") or "")], "countries": [c for c in [iso((f.get("Country") or "").split("/")[0].strip())] if c]}); n += 1
    print("CA-SEMA", n, flush=True)
except Exception as e: print("CA-SEMA error", type(e).__name__, str(e)[:120], flush=True)
# Australia (DFAT consolidated list)
try:
    import openpyxl
    for u in ("https://www.dfat.gov.au/sites/default/files/Australian_Sanctions_Consolidated_List.xlsx", "https://www.dfat.gov.au/sites/default/files/regulation8_consolidated.xlsx"):
        try: b = get(u); break
        except Exception as e: b = None; print("AU try", type(e).__name__, flush=True)
    t = openpyxl.load_workbook(io.BytesIO(b), read_only=True).active.iter_rows(values_only=True); h = [str(v or "").strip().lower() for v in next(t)]; g = lambda r, *w: next((str(r[i]).strip() for i, k in enumerate(h) if any(k.startswith(x) for x in w) and i < len(r) and r[i]), ""); S = {}
    for r in t:
        ref = re.sub(r"[a-z]+$", "", g(r, "reference")); nm = g(r, "name of")
        if not ref or not nm: continue
        if ref in S: S[ref]["aliases"].append(nm); continue
        S[ref] = {"list": "AU-DFAT", "uid": ref, "name": nm, "type": "individual" if "individual" in g(r, "type").lower() else "vessel" if "vessel" in g(r, "type").lower() else "entity", "programs": g(r, "committees", "instrument")[:120] or "Australian sanctions", "regs": [], "listed": dday(g(r, "control date", "listing")), "aliases": [],
                  "dob": [int(y) for y in re.findall(r"(19\d{2}|20\d{2})", g(r, "date of birth"))], "countries": [c for c in (iso(v) for v in re.split(r"[;,/]", g(r, "citizenship"))) if c]}
    rows += list(S.values()); print("AU-DFAT", len(S), flush=True)
except Exception as e: print("AU-DFAT error", type(e).__name__, str(e)[:120], flush=True)
# New Zealand (Ministry of Foreign Affairs and Trade, Russia Sanctions Register)
try:
    b = get("https://www.mfat.govt.nz/assets/Countries-and-Regions/Europe/Ukraine/Russia-Sanctions-Register.xlsx"); T = list(openpyxl.load_workbook(io.BytesIO(b), read_only=True).worksheets[0].iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(T) if r and r[0] == "Type" and r[1] == "Unique Identifier"); ix = {k: i for i, k in enumerate(T[hi]) if k}; g = lambda r, k: str(r[ix[k]]).strip() if k in ix and ix[k] < len(r) and r[ix[k]] is not None else ""; nz = 0
    for r in T[hi + 1:]:
        typ = g(r, "Type")
        if typ not in ("Individual", "Entity", "Bank", "Asset") or g(r, "Sanction Status") != "Sanctioned": continue
        nm = " ".join(x for x in (g(r, "First name"), g(r, "Middle name(s)"), g(r, "Last name")) if x) if typ == "Individual" else g(r, "First name") or g(r, "Name of Asset") or g(r, "Last name")
        if not nm: continue
        nz += 1; rows.append({"list": "NZ-MFAT", "uid": g(r, "Unique Identifier"), "name": nm, "type": "individual" if typ == "Individual" else "vessel" if typ == "Asset" else "entity", "programs": "Russia Sanctions Act 2022", "regs": [], "listed": dday(g(r, "Date of Sanction")),
                              "aliases": [x.strip() for x in g(r, "Alias/Alternate Spellings").split(";") if len(x.strip()) >= 4], "dob": [int(y) for k in ix if k == "DOB" for y in re.findall(r"\b(19\d{2}|20\d{2})\b", g(r, k))],
                              "countries": [c for c in (iso(g(r, k)) for k in ("Citizenship", "Citizenship 2", "Citizenship 3")) if c]})
    print("NZ-MFAT", nz, "columns", [str(k) for k in ix], flush=True)
except Exception as e: print("NZ-MFAT error", type(e).__name__, str(e)[:120], flush=True)
# United States: companies whose goods may not be imported, for forced labour (Uyghur Forced Labor Prevention Act, Department of Homeland Security)
try:
    import html as H, datetime
    t = get("https://www.dhs.gov/uflpa-entity-list").decode("utf8", "replace"); U = {}; shape = collections.Counter()
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        c = [" ".join(H.unescape(re.sub(r"<[^>]+>", " ", x)).split()) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]; shape[len(c)] += 1
        m = re.search(r"([A-Z][a-z]+ \d{1,2}, \d{4})", c[-1]) if len(c) >= 2 else None
        if not m: continue
        nm = re.split(r"\s*[(\[]|,? (?:and|including) its |,? also known as|,? formerly known as|;", c[0])[0].strip(" ,"); more = [x.strip(" ,.)\"") for x in re.split(r"[();]|,? also known as |,? formerly known as |,? and formerly |including one alias:|including \w+ aliases:|aliases?:", c[0])[1:]]
        if len(nm) < 5: continue
        r = U.setdefault(nm.upper(), {"list": "UFLPA", "uid": re.sub(r"[^A-Z0-9]+", "-", nm.upper())[:80], "name": nm, "type": "entity", "programs": "Uyghur Forced Labor Prevention Act Entity List", "regs": [], "aliases": [], "dob": [], "countries": ["CN"], "listed": datetime.datetime.strptime(m.group(1), "%B %d, %Y").strftime("%Y-%m-%d")})
        r["aliases"] += [x for x in more if len(x) >= 6 and re.search(r"[A-Z]", x) and x != nm and len(x) < 120]
    rows += list(U.values()); print("UFLPA", len(U), "cells per row", dict(shape), "with other names", sum(1 for v in U.values() if v["aliases"]), flush=True)
except Exception as e: print("UFLPA error", type(e).__name__, str(e)[:120], flush=True)
# a list that could not be read today, or came back much shorter than last time, never silently disappears: yesterday's copy is used and said so
fam = lambda l: "US-CSL" if l.startswith("US-") else l
now = collections.defaultdict(list)
# The US Commerce and State Department lists do not say who is a person: until 30 December 2026 their people were held as companies, so a director of that name was never compared with them.
# A name counts as a person's when no word of a firm stands in it and all its words but one at most are names of people on the lists that do say so.
FIRM = re.compile(r"\b(LLC|LTD|LIMITED|INC|CORP\w*|CO|COMPANY|GMBH|AG|SA|SAS|SRL|BV|NV|AO|OOO|JSC|OJSC|PJSC|FZE|FZCO|FZC|PTE|PVT|PTY|BHD|KG|OY|AB|AS|SPA|TRAD\w+|GROUP|INSTITUTE|UNIVERSITY|ACADEMY|FACTORY|PLANT|CENT\w+|ELECTRONIC\w*|TECHNOLOG\w*|INDUSTR\w*|ENTERPRISE\w*|SERVICES?|SYSTEMS?|LAB\w*|AIR\w*|BUREAU|MINISTRY|INTERNATIONAL|SUPPL\w+|ENGINEERING|COMPLEX|LOGISTIC\w*|SHIPPING|EXPORT\w*|IMPORT\w*|SCIEN\w+|RESEARCH|PRODUCT\w*|EQUIPMENT|COMPONENTS?|AVIA\w*|DEFEN[CS]E|OFFICE|STORE|SOLUTIONS?|GENERAL|MARINE|POWER|ENERGY|HOLDINGS?|FOUNDATION|ORGANI\w+|MILITARY|REGIMENT|FORCES?|NETWORK|CONSULT\w*|AGENCY|DESIGN|STEEL|METALS?|CHEMICALS?|TOOLS?|MACHIN\w*|COLLEGE|SCHOOL|HOSPITAL|BANK|FUND|TRUST)\b")
words = lambda n: [x for x in re.findall(r"[A-Z]+", str(n or "").upper()) if len(x) > 1 and x not in ("AL", "EL", "JR", "SR", "DR", "MR", "MRS")]
def people_named(rows):
    SAYS = ("OFAC-SDN", "OFAC-CONS", "UN", "UK-FCDO", "EU"); P, E = collections.Counter(), collections.Counter(); st = collections.Counter()
    for r in rows:
        if r["list"] in SAYS: (P if r["type"] == "individual" else E).update(set(words(r["name"])))
    for r in rows:
        if r["type"] != "entity" or not str(r["list"]).startswith("US-") or r.get("regs"): continue
        n, t = str(r["name"]).upper(), words(r["name"])
        if re.search(r"[\d&/]", n) or not 2 <= len(t) <= 6 or FIRM.search(n): continue
        if sum(P[x] >= 2 and P[x] > 2 * E[x] for x in t) >= max(2 if len(t) > 2 else 1, len(t) - 1): r["type"] = "individual"; st[r["list"]] += 1
    print("people held as companies until now, set right", dict(st), flush=True)
def ru_number(n):   # a Russian company or tax number proves itself by its check digits
    return bool(re.fullmatch(r"[15]\d{12}", n) and int(n[:12]) % 11 % 10 == int(n[12]) or re.fullmatch(r"\d{10}", n) and sum(a * int(b) for a, b in zip((2, 4, 10, 3, 5, 9, 4, 6, 8), n)) % 11 % 10 == int(n[9]))
def bare_numbers(rows):
    st = collections.Counter()
    for r in rows:
        if r["type"] != "entity" or r["list"] not in ("OFAC-SDN", "OFAC-CONS") or str(r["uid"]) not in BARE or any(c and n for c, n in r["regs"]): continue
        v, C = BARE[str(r["uid"])]; ru = [x for x in v if ru_number(x)]
        if ru and (not C or "RU" in C): r["regs"] = [("RU", x) for x in ru]; st["Russian, by its check digits"] += 1
        elif len(C) == 1 and not C & {"RU", "KP"}: r["regs"] = [(next(iter(C)), x) for x in v]; st["the only country of its addresses"] += 1
    # the Commerce Department lists many of the same companies without any number: the whole name and the country tie them to the numbered entry
    key = lambda r: {(re.sub(r"[^A-Z0-9]", "", str(n).upper()), c) for n in [r["name"], *(r.get("aliases") or [])] for c in set(r.get("countries") or []) if len(re.sub(r"[^A-Za-z0-9]", "", str(n))) >= 9}
    K = collections.defaultdict(set)
    for r in rows:
        if r["type"] == "entity" and any(c and n for c, n in r["regs"]):
            for k in key(r): K[k].add(tuple(sorted((c, n) for c, n in r["regs"] if c and n)))
    for r in rows:
        if r["type"] == "entity" and str(r["list"]).startswith("US-") and not any(c and n for c, n in r["regs"]):
            hit = set().union(*[K[k] for k in key(r) if k in K] or [set()])
            if len(hit) == 1: r["regs"] = list(next(iter(hit))); st["same name and country as a numbered entry on another list"] += 1
    # the same with the legal form set aside ("JSC Micran" and "Micran, Joint Stock Company"). Not in China, where the parent and its listed company differ by the form alone
    FL = re.compile(r"\b(JSC|OJSC|PJSC|CJSC|AO|OAO|PAO|ZAO|OOO|LLC|LTD|LIMITED|INC|CORP|CORPORATION|CO|COMPANY|JOINT[ -]STOCK|PUBLIC|OPEN|CLOSED|LIABILITY|WITH|GMBH|SA|FZE|FZCO|FZC|PTE|PVT|PTY|THE|OF|AND|FEDERAL STATE UNITARY ENTERPRISE|FSUE|FGUP|FKP|TOO|SDN|BHD)\b")
    bare = lambda n: re.sub(r"[^A-Z0-9]", "", FL.sub(" ", re.sub(r"[.,'\"]", "", re.sub(r"\(.*?\)", " ", str(n).upper()))))
    key2 = lambda r: {(k, c) for n in [r["name"], *(r.get("aliases") or [])] if len(k := bare(n)) >= 9 for c in set(r.get("countries") or []) if c not in ("CN", "HK")}
    K = collections.defaultdict(set)
    for r in rows:
        if r["type"] == "entity" and any(c and n for c, n in r["regs"]):
            for k in key2(r): K[k].add(tuple(sorted((c, n) for c, n in r["regs"] if c and n)))
    for r in rows:
        if r["type"] == "entity" and str(r["list"]).startswith("US-") and not any(c and n for c, n in r["regs"]):
            hit = set().union(*[K[k] for k in key2(r) if k in K] or [set()])
            if len(hit) == 1: r["regs"] = list(next(iter(hit))); st["the same but for the legal form"] += 1
    print("numbers added", dict(st), flush=True)
if any(r["list"] == "OFAC-SDN" for r in rows): people_named(rows); bare_numbers(rows)
# The US lists print Chinese companies in English only. A buyer in China, a Chinese invoice or a Chinese register gives the Chinese name, which met nothing.
# listed_zh.json: the Chinese name of each listed company, set by hand one by one, with the company records of exactly that name. A listing is met by its own full name only.
def chinese_names(rows):
    T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "listed_zh.json"))); n = 0
    k = lambda x: re.sub(r"(COLTD|COMPANYLIMITED|COMPANYLTD|COLIMITED|CORPORATIONLIMITED|LIMITED|LTD|CO)$", "", re.sub(r"[^A-Z0-9]", "", str(x).upper()))
    for r in rows:
        if r["type"] != "entity" or not (r["list"] in ("UFLPA", "OFAC-CONS", "OFAC-SDN") or str(r["list"]).startswith("US-")): continue
        for zh, bids in T["UFLPA" if r["list"] == "UFLPA" else "US"].get(k(r["name"]), []):
            r["aliases"] = [zh, *(r.get("aliases") or [])]; r.setdefault("held", []).extend(bids); n += 1
    print("listings given their Chinese name", n, "records met", sum(len(set(r.get("held") or [])) for r in rows), flush=True)
# names in the party's own alphabet, from Wikidata (listed_native.py): used to find the party, kept apart from the list's own spellings
try:
    N_ = json.loads(gzip.decompress(store.get("src/sanctions/native.json.gz"))); n_ = 0
    for r in rows:
        w = [x for x in N_.get(f"{r['list']}|{r['uid']}", []) if x not in (r.get("own") or [])]
        if w: r["own"] = (r.get("own") or []) + w; n_ += 1
    print("listings given names in their own alphabet", n_, flush=True)
except Exception as e: print("own alphabet error", type(e).__name__, str(e)[:120], flush=True)
try: chinese_names(rows)
except Exception as e: print("Chinese names error", type(e).__name__, str(e)[:120], flush=True)
for r in rows: now[fam(r["list"])].append(r)
rows, used = [], {}
for l in ("OFAC-SDN", "OFAC-CONS", "UK-FCDO", "US-CSL", "UN", "EU", "CH-SECO", "CA-SEMA", "AU-DFAT", "NZ-MFAT", "UFLPA"):
    o = f"src/sanctions/last/{l}.json.gz"; d = store.get(o); old = json.loads(gzip.decompress(d)) if d else None
    if old and len(now[l]) < 0.6 * len(old["rows"]) and not (l == "CH-SECO" and len(old["rows"]) > 15000): print("KEPT LAST COPY", l, len(now[l]), "against", len(old["rows"]), old["day"], flush=True); rows += old["rows"]; used[l] = old["day"]
    else:
        rows += now[l]; used[l] = time.strftime("%Y-%m-%d") if now[l] else None
        if now[l]: store.put(o, gzip.compress(json.dumps({"day": used[l], "rows": now[l]}, ensure_ascii=False).encode()))
print("lists", {l: (sum(1 for r in rows if fam(r["list"]) == l), d) for l, d in used.items()}, flush=True)
store.put("src/serve/sanctions/lists.json", json.dumps({l: {"entries": sum(1 for r in rows if fam(r["list"]) == l), "checked": d} for l, d in used.items()}).encode())
# the first day we read each listing: a listing not seen before, on a list we already held, is a new designation
import foreign as foreign_ids
DAY = time.strftime("%Y-%m-%d"); d = store.get("src/sanctions/first_seen.json.gz"); FS = json.loads(gzip.decompress(d)) if d else {}
known = {fam(k.split("|", 1)[0]) for k in FS}
for r in rows:
    k = f"{r['list']}|{r['uid']}"; r["new"] = k not in FS and fam(r["list"]) in known and (r.get("listed") or DAY) >= time.strftime("%Y-%m-%d", time.gmtime(time.time() - 21 * 86400)); FS.setdefault(k, DAY)
store.put("src/sanctions/first_seen.json.gz", gzip.compress(json.dumps(FS).encode()))
print("listing days", collections.Counter((fam(r["list"]), bool(r.get("listed"))) for r in rows), "new today", collections.Counter(fam(r["list"]) for r in rows if r["new"]), flush=True)
FOREIGN = foreign_ids.index()
W = Writer("sanctions-v1", ["entities", "ids", "links"]); linked = 0; idx = []
for r in rows:
    b = company_bid("SANCTION", f"{r['list']}:{r['uid']}")
    W.put("entities", b, {"bid": b, "kind": "sanction_listing", "name": r["name"], "subject_type": r["type"], "list": r["list"], "programs": r["programs"], "listed_on": r.get("listed"),
                          "ids": [f"SANCTION:{r['list']}:{r['uid']}"], "aliases": sorted(set(r.get("aliases") or []), key=lambda x: (not re.search(r"[\u4e00-\u9fff]", x), x))[:30] + (r.get("own") or []), "dob_years": sorted(set(r.get("dob") or [])),
                          "country": (lambda R, C: next(iter(R)) if len(R) == 1 else next(iter(C)) if len(C) == 1 else None)({c for c, n in r["regs"] if c and n}, {c for c in (r.get("countries") or []) if c}),
                          "countries": sorted(set(c for c in (r.get("countries") or []) if c)), "regs": sorted({f"{c}:{n}" for c, n in r["regs"] if c and n}),
                          "ev": {"src": f"sanctions-{r['list'].lower()}", "seen": time.strftime("%Y-%m-%d")}})
    idx.append(json.dumps({"b": b, "l": r["list"], "u": r["uid"], "n": r["name"], "a": sorted(set(r.get("aliases") or []), key=lambda x: (not re.search(r"[\u4e00-\u9fff]", x), x))[:30] + (r.get("own") or []), "t": r["type"], "p": r["programs"], **({"d": r["listed"]} if r.get("listed") else {}),
                           "y": sorted(set(r.get("dob") or [])), "c": sorted(set(c for c in (r.get("countries") or []) if c)),
                           "r": sorted({f"{c}:{n}" for c, n in r["regs"] if c and n})}, ensure_ascii=False))
    for c, num in set(r["regs"]):
        if c and num:
            own = foreign_ids.national(c, num)   # the company's own record in its home register, where we hold that register
            if own and not own.startswith("PL-NIP"): cb = company_bid(*own.split(":", 1))
            else:
                # any other country: the same ID the UK ownership register uses for a foreign owner (country + registration number),
                # so a sanctioned Russian or other foreign company that owns a UK company is joined directly
                said = {foreign_ids.word(x) for x in [r["name"], *(r.get("aliases") or [])]}
                hits = [x for k in foreign_ids.keys(c, foreign_ids.num(num)) for x, w in FOREIGN.get((c, k), {}).items() if w in said]
                cb = hits[0] if hits else company_bid("FOREIGN-REG", f"{c}|{num.upper()}")
                for x in hits[1:]:
                    rec = {"from": x, "to": b, "type": "sanctioned_as", "list": r["list"], "listed_on": r.get("listed"), "new_listing": r["new"] or None, "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {"src": f"sanctions-{r['list'].lower()}", "uid": r["uid"], "seen": time.strftime("%Y-%m-%d")}}
                    W.put("links", x, rec); W.put("links", b, rec); linked += 1
            rec = {"from": cb, "to": b, "type": "sanctioned_as", "list": r["list"], "listed_on": r.get("listed"), "new_listing": r["new"] or None, "basis": "source_states", "conf": 1.0, "method": "official_id",
                   "ev": {"src": f"sanctions-{r['list'].lower()}", "uid": r["uid"], "seen": time.strftime("%Y-%m-%d")}}
            W.put("links", cb, rec); W.put("links", b, rec); linked += 1
    for cb in sorted(set(r.get("held") or [])):   # the company's own record, met by its Chinese name
        rec = {"from": cb, "to": b, "type": "sanctioned_as", "list": r["list"], "listed_on": r.get("listed"), "new_listing": r["new"] or None, "basis": "source_states", "conf": 0.95, "method": "chinese_name_checked", "ev": {"src": f"sanctions-{r['list'].lower()}", "uid": r["uid"], "seen": time.strftime("%Y-%m-%d")}}
        W.put("links", cb, rec); W.put("links", b, rec); linked += 1
# what the list itself says connects one listed party to another ("Owned or controlled by", "Acting for or on behalf of")
KNOWN = {(x["list"], x["uid"]): x for x in rows}; nr = 0
for lst, a, b, how in dict.fromkeys(RELATED):
    A, B = (next(((l, u) for l in (lst, "OFAC-SDN", "OFAC-CONS") if (l, u) in KNOWN), None) for u in (a, b))
    if not A or not B or A == B: continue
    A, B = (company_bid("SANCTION", f"{x[0]}:{x[1]}") for x in (A, B)); nr += 1
    rec = {"from": A, "to": B, "type": "listed_link", "role": how[:1].upper() + how[1:].lower(), "basis": "source_states", "conf": 1.0, "method": "list_states", "ev": {"src": "sanctions-" + lst.lower(), "uid": a, "seen": time.strftime("%Y-%m-%d")}}
    W.put("links", A, rec); W.put("links", B, rec)
# who owns or controls a listed company, as the EU, the UK, Switzerland or the UN says in its own published reasons, with the sentence it stands in
try:
    import stated
    told = stated.read(rows, {k: "\n".join(v) for k, v in SAID.items() if v}, PARENT); have = {(a, b) for l, a, b, h in RELATED}; ns = collections.Counter()
    for a, b, how, text in told:
        A, B = company_bid("SANCTION", f"{a[0]}:{a[1]}"), company_bid("SANCTION", f"{b[0]}:{b[1]}"); ns[(a[0], how)] += 1
        rec = {"from": A, "to": B, "type": "listed_link", "role": how, "basis": "source_states", "conf": 0.95, "method": "reasons_state", "said": text, "ev": {"src": "sanctions-" + a[0].lower(), "uid": a[1], "seen": time.strftime("%Y-%m-%d")}}
        W.put("links", A, rec); W.put("links", B, rec)
    print("owners stated in the published reasons", dict(ns), flush=True)
except Exception as e: print("stated owners error", type(e).__name__, str(e)[:160], flush=True)
# connections the Treasury states only in its published notice, not in the list file
NOTICE = [("58287", "58284", "Owned, controlled or directed by", "sb0598"), ("58285", "58287", "Owned, controlled or directed by", "sb0598"), ("58288", "58284", "Owned by", "sb0598"),
          ("58258", "58284", "Managed by (sole manager)", "sb0598"), ("58259", "58284", "Managed by (sole manager)", "sb0598")]
for a, b, how, n in NOTICE:
    if ("OFAC-SDN", a) not in KNOWN or ("OFAC-SDN", b) not in KNOWN: continue
    A, B = company_bid("SANCTION", "OFAC-SDN:" + a), company_bid("SANCTION", "OFAC-SDN:" + b); nr += 1
    rec = {"from": A, "to": B, "type": "listed_link", "role": how, "basis": "source_states", "conf": 1.0, "method": "notice_states", "ev": {"src": "ofac-notice", "url": "https://home.treasury.gov/news/press-releases/" + n, "uid": a, "seen": time.strftime("%Y-%m-%d")}}
    W.put("links", A, rec); W.put("links", B, rec)
# the UK, the EU, the UN and Switzerland print accounts inside their published reasons, not in a field of their own: each must pass its network's own check digits
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chain")); import published_more as pm; found_ = collections.Counter()
for (l_, u_), T_ in SAID.items():
    for a in set(re.findall(r"(?<![0-9A-Za-z])(0x[0-9a-fA-F]{40}|T[1-9A-HJ-NP-Za-km-z]{33}|bc1[02-9ac-hj-np-z]{25,62}|[13][1-9A-HJ-NP-Za-km-z]{25,34})(?![0-9A-Za-z])", " ".join(T_))):
        n_ = "ethereum" if a.startswith("0x") else "tron" if a[0] == "T" else "bitcoin"
        try: ok_ = pm.check(n_, a)
        except Exception: ok_ = None
        if ok_: WALLETS.setdefault((l_, u_), set()).add(({"ethereum": "ETH", "tron": "TRX", "bitcoin": "XBT"}[n_], a)); found_[l_] += 1
print("accounts printed in published reasons", dict(found_), flush=True)
wal = [{"a": a, "c": c, "b": company_bid("SANCTION", f"{k[0]}:{k[1]}"), "l": k[0], "u": k[1], "n": KNOWN[k]["name"], "t": KNOWN[k]["type"], "p": KNOWN[k]["programs"], "d": KNOWN[k].get("listed")} for k, v in WALLETS.items() if k in KNOWN for c, a in sorted(v)]
if len(wal) > 300: store.put("src/serve/sanctions/wallets.json", json.dumps({"as_of": time.strftime("%Y-%m-%d"), "wallets": wal}, ensure_ascii=False).encode())
print("links between listed parties", nr, "wallet addresses", len(wal), flush=True)
store.put("src/serve/sanctions/index.jl.gz", gzip.compress(("\n".join(idx) + "\n").encode())); print("screening index", len(idx), flush=True)
W.close({"listings": len(rows), "by_list": {l: sum(1 for x in rows if x["list"] == l) for l in {x["list"] for x in rows}}, "linked_to_registered_companies": linked})
