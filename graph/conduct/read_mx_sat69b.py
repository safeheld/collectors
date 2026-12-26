"""mx-fake-invoices: Mexico, Tax Administration Service (SAT), the complete list under article 69-B of the Federal Tax Code: taxpayers presumed or confirmed to issue invoices for operations that
never took place ("empresas que facturan operaciones simuladas"). One CSV, updated when the Official Gazette publishes. A company's RFC (12 characters) is kept as MX-RFC; a person's RFC
(13 characters) is a personal tax number and is never kept. Run: python3 -I read_mx_sat69b.py"""
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
t = open(fetch("http://omawww.sat.gob.mx/cifras_sat/Documents/Listado_Completo_69-B.csv", "sat69b.csv"), encoding="latin-1").read().split("\n"); asof = clean(t[0])[:60]
h = next(i for i, l in enumerate(t) if l.startswith("No,RFC")); O = Out("mx-fake-invoices", 10000)
HOW = {"Definitivo": ("sanctioned", "Confirmed"), "Presunto": ("charges", "Presumed"), "Desvirtuado": ("withdrawn", "Cleared: the presumption was rebutted;"), "Sentencia Favorable": ("withdrawn", "Cleared by a court ruling;")}
for r in csv.reader(t[h + 1:]):
    if len(r) < 14 or not r[0].strip().isdigit() or O.full(): continue
    rfc, nm, sit = r[1].strip().upper(), clean(r[2]), clean(r[3]); how, word = HOW.get(sit, ("sanctioned", sit)); co = len(rfc) == 12
    d = day(r[13]) if sit == "Definitivo" else day(r[5]) or day(r[13])
    O.put(d, "Mexico, Tax Administration Service", nm, how, "tax", None, "http://omawww.sat.gob.mx/cifras_sat/Paginas/datos/vinculo.html?page=ListCompleta69B.html", f"{word} issuer of invoices for simulated operations (article 69-B of the Federal Tax Code); status: {sit}", "MXN", "MX", None,
          kind="company" if co else "person", id="MX-RFC:" + rfc if co else None, ref=r[0].strip(), status=sit)
O.close()
