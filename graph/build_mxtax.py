"""mxtax-v1: Mexico, companies on the tax authority's published lists of defaulters (article 69 of the Federal Tax Code): final tax debts, enforceable debts, debts written off, not found at the tax address, invoicing certificate withdrawn, convicted of a tax crime.
Tax Administration Service (SAT), open data, whole files: https://www.sat.gob.mx/minisitio/DatosAbiertos/contribuyentes_publicados.html . "Reutilizacion y redistribucion libre", as for the 69-B list we hold (mx-fake-invoices-v1).
Companies only: a 12-character tax number. Private persons (13 characters) are left out. "Debt written off" (cancelado) means the authority gave up collecting because the debtor is insolvent or the cost is too high; it does not mean the company paid.
The list of reduced fines (article 74) is not a default and is left out. Prints counts only.   Usage: build_mxtax.py [test]"""
import collections, csv, io, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
PAGE = "https://www.sat.gob.mx/minisitio/DatosAbiertos/contribuyentes_publicados.html"; st = collections.Counter(); ev = {"src": "mx-sat-69", "seen": DAY, "url": PAGE}
# file -> what it says about the company, state, fewest companies to accept
L = {"Firmes": ("Final tax debt, no appeal left (article 69)", "active", 50000), "Exigibles": ("Enforceable tax debt (article 69)", "active", 1000), "Cancelados": ("Tax debt written off by the authority", "recorded", 40000), "No_localizados": ("Not found at its tax address (article 69)", "active", 10000),
     "CSDsinefectos": ("Certificate for issuing invoices withdrawn", "recorded", 25000), "Sentencias": ("Convicted of a tax crime (final sentence, article 69)", "recorded", 100)}
WHY = {"INSOLVENCIA": "debtor insolvent", "INCOSTEABILIDAD": "costs more to collect than it is worth"}
page = curl(PAGE).decode("utf-8", "replace"); W = writer("mxtax-v1"); made, done = set(), set()
def day(s): m = re.match(r"(\d\d)/(\d\d)/(\d{4})", clean(s)); return f"{m[3]}-{m[2]}-{m[1]}" if m and "2000" < m[3] < "2100" else None
def money(s): x = re.sub(r"[^\d.]", "", s or ""); return float(x) if re.fullmatch(r"\d+(\.\d+)?", x) and float(x) > 0 else None
for f, (says, state, floor) in L.items():
    u = next(iter(re.findall(rf'https?://[^"]+/Documents_AGR/{f}\.csv', page)), None)
    if not u: raise SystemExit(f"{f}: the file is no longer on the page: nothing written")
    R = list(csv.reader(io.StringIO(curl(u).decode("latin-1")))); h = next(i for i, r in enumerate(R[:6]) if r and clean(r[0]).upper().startswith("RFC")); H = [clean(x).upper() for x in R[h]]; col = lambda *w: next((i for i, x in enumerate(H) if any(k in x for k in w)), None)
    inm, isup, iamt, iday, ist = col("NOMBRE", "RAZON", "RAZÓN"), col("SUPUESTO"), col("MONTO"), col("FECHA DE CANCELACION", "FECHAS DE PRIMERA", "FECHA DE PRIMERA"), col("ENTIDAD"); n = 0
    for r in R[h + 1:]:
        if len(r) <= inm: continue
        st["lines"] += 1; rfc = re.sub(r"\s", "", r[0]).upper(); nm = clean(r[inm])
        if not re.fullmatch(r"[A-ZÑ&]{3}\d{6}[A-Z0-9]{3}", rfc): st["private persons left out"] += len(rfc) == 13; continue
        if not norm(nm): continue
        g = lambda i: clean(r[i]) if i is not None and i < len(r) else ""; sup = g(isup); d = day(g(iday)); amt = money(g(iamt)); k = (rfc, f, d, amt)
        if k in done: st["the same line twice"] += 1; continue
        done.add(k); n += 1; b = company_bid("MX-RFC", rfc); why = next((v for w, v in WHY.items() if w in sup.upper()), None)
        if rfc not in made: made.add(rfc); W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"MX-RFC:{rfc}"], "country": "MX", "region": g(ist).title() or None, "ev": ev})); W.put("ids", b, {"id": f"MX-RFC:{rfc}", "bid": b, "method": "official_id"})
        W.put("links", b, no({"from": b, "to": b, "type": "event", "event": "tax_authority_list", "kind_of_action": f.lower(), "subject": "tax", "headline": says + (f": {why}" if why else ""), "authority": "Mexico, Tax Administration Service", "from_date": d, "status": state, "penalty": amt, "currency": "MXN" if amt else None,
            "register": "article 69", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev})); st["events"] += 1
    st[f"{f}: companies"] = n
    if n < floor: raise SystemExit(f"{f}: only {n} companies, {floor} expected: nothing written")
st["companies"] = len(made); W.close(dict(st))
