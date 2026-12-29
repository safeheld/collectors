"""Brazil, Securities Commission (CVM): the companies registered to work in its market, in the licence register's own row format, to src/lic/extra/br_cvm.csv.gz.
The Commission answered our letter on 29 December 2026: its open data stands under the Open Database License, commercial use allowed, source named. This set is kept apart
from all others so that our converted copy of it can be handed out under the same licence. Its robots file asks for ten seconds between calls. People registered in their
own name, telephone numbers and e-mail addresses are never kept. Prints counts only.   Usage: brazil_cvm_licences.py [test]"""
import collections, csv, io, json, os, re, sys, time, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from weblib_rows import save
ROOT = "https://dados.cvm.gov.br/dados/"; UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}; REG = "Securities Commission of Brazil registered participants"; st = collections.Counter()
SETS = [("ADM_CART", "cad_adm_cart", "cad_adm_cart_pj.csv", "Portfolio manager"), ("AGENTE_AUTON", "cad_agente_auton", "cad_agente_auton_pj.csv", "Investment adviser (tied agent)"), ("CONSULTOR_VLMOB", "cad_consultor_vlmob", "cad_consultor_vlmob_pj.csv", "Securities consultant"),
        ("AUDITOR", "cad_auditor", "cad_auditor_pj.csv", "Independent auditor of listed companies"), ("COORD_OFERTA", "cad_coord_oferta", "cad_coord_oferta.csv", "Lead manager of public offers"), ("CROWDFUNDING", "cad_crowdfunding", "cad_crowdfunding.csv", "Investment crowdfunding platform"),
        ("AGENTE_FIDUC", "cad_agente_fiduc", "cad_agente_fiduc_pj.csv", "Trustee for bondholders"), ("INTERMED", "cad_intermed", "cad_intermed.csv", None)]
KIND = {"DISTRIBUIDORAS": "Securities distributor", "COOPERATIVAS DE CRÉDITO": "Credit cooperative, securities intermediary", "CORRETORAS": "Securities broker", "CUSTODIANTES DE VALORES MOBILIÁRIOS": "Custodian of securities",
        "BANCOS MÚLTIPLOS COM CARTEIRA DE INVESTIMENTO": "Universal bank with investment banking, securities intermediary", "BANCOS MÚLTIPLOS SEM CARTEIRA DE INVESTIMENTO": "Universal bank, securities intermediary", "ESCRITURADORES DE VALORES MOBILIÁRIOS": "Securities registrar",
        "BANCOS DE INVESTIMENTOS": "Investment bank, securities intermediary", "CORRETORAS DE MERCADORIAS": "Commodities broker", "ENTIDADES ADMINISTRADORAS DE MERCADO ORGANIZADO": "Operator of an organised market", "BANCOS COMERCIAIS": "Commercial bank, securities intermediary",
        "DEPOSITÁRIOS CENTRAIS DE VALORES MOBILIÁRIOS": "Central securities depository", "CAIXAS ECONÔMICAS": "Savings bank, securities intermediary"}
CAT = {"Gestor de Carteira": "Portfolio manager (asset management)", "Administrador Fiduciário e Gestor de Carteira": "Portfolio manager (fund administration and asset management)", "Administrador Fiduciário": "Portfolio manager (fund administration)"}
def stand(s, d):
    s = (s or "").upper(); at = f" on {d}" if re.fullmatch(r"\d{4}-\d\d-\d\d", d or "") else ""
    if "CANCELAD" in s: return "Cancelled" + at
    if "FUNCIONAMENTO NORMAL" in s or s == "ATIVO": return "Registered"
    if "SUSPENS" in s: return ("Suspended by decision of the regulator" if "DECIS" in s else "Suspended at its own request") + at
    if "LIQUIDA" in s: return "Registered, in liquidation"
    if "FALIDA" in s: return "Registered, bankrupt"
    if "AFASTAD" in s: return "Suspended under a settlement with the regulator" + at
    return None   # under examination, not granted, blank: not a registration
rows, seen = [], set()
for i, (d, z, f, kind) in enumerate(SETS):
    if i: time.sleep(10.5)
    b = urllib.request.urlopen(urllib.request.Request(f"{ROOT}{d}/CAD/DADOS/{z}.zip", headers=UA), timeout=120).read()
    n0 = len(rows)
    for r in csv.DictReader(io.StringIO(zipfile.ZipFile(io.BytesIO(b)).read(f).decode("cp1252", "replace")), delimiter=";", quoting=csv.QUOTE_NONE):
        no = re.sub(r"\D", "", r.get("CNPJ") or ""); name = " ".join((r.get("DENOM_SOCIAL") or "").split()); s = stand(r.get("SIT"), r.get("DT_CANCEL") or r.get("DT_INI_SIT"))
        if len(no) != 14 or not name: st["no company number"] += 1; continue
        if not s: st["not a registration"] += 1; continue
        k = kind or KIND.get((r.get("TP_PARTIC") or "").strip().upper())
        if not k: st["kind not in the list: " + str(r.get("TP_PARTIC"))[:50]] += 1; continue
        k = CAT.get((r.get("CATEG_REG") or "").strip(), k); key = f"BR-CVM:{no}:{k}:{r.get('DT_REG') or ''}"
        if key in seen: st["listed twice"] += 1; continue
        seen.add(key); web = (r.get("SITE_ADMIN") or r.get("SITE_WEB") or r.get("WEBSITE") or "").strip().lower(); web = web if re.fullmatch(r"(https?://)?[a-z0-9.-]+\.[a-z]{2,}(/\S*)?", web) else ""
        rows.append({"key": key, "register": REG, "name": name, "country": "BR", "state": r.get("UF") or "", "licence_type": f"{k} (Securities Commission of Brazil)", "reference": no[:8], "status": s,
                     "address": " ".join(x for x in ((r.get("MUN") or "").title(), r.get("UF") or "") if x), "source_url": f"https://dados.cvm.gov.br/dataset/{d.lower()}-cad",
                     "detail": json.dumps({q: v for q, v in {"cnpj": no, "trading_name": r.get("DENOM_COMERC") or None, "registered": r.get("DT_REG") or None, "website": web or None}.items() if v}, ensure_ascii=False)}); st[s.split(" on ")[0]] += 1
    print(d, len(rows) - n0, flush=True)
print("rows", len(rows), "companies", len({r["reference"] for r in rows}), dict(st), "with a website", sum('"website"' in r["detail"] for r in rows), flush=True)
if len(rows) < 8000: sys.exit("too few rows: the held copy stays")
if sys.argv[1:2] == ["test"]: print(json.dumps(rows[0], ensure_ascii=False)); print(json.dumps(rows[-1], ensure_ascii=False))
else: save("br_cvm", rows)
