"""brimp-v1: who brings which foreign factory's products into Brazil. Four official files: approved telecoms products (Anatel), medical devices (Anvisa), pesticides (Ministry of Agriculture, Agrofit) and the foreign food plants allowed to sell to Brazil (Ministry of Agriculture, SIGSIF).
The first two name the Brazilian importer with its tax number (CNPJ) and the foreign maker with its country, so the Brazilian side joins the company register by number. About one factory in three is Chinese.
Licences: open data of the federal government, "livre utilização" (Decree 8.777 of 2016, article 4; Anatel: use, consumption or crossing limited only to naming the source, https://www.gov.br/anatel/pt-br/dados/dados-abertos); Ministry of Agriculture: Creative Commons Attribution.
An approval shows that the importer is allowed to sell this maker's product; it is not proof of a shipment, and each link says so. Prints counts only.
Usage: build_brimp.py [test] [folder with anatel.zip, anvisa.csv, agrofit_t.csv, plants.csv already fetched] [nopest]"""
import io, zipfile
from tradekit import *
DIR = next((a for a in ARGS if os.path.isdir(a)), None); T = DIR or "/tmp/brimp"; os.makedirs(T, exist_ok=True); st = collections.Counter(); by = collections.Counter(); AG = "https://dados.agricultura.gov.br/dataset/6c913699-e82e-4da3-a0a1-fb6c431e367f/resource/"
SRC = {"anatel.zip": "https://www.anatel.gov.br/dadosabertos/paineis_de_dados/certificacao_de_produtos/produtos_certificados.zip", "anvisa.csv": "https://dados.anvisa.gov.br/dados/TA_PRODUTO_SAUDE_SITE.csv", "agrofit_t.csv": AG + "a200c70b-e025-4a9a-be1b-ec7275d7921f/download/agrofitprodutostecnicos.csv",
       "plants.csv": "https://dados.agricultura.gov.br/dataset/062166e3-b515-4274-8e7d-68aadd64b820/resource/211df9dd-5242-4be2-8f65-56b893d8479a/download/sigsifestabelecimentosestrangeiros.csv"}; PEST = AG + "d30b30d7-e256-484e-9ab8-cd40974e1238/download/agrofitprodutosformulados.csv"
for f, u in SRC.items():
    if not os.path.exists(f"{T}/{f}"): curl(u, 900, f"{T}/{f}")
W = writer("brimp-v1"); done = set(); MAK = {}
def importer(cnpj, nm, ev):
    d = re.sub(r"\D", "", cnpj or "")
    if len(d) != 14: return None
    b = company_bid("BR-CNPJ", d[:8])
    if b not in done: done.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": clean(nm), "ids": [f"BR-CNPJ:{d[:8]}"], "country": "BR", "ev": ev}); W.put("ids", b, {"id": f"BR-CNPJ:{d[:8]}", "bid": b, "method": "official_id"}); st["Brazilian importers"] += 1
    return b
def maker(c, nm, ev, **k):
    nm = tidy(nm)
    if not c or not usable(nm): return None
    b = place(c, nm)
    if b not in MAK: MAK[b] = c; W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": c, "identity": "unresolved", "method": "name+country", "conf": 0.6, **k, "ev": ev})); st["foreign factories"] += 1; by[c] += 1
    return b
def put(P, cls, what, ev, lbl):
    for (a, b), q in P.d.items():
        if a == b: continue
        link(W, {"from": a, "to": b, "type": "buys_from", "class": cls, "status": "active" if q["live"] else "ended", "approvals": q["n"], "approvals_in_force": q["live"], "first_seen": q["a"], "last_seen": q["z"], "products": [x for x, _ in q["w"].most_common(5)], "note": what, "basis": "source_states", "conf": 0.8, "method": "official_id+name", "ev": ev}); st[lbl] += 1; st["Chinese " + lbl] += MAK[b] == "CN"
ev = {"src": "br-anatel-approvals", "seen": DAY, "url": "https://www.gov.br/anatel/pt-br/dados/dados-abertos"}; P = Pairs(); z = zipfile.ZipFile(f"{T}/anatel.zip")
for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8-sig", errors="replace"), delimiter=";"):
    st["telecom rows"] += 1; c = pt(r["País do Fabricante"])
    if c == "BR": st["made in Brazil"] += 1; continue
    if not c: st["telecom rows without the maker's country, left out"] += 1; continue
    b = maker(c, r["Nome do Fabricante"], ev, activity="Maker of telecommunications products"); a = b and importer(r["CNPJ do Solicitante"], r["Nome do Solicitante"], ev)
    if a: P.add(a, b, r["Tipo do Produto"], day(r["Data da Homologação"]), not re.search(r"cancel|suspens|expirad|revogad", r["Situação do Requerimento"] or "", re.I))
put(P, "telecom_approval", "Holds Brazil's telecoms approval for this maker's product. Not proof of a shipment.", ev, "telecom pairs")
ev = {"src": "br-anvisa-devices", "seen": DAY, "url": "https://dados.anvisa.gov.br/dados/"}; P = Pairs(); now = DAY
for r in csv.DictReader(open(f"{T}/anvisa.csv", encoding="cp1252", errors="replace", newline=""), delimiter=";"):
    st["device rows"] += 1; c = pt(r["NOME_PAIS_FABRIC"])
    if c == "BR": st["made in Brazil"] += 1; continue
    b = maker(c, r["NOME_FABRICANTE"], ev, activity="Maker of medical devices") if c else None; a = b and importer(r["CNPJ_DETENTOR_REGISTRO_CADASTRO"], r["DETENTOR_REGISTRO_CADASTRO"], ev); v = clean(r["VALIDADE_REGISTRO_CADASTRO"])
    if a: P.add(a, b, r["NOME_TECNICO"], day(r["DT_PUB_REGISTRO_CADASTRO"]), v.upper() == "VIGENTE" or (day(v) or "") >= now)
put(P, "medical_device_registration", "Holds Brazil's medical device registration for this maker's product. Not proof of a shipment.", ev, "device pairs")
ev = {"src": "br-agrofit", "seen": DAY, "url": "https://dados.agricultura.gov.br/dataset/sistema-de-agrotoxicos-fitossanitarios-agrofit"}; P = Pairs(); seen = set(); MK = re.compile(r"\((.*?)<([^<>]+)>\s*([^()]*?)\)(?=\s*\+|\s*$|\s*\()", re.S)
def pest(nr, who, parts, prod):
    who = tidy(re.sub(r"\s*[-–]\s*[A-ZÀ-Ú][\w .()À-ú]+(/[A-Z]{2})?\s*$", "", clean(who)))
    if not usable(who): return
    a = place("BR", who)
    for nm, cn, role in MK.findall(parts or ""):
        c = pt(cn)
        if c and c != "BR" and not re.search("IMPORTADOR", role):
            b = maker(c, nm, ev, activity="Maker of pesticides")
            if not b: continue
            if a not in done: done.add(a); W.put("entities", a, {"bid": a, "kind": "company", "name": who, "country": "BR", "identity": "unresolved", "method": "name+country", "conf": 0.6, "ev": ev}); st["pesticide registrants, by name"] += 1
            P.add(a, b, prod, None, True)
for r in csv.DictReader(open(f"{T}/agrofit_t.csv", encoding="utf-8-sig", errors="replace", newline=""), delimiter=";"): st["pesticide registrations"] += 1; pest(r["NUMERO_REGISTRO"], r["TITULAR_REGISTRO"], r["EMPRESA_<PAIS>_TIPO"], r["INGREDIENTE_ATIVO(GRUPO_QUIMICI)(CONCENTRACAO)"])
if "nopest" not in ARGS:   # 400 MB, one line for each crop and pest: read as it arrives, nothing kept
    for t in range(6):   # the ministry's site drops connections: begin again, what was read is skipped
        try:
            for r in csv.DictReader(curl_lines(PEST, "utf-8-sig"), delimiter=";"):
                k = r["NR_REGISTRO"]
                if k in seen: continue
                seen.add(k); st["pesticide registrations"] += 1; pest(k, r["TITULAR_DE_REGISTRO"], r["EMPRESA_PAIS_TIPO"], r["INGREDIENTE_ATIVO"])
            break
        except SystemExit:
            st["pesticide file broke off, begun again"] += 1; time.sleep(20 * (t + 1))
    else: raise SystemExit("the pesticide file did not open in six tries: nothing written")
put(P, "pesticide_registration", "Holds Brazil's registration for a pesticide made by this factory. Not proof of a shipment.", ev, "pesticide pairs")
ev = {"src": "br-foreign-food-plants", "seen": DAY, "url": "https://dados.agricultura.gov.br/dataset/servico-de-inspecao-federal-sif"}; reg = company_bid("REGULATOR", "Ministry of Agriculture and Livestock, Brazil"); W.put("entities", reg, {"bid": reg, "kind": "regulator", "name": "Ministry of Agriculture and Livestock, Brazil", "country": "BR", "ev": ev}); PL = {}
for r in csv.DictReader(open(f"{T}/plants.csv", encoding="utf-8-sig", errors="replace", newline=""), delimiter=";"):
    st["food plant rows"] += 1; c = pt(r["PAIS"]); q = PL.setdefault((c, clean(r["NUMERO_REGISTRO"]), tidy(r["NOME_EMPRESARIAL"])), [clean(r["CIDADE"]).title(), set()]); q[1].add(clean(r["AREA"]))
for (c, ref, nm), (town, area) in PL.items():
    b = maker(c, nm, ev, city=town if town and not re.search(r"definir|^\W*$", town, re.I) else None, activity="Food plant: " + ", ".join(sorted(area)).lower())
    if b: W.put("links", b, no({"from": b, "to": reg, "type": "holds_licence", "licence_type": "Foreign plant approved to sell food of animal origin to Brazil", "reference": ref or None, "status": "active", "basis": "source_states", "conf": 0.9, "method": "register_record", "ev": ev})); st["approved foreign food plants"] += 1; st["approved Chinese food plants"] += c == "CN"
print("factories by country", by.most_common(14), flush=True)
if not TEST and (st["telecom pairs"] < 12_000 or st["device pairs"] < 10_000 or st["approved foreign food plants"] < 5_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
