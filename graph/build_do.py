"""do-v1: every company and organisation on the Dominican Republic's tax register, trading, suspended, closed or struck off. Source: General Directorate of Internal Taxes (DGII), the register the authority publishes for download, renewed daily
(https://dgii.gov.do/herramientas/consultas/Paginas/RNC.aspx). A number of nine digits is an organisation; one that begins with 5 is a foreign individual and is left out, as are estates of the dead and owners' associations of buildings.
Private traders have a build of their own (do-trader-v1). Kept: number, legal name, trading name, status, trade, start date. Prints counts only.   Usage: build_do.py [test]"""
import collections, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
st = collections.Counter(); W = writer("do-v1"); seen = set(); URL = "https://dgii.gov.do/herramientas/consultas/Paginas/RNC.aspx"; p = "/tmp/do.zip"
ST = {"ACTIVO": "Active", "SUSPENDIDO": "Suspended", "DADO DE BAJA": "Deregistered", "CESE TEMPORAL": "Temporarily ceased", "ANULADO": "Annulled", "RECHAZADO": "Rejected"}
OUT = re.compile(r"^(SUCESORES|SUCESION|SUCS?\.?) |^(CONDOMINIO|CONDOMINIOS|JUNTA DE CONDOMINES|CONSORCIO DE PROPIETARIOS)\b", re.I); dmy = lambda s: (lambda m: f"{m[3]}-{m[2]}-{m[1]}" if m else None)(re.match(r"(\d\d)/(\d\d)/((?:19|20)\d\d)$", s or ""))
curl("https://dgii.gov.do/app/WebApps/Consultas/RNC/DGII_RNC.zip", 1800, p); z = zipfile.ZipFile(p); m = max(z.infolist(), key=lambda x: x.file_size); day = "%d-%02d-%02d" % m.date_time[:3]
for l in z.open(m).read().decode("latin-1").split("\n"):
    x = [clean(v) for v in l.strip("\r").split("|")]
    if len(x) != 11 or not re.match(r"\d{9}$", x[0]): continue
    st["read"] += 1; n, nm, tr, s = x[0], x[1].strip(" ,;\"'"), x[2].strip(" ,;\"'"), x[9].upper()
    if n[0] == "5": st["foreign individuals, left out"] += 1; continue
    if s in ("ANULADO", "RECHAZADO"): st["annulled or refused, left out"] += 1; continue
    if len(nm) < 3 or not re.search(r"[A-Za-z]{2}", nm) or OUT.match(nm): st["estates, owners' associations and empty names, left out"] += 1; continue
    if n in seen: st["twice"] += 1; continue
    seen.add(n); b = company_bid("DO-RNC", n); d = dmy(x[8]); d = d if d and "1850" < d <= DAY else None
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "trading_name": tr if len(tr) > 2 and norm(tr) != norm(nm) else None, "ids": [f"DO-RNC:{n}"], "country": "DO", "legal_form": "Public body or non-profit organisation" if n[0] == "4" else None,
        "status": ST.get(s, s.capitalize()), "founded": d, "activity": x[3].capitalize() or None, "ev": {"src": "do-dgii", "seen": day, "url": URL}})); W.put("ids", b, {"id": f"DO-RNC:{n}", "bid": b, "method": "official_id"}); st["organisations"] += 1; st["trading"] += s == "ACTIVO"
print(dict(st), flush=True)
if not TEST and st["organisations"] < 450_000: raise SystemExit("too few: nothing written")
W.close(dict(st))
