"""Extra regulatory registers for Buckingham Regulatory Intelligence, written in the licence register's own row format
(key, register, name, country, state, licence_type, reference, status, address, source_url) to src/lic/extra/<name>.csv.gz.
The licences graph build reads them alongside the main licence register. Prints counts only."""
import csv, gzip, io, os, re, sys, json, urllib.request, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u, t=600): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
COLS = ["key", "register", "name", "country", "state", "licence_type", "reference", "status", "address", "source_url"]
def save(name, rows):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=COLS + ["detail"]); w.writeheader(); w.writerows(rows)
    store.put(f"src/lic/extra/{name}.csv.gz", gzip.compress(buf.getvalue().encode())); print(name, "rows", len(rows), flush=True)
def d(x): return x.strftime("%Y-%m-%d") if isinstance(x, datetime.datetime) else (str(x) if x else "")
# 1. Canada: FINTRAC money services business registry (includes virtual currency dealers), every status
try:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(get("https://fintrac-canafe.canada.ca/msb-esm/reg-eng.xlsx")), read_only=True)
    it = wb.worksheets[0].iter_rows(values_only=True); hdr = [str(h or "").strip() for h in next(it)]; ix = {h: i for i, h in enumerate(hdr)}
    rows = []
    for r in it:
        if not r or not r[0]: continue
        names = str(r[0]); legal = re.search(r"Legal Name:\s*(.*?)(?:,\s*\n|\n|$)", names); legal = (legal.group(1) if legal else names).strip().rstrip(",")
        svc = str(r[ix["Services Offered"]] or ""); num = str(r[ix["MSB Registration Number"]] or "")
        vc = "virtual currency" in svc.lower()
        rows.append({"key": f"CA-FINTRAC:{num}", "register": "FINTRAC Money Services Business Registry", "name": legal, "country": "CA", "state": "",
                     "licence_type": "Money services business registration (FINTRAC)" + (" including virtual currency dealing" if vc else ""),
                     "reference": num, "status": str(r[ix["MSB Registration Status"]] or ""), "address": str(r[ix["Business Address"]] or ""),
                     "source_url": "https://fintrac-canafe.canada.ca/msb-esm/reg-eng",
                     "detail": json.dumps({"services": svc, "registered": d(r[ix["Date Initial MSB Registration Approval"]]), "expiry": d(r[ix["MSB Registration Expiry Date"]]),
                                           "revoked": d(r[ix["MSB Registration Revocation Date"]]), "incorporation": str(r[ix["Incorporation Number"]] or ""),
                                           "foreign_msb": str(r[ix["Foreign MSB Indicator"]] or "")})})
    save("ca_fintrac_msb", rows)
except Exception as e: print("FINTRAC error", type(e).__name__, str(e)[:120], flush=True)
# 2. EU: ESMA interim MiCA register, entities flagged as providing crypto-asset services without authorisation
try:
    page = get("https://www.esma.europa.eu/esmas-activities/digital-finance-and-innovation/markets-crypto-assets-regulation-mica").decode("utf-8", "ignore")
    links = sorted(set(re.findall(r'href="([^"]+?\.csv)"', page)))
    print("esma csv links", [l.rsplit("/", 1)[-1] for l in links], flush=True)
    nc = [l for l in links if re.search(r"ncasp|non.?compl", l, re.I)]
    if nc:
        u = nc[-1] if nc[-1].startswith("http") else "https://www.esma.europa.eu" + nc[-1]
        t = get(u).decode("utf-8-sig", "ignore"); rd = csv.DictReader(io.StringIO(t)); rows = []
        for r in rd:
            low = {k.lower().strip(): (v or "").strip() for k, v in r.items() if k}
            name = next((v for k, v in low.items() if "name" in k and v), "")
            if not name: continue
            ctry = next((v for k, v in low.items() if "country" in k or "member state" in k or "home" in k), "")[:2].upper()
            rows.append({"key": f"ESMA-NC:{name}|{ctry}", "register": "ESMA interim MiCA register: non-compliant entities", "name": name, "country": ctry, "state": "",
                         "licence_type": "Warning: providing crypto-asset services without MiCA authorisation", "reference": "", "status": "Non-compliant",
                         "address": "", "source_url": u, "detail": json.dumps({k: v for k, v in low.items() if v and len(v) < 300})})
        save("esma_noncompliant_casp", rows)
except Exception as e: print("ESMA error", type(e).__name__, str(e)[:120], flush=True)
# 3. Hong Kong: SFC lists of virtual asset trading platforms (licensed, deemed licensed, closing down, applicants)
import html as _html
def cells(table):
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S | re.I):
        cs = [_html.unescape(re.sub(r"<[^>]+>", " ", c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
        cs = [re.sub(r"\s+", " ", c) for c in cs]
        if any(cs): out.append(cs)
    return out
try:
    page = get("https://www.sfc.hk/en/Welcome-to-the-Fintech-Contact-Point/Virtual-assets/Virtual-asset-trading-platforms-operators/Lists-of-virtual-asset-trading-platforms").decode("utf-8", "ignore")
    low = page.lower()
    marks = sorted([(m.start(), lab) for lab, pat in (("Licensed", r"list of licensed virtual asset trading platforms"), ("Deemed licensed", r"deemed[- ]to[- ]be[- ]licensed"),
                    ("Closing down", r"list of closing[- ]down"), ("Applicant", r"list of virtual asset trading platform applicants"), ("Application withdrawn or returned", r"removed from the list of"))
                    for m in re.finditer(pat, low)])
    rows = []
    for m in re.finditer(r"<table.*?</table>", page, re.S | re.I):
        status = next((lab for p, lab in reversed(marks) if p < m.start()), "Listed")
        title = status
        for cs in cells(m.group(0))[1:]:
            ce = next((c for c in cs if re.fullmatch(r"[A-Z]{3}\d{3}", c)), "")
            nm = next((c for c in cs if c and c != ce and not re.fullmatch(r"[\d/]+|N/A|不適用", c)), "")
            nm = re.split(r"\s[\u4e00-\u9fff]", nm)[0].strip()
            if not nm: continue
            rows.append({"key": f"HK-SFC-VATP:{ce or nm}", "register": "SFC lists of virtual asset trading platforms", "name": nm, "country": "HK", "state": "",
                         "licence_type": "Virtual asset trading platform (SFC)" if status == "Licensed" else f"Virtual asset trading platform (SFC): {status.lower()}",
                         "reference": ce, "status": status, "address": "", "source_url": "https://www.sfc.hk/en/Welcome-to-the-Fintech-Contact-Point/Virtual-assets/Virtual-asset-trading-platforms-operators/Lists-of-virtual-asset-trading-platforms",
                         "detail": json.dumps({"list": title, "row": cs})})
    save("hk_sfc_vatp", rows)
except Exception as e: print("SFC error", type(e).__name__, str(e)[:120], flush=True)
# 4. Singapore: MAS Financial Institutions Directory, every sector, every page (name and licence categories)
try:
    import urllib.parse
    home = get("https://eservices.mas.gov.sg/fid/institution").decode("utf-8", "ignore")
    sectors = sorted(set(urllib.parse.unquote(s) for s in re.findall(r'institution\?sector=([^"&]+)', home))) or ["Payments", "Banking", "Capital Markets", "Insurance"]
    print("mas sectors", sectors, flush=True); rows = []; seen = set()
    for sec in sectors:
        pg = 1
        while pg < 400:
            t = get(f"https://eservices.mas.gov.sg/fid/institution?sector={urllib.parse.quote(sec)}&page={pg}", 120).decode("utf-8", "ignore")
            blocks = re.findall(r'<a href="(/fid/institution/detail/[^"]+)">\s*<h3[^>]*>(.*?)</h3>\s*</a>\s*<div class="category">(.*?)</div>', t, re.S)
            new = 0
            for href, nm, cat in blocks:
                cats = [_html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<li>(.*?)</li>", cat, re.S)]
                for c in cats or [""]:
                    k = (href, c)
                    if k in seen: continue
                    seen.add(k); new += 1
                    fid = href.rsplit("/", 1)[-1].split("-", 1)[0]
                    rows.append({"key": f"SG-MAS:{fid}:{c}", "register": "MAS Financial Institutions Directory", "name": _html.unescape(re.sub(r"\s+", " ", nm)).strip(),
                                 "country": "SG", "state": "", "licence_type": f"{c} (MAS)" if c else f"{sec} (MAS)", "reference": fid, "status": "Licensed or regulated",
                                 "address": "", "source_url": "https://eservices.mas.gov.sg" + href, "detail": json.dumps({"sector": sec, "category": c})})
            if not blocks or not new: break
            pg += 1
        print("mas", sec, "pages", pg, flush=True)
    save("sg_mas_fid", rows)
except Exception as e: print("MAS error", type(e).__name__, str(e)[:120], flush=True)
# 5. Japan: FSA registers of crypto-asset exchange service providers and electronic payment instrument (stablecoin) intermediaries
for f, lt, reg in (("en_kasoutuka", "Crypto-asset exchange service provider (JFSA)", "JFSA register of crypto-asset exchange service providers"),
                   ("denshikessaisyudan", "Electronic payment instruments exchange service provider (JFSA)", "JFSA register of electronic payment instruments exchange service providers")):
    try:
        ws = openpyxl.load_workbook(io.BytesIO(get(f"https://www.fsa.go.jp/en/regulated/licensed/{f}.xlsx")), read_only=True).worksheets[0]
        allr = [[str(c).strip() if c is not None else "" for c in r] for r in ws.iter_rows(values_only=True)]
        hi = next(i for i, r in enumerate(allr) if any(c.lower() == "name" or c.lower().startswith("name") for c in r))
        hdr = [c.lower() for c in allr[hi]]; ni = next(i for i, c in enumerate(hdr) if c.startswith("name"))
        ri = next((i for i, c in enumerate(hdr) if "registration" in c and "number" in c), None); ji = next((i for i, c in enumerate(hdr) if c in ("jcn", "corporate number")), None)
        ai = next((i for i, c in enumerate(hdr) if "address" in c), None); rows = []
        for r in allr[hi + 1:]:
            if len(r) <= ni or not r[ni] or r[ni].startswith(("※", "*", "【")): continue
            rows.append({"key": f"JP-FSA-{f}:{r[ri] if ri is not None else r[ni]}", "register": reg, "name": r[ni].split("\n")[0], "country": "JP", "state": "",
                         "licence_type": lt, "reference": r[ri] if ri is not None else "", "status": "Registered", "address": r[ai] if ai is not None else "",
                         "source_url": f"https://www.fsa.go.jp/en/regulated/licensed/{f}.xlsx", "detail": json.dumps({"jcn": r[ji] if ji is not None else ""})})
        save(f"jp_fsa_{f}", rows)
    except Exception as e: print("JFSA error", f, type(e).__name__, str(e)[:120], flush=True)
