"""Four national registers into the graph, each read from the authority's own open file: Ecuador (Superintendency of Companies: status,
capital, legal representative), Moldova (Public Services Agency: directors, founders and their shares), Dominican Republic and Paraguay
(tax authority registers of legal entities). Sole traders and natural persons are left out. Prints counts only."""
import collections, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import foreign, openpyxl
AS_OF = time.strftime("%Y-%m-%d"); st = collections.Counter(); seen = collections.defaultdict(collections.Counter); UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
W = Writer("ecmd-v1", ["entities", "ids", "links"]); no = lambda r: {k: v for k, v in r.items() if v not in (None, "")}
def dl(u, f=None):
    r = subprocess.run(["curl", "-sSLkf", "--retry", "5", "--retry-all-errors", "--max-time", "1500", "-A", UA] + (["-o", f] if f else []) + [u], capture_output=True)
    if r.returncode: raise SystemExit(f"download failed {u[:80]} {r.stderr[-200:]}")
    return f or r.stdout.decode("utf8", "replace")
def held(tag, u, f):   # the authority's file as published today, or, when its site does not answer, the last copy read, with that copy's date
    r = subprocess.run(["curl", "-sSLkf", "--retry", "3", "--retry-all-errors", "--retry-delay", "20", "--max-time", "1500", "-A", UA, "-o", f, u], capture_output=True) if u else None
    if u and not r.returncode and os.path.getsize(f) > 100000: d = time.strftime("%Y-%m-%d"); store.put(f"src/reg-files/{tag}", open(f, "rb").read()); store.put(f"src/reg-files/{tag}.date", d.encode()); print(tag, "read today", os.path.getsize(f), flush=True); return d
    b = store.get(f"src/reg-files/{tag}"); print(tag, "not available today:", r.stderr[-90:] if r else "no address", "| copy held", bool(b), flush=True)
    if not b: return None
    open(f, "wb").write(b); return store.get(f"src/reg-files/{tag}.date").decode()
def rows(f, sheet=0):
    s = openpyxl.load_workbook(f, read_only=True).worksheets[sheet]; s.reset_dimensions()
    for r in s.iter_rows(values_only=True): yield ["" if x is None else str(x).strip() for x in r]
def company(sch, n, c, src, seen_on=None, **k):
    b = company_bid(sch, n); W.put("entities", b, no({"bid": b, "kind": "company", "ids": [f"{sch}:{n}"], "country": c, **k, "ev": {"src": src, "seen": seen_on or AS_OF}})); W.put("ids", b, {"id": f"{sch}:{n}", "bid": b, "method": "official_id"}); st[c] += 1; return b
def link(l):
    l = no(l); W.put("links", l["to"], l)
    if shard(l["from"]) != shard(l["to"]): W.put("links", l["from"], l)
RU = {**dict(zip("АБВГДЕЁЗИЙКЛМНОПРСТУФЫЭ", "ABVGDEEZIIKLMNOPRSTUFYE")), "Ж": "ZH", "Х": "KH", "Ц": "TS", "Ч": "CH", "Ш": "SH", "Щ": "SHCH", "Ю": "IU", "Я": "IA", "Ь": "", "Ъ": "", "І": "I", "Ї": "I", "Є": "IE", "Ґ": "G"}
latin = lambda x: "".join(RU.get(c, c) for c in x.upper()) if re.search("[А-Яа-я]", x) else x
def party(nm, org, c, scope, ev):   # a person or company named by the register without a number
    loc = nm if latin(nm) != nm else None; nm = latin(nm)
    if org: x = foreign.bid(c, None, nm)[0]; W.put("entities", x, no({"bid": x, "kind": "company", "name": nm, "country": c, "identity": "unresolved", "ev": ev})); return x, "name", 0.6
    x = person_bid(f"{scope}|{' '.join(norm(nm))}"); W.put("entities", x, no({"bid": x, "kind": "person", "name": nm, "name_local": loc, "method": "unresolved_local"})); return x, "unresolved_local", 0.5
day = lambda x: x[:10] if re.match(r"\d{4}-\d\d-\d\d", x) else ("-".join(reversed(x[:10].split("/"))) if re.match(r"\d\d/\d\d/\d{4}", x) else None)

# Ecuador
ES = re.compile(r"\b(S ?A|C ?A|S ?A ?S|CIA|LTDA|COMPANIA|CORP|CORPORACION|INC|LLC|LIMITED|LTD|HOLDING|GROUP|GRUPO|EMPRESA|ASOCIADOS|CONSULTORES|ABOGADOS|FIDUCIARIA|SERVICIOS|REPRESENTACIONES|S ?L|CONSORCIO|ESTUDIO|JURIDICO|SOLUTIONS|BUSINESS)\b")
D = held("ec.xlsx", "https://mercadodevalores.supercias.gob.ec/reportes/excel/directorio_companias.xlsx", "/tmp/ec.xlsx"); ev = {"src": "ec-supercias", "seen": D}
H = None; SIT = lambda s: "Active" if s == "ACTIVA" else "Inactive" if s.startswith("INACTIV") else "In dissolution" if s.startswith("DISOLU") else "Operating permit cancelled" if s.startswith("CANCELACION PERMISO") else "Cancelled" if s.startswith("CANCELA") else "Not supervised by the Superintendency" if s.startswith("NO SUJET") else "In liquidation" if s.startswith("LIQUID") else s.capitalize()
TY = {"ANONIMA": "Public limited company", "RESPONSABILIDAD LIMITADA": "Limited company", "SUCURSAL EXTRANJERA": "Branch of a foreign company", "ACCIONES SIMPLIFICADA": "Simplified joint-stock company", "ECONOMIA MIXTA": "Mixed-economy company", "ASOCIACION O CONSORCIO": "Association or consortium", "COMANDITA POR ACCIONES": "Partnership limited by shares"}
for r in rows("/tmp/ec.xlsx") if D else ():
    if H is None:
        if "EXPEDIENTE" in r: H = {" ".join(norm(x)): i for i, x in enumerate(r)}
        continue
    g = lambda k: r[H[k]].strip() if H.get(k) is not None and H[k] < len(r) else ""
    n, ruc, nm = g("EXPEDIENTE"), re.sub(r"\D", "", g("RUC")), " ".join(g("NOMBRE").split())
    if not n or len(nm) < 2: st["EC_skipped"] += 1; continue
    s = " ".join(norm(g("SITUACION LEGAL"))); t = " ".join(norm(g("TIPO"))); seen["EC status"][s] += 1; seen["EC type"][t] += 1; num = lambda x: float(x.replace(",", ".") if x.count(",") == 1 and "." not in x else x.replace(",", "")) if re.search(r"\d", x) else None
    try: cap = num(g("CAPITAL SUSCRITO"))
    except ValueError: cap = None
    b = company(*(("EC-RUC", ruc) if len(ruc) == 13 else ("EC-EXP", n)), "EC", "ec-supercias", D, name=nm, legal_form=next((v for k, v in TY.items() if k in t), t.capitalize()), status=SIT(s), founded=day(g("FECHA CONSTITUCION")), city=g("CIUDAD").title(), activity_code=g("CIIU NIVEL 6"), capital=cap or None, capital_currency="USD" if cap else None, last_accounts=g("ULTIMO BALANCE")[:4])
    if len(ruc) == 13: W.put("ids", b, {"id": f"EC-EXP:{n}", "bid": b, "method": "source_states"})
    p = " ".join(g("REPRESENTANTE").split())
    if len(norm(p)) >= 2:
        x, m, c = party(p, bool(ES.search(" ".join(norm(p)))), "EC", f"EC-PERSON-LOCAL:{n}", ev); link({"from": x, "to": b, "type": "officer_of", "role": f"Legal representative ({g('CARGO').lower()})" if g("CARGO") else "Legal representative", "status": "active", "basis": "source_states", "conf": c, "method": m, "ev": ev}); st["EC_representatives"] += 1

# Moldova
t = dl("https://dataset.gov.md/ro/dataset/11736-date-din-registrul-de-stat-al-unitatilor-de-drept-privind-intreprinderile-inregistrate-in-repu"); L = sorted(set(re.findall(r'href="(https://[^"]+/company_(\d{4}\.\d\d\.\d\d)\.xlsx)"', t)), key=lambda x: x[1]); print("MD file", L[-1][1])
ev = {"src": "md-asp", "seen": L[-1][1].replace(".", "-")}; H = None
MF = {"SOCIETATE CU RASPUNDERE LIMITATA": "Limited company", "SOCIETATE PE ACTIUNI": "Joint-stock company", "COOPERATIVA DE PRODUCTIE": "Production cooperative", "INTREPRINDERE DE STAT": "State enterprise", "INTREPRINDERE MUNICIPALA": "Municipal enterprise", "COOPERATIVA DE CONSUM": "Consumer cooperative", "COOPERATIVA DE INTREPRINZATOR": "Business cooperative", "SUCURSALA": "Branch", "REPREZENTANTA": "Representative office", "FILIALA": "Branch", "SOCIETATE IN NUME COLECTIV": "General partnership", "SOCIETATE IN COMANDITA": "Limited partnership", "ALTE FORME DE ASOCIATII": "Other association", "INSTITUTIE PUBLICA": "Public institution", "COOPERATIVE DE INTREPRINZATOR": "Business cooperative"}
MO = re.compile(r"\b(SRL|S R L|SA|S A|SOCIETATE\w*|INTREPRINDERE\w*|COMPANIA|COOPERATIVA|LTD|LIMITED|LLC|INC|GMBH|AG|OOO|SPA|BV|SPRL|SARL|HOLDING\w*|GROUP|CORP\w*|FOND\w*|BANCA|ASOCIATI\w*|PRIMARI\w*|CONSILIU\w*|MINISTER\w*|AGENTIA|UNIVERSITATE\w*|SIA|OU|UAB|SP ?Z ?O ?O|A ?S|LP|LLP|CO|COMPANY|FIRMA|PARTIDUL|SINDICAT\w*|IM|IS|II|GT|IP|AO|OAO|ZAO)\b"); shape = lambda x: re.sub(r"\d+", "9", re.sub(r"[^\W\d_]+", "A", x))[:60]
def split(x):   # "NAME [Administrator], NAME (50%)": commas inside brackets do not separate people
    out, d, cur = [], 0, ""
    for ch in x:
        if ch in "[(": d += 1
        elif ch in "])": d = max(0, d - 1)
        if ch in ",;" and not d: out.append(cur); cur = ""
        else: cur += ch
    return [" ".join(p.split()) for p in out + [cur] if p.strip()]
D = held("md.xlsx", L[-1][0], "/tmp/md.xlsx")
for r in rows("/tmp/md.xlsx") if D else ():
    if H is None:
        if r and r[0].startswith("IDNO"): H = True
        continue
    r += [""] * 12; n, d0, nm, f, adr, _, lead, own, act, _, z = r[:11]; n = re.sub(r"\D", "", n)
    if len(n) != 13: st["MD_without_number"] += 1; continue
    ft = " ".join(norm(f)); seen["MD form"][ft] += 1
    if "INDIVIDUAL" in ft or "GOSPODARIE TARANEASCA" in ft or "GOSPODARIA TARANEASCA" in ft or "PATENTA" in ft: st["MD_sole_traders_left_out"] += 1; continue
    ad = [x.strip() for x in adr.split(",")]; b = company("MD-IDNO", n, "MD", "md-asp", ev["seen"], name=latin(" ".join(nm.split())), name_local=" ".join(nm.split()) if latin(nm) != nm else None, legal_form=next((v for k, v in MF.items() if ft.startswith(k)), f), status="Dissolved" if day(z) else "Active", founded=day(d0), dissolved=day(z), city=(ad[1] if len(ad) > 1 and ad[0].startswith("MD-") else ad[0]).title(), activity_code=act.split(",")[0].strip()); live = "ended" if day(z) else "active"
    for p in split(lead):
        m0 = re.search(r"\[(.*?)\]", p); q = re.sub(r"\[.*?\]|\(.*?\)", "", p).strip(" ,.-")
        if len(norm(q)) < 1 and not re.search(r"[А-Яа-я]{3}", q): continue
        seen["MD leader shape"][shape(p)] += 1; x, m, c = party(q, False, "MD", f"MD-PERSON-LOCAL:{n}", ev); link({"from": x, "to": b, "type": "officer_of", "role": (m0.group(1) if m0 else "Administrator").capitalize(), "status": live, "basis": "source_states", "conf": c, "method": m, "ev": ev}); st["MD_directors"] += 1
    for p in split(own):
        pc = re.search(r"(\d+(?:[.,]\d+)?)\s*%", p); q = re.sub(r"\[.*?\]|\(\s*[\d.,]+\s*%?\s*\)|\d+(?:[.,]\d+)?\s*%", "", p).strip(" ,.-()"); seen["MD founder shape"][shape(p)] += 1
        if len(norm(q)) < 1 and not re.search(r"[А-Яа-я]{3}", q): continue
        x, m, c = party(q, bool(MO.search(" ".join(norm(q)))) or '"' in q, "MD" if re.search(r"\b(SRL|SOCIETATEA|INTREPRINDEREA|PRIMARIA|CONSILIUL)\b", " ".join(norm(q))) else None, f"MD-PERSON-LOCAL:{n}", ev)
        if x == b: continue
        v = float(pc.group(1).replace(",", ".")) if pc else None; link({"from": x, "to": b, "type": "controls", "share_pct": v if v and v <= 100 else None, "control": ["founder or shareholder"], "status": live, "basis": "source_states", "conf": c, "method": m, "ev": ev}); st["MD_founders"] += 1; st["MD_founders_with_share"] += bool(v)

# Dominican Republic: numbers of nine digits are legal entities; those that begin with 5 are foreign individuals
D = held("do.zip", "https://dgii.gov.do/app/WebApps/Consultas/RNC/DGII_RNC.zip", "/tmp/do.zip"); z = zipfile.ZipFile("/tmp/do.zip") if D else None; ST = {"ACTIVO": "Active", "SUSPENDIDO": "Suspended", "DADO DE BAJA": "Deregistered", "CESE TEMPORAL": "Temporarily ceased", "ANULADO": "Annulled", "RECHAZADO": "Rejected"}
for line in z.open(z.namelist()[0]).read().decode("latin-1").split("\n") if D else ():
    x = [" ".join(v.split()) for v in line.strip("\r").split("|")]
    if len(x) != 11 or not re.match(r"\d{9}$", x[0]): st["DO_individuals_left_out"] += 1; continue
    if x[0][0] == "5" or len(x[1]) < 2: st["DO_foreign_individuals_left_out"] += 1; continue
    seen["DO first digit"][x[0][0]] += 1; seen["DO status"][x[9]] += 1; company("DO-RNC", x[0], "DO", "do-dgii", D, name=x[1], trading_name=x[2] if x[2] != x[1] else None, status=ST.get(x[9].upper(), x[9].capitalize()), founded=day(x[8]), activity=x[3].capitalize())

# Paraguay: numbers from 80000000 are legal entities
p = dl("https://www.dnit.gov.py/web/portal-institucional/listado-de-ruc-con-sus-equivalencias"); PS = {"ACTIVO": "Active", "CANCELADO": "Cancelled", "SUSPENSION TEMPORAL": "Temporarily suspended", "BLOQUEADO": "Blocked by the tax authority", "CANCELADO DEFINITIVO": "Cancelled"}
F = sorted(set(re.findall(r'href="([^"]*/ruc\d\.zip[^"]*)"', p))); print("PY files", len(F))
for u in F:
    D = held(f"py{re.search(r'ruc(.)', u).group(1)}.zip", "https://www.dnit.gov.py" + u.replace("&amp;", "&") if u.startswith("/") else u, "/tmp/py.zip")
    if not D: continue
    z = zipfile.ZipFile("/tmp/py.zip")
    for line in z.open(z.namelist()[0]).read().decode("utf8", "replace").split("\n"):
        x = [" ".join(v.split()) for v in line.strip("\r").split("|")]
        if len(x) < 5 or not re.match(r"8\d{7}$", x[0]) or len(x[1]) < 2: st["PY_individuals_left_out"] += 1; continue
        seen["PY status"][x[4]] += 1; company("PY-RUC", x[0], "PY", "py-dnit", D, name=re.sub(r"^(.*), $", r"\1", x[1]), status=PS.get(x[4].upper()))
for k, v in seen.items(): print(k, v.most_common(25 if "shape" not in k else 14))
print("ecmd", dict(st), flush=True); W.close(dict(st))
