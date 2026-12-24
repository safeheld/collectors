"""More company registers, read straight from the official download and built in one run: no raw copy is kept.
reg2-v1: Virginia (State Corporation Commission: companies live and closed, officers, mergers, former names) and Washington DC (Corporations Division).
reg3-v1: France, associations (RNA); Italy, joint-stock companies (Chambers of Commerce, high-value dataset, CC BY 4.0); Paraguay, companies on the taxpayer register (DNIT).
People are kept by name and role only: no home address, no birth date. Registered agents are left out. Prints counts only. Usage: build_reg2.py us|eu [folder with files already downloaded]"""
import collections, csv, gzip, io, json, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
csv.field_size_limit(10**8); DAY = time.strftime("%Y-%m-%d"); WHAT, HELD = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None
UA = "Buckingham-Intelligence/1.0 (hello@safeheld.com)"; st = collections.Counter()
def fetch(u, name):
    p = os.path.join(HELD or "/tmp", name)
    if not os.path.exists(p):
        r = subprocess.run(["curl", "-sSfL", "--retry", "6", "--retry-all-errors", "-A", UA, u, "-o", p]); assert r.returncode == 0 and os.path.getsize(p) > 1000, "not read: " + name
    return p
def text(p, enc="utf-8-sig"): return io.TextIOWrapper(gzip.open(p) if open(p, "rb").read(2) == b"\x1f\x8b" else open(p, "rb"), encoding=enc, errors="replace", newline="")
C1 = {i: bytes([i]).decode("cp1252", "ignore") or None for i in range(0x80, 0xa0)}   # letters that lost their code page on the way ("l\x92association")
clean = lambda v: re.sub(r"\s+", " ", str(v if v is not None else "").translate(C1).replace("\t", " ")).strip() or None
def us_day(v):
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", str(v or "").strip()); return f"{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}" if m and "1700" < m[3] < "2100" else str(v)[:10] if re.match(r"(1[789]|20)\d\d-\d\d-\d\d", str(v or "")) else None
def company(W, scheme, num, name, country, src, url, **kw):
    b = company_bid(scheme, num)
    W.put("entities", b, {"bid": b, "kind": "company", "name": name, "ids": [f"{scheme}:{num}"], "country": country, **{k: v for k, v in kw.items() if v}, "ev": {"src": src, "seen": DAY, "url": url}})
    W.put("ids", b, {"id": f"{scheme}:{num}", "bid": b, "method": "official_id"}); st["companies_" + scheme] += 1; return b
def both(W, l): W.put("links", l["from"], l); l["to"] != l["from"] and W.put("links", l["to"], l)
VA = "https://data.virginia.gov/dataset/"; VAF = {"va_llc.csv": "cdb25eb3-b177-42c6-97e9-be2b170fd778/resource/6d55efe1-1784-414a-a38e-ce1f6b4be5fe/download/llc.csv", "va_corp.xlsx": "3c73d9b4-a544-4cd5-a25f-f522d32815f1/resource/9d79f14f-86cd-4ce2-b2da-2df005958e0d/download/corp.xlsx",
    "va_lp.xlsx": "032a3586-c5b3-4ab2-a473-dac26df96256/resource/77a2ff90-e9f8-401a-8a90-5970d48fdbd2/download/lp.xlsx", "va_gp.xlsx": "9cfdd2f3-f0f8-47fd-9ce7-c7d638b8139b/resource/883ab241-c33f-40e4-892f-03d0c9dbac4a/download/gp.xlsx",
    "va_bt.xlsx": "173dad49-cd3f-4bc2-9492-1edcaa47c6e3/resource/12e41bcc-f4aa-496e-bfd3-bc2329dad3c8/download/bt.xlsx", "va_off.csv": "178aa97e-3398-4bc2-98c1-0a2ca7f6398f/resource/c72f2bcd-13f7-4b10-b9ba-d2c88802661e/download/officer.csv",
    "va_mer.csv": "f4954f3f-0c0f-4d3e-9f20-6d80e20ffc90/resource/dc561c6f-45e7-464d-bf51-bc36e63baa2b/download/merger.csv", "va_nam.csv": "bb1db728-373b-4d9e-90d4-765f2dcc2e56/resource/bdfc77b5-b455-494a-96d6-6d010914994b/download/name-history.csv"}
def va_rows(name):
    p = os.path.join(HELD or "", name + ".gz")
    if not (HELD and os.path.exists(p)): p = fetch(VA + VAF[name], name)
    if name.endswith(".csv"): yield from csv.DictReader(text(p)); return
    # a spreadsheet of a million rows, read as a stream: shared words first, then row by row
    from xml.etree.ElementTree import iterparse
    z = zipfile.ZipFile(p); N = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"; S = []
    if "xl/sharedStrings.xml" in z.namelist():
        for _, e in iterparse(z.open("xl/sharedStrings.xml")):
            if e.tag == N + "si": S.append("".join(t.text or "" for t in e.iter(N + "t"))); e.clear()
    head = None
    for _, e in iterparse(z.open(next(n for n in z.namelist() if n.startswith("xl/worksheets/sheet")))):
        if e.tag != N + "row": continue
        r = {}
        for c in e.iter(N + "c"):
            col = re.match(r"[A-Z]+", c.get("r") or "A").group(0); v = c.find(N + "v"); x = c.find(N + "is")
            r[col] = "".join(t.text or "" for t in x.iter(N + "t")) if x is not None else None if v is None else S[int(v.text)] if c.get("t") == "s" else v.text
        e.clear()
        if head is None: head = {k: clean(v) for k, v in r.items()}; continue
        yield {head[k]: v for k, v in r.items() if k in head}
def xl_day(v):   # a spreadsheet keeps a date as a count of days
    if re.fullmatch(r"\d{4,5}(\.0+)?", str(v or "").strip()):
        n = int(float(v)); return time.strftime("%Y-%m-%d", time.gmtime((n - 25569) * 86400)) if 20000 < n < 60000 else __import__("datetime").date.fromordinal(693594 + n).isoformat() if n > 60 else None
    return us_day(v)
FORM = {"va_llc.csv": "Limited liability company", "va_corp.xlsx": "Corporation", "va_lp.xlsx": "Limited partnership", "va_gp.xlsx": "General partnership", "va_bt.xlsx": "Business trust"}
def virginia(W):
    url = "https://data.virginia.gov/organization/scc"; former = collections.defaultdict(list); have = {}
    for r in va_rows("va_nam.csv"):
        i, n = clean(r.get("EntityID")), clean(r.get("EntityName"))
        if i and n: former[i].append(n)
    for f, form in FORM.items():
        for r in va_rows(f):
            i, n = clean(r.get("EntityID")), clean(r.get("Name"))
            if not i or not n or i in have: st["va_left_out"] += 1; continue
            why, s = clean(r.get("StatusReason")), clean(r.get("Status")) or ""
            if why and re.match(r"rejected|void", why, re.I): st["va_never_formed"] += 1; continue   # a filing that was refused is not a company
            live = s.upper() in ("ACTIVE", "PENDINACT"); old = [x for x in dict.fromkeys(former.get(i, ())) if x.upper() != n.upper()][:6]
            have[i] = company(W, "US-VA", i, n, "US", "us-va-scc", url, region="VA", legal_form=form, status="active" if live else f"inactive: {why[0].lower() + why[1:]}" if why else "inactive", founded=xl_day(r.get("IncorpDate")), formed_in=clean(r.get("IncorpState")),
                city=clean(r.get("City")), postcode=clean(r.get("Zip")), former_names=old, **({} if live else {"ended": xl_day(r.get("Status Date"))})); st["va_live"] += live
        print("us", f, len(have), flush=True)
    for r in va_rows("va_off.csv"):
        i = clean(r.get("EntityID")); nm = clean(" ".join(x for x in (clean(r.get("OfficerFirstName")), clean(r.get("OfficerMiddleName")), clean(r.get("OfficerLastName"))) if x))
        if i not in have or not nm or len(nm) < 4: st["va_officer_without_company"] += 1; continue
        pb = person_bid(f"US-VA-PERSON-LOCAL:{i}|{' '.join(norm(nm))}"); role = clean(r.get("OfficerTitle")) or "Officer or director"
        W.put("entities", pb, {"bid": pb, "kind": "person", "name": nm, "country": "US", "method": "unresolved_local"})
        both(W, {"from": pb, "to": have[i], "type": "officer_of", "role": role, "status": "active", "basis": "source_states", "ev": {"src": "us-va-scc", "seen": DAY}}); st["va_officer_links"] += 1
    done = set()
    for r in va_rows("va_mer.csv"):
        a, b = clean(r.get("EntityID")), clean(r.get("SurvivorID"))
        if a in have and b in have and a != b and (a, b) not in done:
            done.add((a, b)); both(W, {"from": have[a], "to": have[b], "type": "succeeded_by", "how": "merged", "from_date": us_day(r.get("EffDate")), "basis": "source_states", "conf": 1, "method": "official_id", "ev": {"src": "us-va-scc", "seen": DAY}}); st["va_mergers"] += 1
def dc(W):
    base = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Business_Licensing_and_Grants_WebMercator/FeatureServer/0/query"; last = 0; url = "https://opendata.dc.gov/datasets/corporate-registration"
    import urllib.parse, urllib.request
    while True:
        q = urllib.parse.urlencode({"where": f"OBJECTID>{last}", "outFields": "OBJECTID,FILE_NUMBER,ENTITY_STATUS,LOCALE,MODELTYPE,BUSINESS_NAME,BUSINESS_CITY,BUSINESS_STATE,ZIPCODE,SUFFIX,EFFECTIVE_DATE" if False else "*", "orderByFields": "OBJECTID", "resultRecordCount": 2000, "returnGeometry": "false", "f": "json"})
        for a in range(6):
            try: J = json.loads(urllib.request.urlopen(urllib.request.Request(base + "?" + q, headers={"User-Agent": UA}), timeout=120).read()); F = J["features"]; break
            except Exception as e: print("again", type(e).__name__, flush=True); time.sleep(10 * (a + 1))
        else: raise SystemExit("DC not read to the end")
        if not F: break
        for x in F:
            r = {k.upper(): v for k, v in x["attributes"].items()}; last = max(last, r["OBJECTID"]); i, n = clean(r.get("FILE_NUMBER")), clean(r.get("BUSINESS_NAME"))
            if not i or not n: st["dc_left_out"] += 1; continue
            d = next((r[k] for k in r if k in ("REGISTRATION_DATE", "EFFECTIVE_DATE", "DATE_OF_ORGANIZATION", "INITIAL_FILING_DATE", "CREATED_DATE_BUSINESS") and r[k]), None)
            company(W, "US-DC", i, n, "US", "us-dc-dlcp", url, region="DC", legal_form=clean(r.get("MODELTYPE")), status=clean(r.get("ENTITY_STATUS")), formed_in="DC" if (clean(r.get("LOCALE")) or "").lower().startswith("dom") else None, city=clean(r.get("BUSINESS_CITY")), postcode=clean(r.get("ZIPCODE")), founded=time.strftime("%Y-%m-%d", time.gmtime(d / 1000)) if isinstance(d, (int, float)) else None)
        if len(F) < 1: break
    print("us dc", st["companies_US-DC"], flush=True)
def rna(W):
    t = time.gmtime(); p = None
    for k in range(5):
        y, m = divmod(t.tm_year * 12 + t.tm_mon - 1 - k, 12); n = f"rna_waldec_{y}{m + 1:02d}01.zip"
        if HELD and os.path.exists(os.path.join(HELD, n)) or subprocess.run(["curl", "-sfIL", "-A", UA, "https://media.interieur.gouv.fr/rna/" + n], capture_output=True).returncode == 0: p = fetch("https://media.interieur.gouv.fr/rna/" + n, n); break
    assert p, "RNA not found"
    z = zipfile.ZipFile(p); seen = set()
    for f in z.namelist():
        for r in csv.DictReader(io.TextIOWrapper(z.open(f), encoding="utf-8-sig", errors="replace", newline=""), delimiter=";"):
            i, n = clean(r.get("id")), clean(r.get("titre"))
            if not i or not n or i in seen: st["rna_left_out"] += 1; continue
            seen.add(i); s = {"A": "active", "D": "dissolved", "S": "removed"}.get(clean(r.get("position")) or "", None); siret = re.sub(r"\D", "", r.get("siret") or "")
            b = company(W, "FR-RNA", i, n, "FR", "fr-rna", "https://www.data.gouv.fr/datasets/repertoire-national-des-associations", legal_form="Association", status=s, founded=(clean(r.get("date_creat")) or "")[:10] if (clean(r.get("date_creat")) or "") > "1800" else None, city=clean(r.get("adrs_libcommune") or r.get("libcom")), postcode=clean(r.get("adrs_codepostal")), trading_name=None, ended=(clean(r.get("date_disso")) or "")[:10] if (clean(r.get("date_disso")) or "") > "1800" else None, website=clean(r.get("siteweb")))
            st["rna_" + (s or "status_not_given")] += 1
            if len(siret) == 14: both(W, {"from": b, "to": company_bid("FR-SIREN", siret[:9]), "type": "same_as", "basis": "source_states", "state": "probable", "conf": 0.97, "method": "official_id_crossref", "ev": {"src": "fr-rna", "seen": DAY, "id": "FR-SIREN:" + siret[:9]}}); st["rna_joined_to_siren"] += 1
def italy(W):
    z = zipfile.ZipFile(fetch("https://hvdataset.infocamere.it/assets/documents/hvdataset.zip", "it.zip")); seen = set()
    for f in z.namelist():
        if not f.endswith(".csv"): continue
        for r in csv.DictReader(io.TextIOWrapper(z.open(f), encoding="utf-8-sig", errors="replace", newline="")):
            i, n = clean(r.get("Codice Fiscale")), clean(r.get("Ragione sociale"))
            if not i or not re.fullmatch(r"\d{11}", i) or not n or i in seen: st["it_left_out"] += 1; continue
            seen.add(i); d = clean(r.get("Data di registrazione")) or ""; a = clean(r.get("Indirizzo della sede legale")) or ""; m = re.search(r"\b([A-Z]{2}) (\d{5})\s*$", a); s = (clean(r.get("Stato attività")) or "").upper()
            company(W, "IT-CF", i, n, "IT", "it-registro-imprese", "https://hvdataset.infocamere.it/", legal_form=(clean(r.get("Forma Giuridica")) or "").capitalize() or None, status={"ATTIVA": "active", "CANCELLATA": "removed from the register", "INATTIVA": "inactive", "SOSPESA": "suspended"}.get(s, s.lower() or None), founded=f"{d[6:]}-{d[3:5]}-{d[:2]}" if re.fullmatch(r"\d\d/\d\d/\d{4}", d) else None, address=a or None, postcode=m and m[2], activity=clean(r.get("Codice NACE")))
def main():
    if WHAT == "us": W = Writer("reg2-v1", ["entities", "ids", "links"]); virginia(W); dc(W)
    else: W = Writer("reg3-v1", ["entities", "ids", "links"]); italy(W); rna(W)
    print(WHAT, dict(st), flush=True); W.close(dict(st))
main()
