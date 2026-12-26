"""br-barred: Brazil, Comptroller General (CGU), Portal da Transparencia open data, refreshed daily as one zip per list.
CEIS: companies and people barred or suspended from public contracts by any federal, state or municipal body. CNEP: companies punished under the Anti-Corruption Law (12.846/2013), with the fine.
Leniency agreements: companies that settled corruption cases. Each row carries the CNPJ (company tax number), so it joins on BR-CNPJ. A person's CPF arrives masked and is never kept.
Run: python3 -I read_br_cgu.py   (LIMIT=2000 for a sample)."""
import csv, io, os, re, sys, time, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
PAGE = "https://portaldatransparencia.gov.br/download-de-dados/"
def latest(kind):   # the page lists the days a file exists for; the newest is taken
    d = re.findall(r'"ano" : "(\d{4})", "mes" : "(\d{2})", "dia" : "(\d{2})"', get(PAGE + kind).decode("utf8", "replace")); return "".join(max(d))
def rows(kind, name):
    z = zipfile.ZipFile(fetch(f"{PAGE}{kind}/{latest(kind)}", name))
    for n in z.namelist():
        yield n, csv.DictReader(io.TextIOWrapper(z.open(n), encoding="latin-1"), delimiter=";")
O = Out("br-barred", 20000); HOW = [("inidon", "debarred"), ("impedimento", "debarred"), ("proibi", "debarred"), ("suspens", "suspended"), ("multa", "fined"), ("publica", "order")]
for kind, name, auth_note in (("ceis", "ceis.zip", "barred from public contracts"), ("cnep", "cnep.zip", "punished under the Anti-Corruption Law")):
    for n, rd in rows(kind, name):
        for r in rd:
            if O.full(): break
            pj = r["TIPO DE PESSOA"].strip().upper() == "J"; doc = digits(r["CPF OU CNPJ DO SANCIONADO"]); nm = clean(r["RAZÃO SOCIAL - CADASTRO RECEITA"] if pj and clean(r["RAZÃO SOCIAL - CADASTRO RECEITA"]) else r["NOME DO SANCIONADO"])
            cat = clean(r["CATEGORIA DA SANÇÃO"]); how = next((h for k, h in HOW if k in cat.lower()), "sanctioned"); body = clean(r["ÓRGÃO SANCIONADOR"]); f, t = day(r["DATA INÍCIO SANÇÃO"]), day(r["DATA FINAL SANÇÃO"])
            O.put(f, "Brazil, " + (body.title() if body else "Comptroller General"), nm, how, "public contracts" if kind == "ceis" else "corruption", money(r.get("VALOR DA MULTA"), True), "https://portaldatransparencia.gov.br/sancoes/consulta?cadastro=" + ("1" if kind == "ceis" else "2"),
                  f"{cat}; {auth_note}{', until ' + t if t else ''}; legal basis: {clean(r['FUNDAMENTAÇÃO LEGAL'])[:120]}", "BRL", "BR", t, kind="company" if pj else "person", id="BR-CNPJ:" + doc if pj and len(doc) == 14 else None,
                  ref=clean(r["CÓDIGO DA SANÇÃO"]), region=clean(r["UF ÓRGÃO SANCIONADOR"]), case=clean(r["NÚMERO DO PROCESSO"])[:40], register=kind.upper())
for n, rd in rows("acordos-leniencia", "leniencia.zip"):
    if "Acordos" not in n: continue
    for r in rd:
        k = {re.sub(r"[^A-Z]", "", a.upper().encode("ascii", "ignore").decode()): b for a, b in r.items()}; doc = digits(k["CNPJDOSANCIONADO"]); f = day(k["DATADEINCIODOACORDO"])   # the headings carry odd dashes and accents: letters only
        O.put(f, "Brazil, " + clean(k["RGOSANCIONADOR"]).title(), k["RAZOSOCIALCADASTRORECEITA"], "settlement", "corruption", None, "https://portaldatransparencia.gov.br/sancoes/consulta?cadastro=4",
              f"Leniency agreement under the Anti-Corruption Law, status: {clean(k['SITUAODOACORDODELENINICA'])}", "BRL", "BR", day(k["DATADEFIMDOACORDO"]), kind="company", id="BR-CNPJ:" + doc if len(doc) == 14 else None, ref=clean(k["IDDOACORDO"]), register="LENIENCIA")
O.close()
