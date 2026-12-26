"""br-labour: Brazil, two official labour lists.
(1) Ministry of Labour and Employment, "Cadastro de Empregadores" (the "dirty list"): employers found by a final administrative decision to have held workers in conditions analogous to slavery,
with the year of the inspection, the number of workers and the date of listing. One CSV, replaced twice a year.
(2) Attorney General of the National Treasury (PGFN), open data of the federal debt register, file FGTS: employers with a registered debt to the workers' severance fund (FGTS), i.e. money
owed for their own employees; one row per employer with the number of registrations, the total and whether it is in court collection. One zip per quarter.
Companies join on BR-CNPJ. A person's CPF is never kept (the files mask it anyway). Run: python3 -I read_br_labour.py   (LIMIT=3000 for a sample; PARTS=slave,fgts)."""
import collections, csv, io, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
O = Out("br-labour", 100000); PARTS = (os.environ.get("PARTS") or "slave,fgts").split(",")
if "slave" in PARTS:
    U = "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/inspecao-do-trabalho/areas-de-atuacao/cadastro_de_empregadores.csv"
    for r in csv.reader(open(fetch(U, "br_slave.csv"), encoding="latin-1"), delimiter=";"):
        if len(r) < 10 or not r[0].strip().isdigit(): continue
        doc = digits(r[4]); co = len(doc) == 14; nm = re.sub(r"^[\d.]{8,}\s+", "", clean(r[3]))   # a sole trader's registered name starts with a number: dropped
        O.put(day(r[9]), "Brazil, Ministry of Labour and Employment", nm, "sanctioned", "forced labour", None, "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/inspecao-do-trabalho/areas-de-atuacao/combate-ao-trabalho-escravo-e-analogo-ao-de-escravo",
              f"On the register of employers who held workers in conditions analogous to slavery: {clean(r[6])} workers, inspection of {clean(r[1])}, final decision {day(r[8]) or 'date not stated'}", "BRL", "BR", None,
              kind="company" if co else "person", id="BR-CNPJ:" + doc if co else None, region=clean(r[2]), workers=int(r[6]) if r[6].strip().isdigit() else None, register="slave labour")
if "fgts" in PARTS:
    idx = get("https://dadosabertos.pgfn.gov.br/").decode("latin-1"); q = sorted(re.findall(r'href="(\d{4}_trimestre_\d{2})/"', idx))[-1]; A = {}
    try: p = fetch(f"https://dadosabertos.pgfn.gov.br/{q}/Dados_abertos_FGTS.zip", "fgts.zip")
    except Exception: q = sorted(re.findall(r'href="(\d{4}_trimestre_\d{2})/"', idx))[-2]; p = fetch(f"https://dadosabertos.pgfn.gov.br/{q}/Dados_abertos_FGTS.zip", "fgts.zip")
    z = zipfile.ZipFile(p)
    for n in z.namelist():
        for r in csv.DictReader(io.TextIOWrapper(z.open(n), encoding="latin-1"), delimiter=";"):
            O.st["fgts registrations read"] += 1
            if "jur" not in r["TIPO_PESSOA"].lower(): O.st["left out: person"] += 1; continue
            if r["TIPO_SITUACAO_INSCRICAO"].strip() != "Em cobrança": O.st["left out: suspended, guaranteed or under a payment plan"] += 1; continue
            doc = digits(r["CPF_CNPJ"]); a = A.setdefault(doc, [clean(r["NOME_DEVEDOR"]), r["UF_DEVEDOR"].strip(), 0, 0.0, None, False])
            a[2] += 1; a[3] += float(r["VALOR_CONSOLIDADO"] or 0); d = day(r["DATA_INSCRICAO"]); a[4] = min(a[4], d) if a[4] and d else a[4] or d; a[5] = a[5] or r["INDICADOR_AJUIZADO"].strip().upper() == "SIM"
    for doc, (nm, uf, k, v, d, court) in A.items():
        if O.full(): break
        if len(doc) != 14: continue
        O.put(d, "Brazil, Attorney General of the National Treasury", nm, "labour_debt", "workers' severance fund", round(v, 2), "https://www.listadevedores.pgfn.gov.br/", f"Debt to the workers' severance fund (FGTS) in collection: {k} registration{'s' if k > 1 else ''} since {d}{', in court collection' if court else ''}; file of {q.replace('_trimestre_', ' quarter ')}",
              "BRL", "BR", None, kind="company", id="BR-CNPJ:" + doc, region=uf, registrations=k, in_court=court or None, register="FGTS debt")
O.close()
