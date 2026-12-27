"""More licences of financial firms, each read from the authority's own open file, in the licence register's row form, to src/lic/extra/. Prints counts only.   Usage: licences_more.py [jp ca nl us hk]
 jp  Financial Services Agency, Japan: every list of licensed, registered and notified firms (banks, credit associations, securities and fund firms, insurers, lenders, money transfer, prepaid cards ...), with the corporate number. Public Data License 1.0
 ca  Office of the Superintendent of Financial Institutions, Canada: banks, insurers, trust and loan companies, with the principal representative. Open Government Licence Canada
 nl  Authority for the Financial Markets, Netherlands: licence registers (copying allowed with the AFM named)
 us  National Credit Union Administration, United States: every insured credit union (US government work)
 hk  Hong Kong Monetary Authority, open data service: banks, deposit takers, representative offices and stored value (e-wallet) licensees, money brokers (on DATA.GOV.HK, whose terms allow commercial use with the source named; the Authority's own terms for its interface say the same)"""
import collections, datetime, html, sys, time, urllib.parse
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from weblib import *; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
COLS = ["key", "register", "name", "country", "state", "licence_type", "reference", "status", "address", "source_url", "detail"]
def row(key, register, name, country, licence_type, reference="", status="", source_url="", state="", address="", **detail):
    return {"key": key, "register": register, "name": re.sub(r"\s+", " ", name or "").strip(), "country": country, "state": state, "licence_type": licence_type, "reference": str(reference or ""), "status": status, "address": address, "source_url": source_url, "detail": json.dumps({k: v for k, v in detail.items() if v not in (None, "", [], {})}, ensure_ascii=False)}
def save(name, rows, least):
    rows = [r for r in rows if r["name"]]; print(name, "rows", len(rows), dict(collections.Counter(r["status"] for r in rows).most_common(4)), flush=True)
    if len(rows) < least: print("too few: the last copy stays", name, flush=True); return
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=COLS); w.writeheader(); w.writerows(rows); store.put(f"src/lic/extra/{name}.csv.gz", gzip.compress(buf.getvalue().encode()))
KIND = {"ginkou": "Bank", "ginkoumochikabu": "Bank holding company", "shinkin": "Credit association", "rokin": "Labour bank", "shinkumi": "Credit cooperative", "keito": "Agricultural or fishery cooperative bank", "kenei": "Bank licensed for trust business", "kigyoukachitanpokenshintaku": "Enterprise value charge trust company",
        "tanpotsukishasaishintaku": "Secured bond trust company", "dairi_a": "Bank agent", "dairi_b": "Credit association agent", "dairi_c": "Credit cooperative agent", "dairi_d": "Labour bank agent", "dendai": "Electronic payment service provider (open banking)", "shinkindendaitouroku": "Electronic payment service provider for credit associations",
        "02_1kinsa": "Financial service intermediary", "kinyushohin": "Financial instruments business operator", "touroku": "Registered financial institution", "torihikikyoka": "Foreign firm permitted on an exchange", "chuukai": "Financial instruments intermediary", "shoukenkinyu": "Securities finance company",
        "toushihoujin": "Registered investment corporation", "shinyoukakuduke": "Credit rating agency", "tokuteikinyushihyou": "Financial benchmark administrator", "kousoku": "High-speed trader", "imrs": "Investment management service provider", "hoken": "Life insurance company", "songai": "Non-life insurance company",
        "hokenmochikabu": "Insurance holding company", "nakadachi": "Insurance broker", "sintaku01": "Trust company", "sintaku02": "Self-settled trust company", "sintaku_a": "Trust agreement agent", "kasi": "Money lender", "tokuteikinyuu": "Specified finance company", "daisan": "Prepaid payment instrument issuer (accepted by others)",
        "jika": "Prepaid payment instrument issuer (own business)", "shikin_idou": "Funds transfer service provider", "tokutei_todokede": "Special purpose company", "denshisaiken": "Electronic monetary claim recording institution", "kawasebunseki": "Exchange transaction analysis service provider", "mujin": "Mutual loan company",
        "kinyuusyouhintorihikiseisan": "Clearing organisation", "foreign_ccp": "Foreign clearing organisation", "shikinseisan": "Fund clearing organisation", "furikae": "Securities depository", "tr": "Trade repository", "kansahoujin": "Limited liability audit firm", "fafia": "Foreign audit firm"}
def jp():
    import openpyxl, unicodedata
    B = "https://www.fsa.go.jp"; page = get(B + "/menkyo/menkyo.html", text=True); rows = []; seen = set(); st = collections.Counter(); EN = {}; n = lambda x: re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(x if x is not None else ""))).strip()
    def book(u):   # every sheet, row by row; a row struck through is a firm that has left the list
        wb = openpyxl.load_workbook(io.BytesIO(get(u)), read_only=True)
        for ws in wb.worksheets: yield [([c.value for c in r], any(getattr(getattr(c, "font", None), "strike", False) for c in r if c.value is not None)) for r in ws.iter_rows()]
    def day(x):
        if isinstance(x, datetime.datetime): return x.strftime("%Y-%m-%d")
        s = n(x); m = re.match(r"(令和|平成|昭和)\s*(元|\d+)年\s*(\d+)月\s*(\d+)日", s)
        if m: return f"{ {'令和': 2018, '平成': 1988, '昭和': 1925}[m[1]] + (1 if m[2] == '元' else int(m[2])) }-{int(m[3]):02d}-{int(m[4]):02d}"
        return (datetime.date(1899, 12, 30) + datetime.timedelta(int(s))).isoformat() if re.fullmatch(r"\d{5}", s) else ""
    def table(R, word):   # where the number, the name and the rest stand
        for i, (r, _) in enumerate(R[:25]):
            h = [n(x).replace(" ", "") for x in r]; j = next((k for k, x in enumerate(h) if x in ("法人番号", "JCN") or x.startswith("法人番号")), None)
            if j is not None: return i, h, j
        return None
    for u in dict.fromkeys(re.findall(r'href="(/en/regulated/licensed/[\w/-]+\.xlsx)"', get(B + "/en/regulated/licensed/index.html", text=True))):   # the English name of a firm, by its corporate number
        try:
            for R in book(B + u):
                t = table(R, "JCN")
                if not t: continue
                i, h, j = t; e = next((k for k, x in enumerate(h) if re.search(r"name\(English\)", x, re.I)), next((k for k, x in enumerate(h) if re.search(r"name", x, re.I) and k < j), None))
                if e is None: continue
                for r, _ in R[i + 1:]:
                    c = re.sub(r"\D", "", n(r[j])) if len(r) > j else ""; x = n(r[e]) if len(r) > e else ""
                    if len(c) == 13 and len(re.findall(r"[A-Za-z]", x)) > 2: EN.setdefault(c, re.sub(r"\s+([,.])", r"\1", x))
        except Exception as ex: st["English list not read"] += 1
    print("English names", len(EN), flush=True)
    for u in dict.fromkeys(re.findall(r'href="(/menkyo/[\w/-]+\.xlsx)"', page)):
        f = u.rsplit("/", 1)[1][:-5]
        if f not in KIND: continue
        try: S = list(book(B + u))
        except Exception as ex: st["list not read: " + f] += 1; continue
        for R in S:
            t = table(R, "法人番号")
            if not t: st["sheet without corporate numbers"] += 1; continue
            i, h, j = t; e = next((k for k in range(j - 1, -1, -1) if re.search(r"名|商号|氏名", h[k])), j - 1); a = next((k for k, x in enumerate(h) if "所在地" in x or "住所" in x), None); g = next((k for k, x in enumerate(h) if "登録番号" in x or "許可番号" in x or "届出番号" in x or "免許番号" in x), None); d = next((k for k, x in enumerate(h) if "年月日" in x), None)
            for r, struck in R[i + 1:]:
                c = re.sub(r"\D", "", n(r[j])) if len(r) > j else ""; nm = n(r[e]) if len(r) > e else ""
                if len(c) != 13 or not nm: continue
                nm = re.sub(r"(※|\*|注)\s*\d*$|（注.*$|\(注.*$", "", nm).strip(); no = n(r[g]).replace(" ", "") if g is not None and len(r) > g else ""
                if (c, f, no) in seen: continue
                seen.add((c, f, no)); st[f] += 1
                rows.append(row(f"JP-FSA:{f}:{no or c}", "Financial Services Agency, Japan", nm, "JP", KIND[f] + " (JFSA)", no or c, "No longer registered" if struck else "Registered", B + u, address=n(r[a]) if a is not None and len(r) > a else "", jcn=c, name_en=EN.get(c), since=day(r[d]) if d is not None and len(r) > d else ""))
    print({k: v for k, v in st.items()}, flush=True); save("jp_fsa_all", rows, 5000)
def ca():
    u = "https://open.canada.ca/data/dataset/b27ec3ef-7338-4e76-a6fd-128339a92df5/resource/945045fa-2de0-47d4-aad2-144d69467824/download/who_we_regulate_fi_eng.csv"; rows = []
    for r in csv.DictReader(io.StringIO(get(u).decode("utf-8-sig", "replace"), newline="")):
        nm, tr = (r.get("Company Name") or "").strip(), (r.get("Canadian Trade Company Name") or "").strip(); ind = (r.get("FI Industry Name") or "").strip()
        who = re.sub(r"\s+", " ", r.get("Representative Name") or "").strip()
        if nm or tr: rows.append(row(f"CA-OSFI:{(nm or tr).lower()}", "Office of the Superintendent of Financial Institutions, Canada", nm or tr, "CA", {"s": ind[:-1], "ies": ind[:-3] + "y"}.get("ies" if ind.endswith("ies") else "s" if ind.endswith("s") else "", ind) or "Federally regulated financial institution", "", "Supervised", "https://www.osfi-bsif.gc.ca/en/supervision/who-we-regulate", address=", ".join(x for x in (r.get("City"), r.get("Province State")) if x), trading_name=tr if nm and tr != nm else None, classes=(r.get("Authorized Insurance Classes") or "")[:300], person=who or None, person_role=(r.get("Title") or "").strip() or ("Principal representative" if who else None)))
    save("ca_osfi", rows, 250)
def nl():   # the XML file, not the CSV: only the XML carries the withdrawal and end dates
    B = "https://www.afm.nl"; idx = B + "/en/sector/registers/vergunningenregisters"; rows = []; seen = set()
    for p in dict.fromkeys(re.findall(r'href="(/en/sector/registers/vergunningenregisters/[^"#?]+)"', get(idx, text=True))):
        slug = p.rsplit("/", 1)[1]
        if "audit" in slug or "accountants" in slug: continue   # auditors: another trade
        t = get(B + p, text=True); m = re.search(r'"(/export\.aspx\?type=[^"]+?format=xml)"', t); ti = T((re.search(r"(?s)<h1[^>]*>(.*?)</h1>", t) or ["", slug])[1])
        if not m: continue
        x = get(B + html.unescape(m[1])).decode("utf-8", "replace")
        for v in re.findall(r"(?s)<vermelding>(<vermelding>.*?</vermelding>.*?)</vermelding>", x):
            r = {a.lower(): T(b) for a, b in re.findall(r"(?s)<(\w+)>(.*?)</\1>", v)}; nm = r.get("statutairenaam", ""); ref = r.get("relatieid", "")
            if not nm or (slug, ref, nm) in seen: continue
            seen.add((slug, ref, nm)); a, e = [next((b for q, b in r.items() if b and re.search(w, q)), "") for w in ("begindatum|ingangsdatum|startdatum", "einddatumverg|doorhaling|einddatum")]
            iso = lambda d: "-".join(reversed(re.split(r"[-/ ]", d[:10]))) if re.match(r"\d\d[-/]\d\d[-/]\d{4}", d) else d[:10]; e = iso(e); ended = bool(e) and e <= time.strftime("%Y-%m-%d")
            rows.append(row(f"NL-AFM:{slug}:{ref or len(rows)}", "Authority for the Financial Markets, Netherlands", nm, "NL", f"{ti} (AFM)", r.get("vergunningnummer", ""), "Ended" if ended else "Authorised", B + p, address=", ".join(b for b in (r.get("statutairezetel") or r.get("vestigingsplaats"), r.get("land")) if b), since=iso(a), ended=e, trading_name=r.get("handelsnaam") if r.get("handelsnaam") != nm else None, note=r.get("toelichting", "")[:200]))
    save("nl_afm", rows, 12000)
def us():   # quarterly list of federally insured credit unions
    for y, mth in ((y, m) for y in (int(time.strftime("%Y")), int(time.strftime("%Y")) - 1) for m in ("december", "september", "june", "march")):
        u = f"https://www.ncua.gov/files/publications/analysis/federally-insured-credit-union-list-{mth}-{y}.zip"
        try: b = get(u, tries=1)
        except Closed: continue
        if b[:2] == b"PK": break
    else: raise Closed("no list found")
    z = zipfile.ZipFile(io.BytesIO(b)); rs = list(xlsx(z.read(z.namelist()[0])))
    save("us_ncua", [row(f"US-NCUA:{r[0]}", "National Credit Union Administration, United States", r[2].title() + ("" if re.search(r"credit union|\bf\.?c\.?u\b|\bc\.?u\b", r[2], re.I) else " Federal Credit Union" if r[7] == "FCU" else " Credit Union"), "US", "Federally insured credit union" + (" (federal charter)" if r[7] == "FCU" else " (state charter)"), r[0], "Insured", u, state=r[5], address=f"{r[4]}, {r[5]}", as_of=r[1], members=r[10], total_assets_usd=r[11]) for r in rs[1:] if r[0].isdigit()], 3000)
def hk():
    B = "https://api.hkma.gov.hk/public/bank-svf-info/"; J = lambda q: json.loads(get(B + q).decode())["result"]["records"]; rows = []; W = "https://www.hkma.gov.hk/eng/regulatory-resources/registers/"
    for x in J("register-ais-lros?lang=en&pagesize=1000"):
        lro = "representative" in x["type"].lower(); nm = re.sub(r"^(.*?)\s*\(THE\)$", r"The \1", x["name"].strip(), flags=re.I)
        rows.append(row(f"HK-HKMA:{x['name'].lower()}", "Hong Kong Monetary Authority", nm, "HK", x["type"] + " (HKMA)", "", "Representative office only: may not take deposits" if lro else "Authorised", W + "register-of-ais-and-lros/", address=(x.get("local_address") or "").replace(";", ""), head_office=(x.get("principle_address") or "").replace(";", "") or None))
    for seg, kind in (("SVFLic", "Stored value facility licensee (HKMA)"), ("LBIssuingSVF", "Licensed bank issuing stored value facilities (HKMA)")):
        for x in J(f"register-svf-licensees?lang=en&segment={seg}"): rows.append(row(f"HK-SVF:{x['licence_no']}", "Hong Kong Monetary Authority", x["name"], "HK", kind, x["licence_no"], "Licensed", W + "register-of-svf-licensees/", address=x.get("local_address") or "", since=x.get("effective_date")))
    for x in J("register-ambs?lang=en&segment=en&pagesize=1000"): nm = x["name"].replace("\ufeff", "").strip(); rows.append(row(f"HK-AMB:{nm.lower()}", "Hong Kong Monetary Authority", nm, "HK", "Approved money broker (HKMA)", "", "Approved", W + "register-of-ambs/"))
    save("hk_hkma", rows, 150)
if __name__ == "__main__":
    for c in sys.argv[1:] or ["jp", "ca", "nl", "us", "hk"]:
        try: globals()[c]()
        except Exception as e: print("NOT READ", c, type(e).__name__, str(e)[:120], flush=True)
