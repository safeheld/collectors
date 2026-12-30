"""Company accounts from official open data, in one shape: {"id": "<scheme>:<number>", "d": period end, "ccy", "cur": {...}, "prev": {...}}.
fr  France: turnover, profits and solvency ratios from accounts filed at the commercial courts (INPI / Ministry of the Economy open data)
lv  Latvia: annual report figures (Register of Enterprises open data)      ee  Estonia: annual report elements (e-Business Register open data)
ec  Ecuador: yearly accounts of every company supervised by the Superintendency of Companies (its open ranking files), in US dollars
co  Colombia: yearly accounts sent to the Superintendency of Companies (open data), about 29,000 larger companies, in pesos
br  Brazil: yearly accounts of companies registered with the Securities Commission (CVM open data, ODbL), with the auditor's doubt about continuing in business
us  SEC: annual figures of every 10-K, 20-F and 40-F filer, with listing, sector, state of incorporation and address (public domain)
ua  Ukraine: yearly statements every company sends to the State Statistics Service (data.gov.ua, CC BY), the balance sheet and the result, in hryvnia. The names of those who signed are not kept
ru  Russia: yearly statements 2011 to 2020 (Federal Tax Service and Rosstat, published by ofdata.ru, CC BY-SA 4.0), in roubles; nothing newer is open
ro  Romania: yearly balance sheets of every company (Ministry of Finance, data.gov.ro, CC BY 4.0), in lei. The site answers only some machines: several start (ro ro2 ro3 ...), one does the work
Usage: world_accounts.py fr|lv|ee|us|br|ec|co|ua|ru|ro. Output: src/fin/<cc>/latest.jl.gz. Prints counts and field names only."""
import collections, csv, datetime, gzip, io, json, os, re, sys, time, urllib.request, zipfile
from multiprocessing import get_context
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = {"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"}; csv.field_size_limit(1 << 24)
def fetch(u, f):
    for t in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600) as r, open(f, "wb") as w:
                n = 0
                while True:
                    b = r.read(1 << 22)
                    if not b: break
                    w.write(b); n += len(b)
            print("read", u.rsplit("/", 1)[-1][:80], n, flush=True); return f
        except Exception as e: print("retry", type(e).__name__, getattr(e, "code", ""), flush=True); time.sleep(20 * (t + 1))
    raise SystemExit("not available: " + u)
def num(x):
    try: v = float(str(x).replace(",", ".").replace(" ", "")); return None if v != v else int(v) if v == int(v) else round(v, 4)
    except ValueError: return None
def save(cc, rows, st):
    b = gzip.compress(("\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n").encode())
    store.put(f"src/fin/{cc}/latest.jl.gz", b); st["companies"] = len(rows); st["with_previous_year"] = sum(1 for r in rows if r["prev"]); st["with_earlier_years"] = sum(1 for r in rows if r.get("hist")); st["earlier_years"] = sum(len(r.get("hist") or ()) for r in rows); print("accounts", cc, dict(st), len(b), flush=True)
KEEP = ("turnover", "profit_after_tax", "net_assets", "total_assets"); FROM = "2005"
def earlier(D, top, ccy):   # every earlier year the source holds, newest first, four figures a year, one entry a year, fifteen at most (graph/fin.py puts them on the accounts link)
    H = {}
    for d in sorted(D, reverse=True):
        f = {k: D[d][k] for k in KEEP if D[d].get(k) is not None}
        if d[:4] < top[:4] and d[:4] not in H and f: H[d[:4]] = {"to_date": d, "currency": ccy, "figures": f}
    return {"hist": list(H.values())[:15]} if H else {}
def two(by):   # {id: {date: figures}} -> the latest year and the one before it
    out = []
    for i, d in by.items():
        ds = sorted(d, reverse=True)
        prev = next((x for x in ds[1:] if 250 <= (datetime.date.fromisoformat(ds[0]) - datetime.date.fromisoformat(x)).days <= 560), None)
        out.append((i, ds[0], d[ds[0]], d[prev] if prev else {}))
    return out
def fr():
    f = fetch("https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/ratios_inpi_bce/exports/csv?use_labels=false&delimiter=%3B", "/tmp/fr.csv")
    M = {"chiffre_d_affaires": "turnover", "marge_brute": "gross_margin", "ebe": "ebitda", "ebit": "operating_profit", "resultat_net": "profit_after_tax", "autonomie_financiere": "equity_ratio_pct", "ratio_de_liquidite": "liquidity_ratio_pct", "taux_d_endettement": "debt_ratio_pct"}
    st = collections.Counter(); by = {}
    with open(f, encoding="utf-8-sig", newline="") as h:
        R = csv.DictReader(h, delimiter=";"); print("fields", R.fieldnames, flush=True)
        for r in R:
            st["filings"] += 1; s = (r["siren"] or "").strip().zfill(9); d = (r["date_cloture_exercice"] or "")[:10]
            if r.get("confidentialite", r.get("confidentiality")) not in (None, "", "Public"): st["not_public"] += 1; continue
            if not re.match(r"\d{4}-\d\d-\d\d$", d) or not FROM <= d[:4] <= "2027": st["old_or_bad_date"] += 1; continue
            v = {k: num(r[c]) for c, k in M.items() if num(r.get(c)) is not None}
            t = r.get("type_bilan"); st["type_" + str(t)] += 1; e = by.setdefault(s, {}); o = e.get(d)
            if o is None or (o[0] == "K" and t != "K"): e[d] = (t, v)   # the company's own accounts before group accounts
    out = [{"id": "FR-SIREN:" + i, "d": d, "ccy": "EUR", "cur": c[1], "prev": p[1] if p else {}, **({"group_accounts": True} if c[0] == "K" else {}), **earlier({a: b[1] for a, b in by[i].items() if b[0] == c[0]}, d, "EUR")} for i, d, c, p in two(by) if d >= "2021"]
    save("fr", out, st)
def lv():
    B = "https://data.gov.lv/dati/dataset/8d31b878-536a-44aa-a013-8bc6b669d477/resource/"; st = collections.Counter()
    F = fetch(B + "27fcc5ec-c63b-4bfd-bb08-01f073a52d04/download/financial_statements.csv", "/tmp/a.csv"); G = fetch(B + "50ef4f26-f410-4007-b296-22043ca3dc43/download/balance_sheets.csv", "/tmp/b.csv"); I = fetch(B + "d5fd17ef-d32e-40cb-8399-82b780095af0/download/income_statements.csv", "/tmp/c.csv")
    def rows(f):
        h = open(f, encoding="utf-8-sig", newline=""); d = ";" if ";" in h.readline() else ","; h.seek(0); R = csv.DictReader(h, delimiter=d); print("fields", R.fieldnames, flush=True); return R
    S, by = {}, {}
    for r in rows(F):
        st["statements"] += 1; d = (r.get("year_ended_on") or "")[:10]
        if not FROM <= d[:4] <= "2027": continue
        S[r["id"]] = (r["legal_entity_registration_number"].strip(), d, 1000 if "THOUS" in (r.get("rounded_to_nearest") or "") else 1000000 if "MILL" in (r.get("rounded_to_nearest") or "") else 1, r.get("currency") or "EUR", (r.get("source_type") or ""), num(r.get("employees")))
        by.setdefault(S[r["id"]][0], {}).setdefault(d, {}).update({"employees": num(r.get("employees"))} if num(r.get("employees")) is not None else {})
    M1 = {"cash": "cash", "accounts_receivable": "debtors", "inventories": "stock", "total_current_assets": "current_assets", "fixed_assets": "fixed_assets", "total_assets": "total_assets", "current_liabilities": "creditors_within_one_year", "non_current_liabilities": "creditors_after_one_year", "equity": "net_assets"}
    M2 = {"net_turnover": "turnover", "income_before_income_taxes": "profit_before_tax", "net_income": "profit_after_tax"}
    for f, M in ((G, M1), (I, M2)):
        for r in rows(f):
            s = S.get(r.get("statement_id"))
            if not s or "UKGP" in s[4] or "KONS" in s[4].upper(): continue
            dst = by[s[0]][s[1]]
            for c, k in M.items():
                v = num(r.get(c))
                if v is not None: dst[k] = v * s[2]
    out = [{"id": "LV-REG:" + i, "d": d, "ccy": "EUR", "cur": c, "prev": p, **earlier(by[i], d, "EUR")} for i, d, c, p in two(by) if set(c) - {"employees"} and d >= "2021"]
    print("source types", collections.Counter(s[4] for s in S.values()).most_common(8), flush=True); save("lv", out, st)
def ee():
    B = "https://avaandmed.ariregister.rik.ee"; p = urllib.request.urlopen(urllib.request.Request(B + "/et/avaandmete-allalaadimine", headers=UA), timeout=120).read().decode("utf-8", "ignore")
    z = sorted(set(re.findall(r'href="([^"]+\.zip)"', p))); gen = next(x for x in z if "/1.aruannete" in x); els = sorted(x for x in z if re.search(r"/4\.20\d\d_aruannete_elemendid", x)); st = collections.Counter()
    def rows(u):
        f = fetch(B + u, "/tmp/ee.zip"); a = zipfile.ZipFile(f); return csv.reader(io.TextIOWrapper(a.open(a.namelist()[0]), encoding="utf-8-sig"), delimiter=";")
    r = rows(gen); print("fields", next(r), flush=True); rep = {}
    for x in r:
        try: a, b, c = x[8].split("."); rep[x[0]] = (x[2].strip(), f"{c}-{b}-{a}", x[17].strip() != "", x[6] == "Jah"); st["reports"] += 1
        except (IndexError, ValueError): st["bad"] += 1
    W = {"Equity": "net_assets", "CurrentAssets": "current_assets", "Assets": "total_assets", "CashAndCashEquivalents": "cash", "Revenue": "turnover", "TotalAnnualPeriodProfitLoss": "profit_after_tax", "AverageNumberOfEmployeesInFullTimeEquivalentUnits": "employees", "CurrentLiabilities": "creditors_within_one_year", "NonCurrentLiabilities": "creditors_after_one_year"}
    by, flag = {}, {}
    for u in els:
        r = rows(u); next(r)
        for x in r:
            if len(x) < 5 or x[0] not in rep: continue
            i, d, gc, cons = rep[x[0]]
            if cons: continue   # the company's own accounts, not its group's
            if x[1].startswith("Likvideerimise") or x[1] == "Lõppbilanss": flag.setdefault(i, {})["accounts_in_liquidation"] = True
            if gc: flag.setdefault(i, {})["auditor_note_" + d] = True
            k = W.get(x[3]); v = num(x[4])
            if k and v is not None: by.setdefault(i, {}).setdefault(d, {}).setdefault(k, v)
    out = []
    for i, d, c, p in two(by):
        fl = flag.get(i, {}); e = {"id": "EE-REG:" + i.zfill(8), "d": d, "ccy": "EUR", "cur": c, "prev": p, **earlier(by[i], d, "EUR")}
        if d < "2021": continue
        if fl.get("accounts_in_liquidation"): e["accounts_in_liquidation"] = True
        if fl.get("auditor_note_" + d): e["going_concern_doubt"] = True; st["doubt"] += 1
        out.append(e)
    save("ee", out, st)
C = {"net_assets": [("us-gaap", "StockholdersEquity"), ("us-gaap", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"), ("us-gaap", "PartnersCapital"), ("us-gaap", "MembersEquity"), ("ifrs-full", "Equity"), ("ifrs-full", "EquityAttributableToOwnersOfParent")],
     "total_assets": [("us-gaap", "Assets"), ("ifrs-full", "Assets")], "current_assets": [("us-gaap", "AssetsCurrent"), ("ifrs-full", "CurrentAssets")], "creditors_within_one_year": [("us-gaap", "LiabilitiesCurrent"), ("ifrs-full", "CurrentLiabilities")],
     "cash": [("us-gaap", "CashAndCashEquivalentsAtCarryingValue"), ("us-gaap", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"), ("us-gaap", "Cash"), ("ifrs-full", "CashAndCashEquivalents")],
     "turnover": [("us-gaap", "Revenues"), ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"), ("us-gaap", "SalesRevenueNet"), ("us-gaap", "RevenueFromContractWithCustomerIncludingAssessedTax"), ("us-gaap", "RevenuesNetOfInterestExpense"), ("ifrs-full", "Revenue"), ("ifrs-full", "RevenueFromContractsWithCustomers")],
     "profit_after_tax": [("us-gaap", "NetIncomeLoss"), ("us-gaap", "ProfitLoss"), ("ifrs-full", "ProfitLoss"), ("ifrs-full", "ProfitLossAttributableToOwnersOfParent")]}
DUR = {"turnover", "profit_after_tax"}; ANNUAL = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A", "10-KT"}
day = datetime.date.fromisoformat
def series(facts, key):   # per year end, the first concept in the list that reports it; later filings overwrite, so restated figures win
    best = {}
    for ns, c in C[key]:
        pts = {}
        for unit, L in facts.get(ns, {}).get(c, {}).get("units", {}).items():
            for x in L:
                if x.get("form") not in ANNUAL or key in DUR and not (x.get("start") and 340 <= (day(x["end"]) - day(x["start"])).days <= 380): continue
                pts[x["end"]] = (x["val"], unit)
        for e, v in pts.items(): best.setdefault(e, v)
    return best
Z = {}
def sec(nm):
    if not Z: Z["f"], Z["s"] = zipfile.ZipFile("/tmp/facts.zip"), zipfile.ZipFile("/tmp/subs.zip"); Z["n"] = set(Z["s"].namelist())
    d = json.loads(Z["f"].read(nm)); f = d.get("facts") or {}
    s = {k: series(f, k) for k in C}; ends = sorted(set(s["net_assets"]) | set(s["turnover"]) | set(s["profit_after_tax"]), reverse=True)
    if nm not in Z["n"]: return None
    m = json.loads(Z["s"].read(nm)); a = (m.get("addresses") or {}).get("business") or {}
    r = {"id": "SEC-CIK:" + str(int(m["cik"])), "name": m.get("name"), "lei": m.get("lei"), "ein": None if set(m.get("ein") or "0") <= {"0"} else m.get("ein"), "tickers": m.get("tickers") or [], "exchanges": [x for x in (m.get("exchanges") or []) if x], "sector": m.get("sicDescription"),
         "formed_in": m.get("stateOfIncorporationDescription") or m.get("stateOfIncorporation"), "address": ", ".join(str(a[k]) for k in ("street1", "street2", "city", "stateOrCountryDescription", "zipCode") if a.get(k)), "city": a.get("city"), "region": a.get("stateOrCountry"), "postcode": a.get("zipCode"),
         "former_names": [x.get("name") for x in m.get("formerNames") or []][:6], "last_filing": max(((m.get("filings") or {}).get("recent") or {}).get("filingDate") or [""])}
    so = [x for u in f.get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("units", {}).values() for x in u]   # latest count on a filing's cover
    if so: x = max(so, key=lambda x: (x.get("filed") or "", x.get("end") or "")); r["shares"], r["shares_as_of"] = x["val"], x.get("end")
    r = {k: v for k, v in r.items() if v}
    if ends and ends[0] >= "2021":
        at = lambda e: {k: s[k][e][0] for k in s if e in s[k]}
        prev = next((x for x in ends[1:] if 250 <= (day(ends[0]) - day(x)).days <= 480), None)
        r.update({"d": ends[0], "ccy": next((s[k][ends[0]][1] for k in ("turnover", "net_assets", "profit_after_tax") if ends[0] in s[k]), "USD"), "cur": at(ends[0]), "prev": at(prev) if prev else {}, **earlier({e: at(e) for e in ends}, ends[0], next((s[k][ends[0]][1] for k in ("turnover", "net_assets", "profit_after_tax") if ends[0] in s[k]), "USD"))})
    else: r["prev"] = {}
    return r
def ec():
    B = "https://appscvsmovil.supercias.gob.ec/ranking/recursos/"; st = collections.Counter(); ruc = {}; by = collections.defaultdict(dict); y = datetime.date.today().year
    for f in ("bi_compania.csv", "bi_ranking.csv"):
        if not os.path.exists("/tmp/" + f): fetch(B + f, "/tmp/" + f)
    for r in csv.DictReader(open("/tmp/bi_compania.csv", encoding="utf-8-sig", errors="replace", newline="")): ruc[r["expediente"].strip()] = r["ruc"].strip()
    M = {"ingresos_ventas": "turnover", "activos": "total_assets", "patrimonio": "net_assets", "utilidad_an_imp": "profit_before_tax", "utilidad_neta": "profit_after_tax", "n_empleados": "employees"}
    for r in csv.DictReader(open("/tmp/bi_ranking.csv", encoding="utf-8-sig", errors="replace", newline="")):
        if not r["anio"].isdigit() or int(r["anio"]) < 2005: continue
        i = ruc.get(r["expediente"].strip()); c = {k: num(r[a]) for a, k in M.items() if num(r.get(a)) is not None}
        if not i or len(i) != 13 or not (c.get("total_assets") or c.get("turnover")): st["no_number_or_empty"] += 1; continue
        c = {k: round(v) for k, v in c.items()}; q = num(r.get("liquidez_corriente"))
        if q is not None and 0 < q < 1000: c["liquidity_ratio_pct"] = round(q * 100, 1)
        if not c.get("employees"): c.pop("employees", None)
        by[i][r["anio"] + "-12-31"] = c
    save("ec", [{"id": "EC-RUC:" + i, "d": d, "ccy": "USD", "cur": c, "prev": p, **earlier(by[i], d, "USD")} for i, d, c, p in two(by) if d >= str(y - 3)], st)
def co():
    import urllib.parse
    st = collections.Counter(); y = datetime.date.today().year; by = collections.defaultdict(dict); unit = 1000   # the forms are filled in in thousands of pesos
    M = {"pfdp-zks5": {"Total de activos": "total_assets", "Patrimonio total": "net_assets", "Activos corrientes totales": "current_assets", "Pasivos corrientes totales": "creditors_within_one_year", "Efectivo y equivalentes al efectivo": "cash"},
         "prwj-nzxa": {"Ingresos de actividades ordinarias": "turnover", "Ganancia (pérdida)": "profit_after_tax", "Ganancia (pérdida), antes de impuestos": "profit_before_tax"}}
    for s, names in M.items():
        for name, k in names.items():
            for year in range(y - 1, 2014, -1):
                off = 0
                while True:
                    q = urllib.parse.urlencode({"$select": "nit,punto_entrada,periodo,valor", "$where": f"fecha_corte='{year}-12-31T00:00:00.000' AND concepto='{name}'", "$order": "nit,codigo_instancia,periodo", "$limit": 50000, "$offset": off})
                    for t in range(6):
                        try: L = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://www.datos.gov.co/resource/{s}.json?{q}", headers=UA), timeout=300).read()); break
                        except Exception as e: time.sleep(10 * (t + 1)); L = None
                    assert L is not None, "not read"
                    for r in L:
                        i = re.sub(r"\D", "", r.get("nit") or ""); v = num(r.get("valor")); before = "Anterior" in r.get("periodo", ""); cons = "onsolidad" in (r.get("punto_entrada") or "")
                        if not i or v is None: continue
                        d = f"{year - before}-12-31"; c = by[i].setdefault(d, {}); mine = (cons, not before)   # the group's figures before the company's own; the year's own filing before the next year's look back
                        if k not in c or mine > c[k][1]: c[k] = (round(v * unit), mine)
                    off += len(L)
                    if len(L) < 50000: break
        print("co", s, len(by), flush=True)
    F = {i: {d: {k: v[0] for k, v in c.items()} for d, c in D.items()} for i, D in by.items()}
    save("co", [{"id": "CO-NIT:" + i, "d": d, "ccy": "COP", "cur": c, "prev": p, **({"group_accounts": True} if any(v[1][0] for v in by[i][d].values()) else {}), **earlier(F[i], d, "COP")} for i, d, c, p in two(F) if d >= str(y - 5)], st)
def br():
    st = collections.Counter(); by = collections.defaultdict(dict); doubt, whole = {}, {}; y = datetime.date.today().year
    KEY = [("BPA", r"1$", "total_assets", None), ("BPA", r"1\.01$", "current_assets", r"(?i)circulante"), ("BPP", r"2\.01$", "creditors_within_one_year", r"(?i)circulante"), ("BPP", r"2\.\d+$", "net_assets", r"(?i)^patrim.nio l.quido"), ("BPA", r"1\.01\.01$", "cash", r"(?i)caixa"),
           ("DRE", r"3\.01$", "turnover", r"(?i)receita"), ("DRE", r"3\.\d+$", "profit_after_tax", r"(?i)^lucro.*(?:consolidado )?do per.odo|^lucro ou preju.zo l.quido"), ("DRE", r"3\.\d+$", "profit_before_tax", r"(?i)^resultado antes dos tributos")]
    for year in range(2010, y + 1):
        f = f"/tmp/dfp_{year}.zip"
        if not os.path.exists(f) and year == y and time.strftime("%m") < "02": continue
        if not os.path.exists(f): fetch(f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{year}.zip", f)
        z = zipfile.ZipFile(f); rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding="cp1252", errors="replace", newline=""), delimiter=";")
        for basis in ("ind", "con"):   # group accounts, where there are any, speak instead of the company's own
            G = collections.defaultdict(dict)
            for sheet in ("BPA", "BPP", "DRE"):
                n = f"dfp_cia_aberta_{sheet}_{basis}_{year}.csv"
                if n not in z.namelist(): continue
                for r in rd(n):
                    for sh, code, k, words in KEY:
                        if sh != sheet or not re.match(code, r["CD_CONTA"]) or words and not re.search(words, r["DS_CONTA"]): continue
                        if r.get("DT_INI_EXERC") and (datetime.date.fromisoformat(r["DT_FIM_EXERC"]) - datetime.date.fromisoformat(r["DT_INI_EXERC"])).days < 300: continue
                        v = float(r["VL_CONTA"] or 0) * (1000 if r["ESCALA_MOEDA"].startswith("MIL") else 1); G[(re.sub(r"\D", "", r["CNPJ_CIA"])[:8], r["DT_FIM_EXERC"])].setdefault(k, round(v)); break
            for (i, d), c in G.items():
                if any(c.values()): by[i][d] = c; whole[(i, d)] = basis == "con"
        n = f"dfp_cia_aberta_parecer_{year}.csv"
        if n in z.namelist():
            for r in rd(n):
                t = " ".join(str(v) for v in r.values())
                if re.search(r"(?i)incertezas?\s+(?:relevantes?|significativas?|materia(?:l|is))\s+relacionadas?\s+(?:com|a|à|ao)\s*(?:a|à)?\s*(?:capacidade\s+de\s+)?continuidade|indicam?\s+a\s+exist.ncia\s+de\s+(?:uma\s+)?incerteza", t): doubt[(re.sub(r"\D", "", r["CNPJ_CIA"])[:8], r["DT_REFER"])] = 1   # the section heading an auditor uses only when there is one; the standard wording in every report ("if we conclude that there is...") does not count
    out = []
    for i, d, c, p in two(by):
        if d < f"{y - 3}": st["too_old"] += 1; continue
        e = {"id": "BR-CNPJ:" + i, "d": d, "ccy": "BRL", "cur": c, "prev": p, **earlier(by[i], d, "BRL")}
        if whole.get((i, d)): e["group_accounts"] = True
        if (i, d) in doubt: e["going_concern_doubt"] = True; st["doubt"] += 1
        out.append(e)
    save("br", out, st)
def us():
    fetch("https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip", "/tmp/facts.zip"); fetch("https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip", "/tmp/subs.zip")
    names = [n for n in zipfile.ZipFile("/tmp/facts.zip").namelist() if n.endswith(".json")]; st = collections.Counter(files=len(names)); out = []
    with get_context("fork").Pool(4) as pool:
        for r in pool.imap_unordered(sec, names, chunksize=50):
            if not r: st["no_submission_record"] += 1; continue
            out.append(r); st["with_accounts"] += "d" in r; st["with_lei"] += "lei" in r; st["listed"] += "exchanges" in r
    save("us", out, st)
LINES = (("1100", "fixed_assets"), ("1200", "current_assets"), ("1250", "cash"), ("1600", "total_assets"), ("1300", "net_assets"), ("1400", "creditors_after_one_year"), ("1500", "creditors_within_one_year"), ("2110", "turnover"), ("2200", "operating_profit"), ("2300", "profit_before_tax"), ("2400", "profit_after_tax"))   # the numbers of the lines in the Russian forms
def ru_part(names):
    import orjson; out = []; st = collections.Counter()
    with zipfile.ZipFile("/tmp/ru.zip") as z:
        for n in names:
            for r in orjson.loads(z.read(n)):
                st["companies in the file"] += 1; i = re.sub(r"\D", "", str(r.get("inn") or "")); Y = []
                if len(i) != 10: st["not a company's tax number"] += 1; continue   # twelve digits: a person's
                for y, v in (r.get("data") or {}).items():
                    c = {k: v[l] for l, k in LINES if isinstance(v.get(l), (int, float)) and v[l]}
                    if len(c) >= 2 and y.isdigit(): Y.append((int(y), c))
                Y.sort(reverse=True)
                if not Y: st["only empty years"] += 1; continue
                e = {"id": "RU-INN:" + i, "d": f"{Y[0][0]}-12-31", "ccy": "RUB", "cur": Y[0][1], "prev": Y[1][1] if len(Y) > 1 and Y[1][0] == Y[0][0] - 1 else {}}
                if len(Y) > 1: e["hist"] = [{"to_date": f"{y}-12-31", "currency": "RUB", "figures": {k: c[k] for k in ("turnover", "profit_after_tax", "net_assets", "total_assets") if k in c}} for y, c in Y[1:7]]; e["hist"] = [h for h in e["hist"] if h["figures"]]
                st[f"latest year {Y[0][0]}"] += 1; out.append(json.dumps(e, separators=(",", ":")))
    return out, st
def ru():
    fetch("https://ofdata.ru/open-data/download/finances_2020.json.zip", "/tmp/ru.zip"); N = [n for n in zipfile.ZipFile("/tmp/ru.zip").namelist() if n.endswith(".json")]; st = collections.Counter(parts=len(N)); L = []
    with get_context("fork").Pool(4) as pool:
        for o, s in pool.imap_unordered(ru_part, [N[i:i + 40] for i in range(0, len(N), 40)]): L += o; st.update(s)
    st["companies"] = len(L); print("accounts ru", dict(st), flush=True)
    if len(L) < 1_500_000: raise SystemExit("too few: nothing stored")
    for k in range(8): store.put(f"src/fin/ru/part{k}.jl.gz", gzip.compress(("\n".join(L[k::8]) + "\n").encode()))
UAF = re.compile(r"<(TIN|C_DOC_SUB|PERIOD_TYPE|PERIOD_YEAR|D_FILL|[AB]\d{4}(?:_[34])?)>([^<]+)</"); UAB = {"1095": "fixed_assets", "1195": "current_assets", "1165": "cash", "1300": "total_assets", "1495": "net_assets", "1595": "creditors_after_one_year", "1695": "creditors_within_one_year"}
def ua_part(a):
    f, names = a; out = []; st = collections.Counter()
    with zipfile.ZipFile(f) as z:
        for n in names:
            if not n.lower().endswith(".xml"): continue
            q = dict(UAF.findall(z.read(n).decode("utf-8", "replace"))); st["statements"] += 1; i = q.get("TIN") or ""; sub = q.get("C_DOC_SUB"); y = q.get("PERIOD_YEAR") or ""
            if q.get("PERIOD_TYPE") != "5" or sub not in ("001", "002", "100", "110") or not re.fullmatch(r"\d{6,8}", i) or not re.fullmatch(r"20\d\d", y): st["another form, or not a company"] += 1; continue
            def v(k):
                try: return float(q[k].replace(",", "."))
                except (KeyError, ValueError): return None
            cur, prev = {}, {}; small = sub in ("100", "110")
            if sub != "002":   # column 3 is the start of the year, column 4 its end
                for l, k in UAB.items():
                    for o, col in ((cur, f"A{l}_4" if small else f"B{l}"), (prev, f"A{l}_3" if small else f"A{l}")):
                        if v(col) is not None: o[k] = round(v(col) * 1000)
            if sub != "001":   # column 3 is this year, column 4 the year before
                for o, c in ((cur, "3"), (prev, "4")):
                    g = lambda l: v(f"B{l}_{c}") if small else v({"3": "A", "4": "B"}[c] + l)
                    for k, plus, minus in (("turnover", "2000", None), ("operating_profit", "2190", "2195"), ("profit_before_tax", "2290", "2295"), ("profit_after_tax", "2350", "2355")):
                        a_, b_ = g(plus), g(minus) if minus and not small else None
                        if a_ is None and b_ is None: continue
                        o[k] = round(((a_ or 0) - abs(b_ or 0)) * 1000)
            if any(cur.values()): out.append((i.zfill(8), y, (q.get("D_FILL") or "")[4:8] + (q.get("D_FILL") or "")[2:4] + (q.get("D_FILL") or "")[:2], sub, cur, prev))
            else: st["empty"] += 1
    return out, st
def ua():
    d = json.loads(urllib.request.urlopen(urllib.request.Request("https://data.gov.ua/api/3/action/package_show?id=6456ef0c-985c-4bb7-bf9d-16831161b416", headers=UA), timeout=120).read())["result"]; st = collections.Counter(); os.makedirs("/tmp/ua", exist_ok=True); D = {}
    if "creative commons" not in str(d.get("license_title")).lower(): raise SystemExit("the licence line has changed: nothing stored")
    R = [r for r in d["resources"] if re.search(r"fin_zvit_20\d\d", r["url"])]; print("files", [(r["url"].rsplit("/", 1)[-1], r.get("size")) for r in R], flush=True)
    for r in R:
        fetch(r["url"], "/tmp/ua.zip"); jobs = []
        with zipfile.ZipFile("/tmp/ua.zip") as z:
            for k, n in enumerate(z.namelist()):
                if not re.search(r"S0(1001|1002|1100|1110)\d\d\.zip$", n): continue
                f = f"/tmp/ua/{k}.zip"; open(f, "wb").write(z.read(n)); L = zipfile.ZipFile(f).namelist(); print("form", n[-12:-4], len(L), flush=True); jobs += [(f, L[i:i + 4000]) for i in range(0, len(L), 4000)]
        os.unlink("/tmp/ua.zip")
        with get_context("fork").Pool(4) as pool:
            for o, s in pool.imap_unordered(ua_part, jobs):
                st.update(s)
                for i, y, day, sub, cur, prev in o:   # the newest statement of each form for each year
                    e = D.setdefault(i, {}).setdefault(y, {}); 
                    if sub not in e or day >= e[sub][0]: e[sub] = (day, cur, prev)
        for f in {j[0] for j in jobs}: os.unlink(f)
        print("read", r["url"].rsplit("/", 1)[-1], len(D), dict(st), flush=True)
    out = []
    for i, Y in D.items():
        y = max(Y); cur, prev = {}, {}
        for sub, (_, c, p) in sorted(Y[y].items(), key=lambda x: x[1][0]): cur.update(c); prev.update({k: v for k, v in p.items() if v is not None})
        st["year " + y] += 1; out.append({"id": "UA-EDR:" + i, "d": y + "-12-31", "ccy": "UAH", "cur": cur, "prev": prev if any(prev.values()) else {}, **earlier({f"{a}-12-31": {k: v for _, (_, c, _p) in sorted(b.items(), key=lambda x: x[1][0]) for k, v in c.items()} for a, b in Y.items()}, y + "-12-31", "UAH")})
    if len(out) < 200_000: raise SystemExit(f"too few: {len(out)}: nothing stored")
    save("ua", out, st)
def ro():
    import random, unicodedata, urllib.parse
    time.sleep(random.random() * 40); claim = f"src/claims/ro-accounts-{os.environ.get('GITHUB_RUN_ID', 'x')}.json"; get = lambda u, t=900: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
    try: get("https://data.gov.ro/api/3/action/site_read", 45)
    except Exception as e: print("no route from this machine", type(e).__name__, flush=True); return
    if store.get(claim): print("another machine has it", flush=True); return
    store.put(claim, b"{}"); st = collections.Counter(); by = {}; flat = lambda t: " ".join(re.sub(r"[^a-z ]+", " ", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()).split())
    WORDS = (("fixed_assets", r"^active imobilizate"), ("current_assets", r"^active circulante"), ("cash", r"^casa si conturi"), ("prepaid", r"^cheltuieli in avans"), ("debts", r"^datorii"), ("net_assets", r"^capitaluri total"), ("turnover", r"^cifra de afaceri"), ("+profit_before_tax", r"^profit(ul)? brut|^profit brut"), ("-profit_before_tax", r"^pierdere brut"), ("+profit_after_tax", r"^profit(ul)? net"), ("-profit_after_tax", r"^pierdere net"), ("employees", r"^numar mediu"))
    for y in range(int(time.strftime("%Y")) - 1, 2009, -1):
        P = next((p for p in json.loads(get("https://data.gov.ro/api/3/action/package_search?rows=8&q=" + urllib.parse.quote(f"situatii financiare {y}"), 120))["result"]["results"] if flat(p["title"]).startswith("situatii financiare") and str(y) in p["title"]), None)
        if not P or "attribution" not in str(P.get("license_title")).lower(): print("no file, or another licence, for", y, flush=True); continue
        U = {r["url"].rsplit("/", 1)[-1].lower(): r["url"] for r in P["resources"]}
        for f in ("web_bl_bs_sl_an", "web_uu_an"):   # large and medium companies; small and micro ones
            t, c = U.get(f"{f}{y}.txt"), U.get(f"{f}{y}.csv")
            if not t or not c: print("missing", f, y, flush=True); continue
            col = {}
            for l in get(c).decode("utf-8-sig", "replace").replace("\r", "").split("\n"):   # the ministry's own key to the columns
                m = re.match(r"\s*(I\d+)\s*[;,]\s*(.+)", l, re.I)
                if m: col.update({k: m[1].upper() for k, rx in WORDS if k not in col and re.search(rx, flat(m[2]))})
            print(f, y, "columns", col, flush=True)
            if not {"net_assets", "turnover", "+profit_after_tax", "current_assets"} <= set(col): print("the key to the columns is not understood: left alone", flush=True); continue
            for r in csv.DictReader(io.StringIO(get(t).decode("utf-8-sig", "replace"))):
                r = {str(k).strip().upper(): v for k, v in r.items()}; n = re.sub(r"\D", "", r.get("CUI") or "").lstrip("0"); st[f"statements {y}"] += 1; o = {}
                if not n: continue
                g = lambda k: num(r.get(col[k])) if k in col else None
                for k in ("fixed_assets", "current_assets", "cash", "net_assets", "turnover", "employees"):
                    if g(k): o[k] = g(k)
                if (g("fixed_assets") or 0) + (g("current_assets") or 0): o["total_assets"] = (g("fixed_assets") or 0) + (g("current_assets") or 0) + (g("prepaid") or 0)
                for k in ("profit_before_tax", "profit_after_tax"):
                    v = (g("+" + k) or 0) - (g("-" + k) or 0)
                    if v: o[k] = v
                if y < int(time.strftime("%Y")) - 3: o = {k: o[k] for k in KEEP if k in o}   # sixteen years of 800,000 companies must fit in the machine
                if set(o) - {"employees"}: by.setdefault(n, {})[f"{y}-12-31"] = o
    out = [{"id": "RO-CUI:" + i, "d": d, "ccy": "RON", "cur": c, "prev": p, **earlier(by[i], d, "RON")} for i, d, c, p in two(by) if d >= str(int(time.strftime("%Y")) - 4)]
    if len(out) < 400_000: raise SystemExit(f"too few: {len(out)}: nothing stored")
    save("ro", out, st)
if __name__ == "__main__": {"fr": fr, "lv": lv, "ee": ee, "us": us, "br": br, "ec": ec, "co": co, "ua": ua, "ru": ru, "ro": ro}[re.sub(r"\d", "", sys.argv[1])]()
